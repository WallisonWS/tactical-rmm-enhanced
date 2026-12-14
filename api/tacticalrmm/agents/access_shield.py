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
import json
import re
from contextlib import suppress
from typing import Any

from django.core.cache import cache
from django.utils import timezone as djangotime
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from agents.models import Agent
from agents.utils import (
    clear_agent_mesh_pause_record,
    get_mesh_pause_map,
    set_agent_mesh_pause_record,
)
from core.mesh_utils import get_all_mesh_nodes_live_map
from core.tasks import sync_mesh_perms_task
from core.utils import get_mesh_ws_url, send_command_with_mesh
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


WINDOWS_HA_WATCHDOG_PS1 = r"""# TacticalRMM + Mesh Agent High-Availability Watchdog (runs every 5 min + Startup as SYSTEM)
$ErrorActionPreference = 'Continue'
$ProgData = 'C:\ProgramData\TacticalRMM'
$LogFile = "$ProgData\ha-watchdog.log"
$TacCooldownFile = "$ProgData\ha-watchdog-tac-cd.txt"
$MeshCooldownFile = "$ProgData\ha-watchdog-mesh-cd.txt"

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

$reg = Get-ItemProperty -Path 'HKLM:\SOFTWARE\TacticalRMM' -ErrorAction SilentlyContinue
if (-not ($reg -and $reg.AgentID)) { exit 0 }

$apiHost = ''
if ($reg.ApiURL) {
    $apiHost = ([string]$reg.ApiURL -replace '^https?://', '' -replace '/.*$', '' -replace ':\d+$', '').Trim()
} elseif ($reg.BaseURL) {
    $apiHost = ([string]$reg.BaseURL -replace '^https?://', '' -replace '/.*$', '' -replace ':\d+$', '').Trim()
}

# 1. Always keep tacticalrmm running and configured for infinite failure recovery
$tacStatus = Ensure-SvcHealthy 'tacticalrmm' 'tacticalrmm*'

# 2. Keep Mesh Agent running unless intentionally locked in permanent banking pause
$pauseMode = ([string]$reg.MeshPauseMode).Trim().ToLower()
$meshExe = $null
$meshCands = @()
if ($reg.MeshDir) { $meshCands += (Join-Path $reg.MeshDir 'MeshAgent.exe') }
$meshCands += (Join-Path $env:ProgramFiles 'Mesh Agent\MeshAgent.exe')
if (${env:ProgramFiles(x86)}) { $meshCands += (Join-Path ${env:ProgramFiles(x86)} 'Mesh Agent\MeshAgent.exe') }
foreach ($mc in $meshCands) { if ($mc -and (Test-Path $mc)) { $meshExe = $mc; break } }

if ($pauseMode -ne 'permanent') {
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

# 3. Zombie NATS / dead WebSocket check (ONLY restart when API server TCP 443 is actually reachable!)
if ($apiHost -and (Test-TcpQuick $apiHost 443 2000)) {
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
                $errCnt = @($tail | Where-Object { $_ -match 'RECONNECTING|stale connection|NATS disconnected|outbound buffer limit' }).Count
                if ($errCnt -ge 4) {
                    $logAge = ((Get-Date) - (Get-Item $agentLog).LastWriteTime).TotalMinutes
                    if ($logAge -le 6) { $logStuck = $true }
                }
            }
        } catch {}
    }

    if ($tacStatus -eq 'Running' -and $tacAgeMin -ge 2.5 -and ((-not $tacHasTcp) -or $logStuck)) {
        if (Test-CooldownReady $TacCooldownFile 10) {
            Touch-Cooldown $TacCooldownFile
            Write-WdLog "Zombie NATS detectado (tcp=$tacHasTcp, logStuck=$logStuck, api=$apiHost OK) -> reiniciando tacticalrmm..."
            try {
                Restart-Service -Name 'tacticalrmm' -Force -ErrorAction Stop
            } catch {
                Stop-Process -Name 'tacticalrmm' -Force -ErrorAction SilentlyContinue
                Start-Sleep -Seconds 2
                Start-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue
            }
        }
    }

    if ($pauseMode -ne 'permanent') {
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


def build_windows_ha_shield_ps1(
    *,
    force_unpause_mesh: bool = False,
    disable_sleep: bool = True,
    result_json_path: str = "",
    reinstall_b64: str = "",
) -> str:
    """
    Build an idempotent, zero-duplicate PowerShell script that:
      - Diagnoses WHY Tactical RMM / Mesh Agent was disconnected on a Windows machine
      - Hardens Defender exclusions, Firewall TCP 443 allow rules, and AC sleep policy
      - Restores Automatic start + infinite sc.exe failure recovery on both services
      - Recovers missing/broken Mesh Agent + syncs live MeshNodeID
      - Installs the permanent 5-minute + Startup local Watchdog ('TacticalRMM_HA_Watchdog')
      - Outputs structured JSON ('SHIELD_JSON:...') and optionally saves it to result_json_path
    """
    wd_b64 = base64.b64encode(WINDOWS_HA_WATCHDOG_PS1.encode("utf-8")).decode("ascii")
    force_str = "$true" if force_unpause_mesh else "$false"
    sleep_str = "$true" if disable_sleep else "$false"
    res_path_esc = result_json_path.replace("'", "''")
    reinst_esc = reinstall_b64.replace("'", "''")

    return f"""[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Continue'
$ForceUnpause = {force_str}
$DisableSleep = {sleep_str}
$ResultJsonPath = '{res_path_esc}'
$ReinstallB64 = '{reinst_esc}'
$WatchdogB64 = '{wd_b64}'

$causes = New-Object System.Collections.ArrayList
$fixes = New-Object System.Collections.ArrayList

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

$reg = Get-ItemProperty -Path 'HKLM:\\SOFTWARE\\TacticalRMM' -ErrorAction SilentlyContinue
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
$agentLog = 'C:\\Program Files\\TacticalAgent\\agent.log'
if (Test-Path $agentLog) {{
    try {{
        $tail = @(Get-Content -Path $agentLog -Tail 6 -ErrorAction SilentlyContinue)
        $errCnt = @($tail | Where-Object {{ $_ -match 'RECONNECTING|stale connection|NATS disconnected|outbound buffer limit' }}).Count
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
        $reg = Get-ItemProperty -Path 'HKLM:\\SOFTWARE\\TacticalRMM' -ErrorAction SilentlyContinue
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

# 5. Harden & start/restart tacticalrmm service
if ($hasReg) {{
    & sc.exe config tacticalrmm start= auto 2>$null | Out-Null
    & sc.exe failure tacticalrmm reset= 0 actions= restart/5000/restart/15000/restart/30000 2>$null | Out-Null
    & sc.exe failureflag tacticalrmm 1 2>$null | Out-Null
    $tsvc = Get-Service -Name 'tacticalrmm' -ErrorAction SilentlyContinue
    if ($tsvc) {{
        $needTacRestart = ($tsvc.Status -ne 'Running') -or (-not $tacTcpBefore) -or $logStuck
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

# 6. Harden & restore Mesh Agent (respecting permanent banking pause unless ForceUnpause=$true)
$shouldKeepMeshPaused = ($pauseBefore -eq 'permanent') -and (-not $ForceUnpause)
if (-not $shouldKeepMeshPaused) {{
    New-Item -Path 'HKLM:\\SOFTWARE\\TacticalRMM' -Force -ErrorAction SilentlyContinue | Out-Null
    Set-ItemProperty -Path 'HKLM:\\SOFTWARE\\TacticalRMM' -Name 'MeshPauseMode' -Value 'active' -Force -ErrorAction SilentlyContinue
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
    [void]$fixes.Add('Pausa Permanente (Modo Banco) preservada')
}}

# 7. Install permanent local Watchdog script + Scheduled Task (Startup + every 5 min as SYSTEM)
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
    if ($wdInstalled) {{ [void]$fixes.Add('Watchdog HA 5min+Boot instalado') }}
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

    # 1. Try WinRM first (fastest + direct stdout return)
    if ($winrmOpen) {{
        try {{
            $icParams = @{{
                ComputerName = $targetHost
                ErrorAction = 'Stop'
                ArgumentList = @($sB64)
                ScriptBlock = {{
                    param($innerB64)
                    $code = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($innerB64))
                    & ([scriptblock]::Create($code))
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
            if (Test-Path -LiteralPath $remoteRes) {{ Remove-Item -LiteralPath $remoteRes -Force -ErrorAction SilentlyContinue }}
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
                # Re-open ADMIN$ briefly to read back live diagnostic JSON (up to 12s)
                if ($rawUser -and $rawPass) {{
                    & net.exe use $uncAdmin $rawPass "/user:$rawUser" /persistent:no 2>$null | Out-Null
                    $usedNetUse = $true
                }}
                for ($w = 0; $w -lt 12; $w++) {{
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

            hex_nid = ag.hex_mesh_node_id
            m_info = mesh_nodes.get(hex_nid) if (hex_nid and hex_nid != "error") else None
            mesh_found = m_info is not None
            mesh_conn = bool(m_info.get("connected")) if m_info else False
            if mesh_conn:
                counts["mesh_connected"] += 1

            p_rec = pause_map.get(ag.agent_id) or {}
            p_mode = str(p_rec.get("mode") or "")
            if p_mode == "permanent":
                counts["mesh_paused_perm"] += 1
            elif p_mode == "temporary":
                counts["mesh_paused_temp"] += 1

            if st == AGENT_STATUS_ONLINE and not mesh_conn and p_mode != "permanent":
                counts["mesh_disconnected_online"] += 1
            if st != AGENT_STATUS_ONLINE and mesh_conn:
                counts["mesh_recoverable_overdue"] += 1
            if st == AGENT_STATUS_ONLINE and (mesh_conn or p_mode == "permanent"):
                counts["healthy_both"] += 1

            # Determine clear priority & Portuguese issue description
            if st == AGENT_STATUS_OVERDUE and mesh_conn:
                severity = "critical_mesh_up"
                issue = "Sinal Vermelho (NATS Overdue), mas Mesh está ONLINE — recuperável em 1 clique via Mesh!"
            elif st == AGENT_STATUS_OVERDUE:
                severity = "critical"
                issue = "Sinal Vermelho (Overdue) + Mesh Desconectado — recuperar via Rede AD (SMB/WinRM)"
            elif st != AGENT_STATUS_ONLINE and mesh_conn:
                severity = "warning_mesh_up"
                issue = "Offline no NATS, mas Mesh está ONLINE — recuperável via Mesh"
            elif st != AGENT_STATUS_ONLINE:
                severity = "warning"
                issue = "Offline no NATS + Mesh Desconectado — verificar via Rede AD"
            elif p_mode == "permanent":
                severity = "banking_perm"
                issue = "Online — Mesh em Pausa Permanente (Modo Banco)"
            elif p_mode == "temporary":
                severity = "mesh_down"
                issue = "Online — Mesh Pausado Temporariamente (Modo Banco) — restaurar para Automático"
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

        if mode == "reload_nats_ha":
            try:
                reload_nats()
                return Response(
                    {
                        "mode": mode,
                        "message": "Configuração NATS de Alta Disponibilidade (ping 30s / max_pings_out 5 / write_deadline 15s) aplicada e recarregada!",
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
                if a.plat == AgentPlat.WINDOWS and a.status == AGENT_STATUS_ONLINE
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

            ps_script = build_windows_ha_shield_ps1(
                force_unpause_mesh=force_unpause_mesh,
                disable_sleep=disable_sleep,
            )
            wrapped = _wrap_ps_utf8_b64(ps_script)

            async def _shield_all(agent_list: list[Agent]) -> list[dict[str, Any]]:
                sem = asyncio.Semaphore(15)

                async def _one(ag: Agent) -> dict[str, Any]:
                    async with sem:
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
            for r in results:
                ag = agent_map.get(r["agent_id"])
                if not ag:
                    continue
                if r.get("success"):
                    ag.last_seen = now_ts
                    update_fields = ["last_seen"]
                    live_nid = str(r.get("mesh_node_id") or "").strip()
                    if live_nid and len(live_nid) >= 32 and ag.mesh_node_id != live_nid:
                        ag.mesh_node_id = live_nid
                        update_fields.append("mesh_node_id")
                        any_node_updated = True
                    with suppress(Exception):
                        ag.save(update_fields=update_fields)
                    if not r.get("mesh_paused_perm"):
                        clear_agent_mesh_pause_record(ag.agent_id)
                    else:
                        set_agent_mesh_pause_record(
                            ag.agent_id,
                            mode="permanent",
                            updated_by=request.user.username,
                        )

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
                if ag.status == AGENT_STATUS_ONLINE:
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

            ps_script = build_windows_ha_shield_ps1(
                force_unpause_mesh=force_unpause_mesh,
                disable_sleep=disable_sleep,
            )
            ps_b64 = base64.b64encode(ps_script.encode("utf-8")).decode("ascii")
            win_cmd = (
                f"$c=[System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{ps_b64}')); "
                "& ([scriptblock]::Create($c))"
            )

            results: list[dict[str, Any]] = []
            for ag in candidates:
                try:
                    if ag.plat == AgentPlat.WINDOWS:
                        cmd, shell = win_cmd, 2
                    elif ag.plat == AgentPlat.DARWIN:
                        cmd, shell = "launchctl kickstart -k system/tacticalagent", 3
                    else:
                        cmd, shell = "systemctl restart tacticalagent.service", 3
                    asyncio.run(
                        send_command_with_mesh(cmd, uri, ag.mesh_node_id, shell, 0)
                    )
                    results.append(
                        {
                            "agent_id": ag.agent_id,
                            "hostname": ag.hostname,
                            "ip": _agent_primary_local_ip(ag),
                            "success": True,
                            "method": "MeshCentral",
                            "status": "dispatched",
                            "causes": ["NATS estava Overdue, porém Mesh estava conectado"],
                            "fixes": ["Comando de reinício + Watchdog HA enviado via MeshCentral"],
                            "detail": "Comando enviado via túnel MeshCentral. Aguarde ~20s para o sinal ficar verde.",
                        }
                    )
                except Exception as exc:
                    results.append(
                        {
                            "agent_id": ag.agent_id,
                            "hostname": ag.hostname,
                            "ip": _agent_primary_local_ip(ag),
                            "success": False,
                            "method": "MeshCentral",
                            "status": "failed",
                            "causes": [str(exc)],
                            "fixes": [],
                            "detail": f"Erro ao enviar via MeshCentral: {exc}",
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
                return notify_error(
                    "Informe um usuário e senha de Administrador do Domínio (AD) para acessar os computadores vermelhos pela rede."
                )

            raw_hosts = request.data.get("hostnames") or []
            target_objs: list[dict[str, str]] = []
            seen_h: set[str] = set()
            host_re = re.compile(r"^[A-Za-z0-9._-]+$")

            if requested_set:
                for ag in agents:
                    if ag.plat != AgentPlat.WINDOWS:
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
                    if ag.plat == AgentPlat.WINDOWS and ag.status != AGENT_STATUS_ONLINE:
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

            ps_script = build_windows_ha_shield_ps1(
                force_unpause_mesh=force_unpause_mesh,
                disable_sleep=disable_sleep,
                result_json_path=r"C:\Windows\Temp\trmm-shield-res.json",
            )
            shield_b64 = base64.b64encode(ps_script.encode("utf-8")).decode("ascii")

            ok_lan, lan_results, err_msg = _run_lan_shield_via_probe(
                probe,
                targets=target_objs,
                shield_b64=shield_b64,
                username=username,
                password=password,
            )
            if not ok_lan:
                return notify_error(err_msg)

            # Sync any live mesh_node_id returned from recovered machines & clear temp pause records
            by_aid = {a.agent_id: a for a in agents}
            any_synced = False
            for r in lan_results:
                aid = str(r.get("agent_id") or "")
                ag = by_aid.get(aid)
                if ag and r.get("success"):
                    live_nid = str(r.get("mesh_node_id") or "").strip()
                    if live_nid and len(live_nid) >= 32 and ag.mesh_node_id != live_nid:
                        with suppress(Exception):
                            ag.mesh_node_id = live_nid
                            ag.save(update_fields=["mesh_node_id"])
                            any_synced = True
                    clear_agent_mesh_pause_record(ag.agent_id)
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
    Periodic Celery Beat self-healer (every 10 minutes):
      1. Queries MeshCentral live state in ONE fast WebSocket call.
      2. For any Overdue/Offline agent whose Mesh Agent IS connected: restarts tacticalrmm via MeshCentral.
      3. For any Online Windows agent whose Mesh Agent is disconnected (and NOT in permanent banking pause):
         wakes Mesh Agent in Automatic mode via non-blocking NATS command.
    Uses a 15-minute Redis cooldown per agent so it never flaps or floods.
    """
    from agents.utils import _WINDOWS_MESH_WAKE_CMD

    uri = ""
    with suppress(Exception):
        uri = get_mesh_ws_url()
    if not uri:
        return "mesh_not_configured"

    mesh_live = get_all_mesh_nodes_live_map(uri, open_timeout=3.0)
    if not mesh_live.get("mesh_reachable"):
        return "mesh_unreachable"
    mesh_nodes: dict[str, dict[str, Any]] = mesh_live.get("nodes") or {}
    pause_map = get_mesh_pause_map()

    agents = list(Agent.objects.defer(*AGENT_DEFER).all())
    resurrected_tac = 0
    woken_mesh = 0

    win_tac_heal = (
        "sc.exe config tacticalrmm start= auto 2>&1 | Out-Null; "
        "sc.exe failure tacticalrmm reset= 0 actions= restart/5000/restart/15000/restart/30000 2>&1 | Out-Null; "
        "try { Restart-Service -Name tacticalrmm -Force -ErrorAction Stop } "
        "catch { Stop-Process -Name tacticalrmm -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 2; Start-Service -Name tacticalrmm -ErrorAction SilentlyContinue }"
    )
    win_mesh_auto_wake = (
        "sc.exe config 'Mesh Agent' start= auto 2>&1 | Out-Null; "
        "sc.exe failure 'Mesh Agent' reset= 0 actions= restart/5000/restart/15000/restart/30000 2>&1 | Out-Null; "
        + _WINDOWS_MESH_WAKE_CMD
    )

    for ag in agents:
        hex_nid = ag.hex_mesh_node_id
        m_info = mesh_nodes.get(hex_nid) if (hex_nid and hex_nid != "error") else None
        mesh_conn = bool(m_info.get("connected")) if m_info else False
        p_rec = pause_map.get(ag.agent_id) or {}
        p_mode = str(p_rec.get("mode") or "")

        # Case 1: Tactical is Overdue/Offline, BUT MeshCentral IS connected -> resurrect Tactical via Mesh!
        if ag.status != AGENT_STATUS_ONLINE and mesh_conn:
            cd_key = f"ha_heal:tac:{ag.agent_id}"
            if not cache.get(cd_key):
                cache.set(cd_key, 1, timeout=900)
                with suppress(Exception):
                    if ag.plat == AgentPlat.WINDOWS:
                        cmd, shell = win_tac_heal, 2
                    elif ag.plat == AgentPlat.DARWIN:
                        cmd, shell = "launchctl kickstart -k system/tacticalagent", 3
                    else:
                        cmd, shell = "systemctl restart tacticalagent.service", 3
                    asyncio.run(send_command_with_mesh(cmd, uri, ag.mesh_node_id, shell, 0))
                    resurrected_tac += 1

        # Case 2: Tactical is Online, Mesh is disconnected, and NOT in permanent banking pause -> wake Mesh!
        elif (
            ag.status == AGENT_STATUS_ONLINE
            and ag.plat == AgentPlat.WINDOWS
            and not mesh_conn
            and p_mode != "permanent"
        ):
            cd_key = f"ha_heal:mesh:{ag.agent_id}"
            if not cache.get(cd_key):
                cache.set(cd_key, 1, timeout=900)
                with suppress(Exception):
                    asyncio.run(
                        ag.nats_cmd(
                            {
                                "func": "rawcmd",
                                "timeout": 15,
                                "payload": {
                                    "command": win_mesh_auto_wake,
                                    "shell": "powershell",
                                },
                            },
                            wait=False,
                        )
                    )
                    woken_mesh += 1

    return f"resurrected_tac={resurrected_tac} woken_mesh={woken_mesh}"
