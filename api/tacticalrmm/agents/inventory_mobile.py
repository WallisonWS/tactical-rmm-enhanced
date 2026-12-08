import asyncio
import base64
import hashlib
import ipaddress
import json
import math
import secrets
import time
from contextlib import suppress
from datetime import datetime, timezone as dt_timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone as djangotime

from agents.models import Agent, InventoryAsset
from tacticalrmm.constants import AGENT_STATUS_ONLINE, AgentPlat

MOBILE_ENROLL_TTL = 60 * 60 * 24 * 7  # 7 days valid QR Code enrollment token
DEFAULT_IN_UNIT_TIMEOUT_MIN = 15  # Minutes without clinic Wi-Fi check-in -> "SAIU DA UNIDADE"


def _enroll_key(token: str) -> str:
    return f"mobile_agent:enroll:{token}"


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def resolve_mobile_apk_path() -> Optional[Path]:
    candidates = [
        Path("/var/www/rmm/dist/agents/SuporteCRD-Mobile.apk"),
        Path(settings.BASE_DIR).parent.parent / "mobile-agent-android" / "SuporteCRD-Mobile.apk",
        Path(settings.BASE_DIR) / "agents" / "mobile_bin" / "SuporteCRD-Mobile.apk",
    ]
    for p in candidates:
        with suppress(Exception):
            if p.is_file() and p.stat().st_size > 10_000:
                return p
    return None


def create_mobile_enroll_token(
    *,
    site_id: int,
    client_name: str,
    site_name: str,
    created_by: str,
    asset_id: Optional[int] = None,
    patrimonio: str = "",
    device_label: str = "",
    sector_location: str = "",
    responsible: str = "",
    phone_number: str = "",
    imei: str = "",
    unit_wifi_ssids: Optional[List[str]] = None,
    unit_lat: Optional[float] = None,
    unit_lng: Optional[float] = None,
    geofence_radius_m: int = 250,
    timeout_minutes: int = DEFAULT_IN_UNIT_TIMEOUT_MIN,
) -> str:
    token = secrets.token_urlsafe(24)
    clean_ssids = [
        str(s).strip()
        for s in (unit_wifi_ssids or [])
        if str(s).strip()
    ]
    payload = {
        "site_id": int(site_id),
        "client_name": str(client_name or "").strip()[:120],
        "site_name": str(site_name or "").strip()[:120],
        "created_by": str(created_by or "TI").strip()[:80],
        "asset_id": int(asset_id) if asset_id else None,
        "patrimonio": str(patrimonio or "").strip()[:100],
        "device_label": str(device_label or "").strip()[:180],
        "sector_location": str(sector_location or "").strip()[:180],
        "responsible": str(responsible or "").strip()[:180],
        "phone_number": str(phone_number or "").strip()[:40],
        "imei": str(imei or "").strip()[:60],
        "unit_wifi_ssids": clean_ssids,
        "unit_lat": unit_lat,
        "unit_lng": unit_lng,
        "geofence_radius_m": max(50, min(5000, int(geofence_radius_m or 250))),
        "timeout_minutes": max(3, min(1440, int(timeout_minutes or DEFAULT_IN_UNIT_TIMEOUT_MIN))),
        "created_at": time.time(),
    }
    cache.set(_enroll_key(token), payload, timeout=MOBILE_ENROLL_TTL)
    return token


def get_mobile_enroll_token_info(token: str) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    data = cache.get(_enroll_key(token.strip()))
    return data if isinstance(data, dict) else None


def mark_mobile_enroll_token_registered(token: str, asset_id: int) -> None:
    if not token:
        return
    key = _enroll_key(token.strip())
    data = cache.get(key)
    if isinstance(data, dict):
        data["registered_asset_id"] = int(asset_id)
        cache.set(key, data, timeout=MOBILE_ENROLL_TTL)


def _is_private_lan_ip(ip_str: str) -> bool:
    raw = str(ip_str or "").strip()
    if not raw:
        return False
    try:
        addr = ipaddress.ip_address(raw.split(",")[0].strip())
        return bool(addr.is_private and not addr.is_loopback)
    except ValueError:
        return False


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _parse_iso_dt(raw: Any) -> Optional[datetime]:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = djangotime.make_aware(dt, dt_timezone.utc)
        return dt
    except Exception:
        return None


def compute_mobile_presence(asset: InventoryAsset) -> Dict[str, Any]:
    """Computes live NA UNIDADE vs SAIU DA UNIDADE status automatically from telemetry + LAN + timeout."""
    ex = asset.extra_data if isinstance(asset.extra_data, dict) else {}
    now = djangotime.now()
    timeout_min = max(3, int(ex.get("timeout_minutes") or DEFAULT_IN_UNIT_TIMEOUT_MIN))

    last_seen_dt = _parse_iso_dt(ex.get("last_seen_at"))
    minutes_since = None
    if last_seen_dt is not None:
        minutes_since = max(0, int((now - last_seen_dt).total_seconds() // 60))

    has_enrolled = bool(ex.get("mobile_enrolled")) or bool(ex.get("device_uid")) or bool(last_seen_dt)
    manual_checkout = bool(ex.get("manual_checkout_active"))
    manual_checkout_note = str(ex.get("manual_checkout_note") or "").strip()

    wifi_ssid = str(ex.get("wifi_ssid") or "").strip()
    network_type = str(ex.get("network_type") or "").strip().lower()
    client_ip = str(ex.get("last_client_ip") or asset.ip_address or "").strip()
    unit_ssids = [str(s).strip().lower() for s in (ex.get("unit_wifi_ssids") or []) if str(s).strip()]

    gps_lat = ex.get("gps_lat")
    gps_lng = ex.get("gps_lng")
    unit_lat = ex.get("unit_lat")
    unit_lng = ex.get("unit_lng")
    radius_m = int(ex.get("geofence_radius_m") or 250)

    distance_m: Optional[int] = None
    if gps_lat is not None and gps_lng is not None and unit_lat is not None and unit_lng is not None:
        with suppress(Exception):
            distance_m = int(round(_haversine_meters(float(gps_lat), float(gps_lng), float(unit_lat), float(unit_lng))))

    state = "aguardando_vinculo"
    label = "Aguardando Vínculo (QR)"
    reason = "Leia o QR Code no celular ou informe o MAC Wi-Fi para monitoramento automático."

    if manual_checkout:
        state = "fora_unidade"
        label = "Saiu da Unidade (Autorizado)"
        reason = manual_checkout_note or "Saída registrada pela TI."
    elif has_enrolled:
        if minutes_since is not None and minutes_since <= timeout_min:
            # Recently communicated — check if GPS or network explicitly says external
            if distance_m is not None and distance_m > radius_m:
                state = "fora_unidade"
                label = f"Fora da Unidade ({distance_m / 1000:.1f} km)" if distance_m >= 1000 else f"Fora da Unidade ({distance_m} m)"
                reason = f"GPS detectado fora do perímetro da unidade (raio {radius_m} m)."
            elif network_type in ("cellular", "4g", "5g", "3g", "mobile"):
                state = "fora_unidade"
                label = f"Fora da Unidade ({network_type.upper()})"
                reason = "Celular conectado via dados móveis fora do Wi-Fi da unidade."
            elif unit_ssids and wifi_ssid and wifi_ssid.lower() not in unit_ssids:
                state = "fora_unidade"
                label = f"Fora da Unidade (Wi-Fi: {wifi_ssid})"
                reason = f"Conectado em Wi-Fi externo ({wifi_ssid}), fora do Wi-Fi corporativo."
            elif _is_private_lan_ip(client_ip) or (unit_ssids and wifi_ssid.lower() in unit_ssids) or (distance_m is not None and distance_m <= radius_m) or ex.get("last_presence_source") == "lan_wifi_scan":
                state = "na_unidade"
                via = f"Wi-Fi {wifi_ssid}" if wifi_ssid else ("Wi-Fi Interno" if _is_private_lan_ip(client_ip) else "Agente Ativo")
                label = f"Na Unidade ({via})"
                reason = f"Último sinal há {minutes_since} min."
            else:
                state = "na_unidade"
                label = "Na Unidade (Online)"
                reason = f"Último check-in há {minutes_since} min."
        else:
            state = "fora_unidade"
            if minutes_since is not None:
                hrs = minutes_since // 60
                mins = minutes_since % 60
                ago = f"{hrs}h{mins:02d}m" if hrs else f"{mins} min"
                label = f"Saiu / Sem Sinal ({ago})"
                reason = f"Sem comunicação no Wi-Fi da unidade há {ago} (limite: {timeout_min} min)."
            else:
                label = "Saiu / Sem Sinal"
                reason = "Sem comunicação recente na rede da unidade."

    return {
        "mobile_enrolled": has_enrolled,
        "presence_state": state,
        "presence_label": label,
        "presence_reason": reason,
        "minutes_since_seen": minutes_since,
        "timeout_minutes": timeout_min,
        "battery_percent": ex.get("battery_percent"),
        "is_charging": bool(ex.get("is_charging")),
        "storage_free_gb": ex.get("storage_free_gb"),
        "storage_total_gb": ex.get("storage_total_gb"),
        "wifi_ssid": wifi_ssid,
        "network_type": network_type,
        "gps_lat": gps_lat,
        "gps_lng": gps_lng,
        "distance_meters": distance_m,
        "imei": str(ex.get("imei") or "").strip(),
        "phone_number": str(ex.get("phone_number") or "").strip(),
        "agent_kind": str(ex.get("agent_kind") or "").strip(),
        "last_seen_at": str(ex.get("last_seen_at") or ""),
        "last_in_unit_at": str(ex.get("last_in_unit_at") or ""),
        "last_left_unit_at": str(ex.get("last_left_unit_at") or ""),
        "presence_history": list(ex.get("presence_history") or [])[:25],
    }


def append_mobile_history_if_changed(
    ex: Dict[str, Any],
    new_state: str,
    event_text: str,
    now_iso: str,
    now_br: str,
) -> None:
    prev_state = str(ex.get("last_recorded_state") or "")
    if new_state == prev_state:
        return
    hist = list(ex.get("presence_history") or [])
    hist.insert(
        0,
        {
            "at": now_iso,
            "label": now_br,
            "state": new_state,
            "event": event_text,
        },
    )
    ex["presence_history"] = hist[:50]
    ex["last_recorded_state"] = new_state
    if new_state == "na_unidade":
        ex["last_in_unit_at"] = now_iso
    elif new_state == "fora_unidade":
        ex["last_left_unit_at"] = now_iso


def authenticate_mobile_asset(asset_id: int, raw_token: str) -> Optional[InventoryAsset]:
    if not asset_id or not raw_token:
        return None
    asset = InventoryAsset.objects.select_related("site__client").filter(
        pk=asset_id, category="celular_mobile"
    ).first()
    if not asset:
        return None
    ex = asset.extra_data if isinstance(asset.extra_data, dict) else {}
    stored_hash = str(ex.get("mobile_token_hash") or "")
    if not stored_hash:
        return None
    if secrets.compare_digest(stored_hash, _hash_token(raw_token.strip())):
        return asset
    return None


def process_mobile_checkin(
    asset: InventoryAsset,
    payload: Dict[str, Any],
    client_ip: str = "",
) -> Dict[str, Any]:
    now = djangotime.now()
    now_iso = now.isoformat()
    now_br = djangotime.localtime(now).strftime("%d/%m/%Y %H:%M")

    ex = dict(asset.extra_data or {})
    ex["mobile_enrolled"] = True
    ex["last_seen_at"] = now_iso
    ex["last_presence_source"] = str(payload.get("agent_kind") or "mobile_agent")

    if client_ip:
        ex["last_client_ip"] = client_ip[:64]

    local_ip = str(payload.get("local_ip") or "").strip()[:64]
    if local_ip:
        asset.ip_address = local_ip
    elif client_ip and not asset.ip_address:
        asset.ip_address = client_ip[:64]

    mac = str(payload.get("mac_address") or "").strip().upper()[:64]
    if mac and mac not in ("02:00:00:00:00:00", "00:00:00:00:00:00"):
        asset.mac_address = mac

    brand = str(payload.get("manufacturer") or "").strip()[:120]
    model = str(payload.get("model_name") or "").strip()[:150]
    os_ver = str(payload.get("operating_system") or "").strip()[:180]
    serial = str(payload.get("serial_number") or payload.get("device_uid") or "").strip()[:120]

    if brand:
        asset.manufacturer = brand
    if model:
        asset.model_name = model
    if os_ver:
        asset.operating_system = os_ver
    if serial and not asset.serial_number:
        asset.serial_number = serial
    if payload.get("device_uid"):
        ex["device_uid"] = str(payload["device_uid"]).strip()[:120]

    for key in ("wifi_ssid", "network_type", "agent_kind", "app_version", "carrier"):
        if key in payload and payload.get(key) is not None:
            val = str(payload.get(key)).strip()[:120]
            if val or key == "wifi_ssid":
                ex[key] = val

    if payload.get("battery_percent") is not None:
        with suppress(Exception):
            bp = int(round(float(payload["battery_percent"])))
            if 0 <= bp <= 100:
                ex["battery_percent"] = bp
    if "is_charging" in payload:
        ex["is_charging"] = bool(payload.get("is_charging"))

    for gkey in ("storage_free_gb", "storage_total_gb"):
        if payload.get(gkey) is not None:
            with suppress(Exception):
                ex[gkey] = round(float(payload[gkey]), 1)

    if payload.get("gps_lat") is not None and payload.get("gps_lng") is not None:
        with suppress(Exception):
            ex["gps_lat"] = round(float(payload["gps_lat"]), 6)
            ex["gps_lng"] = round(float(payload["gps_lng"]), 6)
            ex["gps_updated_at"] = now_iso

    # If the phone returned onto the clinic network automatically, clear manual checkout flag
    asset.extra_data = ex
    live = compute_mobile_presence(asset)
    if live["presence_state"] == "na_unidade":
        ex["manual_checkout_active"] = False
        ex["last_in_unit_at"] = now_iso
        append_mobile_history_if_changed(
            ex,
            "na_unidade",
            f"Detectado NA UNIDADE ({live['presence_label']})",
            now_iso,
            now_br,
        )
        asset.status = "ativo"
    elif live["presence_state"] == "fora_unidade":
        append_mobile_history_if_changed(
            ex,
            "fora_unidade",
            f"Detectado FORA DA UNIDADE ({live['presence_label']})",
            now_iso,
            now_br,
        )

    asset.extra_data = ex
    asset.save()
    return compute_mobile_presence(asset)


def scan_site_mobile_lan_presence(
    site_id: int,
    probe_agent: Agent,
    timeout_sec: int = 30,
) -> Dict[str, Any]:
    """
    Uses an online Windows agent inside the unit to ping & check the ARP table for all registered
    corporate smartphones (Android AND iPhone!) by IP and MAC address — 100% automatic Wi-Fi presence!
    """
    phones = list(
        InventoryAsset.objects.filter(
            site_id=site_id,
            category="celular_mobile",
            agent__isnull=True,
        )
    )
    if not phones:
        return {"checked": 0, "in_unit": 0, "outside_unit": 0, "details": []}

    target_ips = sorted({
        (p.ip_address or "").split(",")[0].strip()
        for p in phones
        if _is_private_lan_ip((p.ip_address or "").split(",")[0].strip())
    })
    target_macs = sorted({
        (p.mac_address or "").strip().upper().replace("-", ":")
        for p in phones
        if (p.mac_address or "").strip()
    })

    ips_json = json.dumps(target_ips)
    ps_script = f"""
$ErrorActionPreference = 'SilentlyContinue'
$ips = ConvertFrom-Json '{ips_json}'
$aliveIps = @()
foreach ($ip in $ips) {{
  try {{
    $p = New-Object System.Net.NetworkInformation.Ping
    $r = $p.Send($ip, 900)
    if ($r.Status -eq 'Success') {{ $aliveIps += $ip }}
  }} catch {{}}
}}
$arp = @()
try {{
  foreach ($n in @(Get-NetNeighbor -AddressFamily IPv4 -ErrorAction SilentlyContinue)) {{
    if ($n.LinkLayerAddress -and $n.State -in @('Reachable','Stale','Delay','Probe')) {{
      $mac = ([string]$n.LinkLayerAddress).ToUpper().Replace('-',':')
      if ($mac -and $mac -ne '00:00:00:00:00:00' -and $mac -ne 'FF:FF:FF:FF:FF:FF') {{
        $arp += [PSCustomObject]@{{ ip=[string]$n.IPAddress; mac=$mac; state=[string]$n.State }}
      }}
    }}
  }}
}} catch {{}}
if ($arp.Count -eq 0) {{
  foreach ($line in @(arp -a)) {{
    if ($line -match '(\\d+\\.\\d+\\.\\d+\\.\\d+)\\s+([0-9a-fA-F-]{{17}})') {{
      $arp += [PSCustomObject]@{{ ip=$Matches[1]; mac=$Matches[2].ToUpper().Replace('-',':'); state='ARP' }}
    }}
  }}
}}
Write-Output ('__MOBLAN__' + ([PSCustomObject]@{{ alive_ips=$aliveIps; arp=$arp }} | ConvertTo-Json -Depth 4 -Compress))
"""
    b64 = base64.b64encode(ps_script.encode("utf-8")).decode("ascii")
    wrapped = (
        "$ErrorActionPreference='Continue'; "
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
        f"$__s=[System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{b64}')); "
        "Invoke-Expression $__s"
    )

    res = asyncio.run(
        probe_agent.nats_cmd(
            {
                "func": "runscriptfull",
                "timeout": timeout_sec,
                "script_args": [],
                "payload": {"code": wrapped, "shell": "powershell"},
                "run_as_user": False,
                "env_vars": [],
            },
            timeout=timeout_sec + 8,
        )
    )

    stdout = ""
    if isinstance(res, dict):
        stdout = str(res.get("stdout") if "stdout" in res else (res.get("Stdout") or "")).strip()
    elif isinstance(res, str):
        stdout = res.strip()

    marker = "__MOBLAN__"
    pos = stdout.rfind(marker)
    if pos < 0:
        return {"checked": len(phones), "error": f"Falha no scan LAN pelo agente {probe_agent.hostname}", "in_unit": 0, "outside_unit": 0, "details": []}

    parsed = json.loads(stdout[pos + len(marker) :].strip())
    alive_ips = set(parsed.get("alive_ips") or [])
    arp_list = parsed.get("arp") or []
    if isinstance(arp_list, dict):
        arp_list = [arp_list]
    mac_to_ip: Dict[str, str] = {}
    arp_ips: set[str] = set()
    for row in arp_list:
        if isinstance(row, dict):
            m = str(row.get("mac") or "").upper().replace("-", ":")
            ip = str(row.get("ip") or "").strip()
            if m and ip:
                mac_to_ip[m] = ip
            if ip:
                arp_ips.add(ip)

    now = djangotime.now()
    now_iso = now.isoformat()
    now_br = djangotime.localtime(now).strftime("%d/%m/%Y %H:%M")

    in_unit = 0
    outside_unit = 0
    details = []

    for phone in phones:
        p_mac = (phone.mac_address or "").strip().upper().replace("-", ":")
        p_ip = (phone.ip_address or "").split(",")[0].strip()
        ex = dict(phone.extra_data or {})

        found_ip = ""
        if p_mac and p_mac in mac_to_ip:
            found_ip = mac_to_ip[p_mac]
        elif p_ip and (p_ip in alive_ips or p_ip in arp_ips):
            found_ip = p_ip

        if found_ip:
            phone.ip_address = found_ip
            ex["mobile_enrolled"] = True
            ex["last_seen_at"] = now_iso
            ex["last_client_ip"] = found_ip
            ex["last_presence_source"] = "lan_wifi_scan"
            ex["manual_checkout_active"] = False
            append_mobile_history_if_changed(
                ex,
                "na_unidade",
                f"Detectado automaticamente no Wi-Fi da unidade (IP {found_ip}, via {probe_agent.hostname})",
                now_iso,
                now_br,
            )
            phone.extra_data = ex
            phone.save(update_fields=["ip_address", "extra_data", "updated_at"])
            live = compute_mobile_presence(phone)
        else:
            live = compute_mobile_presence(phone)
            if live["presence_state"] == "fora_unidade":
                append_mobile_history_if_changed(
                    ex,
                    "fora_unidade",
                    f"Não encontrado no Wi-Fi da unidade (verificado via {probe_agent.hostname})",
                    now_iso,
                    now_br,
                )
                phone.extra_data = ex
                phone.save(update_fields=["extra_data", "updated_at"])

        if live["presence_state"] == "na_unidade":
            in_unit += 1
        else:
            outside_unit += 1

        details.append(
            {
                "asset_id": phone.pk,
                "name": phone.name,
                "presence_state": live["presence_state"],
                "presence_label": live["presence_label"],
                "ip_address": phone.ip_address,
            }
        )

    return {
        "probe_hostname": probe_agent.hostname,
        "checked": len(phones),
        "in_unit": in_unit,
        "outside_unit": outside_unit,
        "target_macs_count": len(target_macs),
        "details": details,
    }
