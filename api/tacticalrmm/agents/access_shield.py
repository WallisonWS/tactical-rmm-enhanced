"""
High-Availability Access Shield & Mass Recovery Engine for Tactical RMM + Mesh Agent.

Solves all systemic causes of 'Overdue' (red signal) and 'Mesh Desconectado' across Windows fleets:
  1. Removes accidental 'Modo Banco Temporário' (Manual/Stopped Mesh Agent) and restores Automatic start.
  2. Configures infinite Windows Service failure recovery (sc.exe failure reset= 0) on both tacticalrmm & Mesh Agent.
  3. Adds Windows Defender path/process exclusions + Windows Firewall outbound TCP 443 allow rules.
  4. Detects & restarts zombie/stuck NATS WebSocket connections (when server TCP 443 IS reachable).
  5. Installs a lightweight permanent local Scheduled Task ('TacticalRMM_HA_Watchdog', every 5 min + on Startup).
  6. Recovers ALREADY-RED (Overdue / Offline) AD workstations over LAN via WinRM / SMB ADMIN$ + SchTasks / WMI-DCOM
     and returns exact per-PC root-cause diagnostics without creating duplicate agents.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import re
from contextlib import suppress
from datetime import timedelta
from typing import Any

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from django.utils import timezone as djangotime
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from agents.models import Agent
from agents.utils import (
    clear_agent_mesh_pause_record,
    get_mesh_pause_map,
    set_agent_mesh_pause_record,
)
from agents.xp_agent import is_xp_native_agent
from core.mesh_utils import get_all_mesh_nodes_live_map
from core.tasks import sync_mesh_perms_task
from core.utils import (
    get_mesh_ws_url,
    send_commands_batch_with_mesh,
)
from logs.models import AuditLog
from tacticalrmm.constants import (
    AGENT_DEFER,
    AGENT_STATUS_OFFLINE,
    AGENT_STATUS_ONLINE,
    AGENT_STATUS_OVERDUE,
    AgentPlat,
    AuditActionType,
)
from tacticalrmm.helpers import notify_error
from tacticalrmm.permissions import _has_perm, _has_perm_on_agent
from tacticalrmm.utils import reload_nats


WINDOWS_HA_WATCHDOG_PS1 = r"""# TacticalRMM + Mesh Agent High-Availability Watchdog v3 (runs every 5 min + Startup as SYSTEM)
$ErrorActionPreference = 'Continue'
$ProgData = 'C:\ProgramData\TacticalRMM'
$LogFile = "$ProgData\ha-watchdog.log"
$TacCooldownFile = "$ProgData\ha-watchdog-tac-cd.txt"
$MeshCooldownFile = "$ProgData\ha-watchdog-mesh-cd.txt"
$RegBackupFile = "$ProgData\agent-reg-backup.json"
$RegPath = 'HKLM:\SOFTWARE\TacticalRMM'

function Write-WdLog([string]$msg) {
    try {
        if (-not (Test-Path $ProgData)) { New-Item -Path $ProgData -ItemType Directory -Force | Out-Null }
        if ((Test-Path $LogFile) -and ((Get-Item $LogFile -ErrorAction SilentlyContinue).Length -gt 262144)) {
            Move-Item -Path $LogFile -Destination "$ProgData\ha-watchdog.old.log" -Force -ErrorAction SilentlyContinue
        }
        $ts = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
        Add-Content -Path $LogFile -Value "[$ts] $msg" -Encoding UTF8 -ErrorAction SilentlyContinue
    } catch {}
}

function Ensure-RegKeySafe([string]$path) {
    if (-not (Test-Path $path)) {
        New-Item -Path $path -Force -ErrorAction SilentlyContinue | Out-Null
    }
}

function Save-RegBackup($regObj) {
    try {
        if (-not ($regObj -and $regObj.AgentID -and $regObj.BaseURL -and $regObj.Token)) { return }
        if (-not (Test-Path $ProgData)) { New-Item -Path $ProgData -ItemType Directory -Force | Out-Null }
        $snap = [pscustomobject]@{
            AgentID = [string]$regObj.AgentID
            AgentPK = [string]$regObj.AgentPK
            BaseURL = [string]$regObj.BaseURL
            ApiURL = [string]$regObj.ApiURL
            Token = [string]$regObj.Token
            MeshDir = if ($regObj.MeshDir) { [string]$regObj.MeshDir } else { '' }
        }
        $newJson = $snap | ConvertTo-Json -Compress
        $curJson = ''
        if (Test-Path $RegBackupFile) {
            $curJson = [System.IO.File]::ReadAllText($RegBackupFile, [System.Text.Encoding]::UTF8).Trim()
        }
        if ($curJson -ne $newJson) {
            [System.IO.File]::WriteAllText($RegBackupFile, $newJson, (New-Object System.Text.UTF8Encoding($false)))
            & icacls.exe "$RegBackupFile" /inheritance:r /grant:r "*S-1-5-18:(F)" "*S-1-5-32-544:(F)" 2>$null | Out-Null
        }
    } catch {}
}

function Restore-RegFromBackup() {
    if (-not (Test-Path $RegBackupFile)) { return $false }
    try {
        $raw = [System.IO.File]::ReadAllText($RegBackupFile, [System.Text.Encoding]::UTF8)
        if (-not $raw) { return $false }
        $bk = $raw | ConvertFrom-Json
        if (-not ($bk -and $bk.AgentID -and $bk.BaseURL -and $bk.Token)) { return $false }
        Ensure-RegKeySafe $RegPath
        $cur = Get-ItemProperty -Path $RegPath -ErrorAction SilentlyContinue
        $changed = $false
        foreach ($kv in @(
            @('BaseURL', [string]$bk.BaseURL),
            @('ApiURL', [string]$bk.ApiURL),
            @('AgentID', [string]$bk.AgentID),
            @('AgentPK', [string]$bk.AgentPK),
            @('Token', [string]$bk.Token),
            @('MeshDir', [string]$bk.MeshDir)
        )) {
            $kName = $kv[0]; $kVal = $kv[1]
            if ($kVal -and (-not ($cur -and $cur.$kName))) {
                Set-ItemProperty -Path $RegPath -Name $kName -Value $kVal -Type String -Force -ErrorAction SilentlyContinue
                $changed = $true
            }
        }
        if ($changed) { Write-WdLog "Registro TacticalRMM estava incompleto -> restaurado do backup local (AgentID=$($bk.AgentID))" }
        return $changed
    } catch {
        return $false
    }
}

function Test-TcpQuick([string]$targetHost, [int]$port, [int]$ms) {
    if (-not $targetHost) { return $false }
    $c = New-Object System.Net.Sockets.TcpClient
    try {
        $ar = $c.BeginConnect($targetHost, $port, $null, $null)
        if ($ar.AsyncWaitHandle.WaitOne($ms, $false)) {
            $c.EndConnect($ar)
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        try { $c.Close() } catch {}
    }
}

function Test-CooldownReady([string]$path, [int]$minutes) {
    if (-not (Test-Path $path)) { return $true }
    try {
        $age = ((Get-Date) - (Get-Item $path).LastWriteTime).TotalMinutes
        return ($age -ge $minutes)
    } catch {
        return $true
    }
}

function Touch-Cooldown([string]$path) {
    try { Set-Content -Path $path -Value (Get-Date -Format 'o') -Encoding ASCII -Force } catch {}
}

function Test-ProcTcpEstablished([string]$procName, [int[]]$ports) {
    try {
        $pids = @(Get-Process -Name $procName -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)
        if (-not $pids.Count) { return $false }
        if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
            $conns = Get-NetTCPConnection -State Established -ErrorAction SilentlyContinue | Where-Object {
                ($pids -contains $_.OwningProcess) -and ($ports -contains $_.RemotePort)
            }
            return (@($conns).Count -gt 0)
        }
        $ns = & netstat.exe -ano 2>$null
        foreach ($line in $ns) {
            if ($line -match 'ESTABLISHED\s+(\d+)\s*$') {
                $pidFound = [int]$Matches[1]
                if ($pids -contains $pidFound) {
                    foreach ($p in $ports) {
                        if ($line -match ":$p\s+") { return $true }
                    }
                }
            }
        }
        return $false
    } catch {
        return $true
    }
}

function Ensure-SvcHealthy([string]$svcName, [string]$procPattern) {
    $svc = Get-Service -Name $svcName -ErrorAction SilentlyContinue
    if (-not $svc) { return 'Missing' }
    & sc.exe config "$svcName" start= auto 2>$null | Out-Null
    & sc.exe failure "$svcName" reset= 0 actions= restart/5000/restart/15000/restart/30000 2>$null | Out-Null
    & sc.exe failureflag "$svcName" 1 2>$null | Out-Null
    if ($svc.Status -ne 'Running') {
        $w = Get-CimInstance Win32_Service -Filter "Name='$svcName'" -ErrorAction SilentlyContinue
        if ($svc.Status -in @('StopPending','StartPending','PausePending')) {
            if ($w -and $w.ProcessId -gt 0) { Stop-Process -Id $w.ProcessId -Force -ErrorAction SilentlyContinue }
            if ($procPattern) { Stop-Process -Name $procPattern -Force -ErrorAction SilentlyContinue }
            Start-Sleep -Seconds 2
        }
        Start-Service -Name $svcName -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
        $svc = Get-Service -Name $svcName -ErrorAction SilentlyContinue
        Write-WdLog "Servico '$svcName' estava parado -> iniciado (Status: $($svc.Status))"
    }
    return [string]$svc.Status
}

function Restart-TacClean([string]$reason) {
    Write-WdLog $reason
    try {
        Restart-Service -Name 'tacticalrmm' -Force -ErrorAction Stop
    } catch {
        Stop-Process -Name 'tacticalrmm' -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
        Start-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue
    }
}

# 0. Self-heal registry from local backup if AgentID/BaseURL/Token were ever cleared
$reg = Get-ItemProperty -Path $RegPath -ErrorAction SilentlyContinue
$regWasRestored = $false
if (-not ($reg -and $reg.AgentID -and $reg.BaseURL -and $reg.Token)) {
    $regWasRestored = Restore-RegFromBackup
    if ($regWasRestored) {
        $reg = Get-ItemProperty -Path $RegPath -ErrorAction SilentlyContinue
    }
}
if (-not ($reg -and $reg.AgentID)) { exit 0 }
Save-RegBackup $reg

$baseUrl = ''
if ($reg.BaseURL) {
    $baseUrl = ([string]$reg.BaseURL).Trim().TrimEnd('/')
} elseif ($reg.ApiURL) {
    $rawApi = ([string]$reg.ApiURL).Trim().TrimEnd('/')
    $baseUrl = if ($rawApi -match '^https?://') { $rawApi } else { "https://$rawApi" }
}
$apiHost = ''
if ($reg.ApiURL) {
    $apiHost = ([string]$reg.ApiURL -replace '^https?://', '' -replace '/.*$', '' -replace ':\d+$', '').Trim()
} elseif ($baseUrl) {
    $apiHost = ($baseUrl -replace '^https?://', '' -replace '/.*$', '' -replace ':\d+$', '').Trim()
}

# 1. Always keep tacticalrmm running and configured for infinite failure recovery
$tacStatus = Ensure-SvcHealthy 'tacticalrmm' 'tacticalrmm*'
if ($regWasRestored) {
    Touch-Cooldown $TacCooldownFile
    Restart-TacClean "Registro restaurado do backup local -> reiniciando tacticalrmm para reconectar..."
}

# 2. Server-verified health check (eliminates blind guessing on zombie TCP sockets or hung WMI goroutines!)
$srvStatus = $null
$serverSaysOverdue = $false
$srvMeshProtected = $false
$srvSecs = 0
$apiReachable = $false
if ($apiHost -and (Test-TcpQuick $apiHost 443 2000)) {
    $apiReachable = $true
    if ($baseUrl -and $reg.Token) {
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            $srvStatus = Invoke-RestMethod -Uri "$baseUrl/api/v3/ha-status/" -Method Get -Headers @{ Authorization = "Token $($reg.Token)" } -TimeoutSec 6 -ErrorAction Stop
            if ($srvStatus) {
                $srvSecs = [int]$srvStatus.seconds_since_seen
                $srvMeshProtected = [bool]$srvStatus.mesh_protected
                if ([bool]$srvStatus.overdue -and $srvSecs -ge 240) {
                    $serverSaysOverdue = $true
                }
            }
        } catch {}
    }
}

# 3. Keep Mesh Agent running ONLY when NOT in banking pause ('permanent'/'temporary') or Disabled or server-protected
$pauseMode = ([string]$reg.MeshPauseMode).Trim().ToLower()
$meshWmi = Get-CimInstance Win32_Service -Filter "Name='Mesh Agent'" -ErrorAction SilentlyContinue
$isMeshProtected = ($pauseMode -in @('permanent', 'temporary')) -or ($meshWmi -and $meshWmi.StartMode -eq 'Disabled') -or $srvMeshProtected
$meshExe = $null
$meshCands = @()
if ($reg.MeshDir) { $meshCands += (Join-Path $reg.MeshDir 'MeshAgent.exe') }
$meshCands += (Join-Path $env:ProgramFiles 'Mesh Agent\MeshAgent.exe')
if (${env:ProgramFiles(x86)}) { $meshCands += (Join-Path ${env:ProgramFiles(x86)} 'Mesh Agent\MeshAgent.exe') }
foreach ($mc in $meshCands) { if ($mc -and (Test-Path $mc)) { $meshExe = $mc; break } }

if (-not $isMeshProtected) {
    $meshSvc = Get-Service -Name 'Mesh Agent' -ErrorAction SilentlyContinue
    if ((-not $meshSvc) -or (-not $meshExe)) {
        $tacExe = 'C:\Program Files\TacticalAgent\tacticalrmm.exe'
        if ((Test-Path $tacExe) -and (Test-CooldownReady $MeshCooldownFile 15)) {
            Touch-Cooldown $MeshCooldownFile
            Write-WdLog "Mesh Agent ausente (svc=$([bool]$meshSvc), bin=$([bool]$meshExe)) -> executando recovermesh..."
            & $tacExe -m recovermesh 2>&1 | Out-Null
            Start-Sleep -Seconds 3
        }
    }
    $null = Ensure-SvcHealthy 'Mesh Agent' 'MeshAgent*'
}

# 4. Restart stuck/overdue tacticalrmm or disconnected Mesh Agent ONLY when API server TCP 443 is reachable
if ($apiReachable) {
    $tacProc = Get-Process -Name 'tacticalrmm' -ErrorAction SilentlyContinue | Select-Object -First 1
    $tacAgeMin = 99
    if ($tacProc) {
        try { $tacAgeMin = ((Get-Date) - $tacProc.StartTime).TotalMinutes } catch { $tacAgeMin = 99 }
    }
    $tacHasTcp = Test-ProcTcpEstablished 'tacticalrmm' @(443, 4222)
    $logStuck = $false
    $agentLog = 'C:\Program Files\TacticalAgent\agent.log'
    if (Test-Path $agentLog) {
        try {
            $tail = @(Get-Content -Path $agentLog -Tail 6 -ErrorAction SilentlyContinue)
            if ($tail.Count -ge 4) {
                $errCnt = @($tail | Where-Object { $_ -match 'RECONNECTING|stale connection|NATS disconnected|outbound buffer limit|Authorization Violation' }).Count
                if ($errCnt -ge 4) {
                    $logAge = ((Get-Date) - (Get-Item $agentLog).LastWriteTime).TotalMinutes
                    if ($logAge -le 6) { $logStuck = $true }
                }
            }
        } catch {}
    }

    if ($tacStatus -eq 'Running' -and $tacAgeMin -ge 2.5 -and ($serverSaysOverdue -or (-not $tacHasTcp) -or $logStuck)) {
        if (Test-CooldownReady $TacCooldownFile 10) {
            Touch-Cooldown $TacCooldownFile
            Restart-TacClean "Auto-cura NATS disparada (serverOverdue=$serverSaysOverdue, secs=$srvSecs, tcp=$tacHasTcp, logStuck=$logStuck, api=$apiHost OK) -> reiniciando tacticalrmm..."
        }
    }

    if (-not $isMeshProtected) {
        $meshProc = Get-Process -Name 'MeshAgent' -ErrorAction SilentlyContinue | Select-Object -First 1
        $meshAgeMin = 99
        if ($meshProc) {
            try { $meshAgeMin = ((Get-Date) - $meshProc.StartTime).TotalMinutes } catch { $meshAgeMin = 99 }
        }
        $meshHasTcp = Test-ProcTcpEstablished 'MeshAgent' @(443)
        if ($meshProc -and $meshAgeMin -ge 3 -and (-not $meshHasTcp)) {
            if (Test-CooldownReady $MeshCooldownFile 10) {
                Touch-Cooldown $MeshCooldownFile
                Write-WdLog "MeshAgent sem sessao TCP 443 ativa (api=$apiHost OK) -> reiniciando Mesh Agent..."
                try {
                    Restart-Service -Name 'Mesh Agent' -Force -ErrorAction Stop
                } catch {
                    Stop-Process -Name 'MeshAgent*' -Force -ErrorAction SilentlyContinue
                    Start-Sleep -Seconds 2
                    Start-Service -Name 'Mesh Agent' -ErrorAction SilentlyContinue
                }
            }
        }
    }
}
"""


_SAFE_CMD_VAL_RE = re.compile(r"^[A-Za-z0-9._:/-]+$")


def _resolve_agent_api_urls() -> tuple[str, str]:
    """Resolve (base_url, api_host) dynamically from settings.ALLOWED_HOSTS."""
    api_host = ""
    for candidate in getattr(settings, "ALLOWED_HOSTS", []) or []:
        val = str(candidate or "").strip()
        if not val or val in ("*", "localhost", "127.0.0.1", "::1"):
            continue
        cleaned = re.sub(r"^https?://", "", val, flags=re.IGNORECASE).split("/")[0].split(":")[0].strip()
        if cleaned:
            api_host = cleaned
            break
    if not api_host:
        return "", ""
    return f"https://{api_host}", api_host


def _build_agent_reg_payloads(agents: list[Agent]) -> dict[str, dict[str, str]]:
    """
    Batch-fetches exact HKLM\\SOFTWARE\\TacticalRMM values (BaseURL, ApiURL, AgentID, AgentPK, Token)
    for existing agents in ONE SQL query so wiped registries self-heal with ZERO duplicate agents.
    """
    if not agents:
        return {}
    base_url, api_host = _resolve_agent_api_urls()
    if not base_url or not api_host:
        return {}

    tok_map: dict[str, str] = {}
    with suppress(Exception):
        for aid, key in Token.objects.filter(
            user__agent__in=agents
        ).values_list("user__agent__agent_id", "key"):
            if aid and key:
                tok_map[str(aid)] = str(key)

    payloads: dict[str, dict[str, str]] = {}
    for ag in agents:
        tok = tok_map.get(ag.agent_id, "")
        if not tok:
            continue
        payloads[ag.agent_id] = {
            "base_url": base_url,
            "api_url": api_host,
            "agent_id": str(ag.agent_id),
            "agent_pk": str(ag.pk),
            "token": tok,
        }
    return payloads


def _build_mesh_reg_restore_cmd(reg_info: dict[str, str] | None) -> str:
    """
    Builds a compact native cmd.exe (shell=1) command for MeshCentral runcommands that:
      1. Restores HKLM\\SOFTWARE\\TacticalRMM (BaseURL, ApiURL, AgentID, AgentPK, Token) safely via reg add /reg:64
         (NEVER wipes existing registry values, NEVER creates duplicate agents).
      2. Hardens tacticalrmm service (start=auto, infinite failure recovery) and cleanly restarts tacticalrmm.
    """
    parts: list[str] = []
    if isinstance(reg_info, dict):
        reg_pairs = [
            ("BaseURL", str(reg_info.get("base_url") or "")),
            ("ApiURL", str(reg_info.get("api_url") or "")),
            ("AgentID", str(reg_info.get("agent_id") or "")),
            ("AgentPK", str(reg_info.get("agent_pk") or "")),
            ("Token", str(reg_info.get("token") or "")),
        ]
        if all(v and _SAFE_CMD_VAL_RE.match(v) for _, v in reg_pairs):
            for k, v in reg_pairs:
                parts.append(
                    f'reg add "HKLM\\SOFTWARE\\TacticalRMM" /v {k} /t REG_SZ /d "{v}" /f /reg:64 >nul 2>&1'
                )
    parts.extend(
        [
            "sc config tacticalrmm start= auto >nul 2>&1",
            "sc failure tacticalrmm reset= 0 actions= restart/5000/restart/15000/restart/30000 >nul 2>&1",
            "net stop tacticalrmm /y >nul 2>&1",
            "taskkill /F /IM tacticalrmm.exe >nul 2>&1",
            "net start tacticalrmm >nul 2>&1",
        ]
    )
    return " & ".join(parts)


class AgentHAWatchdogStatusView(APIView):
    """
    GET /api/v3/ha-status/ -> Authenticated with the agent's own DRF Token.
    Allows local Watchdog v3 to verify whether the server sees this machine as Overdue/Offline
    while HTTPS 443 is reachable (eliminating blind zombie-socket guesswork) and confirms banking protection.
    """

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request) -> Response:
        agent = get_object_or_404(
            Agent.objects.defer(*AGENT_DEFER),
            user=request.user,
        )
        now = djangotime.now()
        secs = (
            int((now - agent.last_seen).total_seconds())
            if agent.last_seen
            else 999999
        )
        pause_map = get_mesh_pause_map()
        return Response(
            {
                "agent_id": agent.agent_id,
                "status": agent.status,
                "overdue": agent.status != AGENT_STATUS_ONLINE,
                "seconds_since_seen": secs,
                "mesh_protected": agent.agent_id in pause_map,
            }
        )


def build_windows_ha_shield_ps1(
    *,
    keep_mesh_paused: bool = False,
    force_unpause_mesh: bool = False,
    disable_sleep: bool = True,
    result_json_path: str = "",
    reinstall_b64: str = "",
    reg_restore: dict[str, str] | None = None,
    force_restart_tac: bool = False,
) -> str:
    """
    Build an idempotent, zero-duplicate PowerShell script that:
      - Safely restores missing HKLM\\SOFTWARE\\TacticalRMM values (BaseURL/ApiURL/AgentID/AgentPK/Token)
        WITHOUT ever wiping existing registry values or creating duplicate agents
      - Saves an ACL-protected local backup (SYSTEM + Administrators only) for Watchdog v3 self-healing
      - Hardens Defender exclusions, Firewall TCP 443 allow rules, and AC sleep policy
      - Restores Automatic start + infinite sc.exe failure recovery on both services
      - Strictly respects 'Mesh Desativado' (keep_mesh_paused / permanent / Disabled) for banking PCs
      - Recovers missing/broken Mesh Agent + syncs live MeshNodeID
      - Installs the permanent 5-minute + Startup server-verified Watchdog v3 ('TacticalRMM_HA_Watchdog')
      - Outputs structured JSON ('SHIELD_JSON:...') and optionally saves it to result_json_path
    """
    wd_b64 = base64.b64encode(WINDOWS_HA_WATCHDOG_PS1.encode("utf-8")).decode("ascii")
    keep_str = "$true" if keep_mesh_paused else "$false"
    force_str = "$true" if force_unpause_mesh else "$false"
    sleep_str = "$true" if disable_sleep else "$false"
    force_tac_str = "$true" if force_restart_tac else "$false"
    res_path_esc = result_json_path.replace("'", "''")
    reinst_esc = reinstall_b64.replace("'", "''")
    reg_restore_b64 = (
        base64.b64encode(json.dumps(reg_restore, ensure_ascii=False).encode("utf-8")).decode("ascii")
        if isinstance(reg_restore, dict) and reg_restore.get("agent_id")
        else ""
    )

    return f"""[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Continue'
$KeepMeshPaused = {keep_str}
$ForceUnpause = {force_str}
$DisableSleep = {sleep_str}
$ForceRestartTac = {force_tac_str}
$ResultJsonPath = '{res_path_esc}'
$ReinstallB64 = '{reinst_esc}'
$RegRestoreB64 = '{reg_restore_b64}'
$WatchdogB64 = '{wd_b64}'
$RegPath = 'HKLM:\\SOFTWARE\\TacticalRMM'

$causes = New-Object System.Collections.ArrayList
$fixes = New-Object System.Collections.ArrayList

function Ensure-RegKeySafe([string]$path) {{
    if (-not (Test-Path $path)) {{
        New-Item -Path $path -Force -ErrorAction SilentlyContinue | Out-Null
    }}
}}

function Test-TcpQuick([string]$targetHost, [int]$port, [int]$ms) {{
    if (-not $targetHost) {{ return $false }}
    $c = New-Object System.Net.Sockets.TcpClient
    try {{
        $ar = $c.BeginConnect($targetHost, $port, $null, $null)
        if ($ar.AsyncWaitHandle.WaitOne($ms, $false)) {{
            $c.EndConnect($ar)
            return $true
        }}
        return $false
    }} catch {{
        return $false
    }} finally {{
        try {{ $c.Close() }} catch {{}}
    }}
}}

function Test-ProcTcp([string]$procName, [int[]]$ports) {{
    try {{
        $pids = @(Get-Process -Name $procName -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)
        if (-not $pids.Count) {{ return $false }}
        if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {{
            $conns = Get-NetTCPConnection -State Established -ErrorAction SilentlyContinue | Where-Object {{
                ($pids -contains $_.OwningProcess) -and ($ports -contains $_.RemotePort)
            }}
            return (@($conns).Count -gt 0)
        }}
        $ns = & netstat.exe -ano 2>$null
        foreach ($line in $ns) {{
            if ($line -match 'ESTABLISHED\\s+(\\d+)\\s*$') {{
                $pidFound = [int]$Matches[1]
                if ($pids -contains $pidFound) {{
                    foreach ($p in $ports) {{
                        if ($line -match ":$p\\s+") {{ return $true }}
                    }}
                }}
            }}
        }}
        return $false
    }} catch {{
        return $false
    }}
}}

# 0. Check & restore wiped/incomplete HKLM:\\SOFTWARE\\TacticalRMM BEFORE inspecting agent health (ZERO duplicates!)
$regRestoreObj = $null
if ($RegRestoreB64) {{
    try {{ $regRestoreObj = ([System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($RegRestoreB64))) | ConvertFrom-Json }} catch {{}}
}}
if ((-not $regRestoreObj) -and $env:TRMM_REG_RESTORE_B64) {{
    try {{ $regRestoreObj = ([System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:TRMM_REG_RESTORE_B64))) | ConvertFrom-Json }} catch {{}}
}}
$lanRegFile = 'C:\\Windows\\Temp\\trmm-reg-restore.json'
if ((-not $regRestoreObj) -and (Test-Path -LiteralPath $lanRegFile)) {{
    try {{
        $rawRf = [System.IO.File]::ReadAllText($lanRegFile, [System.Text.Encoding]::UTF8)
        if ($rawRf) {{ $regRestoreObj = $rawRf | ConvertFrom-Json }}
    }} catch {{}}
    Remove-Item -LiteralPath $lanRegFile -Force -ErrorAction SilentlyContinue
}}

$reg = Get-ItemProperty -Path $RegPath -ErrorAction SilentlyContinue
$regRestored = $false
if ($regRestoreObj -and $regRestoreObj.agent_id -and $regRestoreObj.base_url -and $regRestoreObj.token) {{
    Ensure-RegKeySafe $RegPath
    $reg = Get-ItemProperty -Path $RegPath -ErrorAction SilentlyContinue
    foreach ($kv in @(
        @('BaseURL', [string]$regRestoreObj.base_url),
        @('ApiURL', [string]$regRestoreObj.api_url),
        @('AgentID', [string]$regRestoreObj.agent_id),
        @('AgentPK', [string]$regRestoreObj.agent_pk),
        @('Token', [string]$regRestoreObj.token)
    )) {{
        $kName = $kv[0]; $kVal = $kv[1]
        if ($kVal -and (-not ($reg -and $reg.$kName))) {{
            Set-ItemProperty -Path $RegPath -Name $kName -Value $kVal -Type String -Force -ErrorAction SilentlyContinue
            $regRestored = $true
        }}
    }}
    if ($regRestored) {{
        [void]$causes.Add('Registro TacticalRMM estava incompleto (AgentID/BaseURL/Token ausentes)')
        [void]$fixes.Add('Registro TacticalRMM restaurado sem duplicar agente')
        $reg = Get-ItemProperty -Path $RegPath -ErrorAction SilentlyContinue
    }}
}}

$hasReg = [bool]($reg -and $reg.AgentID)
$agentId = if ($hasReg) {{ [string]$reg.AgentID }} else {{ '' }}
$pauseBefore = if ($reg -and $reg.MeshPauseMode) {{ ([string]$reg.MeshPauseMode).Trim().ToLower() }} else {{ '' }}

$apiHost = ''
if ($reg -and $reg.ApiURL) {{
    $apiHost = ([string]$reg.ApiURL -replace '^https?://', '' -replace '/.*$', '' -replace ':\\d+$', '').Trim()
}} elseif ($reg -and $reg.BaseURL) {{
    $apiHost = ([string]$reg.BaseURL -replace '^https?://', '' -replace '/.*$', '' -replace ':\\d+$', '').Trim()
}}

$tacSvcBefore = Get-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue
$tacWmiBefore = Get-CimInstance Win32_Service -Filter "Name='tacticalrmm'" -ErrorAction SilentlyContinue
$meshSvcBefore = Get-Service -Name 'Mesh Agent' -ErrorAction SilentlyContinue
$meshWmiBefore = Get-CimInstance Win32_Service -Filter "Name='Mesh Agent'" -ErrorAction SilentlyContinue

$tacBeforeStatus = if ($tacSvcBefore) {{ [string]$tacSvcBefore.Status }} else {{ 'Missing' }}
$meshBeforeStatus = if ($meshSvcBefore) {{ [string]$meshSvcBefore.Status }} else {{ 'Missing' }}
$meshBeforeStart = if ($meshWmiBefore) {{ [string]$meshWmiBefore.StartMode }} else {{ 'Missing' }}

$tacExe = 'C:\\Program Files\\TacticalAgent\\tacticalrmm.exe'
if (-not (Test-Path $tacExe)) {{ $tacExe = 'C:\\Program Files\\TacticalAgent\\tacticalagent.exe' }}
$hasTacExe = Test-Path $tacExe

$meshExe = $null
$meshCands = @()
if ($reg -and $reg.MeshDir) {{ $meshCands += (Join-Path $reg.MeshDir 'MeshAgent.exe') }}
$meshCands += (Join-Path $env:ProgramFiles 'Mesh Agent\\MeshAgent.exe')
if (${{env:ProgramFiles(x86)}}) {{ $meshCands += (Join-Path ${{env:ProgramFiles(x86)}} 'Mesh Agent\\MeshAgent.exe') }}
foreach ($mc in $meshCands) {{ if ($mc -and (Test-Path $mc)) {{ $meshExe = $mc; break }} }}

$apiTcpOk = if ($apiHost) {{ Test-TcpQuick $apiHost 443 2500 }} else {{ $true }}
$tacTcpBefore = Test-ProcTcp 'tacticalrmm' @(443, 4222)
$meshTcpBefore = Test-ProcTcp 'MeshAgent' @(443)

$logStuck = $false
$agentLogTail = @()
$agentLog = 'C:\\Program Files\\TacticalAgent\\agent.log'
if (Test-Path $agentLog) {{
    try {{
        $tail = @(Get-Content -Path $agentLog -Tail 6 -ErrorAction SilentlyContinue)
        $agentLogTail = @($tail | Select-Object -Last 4)
        $errCnt = @($tail | Where-Object {{ $_ -match 'RECONNECTING|stale connection|NATS disconnected|outbound buffer limit|Authorization Violation' }}).Count
        if ($errCnt -ge 3) {{ $logStuck = $true }}
    }} catch {{}}
}}

# Record exact root causes detected BEFORE remediation
if (-not $hasReg) {{ [void]$causes.Add('Registro TacticalRMM ausente (nao instalado ou formatado)') }}
if (-not $hasTacExe) {{ [void]$causes.Add('Binario tacticalrmm.exe ausente (possivel bloqueio de antivirus)') }}
if ($tacBeforeStatus -ne 'Running') {{ [void]$causes.Add("Servico tacticalrmm estava $tacBeforeStatus") }}
elseif (-not $tacTcpBefore -or $logStuck) {{ [void]$causes.Add('NATS sem sessao TCP 443 estavel / travado em RECONNECTING') }}

if ($pauseBefore -eq 'temporary' -or ($meshBeforeStart -eq 'Manual' -and $pauseBefore -ne 'permanent')) {{
    [void]$causes.Add('Mesh Agent pausado em Modo Banco (inicio Manual)')
}} elseif ($pauseBefore -eq 'permanent') {{
    [void]$causes.Add('Mesh Agent em Pausa Permanente (Modo Banco)')
}}
if (-not $meshExe -or $meshBeforeStatus -eq 'Missing') {{
    [void]$causes.Add('MeshAgent.exe / servico Mesh ausente')
}} elseif ($meshBeforeStatus -ne 'Running') {{
    [void]$causes.Add("Servico Mesh Agent estava $meshBeforeStatus (inicio: $meshBeforeStart)")
}} elseif (-not $meshTcpBefore) {{
    [void]$causes.Add('Mesh Agent rodando mas sem conexao TCP 443 com MeshCentral')
}}
if (-not $apiTcpOk) {{ [void]$causes.Add("Servidor RMM ($($apiHost):443) inacessivel a partir deste PC") }}

# 1. Windows Defender Exclusions (idempotent)
try {{
    Add-MpPreference -ExclusionPath 'C:\\Program Files\\TacticalAgent','C:\\Program Files\\Mesh Agent','C:\\ProgramData\\TacticalRMM' -ErrorAction SilentlyContinue
    Add-MpPreference -ExclusionProcess 'tacticalrmm.exe','tacticalagent.exe','MeshAgent.exe' -ErrorAction SilentlyContinue
    [void]$fixes.Add('Exclusoes Defender aplicadas')
}} catch {{}}

# 2. Windows Firewall Outbound Allow rules for Tactical & Mesh (idempotent)
try {{
    if (Get-Command Get-NetFirewallRule -ErrorAction SilentlyContinue) {{
        if (-not (Get-NetFirewallRule -DisplayName 'TacticalRMM_HA_Allow_Agent' -ErrorAction SilentlyContinue)) {{
            New-NetFirewallRule -DisplayName 'TacticalRMM_HA_Allow_Agent' -Direction Outbound -Action Allow -Protocol TCP -RemotePort 443,4222 -Program 'C:\\Program Files\\TacticalAgent\\tacticalrmm.exe' -Profile Any -ErrorAction SilentlyContinue | Out-Null
        }}
        if (-not (Get-NetFirewallRule -DisplayName 'TacticalRMM_HA_Allow_Mesh' -ErrorAction SilentlyContinue)) {{
            New-NetFirewallRule -DisplayName 'TacticalRMM_HA_Allow_Mesh' -Direction Outbound -Action Allow -Protocol TCP -RemotePort 443 -Program 'C:\\Program Files\\Mesh Agent\\MeshAgent.exe' -Profile Any -ErrorAction SilentlyContinue | Out-Null
        }}
    }}
}} catch {{}}

# 3. Disable AC sleep/hibernate on plugged-in desktops so PCs don't drop off NATS/Mesh mid-day
if ($DisableSleep) {{
    try {{
        & powercfg.exe -change -standby-timeout-ac 0 2>$null | Out-Null
        & powercfg.exe -change -hibernate-timeout-ac 0 2>$null | Out-Null
        [void]$fixes.Add('Suspensao AC desativada')
    }} catch {{}}
}}

# 4. If Tactical Agent was completely missing/wiped and reinstall script was supplied, run clean install
if ((-not $hasReg -or -not $hasTacExe) -and $ReinstallB64) {{
    try {{
        $reinstCode = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($ReinstallB64))
        & ([scriptblock]::Create($reinstCode)) | Out-Null
        [void]$fixes.Add('Agente Tactical reinstalado via instalador limpo')
        $reg = Get-ItemProperty -Path $RegPath -ErrorAction SilentlyContinue
        $hasReg = [bool]($reg -and $reg.AgentID)
        $agentId = if ($hasReg) {{ [string]$reg.AgentID }} else {{ '' }}
        if (Test-Path 'C:\\Program Files\\TacticalAgent\\tacticalrmm.exe') {{
            $tacExe = 'C:\\Program Files\\TacticalAgent\\tacticalrmm.exe'
            $hasTacExe = $true
        }}
    }} catch {{
        [void]$fixes.Add("Falha ao reinstalar agente: $($_.Exception.Message)")
    }}
}}

# 4b. Persist ACL-protected local backup of HKLM:\\SOFTWARE\\TacticalRMM (SYSTEM + Administrators only)
try {{
    $regNow = Get-ItemProperty -Path $RegPath -ErrorAction SilentlyContinue
    if ($regNow -and $regNow.AgentID -and $regNow.BaseURL -and $regNow.Token) {{
        $progDataBk = 'C:\\ProgramData\\TacticalRMM'
        if (-not (Test-Path $progDataBk)) {{ New-Item -Path $progDataBk -ItemType Directory -Force | Out-Null }}
        $bkPath = "$progDataBk\\agent-reg-backup.json"
        $bkObj = [pscustomobject]@{{
            AgentID = [string]$regNow.AgentID
            AgentPK = [string]$regNow.AgentPK
            BaseURL = [string]$regNow.BaseURL
            ApiURL = [string]$regNow.ApiURL
            Token = [string]$regNow.Token
            MeshDir = if ($regNow.MeshDir) {{ [string]$regNow.MeshDir }} else {{ '' }}
        }}
        [System.IO.File]::WriteAllText($bkPath, ($bkObj | ConvertTo-Json -Compress), (New-Object System.Text.UTF8Encoding($false)))
        & icacls.exe "$bkPath" /inheritance:r /grant:r "*S-1-5-18:(F)" "*S-1-5-32-544:(F)" 2>$null | Out-Null
    }}
}} catch {{}}

# 5. Harden & start/restart tacticalrmm service (NEVER kill own active NATS runscriptfull session unless ForceRestartTac=$true!)
if ($hasReg) {{
    & sc.exe config tacticalrmm start= auto 2>$null | Out-Null
    & sc.exe failure tacticalrmm reset= 0 actions= restart/5000/restart/15000/restart/30000 2>$null | Out-Null
    & sc.exe failureflag tacticalrmm 1 2>$null | Out-Null
    $tsvc = Get-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue
    if ($tsvc) {{
        $needTacRestart = $ForceRestartTac -or ($tsvc.Status -ne 'Running')
        if ($needTacRestart) {{
            if ($tsvc.Status -in @('StopPending','StartPending','PausePending')) {{
                Stop-Process -Name 'tacticalrmm' -Force -ErrorAction SilentlyContinue
                Start-Sleep -Seconds 2
            }}
            if ($tsvc.Status -eq 'Running') {{
                try {{
                    Restart-Service -Name 'tacticalrmm' -Force -ErrorAction Stop
                }} catch {{
                    Stop-Process -Name 'tacticalrmm' -Force -ErrorAction SilentlyContinue
                    Start-Sleep -Seconds 2
                    Start-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue
                }}
                [void]$fixes.Add('tacticalrmm reiniciado (reconexao NATS)')
            }} else {{
                Start-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue
                [void]$fixes.Add('tacticalrmm iniciado e definido como Automatico')
            }}
        }}
    }}
}}

# 6. Harden & restore Mesh Agent (STRICTLY protecting all 'Mesh Desativado' banking PCs unless ForceUnpause=$true)
$shouldKeepMeshPaused = ($KeepMeshPaused -or ($pauseBefore -eq 'permanent') -or ($meshBeforeStart -eq 'Disabled')) -and (-not $ForceUnpause)
if (-not $shouldKeepMeshPaused) {{
    Ensure-RegKeySafe $RegPath
    Set-ItemProperty -Path $RegPath -Name 'MeshPauseMode' -Value 'active' -Force -ErrorAction SilentlyContinue
    $msvc = Get-Service -Name 'Mesh Agent' -ErrorAction SilentlyContinue
    if ((-not $msvc -or -not $meshExe) -and $hasTacExe) {{
        & $tacExe -m recovermesh 2>&1 | Out-Null
        Start-Sleep -Seconds 3
        [void]$fixes.Add('Mesh Agent reinstalado via recovermesh')
        foreach ($mc in $meshCands) {{ if ($mc -and (Test-Path $mc)) {{ $meshExe = $mc; break }} }}
        $msvc = Get-Service -Name 'Mesh Agent' -ErrorAction SilentlyContinue
    }}
    if ($msvc) {{
        & sc.exe config 'Mesh Agent' start= auto 2>$null | Out-Null
        & sc.exe failure 'Mesh Agent' reset= 0 actions= restart/5000/restart/15000/restart/30000 2>$null | Out-Null
        & sc.exe failureflag 'Mesh Agent' 1 2>$null | Out-Null
        if ($msvc.Status -ne 'Running') {{
            if ($msvc.Status -in @('StopPending','StartPending','PausePending')) {{
                Stop-Process -Name 'MeshAgent*' -Force -ErrorAction SilentlyContinue
                Start-Sleep -Seconds 2
            }}
            Start-Service -Name 'Mesh Agent' -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 2
            [void]$fixes.Add('Mesh Agent iniciado em modo Automatico continuo')
        }} elseif (-not $meshTcpBefore) {{
            try {{
                Restart-Service -Name 'Mesh Agent' -Force -ErrorAction Stop
            }} catch {{
                Stop-Process -Name 'MeshAgent*' -Force -ErrorAction SilentlyContinue
                Start-Sleep -Seconds 2
                Start-Service -Name 'Mesh Agent' -ErrorAction SilentlyContinue
            }}
            Start-Sleep -Seconds 2
            [void]$fixes.Add('Mesh Agent reiniciado para restabelecer sessao')
        }} elseif ($meshBeforeStart -ne 'Auto' -and $meshBeforeStart -ne 'Automatic') {{
            [void]$fixes.Add('Mesh Agent alterado para inicio Automatico')
        }}
    }}
}} else {{
    if ($KeepMeshPaused -and ($pauseBefore -notin @('permanent', 'temporary'))) {{
        Ensure-RegKeySafe $RegPath
        Set-ItemProperty -Path $RegPath -Name 'MeshPauseMode' -Value 'permanent' -Force -ErrorAction SilentlyContinue
    }}
    [void]$fixes.Add('Mesh Desativado (Modo Banco) 100% preservado — apenas Tactical blindado')
}}

# 7. Install permanent local Watchdog v3 script + Scheduled Task (Startup + every 5 min as SYSTEM)
$wdInstalled = $false
try {{
    $progData = 'C:\\ProgramData\\TacticalRMM'
    if (-not (Test-Path $progData)) {{ New-Item -Path $progData -ItemType Directory -Force | Out-Null }}
    $wdPath = "$progData\\ha-watchdog.ps1"
    $wdCode = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($WatchdogB64))
    [System.IO.File]::WriteAllText($wdPath, $wdCode, (New-Object System.Text.UTF8Encoding($false)))

    $taskName = 'TacticalRMM_HA_Watchdog'
    $taskArg = "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$wdPath`""
    if (Get-Command Register-ScheduledTask -ErrorAction SilentlyContinue) {{
        $act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $taskArg
        $trigBoot = New-ScheduledTaskTrigger -AtStartup
        $trigLoop = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Days 3650)
        $princ = New-ScheduledTaskPrincipal -UserId 'NT AUTHORITY\\SYSTEM' -LogonType ServiceAccount -RunLevel Highest
        $set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 3)
        Register-ScheduledTask -TaskName $taskName -Action $act -Trigger @($trigBoot, $trigLoop) -Principal $princ -Settings $set -Force -ErrorAction Stop | Out-Null
        $wdInstalled = $true
    }} else {{
        & schtasks.exe /Create /TN $taskName /TR "powershell.exe $taskArg" /SC MINUTE /MO 5 /RL HIGHEST /RU SYSTEM /F 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) {{ $wdInstalled = $true }}
    }}
    if ($wdInstalled) {{ [void]$fixes.Add('Watchdog HA v3 (5min+Boot+ServerCheck) instalado') }}
}} catch {{
    [void]$fixes.Add("Aviso Watchdog: $($_.Exception.Message)")
}}

# Wait briefly for services to settle & read final live state + Mesh NodeID
Start-Sleep -Seconds 3
$tacAfterSvc = Get-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue
$meshAfterSvc = Get-Service -Name 'Mesh Agent' -ErrorAction SilentlyContinue
$tacAfter = if ($tacAfterSvc) {{ [string]$tacAfterSvc.Status }} else {{ 'Missing' }}
$meshAfter = if ($meshAfterSvc) {{ [string]$meshAfterSvc.Status }} else {{ 'Missing' }}
$tacTcpAfter = Test-ProcTcp 'tacticalrmm' @(443, 4222)
$meshTcpAfter = Test-ProcTcp 'MeshAgent' @(443)

$nodeId = ''
if ($meshExe -and (Test-Path $meshExe)) {{
    try {{
        $rawNid = ((& $meshExe -nodeid 2>$null) | Out-String).Trim()
        if ($rawNid -and $rawNid.Length -ge 32 -and $rawNid -notmatch 'not defined|error') {{
            $nodeId = $rawNid
        }}
    }} catch {{}}
}}

if ($causes.Count -eq 0) {{ [void]$causes.Add('Sem falhas criticas detectadas — blindagem preventiva aplicada') }}
$okFinal = ($tacAfter -eq 'Running') -and ($shouldKeepMeshPaused -or $meshAfter -eq 'Running')

$resObj = [pscustomobject]@{{
    ok = $okFinal
    hostname = [string]$env:COMPUTERNAME
    agent_id = $agentId
    reg_restored = $regRestored
    tac_before = $tacBeforeStatus
    tac_after = $tacAfter
    tac_tcp_after = $tacTcpAfter
    mesh_before = "$meshBeforeStatus ($meshBeforeStart)"
    mesh_after = $meshAfter
    mesh_tcp_after = $meshTcpAfter
    mesh_node_id = $nodeId
    mesh_paused_perm = $shouldKeepMeshPaused
    watchdog_installed = $wdInstalled
    api_tcp_ok = $apiTcpOk
    agent_log_tail = @($agentLogTail)
    causes = @($causes.ToArray())
    fixes = @($fixes.ToArray())
}}

$jsonOut = $resObj | ConvertTo-Json -Depth 4 -Compress
if ($ResultJsonPath) {{
    try {{
        [System.IO.File]::WriteAllText($ResultJsonPath, $jsonOut, (New-Object System.Text.UTF8Encoding($false)))
    }} catch {{}}
}}
Write-Output ("SHIELD_JSON:" + $jsonOut)
"""


def _parse_shield_json_output(raw_out: Any) -> dict[str, Any]:
    if not raw_out:
        return {}
    text = ""
    if isinstance(raw_out, dict):
        text = str(raw_out.get("stdout") or raw_out.get("Stdout") or "")
    else:
        text = str(raw_out)
    idx = text.find("SHIELD_JSON:")
    if idx != -1:
        candidate = text[idx + len("SHIELD_JSON:") :].strip()
        s_idx = candidate.find("{")
        e_idx = candidate.rfind("}")
        if s_idx != -1 and e_idx > s_idx:
            with suppress(Exception):
                return json.loads(candidate[s_idx : e_idx + 1])
    s_idx = text.find("{")
    e_idx = text.rfind("}")
    if s_idx != -1 and e_idx > s_idx:
        with suppress(Exception):
            parsed = json.loads(text[s_idx : e_idx + 1])
            if isinstance(parsed, dict):
                return parsed
    return {}


def _agent_primary_local_ip(agent: Agent) -> str:
    with suppress(Exception):
        raw = str(agent.local_ips or "")
        for tok in raw.split(","):
            ip = tok.split("/")[0].strip()
            if ip and not ip.startswith("127.") and not ip.startswith("169.254."):
                return ip
    return ""


def _build_domain_hint(agents: list[Agent]) -> str:
    for ag in agents:
        wmi = ag.wmi_detail or {}
        if not isinstance(wmi, dict):
            continue
        comp = wmi.get("comp_sys")
        if isinstance(comp, list) and comp:
            comp = comp[0]
        if isinstance(comp, list) and comp:
            comp = comp[0]
        if isinstance(comp, dict) and comp.get("PartOfDomain") and comp.get("Domain"):
            dom = str(comp.get("Domain")).split(".")[0].strip().upper()
            if dom:
                return f"{dom}\\"
    return ""


def _run_lan_shield_via_probe(
    probe: Agent,
    *,
    targets: list[dict[str, str]],
    shield_b64: str,
    username: str,
    password: str,
) -> tuple[bool, list[dict[str, Any]], str]:
    """
    Executes the HA Access Shield on unreachable/overdue/offline domain PCs from an online
    Windows probe agent using WinRM -> SMB ADMIN$ + SchTasks -> WMI-DCOM, and reads back
    each target's live root-cause diagnosis JSON.
    """
    from agents.views_enhanced import _run_probe_powershell

    runner_cfg = json.dumps(
        {
            "targets": targets,
            "shield_b64": shield_b64,
            "user": username.strip(),
            "pass": password,
        },
        ensure_ascii=False,
    )
    cfg_b64 = base64.b64encode(runner_cfg.encode("utf-8")).decode("ascii")

    probe_ps = rf"""[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Continue'
$cfgJson = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{cfg_b64}'))
$cfg = $cfgJson | ConvertFrom-Json
$targets = @($cfg.targets)
$shieldB64 = [string]$cfg.shield_b64
$rawUser = ([string]$cfg.user).Trim()
$rawPass = [string]$cfg.pass

$adDomain = ''
try {{
    $csInfo = Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue
    if ($csInfo -and $csInfo.PartOfDomain -and $csInfo.Domain) {{
        $adDomain = ([string]$csInfo.Domain).Split('.')[0].ToUpper()
    }}
}} catch {{}}
if (-not $adDomain) {{ $adDomain = $env:USERDOMAIN }}
if ($rawUser -and ($rawUser -notmatch '[\\@]') -and $adDomain) {{
    $rawUser = "$adDomain\$rawUser"
}}

$cred = $null
if ($rawUser -and $rawPass) {{
    $sec = ConvertTo-SecureString -String $rawPass -AsPlainText -Force
    $cred = New-Object System.Management.Automation.PSCredential($rawUser, $sec)
}}

$workerScript = {{
    param($tObj, [string]$sB64, $cred, [string]$rawUser, [string]$rawPass)
    $ErrorActionPreference = 'Continue'
    $h = [string]$tObj.hostname
    $fallbackIp = [string]$tObj.ip
    $aid = [string]$tObj.agent_id

    function Test-TcpPort([string]$targetHost, [int]$port, [int]$ms) {{
        if (-not $targetHost) {{ return $false }}
        $c = New-Object System.Net.Sockets.TcpClient
        try {{
            $ar = $c.BeginConnect($targetHost, $port, $null, $null)
            if ($ar.AsyncWaitHandle.WaitOne($ms, $false)) {{
                $c.EndConnect($ar)
                return $true
            }}
            return $false
        }} catch {{
            return $false
        }} finally {{
            try {{ $c.Close() }} catch {{}}
        }}
    }}

    $targetHost = $h
    $resolvedIp = ''
    $dnsCands = @($h)
    if ($h -match '\.') {{ $dnsCands += $h.Split('.')[0] }}
    foreach ($cand in $dnsCands) {{
        try {{
            $addrs = [System.Net.Dns]::GetHostAddresses($cand) | Where-Object {{ $_.AddressFamily -eq 'InterNetwork' }}
            if ($addrs) {{
                $resolvedIp = $addrs[0].IPAddressToString
                $targetHost = $cand
                break
            }}
        }} catch {{}}
    }}
    if (-not $resolvedIp -and $fallbackIp) {{
        $resolvedIp = $fallbackIp
        $targetHost = $fallbackIp
    }}
    if (-not $resolvedIp) {{
        return [pscustomobject]@{{
            agent_id = $aid
            hostname = $h
            ip = ''
            success = $false
            method = 'DNS'
            status = 'offline_dns'
            causes = @('Host nao resolve no DNS (PC desligado ou fora da rede)')
            fixes = @()
            detail = 'Computador nao resolve no DNS neste momento (possivelmente desligado).'
        }}
    }}

    $winrmOpen = Test-TcpPort $targetHost 5985 800
    $smbOpen = Test-TcpPort $targetHost 445 800
    $wmiOpen = Test-TcpPort $targetHost 135 800
    if ((-not $winrmOpen) -and (-not $smbOpen) -and (-not $wmiOpen)) {{
        if ($fallbackIp -and ($targetHost -ne $fallbackIp)) {{
            $winrmOpen = Test-TcpPort $fallbackIp 5985 800
            $smbOpen = Test-TcpPort $fallbackIp 445 800
            $wmiOpen = Test-TcpPort $fallbackIp 135 800
            if ($winrmOpen -or $smbOpen -or $wmiOpen) {{
                $targetHost = $fallbackIp
                $resolvedIp = $fallbackIp
            }}
        }}
    }}
    if ((-not $winrmOpen) -and (-not $smbOpen) -and (-not $wmiOpen)) {{
        return [pscustomobject]@{{
            agent_id = $aid
            hostname = $h
            ip = $resolvedIp
            success = $false
            method = 'TCP'
            status = 'unreachable'
            causes = @('Computador desligado ou sem resposta nas portas 5985/445/135')
            fixes = @()
            detail = 'Sem resposta na LAN (portas 5985/445/135 fechadas — PC desligado ou em sono profundo).'
        }}
    }}

    $winrmErr = ''
    $smbErr = ''
    $wmiErr = ''
    $scriptBody = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($sB64))
    $regRestoreJson = ''
    $regRestoreB64 = ''
    if ($tObj.reg_restore) {{
        try {{
            $regRestoreJson = ($tObj.reg_restore | ConvertTo-Json -Compress)
            if ($regRestoreJson) {{
                $regRestoreB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($regRestoreJson))
            }}
        }} catch {{}}
    }}

    # 1. Try WinRM first (fastest + direct stdout return)
    if ($winrmOpen) {{
        try {{
            $icParams = @{{
                ComputerName = $targetHost
                ErrorAction = 'Stop'
                ArgumentList = @($sB64, $regRestoreB64)
                ScriptBlock = {{
                    param($innerB64, $innerRegB64)
                    if ($innerRegB64) {{ $env:TRMM_REG_RESTORE_B64 = $innerRegB64 }}
                    $code = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($innerB64))
                    try {{
                        & ([scriptblock]::Create($code))
                    }} finally {{
                        $env:TRMM_REG_RESTORE_B64 = ''
                    }}
                }}
            }}
            if ($null -ne $cred) {{ $icParams['Credential'] = $cred }}
            $outLines = Invoke-Command @icParams
            $outText = ($outLines | Out-String).Trim()
            $parsed = $null
            $idx = $outText.IndexOf('SHIELD_JSON:')
            if ($idx -ge 0) {{
                $jtxt = $outText.Substring($idx + 12).Trim()
                try {{ $parsed = $jtxt | ConvertFrom-Json }} catch {{}}
            }}
            return [pscustomobject]@{{
                agent_id = $aid
                hostname = $h
                ip = $resolvedIp
                success = [bool](if ($parsed) {{ $parsed.ok }} else {{ $true }})
                method = 'WinRM'
                status = if ($parsed -and $parsed.ok) {{ 'recovered' }} else {{ 'shielded' }}
                causes = if ($parsed) {{ @($parsed.causes) }} else {{ @() }}
                fixes = if ($parsed) {{ @($parsed.fixes) }} else {{ @('Escudo HA executado via WinRM') }}
                mesh_node_id = if ($parsed) {{ [string]$parsed.mesh_node_id }} else {{ '' }}
                tac_after = if ($parsed) {{ [string]$parsed.tac_after }} else {{ '' }}
                mesh_after = if ($parsed) {{ [string]$parsed.mesh_after }} else {{ '' }}
                watchdog_installed = if ($parsed) {{ [bool]$parsed.watchdog_installed }} else {{ $false }}
                reg_restored = if ($parsed) {{ [bool]$parsed.reg_restored }} else {{ $false }}
                detail = if ($parsed) {{ "Tactical: $($parsed.tac_before)->$($parsed.tac_after) | Mesh: $($parsed.mesh_before)->$($parsed.mesh_after)" }} else {{ $outText }}
            }}
        }} catch {{
            $winrmErr = "WinRM: $(($_.Exception.Message -replace '\s+', ' ').Trim())"
        }}
    }}

    # 2. Try SMB ADMIN$ + SchTasks as SYSTEM (works on 99% of AD PCs)
    $fileCopied = $false
    if ($smbOpen) {{
        $uncAdmin = "\\$targetHost\ADMIN$"
        $uncIpc = "\\$targetHost\IPC$"
        $usedNetUse = $false
        try {{
            & net.exe use $uncAdmin /delete /y 2>$null | Out-Null
            & net.exe use $uncIpc /delete /y 2>$null | Out-Null
            if ($rawUser -and $rawPass) {{
                $nuOut = (& net.exe use $uncAdmin $rawPass "/user:$rawUser" /persistent:no 2>&1 | Out-String)
                if ($LASTEXITCODE -ne 0) {{ throw (($nuOut -replace '\s+', ' ').Trim()) }}
                $usedNetUse = $true
            }}
            $tempDir = "$uncAdmin\Temp"
            if (-not (Test-Path -LiteralPath $tempDir)) {{ New-Item -Path $tempDir -ItemType Directory -Force -ErrorAction Stop | Out-Null }}
            $remotePs = "$tempDir\trmm-ha-shield.ps1"
            $remoteRes = "$tempDir\trmm-shield-res.json"
            $remoteReg = "$tempDir\trmm-reg-restore.json"
            if (Test-Path -LiteralPath $remoteRes) {{ Remove-Item -LiteralPath $remoteRes -Force -ErrorAction SilentlyContinue }}
            if (Test-Path -LiteralPath $remoteReg) {{ Remove-Item -LiteralPath $remoteReg -Force -ErrorAction SilentlyContinue }}
            if ($regRestoreJson) {{
                [System.IO.File]::WriteAllText($remoteReg, $regRestoreJson, (New-Object System.Text.UTF8Encoding($false)))
            }}
            [System.IO.File]::WriteAllText($remotePs, $scriptBody, (New-Object System.Text.UTF8Encoding($false)))
            $fileCopied = $true
            if ($usedNetUse) {{
                & net.exe use $uncAdmin /delete /y 2>$null | Out-Null
                $usedNetUse = $false
            }}

            $tn = 'TacticalRMM_HAShield_Run'
            $tr = 'powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\Windows\Temp\trmm-ha-shield.ps1'
            $stCreate = @('/Create', '/S', $targetHost)
            $stRun = @('/Run', '/S', $targetHost)
            $stDel = @('/Delete', '/S', $targetHost)
            if ($rawUser -and $rawPass) {{
                $stCreate += @('/U', $rawUser, '/P', $rawPass)
                $stRun += @('/U', $rawUser, '/P', $rawPass)
                $stDel += @('/U', $rawUser, '/P', $rawPass)
            }}
            $stCreate += @('/TN', $tn, '/TR', $tr, '/SC', 'ONCE', '/ST', '00:00', '/RL', 'HIGHEST', '/RU', 'SYSTEM', '/F')
            $stRun += @('/TN', $tn)
            $stDel += @('/TN', $tn, '/F')

            $createOut = ((& schtasks.exe @stCreate 2>&1 | Out-String) -replace '\s+', ' ').Trim()
            if ($LASTEXITCODE -eq 0) {{
                $runOut = ((& schtasks.exe @stRun 2>&1 | Out-String) -replace '\s+', ' ').Trim()
                $parsed = $null
                # Re-open ADMIN$ briefly to read back live diagnostic JSON (up to 16s)
                if ($rawUser -and $rawPass) {{
                    & net.exe use $uncAdmin $rawPass "/user:$rawUser" /persistent:no 2>$null | Out-Null
                    $usedNetUse = $true
                }}
                for ($w = 0; $w -lt 16; $w++) {{
                    Start-Sleep -Seconds 1
                    if (Test-Path -LiteralPath $remoteRes) {{
                        try {{
                            $rRaw = [System.IO.File]::ReadAllText($remoteRes, [System.Text.Encoding]::UTF8)
                            if ($rRaw) {{
                                $parsed = $rRaw | ConvertFrom-Json
                                Remove-Item -LiteralPath $remoteRes -Force -ErrorAction SilentlyContinue
                                break
                            }}
                        }} catch {{}}
                    }}
                }}
                Remove-Item -LiteralPath $remotePs -Force -ErrorAction SilentlyContinue
                Remove-Item -LiteralPath $remoteReg -Force -ErrorAction SilentlyContinue
                if ($usedNetUse) {{
                    & net.exe use $uncAdmin /delete /y 2>$null | Out-Null
                    $usedNetUse = $false
                }}
                & schtasks.exe @stDel 2>$null | Out-Null
                return [pscustomobject]@{{
                    agent_id = $aid
                    hostname = $h
                    ip = $resolvedIp
                    success = [bool](if ($parsed) {{ $parsed.ok }} else {{ $true }})
                    method = 'SMB+SchTasks'
                    status = if ($parsed -and $parsed.ok) {{ 'recovered' }} else {{ 'dispatched' }}
                    causes = if ($parsed) {{ @($parsed.causes) }} else {{ @('Reparo disparado como SYSTEM via SMB/RPC') }}
                    fixes = if ($parsed) {{ @($parsed.fixes) }} else {{ @('Watchdog HA + servicos Tactical/Mesh restaurados') }}
                    mesh_node_id = if ($parsed) {{ [string]$parsed.mesh_node_id }} else {{ '' }}
                    tac_after = if ($parsed) {{ [string]$parsed.tac_after }} else {{ '' }}
                    mesh_after = if ($parsed) {{ [string]$parsed.mesh_after }} else {{ '' }}
                    watchdog_installed = if ($parsed) {{ [bool]$parsed.watchdog_installed }} else {{ $false }}
                    reg_restored = if ($parsed) {{ [bool]$parsed.reg_restored }} else {{ $false }}
                    detail = if ($parsed) {{ "Tactical: $($parsed.tac_before)->$($parsed.tac_after) | Mesh: $($parsed.mesh_before)->$($parsed.mesh_after)" }} else {{ "Escudo HA disparado como SYSTEM ($runOut). Aguarde ~20s." }}
                }}
            }} else {{
                $smbErr = "schtasks /Create falhou: $createOut"
            }}
        }} catch {{
            $smbErr = "Erro SMB (ADMIN): $(($_.Exception.Message -replace '\s+', ' ').Trim())"
        }} finally {{
            if ($usedNetUse) {{ & net.exe use $uncAdmin /delete /y 2>$null | Out-Null }}
        }}
    }}

    # 3. Fallback WMI-DCOM
    if ($wmiOpen -and $fileCopied) {{
        $cimSess = $null
        try {{
            $cimOpt = New-CimSessionOption -Protocol Dcom
            $csParams = @{{
                ComputerName = $targetHost
                SessionOption = $cimOpt
                ErrorAction = 'Stop'
            }}
            if ($null -ne $cred) {{ $csParams['Credential'] = $cred }}
            $cimSess = New-CimSession @csParams
            $cmdLine = 'powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\Windows\Temp\trmm-ha-shield.ps1'
            $wmiOut = Invoke-CimMethod -CimSession $cimSess -ClassName Win32_Process -MethodName Create -Arguments @{{ CommandLine = $cmdLine }} -ErrorAction Stop
            if ($wmiOut.ReturnValue -eq 0) {{
                return [pscustomobject]@{{
                    agent_id = $aid
                    hostname = $h
                    ip = $resolvedIp
                    success = $true
                    method = 'WMI-DCOM'
                    status = 'dispatched'
                    causes = @('Reparo remoto disparado via WMI-DCOM')
                    fixes = @('Watchdog HA + servicos Tactical/Mesh restaurados')
                    detail = "Processo de reparo iniciado via WMI/RPC (PID $($wmiOut.ProcessId)). Aguarde ~20s."
                }}
            }} else {{
                $wmiErr = "WMI retornou codigo $($wmiOut.ReturnValue)"
            }}
        }} catch {{
            $wmiErr = "WMI-DCOM: $(($_.Exception.Message -replace '\s+', ' ').Trim())"
        }} finally {{
            if ($null -ne $cimSess) {{ Remove-CimSession -CimSession $cimSess -ErrorAction SilentlyContinue }}
        }}
    }}

    $errs = @($winrmErr, $smbErr, $wmiErr) | Where-Object {{ $_ }}
    return [pscustomobject]@{{
        agent_id = $aid
        hostname = $h
        ip = $resolvedIp
        success = $false
        method = 'WinRM/SMB/WMI'
        status = 'failed'
        causes = @($errs)
        fixes = @()
        detail = ($errs -join ' | ')
    }}
}}

$pool = [runspacefactory]::CreateRunspacePool(1, 5)
$pool.Open()
$jobs = @()
try {{
    foreach ($t in $targets) {{
        $ps = [powershell]::Create()
        $ps.RunspacePool = $pool
        [void]$ps.AddScript($workerScript).AddArgument($t).AddArgument($shieldB64).AddArgument($cred).AddArgument($rawUser).AddArgument($rawPass)
        $jobs += [pscustomobject]@{{ PS = $ps; Handle = $ps.BeginInvoke(); Target = $t }}
    }}
    $results = @()
    foreach ($j in $jobs) {{
        try {{
            $res = $j.PS.EndInvoke($j.Handle)
            if ($res) {{ $results += $res }}
        }} catch {{
            $results += [pscustomobject]@{{
                agent_id = [string]$j.Target.agent_id
                hostname = [string]$j.Target.hostname
                ip = [string]$j.Target.ip
                success = $false
                method = 'Runner'
                status = 'failed'
                causes = @($_.Exception.Message)
                fixes = @()
                detail = $_.Exception.Message
            }}
        }} finally {{
            $j.PS.Dispose()
        }}
    }}
    @{{ ok = $true; results = @($results) }} | ConvertTo-Json -Depth 5 -Compress
}} finally {{
    $rawPass = $null
    $cred = $null
    $cfgJson = $null
    $pool.Close()
    $pool.Dispose()
}}
"""
    ok_ps, raw_out = _run_probe_powershell(probe, probe_ps, timeout=110)
    if not ok_ps:
        return False, [], f"Falha ao executar recuperação a partir de '{probe.hostname}': {raw_out[:300]}"

    out_str = str(raw_out).strip()
    s_idx = out_str.find("{")
    e_idx = out_str.rfind("}")
    if s_idx == -1 or e_idx <= s_idx:
        return False, [], f"Retorno inesperado de '{probe.hostname}': {out_str[:300]}"
    try:
        parsed = json.loads(out_str[s_idx : e_idx + 1])
    except Exception as exc:
        return False, [], f"Erro ao interpretar retorno da recuperação LAN: {exc}"

    rows = parsed.get("results") or []
    if isinstance(rows, dict):
        rows = [rows]
    return True, rows, ""


# =============================================================================
# Persistent HA Shield Registry + Fernet-Encrypted AD Autopilot Store
# =============================================================================
HA_SHIELD_VERSION = "v3"
_AUTOPILOT_CRED_FILE = os.path.join(settings.BASE_DIR, "ha_autopilot_cred.enc")
_SHIELD_REGISTRY_FILE = os.path.join(settings.BASE_DIR, "ha_shield_registry.json")


def _get_autopilot_fernet() -> Fernet:
    raw_key = hashlib.sha256(
        f"trmm-ha-autopilot::{settings.SECRET_KEY}".encode("utf-8")
    ).digest()
    return Fernet(base64.urlsafe_b64encode(raw_key))


def _read_shield_registry() -> dict[str, Any]:
    with suppress(Exception):
        if os.path.exists(_SHIELD_REGISTRY_FILE):
            with open(_SHIELD_REGISTRY_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
                if isinstance(data, dict):
                    data.setdefault("agents", {})
                    return data
    return {"agents": {}, "last_run": "", "last_summary": ""}


def _write_shield_registry(data: dict[str, Any]) -> None:
    tmp = f"{_SHIELD_REGISTRY_FILE}.tmp"
    with suppress(Exception):
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        os.replace(tmp, _SHIELD_REGISTRY_FILE)


def _mark_agents_shielded(items: list[tuple[str, str]]) -> None:
    if not items:
        return
    reg = _read_shield_registry()
    ag_map = reg.setdefault("agents", {})
    now_iso = djangotime.now().isoformat()
    for aid, host in items:
        if aid:
            ag_map[aid] = {
                "version": HA_SHIELD_VERSION,
                "applied_at": now_iso,
                "hostname": host,
            }
    _write_shield_registry(reg)


def _is_agent_shield_fresh(reg_agents: dict[str, Any], agent_id: str, max_days: int = 7) -> bool:
    rec = reg_agents.get(agent_id)
    if not isinstance(rec, dict) or rec.get("version") != HA_SHIELD_VERSION:
        return False
    raw_ts = str(rec.get("applied_at") or "")
    if not raw_ts:
        return False
    with suppress(Exception):
        dt_obj = djangotime.datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
        if djangotime.is_naive(dt_obj):
            dt_obj = djangotime.make_aware(dt_obj, djangotime.utc)
        return (djangotime.now() - dt_obj) < timedelta(days=max_days)
    return False


def load_ad_autopilot_config() -> dict[str, Any]:
    default_cfg = {
        "enabled": True,
        "username": "",
        "password": "",
        "probe_agent_id": "",
        "disable_sleep": True,
        "force_unpause_mesh": False,
        "updated_at": "",
        "updated_by": "",
    }
    if not os.path.exists(_AUTOPILOT_CRED_FILE):
        return default_cfg
    try:
        with open(_AUTOPILOT_CRED_FILE, "rb") as fh:
            token = fh.read().strip()
        if not token:
            return default_cfg
        raw = _get_autopilot_fernet().decrypt(token)
        parsed = json.loads(raw.decode("utf-8"))
        if isinstance(parsed, dict):
            default_cfg.update(parsed)
            return default_cfg
    except Exception:
        return default_cfg
    return default_cfg


def save_ad_autopilot_config(
    *,
    enabled: bool = True,
    username: str = "",
    password: str | None = None,
    probe_agent_id: str = "",
    disable_sleep: bool = True,
    force_unpause_mesh: bool = False,
    updated_by: str = "",
) -> dict[str, Any]:
    existing = load_ad_autopilot_config()
    eff_user = username.strip() if username is not None else existing.get("username", "")
    eff_pass = (
        password
        if (password is not None and password != "")
        else existing.get("password", "")
    )
    payload = {
        "enabled": bool(enabled),
        "username": eff_user,
        "password": eff_pass,
        "probe_agent_id": str(probe_agent_id or existing.get("probe_agent_id") or "").strip(),
        "disable_sleep": bool(disable_sleep),
        "force_unpause_mesh": bool(force_unpause_mesh),
        "updated_at": djangotime.now().isoformat(),
        "updated_by": str(updated_by or existing.get("updated_by") or ""),
    }
    enc = _get_autopilot_fernet().encrypt(
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
    )
    tmp = f"{_AUTOPILOT_CRED_FILE}.tmp"
    with open(tmp, "wb") as fh:
        fh.write(enc)
    with suppress(Exception):
        os.chmod(tmp, 0o600)
    os.replace(tmp, _AUTOPILOT_CRED_FILE)
    return get_ad_autopilot_public_status()


def clear_ad_autopilot_config() -> dict[str, Any]:
    with suppress(Exception):
        if os.path.exists(_AUTOPILOT_CRED_FILE):
            os.remove(_AUTOPILOT_CRED_FILE)
    return get_ad_autopilot_public_status()


def ad_autopilot_is_ready() -> bool:
    cfg = load_ad_autopilot_config()
    return bool(cfg.get("enabled") and cfg.get("username") and cfg.get("password"))


def get_ad_autopilot_public_status() -> dict[str, Any]:
    cfg = load_ad_autopilot_config()
    reg = _read_shield_registry()
    reg_agents = reg.get("agents") or {}
    shielded_count = sum(
        1 for aid in reg_agents if _is_agent_shield_fresh(reg_agents, aid, max_days=30)
    )
    return {
        "enabled": bool(cfg.get("enabled", True)),
        "ad_configured": bool(cfg.get("username") and cfg.get("password")),
        "ad_username": str(cfg.get("username") or ""),
        "probe_agent_id": str(cfg.get("probe_agent_id") or ""),
        "disable_sleep": bool(cfg.get("disable_sleep", True)),
        "force_unpause_mesh": bool(cfg.get("force_unpause_mesh", False)),
        "updated_at": str(cfg.get("updated_at") or ""),
        "updated_by": str(cfg.get("updated_by") or ""),
        "shielded_count": shielded_count,
        "last_run": str(reg.get("last_run") or ""),
        "last_summary": str(reg.get("last_summary") or ""),
        "interval_minutes": 5,
    }


def _pick_system_domain_probe(preferred_agent_id: str = "") -> Agent | None:
    win_agents = list(
        Agent.objects.defer(*AGENT_DEFER)
        .filter(plat=AgentPlat.WINDOWS)
        .order_by("-last_seen")
    )
    online_win = [a for a in win_agents if a.status == AGENT_STATUS_ONLINE]
    if not online_win:
        return None
    if preferred_agent_id:
        for ag in online_win:
            if ag.agent_id == preferred_agent_id:
                return ag

    def _score(ag: Agent) -> tuple[int, int, int]:
        wmi = ag.wmi_detail or {}
        comp = wmi.get("comp_sys") if isinstance(wmi, dict) else None
        if isinstance(comp, list) and comp:
            comp = comp[0]
        if isinstance(comp, list) and comp:
            comp = comp[0]
        in_dom = bool(isinstance(comp, dict) and comp.get("PartOfDomain"))
        role = int(comp.get("DomainRole") or 0) if isinstance(comp, dict) else 0
        is_dc = 1 if role in (4, 5) else 0
        is_srv = 1 if ag.monitoring_type == "server" else 0
        return (is_dc, 1 if in_dom else 0, is_srv)

    online_win.sort(key=_score, reverse=True)
    return online_win[0]


def recover_single_agent_via_ad_autopilot(agent: Agent) -> tuple[bool, str, dict[str, Any]]:
    """
    Zero-touch LAN AD recovery for a single offline/overdue Windows agent using the
    Fernet-encrypted AD Autopilot credential (used by TakeControl auto-recovery & Recover Mesh fallback).
    """
    if agent.plat != AgentPlat.WINDOWS:
        return False, "Recuperação LAN AD disponível apenas para Windows.", {}
    cfg = load_ad_autopilot_config()
    if not (cfg.get("enabled") and cfg.get("username") and cfg.get("password")):
        return False, "Piloto Automático AD ainda não possui conta Admin AD configurada.", {}
    probe = _pick_system_domain_probe(str(cfg.get("probe_agent_id") or ""))
    if not probe:
        return False, "Nenhum agente Windows online disponível como ponte LAN no domínio.", {}

    pause_map = get_mesh_pause_map()
    is_bank_protected = agent.agent_id in pause_map
    reg_payloads = _build_agent_reg_payloads([agent])
    ps_script = build_windows_ha_shield_ps1(
        keep_mesh_paused=is_bank_protected,
        force_unpause_mesh=bool(cfg.get("force_unpause_mesh", False)),
        disable_sleep=bool(cfg.get("disable_sleep", True)),
        result_json_path=r"C:\Windows\Temp\trmm-shield-res.json",
        reg_restore=reg_payloads.get(agent.agent_id),
        force_restart_tac=True,
    )
    shield_b64 = base64.b64encode(ps_script.encode("utf-8")).decode("ascii")
    ok_lan, lan_results, err_msg = _run_lan_shield_via_probe(
        probe,
        targets=[
            {
                "agent_id": agent.agent_id,
                "hostname": agent.hostname,
                "ip": _agent_primary_local_ip(agent),
                "reg_restore": reg_payloads.get(agent.agent_id),
            }
        ],
        shield_b64=shield_b64,
        username=str(cfg.get("username") or ""),
        password=str(cfg.get("password") or ""),
    )
    if not ok_lan or not lan_results:
        return False, err_msg or "Falha na recuperação automática via LAN AD.", {}

    item = lan_results[0]
    if item.get("success"):
        live_nid = str(item.get("mesh_node_id") or "").strip()
        if live_nid and len(live_nid) >= 32 and agent.mesh_node_id != live_nid:
            with suppress(Exception):
                agent.mesh_node_id = live_nid
                agent.save(update_fields=["mesh_node_id"])
                sync_mesh_perms_task.delay()
        if not is_bank_protected or bool(cfg.get("force_unpause_mesh", False)):
            clear_agent_mesh_pause_record(agent.agent_id)
        if item.get("watchdog_installed"):
            _mark_agents_shielded([(agent.agent_id, agent.hostname)])
        causes = "; ".join(item.get("causes") or [])
        return (
            True,
            f"Reativado automaticamente via Rede AD ({item.get('method', 'LAN')}): {item.get('detail') or causes}",
            item,
        )
    return False, str(item.get("detail") or "Computador não respondeu na rede LAN."), item


class FleetAccessShieldView(APIView):
    """
    GET  /agents/fleet-access-shield/  -> Real-time Fleet NATS + MeshCentral connectivity health & root-cause matrix
    POST /agents/fleet-access-shield/  -> Execute mass HA Shield (online via NATS), Mesh resurrection, LAN AD recovery
                                          for Overdue/Offline PCs, or hardened NATS config reload.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request) -> Response:
        from agents.views_enhanced import _pick_domain_probe_agent

        agents = list(
            Agent.objects.filter_by_role(request.user)
            .defer(*AGENT_DEFER)
            .select_related("site__client")
            .order_by("hostname")
        )
        pause_map = get_mesh_pause_map()
        shield_reg = _read_shield_registry()
        shield_reg_agents = shield_reg.get("agents") or {}

        mesh_live = {"mesh_reachable": False, "nodes": {}}
        with suppress(Exception):
            uri = get_mesh_ws_url()
            if uri:
                mesh_live = get_all_mesh_nodes_live_map(uri, open_timeout=3.0)

        mesh_nodes: dict[str, dict[str, Any]] = mesh_live.get("nodes") or {}
        mesh_reachable = bool(mesh_live.get("mesh_reachable"))

        rows: list[dict[str, Any]] = []
        counts = {
            "total": len(agents),
            "online": 0,
            "offline": 0,
            "overdue": 0,
            "mesh_connected": 0,
            "mesh_disconnected_online": 0,
            "mesh_recoverable_overdue": 0,
            "mesh_paused_temp": 0,
            "mesh_paused_perm": 0,
            "healthy_both": 0,
        }

        for ag in agents:
            st = ag.status
            if st == AGENT_STATUS_ONLINE:
                counts["online"] += 1
            elif st == AGENT_STATUS_OVERDUE:
                counts["overdue"] += 1
            else:
                counts["offline"] += 1

            is_xp = is_xp_native_agent(ag)
            hex_nid = ag.hex_mesh_node_id
            m_info = mesh_nodes.get(hex_nid) if (hex_nid and hex_nid != "error") else None
            mesh_found = m_info is not None
            mesh_conn = bool(m_info.get("connected")) if m_info else False
            if mesh_conn:
                counts["mesh_connected"] += 1

            p_rec = pause_map.get(ag.agent_id) or {}
            p_mode = str(p_rec.get("mode") or "")
            is_bank_protected = ag.agent_id in pause_map
            if p_mode == "permanent":
                counts["mesh_paused_perm"] += 1
            elif p_mode == "temporary":
                counts["mesh_paused_temp"] += 1

            if st == AGENT_STATUS_ONLINE and not mesh_conn and not is_bank_protected and not is_xp:
                counts["mesh_disconnected_online"] += 1
            if st != AGENT_STATUS_ONLINE and mesh_conn and not is_xp:
                counts["mesh_recoverable_overdue"] += 1
            if st == AGENT_STATUS_ONLINE and (mesh_conn or is_bank_protected or is_xp):
                counts["healthy_both"] += 1

            # Determine clear priority & Portuguese issue description
            if is_xp and st == AGENT_STATUS_ONLINE:
                severity = "healthy"
                issue = "Agente Nativo Windows XP (Online com Controle Remoto HTML5 + CMD)"
            elif is_xp:
                severity = "warning"
                issue = "Agente Nativo Windows XP Offline — verificar se o computador está ligado/na rede"
            elif st == AGENT_STATUS_OVERDUE and mesh_conn:
                severity = "critical_mesh_up"
                issue = "Sinal Vermelho (NATS Overdue), mas Mesh está ONLINE — recuperável em 1 clique via Mesh!"
            elif st == AGENT_STATUS_OVERDUE and is_bank_protected:
                severity = "critical"
                issue = "Sinal Vermelho (Overdue) — Modo Banco protegido (recupera só Tactical, mantém Mesh desativado)"
            elif st == AGENT_STATUS_OVERDUE:
                severity = "critical"
                issue = "Sinal Vermelho (Overdue) + Mesh Desconectado — recuperar via Rede AD (SMB/WinRM)"
            elif st != AGENT_STATUS_ONLINE and mesh_conn:
                severity = "warning_mesh_up"
                issue = "Offline no NATS, mas Mesh está ONLINE — recuperável via Mesh"
            elif st != AGENT_STATUS_ONLINE and is_bank_protected:
                severity = "warning"
                issue = "Offline no NATS — Modo Banco protegido (mantém Mesh desativado)"
            elif st != AGENT_STATUS_ONLINE:
                severity = "warning"
                issue = "Offline no NATS + Mesh Desconectado — verificar via Rede AD"
            elif is_bank_protected:
                severity = "banking_perm"
                issue = "Protegido — Mesh Desativado (Modo Banco — Piloto Automático NUNCA religa o Mesh)"
            elif not mesh_conn and mesh_reachable:
                severity = "mesh_down"
                issue = "Online no NATS, mas Mesh Desconectado — blindar e religar Mesh Automático"
            else:
                severity = "healthy"
                issue = "Saudável (NATS + Mesh Online)"

            rows.append(
                {
                    "agent_id": ag.agent_id,
                    "hostname": ag.hostname,
                    "client": ag.client.name,
                    "site": ag.site.name,
                    "site_id": ag.site_id,
                    "plat": ag.plat,
                    "monitoring_type": ag.monitoring_type,
                    "status": st,
                    "last_seen": ag.last_seen.isoformat() if ag.last_seen else None,
                    "local_ip": _agent_primary_local_ip(ag),
                    "logged_in_username": ag.logged_in_username or ag.last_logged_in_user or "",
                    "mesh_node_id": ag.mesh_node_id or "",
                    "mesh_node_found": mesh_found,
                    "mesh_connected": mesh_conn,
                    "mesh_pause_mode": p_mode,
                    "shielded": _is_agent_shield_fresh(shield_reg_agents, ag.agent_id, max_days=30),
                    "severity": severity,
                    "issue": issue,
                    "needs_action": severity in ("critical", "critical_mesh_up", "warning", "warning_mesh_up", "mesh_down"),
                }
            )

        # Sort most urgent problems first (Overdue -> Offline -> Mesh Down -> Healthy)
        prio = {
            "critical_mesh_up": 0,
            "critical": 1,
            "warning_mesh_up": 2,
            "mesh_down": 3,
            "warning": 4,
            "banking_perm": 5,
            "healthy": 6,
        }
        rows.sort(key=lambda r: (prio.get(r["severity"], 9), (r["hostname"] or "").lower()))

        probe, available_probes = _pick_domain_probe_agent(request.user)
        return Response(
            {
                "mesh_reachable": mesh_reachable,
                "counts": counts,
                "autopilot": get_ad_autopilot_public_status(),
                "agents": rows,
                "probe_agent": {
                    "agent_id": probe.agent_id,
                    "hostname": probe.hostname,
                }
                if probe
                else None,
                "available_probes": available_probes,
                "domain_hint": _build_domain_hint(agents),
                "timestamp": djangotime.now().isoformat(),
            }
        )

    def post(self, request) -> Response:
        from agents.views_enhanced import _pick_domain_probe_agent, _wrap_ps_utf8_b64

        if not _has_perm(request, "can_send_cmd"):
            return notify_error("Permissão insuficiente para executar recuperação e blindagem.")

        mode = str(request.data.get("mode") or "shield_online").strip().lower()
        force_unpause_mesh = bool(request.data.get("force_unpause_mesh", False))
        disable_sleep = bool(request.data.get("disable_sleep", True))
        requested_ids = request.data.get("agent_ids") or []
        if not isinstance(requested_ids, list):
            requested_ids = []
        requested_set = {str(x).strip() for x in requested_ids if str(x).strip()}

        if mode == "save_autopilot":
            if not _has_perm(request, "can_manage_agents"):
                return notify_error("Permissão insuficiente para configurar o Piloto Automático AD.")
            ap_enabled = bool(request.data.get("enabled", True))
            ap_user = str(request.data.get("username") or "").strip()
            ap_pass = request.data.get("password")
            ap_probe = str(request.data.get("probe_agent_id") or "").strip()
            existing_ap = load_ad_autopilot_config()
            if ap_enabled and not (ap_user or existing_ap.get("username")):
                return notify_error("Informe o usuário Admin do AD para ativar a recuperação automática.")
            if ap_enabled and not (ap_pass or existing_ap.get("password")):
                return notify_error("Informe a senha Admin do AD para ativar a recuperação automática.")
            pub = save_ad_autopilot_config(
                enabled=ap_enabled,
                username=ap_user or str(existing_ap.get("username") or ""),
                password=str(ap_pass) if ap_pass else None,
                probe_agent_id=ap_probe,
                disable_sleep=disable_sleep,
                force_unpause_mesh=force_unpause_mesh,
                updated_by=request.user.username,
            )
            with suppress(Exception):
                from agents.tasks import auto_heal_mesh_and_overdue_agents_task

                auto_heal_mesh_and_overdue_agents_task.delay()
            with suppress(Exception):
                AuditLog.objects.create(
                    username=request.user.username,
                    object_type="core",
                    action=AuditActionType.MODIFY,
                    message=f"{request.user.username} configurou Piloto Automático HA do AD (criptografado, 5 min).",
                    debug_info={"ip": getattr(request, "_client_ip", ""), "enabled": ap_enabled, "ad_user": pub["ad_username"]},
                )
            return Response(
                {
                    "mode": mode,
                    "autopilot": pub,
                    "message": "Piloto Automático 100% ATIVADO! Conta AD salva com criptografia Fernet e varredura imediata disparada em segundo plano (roda a cada 5 min).",
                }
            )

        if mode == "clear_autopilot":
            pub = clear_ad_autopilot_config()
            return Response(
                {
                    "mode": mode,
                    "autopilot": pub,
                    "message": "Credencial AD do Piloto Automático removida do servidor.",
                }
            )

        if mode == "reload_nats_ha":
            try:
                reload_nats()
                return Response(
                    {
                        "mode": mode,
                        "message": "Configuração NATS de Alta Disponibilidade (ping 30s / ping_max 5 / write_deadline 15s) aplicada e recarregada!",
                    }
                )
            except Exception as exc:
                return notify_error(f"Falha ao recarregar NATS: {exc}")

        agents_qs = (
            Agent.objects.filter_by_role(request.user)
            .defer(*AGENT_DEFER)
            .select_related("site__client")
        )
        if requested_set:
            agents_qs = agents_qs.filter(agent_id__in=requested_set)
        agents = list(agents_qs)

        # MODE A: Shield ONLINE Windows agents concurrently over NATS
        if mode == "shield_online":
            targets = [
                a
                for a in agents
                if a.plat == AgentPlat.WINDOWS
                and a.status == AGENT_STATUS_ONLINE
                and not is_xp_native_agent(a)
            ]
            if not targets:
                return Response(
                    {
                        "mode": mode,
                        "total": 0,
                        "succeeded": 0,
                        "results": [],
                        "message": "Nenhum agente Windows online encontrado para blindagem via NATS.",
                    }
                )

            pause_map = get_mesh_pause_map()
            reg_payloads = _build_agent_reg_payloads(targets)

            async def _shield_all(agent_list: list[Agent]) -> list[dict[str, Any]]:
                sem = asyncio.Semaphore(15)

                async def _one(ag: Agent) -> dict[str, Any]:
                    async with sem:
                        is_bank = (ag.agent_id in pause_map) and (not force_unpause_mesh)
                        ps_code = build_windows_ha_shield_ps1(
                            keep_mesh_paused=is_bank,
                            force_unpause_mesh=force_unpause_mesh,
                            disable_sleep=disable_sleep,
                            reg_restore=reg_payloads.get(ag.agent_id),
                            force_restart_tac=False,
                        )
                        wrapped = _wrap_ps_utf8_b64(ps_code)
                        raw = "timeout"
                        with suppress(Exception):
                            raw = await ag.nats_cmd(
                                {
                                    "func": "runscriptfull",
                                    "timeout": 45,
                                    "script_args": [],
                                    "payload": {"code": wrapped, "shell": "powershell"},
                                    "run_as_user": False,
                                    "env_vars": [],
                                },
                                timeout=50,
                            )
                        if raw in ("timeout", "natsdown", "error", None):
                            return {
                                "agent_id": ag.agent_id,
                                "hostname": ag.hostname,
                                "ip": _agent_primary_local_ip(ag),
                                "success": False,
                                "method": "NATS",
                                "status": "timeout",
                                "causes": [f"Sem resposta NATS ({raw})"],
                                "fixes": [],
                                "detail": "Agente não respondeu via NATS durante a blindagem.",
                            }
                        parsed = _parse_shield_json_output(raw)
                        if not parsed:
                            return {
                                "agent_id": ag.agent_id,
                                "hostname": ag.hostname,
                                "ip": _agent_primary_local_ip(ag),
                                "success": False,
                                "method": "NATS",
                                "status": "parse_error",
                                "causes": ["Retorno não estruturado do agente"],
                                "fixes": [],
                                "detail": str(raw)[:260],
                            }
                        return {
                            "agent_id": ag.agent_id,
                            "hostname": ag.hostname,
                            "ip": _agent_primary_local_ip(ag),
                            "success": bool(parsed.get("ok")),
                            "method": "NATS",
                            "status": "shielded" if parsed.get("ok") else "partial",
                            "causes": parsed.get("causes") or [],
                            "fixes": parsed.get("fixes") or [],
                            "mesh_node_id": str(parsed.get("mesh_node_id") or ""),
                            "mesh_paused_perm": bool(parsed.get("mesh_paused_perm")),
                            "tac_after": str(parsed.get("tac_after") or ""),
                            "mesh_after": str(parsed.get("mesh_after") or ""),
                            "detail": (
                                f"Tactical: {parsed.get('tac_before', '?')}→{parsed.get('tac_after', '?')} | "
                                f"Mesh: {parsed.get('mesh_before', '?')}→{parsed.get('mesh_after', '?')}"
                            ),
                        }

                return await asyncio.gather(*[_one(a) for a in agent_list])

            results = asyncio.run(_shield_all(targets))
            agent_map = {a.agent_id: a for a in targets}
            now_ts = djangotime.now()
            any_node_updated = False
            shielded_ok: list[tuple[str, str]] = []
            for r in results:
                ag = agent_map.get(r["agent_id"])
                if not ag:
                    continue
                if r.get("success"):
                    shielded_ok.append((ag.agent_id, ag.hostname))
                    ag.last_seen = now_ts
                    update_fields = ["last_seen"]
                    live_nid = str(r.get("mesh_node_id") or "").strip()
                    if live_nid and len(live_nid) >= 32 and ag.mesh_node_id != live_nid:
                        ag.mesh_node_id = live_nid
                        update_fields.append("mesh_node_id")
                        any_node_updated = True
                    with suppress(Exception):
                        ag.save(update_fields=update_fields)
                    if (ag.agent_id in pause_map) and (not force_unpause_mesh):
                        pass  # Strictly preserve existing 'Mesh Desativado' record & note!
                    elif not r.get("mesh_paused_perm"):
                        clear_agent_mesh_pause_record(ag.agent_id)
                    else:
                        set_agent_mesh_pause_record(
                            ag.agent_id,
                            mode="permanent",
                            updated_by=request.user.username,
                        )

            _mark_agents_shielded(shielded_ok)
            if any_node_updated or results:
                with suppress(Exception):
                    sync_mesh_perms_task.delay()

            succeeded = sum(1 for r in results if r.get("success"))
            with suppress(Exception):
                AuditLog.objects.create(
                    username=request.user.username,
                    object_type="core",
                    action=AuditActionType.MODIFY,
                    message=f"{request.user.username} aplicou Escudo HA (Watchdog + Mesh + Defender) em {succeeded}/{len(results)} agentes online.",
                    debug_info={"ip": getattr(request, "_client_ip", ""), "mode": mode},
                )
            return Response(
                {
                    "mode": mode,
                    "total": len(results),
                    "succeeded": succeeded,
                    "results": results,
                    "message": f"Blindagem concluída: {succeeded} de {len(results)} computador(es) online protegidos com Watchdog 5min + Mesh Automático.",
                }
            )

        # MODE B: Resurrect Overdue/Offline agents whose Mesh Agent IS currently connected!
        if mode == "recover_via_mesh":
            uri = ""
            with suppress(Exception):
                uri = get_mesh_ws_url()
            if not uri:
                return notify_error("MeshCentral não configurado neste servidor.")

            mesh_live = get_all_mesh_nodes_live_map(uri, open_timeout=3.0)
            mesh_nodes = mesh_live.get("nodes") or {}
            candidates = []
            for ag in agents:
                if ag.status == AGENT_STATUS_ONLINE or is_xp_native_agent(ag):
                    continue
                hex_nid = ag.hex_mesh_node_id
                m_info = mesh_nodes.get(hex_nid) if (hex_nid and hex_nid != "error") else None
                if m_info and m_info.get("connected"):
                    candidates.append(ag)

            if not candidates:
                return Response(
                    {
                        "mode": mode,
                        "total": 0,
                        "succeeded": 0,
                        "results": [],
                        "message": "Nenhum agente Overdue/Offline está conectado ao MeshCentral agora. Use 'Recuperar via Rede AD (SMB/WinRM)'.",
                    }
                )

            reg_payloads = _build_agent_reg_payloads(candidates)
            batch_items: list[tuple[str, str, int, int]] = []
            for ag in candidates:
                if ag.plat == AgentPlat.WINDOWS:
                    cmd = _build_mesh_reg_restore_cmd(reg_payloads.get(ag.agent_id))
                    shell = 1
                elif ag.plat == AgentPlat.DARWIN:
                    cmd, shell = "launchctl kickstart -k system/tacticalagent", 3
                else:
                    cmd, shell = "systemctl restart tacticalagent.service", 3
                batch_items.append((ag.mesh_node_id, cmd, shell, 0))

            outcomes: dict[str, str] = {}
            batch_err = ""
            try:
                outcomes = asyncio.run(send_commands_batch_with_mesh(batch_items, uri))
            except Exception as exc:
                batch_err = str(exc)

            results: list[dict[str, Any]] = []
            for ag in candidates:
                out_status = outcomes.get(ag.mesh_node_id, f"error: {batch_err or 'ws_failed'}")
                if out_status == "ok":
                    results.append(
                        {
                            "agent_id": ag.agent_id,
                            "hostname": ag.hostname,
                            "ip": _agent_primary_local_ip(ag),
                            "success": True,
                            "method": "MeshCentral",
                            "status": "dispatched",
                            "causes": ["NATS estava Overdue, porém Mesh estava conectado"],
                            "fixes": ["Registro TacticalRMM restaurado + serviço tacticalrmm reiniciado via MeshCentral"],
                            "detail": "Restauração de registro + reinício enviados via túnel MeshCentral. Aguarde ~15s para o sinal ficar verde.",
                        }
                    )
                else:
                    results.append(
                        {
                            "agent_id": ag.agent_id,
                            "hostname": ag.hostname,
                            "ip": _agent_primary_local_ip(ag),
                            "success": False,
                            "method": "MeshCentral",
                            "status": "failed",
                            "causes": [out_status],
                            "fixes": [],
                            "detail": f"Erro ao enviar via MeshCentral: {out_status}",
                        }
                    )

            succeeded = sum(1 for r in results if r.get("success"))
            return Response(
                {
                    "mode": mode,
                    "total": len(results),
                    "succeeded": succeeded,
                    "results": results,
                    "message": f"Recuperação via MeshCentral enviada para {succeeded} de {len(results)} computador(es).",
                }
            )

        # MODE C: Recover ALREADY-RED (Overdue / Offline) Windows PCs over LAN via AD Probe (WinRM / SMB+SchTasks / WMI)
        if mode == "recover_via_ad":
            preferred_id = request.data.get("probe_agent_id")
            probe, _ = _pick_domain_probe_agent(
                request.user, preferred_agent_id=preferred_id
            )
            if not probe:
                return notify_error(
                    "Nenhum agente Windows online encontrado para atuar como ponte na rede AD."
                )
            if not _has_perm_on_agent(request.user, probe.agent_id):
                return notify_error("Sem permissão no agente ponte selecionado.")

            username = str(request.data.get("username") or "").strip()
            password = str(request.data.get("password") or "")
            if not username or not password:
                saved_ap = load_ad_autopilot_config()
                if saved_ap.get("enabled") and saved_ap.get("username") and saved_ap.get("password"):
                    username = str(saved_ap["username"])
                    password = str(saved_ap["password"])
            if not username or not password:
                return notify_error(
                    "Informe um usuário e senha de Administrador do Domínio (AD) ou salve no Piloto Automático para acessar os computadores vermelhos pela rede."
                )

            raw_hosts = request.data.get("hostnames") or []
            target_objs: list[dict[str, str]] = []
            seen_h: set[str] = set()
            host_re = re.compile(r"^[A-Za-z0-9._-]+$")

            if requested_set:
                for ag in agents:
                    if ag.plat != AgentPlat.WINDOWS or is_xp_native_agent(ag):
                        continue
                    key = (ag.hostname or "").strip().upper()
                    if key and key not in seen_h:
                        seen_h.add(key)
                        target_objs.append(
                            {
                                "agent_id": ag.agent_id,
                                "hostname": ag.hostname,
                                "ip": _agent_primary_local_ip(ag),
                            }
                        )
            elif isinstance(raw_hosts, list) and raw_hosts:
                by_host = {(a.hostname or "").upper(): a for a in agents}
                for h in raw_hosts:
                    val = str(h or "").strip()
                    if not val or not host_re.match(val) or val.startswith("-"):
                        continue
                    key = val.upper()
                    if key not in seen_h:
                        seen_h.add(key)
                        matched = by_host.get(key) or by_host.get(key.split(".")[0])
                        target_objs.append(
                            {
                                "agent_id": matched.agent_id if matched else "",
                                "hostname": val,
                                "ip": _agent_primary_local_ip(matched) if matched else "",
                            }
                        )
            else:
                for ag in agents:
                    if ag.plat == AgentPlat.WINDOWS and ag.status != AGENT_STATUS_ONLINE and not is_xp_native_agent(ag):
                        key = (ag.hostname or "").strip().upper()
                        if key and key not in seen_h:
                            seen_h.add(key)
                            target_objs.append(
                                {
                                    "agent_id": ag.agent_id,
                                    "hostname": ag.hostname,
                                    "ip": _agent_primary_local_ip(ag),
                                }
                            )

            if not target_objs:
                return Response(
                    {
                        "mode": mode,
                        "total": 0,
                        "succeeded": 0,
                        "results": [],
                        "message": "Nenhum computador Windows desconectado/selecionado para recuperar via AD.",
                    }
                )
            if len(target_objs) > 20:
                return notify_error(
                    "Envie no máximo 20 computadores por lote para garantir estabilidade."
                )

            pause_map = get_mesh_pause_map()
            by_aid = {a.agent_id: a for a in agents}
            reg_payloads = _build_agent_reg_payloads(
                [by_aid[t["agent_id"]] for t in target_objs if t.get("agent_id") in by_aid]
            )
            for t in target_objs:
                if t.get("agent_id") in reg_payloads:
                    t["reg_restore"] = reg_payloads[t["agent_id"]]

            regular_targets = [
                t for t in target_objs if force_unpause_mesh or (t["agent_id"] not in pause_map)
            ]
            bank_targets = [
                t for t in target_objs if (not force_unpause_mesh) and (t["agent_id"] in pause_map)
            ]

            lan_results: list[dict[str, Any]] = []
            if regular_targets:
                ps_reg = build_windows_ha_shield_ps1(
                    keep_mesh_paused=False,
                    force_unpause_mesh=force_unpause_mesh,
                    disable_sleep=disable_sleep,
                    result_json_path=r"C:\Windows\Temp\trmm-shield-res.json",
                    force_restart_tac=True,
                )
                ok_lan, reg_rows, err_msg = _run_lan_shield_via_probe(
                    probe,
                    targets=regular_targets,
                    shield_b64=base64.b64encode(ps_reg.encode("utf-8")).decode("ascii"),
                    username=username,
                    password=password,
                )
                if not ok_lan:
                    return notify_error(err_msg)
                lan_results.extend(reg_rows)

            if bank_targets:
                ps_bank = build_windows_ha_shield_ps1(
                    keep_mesh_paused=True,
                    force_unpause_mesh=False,
                    disable_sleep=disable_sleep,
                    result_json_path=r"C:\Windows\Temp\trmm-shield-res.json",
                    force_restart_tac=True,
                )
                ok_bank, bank_rows, err_bank = _run_lan_shield_via_probe(
                    probe,
                    targets=bank_targets,
                    shield_b64=base64.b64encode(ps_bank.encode("utf-8")).decode("ascii"),
                    username=username,
                    password=password,
                )
                if not ok_bank and not lan_results:
                    return notify_error(err_bank)
                lan_results.extend(bank_rows)

            # Sync any live mesh_node_id returned from recovered machines (NEVER clear protected banking pause records!)
            any_synced = False
            shielded_lan: list[tuple[str, str]] = []
            for r in lan_results:
                aid = str(r.get("agent_id") or "")
                ag = by_aid.get(aid)
                if ag and r.get("success"):
                    if r.get("watchdog_installed"):
                        shielded_lan.append((ag.agent_id, ag.hostname))
                    live_nid = str(r.get("mesh_node_id") or "").strip()
                    if live_nid and len(live_nid) >= 32 and ag.mesh_node_id != live_nid:
                        with suppress(Exception):
                            ag.mesh_node_id = live_nid
                            ag.save(update_fields=["mesh_node_id"])
                            any_synced = True
                    if force_unpause_mesh or (ag.agent_id not in pause_map):
                        clear_agent_mesh_pause_record(ag.agent_id)
            _mark_agents_shielded(shielded_lan)
            if any_synced:
                with suppress(Exception):
                    sync_mesh_perms_task.delay()

            succeeded = sum(1 for r in lan_results if r.get("success"))
            with suppress(Exception):
                AuditLog.objects.create(
                    username=request.user.username,
                    agent=probe.hostname,
                    agent_id=probe.agent_id,
                    object_type="agent",
                    action=AuditActionType.MODIFY,
                    message=f"{request.user.username} executou Recuperação HA via Rede AD ({succeeded}/{len(lan_results)} recuperados).",
                    debug_info={
                        "ip": getattr(request, "_client_ip", ""),
                        "probe": probe.hostname,
                        "targets": [t["hostname"] for t in target_objs],
                        "succeeded": succeeded,
                    },
                )
            return Response(
                {
                    "mode": mode,
                    "probe": probe.hostname,
                    "total": len(lan_results),
                    "succeeded": succeeded,
                    "results": lan_results,
                    "message": (
                        f"Recuperação via Rede AD concluída: {succeeded} de {len(lan_results)} computador(es) "
                        "recuperados e blindados com Watchdog 5min."
                    ),
                }
            )

        return notify_error(f"Modo inválido: {mode}")


def run_autonomous_fleet_access_heal() -> str:
    """
    100% Zero-Touch Autonomous Celery Beat Autopilot (runs every 5 minutes):
      0. Ensures nats-rmm.conf has HA keepalive settings (ping_interval 30s / write_deadline 15s).
      1. Pings overdue/offline agents via NATS concurrently -> flips falsely-red alive PCs back to GREEN.
      2. Auto-rolls out the full HA Access Shield (5-min local Watchdog + Boot + Defender exclusions +
         Firewall TCP 443 + AC sleep off + Mesh Automatic + infinite sc failure) to up to 25 unshielded
         online Windows agents per tick (entire fleet shielded automatically with ZERO clicks!).
      3. Resurrects Overdue/Offline agents whose Mesh Agent IS connected via MeshCentral (with Watchdog).
      4. Repairs/restarts disconnected Mesh Agents on online Windows PCs (excluding permanent banking pause).
      5. When encrypted AD Autopilot credentials are configured: automatically recovers up to 15
         Overdue/Offline Windows PCs over LAN (WinRM / SMB ADMIN$+SchTasks / WMI) using an online domain probe!
      6. Auto-cleans dead offline/overdue duplicate agent rows when an online duplicate exists in the same site.
    """
    from agents.views_enhanced import _wrap_ps_utf8_b64

    # Stage 0: Ensure NATS HA config is valid (ping_interval 30s + ping_max 5, NEVER invalid max_pings_out)
    nats_conf_path = os.path.join(settings.BASE_DIR, "nats-rmm.conf")
    with suppress(Exception):
        if os.path.exists(nats_conf_path):
            with open(nats_conf_path, "r", encoding="utf-8") as fh:
                nc_raw = fh.read()
            if ('"ping_max"' not in nc_raw) or ('"max_pings_out"' in nc_raw):
                reload_nats()

    ap_cfg = load_ad_autopilot_config()
    disable_sleep = bool(ap_cfg.get("disable_sleep", True))
    force_unpause = bool(ap_cfg.get("force_unpause_mesh", False))

    agents = list(
        Agent.objects.defer(*AGENT_DEFER).select_related("site").all()
    )
    if not agents:
        return "no_agents"

    # Stage 1: Auto-wake false-overdue / false-offline agents via concurrent NATS ping
    disconnected_list = [
        a for a in agents if a.status != AGENT_STATUS_ONLINE and not is_xp_native_agent(a)
    ]
    woken_nats = 0
    if disconnected_list:
        async def _ping_disconnected(ag_list: list[Agent]) -> list[Agent]:
            sem = asyncio.Semaphore(35)
            alive: list[Agent] = []

            async def _one(ag: Agent) -> None:
                async with sem:
                    res = "timeout"
                    with suppress(Exception):
                        res = await ag.nats_cmd({"func": "ping"}, timeout=2.5)
                    if res == "pong":
                        alive.append(ag)

            await asyncio.gather(*[_one(a) for a in ag_list])
            return alive

        with suppress(Exception):
            alive_now = asyncio.run(_ping_disconnected(disconnected_list))
            now_ts = djangotime.now()
            for ag in alive_now:
                ag.last_seen = now_ts
                with suppress(Exception):
                    ag.save(update_fields=["last_seen"])
                    woken_nats += 1

    # Query live MeshCentral nodes in ONE fast WebSocket call
    uri = ""
    mesh_live: dict[str, Any] = {"mesh_reachable": False, "nodes": {}}
    with suppress(Exception):
        uri = get_mesh_ws_url()
        if uri:
            mesh_live = get_all_mesh_nodes_live_map(uri, open_timeout=3.0)
    mesh_reachable = bool(mesh_live.get("mesh_reachable"))
    mesh_nodes: dict[str, dict[str, Any]] = mesh_live.get("nodes") or {}
    pause_map = get_mesh_pause_map()
    reg = _read_shield_registry()
    reg_agents = reg.setdefault("agents", {})

    # Stage 2 + 4: Auto-shield unshielded online Windows agents AND repair online agents with disconnected Mesh
    shield_targets: list[Agent] = []
    for ag in agents:
        if ag.plat != AgentPlat.WINDOWS or ag.status != AGENT_STATUS_ONLINE or is_xp_native_agent(ag):
            continue
        is_bank_protected = ag.agent_id in pause_map
        hex_nid = ag.hex_mesh_node_id
        m_info = mesh_nodes.get(hex_nid) if (hex_nid and hex_nid != "error") else None
        mesh_conn = bool(m_info.get("connected")) if m_info else False

        is_fresh = _is_agent_shield_fresh(reg_agents, ag.agent_id, max_days=7)
        mesh_needs_fix = mesh_reachable and (not mesh_conn) and ((not is_bank_protected) or force_unpause)
        if (not is_fresh) or mesh_needs_fix:
            cd_key = f"ha_heal:shield:{ag.agent_id}"
            if not cache.get(cd_key):
                shield_targets.append(ag)
                if len(shield_targets) >= 80:
                    break

    shielded_online = 0
    any_node_updated = False
    if shield_targets:
        reg_payloads_online = _build_agent_reg_payloads(shield_targets)

        async def _auto_shield_batch(ag_list: list[Agent]) -> list[tuple[Agent, dict[str, Any]]]:
            sem = asyncio.Semaphore(12)

            async def _one(ag: Agent) -> tuple[Agent, dict[str, Any]]:
                async with sem:
                    cache.set(f"ha_heal:shield:{ag.agent_id}", 1, timeout=900)
                    is_bank = (ag.agent_id in pause_map) and (not force_unpause)
                    ps_code = build_windows_ha_shield_ps1(
                        keep_mesh_paused=is_bank,
                        force_unpause_mesh=force_unpause,
                        disable_sleep=disable_sleep,
                        reg_restore=reg_payloads_online.get(ag.agent_id),
                        force_restart_tac=False,
                    )
                    wrapped = _wrap_ps_utf8_b64(ps_code)
                    raw = "timeout"
                    with suppress(Exception):
                        raw = await ag.nats_cmd(
                            {
                                "func": "runscriptfull",
                                "timeout": 45,
                                "script_args": [],
                                "payload": {"code": wrapped, "shell": "powershell"},
                                "run_as_user": False,
                                "env_vars": [],
                            },
                            timeout=50,
                        )
                    return ag, _parse_shield_json_output(raw)

            return await asyncio.gather(*[_one(a) for a in ag_list])

        with suppress(Exception):
            batch_res = asyncio.run(_auto_shield_batch(shield_targets))
            now_ts = djangotime.now()
            newly_shielded: list[tuple[str, str]] = []
            for ag, parsed in batch_res:
                if parsed and parsed.get("ok"):
                    shielded_online += 1
                    newly_shielded.append((ag.agent_id, ag.hostname))
                    ag.last_seen = now_ts
                    u_fields = ["last_seen"]
                    live_nid = str(parsed.get("mesh_node_id") or "").strip()
                    if live_nid and len(live_nid) >= 32 and ag.mesh_node_id != live_nid:
                        ag.mesh_node_id = live_nid
                        u_fields.append("mesh_node_id")
                        any_node_updated = True
                    with suppress(Exception):
                        ag.save(update_fields=u_fields)
                    if (ag.agent_id not in pause_map) and (not parsed.get("mesh_paused_perm")):
                        clear_agent_mesh_pause_record(ag.agent_id)
            _mark_agents_shielded(newly_shielded)

    # Stage 3: Resurrect ALL Overdue/Offline agents whose Mesh Agent IS connected via ONE MeshCentral WS call!
    # Restores each PC's exact HKLM\SOFTWARE\TacticalRMM (BaseURL/ApiURL/AgentID/AgentPK/Token) via native reg.exe
    # (zero duplicates!) and restarts tacticalrmm via cmd.exe (shell=1); once online, Stage 2 installs Watchdog v3.
    resurrected_mesh = 0
    mesh_resurrected_ids: set[str] = set()
    if uri and mesh_reachable:
        mesh_candidates: list[Agent] = []
        for ag in agents:
            if ag.status == AGENT_STATUS_ONLINE or is_xp_native_agent(ag):
                continue
            hex_nid = ag.hex_mesh_node_id
            m_info = mesh_nodes.get(hex_nid) if (hex_nid and hex_nid != "error") else None
            if not (m_info and m_info.get("connected")):
                continue
            cd_key = f"ha_heal:tac:{ag.agent_id}"
            if cache.get(cd_key):
                continue
            cache.set(cd_key, 1, timeout=600)
            mesh_candidates.append(ag)

        if mesh_candidates:
            reg_payloads_mesh = _build_agent_reg_payloads(mesh_candidates)
            batch_items: list[tuple[str, str, int, int]] = []
            for ag in mesh_candidates:
                if ag.plat == AgentPlat.WINDOWS:
                    cmd = _build_mesh_reg_restore_cmd(reg_payloads_mesh.get(ag.agent_id))
                    shell = 1
                elif ag.plat == AgentPlat.DARWIN:
                    cmd, shell = "launchctl kickstart -k system/tacticalagent", 3
                else:
                    cmd, shell = "systemctl restart tacticalagent.service", 3
                batch_items.append((ag.mesh_node_id, cmd, shell, 0))
            with suppress(Exception):
                outcomes = asyncio.run(send_commands_batch_with_mesh(batch_items, uri))
                for ag in mesh_candidates:
                    if outcomes.get(ag.mesh_node_id) == "ok":
                        resurrected_mesh += 1
                        mesh_resurrected_ids.add(ag.agent_id)

    # Stage 5: Automatic LAN AD Recovery for Overdue/Offline Windows PCs when encrypted AD Autopilot is configured
    recovered_ad = 0
    if ap_cfg.get("enabled") and ap_cfg.get("username") and ap_cfg.get("password"):
        probe = _pick_system_domain_probe(str(ap_cfg.get("probe_agent_id") or ""))
        if probe:
            ad_targets: list[dict[str, str]] = []
            by_aid: dict[str, Agent] = {}
            seen_h: set[str] = set()
            # Prioritize Overdue first, then Offline (skip PCs already revived via MeshCentral in Stage 3)
            offline_win = [
                a for a in agents
                if a.plat == AgentPlat.WINDOWS
                and a.status != AGENT_STATUS_ONLINE
                and not is_xp_native_agent(a)
                and a.agent_id not in mesh_resurrected_ids
            ]
            offline_win.sort(key=lambda x: (0 if x.status == AGENT_STATUS_OVERDUE else 1, (x.hostname or "").lower()))
            for ag in offline_win:
                cd_key = f"ha_heal:ad:{ag.agent_id}"
                if cache.get(cd_key):
                    continue
                hkey = (ag.hostname or "").strip().upper()
                if not hkey or hkey in seen_h:
                    continue
                seen_h.add(hkey)
                cache.set(cd_key, 1, timeout=1500)  # 25-min cooldown per offline/red host
                by_aid[ag.agent_id] = ag
                ad_targets.append(
                    {
                        "agent_id": ag.agent_id,
                        "hostname": ag.hostname,
                        "ip": _agent_primary_local_ip(ag),
                    }
                )
                if len(ad_targets) >= 15:
                    break

            if ad_targets:
                reg_payloads_ad = _build_agent_reg_payloads(list(by_aid.values()))
                for t in ad_targets:
                    if t["agent_id"] in reg_payloads_ad:
                        t["reg_restore"] = reg_payloads_ad[t["agent_id"]]
                reg_ad = [t for t in ad_targets if force_unpause or (t["agent_id"] not in pause_map)]
                bank_ad = [t for t in ad_targets if (not force_unpause) and (t["agent_id"] in pause_map)]
                all_lan_rows: list[dict[str, Any]] = []
                if reg_ad:
                    ps_lan_reg = build_windows_ha_shield_ps1(
                        keep_mesh_paused=False,
                        force_unpause_mesh=force_unpause,
                        disable_sleep=disable_sleep,
                        result_json_path=r"C:\Windows\Temp\trmm-shield-res.json",
                        force_restart_tac=True,
                    )
                    ok_r, rows_r, _ = _run_lan_shield_via_probe(
                        probe,
                        targets=reg_ad,
                        shield_b64=base64.b64encode(ps_lan_reg.encode("utf-8")).decode("ascii"),
                        username=str(ap_cfg["username"]),
                        password=str(ap_cfg["password"]),
                    )
                    if ok_r and rows_r:
                        all_lan_rows.extend(rows_r)
                if bank_ad:
                    ps_lan_bank = build_windows_ha_shield_ps1(
                        keep_mesh_paused=True,
                        force_unpause_mesh=False,
                        disable_sleep=disable_sleep,
                        result_json_path=r"C:\Windows\Temp\trmm-shield-res.json",
                        force_restart_tac=True,
                    )
                    ok_b, rows_b, _ = _run_lan_shield_via_probe(
                        probe,
                        targets=bank_ad,
                        shield_b64=base64.b64encode(ps_lan_bank.encode("utf-8")).decode("ascii"),
                        username=str(ap_cfg["username"]),
                        password=str(ap_cfg["password"]),
                    )
                    if ok_b and rows_b:
                        all_lan_rows.extend(rows_b)

                if all_lan_rows:
                    shielded_lan: list[tuple[str, str]] = []
                    for r in all_lan_rows:
                        ag = by_aid.get(str(r.get("agent_id") or ""))
                        if ag and r.get("success"):
                            recovered_ad += 1
                            if r.get("watchdog_installed"):
                                shielded_lan.append((ag.agent_id, ag.hostname))
                            live_nid = str(r.get("mesh_node_id") or "").strip()
                            if live_nid and len(live_nid) >= 32 and ag.mesh_node_id != live_nid:
                                with suppress(Exception):
                                    ag.mesh_node_id = live_nid
                                    ag.save(update_fields=["mesh_node_id"])
                                    any_node_updated = True
                            if force_unpause or (ag.agent_id not in pause_map):
                                clear_agent_mesh_pause_record(ag.agent_id)
                    _mark_agents_shielded(shielded_lan)

    if any_node_updated or shielded_online or recovered_ad:
        with suppress(Exception):
            sync_mesh_perms_task.delay()

    # Stage 6: Auto-deduplicate dead offline/overdue duplicate hostnames when a healthy online agent exists
    deduped = 0
    with suppress(Exception):
        by_site_host: dict[tuple[int, str], list[Agent]] = {}
        for ag in Agent.objects.defer(*AGENT_DEFER).all():
            key = (ag.site_id, (ag.hostname or "").strip().lower())
            if key[1]:
                by_site_host.setdefault(key, []).append(ag)
        for group in by_site_host.values():
            if len(group) < 2:
                continue
            group.sort(
                key=lambda x: (
                    1 if x.status == AGENT_STATUS_ONLINE else 0,
                    x.last_seen or djangotime.datetime.min.replace(tzinfo=djangotime.utc),
                ),
                reverse=True,
            )
            if group[0].status == AGENT_STATUS_ONLINE:
                for stale in group[1:]:
                    if stale.status != AGENT_STATUS_ONLINE:
                        stale.delete()
                        deduped += 1

    # Stage 7: Live AD Folder/OU Move Sync (ALL AD computers, every 5 min, zero clicks!)
    # + 100% Autonomous AD Auto-Enrollment (discovers active enabled AD computers missing from
    # Tactical RMM — including CN=Computers & 'Sem GPO' OUs — and installs the agent automatically with
    # Watchdog HA v3, ZERO duplicates, and ZERO deletions!)
    ad_enrolled = 0
    ad_missing_active = 0
    ad_ou_synced = 0
    ad_ou_moved = 0
    if not cache.get("ha_heal:ad_enroll_tick"):
        probe_ad = _pick_system_domain_probe(str(ap_cfg.get("probe_agent_id") or ""))
        if probe_ad:
            cache.set("ha_heal:ad_enroll_tick", 1, timeout=240)
            ad_data_live: dict[str, Any] | None = None
            with suppress(Exception):
                ad_data_live = _fetch_ad_directory_via_probe(probe_ad)
            if isinstance(ad_data_live, dict) and ad_data_live.get("ok"):
                ad_comps_live = ad_data_live.get("computers") or []
                if isinstance(ad_comps_live, dict):
                    ad_comps_live = [ad_comps_live]
                with suppress(Exception):
                    ad_ou_synced, ad_ou_moved = _sync_clean_ad_descriptions(
                        agents,
                        ad_comps=ad_comps_live,
                        domain_dns=str(ad_data_live.get("domain") or ""),
                        return_breakdown=True,
                    )
                if ap_cfg.get("enabled") and ap_cfg.get("username") and ap_cfg.get("password"):
                    with suppress(Exception):
                        ad_enrolled, ad_missing_active = _run_autonomous_ad_auto_enroll(
                            probe_ad,
                            username=str(ap_cfg["username"]),
                            password=str(ap_cfg["password"]),
                            existing_agents=agents,
                            max_per_batch=15,
                            preloaded_ad_data=ad_data_live,
                        )

    summary = (
        f"nats_woken={woken_nats} shielded_online={shielded_online} "
        f"resurrected_mesh={resurrected_mesh} recovered_ad={recovered_ad} "
        f"ad_enrolled={ad_enrolled}/{ad_missing_active} "
        f"ad_ou_sync={ad_ou_synced}(moved={ad_ou_moved}) deduped={deduped}"
    )
    reg_after = _read_shield_registry()
    reg_after["last_run"] = djangotime.now().isoformat()
    reg_after["last_summary"] = summary
    _write_shield_registry(reg_after)
    return summary


def _fetch_ad_directory_via_probe(probe: Agent, timeout: int = 60) -> dict[str, Any] | None:
    """Queries live Active Directory computers & Distinguished Names via an online domain probe."""
    from agents.views_enhanced import _build_ad_audit_ps_script, _run_probe_powershell

    ok_ad, raw_ad = _run_probe_powershell(probe, _build_ad_audit_ps_script(), timeout=timeout)
    if not ok_ad or not raw_ad:
        return None
    raw_str = str(raw_ad).strip()
    s_idx = raw_str.find("{")
    e_idx = raw_str.rfind("}")
    if s_idx == -1 or e_idx <= s_idx:
        return None
    try:
        ad_data = json.loads(raw_str[s_idx : e_idx + 1])
    except Exception:
        return None
    return ad_data if isinstance(ad_data, dict) and ad_data.get("ok") else None


def _run_autonomous_ad_auto_enroll(
    probe: Agent,
    *,
    username: str,
    password: str,
    existing_agents: list[Agent],
    max_per_batch: int = 12,
    active_days: int = 90,
    preloaded_ad_data: dict[str, Any] | None = None,
) -> tuple[int, int]:
    """
    Queries Active Directory via `probe` (Domain Controller / domain probe), finds all enabled AD computers
    active within `active_days` that are NOT yet registered in Tactical RMM (zero duplicates, zero deletions),
    and pushes the fixed Tactical RMM Windows installer (`-m install` + Inno Setup silent extraction +
    Watchdog HA v3 + local registry backup) via WinRM -> SMB ADMIN$+SchTasks -> WMI-DCOM.
    Returns `(dispatched_ok_count, total_missing_active_count)`.
    """
    from datetime import datetime as dt_cls

    from knox.models import AuthToken

    from accounts.models import User
    from agents.utils import get_agent_url
    from agents.views_enhanced import (
        _flatten_wmi_section,
        _run_probe_powershell,
    )
    from core.utils import token_is_valid
    from tacticalrmm.constants import GoArch

    # 1. Use preloaded live AD directory data when available (avoids duplicate LDAP query per tick)
    ad_data = preloaded_ad_data if isinstance(preloaded_ad_data, dict) else _fetch_ad_directory_via_probe(probe)
    if not ad_data or not ad_data.get("ok"):
        return 0, 0

    ad_comps = ad_data.get("computers") or []
    if isinstance(ad_comps, dict):
        ad_comps = [ad_comps]

    # 1b. Self-heal corrupted '\ufffd', fill blanks & sync AD OU/folder moves when called standalone
    if preloaded_ad_data is None:
        with suppress(Exception):
            _sync_clean_ad_descriptions(
                existing_agents,
                ad_comps=ad_comps,
                domain_dns=str(ad_data.get("domain") or ""),
            )

    # 2. Build exhaustive lookup of ALL existing Tactical RMM agents (zero duplicates!)
    existing_keys: set[str] = set()
    for ag in existing_agents:
        if ag.hostname:
            h_up = ag.hostname.strip().upper()
            existing_keys.add(h_up)
            existing_keys.add(h_up.split(".")[0])
        comp_sys = _flatten_wmi_section((ag.wmi_detail or {}).get("comp_sys"))
        for field in ("Name", "DNSHostName", "Caption"):
            val = str(comp_sys.get(field) or "").strip().upper()
            if val:
                existing_keys.add(val)
                existing_keys.add(val.split(".")[0])

    # 3. Filter active enabled AD computers missing from Tactical RMM (newest logon first!)
    now_utc = djangotime.now()
    host_re = re.compile(r"^[A-Za-z0-9._-]+$")
    candidates: list[tuple[int, str, str]] = []  # (days_since_logon, target_host, short_upper)
    seen_short: set[str] = set()
    for item in ad_comps:
        if not isinstance(item, dict) or not bool(item.get("enabled", True)):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        dns_host = str(item.get("dns_hostname") or "").strip()
        short_up = name.split(".")[0].upper()
        if (
            name.upper() in existing_keys
            or short_up in existing_keys
            or (dns_host and (dns_host.upper() in existing_keys or dns_host.split(".")[0].upper() in existing_keys))
        ):
            continue

        last_logon = str(item.get("last_logon") or "").strip()
        days_since = None
        if last_logon:
            with suppress(Exception):
                parsed_dt = dt_cls.fromisoformat(last_logon.replace("Z", "+00:00"))
                days_since = max(0, int((now_utc - parsed_dt).days))
        if days_since is None or days_since > active_days:
            continue

        target_host = dns_host if (dns_host and host_re.match(dns_host)) else name
        if not host_re.match(target_host) or target_host.startswith("-"):
            continue
        if short_up in seen_short:
            continue
        seen_short.add(short_up)
        candidates.append((days_since, target_host, short_up))

    total_missing_active = len(candidates)
    if not candidates:
        return 0, 0

    candidates.sort(key=lambda x: (x[0], x[2]))
    batch_hosts: list[str] = []
    for _days, host_str, short_up in candidates:
        cd_key = f"ha_heal:ad_enroll_host:{short_up}"
        if cache.get(cd_key):
            continue
        cache.set(cd_key, 1, timeout=1800)  # 30-min retry cooldown per offline/unreachable host
        batch_hosts.append(host_str)
        if len(batch_hosts) >= max_per_batch:
            break

    if not batch_hosts:
        return 0, total_missing_active

    # 4. Prepare self-contained installer targeting the domain probe's Site (e.g. CRD / CRD)
    base_url, _api_host = _resolve_agent_api_urls()
    if not base_url:
        return 0, total_missing_active
    installer_user = User.objects.filter(is_installer_user=True).first()
    if not installer_user:
        return 0, total_missing_active

    _, auth_token = AuthToken.objects.create(
        user=installer_user, expiry=timedelta(hours=2)
    )
    site = probe.site
    version = settings.LATEST_AGENT_VER
    cors_origins = getattr(settings, "CORS_ORIGIN_WHITELIST", [])
    base_web = cors_origins[0].rstrip("/") if cors_origins else base_url
    local_win_amd64 = f"{base_web}/agents/tacticalagent-v{version}-windows-amd64.exe"
    local_win_386 = f"{base_web}/agents/tacticalagent-v{version}-windows-386.exe"
    codesign_token, is_valid = token_is_valid()
    win_url = get_agent_url(
        goarch=GoArch.AMD64,
        plat=AgentPlat.WINDOWS,
        token=codesign_token if is_valid else "",
    )

    ha_wd_b64 = base64.b64encode(WINDOWS_HA_WATCHDOG_PS1.encode("utf-8")).decode("ascii")
    install_args = (
        f"-m install -api '{base_url}' -client-id {site.client_id} -site-id {site.pk} "
        f"-agent-type $atype -auth '{auth_token}' -silent -rdp -ping"
    )

    target_install_ps = f"""$ErrorActionPreference = 'Continue'
$Folder = 'C:\\ProgramData\\TacticalRMM'
$LogFile = "$Folder\\ad-auto-enroll.log"
if (-not (Test-Path $Folder)) {{ New-Item -Path $Folder -ItemType Directory -Force -ErrorAction SilentlyContinue | Out-Null }}
function Write-EnrollLog([string]$m) {{
    try {{
        $ts = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
        Add-Content -Path $LogFile -Value "[$ts] $m" -Encoding UTF8 -ErrorAction SilentlyContinue
    }} catch {{}}
}}

$TacticalSvc = Get-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue
if (-not $TacticalSvc) {{ $TacticalSvc = Get-Service -Name 'tacticalagent' -ErrorAction SilentlyContinue }}
$InstalledExe = 'C:\\Program Files\\TacticalAgent\\tacticalrmm.exe'
if (-not (Test-Path $InstalledExe)) {{ $InstalledExe = 'C:\\Program Files\\TacticalAgent\\tacticalagent.exe' }}
$RegProp = Get-ItemProperty -Path 'HKLM:\\SOFTWARE\\TacticalRMM' -ErrorAction SilentlyContinue

if ($TacticalSvc -and (Test-Path $InstalledExe) -and $RegProp -and $RegProp.AgentID) {{
    if ($TacticalSvc.Status -ne 'Running') {{
        Start-Service -Name $TacticalSvc.Name -ErrorAction SilentlyContinue
    }}
    Write-Output "ALREADY_REGISTERED AgentID=$($RegProp.AgentID)"
    exit 0
}}

Write-EnrollLog "Auto-Enroll AD iniciado em $env:COMPUTERNAME..."
try {{
    Add-MpPreference -ExclusionPath 'C:\\Program Files\\TacticalAgent','C:\\Program Files\\Mesh Agent','C:\\ProgramData\\TacticalRMM' -ErrorAction SilentlyContinue
    Add-MpPreference -ExclusionProcess 'tacticalrmm.exe','tacticalagent.exe','MeshAgent.exe' -ErrorAction SilentlyContinue
}} catch {{}}
try {{
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 -bor 12288
}} catch {{
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
}}

$osType = if ((Get-CimInstance Win32_OperatingSystem).ProductType -eq 1) {{ 'workstation' }} else {{ 'server' }}
$atype = $osType
$localUrl = if ([Environment]::Is64BitOperatingSystem) {{ '{local_win_amd64}' }} else {{ '{local_win_386}' }}
$dst = "$env:TEMP\\tacticalagent-auto-enroll.exe"
$downloaded = $false
try {{
    Invoke-WebRequest -Uri $localUrl -OutFile $dst -UseBasicParsing -TimeoutSec 45
    if ((Test-Path $dst) -and ((Get-Item $dst).Length -gt 1048576)) {{ $downloaded = $true }}
}} catch {{
    Write-EnrollLog "Download local falhou ($localUrl): $($_.Exception.Message)"
    $downloaded = $false
}}
if (-not $downloaded) {{
    try {{
        Invoke-WebRequest -Uri '{win_url}' -OutFile $dst -UseBasicParsing -TimeoutSec 60
        if ((Test-Path $dst) -and ((Get-Item $dst).Length -gt 1048576)) {{ $downloaded = $true }}
    }} catch {{
        Write-EnrollLog "Download fallback falhou: $($_.Exception.Message)"
    }}
}}

$exe = 'C:\\Program Files\\TacticalAgent\\tacticalrmm.exe'
if (-not (Test-Path $exe)) {{ $exe = 'C:\\Program Files\\TacticalAgent\\tacticalagent.exe' }}
if ((-not (Test-Path $exe)) -and $downloaded) {{
    Write-EnrollLog "Extraindo instalador TacticalAgent silenciosamente..."
    Start-Process -FilePath $dst -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait -NoNewWindow -ErrorAction SilentlyContinue
    for ($w = 0; $w -lt 15; $w++) {{
        if (Test-Path 'C:\\Program Files\\TacticalAgent\\tacticalrmm.exe') {{ $exe = 'C:\\Program Files\\TacticalAgent\\tacticalrmm.exe'; break }}
        if (Test-Path 'C:\\Program Files\\TacticalAgent\\tacticalagent.exe') {{ $exe = 'C:\\Program Files\\TacticalAgent\\tacticalagent.exe'; break }}
        Start-Sleep -Seconds 1
    }}
}}

if (Test-Path $exe) {{
    & $exe {install_args} 2>&1 | Out-String | ForEach-Object {{ if ($_.Trim()) {{ Write-EnrollLog $_.Trim() }} }}
}} elseif ($downloaded) {{
    & $dst {install_args} 2>&1 | Out-String | ForEach-Object {{ if ($_.Trim()) {{ Write-EnrollLog $_.Trim() }} }}
}}

# Harden services + firewall + Watchdog HA v3 + local ACL-protected registry backup
try {{
    & sc.exe config tacticalrmm start= auto 2>$null | Out-Null
    & sc.exe failure tacticalrmm reset= 0 actions= restart/5000/restart/15000/restart/30000 2>$null | Out-Null
    & sc.exe failureflag tacticalrmm 1 2>$null | Out-Null
    & sc.exe config 'Mesh Agent' start= auto 2>$null | Out-Null
    & sc.exe failure 'Mesh Agent' reset= 0 actions= restart/5000/restart/15000/restart/30000 2>$null | Out-Null
    & sc.exe failureflag 'Mesh Agent' 1 2>$null | Out-Null
    $svcAfter = Get-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue
    if ($svcAfter -and $svcAfter.Status -ne 'Running') {{ Start-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue }}
    $wdPath = "$Folder\\ha-watchdog.ps1"
    [System.IO.File]::WriteAllText($wdPath, [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{ha_wd_b64}')), (New-Object System.Text.UTF8Encoding($false)))
    $wdArg = "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$wdPath`""
    if (Get-Command Register-ScheduledTask -ErrorAction SilentlyContinue) {{
        $act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $wdArg
        $t1 = New-ScheduledTaskTrigger -AtStartup
        $t2 = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Days 3650)
        $pr = New-ScheduledTaskPrincipal -UserId 'NT AUTHORITY\\SYSTEM' -LogonType ServiceAccount -RunLevel Highest
        $st = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 3)
        Register-ScheduledTask -TaskName 'TacticalRMM_HA_Watchdog' -Action $act -Trigger @($t1, $t2) -Principal $pr -Settings $st -Force -ErrorAction SilentlyContinue | Out-Null
    }} else {{
        & schtasks.exe /Create /TN 'TacticalRMM_HA_Watchdog' /TR "powershell.exe $wdArg" /SC MINUTE /MO 5 /RL HIGHEST /RU SYSTEM /F 2>$null | Out-Null
    }}
}} catch {{}}
Remove-Item -Path $dst -Force -ErrorAction SilentlyContinue

$FinalReg = Get-ItemProperty -Path 'HKLM:\\SOFTWARE\\TacticalRMM' -ErrorAction SilentlyContinue
if ($FinalReg -and $FinalReg.AgentID) {{
    Write-EnrollLog "Auto-Enroll AD OK AgentID=$($FinalReg.AgentID)"
    Write-Output "OK AgentID=$($FinalReg.AgentID)"
    exit 0
}}
Write-EnrollLog "Auto-Enroll finalizado sem AgentID."
Write-Output "WARN No AgentID"
exit 2
"""

    remote_b64 = base64.b64encode(target_install_ps.encode("utf-8")).decode("ascii")
    runner_cfg = json.dumps(
        {
            "hosts": batch_hosts,
            "remote_b64": remote_b64,
            "user": username.strip(),
            "pass": password,
        },
        ensure_ascii=False,
    )
    cfg_b64 = base64.b64encode(runner_cfg.encode("utf-8")).decode("ascii")

    probe_runner_ps = rf"""[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Continue'
$cfgJson = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{cfg_b64}'))
$cfg = $cfgJson | ConvertFrom-Json
$hosts = @($cfg.hosts)
$remoteB64 = [string]$cfg.remote_b64
$rawUser = ([string]$cfg.user).Trim()
$rawPass = [string]$cfg.pass

$adDomain = ''
try {{
    $csInfo = Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue
    if ($csInfo -and $csInfo.PartOfDomain -and $csInfo.Domain) {{
        $adDomain = ([string]$csInfo.Domain).Split('.')[0].ToUpper()
    }}
}} catch {{}}
if (-not $adDomain) {{ $adDomain = $env:USERDOMAIN }}
if ($rawUser -and ($rawUser -notmatch '[\\@]') -and $adDomain) {{
    $rawUser = "$adDomain\$rawUser"
}}

$cred = $null
if ($rawUser -and $rawPass) {{
    $sec = ConvertTo-SecureString -String $rawPass -AsPlainText -Force
    $cred = New-Object System.Management.Automation.PSCredential($rawUser, $sec)
}}

$workerScript = {{
    param([string]$h, [string]$b64, $cred, [string]$rawUser, [string]$rawPass)
    $ErrorActionPreference = 'Continue'

    function Test-TcpPort([string]$targetHost, [int]$port, [int]$ms) {{
        $c = New-Object System.Net.Sockets.TcpClient
        try {{
            $ar = $c.BeginConnect($targetHost, $port, $null, $null)
            if ($ar.AsyncWaitHandle.WaitOne($ms, $false)) {{
                $c.EndConnect($ar)
                return $true
            }}
            return $false
        }} catch {{
            return $false
        }} finally {{
            try {{ $c.Close() }} catch {{}}
        }}
    }}

    $targetHost = $h
    $resolvedIp = ''
    $dnsCands = @($h)
    if ($h -match '\.') {{ $dnsCands += $h.Split('.')[0] }}
    foreach ($cand in $dnsCands) {{
        try {{
            $addrs = [System.Net.Dns]::GetHostAddresses($cand) | Where-Object {{ $_.AddressFamily -eq 'InterNetwork' }}
            if ($addrs) {{
                $resolvedIp = $addrs[0].IPAddressToString
                $targetHost = $cand
                break
            }}
        }} catch {{}}
    }}
    if (-not $resolvedIp) {{
        return [pscustomobject]@{{ hostname = $h; success = $false; method = 'DNS' }}
    }}

    $winrmOpen = Test-TcpPort $targetHost 5985 750
    $smbOpen = Test-TcpPort $targetHost 445 750
    $wmiOpen = Test-TcpPort $targetHost 135 750
    if ((-not $winrmOpen) -and (-not $smbOpen) -and (-not $wmiOpen)) {{
        return [pscustomobject]@{{ hostname = $h; success = $false; method = 'TCP' }}
    }}

    if ($winrmOpen) {{
        try {{
            $icParams = @{{
                ComputerName = $targetHost
                ErrorAction = 'Stop'
                ArgumentList = @($b64)
                ScriptBlock = {{
                    param($innerB64)
                    $code = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($innerB64))
                    & ([scriptblock]::Create($code))
                }}
            }}
            if ($null -ne $cred) {{ $icParams['Credential'] = $cred }}
            $outText = ((Invoke-Command @icParams | Out-String) -replace '\s+', ' ').Trim()
            if ($outText -match 'OK AgentID=|ALREADY_REGISTERED') {{
                return [pscustomobject]@{{ hostname = $h; success = $true; method = 'WinRM' }}
            }}
        }} catch {{}}
    }}

    $fileCopied = $false
    if ($smbOpen) {{
        $uncAdmin = "\\$targetHost\ADMIN$"
        $uncIpc = "\\$targetHost\IPC$"
        $usedNetUse = $false
        try {{
            & net.exe use $uncAdmin /delete /y 2>$null | Out-Null
            & net.exe use $uncIpc /delete /y 2>$null | Out-Null
            if ($rawUser -and $rawPass) {{
                & net.exe use $uncAdmin $rawPass "/user:$rawUser" /persistent:no 2>&1 | Out-Null
                if ($LASTEXITCODE -ne 0) {{ throw 'net_use_failed' }}
                $usedNetUse = $true
            }}
            $tempDir = "$uncAdmin\Temp"
            if (-not (Test-Path -LiteralPath $tempDir)) {{ New-Item -Path $tempDir -ItemType Directory -Force -ErrorAction Stop | Out-Null }}
            $remotePs = "$tempDir\trmm-auto-enroll.ps1"
            $scriptBody = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b64))
            [System.IO.File]::WriteAllText($remotePs, $scriptBody, (New-Object System.Text.UTF8Encoding($false)))
            $fileCopied = $true
            if ($usedNetUse) {{
                & net.exe use $uncAdmin /delete /y 2>$null | Out-Null
                $usedNetUse = $false
            }}
            $tn = 'TacticalRMM_ADAutoEnroll'
            $tr = 'powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\Windows\Temp\trmm-auto-enroll.ps1'
            $stCreate = @('/Create', '/S', $targetHost)
            $stRun = @('/Run', '/S', $targetHost)
            $stDel = @('/Delete', '/S', $targetHost)
            if ($rawUser -and $rawPass) {{
                $stCreate += @('/U', $rawUser, '/P', $rawPass)
                $stRun += @('/U', $rawUser, '/P', $rawPass)
                $stDel += @('/U', $rawUser, '/P', $rawPass)
            }}
            $stCreate += @('/TN', $tn, '/TR', $tr, '/SC', 'ONCE', '/ST', '00:00', '/RL', 'HIGHEST', '/RU', 'SYSTEM', '/F')
            $stRun += @('/TN', $tn)
            $stDel += @('/TN', $tn, '/F')
            & schtasks.exe @stCreate 2>&1 | Out-Null
            if ($LASTEXITCODE -eq 0) {{
                & schtasks.exe @stRun 2>&1 | Out-Null
                Start-Sleep -Seconds 3
                & schtasks.exe @stDel 2>$null | Out-Null
                return [pscustomobject]@{{ hostname = $h; success = $true; method = 'SMB+SchTasks' }}
            }}
        }} catch {{}} finally {{
            if ($usedNetUse) {{ & net.exe use $uncAdmin /delete /y 2>$null | Out-Null }}
        }}
    }}

    if ($wmiOpen -and $fileCopied) {{
        $cimSess = $null
        try {{
            $cimOpt = New-CimSessionOption -Protocol Dcom
            $csParams = @{{ ComputerName = $targetHost; SessionOption = $cimOpt; ErrorAction = 'Stop' }}
            if ($null -ne $cred) {{ $csParams['Credential'] = $cred }}
            $cimSess = New-CimSession @csParams
            $cmdLine = 'powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\Windows\Temp\trmm-auto-enroll.ps1'
            $wmiOut = Invoke-CimMethod -CimSession $cimSess -ClassName Win32_Process -MethodName Create -Arguments @{{ CommandLine = $cmdLine }} -ErrorAction Stop
            if ($wmiOut.ReturnValue -eq 0) {{
                return [pscustomobject]@{{ hostname = $h; success = $true; method = 'WMI-DCOM' }}
            }}
        }} catch {{}} finally {{
            if ($null -ne $cimSess) {{ Remove-CimSession -CimSession $cimSess -ErrorAction SilentlyContinue }}
        }}
    }}

    return [pscustomobject]@{{ hostname = $h; success = $false; method = 'Failed' }}
}}

$pool = [runspacefactory]::CreateRunspacePool(1, 5)
$pool.Open()
$jobs = @()
try {{
    foreach ($target in $hosts) {{
        $ps = [powershell]::Create()
        $ps.RunspacePool = $pool
        [void]$ps.AddScript($workerScript).AddArgument([string]$target).AddArgument($remoteB64).AddArgument($cred).AddArgument($rawUser).AddArgument($rawPass)
        $jobs += [pscustomobject]@{{ PS = $ps; Handle = $ps.BeginInvoke(); Host = $target }}
    }}
    $results = @()
    foreach ($j in $jobs) {{
        try {{
            $res = $j.PS.EndInvoke($j.Handle)
            if ($res) {{ $results += $res }}
        }} catch {{}} finally {{ $j.PS.Dispose() }}
    }}
    @{{ ok = $true; results = @($results) }} | ConvertTo-Json -Depth 4 -Compress
}} finally {{
    $rawPass = $null; $cred = $null; $cfgJson = $null
    $pool.Close(); $pool.Dispose()
}}
"""

    ok_run, raw_run = _run_probe_powershell(probe, probe_runner_ps, timeout=95)
    if not ok_run or not raw_run:
        return 0, total_missing_active
    r_str = str(raw_run).strip()
    rs = r_str.find("{")
    re_idx = r_str.rfind("}")
    if rs == -1 or re_idx <= rs:
        return 0, total_missing_active
    try:
        parsed_run = json.loads(r_str[rs : re_idx + 1])
    except Exception:
        return 0, total_missing_active
    rows = parsed_run.get("results") or []
    if isinstance(rows, dict):
        rows = [rows]
    ok_hosts = [str(r.get("hostname") or "") for r in rows if isinstance(r, dict) and r.get("success")]
    if ok_hosts:
        with suppress(Exception):
            AuditLog.objects.create(
                username="autopilot",
                agent=probe.hostname,
                agent_id=probe.agent_id,
                object_type="agent",
                action=AuditActionType.AGENT_INSTALL,
                message=f"Piloto Automático AD (Stage 7) instalou Tactical RMM em {len(ok_hosts)} computador(es) do AD ({site.client.name}/{site.name}).",
                debug_info={"hosts": ok_hosts, "probe": probe.hostname},
            )
    return len(ok_hosts), total_missing_active


_PTBR_MOJIBAKE_FIXES: list[tuple[str, str]] = [
    ("Recep\ufffd\ufffdo", "Recepção"),
    ("RECEP\ufffd\ufffdO", "RECEPÇÃO"),
    ("Recep\ufffdo", "Recepção"),
    ("Plant\ufffdo", "Plantão"),
    ("PLANT\ufffdO", "PLANTÃO"),
    ("Administra\ufffd\ufffdo", "Administração"),
    ("Coordena\ufffd\ufffdo", "Coordenação"),
    ("Interna\ufffd\ufffdo", "Internação"),
    ("Manuten\ufffd\ufffdo", "Manutenção"),
    ("Dire\ufffd\ufffdo", "Direção"),
    ("Aten\ufffd\ufffdo", "Atenção"),
    ("Informa\ufffd\ufffdo", "Informação"),
    ("Autoriza\ufffd\ufffdo", "Autorização"),
    ("Fatura\ufffd\ufffdo", "Faturação"),
    ("M\ufffddic", "Médic"),
    ("Cl\ufffdnic", "Clínic"),
    ("Diagn\ufffdstic", "Diagnóstic"),
    ("Laborat\ufffdri", "Laboratóri"),
    ("Farm\ufffdci", "Farmáci"),
    ("Pr\ufffd-Exame", "Pré-Exame"),
    ("P\ufffds-Exame", "Pós-Exame"),
    ("Guich\ufffd", "Guichê"),
    ("Sa\ufffdde", "Saúde"),
    ("T\ufffdcnic", "Técnic"),
]


def _repair_mojibake_text(text: str) -> str:
    if "\ufffd" not in text:
        return text
    out = text
    for bad, good in _PTBR_MOJIBAKE_FIXES:
        out = out.replace(bad, good)
    # Catch remaining common Portuguese '\ufffd\ufffd' before 'o' (usually 'çã') or single '\ufffd' before 'o' (usually 'ã')
    out = re.sub(r"\ufffd\ufffdo\b", "ção", out)
    out = re.sub(r"\ufffd\ufffdO\b", "ÇÃO", out)
    out = re.sub(r"\ufffdo\b", "ão", out)
    out = re.sub(r"\ufffdO\b", "ÃO", out)
    return out


def _extract_ad_folder_label(desc_or_dn: str) -> str:
    """Formats an AD Distinguished Name or 'AD [domain | DN]' string into a compact readable path for audit logs."""
    raw = str(desc_or_dn or "").strip()
    if not raw:
        return "(sem pasta)"
    m = re.match(r"^\s*AD\s*[\[(]\s*([^|\])]+)\|\s*([^\])]+)[\])]\s*$", raw, re.IGNORECASE)
    dn = m.group(2).strip() if m else raw
    parts: list[str] = []
    for seg in dn.split(","):
        sm = re.match(r"^(?:OU|CN)=(.+)$", seg.strip(), re.IGNORECASE)
        if sm:
            parts.append(sm.group(1).strip())
    if parts:
        return " > ".join(reversed(parts))
    return dn


def _sync_clean_ad_descriptions(
    agents: list[Agent],
    *,
    ad_comps: list[dict[str, Any]],
    domain_dns: str = "",
    return_breakdown: bool = False,
) -> int | tuple[int, int]:
    """
    Authoritative live Active Directory folder/OU synchronizer for ALL AD-joined computers:
      1. Whenever ANY computer is moved between folders/OUs in Active Directory (e.g. CN=Computers -> OU=TI
         or OU=Agendamento -> OU=Recepção), automatically updates Agent.description to match its live
         AD Distinguished Name AND records the folder move in AuditLog for full traceability.
      2. Fills blank descriptions on AD-joined computers with their live AD OU path.
      3. Repairs any corrupted '\ufffd' UTF-8 characters.
      4. Preserves healthy manual non-AD descriptions and NEVER deletes or duplicates any agent.
    """
    from agents.views_enhanced import _flatten_wmi_section

    ad_by_host: dict[str, dict[str, Any]] = {}
    for item in ad_comps:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip().upper()
        dns_h = str(item.get("dns_hostname") or "").strip().upper()
        if name:
            ad_by_host[name] = item
            ad_by_host[name.split(".")[0]] = item
        if dns_h:
            ad_by_host[dns_h] = item
            ad_by_host[dns_h.split(".")[0]] = item

    updated = 0
    moved = 0
    ad_prefix_re = re.compile(r"^\s*AD\s*[\[(]", re.IGNORECASE)

    for ag in agents:
        cur_desc = str(ag.description or "")
        has_mojibake = "\ufffd" in cur_desc
        is_blank = not cur_desc.strip()
        is_ad_managed = bool(ad_prefix_re.match(cur_desc))

        # Match against AD by hostname OR WMI computer name/FQDN
        ad_item = None
        cand_keys: list[str] = []
        h_up = (ag.hostname or "").strip().upper()
        if h_up:
            cand_keys.append(h_up)
            cand_keys.append(h_up.split(".")[0])
        comp_sys = _flatten_wmi_section((getattr(ag, "wmi_detail", None) or {}).get("comp_sys"))
        for field in ("Name", "DNSHostName", "Caption"):
            val = str(comp_sys.get(field) or "").strip().upper()
            if val:
                cand_keys.append(val)
                cand_keys.append(val.split(".")[0])
        for ck in cand_keys:
            if ck in ad_by_host:
                ad_item = ad_by_host[ck]
                break

        new_desc = ""
        if ad_item and (is_ad_managed or is_blank or has_mojibake):
            dn = str(ad_item.get("distinguished_name") or "").strip()
            dom = domain_dns.strip()
            if not dom and ad_item.get("dns_hostname") and "." in str(ad_item["dns_hostname"]):
                dom = str(ad_item["dns_hostname"]).split(".", 1)[1].strip()
            parent_dn = dn
            if dn and "," in dn and dn.upper().startswith("CN="):
                parent_dn = dn.split(",", 1)[1].strip()
            if parent_dn:
                new_desc = f"AD [{dom} | {parent_dn}]" if dom else f"AD [{parent_dn}]"

        if not new_desc and has_mojibake:
            new_desc = _repair_mojibake_text(cur_desc)

        if new_desc and new_desc != cur_desc:
            repaired_old = _repair_mojibake_text(cur_desc)
            is_real_ou_move = is_ad_managed and (repaired_old.lower() != new_desc.lower())
            ag.description = new_desc[:255]
            with suppress(Exception):
                ag.save(update_fields=["description"])
                updated += 1
                if is_real_ou_move:
                    moved += 1
                    old_lbl = _extract_ad_folder_label(repaired_old)
                    new_lbl = _extract_ad_folder_label(new_desc)
                    with suppress(Exception):
                        AuditLog.objects.create(
                            username="autopilot",
                            agent=ag.hostname,
                            agent_id=ag.agent_id,
                            object_type="agent",
                            action=AuditActionType.MODIFY,
                            message=f"Pasta/OU no AD atualizada em {ag.hostname}: {old_lbl} → {new_lbl}",
                            debug_info={
                                "ad_ou_move": True,
                                "old_description": cur_desc,
                                "new_description": new_desc,
                                "old_folder": old_lbl,
                                "new_folder": new_lbl,
                            },
                        )

    if return_breakdown:
        return updated, moved
    return updated
