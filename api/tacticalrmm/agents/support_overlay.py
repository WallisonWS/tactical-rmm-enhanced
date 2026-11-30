import asyncio
import base64
import hmac
import json
import secrets
import threading
import time
import uuid
from contextlib import suppress
from pathlib import Path
from typing import Any, Optional

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from tacticalrmm.constants import AgentPlat

OVERLAY_BRAND_NAME = "Suporte CRD"
OVERLAY_ORG_NAME = "TI CRD MEDICINA DIAGNÓSTICA"
OVERLAY_SESSION_TTL_SECONDS = 60 * 60 * 6  # 6 hours hard safety TTL
OVERLAY_HEARTBEAT_EXPIRE_SECONDS = 50  # auto-exit remote standby/widget if technician tab closed abruptly
OVERLAY_MAX_MESSAGES = 120

_WIDGET_PS1_CACHE: Optional[bytes] = None


def _session_cache_key(session_id: str) -> str:
    return f"support_overlay:session:{session_id}"


def _agent_cache_key(agent_id: str) -> str:
    return f"support_overlay:agent:{agent_id}"


def load_widget_ps1_bytes() -> bytes:
    global _WIDGET_PS1_CACHE
    if _WIDGET_PS1_CACHE is None:
        ps1_path = Path(__file__).with_name("suporte_crd_widget.ps1")
        raw = ps1_path.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        _WIDGET_PS1_CACHE = raw
    return _WIDGET_PS1_CACHE


def resolve_api_base_url(request) -> str:
    """Resolve external HTTPS API base URL reachable by Windows agents without hardcoding private IPs."""
    try:
        host = request.get_host()
        if host:
            scheme = "https" if (request.is_secure() or not getattr(settings, "DEBUG", False)) else request.scheme
            return f"{scheme}://{host}".rstrip("/")
    except Exception:
        pass

    proto = getattr(settings, "TRMM_PROTO", "https") or "https"
    allowed = getattr(settings, "ALLOWED_HOSTS", None) or []
    for candidate in allowed:
        c = str(candidate or "").strip()
        if c and c not in ("*", "localhost", "127.0.0.1"):
            return f"{proto}://{c}".rstrip("/")
    return ""


def _sanitize_text(raw: Any, max_len: int = 800) -> str:
    return str(raw or "").replace("\r", "").strip()[:max_len]


def _format_local_hhmm() -> str:
    try:
        return timezone.localtime(timezone.now()).strftime("%H:%M")
    except Exception:
        return time.strftime("%H:%M")


def get_support_overlay_session(session_id: str) -> Optional[dict[str, Any]]:
    if not session_id:
        return None
    data = cache.get(_session_cache_key(session_id))
    return data if isinstance(data, dict) else None


def get_active_session_for_agent(agent_id: str) -> Optional[dict[str, Any]]:
    sid = cache.get(_agent_cache_key(agent_id))
    if not sid:
        return None
    session = get_support_overlay_session(str(sid))
    if not session or session.get("status") not in ("active", "standby"):
        return None
    last_hb = float(session.get("last_tech_heartbeat") or 0)
    if last_hb and (time.time() - last_hb) > OVERLAY_HEARTBEAT_EXPIRE_SECONDS:
        session["status"] = "closed"
        cache.set(_session_cache_key(str(sid)), session, timeout=600)
        return None
    return session


def _save_session(session: dict[str, Any], ttl: int = OVERLAY_SESSION_TTL_SECONDS) -> dict[str, Any]:
    cache.set(_session_cache_key(session["session_id"]), session, timeout=ttl)
    return session


def create_support_overlay_session(
    agent,
    technician: str,
    api_base_url: str,
    brand_name: str = OVERLAY_BRAND_NAME,
    org_name: str = OVERLAY_ORG_NAME,
    mode: str = "auto",
    initial_state: str = "standby",
) -> dict[str, Any]:
    # Gracefully mark any previous live overlay session for this agent as closed
    prev_sid = cache.get(_agent_cache_key(agent.agent_id))
    if prev_sid:
        prev = get_support_overlay_session(str(prev_sid))
        if prev and prev.get("status") in ("active", "standby"):
            prev["status"] = "closed"
            _save_session(prev, ttl=300)

    now = time.time()
    session_id = uuid.uuid4().hex
    token = secrets.token_urlsafe(24)
    tech_clean = _sanitize_text(technician or "Equipe de TI", 80)
    clean_mode = "manual" if str(mode or "").lower() == "manual" else "auto"
    clean_status = "active" if str(initial_state or "").lower() == "active" else "standby"

    client_name = ""
    site_name = ""
    with suppress(Exception):
        client_name = agent.client.name
        site_name = agent.site.name

    session: dict[str, Any] = {
        "session_id": session_id,
        "token": token,
        "agent_id": agent.agent_id,
        "hostname": agent.hostname,
        "client_name": client_name or "CRD",
        "site_name": site_name or "CRD",
        "brand_name": _sanitize_text(brand_name or OVERLAY_BRAND_NAME, 60),
        "org_name": _sanitize_text(org_name or OVERLAY_ORG_NAME, 90),
        "technician": tech_clean,
        "api_base_url": str(api_base_url or "").rstrip("/"),
        "mode": clean_mode,
        "suppressed": False,
        "saw_desktop_connected": clean_status == "active" and clean_mode == "auto",
        "status": clean_status,
        "chat_open_seq": 0,
        "started_at": timezone.now().isoformat(),
        "created_ts": now,
        "last_tech_heartbeat": now,
        "last_client_poll": 0.0,
        "next_msg_id": 1,
        "messages": [],
    }
    _save_session(session)
    cache.set(_agent_cache_key(agent.agent_id), session_id, timeout=OVERLAY_SESSION_TTL_SECONDS)
    return session


def serialize_session_for_tech(session: dict[str, Any], since_id: int = 0) -> dict[str, Any]:
    msgs = [m for m in (session.get("messages") or []) if int(m.get("id", 0)) > since_id]
    return {
        "session_id": session.get("session_id", ""),
        "agent_id": session.get("agent_id", ""),
        "hostname": session.get("hostname", ""),
        "brand_name": session.get("brand_name", OVERLAY_BRAND_NAME),
        "org_name": session.get("org_name", OVERLAY_ORG_NAME),
        "technician": session.get("technician", ""),
        "mode": session.get("mode", "auto"),
        "suppressed": bool(session.get("suppressed", False)),
        "saw_desktop_connected": bool(session.get("saw_desktop_connected", False)),
        "chat_open_seq": int(session.get("chat_open_seq", 0)),
        "status": session.get("status", "closed"),
        "started_at": session.get("started_at", ""),
        "messages": msgs,
    }


def touch_support_overlay_heartbeat(
    session_id: str,
    since_id: int = 0,
    *,
    mark_desktop_seen: bool = False,
) -> Optional[dict[str, Any]]:
    session = get_support_overlay_session(session_id)
    if not session:
        return None
    if session.get("status") in ("active", "standby"):
        session["last_tech_heartbeat"] = time.time()
        if mark_desktop_seen and not session.get("saw_desktop_connected"):
            session["saw_desktop_connected"] = True
        _save_session(session)
    return serialize_session_for_tech(session, since_id=since_id)


def update_support_overlay_state(
    session_id: str,
    *,
    new_status: Optional[str] = None,
    mode: Optional[str] = None,
    suppressed: Optional[bool] = None,
    mark_desktop_seen: bool = False,
    bump_chat_open: bool = False,
    touch_tech: bool = False,
) -> Optional[dict[str, Any]]:
    session = get_support_overlay_session(session_id)
    if not session or session.get("status") in ("closed", "disconnected_by_user"):
        return session
    if new_status in ("active", "standby"):
        session["status"] = new_status
    if mode in ("auto", "manual"):
        session["mode"] = mode
    if suppressed is not None:
        session["suppressed"] = bool(suppressed)
    if mark_desktop_seen:
        session["saw_desktop_connected"] = True
    if bump_chat_open:
        session["chat_open_seq"] = int(session.get("chat_open_seq", 0)) + 1
    if touch_tech:
        session["last_tech_heartbeat"] = time.time()
    _save_session(session)
    return session


def append_support_overlay_message(
    session_id: str,
    sender: str,
    author: str,
    text: str,
) -> Optional[dict[str, Any]]:
    session = get_support_overlay_session(session_id)
    if not session or session.get("status") not in ("active", "standby"):
        return None
    clean_text = _sanitize_text(text, 800)
    if not clean_text:
        return None
    msg_id = int(session.get("next_msg_id", 1))
    session["next_msg_id"] = msg_id + 1
    msg = {
        "id": msg_id,
        "sender": "tech" if sender == "tech" else "user",
        "author": _sanitize_text(author or ("TI" if sender == "tech" else "Usuário"), 60),
        "text": clean_text,
        "ts": _format_local_hhmm(),
        "ts_iso": timezone.now().isoformat(),
    }
    messages = list(session.get("messages") or [])
    messages.append(msg)
    if len(messages) > OVERLAY_MAX_MESSAGES:
        messages = messages[-OVERLAY_MAX_MESSAGES:]
    session["messages"] = messages
    if sender == "tech":
        session["last_tech_heartbeat"] = time.time()
        session["status"] = "active"
        session["mode"] = "manual"
        session["suppressed"] = False
    else:
        session["chat_open_seq"] = int(session.get("chat_open_seq", 0)) + 1
    _save_session(session)
    return msg


def verify_session_token(session: Optional[dict[str, Any]], token: str) -> bool:
    if not session or not token:
        return False
    expected = str(session.get("token") or "")
    if not expected:
        return False
    return hmac.compare_digest(expected, str(token))


def get_client_poll_payload(session_id: str, token: str, since_id: int = 0) -> tuple[int, dict[str, Any]]:
    session = get_support_overlay_session(session_id)
    if not session:
        return 200, {"status": "closed", "messages": []}
    if not verify_session_token(session, token):
        return 403, {"detail": "Invalid session token"}

    now = time.time()
    last_hb = float(session.get("last_tech_heartbeat") or 0)
    cur_status = session.get("status", "closed")
    if cur_status not in ("active", "standby") or (last_hb and (now - last_hb) > OVERLAY_HEARTBEAT_EXPIRE_SECONDS):
        if cur_status != "closed":
            session["status"] = "closed"
            _save_session(session, ttl=300)
        return 200, {"status": "closed", "messages": []}

    # Stamp live client poll timestamp every ~4s so server knows standby widget is warm & healthy
    if (now - float(session.get("last_client_poll") or 0)) >= 4.0:
        session["last_client_poll"] = now
        _save_session(session)

    msgs = [m for m in (session.get("messages") or []) if int(m.get("id", 0)) > since_id]
    return 200, {
        "status": cur_status,
        "mode": session.get("mode", "auto"),
        "suppressed": bool(session.get("suppressed", False)),
        "brand_name": session.get("brand_name", OVERLAY_BRAND_NAME),
        "org_name": session.get("org_name", OVERLAY_ORG_NAME),
        "technician": session.get("technician", ""),
        "messages": msgs,
    }


def build_windows_support_overlay_launcher(session: dict[str, Any], api_base_url: str) -> str:
    """
    Build a PowerShell launcher executed via rmmagent `runscript` with `run_as_user=True`.
    Writes SuporteCRD.ps1 (UTF-8 with BOM) + session.json + launch.vbs into %LOCALAPPDATA%\\SuporteCRD
    and spawns WPF detached via wscript.exe so zero console flashes and rmmagent KillProc never kills it.
    """
    ps1_b64 = base64.b64encode(load_widget_ps1_bytes()).decode("ascii")
    client_cfg = {
        "brand_name": session.get("brand_name", OVERLAY_BRAND_NAME),
        "org_name": session.get("org_name", OVERLAY_ORG_NAME),
        "technician": session.get("technician", "Equipe de TI"),
        "hostname": session.get("hostname", ""),
        "client_name": session.get("client_name", "CRD"),
        "site_name": session.get("site_name", "CRD"),
        "session_id": session.get("session_id", ""),
        "token": session.get("token", ""),
        "api_base_url": str(api_base_url or session.get("api_base_url") or "").rstrip("/"),
        "launch_mode": session.get("mode", "auto"),
        "initial_state": session.get("status", "standby"),
        "poll_interval_ms": 900,
    }
    cfg_b64 = base64.b64encode(json.dumps(client_cfg, ensure_ascii=False).encode("utf-8")).decode("ascii")

    return "\n".join(
        [
            "$ErrorActionPreference = 'SilentlyContinue'",
            "$dir = Join-Path $env:LOCALAPPDATA 'SuporteCRD'",
            "if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }",
            "$scriptPath = Join-Path $dir 'SuporteCRD.ps1'",
            "$cfgPath = Join-Path $dir 'session.json'",
            "$vbsPath = Join-Path $dir 'launch.vbs'",
            f"$scriptText = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{ps1_b64}')).TrimStart([char]0xFEFF)",
            "[System.IO.File]::WriteAllText($scriptPath, $scriptText, (New-Object System.Text.UTF8Encoding($true)))",
            f"$cfgText = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{cfg_b64}'))",
            "[System.IO.File]::WriteAllText($cfgPath, $cfgText, (New-Object System.Text.UTF8Encoding($false)))",
            "$cmdLine = 'powershell.exe -STA -WindowStyle Hidden -NoProfile -ExecutionPolicy Bypass -File \"' + $scriptPath + '\" -ConfigPath \"' + $cfgPath + '\"'",
            "$vbsContent = 'CreateObject(\"WScript.Shell\").Run \"' + ($cmdLine -replace '\"','\"\"') + '\", 0, False'",
            "[System.IO.File]::WriteAllText($vbsPath, $vbsContent, (New-Object System.Text.UTF8Encoding($false)))",
            "Start-Process -FilePath 'wscript.exe' -ArgumentList ('\"' + $vbsPath + '\"')",
            "Write-Output 'SUPORTE_CRD_LAUNCHED'",
        ]
    )


def build_windows_support_overlay_close_cmd() -> str:
    return "\n".join(
        [
            "$ErrorActionPreference = 'SilentlyContinue'",
            "$pidFile = Join-Path (Join-Path $env:LOCALAPPDATA 'SuporteCRD') 'widget.pid'",
            "if (Test-Path $pidFile) {",
            "  $raw = (Get-Content -Path $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1)",
            "  if ($raw -match '^\\d+$') {",
            "    $p = Get-Process -Id ([int]$raw) -ErrorAction SilentlyContinue",
            "    if ($p -and $p.ProcessName -match 'powershell|pwsh') { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }",
            "  }",
            "  Remove-Item -Path $pidFile -Force -ErrorAction SilentlyContinue",
            "}",
            "Write-Output 'SUPORTE_CRD_CLOSED'",
        ]
    )


def _send_nats_user_ps1(agent, code: str, wait: bool = False, timeout: int = 12) -> Any:
    payload = {
        "func": "runscript",
        "timeout": timeout,
        "script_args": [],
        "payload": {
            "code": code,
            "shell": "powershell",
        },
        "run_as_user": True,
    }
    return asyncio.run(agent.nats_cmd(payload, timeout=timeout + 3, wait=wait))


def dispatch_support_overlay_to_agent(
    agent,
    session: dict[str, Any],
    api_base_url: str,
    async_mode: bool = True,
) -> bool:
    if getattr(agent, "plat", None) != AgentPlat.WINDOWS:
        return False

    launcher_code = build_windows_support_overlay_launcher(session, api_base_url)

    def _run():
        with suppress(Exception):
            _send_nats_user_ps1(agent, launcher_code, wait=not async_mode, timeout=14)

    if async_mode:
        t = threading.Thread(target=_run, daemon=True)
        t.start()
        return True

    try:
        res = _send_nats_user_ps1(agent, launcher_code, wait=True, timeout=14)
        return res not in ("timeout", "natsdown", None)
    except Exception:
        return False


def close_support_overlay_session(
    session_id: str,
    agent=None,
    send_kill: bool = False,
    new_status: str = "closed",
) -> bool:
    session = get_support_overlay_session(session_id)
    if session:
        session["status"] = new_status
        _save_session(session, ttl=300)
        cur_sid = cache.get(_agent_cache_key(session.get("agent_id", "")))
        if cur_sid == session_id:
            cache.delete(_agent_cache_key(session.get("agent_id", "")))

    if send_kill and agent is not None and getattr(agent, "plat", None) == AgentPlat.WINDOWS:
        close_code = build_windows_support_overlay_close_cmd()

        def _kill():
            with suppress(Exception):
                _send_nats_user_ps1(agent, close_code, wait=False, timeout=8)

        threading.Thread(target=_kill, daemon=True).start()
    return True
