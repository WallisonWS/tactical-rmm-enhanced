import io
import json
import secrets
import time
import uuid
import zipfile
from contextlib import suppress
from pathlib import Path
from typing import Any, Optional

from django.conf import settings
from django.core.cache import cache

XP_AGENT_VERSION = "1.0.0"
XP_INSTALL_TOKEN_TTL = 60 * 60 * 24 * 7  # 7 days valid for USB pen-drive deployments
XP_REMOTE_SESSION_TTL = 22  # auto-stops streaming if technician closes tab abruptly
XP_FRAME_TTL = 15
XP_CMD_TTL = 180


def is_xp_native_agent(agent) -> bool:
    if agent is None:
        return False
    wmi = getattr(agent, "wmi_detail", None)
    if isinstance(wmi, dict) and bool(wmi.get("xp_native")):
        return True
    ver = str(getattr(agent, "version", "") or "").strip()
    mesh_id = str(getattr(agent, "mesh_node_id", "") or "").strip()
    goarch = str(getattr(agent, "goarch", "") or "").strip()
    os_name = str(getattr(agent, "operating_system", "") or "").lower()
    if ver == XP_AGENT_VERSION and not mesh_id and goarch == "386" and "xp" in os_name:
        return True
    return False


def _install_token_key(token: str) -> str:
    return f"xp_agent:install_token:{token}"


def _remote_session_key(agent_id: str) -> str:
    return f"xp_agent:remote:{agent_id}"


def _frame_meta_key(agent_id: str) -> str:
    return f"xp_agent:frame_meta:{agent_id}"


def _frame_bytes_key(agent_id: str) -> str:
    return f"xp_agent:frame_bytes:{agent_id}"


def _input_queue_key(agent_id: str) -> str:
    return f"xp_agent:input_q:{agent_id}"


def _cmd_queue_key(agent_id: str) -> str:
    return f"xp_agent:cmd_q:{agent_id}"


def _cmd_result_key(agent_id: str, cmd_id: str) -> str:
    return f"xp_agent:cmd_res:{agent_id}:{cmd_id}"


def create_xp_install_token(
    *,
    site_id: int,
    monitoring_type: str,
    description: str,
    created_by: str,
) -> str:
    token = secrets.token_urlsafe(32)
    payload = {
        "site_id": int(site_id),
        "monitoring_type": "server" if str(monitoring_type).lower() == "server" else "workstation",
        "description": str(description or "").strip()[:220],
        "created_by": str(created_by or "TI").strip()[:80],
        "created_at": time.time(),
    }
    cache.set(_install_token_key(token), payload, timeout=XP_INSTALL_TOKEN_TTL)
    return token


def get_xp_install_token_info(token: str) -> Optional[dict[str, Any]]:
    if not token:
        return None
    data = cache.get(_install_token_key(token.strip()))
    return data if isinstance(data, dict) else None


def resolve_xp_binary_path() -> Optional[Path]:
    candidates = [
        Path("/var/www/rmm/dist/agents/SuporteCRD-XP.exe"),
        Path(settings.BASE_DIR).parent.parent / "xp-agent" / "SuporteCRD-XP.exe",
        Path(settings.BASE_DIR) / "agents" / "xp_bin" / "SuporteCRD-XP.exe",
    ]
    for p in candidates:
        with suppress(Exception):
            if p.is_file() and p.stat().st_size > 100_000:
                return p
    return None


def build_xp_wmi_detail(telemetry: dict[str, Any]) -> dict[str, Any]:
    local_ips = [
        str(ip).strip()
        for ip in (telemetry.get("local_ips") or [])
        if str(ip).strip()
    ]
    cpu_name = str(telemetry.get("cpu_name") or "x86 Processor (Windows XP)").strip()
    try:
        cpu_cores = max(1, int(telemetry.get("cpu_cores") or 1))
    except (TypeError, ValueError):
        cpu_cores = 1
    make_str = str(telemetry.get("manufacturer") or "Estação Legada").strip()
    model_str = str(telemetry.get("model") or "Windows XP").strip()

    return {
        "xp_native": True,
        "cpu": [
            [
                {
                    "Name": cpu_name,
                    "NumberOfCores": cpu_cores,
                    "NumberOfLogicalProcessors": cpu_cores,
                }
            ]
        ],
        "network_config": [[{"IPAddress": local_ips}]] if local_ips else [],
        "comp_sys": [[{"Manufacturer": make_str, "Model": model_str}]],
        "graphics": [[{"Caption": "Windows XP Native GDI Display"}]],
        "ram_percent": int(telemetry.get("ram_percent") or 0),
        "screen_width": int(telemetry.get("screen_width") or 1024),
        "screen_height": int(telemetry.get("screen_height") or 768),
    }


def start_xp_remote_session(
    agent_id: str,
    technician: str,
    quality: int = 60,
    max_width: int = 1280,
) -> dict[str, Any]:
    q = max(30, min(90, int(quality or 60)))
    mw = max(640, min(1920, int(max_width or 1280)))
    sess = {
        "active": True,
        "technician": str(technician or "Equipe de TI")[:60],
        "quality": q,
        "max_width": mw,
        "updated_at": time.time(),
    }
    cache.set(_remote_session_key(agent_id), sess, timeout=XP_REMOTE_SESSION_TTL)
    return sess


def get_xp_remote_session(agent_id: str) -> Optional[dict[str, Any]]:
    data = cache.get(_remote_session_key(agent_id))
    if isinstance(data, dict) and data.get("active"):
        return data
    return None


def stop_xp_remote_session(agent_id: str) -> None:
    cache.delete(_remote_session_key(agent_id))
    cache.delete(_input_queue_key(agent_id))


def store_xp_frame(agent_id: str, jpeg_bytes: bytes, width: int, height: int) -> dict[str, Any]:
    prev = cache.get(_frame_meta_key(agent_id))
    seq = int(prev.get("seq", 0)) + 1 if isinstance(prev, dict) else 1
    meta = {
        "seq": seq,
        "width": max(1, int(width or 1024)),
        "height": max(1, int(height or 768)),
        "size": len(jpeg_bytes),
        "ts": time.time(),
    }
    cache.set(_frame_bytes_key(agent_id), jpeg_bytes, timeout=XP_FRAME_TTL)
    cache.set(_frame_meta_key(agent_id), meta, timeout=XP_FRAME_TTL)
    return meta


def get_xp_frame(agent_id: str) -> tuple[Optional[dict[str, Any]], Optional[bytes]]:
    meta = cache.get(_frame_meta_key(agent_id))
    if not isinstance(meta, dict):
        return None, None
    raw = cache.get(_frame_bytes_key(agent_id))
    if not isinstance(raw, (bytes, bytearray)):
        return meta, None
    return meta, bytes(raw)


def enqueue_xp_input_events(agent_id: str, events: list[dict[str, Any]]) -> int:
    if not events:
        return 0
    key = _input_queue_key(agent_id)
    existing = cache.get(key)
    queue = list(existing) if isinstance(existing, list) else []
    queue.extend(events[:40])
    if len(queue) > 80:
        queue = queue[-80:]
    cache.set(key, queue, timeout=XP_REMOTE_SESSION_TTL)
    return len(queue)


def drain_xp_input_events(agent_id: str) -> list[dict[str, Any]]:
    key = _input_queue_key(agent_id)
    existing = cache.get(key)
    if not isinstance(existing, list) or not existing:
        return []
    cache.delete(key)
    return existing


def enqueue_xp_cmd(agent_id: str, command: str) -> str:
    cmd_id = uuid.uuid4().hex[:12]
    key = _cmd_queue_key(agent_id)
    existing = cache.get(key)
    queue = list(existing) if isinstance(existing, list) else []
    queue.append({"id": cmd_id, "command": str(command or "").strip()[:1000]})
    if len(queue) > 20:
        queue = queue[-20:]
    cache.set(key, queue, timeout=XP_CMD_TTL)
    cache.set(
        _cmd_result_key(agent_id, cmd_id),
        {"done": False, "stdout": "", "stderr": "", "exit_code": None},
        timeout=XP_CMD_TTL,
    )
    return cmd_id


def drain_xp_cmds(agent_id: str) -> list[dict[str, str]]:
    key = _cmd_queue_key(agent_id)
    existing = cache.get(key)
    if not isinstance(existing, list) or not existing:
        return []
    cache.delete(key)
    return existing


def store_xp_cmd_result(agent_id: str, cmd_id: str, stdout: str, stderr: str, exit_code: int) -> None:
    cache.set(
        _cmd_result_key(agent_id, cmd_id),
        {
            "done": True,
            "stdout": str(stdout or "")[:32000],
            "stderr": str(stderr or "")[:16000],
            "exit_code": int(exit_code or 0),
        },
        timeout=XP_CMD_TTL,
    )


def get_xp_cmd_result(agent_id: str, cmd_id: str) -> Optional[dict[str, Any]]:
    data = cache.get(_cmd_result_key(agent_id, cmd_id))
    return data if isinstance(data, dict) else None


def build_xp_pendrive_zip(
    *,
    api_base_url: str,
    site_id: int,
    client_name: str,
    site_name: str,
    install_token: str,
    monitoring_type: str = "workstation",
    description: str = "",
) -> bytes:
    bin_path = resolve_xp_binary_path()
    if bin_path is None:
        raise FileNotFoundError(
            "Binário SuporteCRD-XP.exe não encontrado no servidor (/var/www/rmm/dist/agents/SuporteCRD-XP.exe)."
        )

    cfg_obj = {
        "api_url": str(api_base_url or "").rstrip("/"),
        "install_token": install_token,
        "site_id": int(site_id),
        "monitoring_type": "server" if str(monitoring_type).lower() == "server" else "workstation",
        "description": str(description or "").strip(),
    }
    cfg_json = json.dumps(cfg_obj, ensure_ascii=False, indent=2)

    install_bat = "\r\n".join(
        [
            "@echo off",
            "title Instalador Suporte CRD - Windows XP",
            "echo ========================================================",
            "echo   SUPORTE CRD - INSTALADOR AGENTE WINDOWS XP (32-BIT)",
            f"echo   Cliente / Unidade: {client_name} / {site_name}",
            "echo ========================================================",
            "echo.",
            'set "SRC=%~dp0"',
            'set "DST=C:\\SuporteCRD-XP"',
            "echo [1/4] Encerrando versao anterior (se existir)...",
            "taskkill /F /IM SuporteCRD-XP.exe >nul 2>&1",
            'if not exist "%DST%" mkdir "%DST%"',
            "echo [2/4] Copiando arquivos para C:\\SuporteCRD-XP ...",
            'copy /Y "%SRC%SuporteCRD-XP.exe" "%DST%\\SuporteCRD-XP.exe" >nul',
            "if errorlevel 1 (",
            "  echo ERRO: Nao foi possivel copiar SuporteCRD-XP.exe. Execute como Administrador!",
            "  pause",
            "  exit /b 1",
            ")",
            'copy /Y "%SRC%config.json" "%DST%\\config.json" >nul',
            'copy /Y "%SRC%Desinstalar_Suporte_CRD_XP.bat" "%DST%\\Desinstalar_Suporte_CRD_XP.bat" >nul',
            "echo [3/4] Configurando inicializacao automatica no Windows XP...",
            'reg add "HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run" /v "SuporteCRD_XP" /t REG_SZ /d "\\"C:\\SuporteCRD-XP\\SuporteCRD-XP.exe\\"" /f >nul 2>&1',
            'if errorlevel 1 reg add "HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run" /v "SuporteCRD_XP" /t REG_SZ /d "\\"C:\\SuporteCRD-XP\\SuporteCRD-XP.exe\\"" /f >nul 2>&1',
            "echo [4/4] Iniciando agente Suporte CRD XP em segundo plano...",
            'start "" "%DST%\\SuporteCRD-XP.exe"',
            "echo.",
            "echo ========================================================",
            "echo   INSTALACAO CONCLUIDA COM SUCESSO!",
            "echo   Aguarde 5 segundos e verifique o PC ONLINE no painel",
            "echo   Suporte CRD. Log em: C:\\SuporteCRD-XP\\agent.log",
            "echo ========================================================",
            "pause",
            "",
        ]
    )

    uninstall_bat = "\r\n".join(
        [
            "@echo off",
            "title Desinstalador Suporte CRD - Windows XP",
            "echo Encerrando SuporteCRD-XP.exe...",
            "taskkill /F /IM SuporteCRD-XP.exe >nul 2>&1",
            'reg delete "HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run" /v "SuporteCRD_XP" /f >nul 2>&1',
            'reg delete "HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run" /v "SuporteCRD_XP" /f >nul 2>&1',
            'if exist "C:\\SuporteCRD-XP" rmdir /S /Q "C:\\SuporteCRD-XP" >nul 2>&1',
            "echo Suporte CRD XP removido com sucesso!",
            "pause",
            "",
        ]
    )

    readme_txt = "\r\n".join(
        [
            "SUPORTE CRD — INSTALACAO EM WINDOWS XP (PEN DRIVE)",
            "===================================================",
            f"Cliente / Unidade: {client_name} / {site_name}",
            f"Servidor: {api_base_url}",
            "",
            "PASSO A PASSO NO COMPUTADOR WINDOWS XP:",
            "1. Extraia TODOS os arquivos deste ZIP para uma pasta (ex.: no pen drive ou Area de Trabalho).",
            "2. De dois cliques em: Instalar_Suporte_CRD_XP.bat",
            "3. Aguarde a mensagem 'INSTALACAO CONCLUIDA COM SUCESSO!' e pressione qualquer tecla.",
            "4. Em ate 5 segundos a maquina ja aparece ONLINE no seu painel Suporte CRD!",
            "",
            "OBSERVACOES:",
            "- Nao precisa instalar .NET, atualizacoes de TLS nem MeshAgent.",
            "- O acesso remoto (Take Control) e o Terminal CMD funcionam direto pelo navegador.",
            "- Para desinstalar depois, execute C:\\SuporteCRD-XP\\Desinstalar_Suporte_CRD_XP.bat",
            "",
        ]
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(str(bin_path), arcname="SuporteCRD-XP.exe")
        zf.writestr("config.json", cfg_json.encode("utf-8"))
        zf.writestr("Instalar_Suporte_CRD_XP.bat", install_bat.encode("cp1252", errors="replace"))
        zf.writestr("Desinstalar_Suporte_CRD_XP.bat", uninstall_bat.encode("cp1252", errors="replace"))
        zf.writestr("LEIA-ME.txt", readme_txt.encode("cp1252", errors="replace"))
    return buf.getvalue()
