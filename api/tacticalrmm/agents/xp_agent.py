import io
import json
import os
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
XP_INSTALL_TOKEN_TTL = 60 * 60 * 24 * 30  # 30 days valid & persisted on disk for USB pen-drive deployments
XP_REMOTE_SESSION_TTL = 22  # auto-stops streaming if technician closes tab abruptly
XP_FRAME_TTL = 15
XP_CMD_TTL = 180
_XP_TOKENS_FILE = os.path.join(settings.BASE_DIR, "xp_install_tokens.json")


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


def _read_disk_install_tokens() -> dict[str, dict[str, Any]]:
    try:
        if not os.path.exists(_XP_TOKENS_FILE):
            return {}
        with open(_XP_TOKENS_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            return {}
        now_ts = time.time()
        return {
            str(k): v
            for k, v in data.items()
            if isinstance(v, dict) and float(v.get("expires_at") or 0) > now_ts
        }
    except Exception:
        return {}


def _write_disk_install_tokens(tokens: dict[str, dict[str, Any]]) -> None:
    tmp = f"{_XP_TOKENS_FILE}.tmp"
    with suppress(Exception):
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(tokens, fh, ensure_ascii=False)
        with suppress(Exception):
            os.chmod(tmp, 0o600)
        os.replace(tmp, _XP_TOKENS_FILE)


def create_xp_install_token(
    *,
    site_id: int,
    monitoring_type: str,
    description: str,
    created_by: str,
    explicit_token: str = "",
) -> str:
    token = str(explicit_token or "").strip() or secrets.token_urlsafe(32)
    now_ts = time.time()
    payload = {
        "site_id": int(site_id),
        "monitoring_type": "server" if str(monitoring_type).lower() == "server" else "workstation",
        "description": str(description or "").strip()[:220],
        "created_by": str(created_by or "TI").strip()[:80],
        "created_at": now_ts,
        "expires_at": now_ts + XP_INSTALL_TOKEN_TTL,
    }
    cache.set(_install_token_key(token), payload, timeout=XP_INSTALL_TOKEN_TTL)
    tokens = _read_disk_install_tokens()
    tokens[token] = payload
    _write_disk_install_tokens(tokens)
    return token


def get_xp_install_token_info(token: str) -> Optional[dict[str, Any]]:
    tok = str(token or "").strip()
    if not tok:
        return None
    data = cache.get(_install_token_key(tok))
    if isinstance(data, dict):
        return data
    tokens = _read_disk_install_tokens()
    disk_data = tokens.get(tok)
    if isinstance(disk_data, dict):
        rem = int(max(60, float(disk_data.get("expires_at") or (time.time() + 3600)) - time.time()))
        with suppress(Exception):
            cache.set(_install_token_key(tok), disk_data, timeout=rem)
        return disk_data
    return None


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


def _input_list_key(agent_id: str) -> str:
    return f":1:xp_agent:input_list:{agent_id}"


def _get_redis_client():
    try:
        inner = getattr(cache, "_cache", None)
        if inner is not None and hasattr(inner, "get_client"):
            return inner.get_client()
    except Exception:
        pass
    return None


def stop_xp_remote_session(agent_id: str) -> None:
    cache.delete(_remote_session_key(agent_id))
    cache.delete(_input_queue_key(agent_id))
    r = _get_redis_client()
    if r is not None:
        with suppress(Exception):
            r.delete(_input_list_key(agent_id))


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
    batch = [ev for ev in events[:60] if isinstance(ev, dict)]
    if not batch:
        return 0

    r = _get_redis_client()
    if r is not None:
        try:
            rkey = _input_list_key(agent_id)
            serialized = [json.dumps(ev, separators=(",", ":")) for ev in batch]
            pipe = r.pipeline()
            pipe.rpush(rkey, *serialized)
            pipe.ltrim(rkey, -120, -1)
            pipe.expire(rkey, XP_REMOTE_SESSION_TTL)
            res = pipe.execute()
            return int(res[0] or len(serialized))
        except Exception:
            pass

    key = _input_queue_key(agent_id)
    existing = cache.get(key)
    queue = list(existing) if isinstance(existing, list) else []
    queue.extend(batch)
    if len(queue) > 120:
        queue = queue[-120:]
    cache.set(key, queue, timeout=XP_REMOTE_SESSION_TTL)
    return len(queue)


def drain_xp_input_events(agent_id: str) -> list[dict[str, Any]]:
    r = _get_redis_client()
    if r is not None:
        try:
            rkey = _input_list_key(agent_id)
            pipe = r.pipeline(transaction=True)
            pipe.lrange(rkey, 0, -1)
            pipe.delete(rkey)
            raw_items = pipe.execute()[0] or []
            if raw_items:
                parsed: list[dict[str, Any]] = []
                for item in raw_items:
                    with suppress(Exception):
                        text = item.decode("utf-8") if isinstance(item, (bytes, bytearray)) else str(item)
                        obj = json.loads(text)
                        if isinstance(obj, dict):
                            parsed.append(obj)
                return parsed
            return []
        except Exception:
            pass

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


def build_xp_pendrive_scripts(
    *,
    api_base_url: str,
    client_name: str,
    site_name: str,
) -> dict[str, str]:
    """
    Generates Windows XP (SP2/SP3, Home/Pro, PT-BR/EN-US) batch scripts that work on ANY
    Windows XP system partition (%SystemDrive% = C:, D:, E:, F:, etc.) with zero hardcoded C:\\.
    """
    api_clean = str(api_base_url or "").rstrip("/")

    install_bat = "\r\n".join(
        [
            "@echo off",
            "setlocal",
            "title Instalador Suporte CRD - Windows XP (Qualquer Particao)",
            "echo ============================================================",
            "echo   SUPORTE CRD - INSTALADOR AGENTE WINDOWS XP (32-BIT)",
            f"echo   Cliente / Unidade: {client_name} / {site_name}",
            "echo ============================================================",
            "echo.",
            'set "SRC=%~dp0"',
            'set "SYSDRV=%SystemDrive%"',
            'if "%SYSDRV%"=="" set "SYSDRV=%SystemRoot:~0,2%"',
            'if "%SYSDRV%"=="" set "SYSDRV=C:"',
            'set "DST=%SYSDRV%\\SuporteCRD-XP"',
            "echo Particao do Windows XP detectada: %SYSDRV%",
            'if not exist "%SRC%SuporteCRD-XP.exe" (',
            "  echo ERRO: SuporteCRD-XP.exe nao encontrado nesta pasta!",
            "  echo Copie TODOS os arquivos da pasta juntos antes de executar.",
            "  pause",
            "  exit /b 1",
            ")",
            'if not exist "%SRC%config.json" (',
            "  echo ERRO: config.json nao encontrado nesta pasta!",
            "  pause",
            "  exit /b 1",
            ")",
            "echo.",
            "echo [1/6] Encerrando versao anterior (se existir)...",
            "taskkill /F /IM SuporteCRD-XP.exe >nul 2>&1",
            "tskill SuporteCRD-XP >nul 2>&1",
            "ping 127.0.0.1 -n 2 >nul",
            "echo [2/6] Preparando pasta de instalacao em %DST% ...",
            'if not exist "%DST%" mkdir "%DST%" >nul 2>&1',
            'echo ok > "%DST%\\_write_test.tmp" 2>nul',
            'if not exist "%DST%\\_write_test.tmp" (',
            '  echo Aviso: %DST% sem permissao de escrita. Usando pasta do usuario...',
            '  set "DST=%APPDATA%\\SuporteCRD-XP"',
            '  if not exist "%APPDATA%\\SuporteCRD-XP" mkdir "%APPDATA%\\SuporteCRD-XP" >nul 2>&1',
            ") else (",
            '  del /F /Q "%DST%\\_write_test.tmp" >nul 2>&1',
            ")",
            "echo       Pasta final: %DST%",
            "echo [3/6] Copiando binario e configuracao...",
            'del /F /Q "%DST%\\agent.log" >nul 2>&1',
            'copy /Y "%SRC%SuporteCRD-XP.exe" "%DST%\\SuporteCRD-XP.exe" >nul',
            "if errorlevel 1 (",
            "  echo ERRO: Falha ao copiar SuporteCRD-XP.exe para %DST%.",
            "  echo Dica: execute como Administrador ou use Executar_Direto_Do_PenDrive.bat",
            "  pause",
            "  exit /b 1",
            ")",
            'copy /Y "%SRC%config.json" "%DST%\\config.json" >nul',
            'if exist "%SRC%Desinstalar_Suporte_CRD_XP.bat" copy /Y "%SRC%Desinstalar_Suporte_CRD_XP.bat" "%DST%\\Desinstalar_Suporte_CRD_XP.bat" >nul',
            "echo [4/6] Liberando agente no Firewall do Windows XP...",
            'netsh firewall add allowedprogram "%DST%\\SuporteCRD-XP.exe" "Suporte CRD XP" ENABLE >nul 2>&1',
            'netsh advfirewall firewall add rule name="Suporte CRD XP" dir=out action=allow program="%DST%\\SuporteCRD-XP.exe" >nul 2>&1',
            "echo [5/6] Configurando inicializacao automatica no Windows XP...",
            'reg add "HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run" /v "SuporteCRD_XP" /t REG_SZ /d "\\"%DST%\\SuporteCRD-XP.exe\\"" /f >nul 2>&1',
            'reg add "HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run" /v "SuporteCRD_XP" /t REG_SZ /d "\\"%DST%\\SuporteCRD-XP.exe\\"" /f >nul 2>&1',
            'if exist "%ALLUSERSPROFILE%\\Menu Iniciar\\Programas\\Inicializar" echo CreateObject("WScript.Shell").Run Chr(34) ^& "%DST%\\SuporteCRD-XP.exe" ^& Chr(34), 0, False > "%ALLUSERSPROFILE%\\Menu Iniciar\\Programas\\Inicializar\\SuporteCRD_XP.vbs" 2>nul',
            'if exist "%ALLUSERSPROFILE%\\Start Menu\\Programs\\Startup" echo CreateObject("WScript.Shell").Run Chr(34) ^& "%DST%\\SuporteCRD-XP.exe" ^& Chr(34), 0, False > "%ALLUSERSPROFILE%\\Start Menu\\Programs\\Startup\\SuporteCRD_XP.vbs" 2>nul',
            'if exist "%USERPROFILE%\\Menu Iniciar\\Programas\\Inicializar" echo CreateObject("WScript.Shell").Run Chr(34) ^& "%DST%\\SuporteCRD-XP.exe" ^& Chr(34), 0, False > "%USERPROFILE%\\Menu Iniciar\\Programas\\Inicializar\\SuporteCRD_XP.vbs" 2>nul',
            'if exist "%USERPROFILE%\\Start Menu\\Programs\\Startup" echo CreateObject("WScript.Shell").Run Chr(34) ^& "%DST%\\SuporteCRD-XP.exe" ^& Chr(34), 0, False > "%USERPROFILE%\\Start Menu\\Programs\\Startup\\SuporteCRD_XP.vbs" 2>nul',
            "echo [6/6] Iniciando agente Suporte CRD XP e validando registro...",
            'start "" "%DST%\\SuporteCRD-XP.exe"',
            "echo       Aguardando comunicacao com o servidor (7 segundos)...",
            "ping 127.0.0.1 -n 8 >nul",
            'if exist "%DST%\\agent.log" (',
            '  findstr /I /C:"registrado com sucesso" /C:"ONLINE no painel" "%DST%\\agent.log" >nul 2>&1',
            "  if errorlevel 1 (",
            "    echo       Ainda conectando... aguardando mais 6 segundos...",
            "    ping 127.0.0.1 -n 7 >nul",
            "  )",
            ")",
            "echo.",
            "echo -------------------- LOG DO AGENTE --------------------",
            'if exist "%DST%\\agent.log" (',
            '  type "%DST%\\agent.log"',
            ") else (",
            "  echo (agent.log ainda nao foi criado - verifique se o antivirus bloqueou)",
            ")",
            "echo -------------------------------------------------------",
            "echo.",
            'findstr /I /C:"registrado com sucesso" /C:"ONLINE no painel" "%DST%\\agent.log" >nul 2>&1',
            "if not errorlevel 1 (",
            "  echo ============================================================",
            "  echo   SUCESSO! MAQUINA REGISTRADA E ONLINE NO SUPORTE CRD!",
            "  echo   Instalado em: %DST%",
            "  echo   Ja pode remover o pen drive com seguranca.",
            "  echo ============================================================",
            ") else (",
            "  echo ============================================================",
            "  echo   INSTALADO EM %DST%, MAS VERIFIQUE O LOG DE REDE ACIMA!",
            f"  echo   Servidor: {api_clean}",
            "  echo   O agente continuara tentando conectar automaticamente.",
            "  echo ============================================================",
            ")",
            "pause",
            "endlocal",
            "",
        ]
    )

    portable_bat = "\r\n".join(
        [
            "@echo off",
            "setlocal",
            "title Suporte CRD XP - Modo Portatil (Sem Alterar HD)",
            "echo ============================================================",
            "echo   SUPORTE CRD - MODO PORTATIL WINDOWS XP",
            "echo   (Use este modo se o HD do XP estiver congelado/somente leitura)",
            "echo ============================================================",
            'set "SRC=%~dp0"',
            'set "WORK=%TEMP%\\SuporteCRD-XP-Portatil"',
            "taskkill /F /IM SuporteCRD-XP.exe >nul 2>&1",
            "tskill SuporteCRD-XP >nul 2>&1",
            "ping 127.0.0.1 -n 2 >nul",
            'if not exist "%WORK%" mkdir "%WORK%" >nul 2>&1',
            'del /F /Q "%WORK%\\agent.log" >nul 2>&1',
            'copy /Y "%SRC%SuporteCRD-XP.exe" "%WORK%\\SuporteCRD-XP.exe" >nul',
            'copy /Y "%SRC%config.json" "%WORK%\\config.json" >nul',
            'netsh firewall add allowedprogram "%WORK%\\SuporteCRD-XP.exe" "Suporte CRD XP" ENABLE >nul 2>&1',
            'start "" "%WORK%\\SuporteCRD-XP.exe"',
            "echo Aguardando 7 segundos para confirmar registro...",
            "ping 127.0.0.1 -n 8 >nul",
            'if exist "%WORK%\\agent.log" type "%WORK%\\agent.log"',
            "echo.",
            "echo Agente portatil em execucao a partir de: %WORK%",
            "pause",
            "endlocal",
            "",
        ]
    )

    status_bat = "\r\n".join(
        [
            "@echo off",
            "setlocal",
            "title Diagnostico Suporte CRD - Windows XP",
            'set "SYSDRV=%SystemDrive%"',
            'if "%SYSDRV%"=="" set "SYSDRV=%SystemRoot:~0,2%"',
            'if "%SYSDRV%"=="" set "SYSDRV=C:"',
            'set "DST=%SYSDRV%\\SuporteCRD-XP"',
            'if not exist "%DST%\\SuporteCRD-XP.exe" if exist "%APPDATA%\\SuporteCRD-XP\\SuporteCRD-XP.exe" set "DST=%APPDATA%\\SuporteCRD-XP"',
            "echo ============================================================",
            "echo   DIAGNOSTICO DO AGENTE SUPORTE CRD - WINDOWS XP",
            "echo ============================================================",
            "echo Computador: %COMPUTERNAME% ^| Usuario: %USERNAME%",
            "echo Particao do Sistema: %SYSDRV% ^| Pasta do Agente: %DST%",
            "echo.",
            "echo --- Processo em execucao ---",
            'tasklist /FI "IMAGENAME eq SuporteCRD-XP.exe" 2>nul',
            "echo.",
            "echo --- Log do Agente ---",
            'if exist "%DST%\\agent.log" (',
            '  type "%DST%\\agent.log"',
            ") else (",
            "  echo Nenhum agent.log encontrado em %DST%.",
            ")",
            "echo.",
            "pause",
            "endlocal",
            "",
        ]
    )

    uninstall_bat = "\r\n".join(
        [
            "@echo off",
            "setlocal",
            "title Desinstalador Suporte CRD - Windows XP",
            'set "SYSDRV=%SystemDrive%"',
            'if "%SYSDRV%"=="" set "SYSDRV=%SystemRoot:~0,2%"',
            'if "%SYSDRV%"=="" set "SYSDRV=C:"',
            "echo Encerrando SuporteCRD-XP.exe...",
            "taskkill /F /IM SuporteCRD-XP.exe >nul 2>&1",
            "tskill SuporteCRD-XP >nul 2>&1",
            "ping 127.0.0.1 -n 2 >nul",
            'reg delete "HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run" /v "SuporteCRD_XP" /f >nul 2>&1',
            'reg delete "HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run" /v "SuporteCRD_XP" /f >nul 2>&1',
            'del /F /Q "%ALLUSERSPROFILE%\\Menu Iniciar\\Programas\\Inicializar\\SuporteCRD_XP.vbs" >nul 2>&1',
            'del /F /Q "%ALLUSERSPROFILE%\\Start Menu\\Programs\\Startup\\SuporteCRD_XP.vbs" >nul 2>&1',
            'del /F /Q "%USERPROFILE%\\Menu Iniciar\\Programas\\Inicializar\\SuporteCRD_XP.vbs" >nul 2>&1',
            'del /F /Q "%USERPROFILE%\\Start Menu\\Programs\\Startup\\SuporteCRD_XP.vbs" >nul 2>&1',
            'if exist "%SYSDRV%\\SuporteCRD-XP" rmdir /S /Q "%SYSDRV%\\SuporteCRD-XP" >nul 2>&1',
            'if exist "%APPDATA%\\SuporteCRD-XP" rmdir /S /Q "%APPDATA%\\SuporteCRD-XP" >nul 2>&1',
            "echo Suporte CRD XP removido com sucesso!",
            "pause",
            "endlocal",
            "",
        ]
    )

    readme_txt = "\r\n".join(
        [
            "SUPORTE CRD - INSTALACAO EM WINDOWS XP (QUALQUER PARTICAO)",
            "==========================================================",
            f"Cliente / Unidade: {client_name} / {site_name}",
            f"Servidor: {api_clean}",
            "",
            "PASSO A PASSO NO COMPUTADOR WINDOWS XP:",
            "1. Conecte este pen drive no computador Windows XP (funciona em C:, D:, E:, F: ou qualquer letra).",
            "2. Abra a pasta Agente-Windows-XP-SuporteCRD.",
            "3. De dois cliques em: Instalar_Suporte_CRD_XP.bat",
            "4. Aguarde ~7 segundos: o instalador detecta automaticamente a particao ativa do Windows XP,",
            "   libera o Firewall do XP, configura inicio automatico e mostra o log na tela.",
            "5. Quando aparecer 'SUCESSO! MAQUINA REGISTRADA E ONLINE NO SUPORTE CRD!', pressione qualquer tecla",
            "   e ja pode retirar o pen drive.",
            "",
            "MODO PORTATIL (OPCIONAL):",
            "- Se o HD do XP tiver protecao/DeepFreeze ou bloquear escrita na raiz, execute:",
            "  Executar_Direto_Do_PenDrive.bat",
            "",
            "OBSERVACOES:",
            "- Funciona em Windows XP SP2/SP3 (Home e Professional, PT-BR e EN-US, qualquer particao).",
            "- Nao precisa instalar .NET, atualizacoes de TLS nem MeshAgent.",
            "- O acesso remoto (Take Control) e o Terminal CMD funcionam direto no navegador do Suporte CRD.",
            "- Reexecutar o instalador na mesma maquina NAO cria duplicatas.",
            "- Para verificar o log a qualquer momento, execute: Verificar_Status_XP.bat",
            "",
        ]
    )

    return {
        "Instalar_Suporte_CRD_XP.bat": install_bat,
        "Executar_Direto_Do_PenDrive.bat": portable_bat,
        "Verificar_Status_XP.bat": status_bat,
        "Desinstalar_Suporte_CRD_XP.bat": uninstall_bat,
        "LEIA-ME.txt": readme_txt,
    }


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
    scripts = build_xp_pendrive_scripts(
        api_base_url=api_base_url,
        client_name=client_name,
        site_name=site_name,
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(str(bin_path), arcname="SuporteCRD-XP.exe")
        zf.writestr("config.json", cfg_json.encode("utf-8"))
        for fname, content in scripts.items():
            zf.writestr(fname, content.encode("cp1252", errors="replace"))
    return buf.getvalue()
