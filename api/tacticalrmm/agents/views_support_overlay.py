import time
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
    update_support_overlay_state,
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


def _is_warm_client_alive(sess: dict) -> bool:
    now = time.time()
    last_poll = float(sess.get("last_client_poll") or 0)
    created_ts = float(sess.get("created_ts") or 0)
    if last_poll and (now - last_poll) <= 12.0:
        return True
    if created_ts and (now - created_ts) <= 8.0:
        return True
    return False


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
            force_relaunch = bool(request.data.get("force_relaunch", False))
            existing = (
                get_support_overlay_session(session_id)
                if session_id
                else get_active_session_for_agent(agent.agent_id)
            )
            if (
                not force_relaunch
                and existing
                and existing.get("status") in ("active", "standby")
                and _is_warm_client_alive(existing)
            ):
                updated = update_support_overlay_state(
                    existing["session_id"],
                    new_status="active",
                    mode="manual",
                    suppressed=False,
                    touch_tech=True,
                )
                payload = serialize_session_for_tech(updated or existing)
                payload["dispatched"] = True
                payload["message"] = f"Atalho '{payload['brand_name']}' exibido no canto da tela de {agent.hostname}."
                return Response(payload)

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
                initial_state="active",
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

        if action == "hide":
            target = (
                get_support_overlay_session(session_id)
                if session_id
                else get_active_session_for_agent(agent.agent_id)
            )
            if target and target.get("status") in ("active", "standby"):
                updated = update_support_overlay_state(
                    target["session_id"],
                    new_status="standby",
                    suppressed=True,
                    touch_tech=True,
                )
                payload = serialize_session_for_tech(updated or target)
                payload["message"] = f"Atalho Suporte CRD ocultado em {agent.hostname} (pronto para reconexão)."
                return Response(payload)
            return Response({"status": "standby", "message": f"Atalho Suporte CRD ocultado em {agent.hostname}."})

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

            if sess and sess.get("status") in ("active", "standby"):
                sid = sess["session_id"]
                if authoritative and desktop_connected:
                    if sess.get("status") == "standby" and auto_launch and not sess.get("suppressed"):
                        sess = update_support_overlay_state(
                            sid,
                            new_status="active",
                            mode="auto",
                            suppressed=False,
                            mark_desktop_seen=True,
                            touch_tech=True,
                        ) or sess
                    else:
                        update_support_overlay_state(
                            sid,
                            mark_desktop_seen=True,
                            touch_tech=True,
                        )
                        sess = get_support_overlay_session(sid) or sess
                elif authoritative and not desktop_connected:
                    should_hide = (
                        auto_close
                        and sess.get("status") == "active"
                        and (sess.get("mode", "auto") == "auto" or bool(sess.get("saw_desktop_connected")))
                    )
                    if should_hide:
                        sess = update_support_overlay_state(
                            sid,
                            new_status="standby",
                            mode="auto",
                            suppressed=False,
                            touch_tech=True,
                        ) or sess
                    else:
                        sess = update_support_overlay_state(
                            sid,
                            suppressed=False,
                            touch_tech=True,
                        ) or sess
                else:
                    touch_support_overlay_heartbeat(sid, since_id=since_id)
                    sess = get_support_overlay_session(sid) or sess

                payload = serialize_session_for_tech(sess, since_id=since_id)
                payload["desktop_connected"] = desktop_connected
                payload["mesh_desktop_authoritative"] = authoritative
                return Response(payload)

            # No live overlay session yet: pre-warm standby (or active if desktop is already connected)
            if authoritative and agent.plat == AgentPlat.WINDOWS:
                api_base_url = resolve_api_base_url(request)
                init_state = "active" if (desktop_connected and auto_launch) else "standby"
                new_sess = create_support_overlay_session(
                    agent=agent,
                    technician=request.user.username,
                    api_base_url=api_base_url,
                    mode="auto",
                    initial_state=init_state,
                )
                ok = dispatch_support_overlay_to_agent(
                    agent=agent,
                    session=new_sess,
                    api_base_url=api_base_url,
                    async_mode=True,
                )
                payload = serialize_session_for_tech(new_sess)
                payload["dispatched"] = ok
                payload["auto_launched"] = init_state == "active"
                payload["desktop_connected"] = desktop_connected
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
            return Response({"status": "closed", "message": f"Atalho Suporte CRD encerrado em {agent.hostname}."})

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

        if action == "widget_shown":
            update_support_overlay_state(
                session_id,
                new_status="active",
                suppressed=False,
                mark_desktop_seen=True,
            )
            return Response({"status": "active"})

        if action in ("widget_hidden", "close_by_disconnect"):
            update_support_overlay_state(
                session_id,
                new_status="standby",
                mode="auto",
                suppressed=False,
            )
            return Response({"status": "standby"})

        if action == "chat_opened":
            update_support_overlay_state(session_id, bump_chat_open=True)
            return Response({"status": session.get("status", "active")})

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
