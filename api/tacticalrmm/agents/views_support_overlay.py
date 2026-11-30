from contextlib import suppress

from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status as http_status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from agents.models import Agent
from agents.permissions import MeshPerms
from agents.support_overlay import (
    OVERLAY_BRAND_NAME,
    OVERLAY_ORG_NAME,
    append_support_overlay_message,
    close_support_overlay_session,
    create_support_overlay_session,
    dispatch_support_overlay_to_agent,
    get_active_session_for_agent,
    get_client_poll_payload,
    get_support_overlay_session,
    resolve_api_base_url,
    serialize_session_for_tech,
    touch_support_overlay_heartbeat,
    verify_session_token,
)
from core.mesh_utils import get_mesh_node_desktop_state
from core.utils import get_mesh_ws_url
from tacticalrmm.constants import AgentPlat
from tacticalrmm.helpers import notify_error


def _query_agent_mesh_desktop_state(agent) -> dict:
    if not agent.mesh_node_id or agent.hex_mesh_node_id == "error":
        return {
            "mesh_reachable": False,
            "node_found": False,
            "mesh_connected": False,
            "desktop_connected": False,
            "desktop_session_count": 0,
        }
    try:
        uri = get_mesh_ws_url()
        return get_mesh_node_desktop_state(uri, agent.hex_mesh_node_id)
    except Exception:
        return {
            "mesh_reachable": False,
            "node_found": False,
            "mesh_connected": False,
            "desktop_connected": False,
            "desktop_session_count": 0,
        }


class AgentSupportOverlayView(APIView):
    """Technician-authenticated control & live chat endpoint for the floating 'Suporte CRD' remote widget."""

    permission_classes = [IsAuthenticated, MeshPerms]

    def get(self, request, agent_id):
        agent = get_object_or_404(Agent.objects.select_related("site__client"), agent_id=agent_id)
        session_id = str(request.query_params.get("session_id") or "").strip()
        try:
            since_id = int(request.query_params.get("since") or 0)
        except (TypeError, ValueError):
            since_id = 0

        if session_id:
            data = touch_support_overlay_heartbeat(session_id, since_id=since_id)
            if not data:
                return Response({"status": "closed", "messages": []})
            return Response(data)

        active = get_active_session_for_agent(agent.agent_id)
        if not active:
            return Response({"status": "closed", "messages": []})
        return Response(serialize_session_for_tech(active, since_id=since_id))

    def post(self, request, agent_id):
        agent = get_object_or_404(Agent.objects.select_related("site__client"), agent_id=agent_id)
        action = str(request.data.get("action") or "launch").strip().lower()
        session_id = str(request.data.get("session_id") or "").strip()

        if action == "launch":
            if agent.plat != AgentPlat.WINDOWS:
                return Response(
                    {
                        "status": "unsupported",
                        "message": "O atalho flutuante Suporte CRD está disponível para estações Windows.",
                    }
                )
            api_base_url = resolve_api_base_url(request)
            brand_name = str(request.data.get("brand_name") or OVERLAY_BRAND_NAME).strip() or OVERLAY_BRAND_NAME
            org_name = str(request.data.get("org_name") or OVERLAY_ORG_NAME).strip() or OVERLAY_ORG_NAME
            req_mode = str(request.data.get("mode") or "manual").strip().lower()
            session = create_support_overlay_session(
                agent=agent,
                technician=request.user.username,
                api_base_url=api_base_url,
                brand_name=brand_name,
                org_name=org_name,
                mode=req_mode,
            )
            async_mode = bool(request.data.get("async", False))
            ok = dispatch_support_overlay_to_agent(
                agent=agent,
                session=session,
                api_base_url=api_base_url,
                async_mode=async_mode,
            )
            payload = serialize_session_for_tech(session)
            payload["dispatched"] = ok
            payload["message"] = (
                f"Atalho '{session['brand_name']}' exibido no canto da tela de {agent.hostname}."
                if ok
                else f"Não foi possível enviar o atalho para {agent.hostname} neste momento."
            )
            return Response(payload)

        if action == "sync":
            try:
                since_id = int(request.data.get("since") or 0)
            except (TypeError, ValueError):
                since_id = 0
            auto_launch = bool(request.data.get("auto_launch", True))
            auto_close = bool(request.data.get("auto_close", True))

            mesh_state = _query_agent_mesh_desktop_state(agent)
            authoritative = bool(mesh_state.get("mesh_reachable") and mesh_state.get("node_found"))
            desktop_connected = bool(mesh_state.get("desktop_connected")) if authoritative else False

            sess = (
                get_support_overlay_session(session_id)
                if session_id
                else get_active_session_for_agent(agent.agent_id)
            )
            if sess and sess.get("status") == "disconnected_by_user":
                payload = serialize_session_for_tech(sess, since_id=since_id)
                payload["desktop_connected"] = desktop_connected
                payload["mesh_desktop_authoritative"] = authoritative
                return Response(payload)

            if sess and sess.get("status") == "active":
                if authoritative and not desktop_connected:
                    should_close = auto_close and (
                        sess.get("mode", "auto") == "auto" or bool(sess.get("saw_desktop_connected"))
                    )
                    if should_close:
                        close_support_overlay_session(
                            session_id=sess["session_id"],
                            agent=agent,
                            send_kill=True,
                            new_status="closed",
                        )
                        return Response(
                            {
                                "session_id": "",
                                "status": "closed",
                                "close_reason": "mesh_disconnected",
                                "desktop_connected": False,
                                "mesh_desktop_authoritative": True,
                                "messages": [],
                            }
                        )

                hb = touch_support_overlay_heartbeat(
                    sess["session_id"],
                    since_id=since_id,
                    mark_desktop_seen=bool(authoritative and desktop_connected),
                )
                if not hb:
                    return Response(
                        {
                            "session_id": "",
                            "status": "closed",
                            "desktop_connected": desktop_connected,
                            "mesh_desktop_authoritative": authoritative,
                            "messages": [],
                        }
                    )
                hb["desktop_connected"] = desktop_connected
                hb["mesh_desktop_authoritative"] = authoritative
                return Response(hb)

            # No active overlay session right now: auto-launch immediately when Mesh Desktop connects
            if authoritative and desktop_connected and auto_launch and agent.plat == AgentPlat.WINDOWS:
                api_base_url = resolve_api_base_url(request)
                new_sess = create_support_overlay_session(
                    agent=agent,
                    technician=request.user.username,
                    api_base_url=api_base_url,
                    mode="auto",
                )
                ok = dispatch_support_overlay_to_agent(
                    agent=agent,
                    session=new_sess,
                    api_base_url=api_base_url,
                    async_mode=True,
                )
                payload = serialize_session_for_tech(new_sess)
                payload["dispatched"] = ok
                payload["auto_launched"] = True
                payload["desktop_connected"] = True
                payload["mesh_desktop_authoritative"] = True
                return Response(payload)

            return Response(
                {
                    "session_id": "",
                    "status": "idle",
                    "desktop_connected": desktop_connected,
                    "mesh_desktop_authoritative": authoritative,
                    "messages": [],
                }
            )

        if action == "heartbeat":
            try:
                since_id = int(request.data.get("since") or 0)
            except (TypeError, ValueError):
                since_id = 0
            data = touch_support_overlay_heartbeat(session_id, since_id=since_id)
            if not data:
                return Response({"status": "closed", "messages": []})
            return Response(data)

        if action == "send_message":
            text = str(request.data.get("text") or "").strip()
            if not text:
                return notify_error("Digite uma mensagem para enviar ao usuário.")
            if not session_id:
                active = get_active_session_for_agent(agent.agent_id)
                if active:
                    session_id = active["session_id"]
            if not session_id:
                return notify_error("Sessão do atalho Suporte CRD não está ativa. Clique em 'Reexibir Atalho'.")
            msg = append_support_overlay_message(
                session_id=session_id,
                sender="tech",
                author=request.user.username,
                text=text,
            )
            if not msg:
                return notify_error("A sessão de chat já foi encerrada.")
            return Response({"status": "active", "message": msg})

        if action == "close":
            send_kill = bool(request.data.get("force_kill", True))
            if not session_id:
                active = get_active_session_for_agent(agent.agent_id)
                if active:
                    session_id = active["session_id"]
            if session_id:
                close_support_overlay_session(session_id=session_id, agent=agent, send_kill=send_kill)
            return Response({"status": "closed", "message": f"Atalho Suporte CRD fechado em {agent.hostname}."})

        return notify_error("Ação inválida para Suporte CRD.")


@method_decorator(csrf_exempt, name="dispatch")
class SupportOverlayClientView(APIView):
    """Per-session cryptographic-token endpoint polled by the floating 'Suporte CRD' WPF widget on Windows."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, session_id):
        token = str(request.query_params.get("token") or request.headers.get("X-Overlay-Token") or "").strip()
        try:
            since_id = int(request.query_params.get("since") or 0)
        except (TypeError, ValueError):
            since_id = 0

        code, payload = get_client_poll_payload(session_id=session_id, token=token, since_id=since_id)
        return Response(payload, status=code)

    def post(self, request, session_id):
        token = str(request.data.get("token") or request.headers.get("X-Overlay-Token") or "").strip()
        session = get_support_overlay_session(session_id)
        if not session:
            return Response({"status": "closed"})
        if not verify_session_token(session, token):
            return Response({"detail": "Invalid session token"}, status=http_status.HTTP_403_FORBIDDEN)

        action = str(request.data.get("action") or "").strip().lower()
        if action in ("close_by_user", "disconnect_session"):
            with suppress(Exception):
                close_support_overlay_session(
                    session_id=session_id,
                    agent=None,
                    send_kill=False,
                    new_status="disconnected_by_user",
                )
            return Response({"status": "disconnected_by_user"})

        if action == "close_by_disconnect":
            with suppress(Exception):
                close_support_overlay_session(
                    session_id=session_id,
                    agent=None,
                    send_kill=False,
                    new_status="closed",
                )
            return Response({"status": "closed"})

        if action == "send_message":
            text = str(request.data.get("text") or "").strip()
            author = str(request.data.get("author") or "Usuário").strip()
            if not text:
                return Response({"detail": "Empty message"}, status=http_status.HTTP_400_BAD_REQUEST)
            msg = append_support_overlay_message(
                session_id=session_id,
                sender="user",
                author=author,
                text=text,
            )
            if not msg:
                return Response({"status": "closed"})
            return Response({"status": "active", "message": msg})

        return Response({"status": session.get("status", "closed")})
