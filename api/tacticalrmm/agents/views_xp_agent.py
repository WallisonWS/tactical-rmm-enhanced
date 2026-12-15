import secrets
import string
from contextlib import suppress

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone as djangotime
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status as http_status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from agents.models import Agent
from agents.permissions import InstallAgentPerms, MeshPerms
from agents.support_overlay import resolve_api_base_url
from agents.xp_agent import (
    XP_AGENT_VERSION,
    build_xp_pendrive_zip,
    build_xp_wmi_detail,
    create_xp_install_token,
    drain_xp_cmds,
    drain_xp_input_events,
    enqueue_xp_cmd,
    enqueue_xp_input_events,
    get_xp_cmd_result,
    get_xp_frame,
    get_xp_install_token_info,
    get_xp_remote_session,
    is_xp_native_agent,
    resolve_xp_binary_path,
    start_xp_remote_session,
    stop_xp_remote_session,
    store_xp_cmd_result,
    store_xp_frame,
)
from clients.models import Site
from logs.models import AuditLog
from tacticalrmm.constants import (
    AGENT_STATUS_ONLINE,
    AgentMonType,
    AgentPlat,
    AuditActionType,
    AuditObjType,
    GoArch,
)
from tacticalrmm.helpers import make_random_password, notify_error
from winupdate.models import WinUpdatePolicy


def _generate_xp_agent_id() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(40))


def _authenticate_xp_agent(request, agent_id: str) -> Agent | None:
    token_val = str(
        request.headers.get("X-XP-Token")
        or request.query_params.get("token")
        or ""
    ).strip()
    if not token_val or not agent_id:
        return None
    try:
        tok = (
            Token.objects.select_related("user__agent")
            .filter(key=token_val, user__agent__agent_id=agent_id)
            .first()
        )
        if tok and tok.user and tok.user.agent:
            return tok.user.agent
    except Exception:
        return None
    return None


class XPInstallerView(APIView):
    """Technician endpoint: checks XP binary readiness & generates ready-to-use USB pen-drive ZIP."""

    permission_classes = [IsAuthenticated, InstallAgentPerms]

    def get(self, request):
        bin_path = resolve_xp_binary_path()
        return Response(
            {
                "binary_ready": bin_path is not None,
                "binary_size_bytes": bin_path.stat().st_size if bin_path else 0,
                "version": XP_AGENT_VERSION,
            }
        )

    def post(self, request):
        site_id = request.data.get("site") or request.data.get("site_id")
        if not site_id:
            return notify_error("Selecione o Cliente e a Unidade/Site antes de gerar o pacote XP.")
        site = get_object_or_404(Site.objects.select_related("client"), pk=int(site_id))
        monitoring_type = str(request.data.get("monitoring_type") or "workstation").strip().lower()
        if monitoring_type not in ("workstation", "server"):
            monitoring_type = "workstation"
        description = str(request.data.get("description") or "").strip()[:220]

        api_base = resolve_api_base_url(request)
        if not api_base:
            return notify_error("Não foi possível determinar a URL da API do servidor.")

        install_token = create_xp_install_token(
            site_id=site.pk,
            monitoring_type=monitoring_type,
            description=description,
            created_by=request.user.username,
        )

        try:
            zip_bytes = build_xp_pendrive_zip(
                api_base_url=api_base,
                site_id=site.pk,
                client_name=site.client.name,
                site_name=site.name,
                install_token=install_token,
                monitoring_type=monitoring_type,
                description=description,
            )
        except FileNotFoundError as exc:
            return notify_error(str(exc))

        safe_site = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in site.name)[:40] or "CRD"
        resp = HttpResponse(zip_bytes, content_type="application/zip")
        resp["Content-Disposition"] = f'attachment; filename="SuporteCRD-XP-{safe_site}.zip"'
        return resp


@method_decorator(csrf_exempt, name="dispatch")
class XPAgentRegisterView(APIView):
    """Registers a Windows XP machine as a real Agent in Suporte CRD using a valid install_token."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        install_token = str(request.data.get("install_token") or "").strip()
        tok_info = get_xp_install_token_info(install_token)
        if not tok_info:
            return Response(
                {"detail": "Token de instalação XP inválido ou expirado. Gere um novo pacote no painel."},
                status=http_status.HTTP_403_FORBIDDEN,
            )

        site_id = int(tok_info["site_id"])
        site = get_object_or_404(Site, pk=site_id)
        telemetry = request.data.get("telemetry") if isinstance(request.data.get("telemetry"), dict) else {}
        hostname = str(telemetry.get("hostname") or request.data.get("hostname") or "WINXP-PC").strip()[:120]
        os_str = str(telemetry.get("operating_system") or "Microsoft Windows XP Professional (32-bit)").strip()[:240]
        user_str = str(telemetry.get("logged_in_username") or "XP-User").strip()[:200]
        mon_type = (
            AgentMonType.SERVER
            if str(tok_info.get("monitoring_type") or "").lower() == "server"
            else AgentMonType.WORKSTATION
        )
        desc = str(tok_info.get("description") or request.data.get("description") or "").strip()[:240]
        client_ip = str(getattr(request, "_client_ip", "") or "")[:64]

        agent_id = _generate_xp_agent_id()
        wmi_detail = build_xp_wmi_detail(telemetry)
        disks = telemetry.get("disks") if isinstance(telemetry.get("disks"), list) else []
        try:
            total_ram = max(1, int(telemetry.get("total_ram") or 1))
        except (TypeError, ValueError):
            total_ram = 1
        try:
            boot_time = float(telemetry.get("boot_time") or 0) or None
        except (TypeError, ValueError):
            boot_time = None

        with transaction.atomic():
            existing_xp = None
            for cand in Agent.objects.filter(site=site, hostname__iexact=hostname).order_by("-last_seen"):
                if is_xp_native_agent(cand):
                    existing_xp = cand
                    break

            if existing_xp is not None:
                agent = existing_xp
                agent.hostname = hostname
                agent.monitoring_type = mon_type
                if desc and (not agent.description or agent.description == "Agente Windows XP (Suporte CRD)"):
                    agent.description = desc
                agent.version = XP_AGENT_VERSION
                agent.operating_system = os_str
                agent.logged_in_username = user_str
                agent.last_logged_in_user = user_str
                if client_ip:
                    agent.public_ip = client_ip
                agent.total_ram = total_ram
                agent.disks = disks
                agent.boot_time = boot_time
                agent.wmi_detail = wmi_detail
                agent.last_seen = djangotime.now()
                agent.save()

                user = User.objects.filter(agent=agent).first()
                if user is None:
                    user = User.objects.create_user(  # type: ignore
                        username=agent.agent_id,
                        agent=agent,
                        password=make_random_password(len=60),
                    )
                token, _ = Token.objects.get_or_create(user=user)
            else:
                agent = Agent(
                    agent_id=agent_id,
                    hostname=hostname,
                    site=site,
                    monitoring_type=mon_type,
                    description=desc or "Agente Windows XP (Suporte CRD)",
                    mesh_node_id="",
                    goarch=GoArch.i386,
                    plat=AgentPlat.WINDOWS,
                    version=XP_AGENT_VERSION,
                    operating_system=os_str,
                    logged_in_username=user_str,
                    last_logged_in_user=user_str,
                    public_ip=client_ip or None,
                    total_ram=total_ram,
                    disks=disks,
                    boot_time=boot_time,
                    wmi_detail=wmi_detail,
                    last_seen=djangotime.now(),
                )
                agent.save()

                user = User.objects.create_user(  # type: ignore
                    username=agent_id,
                    agent=agent,
                    password=make_random_password(len=60),
                )
                token = Token.objects.create(user=user)

                if mon_type == AgentMonType.WORKSTATION:
                    WinUpdatePolicy(agent=agent, run_time_days=[5, 6]).save()
                else:
                    WinUpdatePolicy(agent=agent).save()

            with suppress(Exception):
                AuditLog.objects.create(
                    username=tok_info.get("created_by") or "TI",
                    agent=agent.hostname,
                    agent_id=agent.agent_id,
                    object_type=AuditObjType.AGENT,
                    action=AuditActionType.AGENT_INSTALL,
                    message=(
                        f"Agente Windows XP reconectado sem duplicata em {agent.hostname} ({os_str})"
                        if existing_xp is not None
                        else f"Agente Windows XP instalado em {agent.hostname} ({os_str})"
                    ),
                    debug_info={"ip": client_ip, "xp_native": True, "reused": existing_xp is not None},
                )

        return Response(
            {
                "status": "registered",
                "agent_id": agent.agent_id,
                "agent_token": token.key,
            }
        )


@method_decorator(csrf_exempt, name="dispatch")
class XPAgentCheckinView(APIView):
    """Periodic 20s heartbeat & telemetry update from Windows XP agent."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        agent_id = str(request.data.get("agent_id") or "").strip()
        agent = _authenticate_xp_agent(request, agent_id)
        if not agent:
            return Response({"detail": "Unauthorized XP agent"}, status=http_status.HTTP_403_FORBIDDEN)

        telemetry = request.data.get("telemetry") if isinstance(request.data.get("telemetry"), dict) else {}
        update_fields = ["last_seen"]
        agent.last_seen = djangotime.now()

        host = str(telemetry.get("hostname") or "").strip()
        if host and host != agent.hostname:
            agent.hostname = host[:120]
            update_fields.append("hostname")

        os_str = str(telemetry.get("operating_system") or "").strip()
        if os_str:
            agent.operating_system = os_str[:240]
            update_fields.append("operating_system")

        user_str = str(telemetry.get("logged_in_username") or "").strip()
        if user_str:
            agent.logged_in_username = user_str[:200]
            agent.last_logged_in_user = user_str[:200]
            update_fields.extend(["logged_in_username", "last_logged_in_user"])

        client_ip = str(getattr(request, "_client_ip", "") or "").strip()
        if client_ip:
            agent.public_ip = client_ip[:64]
            update_fields.append("public_ip")

        if telemetry.get("total_ram"):
            with suppress(Exception):
                agent.total_ram = max(1, int(telemetry["total_ram"]))
                update_fields.append("total_ram")

        if isinstance(telemetry.get("disks"), list):
            agent.disks = telemetry["disks"]
            update_fields.append("disks")

        if telemetry.get("boot_time"):
            with suppress(Exception):
                agent.boot_time = float(telemetry["boot_time"])
                update_fields.append("boot_time")

        agent.wmi_detail = build_xp_wmi_detail(telemetry)
        update_fields.append("wmi_detail")

        agent.save(update_fields=list(dict.fromkeys(update_fields)))
        return Response({"status": "ok"})


@method_decorator(csrf_exempt, name="dispatch")
class XPAgentPollView(APIView):
    """Lightweight poll endpoint checked by SuporteCRD-XP.exe for remote desktop & CMD tasks."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, agent_id):
        agent = _authenticate_xp_agent(request, agent_id)
        if not agent:
            return Response({"detail": "Unauthorized XP agent"}, status=http_status.HTTP_403_FORBIDDEN)

        sess = get_xp_remote_session(agent.agent_id)
        cmds = drain_xp_cmds(agent.agent_id)
        return Response(
            {
                "status": "ok",
                "remote_active": bool(sess),
                "technician": (sess or {}).get("technician", ""),
                "quality": int((sess or {}).get("quality", 60)),
                "max_width": int((sess or {}).get("max_width", 1280)),
                "commands": cmds,
            }
        )


@method_decorator(csrf_exempt, name="dispatch")
class XPAgentFrameUploadView(APIView):
    """Receives raw binary JPEG desktop frames from SuporteCRD-XP.exe during active Take Control."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, agent_id):
        agent = _authenticate_xp_agent(request, agent_id)
        if not agent:
            return Response({"detail": "Unauthorized XP agent"}, status=http_status.HTTP_403_FORBIDDEN)

        raw = bytes(request.body or b"")
        if not raw or len(raw) > 2 * 1024 * 1024:
            return Response({"detail": "Invalid frame size"}, status=http_status.HTTP_400_BAD_REQUEST)

        try:
            w = int(request.query_params.get("w") or 1024)
            h = int(request.query_params.get("h") or 768)
        except (TypeError, ValueError):
            w, h = 1024, 768

        meta = store_xp_frame(agent.agent_id, raw, w, h)
        return Response({"seq": meta["seq"]})


@method_decorator(csrf_exempt, name="dispatch")
class XPAgentInputPollView(APIView):
    """Returns queued mouse/keyboard events for SuporteCRD-XP.exe to execute via Win32."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, agent_id):
        agent = _authenticate_xp_agent(request, agent_id)
        if not agent:
            return Response({"detail": "Unauthorized XP agent"}, status=http_status.HTTP_403_FORBIDDEN)

        sess = get_xp_remote_session(agent.agent_id)
        events = drain_xp_input_events(agent.agent_id) if sess else []
        return Response({"remote_active": bool(sess), "events": events})


@method_decorator(csrf_exempt, name="dispatch")
class XPAgentCmdResultView(APIView):
    """Receives stdout/stderr/exit_code from remote CMD execution on Windows XP."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, agent_id):
        agent = _authenticate_xp_agent(request, agent_id)
        if not agent:
            return Response({"detail": "Unauthorized XP agent"}, status=http_status.HTTP_403_FORBIDDEN)

        cmd_id = str(request.data.get("cmd_id") or "").strip()
        if not cmd_id:
            return Response({"detail": "Missing cmd_id"}, status=http_status.HTTP_400_BAD_REQUEST)

        store_xp_cmd_result(
            agent_id=agent.agent_id,
            cmd_id=cmd_id,
            stdout=str(request.data.get("stdout") or ""),
            stderr=str(request.data.get("stderr") or ""),
            exit_code=int(request.data.get("exit_code") or 0),
        )
        return Response({"status": "ok"})


class AgentXPRemoteControlView(APIView):
    """Technician-authenticated control API for native Windows XP Take Control & CMD."""

    permission_classes = [IsAuthenticated, MeshPerms]

    def post(self, request, agent_id):
        agent = get_object_or_404(Agent.objects.select_related("site__client"), agent_id=agent_id)
        if not is_xp_native_agent(agent):
            return notify_error("Esta máquina não utiliza o agente nativo Windows XP.")

        action = str(request.data.get("action") or "heartbeat").strip().lower()

        if action in ("connect", "heartbeat"):
            quality = int(request.data.get("quality") or 60)
            max_width = int(request.data.get("max_width") or 1280)
            sess = start_xp_remote_session(
                agent.agent_id,
                technician=request.user.username,
                quality=quality,
                max_width=max_width,
            )
            meta, _ = get_xp_frame(agent.agent_id)
            return Response(
                {
                    "status": "connected",
                    "online": agent.status == AGENT_STATUS_ONLINE,
                    "quality": sess["quality"],
                    "max_width": sess["max_width"],
                    "frame_seq": int((meta or {}).get("seq", 0)),
                    "screen_width": int((meta or {}).get("width", 1024)),
                    "screen_height": int((meta or {}).get("height", 768)),
                }
            )

        if action == "disconnect":
            stop_xp_remote_session(agent.agent_id)
            return Response({"status": "disconnected"})

        if action == "input":
            events = request.data.get("events")
            if not isinstance(events, list):
                return Response({"queued": 0})
            queued = enqueue_xp_input_events(agent.agent_id, events)
            return Response({"queued": queued})

        if action == "run_cmd":
            command = str(request.data.get("command") or "").strip()
            if not command:
                return notify_error("Digite um comando CMD para executar.")
            cmd_id = enqueue_xp_cmd(agent.agent_id, command)
            return Response({"cmd_id": cmd_id, "status": "queued"})

        if action == "cmd_status":
            cmd_id = str(request.data.get("cmd_id") or "").strip()
            res = get_xp_cmd_result(agent.agent_id, cmd_id)
            if not res:
                return Response({"done": True, "stdout": "", "stderr": "Comando expirado ou não encontrado.", "exit_code": 1})
            return Response(res)

        return notify_error("Ação inválida para controle remoto XP.")


class AgentXPRemoteFrameView(APIView):
    """Streams latest JPEG frame for an active Windows XP Take Control session."""

    permission_classes = [IsAuthenticated, MeshPerms]

    def get(self, request, agent_id):
        agent = get_object_or_404(Agent.objects.only("agent_id", "version", "mesh_node_id", "goarch", "operating_system", "wmi_detail"), agent_id=agent_id)
        if not is_xp_native_agent(agent):
            return Response(status=http_status.HTTP_404_NOT_FOUND)

        try:
            since_seq = int(request.query_params.get("since") or 0)
        except (TypeError, ValueError):
            since_seq = 0

        meta, raw = get_xp_frame(agent.agent_id)
        if not meta or not raw:
            return Response(status=http_status.HTTP_204_NO_CONTENT)
        if int(meta.get("seq", 0)) <= since_seq:
            return Response(status=http_status.HTTP_204_NO_CONTENT)

        resp = HttpResponse(raw, content_type="image/jpeg")
        resp["Cache-Control"] = "no-store, no-cache, must-revalidate"
        resp["X-Frame-Seq"] = str(meta["seq"])
        resp["X-Screen-Width"] = str(meta["width"])
        resp["X-Screen-Height"] = str(meta["height"])
        return resp
