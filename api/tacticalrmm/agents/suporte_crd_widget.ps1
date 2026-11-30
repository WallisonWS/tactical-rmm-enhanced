#Requires -Version 5.1
param(
    [string]$ConfigPath = ""
)

$ErrorActionPreference = "SilentlyContinue"

# Enforce STA apartment for WPF if needed
if ([System.Threading.Thread]::CurrentThread.GetApartmentState() -ne [System.Threading.ApartmentState]::STA) {
    $argList = @("-STA", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", "`"$PSCommandPath`"")
    if ($ConfigPath) { $argList += @("-ConfigPath", "`"$ConfigPath`"") }
    Start-Process -FilePath "powershell.exe" -WindowStyle Hidden -ArgumentList $argList
    exit 0
}

Add-Type -AssemblyName PresentationFramework
Add-Type -AssemblyName PresentationCore
Add-Type -AssemblyName WindowsBase
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

# Enable TLS 1.2 for HTTPS polling on older Windows builds
try {
    [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor [System.Net.SecurityProtocolType]::Tls12
} catch {}

# Win32 helper for volume mute key & window capture
if (-not ([System.Management.Automation.PSTypeName]'SuporteCrdNative').Type) {
    Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class SuporteCrdNative {
    [DllImport("user32.dll")]
    public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
    public const byte VK_VOLUME_MUTE = 0xAD;
    public const uint KEYEVENTF_EXTENDEDKEY = 0x0001;
    public const uint KEYEVENTF_KEYUP = 0x0002;
    public static void ToggleMute() {
        keybd_event(VK_VOLUME_MUTE, 0, KEYEVENTF_EXTENDEDKEY, UIntPtr.Zero);
        keybd_event(VK_VOLUME_MUTE, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, UIntPtr.Zero);
    }
}
"@
}

$baseDir = Join-Path $env:LOCALAPPDATA "SuporteCRD"
if (-not (Test-Path $baseDir)) { New-Item -ItemType Directory -Path $baseDir -Force | Out-Null }

if (-not $ConfigPath) {
    $ConfigPath = Join-Path $baseDir "session.json"
}

$pidFile = Join-Path $baseDir "widget.pid"
# Close any existing Suporte CRD widget cleanly to avoid duplicates
if (Test-Path $pidFile) {
    try {
        $oldPidText = (Get-Content -Path $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
        if ($oldPidText -match '^\d+$') {
            $oldPid = [int]$oldPidText
            if ($oldPid -ne $PID) {
                $oldProc = Get-Process -Id $oldPid -ErrorAction SilentlyContinue
                if ($oldProc -and $oldProc.ProcessName -match 'powershell|pwsh') {
                    Stop-Process -Id $oldPid -Force -ErrorAction SilentlyContinue
                }
            }
        }
    } catch {}
}
Set-Content -Path $pidFile -Value "$PID" -Encoding ASCII -Force

# Load session configuration
$cfg = [PSCustomObject]@{
    brand_name       = "Suporte CRD"
    org_name         = "TI CRD MEDICINA DIAGNÓSTICA"
    technician       = "Equipe de TI"
    hostname         = $env:COMPUTERNAME
    site_name        = "CRD"
    client_name      = "CRD"
    session_id       = ""
    token            = ""
    api_base_url     = ""
    launch_mode      = "auto"
    poll_interval_ms = 1500
}

if (Test-Path $ConfigPath) {
    try {
        $rawCfg = [System.IO.File]::ReadAllText($ConfigPath, [System.Text.Encoding]::UTF8)
        $parsed = $rawCfg | ConvertFrom-Json
        if ($parsed.brand_name)       { $cfg.brand_name       = [string]$parsed.brand_name }
        if ($parsed.org_name)         { $cfg.org_name         = [string]$parsed.org_name }
        if ($parsed.technician)       { $cfg.technician       = [string]$parsed.technician }
        if ($parsed.hostname)         { $cfg.hostname         = [string]$parsed.hostname }
        if ($parsed.site_name)        { $cfg.site_name        = [string]$parsed.site_name }
        if ($parsed.client_name)      { $cfg.client_name      = [string]$parsed.client_name }
        if ($parsed.session_id)       { $cfg.session_id       = [string]$parsed.session_id }
        if ($parsed.token)            { $cfg.token            = [string]$parsed.token }
        if ($parsed.api_base_url)     { $cfg.api_base_url     = ([string]$parsed.api_base_url).TrimEnd('/') }
        if ($parsed.launch_mode)      { $cfg.launch_mode      = [string]$parsed.launch_mode }
        if ($parsed.poll_interval_ms) { $cfg.poll_interval_ms = [int]$parsed.poll_interval_ms }
    } catch {}
}

$supportFolder = Join-Path ([Environment]::GetFolderPath("Desktop")) "Suporte CRD"
$capturesFolder = Join-Path $supportFolder "Capturas"

function Get-LocalIPv4Summary {
    try {
        $ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
            Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
            Select-Object -ExpandProperty IPAddress
        if ($ips) { return ($ips -join ", ") }
    } catch {}
    return "N/D"
}

function Copy-PcSupportSummary {
    $ipStr = Get-LocalIPv4Summary
    $info = "Computador: $($cfg.hostname)`r`nUnidade: $($cfg.client_name) / $($cfg.site_name)`r`nUsuário Windows: $env:USERNAME`r`nIP Local: $ipStr`r`nTécnico Conectado: $($cfg.technician) ($($cfg.org_name))"
    try { [System.Windows.Clipboard]::SetText($info) } catch {}
}

# Build WPF XAML matching TeamViewer's corner panel layout in exact CRD Slate-Green / Mint palette:
# #283F3B (Deep Slate), #3C504D (Slate), #556F44 (Olive), #659B5E (Leaf), #95BF74 (Sage), #99DDC8 (Mint), #FFFFFF, #F2F2F2, #090C0B
[xml]$xaml = @"
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="Suporte CRD"
        WindowStyle="None"
        AllowsTransparency="True"
        Background="Transparent"
        Topmost="True"
        ShowInTaskbar="False"
        ResizeMode="NoResize"
        SizeToContent="WidthAndHeight"
        SnapsToDevicePixels="True"
        UseLayoutRounding="True">
  <Window.Resources>
    <Style x:Key="ToolbarIconBtn" TargetType="Button">
      <Setter Property="Background" Value="Transparent"/>
      <Setter Property="BorderThickness" Value="0"/>
      <Setter Property="Width" Value="38"/>
      <Setter Property="Height" Value="32"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="bd" Background="{TemplateBinding Background}" CornerRadius="6" Padding="4">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="bd" Property="Background" Value="#3C504D"/>
              </Trigger>
              <Trigger Property="IsPressed" Value="True">
                <Setter TargetName="bd" Property="Background" Value="#556F44"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <Style x:Key="MiniLightBtn" TargetType="Button">
      <Setter Property="Background" Value="Transparent"/>
      <Setter Property="BorderThickness" Value="0"/>
      <Setter Property="Width" Value="24"/>
      <Setter Property="Height" Value="24"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="bd" Background="{TemplateBinding Background}" CornerRadius="4">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="bd" Property="Background" Value="#E6F4EE"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <Style x:Key="CloseBtn" TargetType="Button">
      <Setter Property="Background" Value="Transparent"/>
      <Setter Property="BorderThickness" Value="0"/>
      <Setter Property="Width" Value="26"/>
      <Setter Property="Height" Value="26"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="bd" Background="{TemplateBinding Background}" CornerRadius="5">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="bd" Property="Background" Value="#3C504D"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
  </Window.Resources>

  <Grid Margin="6">
    <!-- EXPANDED FLOATING PANEL (TeamViewer-faithful layout in CRD palette) -->
    <Border x:Name="ExpandedPanel"
            Width="288"
            Background="#FFFFFF"
            BorderBrush="#3C504D"
            BorderThickness="1"
            CornerRadius="8">
      <Border.Effect>
        <DropShadowEffect Color="#090C0B" BlurRadius="14" ShadowDepth="3" Opacity="0.32"/>
      </Border.Effect>
      <StackPanel>
        <!-- TOP BRAND HEADER (#283F3B Deep Slate) -->
        <Border x:Name="HeaderDragBar"
                Background="#283F3B"
                CornerRadius="7,7,0,0"
                Padding="12,10,8,6"
                Cursor="SizeAll">
          <Grid>
            <Grid.ColumnDefinitions>
              <ColumnDefinition Width="Auto"/>
              <ColumnDefinition Width="*"/>
              <ColumnDefinition Width="Auto"/>
            </Grid.ColumnDefinitions>
            <!-- Bidirectional Logo Emblem (CRD Mint #99DDC8) -->
            <Border Grid.Column="0"
                    Width="26" Height="26"
                    CornerRadius="6"
                    Background="#203330"
                    BorderBrush="#99DDC8"
                    BorderThickness="1.6"
                    VerticalAlignment="Center"
                    Margin="0,0,9,0">
              <Path Data="M4,9 L8,5.5 L8,7.6 L14,7.6 L14,5.5 L18,9 L14,12.5 L14,10.4 L8,10.4 L8,12.5 Z"
                    Fill="#99DDC8"
                    Stretch="Uniform"
                    Margin="3"/>
            </Border>
            <StackPanel Grid.Column="1" VerticalAlignment="Center">
              <TextBlock x:Name="BrandTitleText"
                         Text="Suporte CRD"
                         Foreground="#FFFFFF"
                         FontFamily="Segoe UI"
                         FontSize="17"
                         FontWeight="Bold"
                         LineHeight="19"/>
            </StackPanel>
            <Button x:Name="BtnClose" Grid.Column="2" Style="{StaticResource CloseBtn}" ToolTip="Encerrar e desconectar acesso remoto Suporte CRD">
              <Path Data="M3,3 L13,13 M13,3 L3,13" Stroke="#99DDC8" StrokeThickness="1.8" StrokeStartLineCap="Round" StrokeEndLineCap="Round" Width="12" Height="12" Stretch="Uniform"/>
            </Button>
          </Grid>
        </Border>

        <!-- 6 ACTION SHORTCUTS ROW (#283F3B) -->
        <Border Background="#283F3B" Padding="8,4,8,8">
          <UniformGrid Columns="6" Rows="1">
            <!-- 1. Captura de Tela / Gravação -->
            <Button x:Name="BtnCapture" Style="{StaticResource ToolbarIconBtn}" ToolTip="Capturar tela (salva e copia p/ área de transferência)">
              <Path Data="M2,5 C2,3.9 2.9,3 4,3 L13,3 C14.1,3 15,3.9 15,5 L15,7.2 L19.5,4.2 C20.2,3.7 21,4.2 21,5 L21,13 C21,13.8 20.2,14.3 19.5,13.8 L15,10.8 L15,13 C15,14.1 14.1,15 13,15 L4,15 C2.9,15 2,14.1 2,13 Z"
                    Fill="#99DDC8" Width="18" Height="13" Stretch="Uniform"/>
            </Button>

            <!-- 2. Áudio / Mudo -->
            <Button x:Name="BtnAudio" Style="{StaticResource ToolbarIconBtn}" ToolTip="Áudio (Mudo rápido / Mixer de som)">
              <Path Data="M12,3 C7.03,3 3,7.03 3,12 L3,17 C3,18.66 4.34,20 6,20 L8,20 L8,13 L5,13 L5,12 C5,8.13 8.13,5 12,5 C15.87,5 19,8.13 19,12 L19,13 L16,13 L16,20 L18,20 C19.66,20 21,18.66 21,17 L21,12 C21,7.03 16.97,3 12,3 Z"
                    Fill="#99DDC8" Width="17" Height="16" Stretch="Uniform"/>
            </Button>

            <!-- 3. Chat Ao Vivo com a TI -->
            <Button x:Name="BtnChat" Style="{StaticResource ToolbarIconBtn}" ToolTip="Chat ao vivo com a equipe de TI">
              <Grid Width="20" Height="18">
                <Path Data="M2,4 C2,2.9 2.9,2 4,2 L14,2 C15.1,2 16,2.9 16,4 L16,10 C16,11.1 15.1,12 14,12 L7,12 L3,15.5 L3,12 L4,12 C2.9,12 2,11.1 2,10 Z M17.5,6 L18,6 C19.1,6 20,6.9 20,8 L20,13 C20,14.1 19.1,15 18,15 L17,15 L17,18 L13.5,15 L9,15 L9,13.5 L14.5,13.5 C16.2,13.5 17.5,12.2 17.5,10.5 Z"
                      Fill="#99DDC8" Width="18" Height="16" Stretch="Uniform"/>
                <Ellipse x:Name="ChatUnreadDot" Width="8" Height="8" Fill="#95BF74" Stroke="#283F3B" StrokeThickness="1.2"
                         HorizontalAlignment="Right" VerticalAlignment="Top" Visibility="Collapsed"/>
              </Grid>
            </Button>

            <!-- 4. Pasta / Transferência de Arquivos -->
            <Button x:Name="BtnFiles" Style="{StaticResource ToolbarIconBtn}" ToolTip="Abrir pasta 'Suporte CRD' para troca de arquivos">
              <Path Data="M14,2 L6,2 C4.9,2 4,2.9 4,4 L4,16 C4,17.1 4.9,18 6,18 L16,18 C17.1,18 18,17.1 18,16 L18,6 Z M13,3.5 L16.5,7 L13,7 Z M7,10 L15,10 L15,11.5 L7,11.5 Z M7,13 L13,13 L13,14.5 L7,14.5 Z"
                    Fill="#99DDC8" Width="15" Height="16" Stretch="Uniform"/>
            </Button>

            <!-- 5. Anotar na Tela & Ferramentas TI -->
            <Button x:Name="BtnTools" Style="{StaticResource ToolbarIconBtn}" ToolTip="Anotar na tela e ferramentas rápidas de suporte">
              <Path Data="M7,14 C5.34,14 4,15.34 4,17 C4,18.31 2.84,19 2,19 C2.92,20.22 4.49,21 6,21 C8.21,21 10,19.21 10,17 C10,15.34 8.66,14 7,14 Z M20.71,4.63 L19.37,3.29 C18.98,2.9 18.35,2.9 17.96,3.29 L9,12.25 L11.75,15 L20.71,6.04 C21.1,5.65 21.1,5.02 20.71,4.63 Z"
                    Fill="#99DDC8" Width="17" Height="16" Stretch="Uniform"/>
            </Button>

            <!-- 6. Recolher / Minimizar para lateral -->
            <Button x:Name="BtnCollapse" Style="{StaticResource ToolbarIconBtn}" ToolTip="Recolher para a borda da tela">
              <Path Data="M11,4 L5,10 L11,16 M17,4 L11,10 L17,16"
                    Stroke="#99DDC8" StrokeThickness="2.1" StrokeStartLineCap="Round" StrokeEndLineCap="Round" StrokeLineJoin="Round"
                    Width="15" Height="13" Stretch="Uniform"/>
            </Button>
          </UniformGrid>
        </Border>

        <!-- ACCENT STRIP (#659B5E Leaf Green with subtle #99DDC8 top highlight) -->
        <Border Background="#99DDC8" Height="2"/>
        <Border Background="#659B5E" Height="10"/>

        <!-- COLLAPSIBLE INTEGRATED CHAT PANEL -->
        <Border x:Name="ChatPanel" Background="#F2F2F2" BorderBrush="#DCE3E0" BorderThickness="0,0,0,1" Visibility="Collapsed">
          <StackPanel Margin="10,8,10,8">
            <Grid Margin="0,0,0,6">
              <TextBlock Text="Chat ao vivo — Suporte CRD" Foreground="#283F3B" FontFamily="Segoe UI" FontSize="10.5" FontWeight="Bold" VerticalAlignment="Center"/>
              <Button x:Name="BtnCloseChat" HorizontalAlignment="Right" Style="{StaticResource MiniLightBtn}" ToolTip="Recolher chat">
                <Path Data="M3,3 L11,11 M11,3 L3,11" Stroke="#3C504D" StrokeThickness="1.6" Width="9" Height="9" Stretch="Uniform"/>
              </Button>
            </Grid>
            <Border Background="#FFFFFF" BorderBrush="#DCE3E0" BorderThickness="1" CornerRadius="6" Height="126">
              <ScrollViewer x:Name="ChatScroll" VerticalScrollBarVisibility="Auto" Padding="6">
                <StackPanel x:Name="ChatMessagesStack"/>
              </ScrollViewer>
            </Border>
            <Grid Margin="0,6,0,0">
              <Grid.ColumnDefinitions>
                <ColumnDefinition Width="*"/>
                <ColumnDefinition Width="Auto"/>
              </Grid.ColumnDefinitions>
              <TextBox x:Name="ChatInput"
                       Grid.Column="0"
                       Height="28"
                       Padding="7,4,7,4"
                       FontFamily="Segoe UI"
                       FontSize="11"
                       Foreground="#090C0B"
                       Background="#FFFFFF"
                       BorderBrush="#99DDC8"
                       BorderThickness="1"
                       VerticalContentAlignment="Center"/>
              <Button x:Name="BtnSendChat"
                      Grid.Column="1"
                      Margin="6,0,0,0"
                      Padding="10,0,10,0"
                      Height="28"
                      Background="#283F3B"
                      Foreground="#FFFFFF"
                      FontFamily="Segoe UI"
                      FontSize="10.5"
                      FontWeight="SemiBold"
                      BorderThickness="0"
                      Cursor="Hand"
                      Content="Enviar"/>
            </Grid>
          </StackPanel>
        </Border>

        <!-- WHITE SESSION LIST HEADER (Lista de sessões + Gear) -->
        <Border Background="#FFFFFF" Padding="10,7,8,5">
          <Grid>
            <Grid.ColumnDefinitions>
              <ColumnDefinition Width="*"/>
              <ColumnDefinition Width="Auto"/>
            </Grid.ColumnDefinitions>
            <Button x:Name="BtnToggleSessions" Grid.Column="0" Background="Transparent" BorderThickness="0" HorizontalAlignment="Left" Cursor="Hand" Padding="0">
              <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
                <TextBlock x:Name="SessionArrow" Text="▾" Foreground="#3C504D" FontSize="12" Margin="0,0,5,0" VerticalAlignment="Center"/>
                <TextBlock Text="Lista de sessões" Foreground="#090C0B" FontFamily="Segoe UI" FontSize="12" FontWeight="SemiBold" VerticalAlignment="Center"/>
              </StackPanel>
            </Button>
            <Button x:Name="BtnSettings" Grid.Column="1" Style="{StaticResource MiniLightBtn}" ToolTip="Menu de suporte e atalhos rápidos">
              <Path Data="M19.14,12.94 C19.18,12.64 19.2,12.33 19.2,12 C19.2,11.68 19.18,11.36 19.13,11.06 L21.16,9.48 C21.34,9.34 21.39,9.07 21.28,8.87 L19.36,5.55 C19.24,5.33 18.99,5.26 18.77,5.33 L16.38,6.29 C15.88,5.91 15.35,5.59 14.76,5.35 L14.4,2.81 C14.36,2.57 14.16,2.4 13.92,2.4 L10.08,2.4 C9.84,2.4 9.65,2.57 9.61,2.81 L9.25,5.35 C8.66,5.59 8.12,5.92 7.63,6.29 L5.24,5.33 C5.02,5.25 4.77,5.33 4.65,5.55 L2.74,8.87 C2.62,9.08 2.66,9.34 2.86,9.48 L4.89,11.06 C4.84,11.36 4.8,11.69 4.8,12 C4.8,12.31 4.82,12.64 4.87,12.94 L2.84,14.52 C2.66,14.66 2.61,14.93 2.72,15.13 L4.64,18.45 C4.76,18.67 5.01,18.74 5.23,18.67 L7.62,17.71 C8.12,18.09 8.65,18.41 9.24,18.65 L9.6,21.19 C9.65,21.43 9.84,21.6 10.08,21.6 L13.92,21.6 C14.16,21.6 14.36,21.43 14.39,21.19 L14.75,18.65 C15.34,18.41 15.88,18.09 16.37,17.71 L18.76,18.67 C18.98,18.75 19.23,18.67 19.35,18.45 L21.27,15.13 C21.39,14.91 21.34,14.66 21.15,14.52 Z M12,15.6 C10.02,15.6 8.4,13.98 8.4,12 C8.4,10.02 10.02,8.4 12,8.4 C13.98,8.4 15.6,10.02 15.6,12 C15.6,13.98 13.98,15.6 12,15.6 Z"
                    Fill="#3C504D" Width="14" Height="14" Stretch="Uniform"/>
            </Button>
          </Grid>
        </Border>

        <!-- ACTIVE SESSION ITEM -->
        <Border x:Name="SessionListContainer" Background="#FFFFFF" CornerRadius="0,0,7,7" Padding="8,2,8,9">
          <Border Background="#F2F2F2" CornerRadius="6" Padding="8,7,6,7">
            <Grid>
              <Grid.ColumnDefinitions>
                <ColumnDefinition Width="Auto"/>
                <ColumnDefinition Width="*"/>
                <ColumnDefinition Width="Auto"/>
                <ColumnDefinition Width="Auto"/>
              </Grid.ColumnDefinitions>

              <!-- User Avatar + Live Green Dot -->
              <Grid Grid.Column="0" Width="26" Height="26" Margin="0,0,8,0" VerticalAlignment="Center">
                <Border CornerRadius="5" Background="#DCE3E0">
                  <Path Data="M12,12 C14.21,12 16,10.21 16,8 C16,5.79 14.21,4 12,4 C9.79,4 8,5.79 8,8 C8,10.21 9.79,12 12,12 Z M12,14 C9.33,14 4,15.34 4,18 L4,20 L20,20 L20,18 C20,15.34 14.67,14 12,14 Z"
                        Fill="#3C504D" Margin="4" Stretch="Uniform"/>
                </Border>
                <Ellipse Width="8" Height="8" Fill="#659B5E" Stroke="#FFFFFF" StrokeThickness="1.3"
                         HorizontalAlignment="Right" VerticalAlignment="Bottom"/>
              </Grid>

              <!-- Technician / Org Name & Live Timer -->
              <StackPanel Grid.Column="1" VerticalAlignment="Center">
                <TextBlock x:Name="OrgNameText"
                           Text="TI CRD MEDICINA DIAGNÓSTICA"
                           Foreground="#090C0B"
                           FontFamily="Segoe UI"
                           FontSize="10.5"
                           FontWeight="Bold"
                           TextTrimming="CharacterEllipsis"/>
                <TextBlock x:Name="TechTimerText"
                           Text="wallison • 00:00:00"
                           Foreground="#3C504D"
                           FontFamily="Segoe UI"
                           FontSize="9.5"
                           Margin="0,1,0,0"/>
              </StackPanel>

              <!-- Active Control Pointer Icon (TeamViewer cursor icon in Leaf Green) -->
              <Button x:Name="BtnPointerInfo" Grid.Column="2" Style="{StaticResource MiniLightBtn}" Margin="4,0,2,0" ToolTip="Controle Remoto Ativo — clique p/ ver dados">
                <Path Data="M4,2 L4,18 L8.5,14 L11.5,20 L14,18.8 L11,12.8 L16.5,12.8 Z"
                      Fill="#659B5E" Width="12" Height="14" Stretch="Uniform"/>
              </Button>

              <!-- Copy Session / PC Info Clipboard Icon -->
              <Button x:Name="BtnCopyInfo" Grid.Column="3" Style="{StaticResource MiniLightBtn}" ToolTip="Copiar dados do PC e sessão (Hostname, IP, Usuário)">
                <Path Data="M16,2 L13.8,2 C13.4,0.8 12.3,0 11,0 C9.7,0 8.6,0.8 8.2,2 L6,2 C4.9,2 4,2.9 4,4 L4,18 C4,19.1 4.9,20 6,20 L16,20 C17.1,20 18,19.1 18,18 L18,4 C18,2.9 17.1,2 16,2 Z M11,2 C11.55,2 12,2.45 12,3 C12,3.55 11.55,4 11,4 C10.45,4 10,3.55 10,3 C10,2.45 10.45,2 11,2 Z M16,18 L6,18 L6,4 L8,4 L8,6 L14,6 L14,4 L16,4 Z"
                      Fill="#3C504D" Width="12" Height="14" Stretch="Uniform"/>
              </Button>
            </Grid>
          </Border>
        </Border>

        <!-- TOAST FEEDBACK BAR (auto-hides) -->
        <Border x:Name="ToastBar" Background="#ECF7F3" CornerRadius="0,0,7,7" Padding="10,5,10,6" Visibility="Collapsed">
          <TextBlock x:Name="ToastText" Text="" Foreground="#283F3B" FontFamily="Segoe UI" FontSize="10" FontWeight="SemiBold" TextWrapping="Wrap"/>
        </Border>
      </StackPanel>
    </Border>

    <!-- COLLAPSED DOCKED EDGE TAB (when user clicks «) -->
    <Border x:Name="CollapsedTab"
            Width="34"
            Height="132"
            Background="#283F3B"
            BorderBrush="#99DDC8"
            BorderThickness="1.2,1.2,0,1.2"
            CornerRadius="8,0,0,8"
            Cursor="Hand"
            Visibility="Collapsed"
            ToolTip="Clique para expandir o painel Suporte CRD">
      <Border.Effect>
        <DropShadowEffect Color="#090C0B" BlurRadius="10" ShadowDepth="2" Opacity="0.3"/>
      </Border.Effect>
      <StackPanel VerticalAlignment="Center" HorizontalAlignment="Center">
        <Ellipse Width="8" Height="8" Fill="#95BF74" Margin="0,0,0,6" HorizontalAlignment="Center"/>
        <Path Data="M5,4 L11,10 L5,16 M11,4 L17,10 L11,16"
              Stroke="#99DDC8" StrokeThickness="2" StrokeStartLineCap="Round" StrokeEndLineCap="Round" StrokeLineJoin="Round"
              Width="13" Height="12" Stretch="Uniform" Margin="0,0,0,8"/>
        <TextBlock Text="Suporte CRD" Foreground="#FFFFFF" FontFamily="Segoe UI" FontSize="10.5" FontWeight="Bold" HorizontalAlignment="Center">
          <TextBlock.LayoutTransform>
            <RotateTransform Angle="-90"/>
          </TextBlock.LayoutTransform>
        </TextBlock>
      </StackPanel>
    </Border>
  </Grid>
</Window>
"@

$reader = New-Object System.Xml.XmlNodeReader $xaml
$win = [Windows.Markup.XamlReader]::Load($reader)

# Wire controls
$ExpandedPanel       = $win.FindName("ExpandedPanel")
$CollapsedTab        = $win.FindName("CollapsedTab")
$HeaderDragBar       = $win.FindName("HeaderDragBar")
$BrandTitleText      = $win.FindName("BrandTitleText")
$OrgNameText         = $win.FindName("OrgNameText")
$TechTimerText       = $win.FindName("TechTimerText")
$BtnClose            = $win.FindName("BtnClose")
$BtnCapture          = $win.FindName("BtnCapture")
$BtnAudio            = $win.FindName("BtnAudio")
$BtnChat             = $win.FindName("BtnChat")
$ChatUnreadDot       = $win.FindName("ChatUnreadDot")
$BtnFiles            = $win.FindName("BtnFiles")
$BtnTools            = $win.FindName("BtnTools")
$BtnCollapse         = $win.FindName("BtnCollapse")
$ChatPanel           = $win.FindName("ChatPanel")
$BtnCloseChat        = $win.FindName("BtnCloseChat")
$ChatScroll          = $win.FindName("ChatScroll")
$ChatMessagesStack   = $win.FindName("ChatMessagesStack")
$ChatInput           = $win.FindName("ChatInput")
$BtnSendChat         = $win.FindName("BtnSendChat")
$BtnToggleSessions   = $win.FindName("BtnToggleSessions")
$SessionArrow        = $win.FindName("SessionArrow")
$SessionListContainer = $win.FindName("SessionListContainer")
$BtnSettings         = $win.FindName("BtnSettings")
$BtnPointerInfo      = $win.FindName("BtnPointerInfo")
$BtnCopyInfo         = $win.FindName("BtnCopyInfo")
$ToastBar            = $win.FindName("ToastBar")
$ToastText           = $win.FindName("ToastText")

$BrandTitleText.Text = $cfg.brand_name
$OrgNameText.Text    = $cfg.org_name
$TechTimerText.Text  = "$($cfg.technician) • 00:00:00"

$script:isCollapsed = $false
$script:lastMsgId = 0
$script:startTime = Get-Date
$script:sessionClosed = $false

function Position-BottomRight {
    $win.UpdateLayout()
    $wa = [System.Windows.SystemParameters]::WorkArea
    $w = if ($win.ActualWidth -gt 0) { $win.ActualWidth } else { 300 }
    $h = if ($win.ActualHeight -gt 0) { $win.ActualHeight } else { 195 }
    if ($script:isCollapsed) {
        $win.Left = $wa.Right - $w + 6
        $win.Top  = $wa.Bottom - $h - 24
    } else {
        $win.Left = $wa.Right - $w - 6
        $win.Top  = $wa.Bottom - $h - 6
    }
}

$toastTimer = New-Object System.Windows.Threading.DispatcherTimer
$toastTimer.Interval = [TimeSpan]::FromSeconds(3.5)
$toastTimer.Add_Tick({
    $ToastBar.Visibility = "Collapsed"
    $toastTimer.Stop()
    Position-BottomRight
})

function Show-Toast([string]$msg) {
    $ToastText.Text = $msg
    $ToastBar.Visibility = "Visible"
    $toastTimer.Stop()
    $toastTimer.Start()
    Position-BottomRight
}

function Add-ChatBubble([string]$sender, [string]$author, [string]$text, [string]$ts) {
    $isTech = ($sender -eq "tech")
    $outer = New-Object System.Windows.Controls.Border
    $outer.CornerRadius = [System.Windows.CornerRadius]::new(7)
    $outer.Padding = [System.Windows.Thickness]::new(8, 5, 8, 5)
    $outer.Margin = if ($isTech) { [System.Windows.Thickness]::new(0, 2, 24, 4) } else { [System.Windows.Thickness]::new(24, 2, 0, 4) }
    $outer.HorizontalAlignment = if ($isTech) { "Left" } else { "Right" }
    $brushConv = New-Object System.Windows.Media.BrushConverter
    $outer.Background = $brushConv.ConvertFromString($(if ($isTech) { "#283F3B" } else { "#99DDC8" }))

    $sp = New-Object System.Windows.Controls.StackPanel
    $hdr = New-Object System.Windows.Controls.TextBlock
    $hdr.Text = "$author • $ts"
    $hdr.FontFamily = New-Object System.Windows.Media.FontFamily("Segoe UI")
    $hdr.FontSize = 8.5
    $hdr.FontWeight = "SemiBold"
    $hdr.Foreground = $brushConv.ConvertFromString($(if ($isTech) { "#99DDC8" } else { "#283F3B" }))
    $sp.Children.Add($hdr) | Out-Null

    $body = New-Object System.Windows.Controls.TextBlock
    $body.Text = $text
    $body.FontFamily = New-Object System.Windows.Media.FontFamily("Segoe UI")
    $body.FontSize = 10.5
    $body.TextWrapping = "Wrap"
    $body.Foreground = $brushConv.ConvertFromString($(if ($isTech) { "#FFFFFF" } else { "#090C0B" }))
    $sp.Children.Add($body) | Out-Null

    $outer.Child = $sp
    $ChatMessagesStack.Children.Add($outer) | Out-Null
    $ChatScroll.ScrollToEnd()
}

# Initial welcome line in chat
Add-ChatBubble "tech" $cfg.brand_name "Sessão remota iniciada por $($cfg.technician). Use este chat se precisar falar com a TI." (Get-Date -Format "HH:mm")

function Notify-BackendClosed {
    if ($script:sessionClosed) { return }
    $script:sessionClosed = $true
    if ($cfg.api_base_url -and $cfg.session_id -and $cfg.token) {
        try {
            $url = "$($cfg.api_base_url)/agents/support-overlay/client/$($cfg.session_id)/"
            $body = (@{ token = $cfg.token; action = "disconnect_session" } | ConvertTo-Json -Compress)
            Invoke-RestMethod -Uri $url -Method Post -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) -TimeoutSec 3 | Out-Null
        } catch {}
    }
}

function Notify-BackendAutoDisconnected {
    if ($script:sessionClosed) { return }
    $script:sessionClosed = $true
    if ($cfg.api_base_url -and $cfg.session_id -and $cfg.token) {
        try {
            $url = "$($cfg.api_base_url)/agents/support-overlay/client/$($cfg.session_id)/"
            $body = (@{ token = $cfg.token; action = "close_by_disconnect" } | ConvertTo-Json -Compress)
            Invoke-RestMethod -Uri $url -Method Post -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) -TimeoutSec 3 | Out-Null
        } catch {}
    }
}

function Test-LocalMeshKvmActive {
    try {
        $meshProcs = @(Get-Process -Name "MeshAgent*" -ErrorAction SilentlyContinue)
        if ($meshProcs.Count -gt 1) { return $true }
        foreach ($mp in $meshProcs) {
            if ($mp.SessionId -gt 0) { return $true }
        }
    } catch {}
    return $false
}

$script:sawLocalKvm = Test-LocalMeshKvmActive
$script:noLocalKvmStreak = 0

function Send-UserChatMessage {
    $txt = $ChatInput.Text.Trim()
    if (-not $txt) { return }
    $ChatInput.Text = ""
    $nowStr = Get-Date -Format "HH:mm"
    if ($cfg.api_base_url -and $cfg.session_id -and $cfg.token) {
        try {
            $url = "$($cfg.api_base_url)/agents/support-overlay/client/$($cfg.session_id)/"
            $payload = (@{ token = $cfg.token; action = "send_message"; text = $txt; author = $env:USERNAME } | ConvertTo-Json -Compress)
            $res = Invoke-RestMethod -Uri $url -Method Post -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($payload)) -TimeoutSec 5
            if ($res -and $res.message -and $res.message.id) {
                $script:lastMsgId = [Math]::Max($script:lastMsgId, [int]$res.message.id)
            }
            Add-ChatBubble "user" $env:USERNAME $txt $nowStr
        } catch {
            Add-ChatBubble "user" $env:USERNAME $txt $nowStr
            Show-Toast "Mensagem exibida localmente (sem retorno da API)."
        }
    } else {
        Add-ChatBubble "user" $env:USERNAME $txt $nowStr
    }
}

# Screen annotation whiteboard overlay (Brush / Whiteboard shortcut)
function Open-ScreenAnnotationOverlay {
    $annWin = New-Object System.Windows.Window
    $annWin.Title = "Suporte CRD — Anotação na Tela"
    $annWin.WindowStyle = "None"
    $annWin.AllowsTransparency = $true
    $annWin.Topmost = $true
    $annWin.WindowState = "Maximized"
    $brushConv = New-Object System.Windows.Media.BrushConverter
    $annWin.Background = $brushConv.ConvertFromString("#08090C0B")
    $annWin.Cursor = [System.Windows.Input.Cursors]::Cross

    $root = New-Object System.Windows.Controls.Grid
    $inkCanvas = New-Object System.Windows.Controls.InkCanvas
    $inkCanvas.Background = [System.Windows.Media.Brushes]::Transparent
    $da = New-Object System.Windows.Ink.DrawingAttributes
    $da.Color = [System.Windows.Media.Color]::FromRgb(101, 155, 94) # #659B5E Leaf Green
    $da.Width = 4.5
    $da.Height = 4.5
    $da.FitToCurve = $true
    $inkCanvas.DefaultDrawingAttributes = $da
    $root.Children.Add($inkCanvas) | Out-Null

    # Mini floating toolbar at top center
    $bar = New-Object System.Windows.Controls.Border
    $bar.Background = $brushConv.ConvertFromString("#283F3B")
    $bar.BorderBrush = $brushConv.ConvertFromString("#99DDC8")
    $bar.BorderThickness = [System.Windows.Thickness]::new(1)
    $bar.CornerRadius = [System.Windows.CornerRadius]::new(8)
    $bar.Padding = [System.Windows.Thickness]::new(10, 6, 10, 6)
    $bar.HorizontalAlignment = "Center"
    $bar.VerticalAlignment = "Top"
    $bar.Margin = [System.Windows.Thickness]::new(0, 14, 0, 0)

    $sp = New-Object System.Windows.Controls.StackPanel
    $sp.Orientation = "Horizontal"

    $lbl = New-Object System.Windows.Controls.TextBlock
    $lbl.Text = "Anotação Suporte CRD   "
    $lbl.Foreground = [System.Windows.Media.Brushes]::White
    $lbl.FontWeight = "Bold"
    $lbl.VerticalAlignment = "Center"
    $sp.Children.Add($lbl) | Out-Null

    $btnGreen = New-Object System.Windows.Controls.Button
    $btnGreen.Content = "Verde"
    $btnGreen.Background = $brushConv.ConvertFromString("#99DDC8")
    $btnGreen.Foreground = $brushConv.ConvertFromString("#090C0B")
    $btnGreen.Padding = [System.Windows.Thickness]::new(8, 3, 8, 3)
    $btnGreen.Margin = [System.Windows.Thickness]::new(4, 0, 4, 0)
    $btnGreen.Add_Click({ $inkCanvas.DefaultDrawingAttributes.Color = [System.Windows.Media.Color]::FromRgb(101, 155, 94) })
    $sp.Children.Add($btnGreen) | Out-Null

    $btnRed = New-Object System.Windows.Controls.Button
    $btnRed.Content = "Vermelho"
    $btnRed.Background = $brushConv.ConvertFromString("#DC2626")
    $btnRed.Foreground = [System.Windows.Media.Brushes]::White
    $btnRed.Padding = [System.Windows.Thickness]::new(8, 3, 8, 3)
    $btnRed.Margin = [System.Windows.Thickness]::new(4, 0, 4, 0)
    $btnRed.Add_Click({ $inkCanvas.DefaultDrawingAttributes.Color = [System.Windows.Media.Color]::FromRgb(220, 38, 38) })
    $sp.Children.Add($btnRed) | Out-Null

    $btnClear = New-Object System.Windows.Controls.Button
    $btnClear.Content = "Limpar (C)"
    $btnClear.Background = $brushConv.ConvertFromString("#3C504D")
    $btnClear.Foreground = [System.Windows.Media.Brushes]::White
    $btnClear.Padding = [System.Windows.Thickness]::new(8, 3, 8, 3)
    $btnClear.Margin = [System.Windows.Thickness]::new(4, 0, 4, 0)
    $btnClear.Add_Click({ $inkCanvas.Strokes.Clear() })
    $sp.Children.Add($btnClear) | Out-Null

    $btnExit = New-Object System.Windows.Controls.Button
    $btnExit.Content = "Sair (ESC)"
    $btnExit.Background = $brushConv.ConvertFromString("#659B5E")
    $btnExit.Foreground = [System.Windows.Media.Brushes]::White
    $btnExit.FontWeight = "Bold"
    $btnExit.Padding = [System.Windows.Thickness]::new(10, 3, 10, 3)
    $btnExit.Margin = [System.Windows.Thickness]::new(6, 0, 0, 0)
    $btnExit.Add_Click({ $annWin.Close() })
    $sp.Children.Add($btnExit) | Out-Null

    $bar.Child = $sp
    $root.Children.Add($bar) | Out-Null
    $annWin.Content = $root
    $annWin.Add_KeyDown({
        if ($_.Key -eq [System.Windows.Input.Key]::Escape) { $annWin.Close() }
        elseif ($_.Key -eq [System.Windows.Input.Key]::C) { $inkCanvas.Strokes.Clear() }
    })
    $annWin.Show()
}

# Build context menus for Audio & Tools/Settings
function New-MenuEntry([string]$header, [scriptblock]$action) {
    $mi = New-Object System.Windows.Controls.MenuItem
    $mi.Header = $header
    $mi.Add_Click($action)
    return $mi
}

$audioMenu = New-Object System.Windows.Controls.ContextMenu
$audioMenu.Items.Add((New-MenuEntry "Alternar Mudo / Som do Computador" { [SuporteCrdNative]::ToggleMute(); Show-Toast "Áudio alternado (mudo/som)." })) | Out-Null
$audioMenu.Items.Add((New-MenuEntry "Abrir Mixer de Volume" { Start-Process "sndvol.exe"; Show-Toast "Mixer de volume aberto." })) | Out-Null
$audioMenu.Items.Add((New-MenuEntry "Configurações de Som e Microfone" { Start-Process "ms-settings:sound"; Show-Toast "Configurações de som abertas." })) | Out-Null

$toolsMenu = New-Object System.Windows.Controls.ContextMenu
$toolsMenu.Items.Add((New-MenuEntry "Anotar / Destacar na Tela (Quadro)" { Open-ScreenAnnotationOverlay })) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Copiar Dados do PC (Nome, IP, Usuário)" { Copy-PcSupportSummary; Show-Toast "Dados do PC copiados para a área de transferência!" })) | Out-Null
$toolsMenu.Items.Add((New-Object System.Windows.Controls.Separator)) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Abrir Gerenciador de Tarefas" { Start-Process "taskmgr.exe" })) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Impressoras e Scanners" { Start-Process "ms-settings:printers" })) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Conexões de Rede" { Start-Process "ncpa.cpl" })) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Limpar Arquivos Temporários do Usuário" {
    try {
        Get-ChildItem -Path $env:TEMP -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        Show-Toast "Arquivos temporários limpos com sucesso!"
    } catch { Show-Toast "Limpeza parcial concluída." }
})) | Out-Null
$toolsMenu.Items.Add((New-Object System.Windows.Controls.Separator)) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Desconectar e Fechar Suporte CRD" { Notify-BackendClosed; $win.Close() })) | Out-Null

# Event Handlers
$HeaderDragBar.Add_MouseLeftButtonDown({
    try { $win.DragMove() } catch {}
})

$BtnClose.Add_Click({
    Notify-BackendClosed
    $win.Close()
})

$BtnCapture.Add_Click({
    try {
        if (-not (Test-Path $capturesFolder)) { New-Item -ItemType Directory -Path $capturesFolder -Force | Out-Null }
        $win.Opacity = 0
        Start-Sleep -Milliseconds 140
        $bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
        $bmp = New-Object System.Drawing.Bitmap($bounds.Width, $bounds.Height)
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
        $fileName = "Captura_$(Get-Date -Format 'yyyyMMdd_HHmmss').png"
        $fullPath = Join-Path $capturesFolder $fileName
        $bmp.Save($fullPath, [System.Drawing.Imaging.ImageFormat]::Png)
        try { [System.Windows.Forms.Clipboard]::SetImage($bmp) } catch {}
        $g.Dispose()
        $bmp.Dispose()
        $win.Opacity = 1
        Show-Toast "Captura salva em 'Suporte CRD\Capturas' e copiada!"
    } catch {
        $win.Opacity = 1
        Show-Toast "Não foi possível capturar a tela."
    }
})

$BtnAudio.Add_Click({
    $audioMenu.PlacementTarget = $BtnAudio
    $audioMenu.IsOpen = $true
})

$BtnChat.Add_Click({
    if ($ChatPanel.Visibility -eq "Visible") {
        $ChatPanel.Visibility = "Collapsed"
    } else {
        $ChatPanel.Visibility = "Visible"
        $ChatUnreadDot.Visibility = "Collapsed"
        $ChatInput.Focus() | Out-Null
    }
    Position-BottomRight
})

$BtnCloseChat.Add_Click({
    $ChatPanel.Visibility = "Collapsed"
    Position-BottomRight
})

$BtnSendChat.Add_Click({ Send-UserChatMessage })
$ChatInput.Add_KeyDown({
    if ($_.Key -eq [System.Windows.Input.Key]::Enter) {
        Send-UserChatMessage
        $_.Handled = $true
    }
})

$BtnFiles.Add_Click({
    try {
        if (-not (Test-Path $supportFolder)) { New-Item -ItemType Directory -Path $supportFolder -Force | Out-Null }
        Start-Process "explorer.exe" -ArgumentList "`"$supportFolder`""
        Show-Toast "Pasta 'Desktop\Suporte CRD' aberta!"
    } catch {
        Show-Toast "Falha ao abrir pasta Suporte CRD."
    }
})

$BtnTools.Add_Click({
    $toolsMenu.PlacementTarget = $BtnTools
    $toolsMenu.IsOpen = $true
})

$BtnSettings.Add_Click({
    $toolsMenu.PlacementTarget = $BtnSettings
    $toolsMenu.IsOpen = $true
})

$BtnCollapse.Add_Click({
    $script:isCollapsed = $true
    $ExpandedPanel.Visibility = "Collapsed"
    $CollapsedTab.Visibility = "Visible"
    Position-BottomRight
})

$CollapsedTab.Add_MouseLeftButtonUp({
    $script:isCollapsed = $false
    $CollapsedTab.Visibility = "Collapsed"
    $ExpandedPanel.Visibility = "Visible"
    Position-BottomRight
})

$BtnToggleSessions.Add_Click({
    if ($SessionListContainer.Visibility -eq "Visible") {
        $SessionListContainer.Visibility = "Collapsed"
        $SessionArrow.Text = "▸"
    } else {
        $SessionListContainer.Visibility = "Visible"
        $SessionArrow.Text = "▾"
    }
    Position-BottomRight
})

$BtnCopyInfo.Add_Click({
    Copy-PcSupportSummary
    Show-Toast "Dados do PC e sessão copiados!"
})

$BtnPointerInfo.Add_Click({
    $ipStr = Get-LocalIPv4Summary
    Show-Toast "Controle ativo: $($cfg.technician) | PC: $($cfg.hostname) ($ipStr)"
})

# Live 1-second session elapsed timer
$clockTimer = New-Object System.Windows.Threading.DispatcherTimer
$clockTimer.Interval = [TimeSpan]::FromSeconds(1)
$clockTimer.Add_Tick({
    $elapsed = (Get-Date) - $script:startTime
    $TechTimerText.Text = "$($cfg.technician) • $($elapsed.ToString('hh\:mm\:ss'))"
})
$clockTimer.Start()

# Session polling timer (sync chat messages, watch local Mesh KVM session, & auto-close on disconnect)
$pollTimer = New-Object System.Windows.Threading.DispatcherTimer
$pollTimer.Interval = [TimeSpan]::FromMilliseconds([Math]::Max(1200, [int]$cfg.poll_interval_ms))
$pollTimer.Add_Tick({
    # Layer 2 local watchdog: when MeshCentral Desktop (KVM) disconnects on Windows,
    # MeshAgent terminates its interactive KVM child process (SessionId > 0).
    $kvmNow = Test-LocalMeshKvmActive
    if ($kvmNow) {
        $script:sawLocalKvm = $true
        $script:noLocalKvmStreak = 0
    } elseif ($script:sawLocalKvm) {
        $script:noLocalKvmStreak++
        if ($script:noLocalKvmStreak -ge 3) {
            Notify-BackendAutoDisconnected
            $pollTimer.Stop()
            $clockTimer.Stop()
            $win.Close()
            return
        }
    }

    if (-not ($cfg.api_base_url -and $cfg.session_id -and $cfg.token)) { return }
    try {
        $qToken = [System.Uri]::EscapeDataString($cfg.token)
        $url = "$($cfg.api_base_url)/agents/support-overlay/client/$($cfg.session_id)/?token=$qToken&since=$($script:lastMsgId)"
        $res = Invoke-RestMethod -Uri $url -Method Get -TimeoutSec 4
        if ($res) {
            if ($res.status -eq "closed" -or $res.status -eq "disconnected_by_user") {
                $script:sessionClosed = $true
                $pollTimer.Stop()
                $clockTimer.Stop()
                $win.Close()
                return
            }
            if ($res.messages) {
                $gotTechMsg = $false
                foreach ($m in $res.messages) {
                    $mid = [int]$m.id
                    if ($mid -gt $script:lastMsgId) {
                        $script:lastMsgId = $mid
                        Add-ChatBubble ([string]$m.sender) ([string]$m.author) ([string]$m.text) ([string]$m.ts)
                        if ($m.sender -eq "tech") { $gotTechMsg = $true }
                    }
                }
                if ($gotTechMsg) {
                    if ($script:isCollapsed) {
                        $script:isCollapsed = $false
                        $CollapsedTab.Visibility = "Collapsed"
                        $ExpandedPanel.Visibility = "Visible"
                    }
                    if ($ChatPanel.Visibility -ne "Visible") {
                        $ChatPanel.Visibility = "Visible"
                        $ChatUnreadDot.Visibility = "Collapsed"
                    }
                    Position-BottomRight
                }
            }
        }
    } catch {}
})
$pollTimer.Start()

$win.Add_ContentRendered({
    Position-BottomRight
})

$win.Add_Closed({
    try {
        $clockTimer.Stop()
        $pollTimer.Stop()
        $toastTimer.Stop()
        if ((Test-Path $pidFile) -and ((Get-Content $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1) -eq "$PID")) {
            Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
        }
    } catch {}
})

$win.ShowDialog() | Out-Null
