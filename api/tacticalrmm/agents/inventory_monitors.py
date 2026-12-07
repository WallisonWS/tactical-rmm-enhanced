import asyncio
import base64
import json
import re
from contextlib import suppress
from typing import Any, Dict, List, Optional, Tuple

from django.utils import timezone as djangotime

from agents.models import Agent, InventoryAsset
from tacticalrmm.constants import AGENT_STATUS_ONLINE, AgentPlat

# Official PNP 3-letter EDID Manufacturer IDs -> Human-readable brand names
EDID_PNP_MANUFACTURERS: Dict[str, str] = {
    "DEL": "Dell",
    "SAM": "Samsung",
    "SEC": "Samsung",
    "SEM": "Samsung",
    "GSM": "LG",
    "LGD": "LG Display",
    "AOC": "AOC",
    "LEN": "Lenovo",
    "LNV": "Lenovo",
    "PHL": "Philips",
    "PHE": "Philips",
    "HWP": "HP",
    "HPN": "HP",
    "HPO": "HP",
    "ACR": "Acer",
    "ACI": "ASUS",
    "AUS": "ASUS",
    "ASU": "ASUS",
    "BNQ": "BenQ",
    "VSC": "ViewSonic",
    "ENC": "EIZO",
    "BAR": "Barco",
    "NEC": "NEC",
    "MSI": "MSI",
    "GBT": "Gigabyte",
    "SNY": "Sony",
    "IVM": "Iiyama",
    "SHP": "Sharp",
    "TOS": "Toshiba",
    "PNR": "Planar",
    "MEI": "Panasonic",
    "PIO": "Pioneer",
    "FUS": "Fujitsu",
    "IBM": "IBM",
    "CPQ": "Compaq",
    "GWY": "Gateway",
    "MAG": "MAG",
    "MED": "Medion",
    "BOE": "BOE (Painel Notebook)",
    "AUO": "AU Optronics (Painel Notebook)",
    "CMN": "Chimei Innolux (Painel Notebook)",
    "CMO": "Chi Mei (Painel Notebook)",
    "IVO": "InfoVision (Painel Notebook)",
    "CSO": "CSOT (Painel Notebook)",
    "NCP": "NCP (Painel Notebook)",
    "HSD": "HannStar",
    "HSL": "Hansol",
    "KTC": "KTC / Concórdia",
    "HKC": "HKC / HQ",
    "TPV": "TPV / Philips / AOC",
    "TCL": "TCL",
    "HIS": "Hisense",
    "SPT": "Sceptre",
    "XMI": "Xiaomi",
    "HUA": "Huawei",
    "POS": "Positivo",
    "MLT": "Multilaser",
    "APP": "Apple",
    "WAC": "Wacom",
    "ELO": "Elo Touch",
    "CHR": "Chrontel",
    "STN": "Samtron",
    "PRO": "Proview",
    "MAX": "Maxdata",
    "BMD": "Blackmagic",
    "DWE": "Daewoo",
    "EXP": "Data Export",
}

GENERIC_SERIALS = {
    "",
    "0",
    "0000",
    "000000",
    "00000000",
    "0000000000",
    "123456",
    "12345678",
    "123456789",
    "1234567890",
    "NONE",
    "N/A",
    "UNKNOWN",
    "DEFAULT STRING",
    "TO BE FILLED BY O.E.M.",
    "SERIALNUMBER",
}

# Pure WMI root\wmi EDID collector — works reliably in Session 0 (NT AUTHORITY\SYSTEM) without DPI scaling bugs.
MONITOR_SCAN_PS1 = r"""
$ErrorActionPreference = 'SilentlyContinue'
function Decode-EdidStr([UInt16[]]$arr) {
  if (-not $arr) { return '' }
  $chars = foreach ($c in $arr) { if ($c -gt 31 -and $c -lt 127) { [char]$c } }
  return ((-join $chars).Trim())
}
$connMap = @{
  '-2'='Desconhecida'; '-1'='Outra'; '0'='VGA'; '1'='S-Video'; '2'='Composto';
  '3'='Componente'; '4'='DVI'; '5'='HDMI'; '6'='LVDS (Notebook)';
  '8'='D-Jpn'; '9'='SDI'; '10'='DisplayPort'; '11'='DisplayPort Interno (Notebook)';
  '12'='UDI'; '13'='UDI Interno (Notebook)'; '14'='SDTV'; '15'='Miracast';
  '16'='Display Indireto'; '2147483648'='Integrada (Notebook)'
}

$ids = @(Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorID -ErrorAction SilentlyContinue)
if ($ids.Count -eq 0) {
  $ids = @(Get-WmiObject -Namespace root\wmi -Class WmiMonitorID -ErrorAction SilentlyContinue)
}

$params = @{}
$rawParams = @(Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBasicDisplayParams -ErrorAction SilentlyContinue)
if ($rawParams.Count -eq 0) {
  $rawParams = @(Get-WmiObject -Namespace root\wmi -Class WmiMonitorBasicDisplayParams -ErrorAction SilentlyContinue)
}
foreach ($p in $rawParams) { if ($p.InstanceName) { $params[[string]$p.InstanceName] = $p } }

$conns = @{}
$rawConns = @(Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorConnectionParams -ErrorAction SilentlyContinue)
if ($rawConns.Count -eq 0) {
  $rawConns = @(Get-WmiObject -Namespace root\wmi -Class WmiMonitorConnectionParams -ErrorAction SilentlyContinue)
}
foreach ($c in $rawConns) { if ($c.InstanceName) { $conns[[string]$c.InstanceName] = $c } }

$resMap = @{}
$rawModes = @(Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorListedSupportedSourceModes -ErrorAction SilentlyContinue)
if ($rawModes.Count -eq 0) {
  $rawModes = @(Get-WmiObject -Namespace root\wmi -Class WmiMonitorListedSupportedSourceModes -ErrorAction SilentlyContinue)
}
foreach ($sm in $rawModes) {
  if (-not $sm.InstanceName) { continue }
  $bestW = 0; $bestH = 0
  foreach ($md in @($sm.MonitorSourceModes)) {
    $w = [int]$md.HorizontalActivePixels; $h = [int]$md.VerticalActivePixels
    if (($w * $h) -gt ($bestW * $bestH)) { $bestW = $w; $bestH = $h }
  }
  if ($bestW -gt 0 -and $bestH -gt 0) {
    $resMap[[string]$sm.InstanceName] = "${bestW}x${bestH}"
  }
}

$fallbackRes = ''
try {
  $vc = @(Get-CimInstance -ClassName Win32_VideoController -ErrorAction SilentlyContinue | Where-Object { $_.CurrentHorizontalResolution -gt 0 })
  if ($vc.Count -gt 0) {
    $fallbackRes = "$($vc[0].CurrentHorizontalResolution)x$($vc[0].CurrentVerticalResolution)"
  }
} catch {}

$out = @()
$idx = 0
foreach ($m in $ids) {
  if ($m.Active -eq $false) { continue }
  $inst = [string]$m.InstanceName
  $mfgCode  = Decode-EdidStr $m.ManufacturerName
  $model    = Decode-EdidStr $m.UserFriendlyName
  $serial   = Decode-EdidStr $m.SerialNumberID
  $prodCode = Decode-EdidStr $m.ProductCodeID
  $year     = [int]$m.YearOfManufacture
  $week     = [int]$m.WeekOfManufacture

  $wCm = 0; $hCm = 0; $inches = 0
  if ($params.ContainsKey($inst)) {
    $wCm = [int]$params[$inst].MaxHorizontalImageSize
    $hCm = [int]$params[$inst].MaxVerticalImageSize
    if ($wCm -gt 5 -and $hCm -gt 5) {
      $inches = [math]::Round([math]::Sqrt(($wCm * $wCm) + ($hCm * $hCm)) / 2.54, 1)
    }
  }

  $connCode = '-2'
  if ($conns.ContainsKey($inst)) { $connCode = [string]$conns[$inst].VideoOutputTechnology }
  $connLabel = if ($connMap.ContainsKey($connCode)) { $connMap[$connCode] } else { "Porta ($connCode)" }
  $isInternal = ($connCode -in @('6','11','13','2147483648')) -or ($inst -match 'DISPLAY\\(BOE|AUO|CMN|CMO|LGD|IVO|NCP|CSO|SHP)')

  $res = if ($resMap.ContainsKey($inst)) { $resMap[$inst] } else { $fallbackRes }
  $out += [PSCustomObject]@{
    index = ($idx + 1)
    instance = $inst
    mfg_code = $mfgCode
    model = $model
    product_code = $prodCode
    serial = $serial
    year = $year
    week = $week
    width_cm = $wCm
    height_cm = $hCm
    inches = $inches
    connection = $connLabel
    is_internal = [bool]$isInternal
    resolution = $res
  }
  $idx++
}

# Fallback for legacy VGA/XP/VM monitors when WmiMonitorID returns 0 items
if ($out.Count -eq 0) {
  $dmList = @(Get-CimInstance -ClassName Win32_DesktopMonitor -ErrorAction SilentlyContinue)
  if ($dmList.Count -eq 0) {
    $dmList = @(Get-WmiObject -Class Win32_DesktopMonitor -ErrorAction SilentlyContinue)
  }
  foreach ($dm in $dmList) {
    $pnp = [string]$dm.PNPDeviceID
    if (-not $pnp -and -not $dm.Name) { continue }
    $dmRes = if ($dm.ScreenWidth -and $dm.ScreenHeight) { "$($dm.ScreenWidth)x$($dm.ScreenHeight)" } else { $fallbackRes }
    $out += [PSCustomObject]@{
      index = ($idx + 1)
      instance = if ($pnp) { $pnp } else { "LEGACY_$idx" }
      mfg_code = ''
      model = [string]($dm.Name)
      product_code = ''
      serial = ''
      year = 0
      week = 0
      width_cm = 0
      height_cm = 0
      inches = 0
      connection = 'VGA / Legado'
      is_internal = $false
      resolution = $dmRes
    }
    $idx++
  }
}

Write-Output ('__MONJSON__' + ([PSCustomObject]@{ count = $out.Count; displays = $out } | ConvertTo-Json -Depth 5 -Compress))
"""


def _wrap_ps_b64(ps_script: str) -> str:
    b64 = base64.b64encode(ps_script.encode("utf-8")).decode("ascii")
    return (
        "$ErrorActionPreference='Continue'; "
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
        f"$__s=[System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{b64}')); "
        "Invoke-Expression $__s"
    )


def _clean_serial(raw: Any) -> str:
    val = str(raw or "").strip()
    if val.upper() in GENERIC_SERIALS or len(val) < 3:
        return ""
    if set(val) <= {"0", "F", "f", "-", " "}:
        return ""
    return val[:120]


def _resolve_brand(mfg_code: str, model_raw: str) -> str:
    code = str(mfg_code or "").strip().upper()
    if code in EDID_PNP_MANUFACTURERS:
        return EDID_PNP_MANUFACTURERS[code]
    m_low = str(model_raw or "").lower()
    for kw, brand in (
        ("dell", "Dell"),
        ("samsung", "Samsung"),
        ("lg ", "LG"),
        ("aoc", "AOC"),
        ("lenovo", "Lenovo"),
        ("thinkvision", "Lenovo"),
        ("philips", "Philips"),
        ("hp ", "HP"),
        ("acer", "Acer"),
        ("asus", "ASUS"),
        ("benq", "BenQ"),
        ("viewsonic", "ViewSonic"),
        ("barco", "Barco"),
        ("eizo", "EIZO"),
        ("positivo", "Positivo"),
        ("multilaser", "Multilaser"),
        ("concordia", "Concórdia"),
    ):
        if kw in m_low:
            return brand
    return code if code else "Genérico / PnP"


def _normalize_display_entry(raw: Dict[str, Any], index: int) -> Dict[str, Any]:
    mfg_code = str(raw.get("mfg_code") or "").strip().upper()
    model_raw = str(raw.get("model") or "").strip()
    prod_code = str(raw.get("product_code") or "").strip().upper()
    is_internal = bool(raw.get("is_internal"))
    brand = _resolve_brand(mfg_code, model_raw)
    serial = _clean_serial(raw.get("serial"))

    try:
        inches = round(float(raw.get("inches") or 0), 1)
    except (TypeError, ValueError):
        inches = 0.0
    if inches < 7.0 or inches > 120.0:
        inches = 0.0

    try:
        year = int(raw.get("year") or 0)
    except (TypeError, ValueError):
        year = 0
    if year < 1995 or year > 2035:
        year = 0

    try:
        week = int(raw.get("week") or 0)
    except (TypeError, ValueError):
        week = 0
    if week < 1 or week > 53:
        week = 0

    connection = str(raw.get("connection") or "Desconhecida").strip()
    resolution = str(raw.get("resolution") or "").strip()
    instance = str(raw.get("instance") or f"DISPLAY_{index}").strip()

    if not model_raw:
        size_part = f' {inches}"' if inches else ""
        code_part = f" ({mfg_code}{prod_code})" if (mfg_code or prod_code) else ""
        model_display = (
            f"Painel Integrado{size_part}{code_part}"
            if is_internal
            else f"Monitor{size_part}{code_part}".strip()
        )
    else:
        model_display = model_raw

    # Unique stable key for deduplicating this display across scans
    if serial:
        uid = f"sn:{mfg_code or 'UNK'}:{serial.upper()}"
    else:
        uid = f"inst:{instance.upper()}"

    size_label = f'{inches:g}"' if inches else ""
    short_label = f"{brand} {model_display}".strip()
    if brand.lower() in model_display.lower():
        short_label = model_display
    if size_label and size_label not in short_label:
        short_label = f"{short_label} ({size_label})"

    return {
        "index": index,
        "uid": uid,
        "instance": instance,
        "mfg_code": mfg_code,
        "manufacturer": brand,
        "model": model_display,
        "product_code": prod_code,
        "serial_number": serial,
        "inches": inches,
        "size_label": size_label,
        "connection": connection,
        "resolution": resolution,
        "year": year,
        "week": week,
        "is_internal": is_internal,
        "screen_kind": "Tela Integrada (Notebook)" if is_internal else "Monitor Externo",
        "short_label": short_label,
    }


def _parse_monitor_stdout(stdout: str) -> Tuple[bool, List[Dict[str, Any]], str]:
    txt = str(stdout or "").strip()
    marker = "__MONJSON__"
    pos = txt.rfind(marker)
    if pos >= 0:
        json_part = txt[pos + len(marker) :].strip()
    else:
        # Try finding outermost JSON object
        brace = txt.find("{")
        json_part = txt[brace:].strip() if brace >= 0 else ""

    if not json_part:
        return False, [], f"Saída sem JSON EDID ({txt[:180]})"

    try:
        parsed = json.loads(json_part)
    except Exception as exc:
        return False, [], f"Falha ao interpretar JSON EDID: {exc}"

    raw_displays = parsed.get("displays") if isinstance(parsed, dict) else []
    if isinstance(raw_displays, dict):
        raw_displays = [raw_displays]
    if not isinstance(raw_displays, list):
        raw_displays = []

    normalized: List[Dict[str, Any]] = []
    for idx, entry in enumerate(raw_displays, start=1):
        if isinstance(entry, dict):
            normalized.append(_normalize_display_entry(entry, idx))
    return True, normalized, ""


async def _run_monitor_scan_on_agent_async(
    ag: Agent, timeout_sec: int = 35
) -> Tuple[Agent, bool, List[Dict[str, Any]], str]:
    wrapped = _wrap_ps_b64(MONITOR_SCAN_PS1)
    try:
        res = await ag.nats_cmd(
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
    except Exception as exc:
        return ag, False, [], str(exc)

    if res in ("timeout", "natsdown", "error") or res is None:
        return ag, False, [], f"Agente sem resposta ({res or 'empty'})"

    stdout = ""
    if isinstance(res, dict):
        stdout = str(res.get("stdout") if "stdout" in res else (res.get("Stdout") or "")).strip()
        if not stdout:
            stderr = str(res.get("stderr") if "stderr" in res else (res.get("Stderr") or "")).strip()
            return ag, False, [], stderr or "empty_stdout"
    else:
        stdout = str(res).strip()

    ok, displays, err = _parse_monitor_stdout(stdout)
    return ag, ok, displays, err


def sync_agent_monitors_to_inventory(
    ag: Agent,
    displays: List[Dict[str, Any]],
    username: str,
) -> Dict[str, Any]:
    """
    Persists ALL detected displays for an Agent both:
    1) On the Agent's own InventoryAsset.extra_data['monitors'] (for quick display on PC row & SummaryTab), AND
    2) As individual InventoryAsset(category='monitor') items linked to this PC, preserving Patrimonio and tracking movements!
    """
    now_iso = djangotime.now().isoformat()
    now_br = djangotime.localtime(djangotime.now()).strftime("%d/%m/%Y %H:%M")

    # 1. Ensure the PC's own InventoryAsset tag exists and store compact monitor summary
    pc_tag, _ = InventoryAsset.objects.get_or_create(
        agent=ag,
        defaults={
            "site": ag.site,
            "category": "ativo_monitorado",
            "name": ag.hostname,
            "source": "agent_sync",
            "imported_by": username,
        },
    )
    pc_extra = dict(pc_tag.extra_data or {})
    pc_extra["monitors"] = displays
    pc_extra["monitor_count"] = len(displays)
    pc_extra["external_monitor_count"] = sum(1 for d in displays if not d.get("is_internal"))
    pc_extra["monitors_scanned_at"] = now_iso
    pc_tag.extra_data = pc_extra
    pc_tag.save(update_fields=["extra_data", "updated_at"])

    # 2. Load existing monitor assets in this client/site for deduplication & movement tracking
    existing_monitors = list(
        InventoryAsset.objects.filter(
            category="monitor",
            agent__isnull=True,
            site__client_id=ag.site.client_id,
        )
    )
    by_serial: Dict[str, InventoryAsset] = {}
    by_uid: Dict[str, InventoryAsset] = {}
    previously_on_this_pc: List[InventoryAsset] = []

    for mon in existing_monitors:
        ex = mon.extra_data if isinstance(mon.extra_data, dict) else {}
        sn = _clean_serial(mon.serial_number).upper()
        if sn:
            by_serial[sn] = mon
        uid_val = str(ex.get("monitor_uid") or "").strip().upper()
        if uid_val:
            by_uid[uid_val] = mon
        if str(ex.get("linked_agent_id") or "") == ag.agent_id:
            previously_on_this_pc.append(mon)

    created = 0
    updated = 0
    moved = 0
    matched_pks: set[int] = set()
    pc_sector = (pc_tag.sector_location or "").strip()
    pc_resp = (pc_tag.responsible or ag.logged_in_username or ag.last_logged_in_user or "").strip()

    for disp in displays:
        sn_clean = _clean_serial(disp.get("serial_number"))
        sn_upper = sn_clean.upper()
        uid_scoped = (
            disp["uid"].upper()
            if sn_clean
            else f"AG:{ag.agent_id}:{disp['uid']}".upper()
        )

        mon_asset: Optional[InventoryAsset] = None
        if sn_upper and sn_upper in by_serial:
            mon_asset = by_serial[sn_upper]
        elif uid_scoped in by_uid:
            mon_asset = by_uid[uid_scoped]
        elif disp["uid"].upper() in by_uid:
            cand = by_uid[disp["uid"].upper()]
            cand_ex = cand.extra_data if isinstance(cand.extra_data, dict) else {}
            if str(cand_ex.get("linked_agent_id") or "") == ag.agent_id:
                mon_asset = cand

        is_new = mon_asset is None
        if mon_asset is None:
            mon_asset = InventoryAsset(
                site=ag.site,
                category="monitor",
                source="monitor_auto_sync",
                imported_by=username,
            )

        mon_extra = dict(mon_asset.extra_data or {})
        prev_host = str(mon_extra.get("linked_agent_hostname") or "").strip()
        prev_agent_id = str(mon_extra.get("linked_agent_id") or "").strip()
        movement_history = list(mon_extra.get("movement_history") or [])

        if (not is_new) and prev_agent_id and prev_agent_id != ag.agent_id:
            moved += 1
            movement_history.insert(
                0,
                {
                    "at": now_iso,
                    "label": now_br,
                    "from_host": prev_host or prev_agent_id,
                    "to_host": ag.hostname,
                    "event": f"Movido de {prev_host or prev_agent_id} para {ag.hostname}",
                },
            )
            movement_history = movement_history[:30]

        mon_asset.site = ag.site
        mon_asset.category = "monitor"
        mon_asset.asset_subtype = disp["screen_kind"]
        mon_asset.name = f"{disp['short_label']} — {ag.hostname}"[:255]
        mon_asset.manufacturer = disp["manufacturer"][:255]
        mon_asset.model_name = disp["model"][:255]
        if sn_clean:
            mon_asset.serial_number = sn_clean[:255]
        mon_asset.operating_system = " • ".join(
            p
            for p in (
                disp["size_label"],
                disp["resolution"],
                disp["connection"],
                f"Fab. {disp['year']}" if disp.get("year") else "",
            )
            if p
        )[:255]
        # Inherit PC sector & responsible if not manually customized or if monitor moved to another PC
        if pc_sector and (not mon_asset.sector_location or (prev_agent_id and prev_agent_id != ag.agent_id)):
            mon_asset.sector_location = pc_sector[:255]
        if pc_resp and (not mon_asset.responsible or (prev_agent_id and prev_agent_id != ag.agent_id)):
            mon_asset.responsible = pc_resp[:255]
        mon_asset.status = "ativo"
        mon_asset.source = "monitor_auto_sync"
        mon_asset.imported_by = username

        mon_extra.update(
            {
                "monitor_uid": uid_scoped,
                "linked_agent_id": ag.agent_id,
                "linked_agent_hostname": ag.hostname,
                "linked_agent_site": f"{ag.site.client.name} / {ag.site.name}",
                "screen_index": disp["index"],
                "total_screens_on_pc": len(displays),
                "is_internal": bool(disp["is_internal"]),
                "inches": disp["inches"],
                "size_label": disp["size_label"],
                "connection": disp["connection"],
                "resolution": disp["resolution"],
                "manufacture_year": disp["year"],
                "manufacture_week": disp["week"],
                "mfg_code": disp["mfg_code"],
                "product_code": disp["product_code"],
                "instance": disp["instance"],
                "last_detected_at": now_iso,
                "movement_history": movement_history,
            }
        )
        mon_asset.extra_data = mon_extra
        mon_asset.save()

        # Enrich the display dict on PC's extra_data with this monitor's asset_id & patrimonio
        disp["asset_id"] = mon_asset.pk
        disp["patrimonio"] = mon_asset.patrimonio or ""

        matched_pks.add(mon_asset.pk)
        if is_new:
            created += 1
        else:
            updated += 1

    # Save enriched displays (with asset_id + patrimonio) back onto PC tag
    pc_extra["monitors"] = displays
    pc_tag.extra_data = pc_extra
    pc_tag.save(update_fields=["extra_data", "updated_at"])

    # Mark monitors previously attached to THIS PC that disappeared during this live scan
    disconnected = 0
    for old_mon in previously_on_this_pc:
        if old_mon.pk in matched_pks:
            continue
        if old_mon.status != "desconectado":
            old_mon.status = "desconectado"
            old_ex = dict(old_mon.extra_data or {})
            hist = list(old_ex.get("movement_history") or [])
            hist.insert(
                0,
                {
                    "at": now_iso,
                    "label": now_br,
                    "from_host": ag.hostname,
                    "to_host": "",
                    "event": f"Não detectado em {ag.hostname} no scan de {now_br}",
                },
            )
            old_ex["movement_history"] = hist[:30]
            old_ex["disconnected_at"] = now_iso
            old_mon.extra_data = old_ex
            old_mon.save(update_fields=["status", "extra_data", "updated_at"])
            disconnected += 1

    return {
        "agent_id": ag.agent_id,
        "hostname": ag.hostname,
        "displays_found": len(displays),
        "external_count": sum(1 for d in displays if not d.get("is_internal")),
        "internal_count": sum(1 for d in displays if d.get("is_internal")),
        "created": created,
        "updated": updated,
        "moved": moved,
        "disconnected": disconnected,
        "displays": displays,
    }


def scan_agents_monitors_parallel(
    agents: List[Agent],
    username: str,
    max_concurrency: int = 18,
    timeout_sec: int = 35,
) -> Dict[str, Any]:
    """Scans all online Windows agents in parallel and syncs all monitors into InventoryAsset."""
    online_win = [
        a
        for a in agents
        if a.plat == AgentPlat.WINDOWS
        and a.status == AGENT_STATUS_ONLINE
        and str(a.version or "").strip() not in ("", "0.1.0", "1.0.0")
    ]

    async def _run_batch() -> List[Tuple[Agent, bool, List[Dict[str, Any]], str]]:
        sem = asyncio.Semaphore(max_concurrency)

        async def _guarded(ag: Agent):
            async with sem:
                return await _run_monitor_scan_on_agent_async(ag, timeout_sec=timeout_sec)

        return await asyncio.gather(*[_guarded(a) for a in online_win])

    raw_results = asyncio.run(_run_batch()) if online_win else []

    ok_count = 0
    fail_count = 0
    total_displays = 0
    total_created = 0
    total_updated = 0
    total_moved = 0
    total_disconnected = 0
    details: List[Dict[str, Any]] = []

    for ag, ok, displays, err in raw_results:
        if ok:
            ok_count += 1
            res = sync_agent_monitors_to_inventory(ag, displays, username)
            total_displays += res["displays_found"]
            total_created += res["created"]
            total_updated += res["updated"]
            total_moved += res["moved"]
            total_disconnected += res["disconnected"]
            details.append({"success": True, **res})
        else:
            fail_count += 1
            details.append(
                {
                    "success": False,
                    "agent_id": ag.agent_id,
                    "hostname": ag.hostname,
                    "displays_found": 0,
                    "error": err,
                }
            )

    return {
        "total_agents_eligible": len(online_win),
        "scanned_ok": ok_count,
        "scanned_failed": fail_count,
        "total_displays_found": total_displays,
        "monitors_created": total_created,
        "monitors_updated": total_updated,
        "monitors_moved": total_moved,
        "monitors_disconnected": total_disconnected,
        "details": details,
    }


HOSTNAME_SECTOR_RULES: List[Tuple[str, str]] = [
    (r"(?:^|[-_])(AGM|AGN|AGEND)", "Agendamento"),
    (r"(?:^|[-_])(ENF|ENTREV)", "Enfermagem / Entrevista"),
    (r"(?:^|[-_])(FIN|FNC)", "Financeiro"),
    (r"(?:^|[-_])(CONT|CTB)", "Contabilidade"),
    (r"(?:^|[-_])(JUR)", "Jurídico"),
    (r"(?:^|[-_])(TI|INF)", "TI / Infraestrutura"),
    (r"(?:^|[-_])(REC|ATEND)", "Recepção / Atendimento"),
    (r"(?:^|[-_])(FAT)", "Faturamento"),
    (r"(?:^|[-_])(RH)", "Recursos Humanos"),
    (r"(?:^|[-_])(DIR|OPR)", "Diretoria / Operações"),
    (r"(?:^|[-_])(CONS|MED|LAUDO)", "Consultório / Laudos"),
    (r"(?:^|[-_])(USG|ECO|TOMO|RM|RX|MAMO)", "Sala de Exames / Imagem"),
    (r"(?:^|[-_])(LAB|COL)", "Laboratório / Coleta"),
    (r"(?:^|[-_])(FARM|EST)", "Farmácia / Estoque"),
    (r"(?:^|[-_])(CALL|TEL|SAC)", "Call Center / SAC"),
]


def infer_sector_for_agent(ag: Agent) -> str:
    # 1. Try AD OU from description (e.g. "AD [crd.local | OU=Computadores,OU=Enfermagem,OU=CRD,DC=crd,DC=local]")
    desc = str(ag.description or "")
    ou_matches = re.findall(r"OU=([^,\]\r\n]+)", desc, flags=re.IGNORECASE)
    skip_ous = {"computadores", "computers", "crd", "diagnose", "workstations", "estacoes", "estações", "domain controllers"}
    for ou in ou_matches:
        clean = ou.strip()
        if clean and clean.lower() not in skip_ous:
            return clean

    # 2. Try Hostname prefixes
    host = str(ag.hostname or "").strip().upper()
    for pat, label in HOSTNAME_SECTOR_RULES:
        if re.search(pat, host):
            return label

    # 3. Try logged-in username hints (e.g. "agendamento.14", "eco.sala04", "entrevista")
    user_low = str(ag.logged_in_username or ag.last_logged_in_user or "").strip().lower()
    if user_low:
        if "agend" in user_low:
            return "Agendamento"
        if "entrev" in user_low or "enferm" in user_low:
            return "Enfermagem / Entrevista"
        if "recep" in user_low:
            return "Recepção"
        if "eco" in user_low or "sala" in user_low or "usg" in user_low:
            return "Sala de Exames"
        if "laudo" in user_low:
            return "Laudos"
        if "finan" in user_low or "gerent" in user_low:
            return "Financeiro"
    return ""


def auto_fill_sectors_for_agents(agents: List[Agent], username: str) -> Dict[str, Any]:
    updated_pcs = 0
    updated_monitors = 0
    skipped = 0

    for ag in agents:
        inferred = infer_sector_for_agent(ag)
        if not inferred:
            skipped += 1
            continue
        tag, _ = InventoryAsset.objects.get_or_create(
            agent=ag,
            defaults={
                "site": ag.site,
                "category": "ativo_monitorado",
                "name": ag.hostname,
                "source": "agent_sync",
                "imported_by": username,
            },
        )
        if not (tag.sector_location or "").strip():
            tag.sector_location = inferred[:255]
            tag.imported_by = username
            tag.save(update_fields=["sector_location", "imported_by", "updated_at"])
            updated_pcs += 1

        # Propagate sector to linked monitors that still have blank sector
        linked_mons = InventoryAsset.objects.filter(
            category="monitor",
            agent__isnull=True,
            site_id=ag.site_id,
            sector_location="",
            extra_data__linked_agent_id=ag.agent_id,
        )
        for mon in linked_mons:
            mon.sector_location = (tag.sector_location or inferred)[:255]
            mon.save(update_fields=["sector_location", "updated_at"])
            updated_monitors += 1

    return {
        "updated_pcs": updated_pcs,
        "updated_monitors": updated_monitors,
        "skipped": skipped,
    }
