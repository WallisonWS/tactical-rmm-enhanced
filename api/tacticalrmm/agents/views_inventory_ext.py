import secrets
from contextlib import suppress
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.shortcuts import get_object_or_404
from django.utils import timezone as djangotime
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status as http_status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from agents.inventory_mobile import (
    _hash_token,
    append_mobile_history_if_changed,
    authenticate_mobile_asset,
    compute_mobile_presence,
    create_mobile_enroll_token,
    get_mobile_enroll_token_info,
    mark_mobile_enroll_token_registered,
    process_mobile_checkin,
    resolve_mobile_apk_path,
    scan_site_mobile_lan_presence,
)
from agents.inventory_monitors import (
    auto_fill_sectors_for_agents,
    deduplicate_inventory_assets,
    scan_agents_monitors_parallel,
)
from agents.models import Agent, InventoryAsset
from agents.support_overlay import resolve_api_base_url
from clients.models import Site
from logs.models import AuditLog
from tacticalrmm.constants import (
    AGENT_STATUS_ONLINE,
    AgentPlat,
    AuditActionType,
    AuditObjType,
)
from tacticalrmm.permissions import _has_perm, _has_perm_on_agent, _has_perm_on_site


def _resolve_web_base_url(request) -> str:
    origin = str(request.headers.get("Origin") or "").strip().rstrip("/")
    if origin.startswith("http://") or origin.startswith("https://"):
        return origin
    cors_list = getattr(settings, "CORS_ORIGIN_WHITELIST", None) or []
    for item in cors_list:
        val = str(item or "").strip().rstrip("/")
        if val.startswith("http"):
            return val
    api_base = resolve_api_base_url(request)
    if api_base and "://api." in api_base:
        return api_base.replace("://api.", "://rmm.", 1)
    return api_base


class FleetScanMonitorsView(APIView):
    """
    POST /agents/inventory-assets/scan-monitors/
    Scans all online Windows agents in a site (or fleet) via EDID WMI and syncs ALL displays
    into InventoryAsset(category='monitor') and onto each PC's inventory record.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request) -> Response:
        if not _has_perm(request, "can_edit_agent"):
            return Response(
                {"error": "Permissão insuficiente para escanear monitores."},
                status=http_status.HTTP_403_FORBIDDEN,
            )

        data = request.data if isinstance(request.data, dict) else {}
        site_id = data.get("site_id")
        client_id = data.get("client_id")
        agent_ids = data.get("agent_ids")

        qs = (
            Agent.objects.filter_by_role(request.user)
            .select_related("site__client", "inventory_record")
            .defer("services", "disks")
        )
        if agent_ids and isinstance(agent_ids, list):
            qs = qs.filter(agent_id__in=[str(x) for x in agent_ids])
        elif site_id:
            if not _has_perm_on_site(request.user, int(site_id)):
                return Response({"error": "Sem permissão nesta unidade."}, status=http_status.HTTP_403_FORBIDDEN)
            qs = qs.filter(site_id=int(site_id))
        elif client_id:
            qs = qs.filter(site__client_id=int(client_id))

        agents_list = list(qs)
        result = scan_agents_monitors_parallel(
            agents_list,
            username=request.user.username,
            max_concurrency=18,
            timeout_sec=35,
        )

        with suppress(Exception):
            AuditLog.objects.create(
                username=request.user.username,
                object_type=AuditObjType.AGENT,
                action=AuditActionType.EXEC_COMMAND,
                message=(
                    f"{request.user.username} escaneou monitores em {result['scanned_ok']}/"
                    f"{result['total_agents_eligible']} PCs online "
                    f"({result['total_displays_found']} telas encontradas, "
                    f"{result['monitors_created']} novas, {result['monitors_moved']} movidas)"
                ),
                after_value={
                    "site_id": site_id,
                    "client_id": client_id,
                    "scanned_ok": result["scanned_ok"],
                    "total_displays_found": result["total_displays_found"],
                    "monitors_created": result["monitors_created"],
                    "monitors_moved": result["monitors_moved"],
                },
            )

        return Response({"status": "ok", **result, "timestamp": djangotime.now().isoformat()})


class AgentScanMonitorsView(APIView):
    """
    POST /agents/<agent:agent_id>/scan-monitors/
    Scans a single Windows computer's connected displays immediately and updates Inventory + SummaryTab.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, agent_id: str) -> Response:
        if not (_has_perm(request, "can_edit_agent") and _has_perm_on_agent(request.user, agent_id)):
            return Response({"error": "Permissão insuficiente neste agente."}, status=http_status.HTTP_403_FORBIDDEN)

        ag = get_object_or_404(
            Agent.objects.select_related("site__client", "inventory_record").defer("services", "disks"),
            agent_id=agent_id,
        )
        if ag.plat != AgentPlat.WINDOWS:
            return Response(
                {"error": "Detecção automática EDID de monitores está disponível para estações Windows."},
                status=http_status.HTTP_400_BAD_REQUEST,
            )
        if ag.status != AGENT_STATUS_ONLINE:
            return Response(
                {"error": f"{ag.hostname} está offline no momento. Conecte o PC para escanear os monitores."},
                status=http_status.HTTP_400_BAD_REQUEST,
            )

        result = scan_agents_monitors_parallel(
            [ag],
            username=request.user.username,
            max_concurrency=1,
            timeout_sec=35,
        )
        detail = (result.get("details") or [{}])[0]
        if not detail.get("success"):
            return Response(
                {"error": f"Falha ao ler monitores em {ag.hostname}: {detail.get('error', 'sem resposta')}"},
                status=http_status.HTTP_502_BAD_GATEWAY,
            )

        return Response({"status": "ok", **detail, "timestamp": djangotime.now().isoformat()})


class FleetAutoFillSectorsView(APIView):
    """
    POST /agents/inventory-assets/auto-fill-sectors/
    Auto-fills empty sector_location fields from AD OU descriptions and hostname prefixes.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request) -> Response:
        if not _has_perm(request, "can_edit_agent"):
            return Response({"error": "Permissão insuficiente."}, status=http_status.HTTP_403_FORBIDDEN)

        data = request.data if isinstance(request.data, dict) else {}
        site_id = data.get("site_id")
        client_id = data.get("client_id")

        qs = Agent.objects.filter_by_role(request.user).select_related("site__client").defer("services", "disks")
        if site_id:
            if not _has_perm_on_site(request.user, int(site_id)):
                return Response({"error": "Sem permissão nesta unidade."}, status=http_status.HTTP_403_FORBIDDEN)
            qs = qs.filter(site_id=int(site_id))
        elif client_id:
            qs = qs.filter(site__client_id=int(client_id))

        res = auto_fill_sectors_for_agents(list(qs), username=request.user.username)
        return Response({"status": "ok", **res})


class MobileInstallerView(APIView):
    """
    GET  /agents/mobile-installer/  -> Reports Android APK availability & API base URL.
    POST /agents/mobile-installer/  -> Generates QR Code enrollment token/URL for Android & iPhone.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request) -> Response:
        apk = resolve_mobile_apk_path()
        web_base = _resolve_web_base_url(request)
        return Response(
            {
                "apk_ready": apk is not None,
                "apk_size_bytes": apk.stat().st_size if apk else 0,
                "apk_url": f"{web_base}/agents/SuporteCRD-Mobile.apk" if (apk and web_base) else "",
                "api_url": resolve_api_base_url(request),
                "web_url": web_base,
            }
        )

    def post(self, request) -> Response:
        if not _has_perm(request, "can_edit_agent"):
            return Response(
                {"error": "Permissão insuficiente para vincular celulares."},
                status=http_status.HTTP_403_FORBIDDEN,
            )

        data = request.data if isinstance(request.data, dict) else {}
        raw_site_id = data.get("site_id") or data.get("site")
        if not raw_site_id:
            return Response(
                {"error": "Selecione o Cliente e a Unidade/Site do celular."},
                status=http_status.HTTP_400_BAD_REQUEST,
            )

        site = get_object_or_404(Site.objects.select_related("client"), pk=int(raw_site_id))
        if not _has_perm_on_site(request.user, site.pk):
            return Response({"error": "Sem permissão nesta unidade."}, status=http_status.HTTP_403_FORBIDDEN)

        raw_ssids = data.get("unit_wifi_ssids") or ""
        if isinstance(raw_ssids, str):
            ssids = [s.strip() for s in raw_ssids.replace(";", ",").split(",") if s.strip()]
        elif isinstance(raw_ssids, list):
            ssids = [str(s).strip() for s in raw_ssids if str(s).strip()]
        else:
            ssids = []

        unit_lat = None
        unit_lng = None
        with suppress(Exception):
            if data.get("unit_lat") not in (None, "") and data.get("unit_lng") not in (None, ""):
                unit_lat = float(data["unit_lat"])
                unit_lng = float(data["unit_lng"])

        resolved_asset_id = data.get("asset_id") or None
        pat_clean = str(data.get("patrimonio") or "").strip()
        imei_clean = "".join(ch for ch in str(data.get("imei") or "") if ch.isdigit())
        phone_clean = "".join(ch for ch in str(data.get("phone_number") or "") if ch.isdigit())
        if not resolved_asset_id:
            existing_mob = None
            mob_qs = InventoryAsset.objects.filter(
                site__client_id=site.client_id,
                category="celular_mobile",
                agent__isnull=True,
            )
            if pat_clean:
                existing_mob = mob_qs.filter(patrimonio__iexact=pat_clean).first()
            if existing_mob is None and len(imei_clean) >= 8:
                for cand in mob_qs:
                    c_ex = cand.extra_data if isinstance(cand.extra_data, dict) else {}
                    c_imei = "".join(ch for ch in str(c_ex.get("imei") or cand.serial_number or "") if ch.isdigit())
                    if c_imei and c_imei == imei_clean:
                        existing_mob = cand
                        break
            if existing_mob is None and len(phone_clean) >= 8:
                for cand in mob_qs:
                    c_ex = cand.extra_data if isinstance(cand.extra_data, dict) else {}
                    c_ph = "".join(ch for ch in str(c_ex.get("phone_number") or "") if ch.isdigit())
                    if c_ph and c_ph == phone_clean:
                        existing_mob = cand
                        break
            if existing_mob is not None:
                resolved_asset_id = existing_mob.pk

        token = create_mobile_enroll_token(
            site_id=site.pk,
            client_name=site.client.name,
            site_name=site.name,
            created_by=request.user.username,
            asset_id=resolved_asset_id,
            patrimonio=pat_clean,
            device_label=str(data.get("device_label") or data.get("name") or ""),
            sector_location=str(data.get("sector_location") or ""),
            responsible=str(data.get("responsible") or ""),
            phone_number=str(data.get("phone_number") or ""),
            imei=str(data.get("imei") or ""),
            unit_wifi_ssids=ssids,
            unit_lat=unit_lat,
            unit_lng=unit_lng,
            geofence_radius_m=int(data.get("geofence_radius_m") or 250),
            timeout_minutes=int(data.get("timeout_minutes") or 15),
        )

        web_base = _resolve_web_base_url(request)
        api_base = resolve_api_base_url(request)
        enroll_url = f"{web_base}/mobile-agent?enroll={token}&api={api_base}"
        apk = resolve_mobile_apk_path()

        return Response(
            {
                "status": "ok",
                "enroll_token": token,
                "enroll_url": enroll_url,
                "api_url": api_base,
                "apk_ready": apk is not None,
                "apk_url": f"{web_base}/agents/SuporteCRD-Mobile.apk" if (apk and web_base) else "",
                "site_label": f"{site.client.name} / {site.name}",
                "expires_days": 7,
            }
        )


@method_decorator(csrf_exempt, name="dispatch")
class MobileAgentRegisterView(APIView):
    """
    POST /agents/mobile-agent/register/
    Public token-validated pairing endpoint called by SuporteCRD-Mobile.apk (Android) or PWA (Android/iOS).
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request) -> Response:
        data = request.data if isinstance(request.data, dict) else {}
        enroll_token = str(data.get("enroll_token") or "").strip()
        info = get_mobile_enroll_token_info(enroll_token)
        if not info:
            return Response(
                {"detail": "QR Code / Token expirado ou inválido. Gere um novo QR Code no painel Suporte CRD."},
                status=http_status.HTTP_403_FORBIDDEN,
            )

        site = get_object_or_404(Site.objects.select_related("client"), pk=int(info["site_id"]))
        client_ip = str(getattr(request, "_client_ip", "") or "")[:64]

        device_uid = str(data.get("device_uid") or "").strip()[:120] or secrets.token_hex(12)
        brand = str(data.get("manufacturer") or "").strip()[:120]
        model = str(data.get("model_name") or "").strip()[:150]
        os_ver = str(data.get("operating_system") or "").strip()[:180]
        custom_name = str(data.get("device_label") or info.get("device_label") or "").strip()[:180]
        pat_clean = str(info.get("patrimonio") or "").strip()
        imei_raw = str(data.get("imei") or info.get("imei") or "").strip()[:60]
        imei_digits = "".join(ch for ch in imei_raw if ch.isdigit())
        phone_raw = str(data.get("phone_number") or info.get("phone_number") or "").strip()[:40]
        phone_digits = "".join(ch for ch in phone_raw if ch.isdigit())
        mac_clean = str(data.get("mac_address") or "").strip().upper().replace("-", ":")

        # 6-tier client-wide anti-duplicate lookup so re-scanning a QR, switching PWA->APK,
        # clearing browser cache, or double-tapping NEVER creates duplicate mobile records!
        asset = None
        client_mobs = list(
            InventoryAsset.objects.filter(
                site__client_id=site.client_id,
                category="celular_mobile",
                agent__isnull=True,
            )
        )
        # Priority 1: explicit asset_id or already registered on this exact QR token
        target_pk = info.get("asset_id") or info.get("registered_asset_id")
        if target_pk:
            asset = next((m for m in client_mobs if m.pk == int(target_pk)), None)
        # Priority 2: matching device_uid (same APK/browser installation across client)
        if asset is None and device_uid:
            asset = next(
                (m for m in client_mobs if str((m.extra_data or {}).get("device_uid") or "").strip() == device_uid),
                None,
            )
        # Priority 3: matching Patrimonio within client
        if asset is None and pat_clean:
            asset = next(
                (m for m in client_mobs if (m.patrimonio or "").strip().lower() == pat_clean.lower()),
                None,
            )
        # Priority 4: matching IMEI (digits-only >= 8)
        if asset is None and len(imei_digits) >= 8:
            for m in client_mobs:
                m_ex = m.extra_data if isinstance(m.extra_data, dict) else {}
                m_imei = "".join(ch for ch in str(m_ex.get("imei") or m.serial_number or "") if ch.isdigit())
                if m_imei and m_imei == imei_digits:
                    asset = m
                    break
        # Priority 5: matching Wi-Fi MAC address
        if asset is None and len(mac_clean) >= 12 and mac_clean not in ("00:00:00:00:00:00", "02:00:00:00:00:00"):
            asset = next(
                (m for m in client_mobs if (m.mac_address or "").strip().upper().replace("-", ":") == mac_clean),
                None,
            )
        # Priority 6: matching Phone Number (digits >= 8) or exact custom device label on same site
        if asset is None and len(phone_digits) >= 8:
            for m in client_mobs:
                m_ex = m.extra_data if isinstance(m.extra_data, dict) else {}
                m_ph = "".join(ch for ch in str(m_ex.get("phone_number") or "") if ch.isdigit())
                if m_ph and m_ph == phone_digits:
                    asset = m
                    break
        if asset is None and custom_name:
            asset = next(
                (m for m in client_mobs if m.site_id == site.pk and (m.name or "").strip().lower() == custom_name.lower()),
                None,
            )

        is_new = asset is None
        if asset is None:
            fallback_name = custom_name or " ".join(p for p in (brand, model) if p).strip() or f"Celular {site.name}"
            asset = InventoryAsset(
                site=site,
                category="celular_mobile",
                asset_subtype="Smartphone Corporativo",
                name=fallback_name[:255],
                patrimonio=pat_clean[:100],
                sector_location=str(info.get("sector_location") or "")[:255],
                responsible=str(info.get("responsible") or "")[:255],
                manufacturer=brand,
                model_name=model,
                operating_system=os_ver,
                serial_number=str(data.get("serial_number") or imei_raw or device_uid)[:255],
                ip_address=str(data.get("local_ip") or client_ip)[:255],
                mac_address=mac_clean[:100] if len(mac_clean) >= 12 else "",
                status="ativo",
                source=str(data.get("agent_kind") or "mobile_agent")[:64],
                imported_by=str(info.get("created_by") or "TI")[:150],
            )
        else:
            asset.site = site
            if custom_name:
                asset.name = custom_name[:255]
            if pat_clean and not asset.patrimonio:
                asset.patrimonio = pat_clean[:100]
            if info.get("sector_location") and not asset.sector_location:
                asset.sector_location = str(info["sector_location"])[:255]
            if info.get("responsible") and not asset.responsible:
                asset.responsible = str(info["responsible"])[:255]
            if brand and not asset.manufacturer:
                asset.manufacturer = brand
            if model and not asset.model_name:
                asset.model_name = model
            if os_ver:
                asset.operating_system = os_ver
            if len(mac_clean) >= 12 and mac_clean not in ("00:00:00:00:00:00", "02:00:00:00:00:00"):
                asset.mac_address = mac_clean[:100]

        raw_mobile_token = secrets.token_urlsafe(32)
        ex = dict(asset.extra_data or {})
        ex.update(
            {
                "mobile_enrolled": True,
                "mobile_token_hash": _hash_token(raw_mobile_token),
                "device_uid": device_uid,
                "imei": str(imei_raw or ex.get("imei") or "").strip()[:60],
                "phone_number": str(phone_raw or ex.get("phone_number") or "").strip()[:40],
                "unit_wifi_ssids": info.get("unit_wifi_ssids") or ex.get("unit_wifi_ssids") or [],
                "unit_lat": info.get("unit_lat") if info.get("unit_lat") is not None else ex.get("unit_lat"),
                "unit_lng": info.get("unit_lng") if info.get("unit_lng") is not None else ex.get("unit_lng"),
                "geofence_radius_m": int(info.get("geofence_radius_m") or ex.get("geofence_radius_m") or 250),
                "timeout_minutes": int(info.get("timeout_minutes") or ex.get("timeout_minutes") or 15),
                "enrolled_at": djangotime.now().isoformat(),
                "enrolled_by": str(info.get("created_by") or "TI"),
            }
        )
        asset.extra_data = ex
        asset.save()
        mark_mobile_enroll_token_registered(enroll_token, asset.pk)

        presence = process_mobile_checkin(asset, data, client_ip=client_ip)

        with suppress(Exception):
            AuditLog.objects.create(
                username=str(info.get("created_by") or "TI"),
                object_type=AuditObjType.AGENT,
                action=AuditActionType.ADD if is_new else AuditActionType.MODIFY,
                message=f"Celular '{asset.name}' vinculado ao inventário de {site.client.name}/{site.name} (Pat: {asset.patrimonio or '-'})",
                after_value={"asset_id": asset.pk, "device_uid": device_uid, "ip": client_ip},
            )

        return Response(
            {
                "status": "registered",
                "asset_id": asset.pk,
                "mobile_token": raw_mobile_token,
                "device_uid": device_uid,
                "device_name": asset.name,
                "patrimonio": asset.patrimonio,
                "site_label": f"{site.client.name} / {site.name}",
                "sector_location": asset.sector_location,
                "responsible": asset.responsible,
                "presence": presence,
            }
        )


@method_decorator(csrf_exempt, name="dispatch")
class MobileAgentCheckinView(APIView):
    """
    POST /agents/mobile-agent/checkin/
    Heartbeat endpoint called automatically by SuporteCRD-Mobile.apk (every 5 min) or PWA.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request) -> Response:
        data = request.data if isinstance(request.data, dict) else {}
        raw_token = str(
            request.headers.get("X-Mobile-Token")
            or data.get("mobile_token")
            or ""
        ).strip()
        try:
            asset_id = int(data.get("asset_id") or request.headers.get("X-Mobile-Asset-Id") or 0)
        except (TypeError, ValueError):
            asset_id = 0

        asset = authenticate_mobile_asset(asset_id, raw_token)
        if not asset:
            return Response(
                {"detail": "Dispositivo móvel não autenticado. Escaneie um novo QR Code no painel."},
                status=http_status.HTTP_403_FORBIDDEN,
            )

        client_ip = str(getattr(request, "_client_ip", "") or "")[:64]
        presence = process_mobile_checkin(asset, data, client_ip=client_ip)
        return Response(
            {
                "status": "ok",
                "asset_id": asset.pk,
                "device_name": asset.name,
                "patrimonio": asset.patrimonio,
                "site_label": f"{asset.site.client.name} / {asset.site.name}",
                "sector_location": asset.sector_location,
                "responsible": asset.responsible,
                "presence": presence,
            }
        )


class FleetScanMobilePresenceView(APIView):
    """
    POST /agents/inventory-assets/scan-mobile-presence/
    Triggers automatic LAN/Wi-Fi ARP + ICMP scan via an online Windows agent in the unit
    to verify which Android & iPhone devices are currently connected to the unit Wi-Fi.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request) -> Response:
        if not _has_perm(request, "can_list_agents"):
            return Response({"error": "Permissão insuficiente."}, status=http_status.HTTP_403_FORBIDDEN)

        data = request.data if isinstance(request.data, dict) else {}
        site_id = data.get("site_id")

        if site_id:
            sites_to_scan = [get_object_or_404(Site, pk=int(site_id))]
            if not _has_perm_on_site(request.user, sites_to_scan[0].pk):
                return Response({"error": "Sem permissão nesta unidade."}, status=http_status.HTTP_403_FORBIDDEN)
        else:
            phone_site_ids = list(
                InventoryAsset.objects.filter_by_role(request.user)
                .filter(category="celular_mobile", agent__isnull=True)
                .values_list("site_id", flat=True)
                .distinct()
            )
            sites_to_scan = list(Site.objects.filter(pk__in=phone_site_ids))

        total_checked = 0
        total_in = 0
        total_out = 0
        site_reports: List[Dict[str, Any]] = []

        for st in sites_to_scan:
            probe = (
                Agent.objects.filter(site=st, plat=AgentPlat.WINDOWS)
                .exclude(version__in=["", "0.1.0", "1.0.0"])
                .defer("services", "disks")
                .order_by("-monitoring_type", "-last_seen")
            )
            chosen = next((a for a in probe if a.status == AGENT_STATUS_ONLINE), None)
            if not chosen:
                site_reports.append(
                    {
                        "site_id": st.pk,
                        "site_name": st.name,
                        "error": "Nenhum computador Windows online na unidade para escanear a rede Wi-Fi.",
                    }
                )
                continue

            rep = scan_site_mobile_lan_presence(st.pk, chosen)
            total_checked += int(rep.get("checked", 0))
            total_in += int(rep.get("in_unit", 0))
            total_out += int(rep.get("outside_unit", 0))
            site_reports.append({"site_id": st.pk, "site_name": st.name, **rep})

        return Response(
            {
                "status": "ok",
                "checked": total_checked,
                "in_unit": total_in,
                "outside_unit": total_out,
                "sites": site_reports,
                "timestamp": djangotime.now().isoformat(),
            }
        )


class MobileMovementActionView(APIView):
    """
    POST /agents/inventory-assets/<int:pk>/mobile-movement/
    Records an authorized checkout (saiu) or return (retornou) for a mobile/portable inventory asset.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int) -> Response:
        if not _has_perm(request, "can_edit_agent"):
            return Response({"error": "Permissão insuficiente."}, status=http_status.HTTP_403_FORBIDDEN)

        asset = get_object_or_404(InventoryAsset.objects.select_related("site__client"), pk=pk)
        if not _has_perm_on_site(request.user, asset.site_id):
            return Response({"error": "Sem permissão nesta unidade."}, status=http_status.HTTP_403_FORBIDDEN)

        data = request.data if isinstance(request.data, dict) else {}
        action = str(data.get("action") or "").strip().lower()
        note = str(data.get("note") or "").strip()[:280]
        person = str(data.get("responsible") or "").strip()[:180]

        now = djangotime.now()
        now_iso = now.isoformat()
        now_br = djangotime.localtime(now).strftime("%d/%m/%Y %H:%M")

        ex = dict(asset.extra_data or {})
        if person:
            asset.responsible = person

        if action == "checkout":
            ex["manual_checkout_active"] = True
            ex["manual_checkout_note"] = note or f"Saída registrada por {request.user.username}"
            ex["last_left_unit_at"] = now_iso
            hist = list(ex.get("presence_history") or [])
            hist.insert(
                0,
                {
                    "at": now_iso,
                    "label": now_br,
                    "state": "fora_unidade",
                    "event": f"SAÍDA registrada ({person or asset.responsible or 'TI'}): {note or 'Em uso externo'}",
                },
            )
            ex["presence_history"] = hist[:50]
            ex["last_recorded_state"] = "fora_unidade"
        elif action == "return":
            ex["manual_checkout_active"] = False
            ex["manual_checkout_note"] = ""
            ex["last_seen_at"] = now_iso
            ex["last_in_unit_at"] = now_iso
            ex["last_presence_source"] = "manual_return"
            append_mobile_history_if_changed(
                ex,
                "na_unidade",
                f"DEVOLUÇÃO / RETORNO à unidade registrado por {request.user.username}" + (f": {note}" if note else ""),
                now_iso,
                now_br,
            )
        else:
            return Response({"error": "Ação inválida (use 'checkout' ou 'return')."}, status=http_status.HTTP_400_BAD_REQUEST)

        asset.extra_data = ex
        asset.save()
        return Response({"status": "ok", "presence": compute_mobile_presence(asset)})


class EquipmentLifecycleActionView(APIView):
    """
    POST /agents/inventory-assets/lifecycle/
    Moves ANY equipment (PC with Agent, Monitor, Mobile, Medical, Network, Printer or standalone asset)
    into Maintenance ('start_maintenance'), Loaned to a Person ('start_loan'), or returns it to normal operation ('return_operation'),
    storing vendor/borrower/ticket/reason/dates and preserving a full chronological history.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request) -> Response:
        from agents.views_enhanced import (
            _build_agent_match_lookup,
            _compute_lifecycle_info,
            _is_agentless_inventory_agent,
            _serialize_agent_inventory_row,
            _serialize_standalone_inventory_row,
        )

        if not _has_perm(request, "can_edit_agent"):
            return Response(
                {"error": "Permissão insuficiente para atualizar situação do equipamento."},
                status=http_status.HTTP_403_FORBIDDEN,
            )

        data = request.data if isinstance(request.data, dict) else {}
        action = str(data.get("action") or "").strip().lower()
        if action not in ("start_maintenance", "start_loan", "return_operation"):
            return Response(
                {"error": "Ação inválida (use 'start_maintenance', 'start_loan' ou 'return_operation')."},
                status=http_status.HTTP_400_BAD_REQUEST,
            )

        asset_id = data.get("asset_id")
        agent_id = str(data.get("agent_id") or "").strip()
        ag: Optional[Agent] = None

        if agent_id:
            if not _has_perm_on_agent(request.user, agent_id):
                return Response({"error": "Sem permissão neste agente."}, status=http_status.HTTP_403_FORBIDDEN)
            ag = get_object_or_404(
                Agent.objects.select_related("site__client").defer("services", "disks"),
                agent_id=agent_id,
            )
            is_agentless = _is_agentless_inventory_agent(ag, None)
            asset, _created = InventoryAsset.objects.get_or_create(
                agent=ag,
                defaults={
                    "site": ag.site,
                    "category": "estacao_sem_agente" if is_agentless else "ativo_monitorado",
                    "name": ag.hostname,
                    "source": "lan_discovery" if is_agentless else "agent_sync",
                    "imported_by": request.user.username,
                },
            )
        elif asset_id:
            asset = get_object_or_404(
                InventoryAsset.objects.select_related("site__client", "agent"),
                pk=int(asset_id),
            )
            if not _has_perm_on_site(request.user, asset.site_id):
                return Response({"error": "Sem permissão nesta unidade."}, status=http_status.HTTP_403_FORBIDDEN)
            ag = asset.agent
        else:
            return Response(
                {"error": "Informe asset_id ou agent_id do equipamento."},
                status=http_status.HTTP_400_BAD_REQUEST,
            )

        now = djangotime.now()
        now_iso = now.isoformat()
        now_br = djangotime.localtime(now).strftime("%d/%m/%Y %H:%M")
        today_iso = djangotime.localdate().isoformat()

        ex = dict(asset.extra_data or {})
        lc = dict(ex.get("lifecycle") or {})
        hist = list(ex.get("lifecycle_history") or [])

        if action == "start_maintenance":
            vendor = str(data.get("vendor") or "").strip()[:180]
            ticket = str(data.get("ticket") or "").strip()[:80]
            reason = str(data.get("reason") or "").strip()[:300]
            started_at = str(data.get("started_at") or today_iso).strip()[:10] or today_iso
            expected_return = str(data.get("expected_return") or "").strip()[:10]

            lc = {
                "state": "manutencao",
                "vendor": vendor,
                "ticket": ticket,
                "borrower": "",
                "borrower_contact": "",
                "reason": reason,
                "started_at": started_at,
                "expected_return": expected_return,
                "updated_by": request.user.username,
                "updated_at": now_iso,
            }
            asset.status = "manutencao"
            hist.insert(
                0,
                {
                    "at": now_iso,
                    "label": now_br,
                    "state": "manutencao",
                    "action": "start_maintenance",
                    "actor": request.user.username,
                    "person_or_vendor": vendor or "Assistência Técnica",
                    "ticket": ticket,
                    "reason": reason or "Enviado para manutenção",
                    "expected_return": expected_return,
                },
            )
            audit_msg = (
                f"{request.user.username} enviou '{asset.name}' para MANUTENÇÃO"
                + (f" ({vendor})" if vendor else "")
                + (f" [OS: {ticket}]" if ticket else "")
            )

        elif action == "start_loan":
            borrower = str(data.get("borrower") or "").strip()[:180]
            if not borrower:
                return Response(
                    {"error": "Informe o nome da pessoa para quem o equipamento está sendo emprestado."},
                    status=http_status.HTTP_400_BAD_REQUEST,
                )
            borrower_contact = str(data.get("borrower_contact") or "").strip()[:180]
            reason = str(data.get("reason") or "").strip()[:300]
            started_at = str(data.get("started_at") or today_iso).strip()[:10] or today_iso
            expected_return = str(data.get("expected_return") or "").strip()[:10]

            lc = {
                "state": "emprestado",
                "vendor": "",
                "ticket": "",
                "borrower": borrower,
                "borrower_contact": borrower_contact,
                "reason": reason,
                "started_at": started_at,
                "expected_return": expected_return,
                "updated_by": request.user.username,
                "updated_at": now_iso,
            }
            asset.status = "emprestado"
            hist.insert(
                0,
                {
                    "at": now_iso,
                    "label": now_br,
                    "state": "emprestado",
                    "action": "start_loan",
                    "actor": request.user.username,
                    "person_or_vendor": borrower,
                    "ticket": borrower_contact,
                    "reason": reason or "Empréstimo de equipamento",
                    "expected_return": expected_return,
                },
            )
            audit_msg = (
                f"{request.user.username} emprestou '{asset.name}' para {borrower}"
                + (f" (Prev. devolução: {expected_return})" if expected_return else "")
            )

        else:  # return_operation
            prev_person = str(lc.get("borrower") or lc.get("vendor") or "").strip()
            prev_state = str(lc.get("state") or asset.status or "").strip()
            note = str(data.get("note") or data.get("reason") or "").strip()[:300]
            lc = {
                "state": "em_operacao",
                "vendor": "",
                "ticket": "",
                "borrower": "",
                "borrower_contact": "",
                "reason": "",
                "started_at": "",
                "expected_return": "",
                "updated_by": request.user.username,
                "updated_at": now_iso,
            }
            asset.status = "ativo"
            hist.insert(
                0,
                {
                    "at": now_iso,
                    "label": now_br,
                    "state": "em_operacao",
                    "action": "return_operation",
                    "actor": request.user.username,
                    "person_or_vendor": prev_person,
                    "ticket": "",
                    "reason": note
                    or (
                        "Retornou da manutenção para operação normal"
                        if prev_state == "manutencao"
                        else "Devolução de empréstimo registrada"
                    ),
                    "expected_return": "",
                },
            )
            audit_msg = f"{request.user.username} registrou retorno à operação de '{asset.name}'" + (
                f" (de {prev_person})" if prev_person else ""
            )

        ex["lifecycle"] = lc
        ex["lifecycle_history"] = hist[:60]
        asset.extra_data = ex
        asset.imported_by = request.user.username
        asset.save()

        with suppress(Exception):
            AuditLog.objects.create(
                username=request.user.username,
                agent=ag.hostname if ag else "",
                agent_id=ag.agent_id if ag else "",
                object_type=AuditObjType.AGENT,
                action=AuditActionType.MODIFY,
                message=audit_msg,
                after_value={"action": action, "asset_id": asset.pk, "lifecycle": lc},
            )

        if ag is not None:
            live_mon_qs = InventoryAsset.objects.filter(
                category="monitor",
                agent__isnull=True,
                extra_data__linked_agent_id=ag.agent_id,
            ).exclude(status="desconectado")
            live_mons = [
                {
                    "asset_id": m.pk,
                    "patrimonio": m.patrimonio or "",
                    "manufacturer": m.manufacturer or "",
                    "model": m.model_name or "",
                    "serial_number": m.serial_number or "",
                    "inches": (m.extra_data or {}).get("inches") or 0,
                    "size_label": (m.extra_data or {}).get("size_label") or "",
                    "connection": (m.extra_data or {}).get("connection") or "",
                    "resolution": (m.extra_data or {}).get("resolution") or "",
                    "year": (m.extra_data or {}).get("manufacture_year") or 0,
                    "is_internal": bool((m.extra_data or {}).get("is_internal")),
                    "screen_kind": m.asset_subtype or "Monitor Externo",
                    "short_label": (m.name or "").split(" — ")[0],
                }
                for m in live_mon_qs
            ]
            item_data = _serialize_agent_inventory_row(ag, asset, live_monitors=live_mons if live_mons else None)
        else:
            agents_list = list(
                Agent.objects.filter_by_role(request.user)
                .select_related("site__client")
                .defer("services", "disks")
            )
            lookup = _build_agent_match_lookup(agents_list)
            item_data = _serialize_standalone_inventory_row(asset, lookup)

        return Response(
            {
                "status": "ok",
                "item": item_data,
                "lifecycle": _compute_lifecycle_info(asset.category, asset.status or "ativo", ex),
            }
        )


class FleetDeduplicateInventoryView(APIView):
    """
    POST /agents/inventory-assets/deduplicate/
    Safely audits and removes duplicate monitor records and redundant agentless PC records
    (preserving Patrimonio, Sector, Responsible, Maintenance/Loan state & History).
    """

    permission_classes = [IsAuthenticated]

    def post(self, request) -> Response:
        if not _has_perm(request, "can_edit_agent"):
            return Response(
                {"error": "Permissão insuficiente para deduplicar inventário."},
                status=http_status.HTTP_403_FORBIDDEN,
            )

        data = request.data if isinstance(request.data, dict) else {}
        site_id = data.get("site_id")
        client_id = data.get("client_id")

        agents_qs = (
            Agent.objects.filter_by_role(request.user)
            .select_related("site__client", "inventory_record")
            .defer("services", "disks")
        )
        site_ids: Optional[List[int]] = None
        client_ids: Optional[List[int]] = None

        if site_id:
            if not _has_perm_on_site(request.user, int(site_id)):
                return Response({"error": "Sem permissão nesta unidade."}, status=http_status.HTTP_403_FORBIDDEN)
            site_ids = [int(site_id)]
            agents_qs = agents_qs.filter(site_id=int(site_id))
        elif client_id:
            client_ids = [int(client_id)]
            agents_qs = agents_qs.filter(site__client_id=int(client_id))
        else:
            allowed_sites = list(Site.objects.filter_by_role(request.user).values_list("pk", flat=True))
            site_ids = allowed_sites

        res = deduplicate_inventory_assets(
            client_ids=client_ids,
            site_ids=site_ids,
            agents_list=list(agents_qs),
            username=request.user.username,
            merge_agentless_pcs=True,
        )

        with suppress(Exception):
            AuditLog.objects.create(
                username=request.user.username,
                object_type=AuditObjType.AGENT,
                action=AuditActionType.BULK_ACTION,
                message=(
                    f"{request.user.username} executou limpeza de duplicados no inventário: "
                    f"{res['monitors_merged']} monitor(es) e {res['agentless_merged']} estação(ões) sem agente unificados"
                ),
                after_value=res,
            )

        return Response({"status": "ok", **res, "timestamp": djangotime.now().isoformat()})
