import asyncio
import base64
import json
import math
import re
from contextlib import suppress
from typing import Any, Dict, List, Optional, Tuple

from django.utils import timezone as djangotime

from agents.models import Agent, InventoryAsset
from tacticalrmm.constants import AGENT_STATUS_ONLINE, AgentPlat

# Official PNP 3-letter EDID Manufacturer IDs -> Human-readable brand names (140+ global & Brazilian market brands)
EDID_PNP_MANUFACTURERS: Dict[str, str] = {
    "DEL": "Dell",
    "SAM": "Samsung",
    "SEC": "Samsung",
    "SEM": "Samsung",
    "SDC": "Samsung Display",
    "GSM": "LG",
    "LGD": "LG Display",
    "LGS": "LG",
    "AOC": "AOC",
    "ENV": "Envision / AOC",
    "TPV": "TPV / AOC / Philips",
    "LEN": "Lenovo",
    "LNV": "Lenovo",
    "PHL": "Philips",
    "PHE": "Philips",
    "HWP": "HP",
    "HPN": "HP",
    "HPO": "HP",
    "HPD": "HP",
    "ACR": "Acer",
    "ACI": "ASUS",
    "AUS": "ASUS",
    "ASU": "ASUS",
    "BNQ": "BenQ",
    "VSC": "ViewSonic",
    "ENC": "EIZO",
    "EIZ": "EIZO",
    "BAR": "Barco",
    "NEC": "NEC",
    "MSI": "MSI",
    "GBT": "Gigabyte",
    "SNY": "Sony",
    "IVM": "Iiyama",
    "SHP": "Sharp",
    "TOS": "Toshiba",
    "TSB": "Toshiba / Semp",
    "SMP": "Semp Toshiba",
    "TCL": "TCL",
    "PHI": "Philco",
    "PHC": "Philco",
    "BRT": "Britânia",
    "HIS": "Hisense",
    "PNR": "Planar",
    "MEI": "Panasonic",
    "MAT": "Panasonic",
    "PIO": "Pioneer",
    "MEL": "Mitsubishi",
    "JVC": "JVC",
    "FUS": "Fujitsu",
    "FJT": "Fujitsu",
    "IBM": "IBM",
    "CPQ": "Compaq",
    "GWY": "Gateway",
    "MAG": "MAG",
    "MED": "Medion",
    "BOE": "BOE",
    "AUO": "AU Optronics",
    "CMN": "Chimei Innolux",
    "CMO": "Chi Mei",
    "IVO": "InfoVision",
    "CSO": "CSOT",
    "NCP": "NCP",
    "CPT": "Chunghwa",
    "HSD": "HannStar",
    "HSP": "Hannspree",
    "HSL": "Hansol",
    "KTC": "KTC / Concórdia",
    "HKC": "HKC / HQ",
    "HQT": "HQ",
    "SPT": "Sceptre",
    "XMI": "Xiaomi",
    "HUA": "Huawei",
    "POS": "Positivo",
    "MLT": "Multilaser",
    "CCE": "CCE",
    "ITA": "Itautec",
    "STI": "Semp Toshiba (STI)",
    "BLC": "Bluecase",
    "DUX": "Duex",
    "PCH": "Pichau",
    "MNC": "Mancer",
    "APP": "Apple",
    "WAC": "Wacom",
    "ELO": "Elo Touch",
    "CHR": "Chrontel",
    "STN": "Samtron",
    "PRO": "Proview",
    "PTS": "Proview",
    "MAX": "Maxdata",
    "BMD": "Blackmagic",
    "DWE": "Daewoo",
    "EXP": "Data Export",
    "CTX": "CTX",
    "ADI": "ADI",
    "AST": "AST",
    "EPI": "Envision",
    "FMI": "Fujitsu",
    "HIT": "Hitachi",
    "HTC": "Hitachi",
    "HYO": "Hyundai",
    "HYQ": "Hyundai",
    "IOD": "I-O Data",
    "KDS": "KDS",
    "KME": "Kimex",
    "MTC": "MITAC",
    "NVD": "NVIDIA",
    "OQI": "Optiquest",
    "PBN": "Packard Bell",
    "PGS": "Princeton",
    "PIX": "Pixio",
    "QDS": "Quanta Display",
    "RZR": "Razer",
    "SKW": "Skyworth",
    "SNI": "Siemens",
    "SUN": "Sun",
    "TAT": "Tatung",
    "TRL": "Royal Information",
    "VIZ": "Vizio",
    "ZCM": "Zenith",
}

PANEL_OEM_CODES = {"BOE", "AUO", "CMN", "CMO", "LGD", "IVO", "NCP", "CSO", "SHP", "SDC", "CPT"}
INVALID_PNP_CODES = {"", "@@@", "NON", "UNK", "PNP", "XXX", "AAA", "ZZZ", "DEF", "GEN", "STD", "MON"}

GENERIC_SERIALS = {
    "",
    "0",
    "1",
    "0000",
    "000000",
    "00000000",
    "0000000000",
    "000000000000",
    "000000000001",
    "00000001",
    "000001",
    "01010101",
    "16843009",
    "12345",
    "123456",
    "1234567",
    "12345678",
    "123456789",
    "1234567890",
    "123456789012",
    "1234567890123",
    "SN00000001",
    "A0000001",
    "B0000001",
    "NONE",
    "NULL",
    "N/A",
    "NA",
    "UNKNOWN",
    "DEFAULT STRING",
    "TO BE FILLED BY O.E.M.",
    "SERIALNUMBER",
    "SERIAL NUMBER",
    "SERIAL",
    "NOT SPECIFIED",
    "UNSPECIFIED",
}

STANDARD_DIAGONALS = (
    11.6,
    12.5,
    13.3,
    14.0,
    15.6,
    16.0,
    17.0,
    17.3,
    18.5,
    19.0,
    19.5,
    20.0,
    21.5,
    22.0,
    23.0,
    23.6,
    23.8,
    24.0,
    24.5,
    25.0,
    27.0,
    28.0,
    29.0,
    31.5,
    32.0,
    34.0,
    40.0,
    42.0,
    43.0,
    49.0,
    50.0,
    55.0,
    58.0,
    65.0,
    75.0,
)

# Pure WMI + Raw Registry EDID collector — works reliably in Session 0 (NT AUTHORITY\SYSTEM),
# extracts exact millimeter dimensions, native resolution + refresh rate (Hz), all 4 EDID descriptor
# blocks (0xFC name, 0xFF ASCII serial, 0xFE extra text, 0xFD Hz range), header serial, and PnP FriendlyName.
MONITOR_SCAN_PS1 = r"""
$ErrorActionPreference = 'SilentlyContinue'
function Decode-EdidStr([UInt16[]]$arr) {
  if (-not $arr) { return '' }
  $chars = foreach ($c in $arr) { if ($c -gt 31 -and $c -lt 127) { [char]$c } }
  return ((-join $chars).Trim())
}
function Decode-EdidBytesAscii([byte[]]$bytes, [int]$offset, [int]$len) {
  if (-not $bytes -or $bytes.Length -lt ($offset + $len)) { return '' }
  $sb = New-Object System.Text.StringBuilder
  for ($i = $offset; $i -lt ($offset + $len); $i++) {
    $b = $bytes[$i]
    if ($b -eq 0x0A -or $b -eq 0x00) { break }
    if ($b -ge 32 -and $b -lt 127) { [void]$sb.Append([char]$b) }
  }
  return $sb.ToString().Trim()
}
function Parse-RawEdid([byte[]]$b) {
  $r = @{
    valid = $false; mfg = ''; prod_hex = ''; serial_hdr = '';
    week = 0; year = 0; w_cm = 0; h_cm = 0; w_mm = 0; h_mm = 0;
    nat_w = 0; nat_h = 0; nat_hz = 0; min_hz = 0; max_hz = 0;
    name_fc = ''; serial_ff = ''; text_fe = ''; digital = $false
  }
  if (-not $b -or $b.Length -lt 128) { return $r }
  if ($b[0] -ne 0x00 -or $b[1] -ne 0xFF -or $b[2] -ne 0xFF -or $b[3] -ne 0xFF) { return $r }
  $r.valid = $true

  $mWord = ([int]$b[8] -shl 8) -bor [int]$b[9]
  $c1 = (($mWord -shr 10) -band 0x1F)
  $c2 = (($mWord -shr 5) -band 0x1F)
  $c3 = ($mWord -band 0x1F)
  if ($c1 -ge 1 -and $c1 -le 26 -and $c2 -ge 1 -and $c2 -le 26 -and $c3 -ge 1 -and $c3 -le 26) {
    $r.mfg = ([char](64 + $c1)) + ([char](64 + $c2)) + ([char](64 + $c3))
  }

  $prodVal = ([int]$b[11] -shl 8) -bor [int]$b[10]
  if ($prodVal -gt 0) { $r.prod_hex = ('{0:X4}' -f $prodVal) }

  $serNum = [uint32]$b[12] + ([uint32]$b[13] * 256) + ([uint32]$b[14] * 65536) + ([uint32]$b[15] * 16777216)
  if ($serNum -gt 0 -and $serNum -ne 0x01010101 -and $serNum -ne 0xFFFFFFFF) {
    $r.serial_hdr = [string]$serNum
  }

  if ($b[16] -ge 1 -and $b[16] -le 54) { $r.week = [int]$b[16] }
  if ($b[17] -ge 5 -and $b[17] -le 48) { $r.year = 1990 + [int]$b[17] }
  $r.digital = (($b[20] -band 0x80) -ne 0)
  $r.w_cm = [int]$b[21]
  $r.h_cm = [int]$b[22]

  foreach ($off in @(54, 72, 90, 108)) {
    if ($b.Length -lt ($off + 18)) { continue }
    $pclk = ([int]$b[$off + 1] -shl 8) -bor [int]$b[$off]
    if ($pclk -gt 0) {
      if ($r.nat_w -eq 0) {
        $hAct = [int]$b[$off + 2] -bor (([int]$b[$off + 4] -band 0xF0) -shl 4)
        $hBlk = [int]$b[$off + 3] -bor (([int]$b[$off + 4] -band 0x0F) -shl 8)
        $vAct = [int]$b[$off + 5] -bor (([int]$b[$off + 7] -band 0xF0) -shl 4)
        $vBlk = [int]$b[$off + 6] -bor (([int]$b[$off + 7] -band 0x0F) -shl 8)
        $hMm = [int]$b[$off + 12] -bor (([int]$b[$off + 14] -band 0xF0) -shl 4)
        $vMm = [int]$b[$off + 13] -bor (([int]$b[$off + 14] -band 0x0F) -shl 8)
        if ($hAct -ge 640 -and $vAct -ge 480) {
          $r.nat_w = $hAct; $r.nat_h = $vAct
          $totPx = [double]($hAct + $hBlk) * [double]($vAct + $vBlk)
          if ($totPx -gt 0) {
            $hz = [math]::Round(($pclk * 10000.0) / $totPx)
            if ($hz -ge 24 -and $hz -le 500) { $r.nat_hz = [int]$hz }
          }
        }
        if ($hMm -ge 150 -and $hMm -le 2800 -and $vMm -ge 90 -and $vMm -le 1800) {
          $r.w_mm = $hMm; $r.h_mm = $vMm
        }
      }
    } elseif ($b[$off] -eq 0 -and $b[$off + 1] -eq 0 -and $b[$off + 2] -eq 0) {
      $tag = $b[$off + 3]
      if ($tag -eq 0xFC -and -not $r.name_fc) {
        $r.name_fc = Decode-EdidBytesAscii $b ($off + 5) 13
      } elseif ($tag -eq 0xFF -and -not $r.serial_ff) {
        $r.serial_ff = Decode-EdidBytesAscii $b ($off + 5) 13
      } elseif ($tag -eq 0xFE) {
        $txt = Decode-EdidBytesAscii $b ($off + 5) 13
        if ($txt) {
          if ($r.text_fe) { $r.text_fe = "$($r.text_fe) | $txt" } else { $r.text_fe = $txt }
        }
      } elseif ($tag -eq 0xFD) {
        $r.min_hz = [int]$b[$off + 5]
        $r.max_hz = [int]$b[$off + 6]
      }
    }
  }
  return $r
}

$connMap = @{
  '-2'='Desconhecida'; '-1'='Outra'; '0'='VGA'; '1'='S-Video'; '2'='Composto';
  '3'='Componente'; '4'='DVI'; '5'='HDMI'; '6'='LVDS (Notebook)';
  '8'='D-Jpn'; '9'='SDI'; '10'='DisplayPort'; '11'='eDP (Notebook)';
  '12'='UDI'; '13'='UDI Interno (Notebook)'; '14'='SDTV'; '15'='Miracast';
  '16'='Display Indireto'; '2147483648'='Integrada (Notebook)'
}

$ids = @(Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorID -ErrorAction SilentlyContinue)
if ($ids.Count -eq 0) {
  $ids = @(Get-WmiObject -Namespace root\wmi -ClassName WmiMonitorID -ErrorAction SilentlyContinue)
}

$params = @{}
$rawParams = @(Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBasicDisplayParams -ErrorAction SilentlyContinue)
if ($rawParams.Count -eq 0) {
  $rawParams = @(Get-WmiObject -Namespace root\wmi -ClassName WmiMonitorBasicDisplayParams -ErrorAction SilentlyContinue)
}
foreach ($p in $rawParams) { if ($p.InstanceName) { $params[[string]$p.InstanceName] = $p } }

$conns = @{}
$rawConns = @(Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorConnectionParams -ErrorAction SilentlyContinue)
if ($rawConns.Count -eq 0) {
  $rawConns = @(Get-WmiObject -Namespace root\wmi -ClassName WmiMonitorConnectionParams -ErrorAction SilentlyContinue)
}
foreach ($c in $rawConns) { if ($c.InstanceName) { $conns[[string]$c.InstanceName] = $c } }

$resMap = @{}
$rawModes = @(Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorListedSupportedSourceModes -ErrorAction SilentlyContinue)
if ($rawModes.Count -eq 0) {
  $rawModes = @(Get-WmiObject -Namespace root\wmi -ClassName WmiMonitorListedSupportedSourceModes -ErrorAction SilentlyContinue)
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

$seenInst = @{}
$out = @()
$idx = 0
foreach ($m in $ids) {
  if ($m.Active -eq $false) { continue }
  $inst = [string]$m.InstanceName
  if (-not $inst) { continue }
  $regInst = ($inst -replace '_\d+$', '').Trim()
  $instKey = $regInst.ToUpper()
  if ($seenInst.ContainsKey($instKey)) { continue }
  if ($instKey -match '(MS_BDD|RDPDD|RDPUDD|VIDPN|PARSEC|SPACEDESK|ANYDESK|TEAMVIEWER|VIRTUAL)') { continue }
  $seenInst[$instKey] = $true

  $regBase = "HKLM:\SYSTEM\CurrentControlSet\Enum\$regInst"
  $pnpName = ''
  $rawEdid = $null
  try {
    $devItem = Get-ItemProperty -Path $regBase -ErrorAction SilentlyContinue
    if ($devItem) {
      $cand = if ($devItem.FriendlyName) { [string]$devItem.FriendlyName } elseif ($devItem.DeviceDesc) { [string]$devItem.DeviceDesc } else { '' }
      if ($cand -match ';([^;]+)$') { $cand = $Matches[1] }
      $pnpName = $cand.Trim()
    }
    $dp = Get-ItemProperty -Path "$regBase\Device Parameters" -Name 'EDID' -ErrorAction SilentlyContinue
    if ($dp -and $dp.EDID) { $rawEdid = [byte[]]$dp.EDID }
  } catch {}

  $ed = Parse-RawEdid $rawEdid
  $mfgCode  = if ($ed.mfg) { $ed.mfg } else { Decode-EdidStr $m.ManufacturerName }
  $model    = if ($ed.name_fc) { $ed.name_fc } else { Decode-EdidStr $m.UserFriendlyName }
  $serial   = if ($ed.serial_ff) { $ed.serial_ff } else { Decode-EdidStr $m.SerialNumberID }
  if (-not $serial -and $ed.serial_hdr) { $serial = $ed.serial_hdr }
  $prodCode = if ($ed.prod_hex) { $ed.prod_hex } else { Decode-EdidStr $m.ProductCodeID }

  $year = [int]$ed.year
  if ($year -lt 1995 -or $year -gt 2035) {
    $wy = [int]$m.YearOfManufacture
    if ($wy -ge 1995 -and $wy -le 2035) { $year = $wy } else { $year = 0 }
  }
  $week = [int]$ed.week
  if ($week -lt 1 -or $week -gt 54) {
    $ww = [int]$m.WeekOfManufacture
    if ($ww -ge 1 -and $ww -le 54) { $week = $ww } else { $week = 0 }
  }

  $wMm = [int]$ed.w_mm; $hMm = [int]$ed.h_mm
  $wCm = if ($ed.w_cm -gt 0) { [int]$ed.w_cm } elseif ($params.ContainsKey($inst)) { [int]$params[$inst].MaxHorizontalImageSize } else { 0 }
  $hCm = if ($ed.h_cm -gt 0) { [int]$ed.h_cm } elseif ($params.ContainsKey($inst)) { [int]$params[$inst].MaxVerticalImageSize } else { 0 }

  $inches = 0
  if ($wMm -ge 150 -and $hMm -ge 90) {
    $inches = [math]::Round([math]::Sqrt(($wMm * $wMm) + ($hMm * $hMm)) / 25.4, 2)
  } elseif ($wCm -gt 15 -and $hCm -gt 9) {
    $inches = [math]::Round([math]::Sqrt(($wCm * $wCm) + ($hCm * $hCm)) / 2.54, 2)
  }

  $connCode = '-2'
  if ($conns.ContainsKey($inst)) { $connCode = [string]$conns[$inst].VideoOutputTechnology }
  $connLabel = if ($connMap.ContainsKey($connCode)) { $connMap[$connCode] } else { "Porta ($connCode)" }
  $isInternal = ($connCode -in @('6','11','13','2147483648')) -or ($instKey -match 'DISPLAY\\(BOE|AUO|CMN|CMO|LGD|IVO|NCP|CSO|SHP|SDC)')

  $res = if ($ed.nat_w -gt 0 -and $ed.nat_h -gt 0) { "$($ed.nat_w)x$($ed.nat_h)" } elseif ($resMap.ContainsKey($inst)) { $resMap[$inst] } else { $fallbackRes }
  $hz = [int]$ed.nat_hz

  $out += [PSCustomObject]@{
    index = ($idx + 1)
    instance = $inst
    reg_instance = $regInst
    mfg_code = $mfgCode
    model = $model
    pnp_name = $pnpName
    edid_text = $ed.text_fe
    product_code = $prodCode
    serial = $serial
    serial_hdr = $ed.serial_hdr
    year = $year
    week = $week
    width_mm = $wMm
    height_mm = $hMm
    width_cm = $wCm
    height_cm = $hCm
    inches = $inches
    connection = $connLabel
    is_internal = [bool]$isInternal
    resolution = $res
    refresh_hz = $hz
    min_hz = [int]$ed.min_hz
    max_hz = [int]$ed.max_hz
    digital = [bool]$ed.digital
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
      reg_instance = if ($pnp) { $pnp } else { "LEGACY_$idx" }
      mfg_code = ''
      model = [string]($dm.Name)
      pnp_name = [string]($dm.Name)
      edid_text = ''
      product_code = ''
      serial = ''
      serial_hdr = ''
      year = 0
      week = 0
      width_mm = 0
      height_mm = 0
      width_cm = 0
      height_cm = 0
      inches = 0
      connection = 'VGA / Legado'
      is_internal = $false
      resolution = $dmRes
      refresh_hz = 0
      min_hz = 0
      max_hz = 0
      digital = $false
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


def _clean_username(raw: Any) -> str:
    val = str(raw or "").strip()
    if val.lower() in ("", "none", "-", "null", "n/a", "system", "nt authority\\system"):
        return ""
    return val[:150]


def _clean_serial(raw: Any) -> str:
    val = str(raw or "").strip()
    up = val.upper()
    if up in GENERIC_SERIALS or len(val) < 4:
        return ""
    alnum = re.sub(r"[^A-Z0-9]", "", up)
    if len(alnum) < 4:
        return ""
    # Reject repeated single/two-char dummy strings like 00000000, 11111111, AAAAAAAA, 01010101
    if len(set(alnum)) <= 2:
        return ""
    # Reject purely numeric short/sequential placeholders like 00001, 000123
    if alnum.isdigit() and (len(alnum) <= 5 or alnum.lstrip("0") in ("", "1", "12", "123", "1234", "12345")):
        return ""
    return val[:120]


def _clean_pc_brand(raw: str) -> str:
    s = str(raw or "").strip()
    low = s.lower()
    if not s or low in ("to be filled by o.e.m.", "default string", "system manufacturer", "unknown", "none"):
        return ""
    for kw, clean in (
        ("dell", "Dell"),
        ("lenovo", "Lenovo"),
        ("hewlett", "HP"),
        ("hp ", "HP"),
        ("acer", "Acer"),
        ("asus", "ASUS"),
        ("samsung", "Samsung"),
        ("positivo", "Positivo"),
        ("multilaser", "Multilaser"),
        ("lg ", "LG"),
        ("apple", "Apple"),
        ("avell", "Avell"),
        ("vaio", "VAIO"),
        ("msi", "MSI"),
        ("gigabyte", "Gigabyte"),
        ("intel", "Intel"),
    ):
        if kw in low or low == kw.strip():
            return clean
    return s.split()[0][:40]


def _clean_pc_model(raw: str, brand: str = "") -> str:
    s = str(raw or "").strip()
    low = s.lower()
    if not s or low in ("to be filled by o.e.m.", "default string", "system product name", "unknown", "none"):
        return ""
    if brand and low.startswith(brand.lower() + " "):
        s = s[len(brand) :].strip()
    return s[:60]


def _clean_pnp_friendly(raw: str) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    low = s.lower()
    if any(
        bad in low
        for bad in (
            "generic",
            "genérico",
            "generico",
            "pnp monitor",
            "monitor pnp",
            "default monitor",
            "monitor padrão",
            "integrated monitor",
            "digital flat panel",
            "wide viewing angle",
            "%1",
        )
    ):
        return ""
    # Remove trailing "(HDMI)" / "(Digital)" noise only if we want clean model, keep useful text
    return s[:120]


def _snap_commercial_inches(raw_inches: float) -> float:
    if raw_inches < 10.0 or raw_inches > 100.0:
        return 0.0
    nearest = min(STANDARD_DIAGONALS, key=lambda std: abs(raw_inches - std))
    if abs(raw_inches - nearest) <= 0.22:
        return nearest
    return round(raw_inches, 1)


def _is_valid_pnp_code(code: str) -> bool:
    c = str(code or "").strip().upper()
    return bool(re.match(r"^[A-Z]{3}$", c)) and c not in INVALID_PNP_CODES


def _resolve_brand(
    mfg_code: str, model_raw: str, edid_text: str = "", pnp_name: str = ""
) -> Tuple[str, bool]:
    """Returns (brand_name, is_tv_hint)."""
    code = str(mfg_code or "").strip().upper()
    combined = f"{model_raw} {edid_text} {pnp_name}".strip()
    comb_low = combined.lower()

    is_tv = any(
        k in comb_low
        for k in (
            "ginga",
            "smart tv",
            "android tv",
            "webos",
            "tizen",
            "bravia",
            " tv",
            "tv ",
            "dtv",
            "hdtv",
        )
    ) or comb_low.endswith("tv")

    # 1. Explicit text brand match overrides bogus/generic codes (and catches GINGA TV / Philco / Semp / etc.)
    for kw, brand in (
        ("ginga", "TV Digital (Ginga)"),
        ("dell", "Dell"),
        ("samsung", "Samsung"),
        ("lg ", "LG"),
        ("lg-", "LG"),
        ("aoc", "AOC"),
        ("lenovo", "Lenovo"),
        ("thinkvision", "Lenovo"),
        ("philips", "Philips"),
        ("philco", "Philco"),
        ("britania", "Britânia"),
        ("britânia", "Britânia"),
        ("semp", "Semp / TCL"),
        ("tcl", "TCL"),
        ("hisense", "Hisense"),
        ("hp ", "HP"),
        ("hewlett", "HP"),
        ("acer", "Acer"),
        ("asus", "ASUS"),
        ("benq", "BenQ"),
        ("viewsonic", "ViewSonic"),
        ("barco", "Barco"),
        ("eizo", "EIZO"),
        ("sony", "Sony"),
        ("positivo", "Positivo"),
        ("multilaser", "Multilaser"),
        ("concordia", "Concórdia"),
        ("concórdia", "Concórdia"),
        ("bluecase", "Bluecase"),
        ("pichau", "Pichau"),
        ("mancer", "Mancer"),
        ("duex", "Duex"),
        ("brazil pc", "Brazil PC"),
        ("hq ", "HQ"),
        ("cce", "CCE"),
        ("itautec", "Itautec"),
        ("panasonic", "Panasonic"),
        ("sharp", "Sharp"),
        ("nec ", "NEC"),
    ):
        if kw in comb_low:
            return brand, is_tv

    # 2. Official 3-letter PNP Manufacturer ID lookup
    if _is_valid_pnp_code(code) and code in EDID_PNP_MANUFACTURERS:
        return EDID_PNP_MANUFACTURERS[code], is_tv

    # 3. Infer brand from well-known commercial model prefixes when PNP code is missing/unknown
    m_up = str(model_raw or "").strip().upper()
    if re.match(r"^(LS\d{2}|S\d{2}[A-Z]|LF\d{2}|C\d{2}[A-Z]|F\d{2}T|T\d{2}[A-Z]|LC\d{2})", m_up):
        return "Samsung", is_tv
    if re.match(r"^(1970|2070|2270|2470|E970|E2070|E2270|24B[0-9]|22B[0-9]|24G[0-9]|27G[0-9]|917|936|F19|F22)", m_up):
        return "AOC", is_tv
    if re.match(r"^(V\d{3}H|K\d{3}H|SA\d{3}|KA\d{3}|EK\d{3}|QG\d{3}|VG\d{3}|P\d{3}HQL)", m_up):
        return "Acer", is_tv
    if re.match(r"^(19M|20M|22M|24M|27M|22E|24E|24G|27G|29W|32M|34W|W19|W22|E19|E20|E22|FLATRON)", m_up):
        return "LG", is_tv
    if re.match(r"^(193V|203V|223V|243V|221V|241V|242V|271V|272V)", m_up):
        return "Philips", is_tv
    if re.match(r"^(E19|E20|E22|E24|P19|P22|P23|P24|P27|S24|S27|U24|U27|SE22|SE24)", m_up):
        return "Dell", is_tv

    if _is_valid_pnp_code(code):
        return code, is_tv
    return ("TV / Painel Digital" if is_tv else "Genérico / PnP"), is_tv


def _normalize_display_entry(
    raw: Dict[str, Any],
    index: int,
    pc_manufacturer: str = "",
    pc_model: str = "",
) -> Dict[str, Any]:
    raw_mfg_code = str(raw.get("mfg_code") or "").strip().upper()
    mfg_code = raw_mfg_code if _is_valid_pnp_code(raw_mfg_code) else ""
    model_raw = str(raw.get("model") or "").strip()
    pnp_name = _clean_pnp_friendly(str(raw.get("pnp_name") or ""))
    edid_text = str(raw.get("edid_text") or "").strip()
    prod_code = str(raw.get("product_code") or "").strip().upper()
    if prod_code in ("0000", "FFFF", "NONE"):
        prod_code = ""
    is_internal = bool(raw.get("is_internal"))

    # If model_raw is empty or generic, try PnP FriendlyName or EDID 0xFE text
    if not model_raw or model_raw.lower() in ("generic pnp monitor", "monitor", "lcd monitor", "plug and play monitor"):
        if pnp_name:
            model_raw = pnp_name
        elif edid_text and not is_internal:
            first_seg = edid_text.split("|")[0].strip()
            if len(first_seg) >= 3:
                model_raw = first_seg

    brand, is_tv = _resolve_brand(mfg_code, model_raw, edid_text=edid_text, pnp_name=pnp_name)
    serial = _clean_serial(raw.get("serial"))
    if not serial:
        serial = _clean_serial(raw.get("serial_hdr"))

    # Exact physical dimensions (prefer DTD millimeters, fallback to cm)
    try:
        w_mm = int(raw.get("width_mm") or 0)
        h_mm = int(raw.get("height_mm") or 0)
    except (TypeError, ValueError):
        w_mm, h_mm = 0, 0
    try:
        w_cm = int(raw.get("width_cm") or 0)
        h_cm = int(raw.get("height_cm") or 0)
    except (TypeError, ValueError):
        w_cm, h_cm = 0, 0

    raw_inches = 0.0
    if w_mm >= 150 and h_mm >= 90 and not (w_mm == 1600 and h_mm == 900):
        raw_inches = math.sqrt((w_mm * w_mm) + (h_mm * h_mm)) / 25.4
    elif w_cm > 15 and h_cm > 9 and not (w_cm == 160 and h_cm == 90):
        raw_inches = math.sqrt((w_cm * w_cm) + (h_cm * h_cm)) / 2.54
    else:
        with suppress(Exception):
            raw_inches = float(raw.get("inches") or 0)

    inches = _snap_commercial_inches(raw_inches)
    if (not is_internal) and inches >= 32.0 and ("tv" in model_raw.lower() or not mfg_code):
        is_tv = True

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
    if week < 1 or week > 54:
        week = 0

    try:
        refresh_hz = int(raw.get("refresh_hz") or 0)
    except (TypeError, ValueError):
        refresh_hz = 0
    if refresh_hz < 24 or refresh_hz > 500:
        refresh_hz = 0

    try:
        max_hz = int(raw.get("max_hz") or 0)
    except (TypeError, ValueError):
        max_hz = 0
    if max_hz < 24 or max_hz > 500:
        max_hz = 0

    connection = str(raw.get("connection") or "Desconhecida").strip()
    resolution = str(raw.get("resolution") or "").strip()
    res_display = f"{resolution} @ {refresh_hz}Hz" if (resolution and refresh_hz) else resolution
    instance = str(raw.get("instance") or f"DISPLAY_{index}").strip()
    reg_instance = str(raw.get("reg_instance") or re.sub(r"_\d+$", "", instance)).strip()
    size_label = f'{inches:g}"' if inches else ""
    physical_dims = (
        f"{w_mm / 10:.1f} x {h_mm / 10:.1f} cm"
        if (w_mm >= 150 and h_mm >= 90)
        else (f"{w_cm} x {h_cm} cm" if (w_cm > 15 and h_cm > 9) else "")
    )

    panel_oem = ""
    panel_code = ""

    if is_internal:
        # For built-in laptop panels, display the NOTEBOOK's brand & model instead of raw LCD OEM like "AU Optronics"!
        panel_oem = EDID_PNP_MANUFACTURERS.get(mfg_code, mfg_code or "")
        panel_code = f"{mfg_code}{prod_code}" if (mfg_code or prod_code) else ""
        if edid_text:
            panel_code = f"{panel_code} / {edid_text.split('|')[0].strip()}".strip(" /")

        clean_nb_brand = _clean_pc_brand(pc_manufacturer)
        clean_nb_model = _clean_pc_model(pc_model, clean_nb_brand)
        brand = clean_nb_brand or panel_oem or "Notebook"
        if clean_nb_model:
            model_display = f"Tela Integrada {size_label} ({clean_nb_model})".replace("  ", " ").strip()
        else:
            model_display = f"Tela Integrada Notebook {size_label}".strip()
        screen_kind = "Tela Integrada (Notebook)"
        # Internal laptop panels are always tied to their host notebook — never cross-match by serial
        serial = ""
    else:
        if is_tv:
            screen_kind = "TV / Painel de Senha"
        elif brand in ("Barco", "EIZO") or "dicom" in model_raw.lower():
            screen_kind = "Monitor Diagnóstico / Médico (DICOM)"
        else:
            screen_kind = "Monitor Externo"

        if not model_raw:
            code_part = f" ({mfg_code}{prod_code})" if (mfg_code or prod_code) else ""
            base_word = "TV / Painel" if is_tv else "Monitor"
            model_display = f"{base_word} {size_label}{code_part}".replace("  ", " ").strip()
        else:
            # Strip duplicate leading brand name from model (e.g. "Acer V246HL" -> model "V246HL" when brand="Acer")
            clean_m = model_raw
            if brand and brand not in ("Genérico / PnP", "TV Digital (Ginga)", "TV / Painel Digital"):
                m_re = re.match(rf"^{re.escape(brand)}[\s\-_]+(.+)$", clean_m, flags=re.IGNORECASE)
                if m_re and len(m_re.group(1).strip()) >= 2:
                    clean_m = m_re.group(1).strip()
            model_display = clean_m

    # Unique stable key for deduplicating this display across scans
    if serial and not is_internal:
        uid = f"sn:{mfg_code or 'UNK'}:{serial.upper()}"
    else:
        uid = f"inst:{reg_instance.upper()}"

    if is_internal:
        short_label = f"{brand} {model_display}".strip()
    else:
        short_label = f"{brand} {model_display}".strip()
        if brand.lower() in model_display.lower():
            short_label = model_display
        if size_label and size_label not in short_label:
            short_label = f"{short_label} ({size_label})"

    return {
        "index": index,
        "uid": uid,
        "instance": instance,
        "reg_instance": reg_instance,
        "mfg_code": mfg_code,
        "manufacturer": brand,
        "model": model_display,
        "product_code": prod_code,
        "serial_number": serial,
        "inches": inches,
        "size_label": size_label,
        "physical_dims": physical_dims,
        "connection": connection,
        "resolution": resolution,
        "refresh_hz": refresh_hz,
        "max_hz": max_hz,
        "resolution_display": res_display,
        "year": year,
        "week": week,
        "digital": bool(raw.get("digital")),
        "is_internal": is_internal,
        "is_tv": is_tv,
        "panel_oem": panel_oem,
        "panel_code": panel_code,
        "pnp_name": pnp_name,
        "edid_text": edid_text,
        "screen_kind": screen_kind,
        "short_label": short_label,
    }


def _parse_monitor_stdout(
    stdout: str, pc_manufacturer: str = "", pc_model: str = ""
) -> Tuple[bool, List[Dict[str, Any]], str]:
    txt = str(stdout or "").strip()
    marker = "__MONJSON__"
    pos = txt.rfind(marker)
    if pos >= 0:
        json_part = txt[pos + len(marker) :].strip()
    else:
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
            normalized.append(
                _normalize_display_entry(
                    entry,
                    idx,
                    pc_manufacturer=pc_manufacturer,
                    pc_model=pc_model,
                )
            )
    return True, normalized, ""


def _extract_pc_identity(ag: Agent) -> Tuple[str, str, str]:
    """Returns (pc_manufacturer, pc_model, pc_lan_ip) safely from Agent."""
    wmi = ag.wmi_detail if isinstance(ag.wmi_detail, dict) else {}
    manuf = str(wmi.get("cs_manuf") or "").strip()
    model = str(wmi.get("cs_model") or "").strip()

    if not manuf or not model:
        comp = wmi.get("comp_sys")
        flat: Dict[str, Any] = {}
        if isinstance(comp, list):
            for entry in comp:
                if isinstance(entry, list):
                    for sub in entry:
                        if isinstance(sub, dict):
                            flat.update(sub)
                elif isinstance(entry, dict):
                    flat.update(entry)
        elif isinstance(comp, dict):
            flat.update(comp)
        manuf = manuf or str(flat.get("Manufacturer") or "").strip()
        model = model or str(flat.get("Model") or "").strip()

    if not model:
        with suppress(Exception):
            mm = str(ag.make_model or "").strip()
            if mm and mm.lower() != "unknown make/model":
                model = mm

    ip_val = ""
    with suppress(Exception):
        raw_local = str(ag.local_ips or "")
        for part in raw_local.split(","):
            clean = part.strip()
            if clean and not clean.startswith("127.") and ":" not in clean:
                ip_val = clean
                break
    return manuf, model, ip_val


async def _run_monitor_scan_on_agent_async(
    ag: Agent, timeout_sec: int = 35
) -> Tuple[Agent, bool, List[Dict[str, Any]], str]:
    wrapped = _wrap_ps_b64(MONITOR_SCAN_PS1)
    pc_manuf, pc_model, _ = _extract_pc_identity(ag)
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

    ok, displays, err = _parse_monitor_stdout(
        stdout, pc_manufacturer=pc_manuf, pc_model=pc_model
    )
    return ag, ok, displays, err


def sync_agent_monitors_to_inventory(
    ag: Agent,
    displays: List[Dict[str, Any]],
    username: str,
    shared_serials: Optional[set] = None,
) -> Dict[str, Any]:
    """
    Persists ALL detected displays for an Agent both:
    1) On the Agent's own InventoryAsset.extra_data['monitors'] (for quick display on PC row & SummaryTab), AND
    2) As individual InventoryAsset(category='monitor') items strictly linked to this PC (hostname, IP, model, sector, user, patrimonio),
       preserving Patrimonio and preventing bogus/shared factory serials from colliding across computers!
    """
    now_iso = djangotime.now().isoformat()
    now_br = djangotime.localtime(djangotime.now()).strftime("%d/%m/%Y %H:%M")
    pc_manuf, pc_model, pc_ip = _extract_pc_identity(ag)
    clean_brand = _clean_pc_brand(pc_manuf)
    clean_mod = _clean_pc_model(pc_model, clean_brand)
    pc_model_label = f"{clean_brand} {clean_mod}".strip() or pc_model

    # 1. Ensure the PC's own InventoryAsset tag exists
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

    # 2. Load existing monitor assets in this client for deduplication & movement tracking
    existing_monitors = list(
        InventoryAsset.objects.filter(
            category="monitor",
            agent__isnull=True,
            site__client_id=ag.site.client_id,
        )
    )
    by_serial: Dict[str, InventoryAsset] = {}
    by_uid: Dict[str, InventoryAsset] = {}
    by_pc_instance: Dict[str, InventoryAsset] = {}
    previously_on_this_pc: List[InventoryAsset] = []

    shared_set = {s.upper() for s in (shared_serials or set())}

    for mon in existing_monitors:
        ex = mon.extra_data if isinstance(mon.extra_data, dict) else {}
        sn = _clean_serial(mon.serial_number).upper()
        is_int_mon = bool(ex.get("is_internal"))
        if sn and (not is_int_mon) and sn not in shared_set:
            by_serial[sn] = mon
        uid_val = str(ex.get("monitor_uid") or "").strip().upper()
        if uid_val:
            by_uid[uid_val] = mon
        if str(ex.get("linked_agent_id") or "") == ag.agent_id:
            previously_on_this_pc.append(mon)
            inst_raw = str(ex.get("reg_instance") or ex.get("instance") or "").strip().upper()
            inst_base = re.sub(r"_\d+$", "", inst_raw)
            if inst_base:
                by_pc_instance[inst_base] = mon

    created = 0
    updated = 0
    moved = 0
    matched_pks: set = set()
    pc_sector = (pc_tag.sector_location or "").strip()
    pc_resp = (
        _clean_username(pc_tag.responsible)
        or _clean_username(ag.logged_in_username)
        or _clean_username(ag.last_logged_in_user)
    )

    for disp in displays:
        sn_clean = _clean_serial(disp.get("serial_number"))
        sn_upper = sn_clean.upper()
        is_int = bool(disp.get("is_internal"))
        serial_is_shared = bool(sn_upper and sn_upper in shared_set)
        can_match_by_serial = bool(sn_upper and not is_int and not serial_is_shared)

        reg_inst_upper = str(disp.get("reg_instance") or re.sub(r"_\d+$", "", str(disp.get("instance") or ""))).strip().upper()

        if can_match_by_serial:
            uid_scoped = f"SN:{disp.get('mfg_code') or 'UNK'}:{sn_upper}"
        else:
            uid_scoped = f"AG:{ag.agent_id}:INST:{reg_inst_upper}"

        mon_asset: Optional[InventoryAsset] = None
        # Priority 1: Exact same PC + same Windows registry Display Instance (updates in-place cleanly even if model/brand/serial improved!)
        if reg_inst_upper and reg_inst_upper in by_pc_instance and by_pc_instance[reg_inst_upper].pk not in matched_pks:
            mon_asset = by_pc_instance[reg_inst_upper]
        # Priority 2: Unique verified hardware serial (tracks physical monitor moved between PCs!)
        elif can_match_by_serial and sn_upper in by_serial and by_serial[sn_upper].pk not in matched_pks:
            mon_asset = by_serial[sn_upper]
        # Priority 3: Scoped UID match
        elif uid_scoped in by_uid and by_uid[uid_scoped].pk not in matched_pks:
            mon_asset = by_uid[uid_scoped]
        elif disp["uid"].upper() in by_uid and by_uid[disp["uid"].upper()].pk not in matched_pks:
            cand = by_uid[disp["uid"].upper()]
            cand_ex = cand.extra_data if isinstance(cand.extra_data, dict) else {}
            if str(cand_ex.get("linked_agent_id") or "") == ag.agent_id:
                mon_asset = cand
        # Priority 4 (Anti-Duplicate Port/Driver Change Guard on Same PC):
        # - A laptop can NEVER have 2 built-in panels -> reuse existing internal screen on this PC
        # - An external monitor without unique serial match (e.g. HDMI->DP switch or VGA) -> reuse unmatched same-model monitor on this PC
        if mon_asset is None:
            for cand in previously_on_this_pc:
                if cand.pk in matched_pks:
                    continue
                cand_ex = cand.extra_data if isinstance(cand.extra_data, dict) else {}
                cand_int = bool(cand_ex.get("is_internal"))
                if is_int and cand_int:
                    mon_asset = cand
                    break
                if (not is_int) and (not cand_int):
                    cand_mfg = str(cand_ex.get("mfg_code") or "").strip().upper()
                    cand_prod = str(cand_ex.get("product_code") or "").strip().upper()
                    if disp.get("mfg_code") and disp.get("product_code") and cand_mfg == disp["mfg_code"] and cand_prod == disp["product_code"]:
                        mon_asset = cand
                        break
                    if (
                        (cand.manufacturer or "").strip().lower() == disp["manufacturer"].strip().lower()
                        and (cand.model_name or "").strip().lower() == disp["model"].strip().lower()
                    ):
                        mon_asset = cand
                        break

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
        if sn_clean and not is_int:
            mon_asset.serial_number = sn_clean[:255]
        elif is_int:
            mon_asset.serial_number = ""

        mon_asset.operating_system = " • ".join(
            p
            for p in (
                disp["size_label"],
                disp["resolution_display"] or disp["resolution"],
                disp["connection"],
                f"Fab. {disp['year']}" if disp.get("year") else "",
            )
            if p
        )[:255]

        # Inherit PC sector & clean responsible (fix stale "None" values automatically!)
        if pc_sector and (not mon_asset.sector_location or (prev_agent_id and prev_agent_id != ag.agent_id)):
            mon_asset.sector_location = pc_sector[:255]
        existing_resp_clean = _clean_username(mon_asset.responsible)
        if not existing_resp_clean or (prev_agent_id and prev_agent_id != ag.agent_id):
            mon_asset.responsible = pc_resp[:255]

        # Do not override maintenance / loan status if user explicitly put this monitor in maintenance or loan!
        if mon_asset.status not in ("manutencao", "emprestado"):
            mon_asset.status = "ativo"
        mon_asset.source = "monitor_auto_sync"
        mon_asset.imported_by = username

        mon_extra.update(
            {
                "monitor_uid": uid_scoped,
                "linked_agent_id": ag.agent_id,
                "linked_agent_hostname": ag.hostname,
                "linked_agent_ip": pc_ip,
                "linked_agent_patrimonio": pc_tag.patrimonio or "",
                "linked_agent_model": pc_model_label,
                "linked_agent_sector": pc_sector,
                "linked_agent_user": pc_resp,
                "linked_agent_site": f"{ag.site.client.name} / {ag.site.name}",
                "screen_index": disp["index"],
                "total_screens_on_pc": len(displays),
                "is_internal": is_int,
                "is_tv": bool(disp.get("is_tv")),
                "inches": disp["inches"],
                "size_label": disp["size_label"],
                "physical_dims": disp.get("physical_dims") or "",
                "connection": disp["connection"],
                "resolution": disp["resolution"],
                "refresh_hz": disp.get("refresh_hz") or 0,
                "max_hz": disp.get("max_hz") or 0,
                "resolution_display": disp.get("resolution_display") or disp["resolution"],
                "manufacture_year": disp["year"],
                "manufacture_week": disp["week"],
                "digital": bool(disp.get("digital")),
                "mfg_code": disp["mfg_code"],
                "product_code": disp["product_code"],
                "panel_oem": disp.get("panel_oem") or "",
                "panel_code": disp.get("panel_code") or "",
                "pnp_name": disp.get("pnp_name") or "",
                "edid_text": disp.get("edid_text") or "",
                "serial_is_shared": serial_is_shared,
                "instance": disp["instance"],
                "reg_instance": disp["reg_instance"],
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
    pc_extra["monitor_count"] = len(displays)
    pc_extra["external_monitor_count"] = sum(1 for d in displays if not d.get("is_internal"))
    pc_extra["monitors_scanned_at"] = now_iso
    pc_tag.extra_data = pc_extra
    pc_tag.save(update_fields=["extra_data", "updated_at"])

    # Mark monitors previously attached to THIS PC that disappeared during this live scan
    disconnected = 0
    for old_mon in previously_on_this_pc:
        if old_mon.pk in matched_pks:
            continue
        if old_mon.status not in ("desconectado", "manutencao", "emprestado"):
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

    # Detect non-unique factory serial numbers reported simultaneously by 2+ DIFFERENT PCs
    serial_hosts: Dict[str, set] = {}
    for ag, ok, displays, _err in raw_results:
        if not ok:
            continue
        for d in displays:
            if d.get("is_internal"):
                continue
            sn = _clean_serial(d.get("serial_number")).upper()
            if sn:
                serial_hosts.setdefault(sn, set()).add(ag.agent_id)
    shared_serials = {sn for sn, hosts in serial_hosts.items() if len(hosts) > 1}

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
            res = sync_agent_monitors_to_inventory(
                ag, displays, username, shared_serials=shared_serials
            )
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

    # Automatically deduplicate monitors across touched clients so zero duplicates ever accumulate
    touched_clients = sorted({ag.site.client_id for ag, ok, _d, _e in raw_results if ok})
    dedup_res = (
        deduplicate_inventory_assets(
            client_ids=touched_clients,
            username=username,
            shared_serials=shared_serials,
            merge_agentless_pcs=False,
        )
        if touched_clients
        else {"monitors_merged": 0, "agentless_merged": 0, "total_removed": 0}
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
        "duplicates_removed": dedup_res["monitors_merged"],
        "shared_serials_isolated": len(shared_serials),
        "details": details,
    }


def _winner_score(asset: InventoryAsset) -> Tuple[int, int, int, int, float]:
    """Higher score wins when merging duplicate inventory records (never lose Patrimonio or active Loan/Maintenance!)."""
    has_pat = 1 if (asset.patrimonio or "").strip() else 0
    ex = asset.extra_data if isinstance(asset.extra_data, dict) else {}
    lc_state = str((ex.get("lifecycle") or {}).get("state") or "").lower()
    in_lc = 1 if (asset.status in ("manutencao", "emprestado") or lc_state in ("manutencao", "emprestado")) else 0
    is_active = 1 if (asset.status or "ativo") == "ativo" else 0
    has_serial = 1 if _clean_serial(asset.serial_number) else 0
    ts = asset.updated_at.timestamp() if asset.updated_at else 0.0
    return (has_pat, in_lc, is_active, has_serial, ts)


def _merge_loser_into_winner(winner: InventoryAsset, loser: InventoryAsset, username: str) -> None:
    """Copies any non-empty metadata (patrimonio, sector, responsible, notes, lifecycle, history) from loser into winner."""
    changed = False
    if not (winner.patrimonio or "").strip() and (loser.patrimonio or "").strip():
        winner.patrimonio = loser.patrimonio
        changed = True
    if not (winner.sector_location or "").strip() and (loser.sector_location or "").strip():
        winner.sector_location = loser.sector_location
        changed = True
    if not _clean_username(winner.responsible) and _clean_username(loser.responsible):
        winner.responsible = _clean_username(loser.responsible)
        changed = True
    if not (winner.notes or "").strip() and (loser.notes or "").strip():
        winner.notes = loser.notes
        changed = True
    if not _clean_serial(winner.serial_number) and _clean_serial(loser.serial_number):
        winner.serial_number = _clean_serial(loser.serial_number)
        changed = True

    w_ex = dict(winner.extra_data or {})
    l_ex = dict(loser.extra_data or {})

    # Merge movement history chronologically without duplicates
    w_mh = list(w_ex.get("movement_history") or [])
    l_mh = list(l_ex.get("movement_history") or [])
    if l_mh:
        seen_ev = {(str(e.get("at") or ""), str(e.get("event") or "")) for e in w_mh if isinstance(e, dict)}
        for ev in l_mh:
            if isinstance(ev, dict):
                key = (str(ev.get("at") or ""), str(ev.get("event") or ""))
                if key not in seen_ev:
                    w_mh.append(ev)
                    seen_ev.add(key)
        w_mh.sort(key=lambda e: str(e.get("at") or ""), reverse=True)
        w_ex["movement_history"] = w_mh[:30]
        changed = True

    # Preserve active maintenance / loan if loser had it and winner didn't
    w_lc = dict(w_ex.get("lifecycle") or {})
    l_lc = dict(l_ex.get("lifecycle") or {})
    if l_lc.get("state") in ("manutencao", "emprestado") and w_lc.get("state") not in ("manutencao", "emprestado"):
        w_ex["lifecycle"] = l_lc
        winner.status = str(l_lc.get("state"))
        changed = True
    l_lh = list(l_ex.get("lifecycle_history") or [])
    if l_lh:
        w_lh = list(w_ex.get("lifecycle_history") or [])
        seen_lh = {(str(e.get("at") or ""), str(e.get("action") or "")) for e in w_lh if isinstance(e, dict)}
        for ev in l_lh:
            if isinstance(ev, dict):
                key = (str(ev.get("at") or ""), str(ev.get("action") or ""))
                if key not in seen_lh:
                    w_lh.append(ev)
                    seen_lh.add(key)
        w_lh.sort(key=lambda e: str(e.get("at") or ""), reverse=True)
        w_ex["lifecycle_history"] = w_lh[:60]
        changed = True

    if changed:
        winner.extra_data = w_ex
        winner.imported_by = username
        winner.save()


def deduplicate_inventory_assets(
    client_ids: Optional[List[int]] = None,
    site_ids: Optional[List[int]] = None,
    agents_list: Optional[List[Agent]] = None,
    username: str = "system",
    shared_serials: Optional[set] = None,
    merge_agentless_pcs: bool = True,
) -> Dict[str, Any]:
    """
    Safely merges and removes duplicate InventoryAsset records WITHOUT ever losing
    Patrimonio, Maintenance/Loan records, Sector, Responsible or History:
      1) Duplicate monitors (same internal laptop screen, same PC + instance, same verified unique serial,
         or stale disconnected ghost copy of an active monitor on the same PC).
      2) Optionally, stale agentless 'estacao_sem_agente' records that now match a live Tactical Agent.
    """
    mon_qs = InventoryAsset.objects.filter(category="monitor", agent__isnull=True).select_related("site__client")
    if site_ids:
        mon_qs = mon_qs.filter(site_id__in=site_ids)
    elif client_ids:
        mon_qs = mon_qs.filter(site__client_id__in=client_ids)

    monitors = list(mon_qs)
    shared_set = {s.upper() for s in (shared_serials or set())}

    # Detect serials currently flagged as shared or shared across active monitors on 2+ different PCs
    sn_to_pcs: Dict[str, set] = {}
    for m in monitors:
        ex = m.extra_data if isinstance(m.extra_data, dict) else {}
        if ex.get("is_internal"):
            continue
        sn = _clean_serial(m.serial_number).upper()
        if not sn:
            continue
        if ex.get("serial_is_shared"):
            shared_set.add(sn)
            continue
        pc_id = str(ex.get("linked_agent_id") or "")
        if pc_id and (m.status or "ativo") == "ativo":
            sn_to_pcs.setdefault(sn, set()).add(pc_id)
    for sn, pcs in sn_to_pcs.items():
        if len(pcs) > 1:
            shared_set.add(sn)

    deleted_pks: set = set()
    monitors_merged = 0

    def _merge_groups(groups: Dict[Tuple[Any, ...], List[InventoryAsset]]) -> int:
        removed_here = 0
        for grp in groups.values():
            alive = [m for m in grp if m.pk not in deleted_pks]
            if len(alive) <= 1:
                continue
            alive.sort(key=_winner_score, reverse=True)
            winner = alive[0]
            for loser in alive[1:]:
                _merge_loser_into_winner(winner, loser, username)
                loser.delete()
                deleted_pks.add(loser.pk)
                removed_here += 1
        return removed_here

    # Pass 1: Max 1 internal notebook panel per PC
    g_internal: Dict[Tuple[Any, ...], List[InventoryAsset]] = {}
    for m in monitors:
        ex = m.extra_data if isinstance(m.extra_data, dict) else {}
        pc_id = str(ex.get("linked_agent_id") or "").strip()
        if pc_id and ex.get("is_internal"):
            g_internal.setdefault((m.site.client_id, pc_id, "INTERNAL"), []).append(m)
    monitors_merged += _merge_groups(g_internal)

    # Pass 2: Max 1 monitor per (PC, Windows Registry Display Instance)
    g_inst: Dict[Tuple[Any, ...], List[InventoryAsset]] = {}
    for m in monitors:
        if m.pk in deleted_pks:
            continue
        ex = m.extra_data if isinstance(m.extra_data, dict) else {}
        pc_id = str(ex.get("linked_agent_id") or "").strip()
        inst_raw = str(ex.get("reg_instance") or ex.get("instance") or "").strip().upper()
        inst_base = re.sub(r"_\d+$", "", inst_raw)
        if pc_id and inst_base:
            g_inst.setdefault((m.site.client_id, pc_id, inst_base), []).append(m)
    monitors_merged += _merge_groups(g_inst)

    # Pass 3: Max 1 monitor per verified unique hardware serial within the same client
    g_serial: Dict[Tuple[Any, ...], List[InventoryAsset]] = {}
    for m in monitors:
        if m.pk in deleted_pks:
            continue
        ex = m.extra_data if isinstance(m.extra_data, dict) else {}
        if ex.get("is_internal"):
            continue
        sn = _clean_serial(m.serial_number).upper()
        if sn and sn not in shared_set:
            g_serial.setdefault((m.site.client_id, sn), []).append(m)
    monitors_merged += _merge_groups(g_serial)

    # Pass 4: Stale disconnected ghost copy of an active monitor with identical model on the SAME PC
    g_ghost: Dict[Tuple[Any, ...], List[InventoryAsset]] = {}
    for m in monitors:
        if m.pk in deleted_pks:
            continue
        ex = m.extra_data if isinstance(m.extra_data, dict) else {}
        pc_id = str(ex.get("linked_agent_id") or "").strip()
        if not pc_id:
            continue
        key = (
            m.site.client_id,
            pc_id,
            (m.manufacturer or "").strip().lower(),
            (m.model_name or "").strip().lower(),
        )
        g_ghost.setdefault(key, []).append(m)
    for grp in g_ghost.values():
        alive = [m for m in grp if m.pk not in deleted_pks]
        if len(alive) <= 1:
            continue
        active_ones = [m for m in alive if (m.status or "ativo") != "desconectado"]
        ghost_ones = [m for m in alive if (m.status or "") == "desconectado"]
        if active_ones and ghost_ones:
            active_ones.sort(key=_winner_score, reverse=True)
            winner = active_ones[0]
            for ghost in ghost_ones:
                _merge_loser_into_winner(winner, ghost, username)
                ghost.delete()
                deleted_pks.add(ghost.pk)
                monitors_merged += 1

    # Pass 5 (Optional): Merge redundant agentless 'estacao_sem_agente' records that now have a live Tactical Agent
    agentless_merged = 0
    if merge_agentless_pcs and agents_list is not None:
        from agents.views_enhanced import _build_agent_match_lookup, _is_agentless_inventory_agent

        real_agents = [a for a in agents_list if not _is_agentless_inventory_agent(a, getattr(a, "inventory_record", None))]
        lookup = _build_agent_match_lookup(real_agents)
        st_qs = InventoryAsset.objects.filter(category="estacao_sem_agente", agent__isnull=True).select_related("site__client")
        if site_ids:
            st_qs = st_qs.filter(site_id__in=site_ids)
        elif client_ids:
            st_qs = st_qs.filter(site__client_id__in=client_ids)

        for st_asset in list(st_qs):
            ip_clean = (st_asset.ip_address or "").strip()
            name_up = (st_asset.name or "").strip().upper()
            matched_ag: Optional[Agent] = None
            if ip_clean:
                matched_ag = lookup.get(f"ip:{ip_clean}")
            if matched_ag is None and name_up:
                matched_ag = lookup.get(f"host:{name_up}") or lookup.get(f"host:{name_up.split('.')[0]}")
            if matched_ag is None or matched_ag.site.client_id != st_asset.site.client_id:
                continue
            tag, _ = InventoryAsset.objects.get_or_create(
                agent=matched_ag,
                defaults={
                    "site": matched_ag.site,
                    "category": "ativo_monitorado",
                    "name": matched_ag.hostname,
                    "source": "agent_sync",
                    "imported_by": username,
                },
            )
            _merge_loser_into_winner(tag, st_asset, username)
            st_asset.delete()
            agentless_merged += 1

    # Pass 6: Deduplicate mobile devices (celular_mobile) by device_uid, IMEI, MAC, Patrimonio or Phone Number
    mobiles_merged = 0
    mob_qs = InventoryAsset.objects.filter(category="celular_mobile", agent__isnull=True).select_related("site__client")
    if site_ids:
        mob_qs = mob_qs.filter(site_id__in=site_ids)
    elif client_ids:
        mob_qs = mob_qs.filter(site__client_id__in=client_ids)
    mob_list = list(mob_qs)
    mob_deleted: set = set()

    def _merge_mob_groups(groups: Dict[Tuple[Any, ...], List[InventoryAsset]]) -> int:
        removed_m = 0
        for grp in groups.values():
            alive = [m for m in grp if m.pk not in mob_deleted]
            if len(alive) <= 1:
                continue
            alive.sort(key=_winner_score, reverse=True)
            winner = alive[0]
            for loser in alive[1:]:
                _merge_loser_into_winner(winner, loser, username)
                loser.delete()
                mob_deleted.add(loser.pk)
                removed_m += 1
        return removed_m

    g_mob_uid: Dict[Tuple[Any, ...], List[InventoryAsset]] = {}
    g_mob_imei: Dict[Tuple[Any, ...], List[InventoryAsset]] = {}
    g_mob_mac: Dict[Tuple[Any, ...], List[InventoryAsset]] = {}
    g_mob_pat: Dict[Tuple[Any, ...], List[InventoryAsset]] = {}
    for mb in mob_list:
        ex = mb.extra_data if isinstance(mb.extra_data, dict) else {}
        duid = str(ex.get("device_uid") or "").strip()
        if duid:
            g_mob_uid.setdefault((mb.site.client_id, duid), []).append(mb)
        imei_d = "".join(ch for ch in str(ex.get("imei") or "") if ch.isdigit())
        if len(imei_d) >= 8:
            g_mob_imei.setdefault((mb.site.client_id, imei_d), []).append(mb)
        mac_u = (mb.mac_address or "").strip().upper().replace("-", ":")
        if len(mac_u) >= 12 and mac_u not in ("00:00:00:00:00:00", "02:00:00:00:00:00"):
            g_mob_mac.setdefault((mb.site.client_id, mac_u), []).append(mb)
        pat_u = (mb.patrimonio or "").strip().upper()
        if pat_u:
            g_mob_pat.setdefault((mb.site.client_id, pat_u), []).append(mb)

    mobiles_merged += _merge_mob_groups(g_mob_uid)
    mobiles_merged += _merge_mob_groups(g_mob_imei)
    mobiles_merged += _merge_mob_groups(g_mob_mac)
    mobiles_merged += _merge_mob_groups(g_mob_pat)

    return {
        "monitors_merged": monitors_merged,
        "mobiles_merged": mobiles_merged,
        "agentless_merged": agentless_merged,
        "total_removed": monitors_merged + mobiles_merged + agentless_merged,
    }


HOSTNAME_SECTOR_RULES: List[Tuple[str, str]] = [
    (r"(?:^|[-_])(AGM|AGN|AGEND)", "Agendamento"),
    (r"(?:^|[-_])(ENF|ENTREV)", "Enfermagem / Entrevista"),
    (r"(?:^|[-_])(FIN|FNC)", "Financeiro"),
    (r"(?:^|[-_])(CONT|CTB)", "Contabilidade"),
    (r"(?:^|[-_])(JUR)", "Jurídico"),
    (r"(?:^|[-_])(TI|INF)", "TI / Infraestrutura"),
    (r"(?:^|[-_])(REC|RECP|RECC|RECE|ATEND)", "Recepção / Atendimento"),
    (r"(?:^|[-_])(FAT)", "Faturamento"),
    (r"(?:^|[-_])(RH)", "Recursos Humanos"),
    (r"(?:^|[-_])(DIR|OPR)", "Diretoria / Operações"),
    (r"(?:^|[-_])(CONS|MED|LAUDO)", "Consultório / Laudos"),
    (r"(?:^|[-_])(USG|ECO|TOMO|RM|RX|MAMO|IMG)", "Sala de Exames / Imagem"),
    (r"(?:^|[-_])(LAB|COL)", "Laboratório / Coleta"),
    (r"(?:^|[-_])(FARM|EST)", "Farmácia / Estoque"),
    (r"(?:^|[-_])(ALM)", "Almoxarifado"),
    (r"(?:^|[-_])(OUV)", "Ouvidoria"),
    (r"(?:^|[-_])(CAM|CFTV|MONIT)", "Monitoramento / CFTV"),
    (r"(?:^|[-_])(AUD)", "Auditoria"),
    (r"(?:^|[-_])(COM|CMRC)", "Compras / Comercial"),
    (r"(?:^|[-_])(MKT)", "Marketing"),
    (r"(?:^|[-_])(QUA)", "Qualidade"),
    (r"(?:^|[-_])(TES)", "Tesouraria"),
    (r"(?:^|[-_])(SES|SEG)", "SESMT / Segurança"),
    (r"(?:^|[-_])(NUT)", "Nutrição"),
    (r"(?:^|[-_])(MAN)", "Manutenção"),
    (r"(?:^|[-_])(PORT)", "Portaria"),
    (r"(?:^|[-_])(TRI)", "Triagem"),
    (r"(?:^|[-_])(PLA)", "Planejamento / Plantão"),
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

    # 3. Try logged-in username hints (e.g. "agendamento.14", "eco.sala04", "entrevista", "portaria", "guiche.09")
    user_low = _clean_username(ag.logged_in_username or ag.last_logged_in_user).lower()
    if user_low:
        if "agend" in user_low:
            return "Agendamento"
        if "entrev" in user_low or "enferm" in user_low:
            return "Enfermagem / Entrevista"
        if "recep" in user_low or "guiche" in user_low or "consulta" in user_low:
            return "Recepção / Atendimento"
        if "portaria" in user_low:
            return "Portaria / Recepção"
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

        # Propagate sector to linked monitors that still have blank sector (and clean "None" responsible!)
        linked_mons = InventoryAsset.objects.filter(
            category="monitor",
            agent__isnull=True,
            site_id=ag.site_id,
            extra_data__linked_agent_id=ag.agent_id,
        )
        for mon in linked_mons:
            changed = False
            if not (mon.sector_location or "").strip():
                mon.sector_location = (tag.sector_location or inferred)[:255]
                changed = True
            if (mon.responsible or "").strip().lower() in ("none", "-", "null"):
                mon.responsible = _clean_username(tag.responsible) or _clean_username(ag.logged_in_username) or _clean_username(ag.last_logged_in_user)
                changed = True
            if changed:
                mon.save(update_fields=["sector_location", "responsible", "updated_at"])
                updated_monitors += 1

    return {
        "updated_pcs": updated_pcs,
        "updated_monitors": updated_monitors,
        "skipped": skipped,
    }
