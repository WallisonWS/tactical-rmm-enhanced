#Requires -Version 5.1
param(
    [string]$ConfigPath = "",
    [string]$RenderPreviewPath = ""
)

$ErrorActionPreference = "SilentlyContinue"

# Enforce STA apartment for WPF if needed
if ([System.Threading.Thread]::CurrentThread.GetApartmentState() -ne [System.Threading.ApartmentState]::STA) {
    $argList = @("-STA", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", "`"$PSCommandPath`"")
    if ($ConfigPath) { $argList += @("-ConfigPath", "`"$ConfigPath`"") }
    if ($RenderPreviewPath) { $argList += @("-RenderPreviewPath", "`"$RenderPreviewPath`"") }
    Start-Process -FilePath "powershell.exe" -WindowStyle Hidden -ArgumentList $argList
    exit 0
}

Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase, System.Windows.Forms, System.Drawing

# Enable TLS 1.2 for HTTPS polling on older Windows builds
try {
    [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor [System.Net.SecurityProtocolType]::Tls12
} catch {}

$baseDir = Join-Path $env:LOCALAPPDATA "SuporteCRD"
if (-not (Test-Path $baseDir)) { New-Item -ItemType Directory -Path $baseDir -Force | Out-Null }

if (-not $ConfigPath) {
    $ConfigPath = Join-Path $baseDir "session.json"
}

$pidFile = Join-Path $baseDir "widget.pid"
if (-not $RenderPreviewPath) {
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
}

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
    initial_state    = "standby"
    poll_interval_ms = 900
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
        if ($parsed.initial_state)    { $cfg.initial_state    = [string]$parsed.initial_state }
        if ($parsed.poll_interval_ms) { $cfg.poll_interval_ms = [int]$parsed.poll_interval_ms }
    } catch {}
}

$supportFolder = Join-Path ([Environment]::GetFolderPath("Desktop")) "Suporte CRD"
$capturesFolder = Join-Path $supportFolder "Capturas"

function Get-PrimaryIPv4 {
    try {
        foreach ($ni in [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
            if ($ni.OperationalStatus -ne [System.Net.NetworkInformation.OperationalStatus]::Up) { continue }
            if ($ni.NetworkInterfaceType -eq [System.Net.NetworkInformation.NetworkInterfaceType]::Loopback) { continue }
            $ipProps = $ni.GetIPProperties()
            foreach ($ua in $ipProps.UnicastAddresses) {
                if ($ua.Address.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetwork) {
                    $addr = $ua.Address.IPAddressToString
                    if ($addr -and $addr -notlike '127.*' -and $addr -notlike '169.254.*') {
                        return $addr
                    }
                }
            }
        }
    } catch {}
    return "N/D"
}

$script:cachedLocalIp = Get-PrimaryIPv4

function Copy-PcSupportSummary {
    $ipStr = Get-PrimaryIPv4
    $script:cachedLocalIp = $ipStr
    $info = "Computador: $($cfg.hostname)`r`nUnidade: $($cfg.client_name) / $($cfg.site_name)`r`nUsuário Windows: $env:USERNAME`r`nIP Local: $ipStr`r`nTécnico Conectado: $($cfg.technician) ($($cfg.org_name))"
    try { [System.Windows.Clipboard]::SetText($info) } catch {}
}

function Toggle-SystemMute {
    try {
        $wsh = New-Object -ComObject WScript.Shell
        $wsh.SendKeys([char]173)
    } catch {}
}

function Test-LocalMeshKvmActive {
    $procs = $null
    try {
        $procs = [System.Diagnostics.Process]::GetProcessesByName("MeshAgent")
        if ($procs.Length -gt 1) { return $true }
        foreach ($mp in $procs) {
            if ($mp.SessionId -gt 0) { return $true }
        }
    } catch {} finally {
        if ($procs) {
            foreach ($mp in $procs) { try { $mp.Dispose() } catch {} }
        }
    }
    return $false
}

# Build upgraded WPF XAML in exact CRD Slate-Green / Mint corporate palette:
# #1C2F2B / #283F3B (Deep Slate), #3C504D (Slate), #556F44 (Olive), #659B5E (Leaf),
# #95BF74 (Sage), #99DDC8 (Mint), #FFFFFF, #F4F8F6, #090C0B
[xml]$xaml = @"
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="Suporte CRD"
        WindowStyle="None"
        AllowsTransparency="True"
        Background="Transparent"
        Topmost="True"
        ShowInTaskbar="False"
        ShowActivated="False"
        ResizeMode="NoResize"
        SizeToContent="WidthAndHeight"
        UseLayoutRounding="True"
        SnapsToDevicePixels="True">
    <Window.Resources>
        <Style x:Key="ToolbarTileBtn" TargetType="Button">
            <Setter Property="Background" Value="Transparent"/>
            <Setter Property="Foreground" Value="#E4F2EC"/>
            <Setter Property="BorderBrush" Value="Transparent"/>
            <Setter Property="BorderThickness" Value="1"/>
            <Setter Property="Cursor" Value="Hand"/>
            <Setter Property="Width" Value="46"/>
            <Setter Property="Height" Value="42"/>
            <Setter Property="Padding" Value="2"/>
            <Setter Property="FocusVisualStyle" Value="{x:Null}"/>
            <Setter Property="Template">
                <Setter.Value>
                    <ControlTemplate TargetType="Button">
                        <Border x:Name="bd"
                                Background="{TemplateBinding Background}"
                                BorderBrush="{TemplateBinding BorderBrush}"
                                BorderThickness="{TemplateBinding BorderThickness}"
                                CornerRadius="8">
                            <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
                        </Border>
                        <ControlTemplate.Triggers>
                            <Trigger Property="IsMouseOver" Value="True">
                                <Setter TargetName="bd" Property="Background" Value="#36514C"/>
                                <Setter TargetName="bd" Property="BorderBrush" Value="#5C857D"/>
                                <Setter Property="Foreground" Value="#FFFFFF"/>
                            </Trigger>
                            <Trigger Property="IsPressed" Value="True">
                                <Setter TargetName="bd" Property="Background" Value="#556F44"/>
                                <Setter TargetName="bd" Property="BorderBrush" Value="#99DDC8"/>
                            </Trigger>
                        </ControlTemplate.Triggers>
                    </ControlTemplate>
                </Setter.Value>
            </Setter>
        </Style>

        <Style x:Key="HeaderCloseBtn" TargetType="Button">
            <Setter Property="Background" Value="#334E49"/>
            <Setter Property="Foreground" Value="#D8EBE4"/>
            <Setter Property="BorderThickness" Value="0"/>
            <Setter Property="Cursor" Value="Hand"/>
            <Setter Property="Width" Value="26"/>
            <Setter Property="Height" Value="26"/>
            <Setter Property="FocusVisualStyle" Value="{x:Null}"/>
            <Setter Property="Template">
                <Setter.Value>
                    <ControlTemplate TargetType="Button">
                        <Border x:Name="bd" Background="{TemplateBinding Background}" CornerRadius="7">
                            <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
                        </Border>
                        <ControlTemplate.Triggers>
                            <Trigger Property="IsMouseOver" Value="True">
                                <Setter TargetName="bd" Property="Background" Value="#C83E3E"/>
                                <Setter Property="Foreground" Value="#FFFFFF"/>
                            </Trigger>
                            <Trigger Property="IsPressed" Value="True">
                                <Setter TargetName="bd" Property="Background" Value="#9F2C2C"/>
                                <Setter Property="Foreground" Value="#FFFFFF"/>
                            </Trigger>
                        </ControlTemplate.Triggers>
                    </ControlTemplate>
                </Setter.Value>
            </Setter>
        </Style>

        <Style x:Key="LightIconBtn" TargetType="Button">
            <Setter Property="Background" Value="Transparent"/>
            <Setter Property="Foreground" Value="#3C504D"/>
            <Setter Property="BorderThickness" Value="0"/>
            <Setter Property="Cursor" Value="Hand"/>
            <Setter Property="Width" Value="26"/>
            <Setter Property="Height" Value="26"/>
            <Setter Property="FocusVisualStyle" Value="{x:Null}"/>
            <Setter Property="Template">
                <Setter.Value>
                    <ControlTemplate TargetType="Button">
                        <Border x:Name="bd" Background="{TemplateBinding Background}" CornerRadius="6">
                            <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
                        </Border>
                        <ControlTemplate.Triggers>
                            <Trigger Property="IsMouseOver" Value="True">
                                <Setter TargetName="bd" Property="Background" Value="#E2EFE9"/>
                                <Setter Property="Foreground" Value="#283F3B"/>
                            </Trigger>
                            <Trigger Property="IsPressed" Value="True">
                                <Setter TargetName="bd" Property="Background" Value="#CBE5D9"/>
                            </Trigger>
                        </ControlTemplate.Triggers>
                    </ControlTemplate>
                </Setter.Value>
            </Setter>
        </Style>

        <Style x:Key="PrimaryBtn" TargetType="Button">
            <Setter Property="Background" Value="#283F3B"/>
            <Setter Property="Foreground" Value="#FFFFFF"/>
            <Setter Property="BorderThickness" Value="0"/>
            <Setter Property="Cursor" Value="Hand"/>
            <Setter Property="Padding" Value="12,5"/>
            <Setter Property="FontFamily" Value="Segoe UI"/>
            <Setter Property="FontSize" Value="11"/>
            <Setter Property="FontWeight" Value="SemiBold"/>
            <Setter Property="FocusVisualStyle" Value="{x:Null}"/>
            <Setter Property="Template">
                <Setter.Value>
                    <ControlTemplate TargetType="Button">
                        <Border x:Name="bd" Background="{TemplateBinding Background}" CornerRadius="7" Padding="{TemplateBinding Padding}">
                            <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
                        </Border>
                        <ControlTemplate.Triggers>
                            <Trigger Property="IsMouseOver" Value="True">
                                <Setter TargetName="bd" Property="Background" Value="#556F44"/>
                            </Trigger>
                            <Trigger Property="IsPressed" Value="True">
                                <Setter TargetName="bd" Property="Background" Value="#659B5E"/>
                            </Trigger>
                        </ControlTemplate.Triggers>
                    </ControlTemplate>
                </Setter.Value>
            </Setter>
        </Style>
    </Window.Resources>

    <Grid Margin="10">
        <!-- EXPANDED PANEL -->
        <Border x:Name="ExpandedPanel"
                Width="312"
                CornerRadius="12"
                Background="#FFFFFF"
                BorderBrush="#354C48"
                BorderThickness="1">
            <Border.Effect>
                <DropShadowEffect BlurRadius="22" ShadowDepth="5" Direction="270" Color="#090C0B" Opacity="0.36"/>
            </Border.Effect>

            <StackPanel>
                <!-- TOP DEEP-SLATE BRAND & SHORTCUT BAR -->
                <Border CornerRadius="11,11,0,0" Padding="12,10,10,8">
                    <Border.Background>
                        <LinearGradientBrush StartPoint="0,0" EndPoint="0,1">
                            <GradientStop Color="#1E332F" Offset="0"/>
                            <GradientStop Color="#283F3B" Offset="1"/>
                        </LinearGradientBrush>
                    </Border.Background>

                    <StackPanel>
                        <!-- Brand Header Row (Draggable) -->
                        <Grid x:Name="HeaderDragBar" Background="Transparent" Cursor="SizeAll" Margin="0,0,0,9">
                            <Grid.ColumnDefinitions>
                                <ColumnDefinition Width="Auto"/>
                                <ColumnDefinition Width="*"/>
                                <ColumnDefinition Width="Auto"/>
                                <ColumnDefinition Width="Auto"/>
                            </Grid.ColumnDefinitions>

                            <!-- Brand Icon Pill -->
                            <Border Grid.Column="0"
                                    Width="28" Height="24"
                                    CornerRadius="6"
                                    Background="#182A26"
                                    BorderBrush="#99DDC8"
                                    BorderThickness="1.6"
                                    VerticalAlignment="Center"
                                    Margin="0,0,8,0">
                                <Viewbox Width="16" Height="16">
                                    <Canvas Width="24" Height="24">
                                        <Path Fill="#99DDC8" Data="M3,12 L9,7 L9,10.2 L15,10.2 L15,7 L21,12 L15,17 L15,13.8 L9,13.8 L9,17 Z"/>
                                    </Canvas>
                                </Viewbox>
                            </Border>

                            <TextBlock x:Name="BrandTitleText"
                                       Grid.Column="1"
                                       Text="Suporte CRD"
                                       Foreground="#FFFFFF"
                                       FontFamily="Segoe UI"
                                       FontSize="15"
                                       FontWeight="Bold"
                                       VerticalAlignment="Center"/>

                            <!-- Live Status Pill -->
                            <Border Grid.Column="2"
                                    Background="#1B3C33"
                                    BorderBrush="#4A7E6E"
                                    BorderThickness="1"
                                    CornerRadius="10"
                                    Padding="7,2,8,2"
                                    Margin="0,0,7,0"
                                    VerticalAlignment="Center">
                                <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
                                    <Ellipse Width="6.5" Height="6.5" Fill="#95BF74" VerticalAlignment="Center" Margin="0,0,5,0"/>
                                    <TextBlock Text="AO VIVO"
                                               Foreground="#99DDC8"
                                               FontFamily="Segoe UI"
                                               FontSize="8.5"
                                               FontWeight="Bold"
                                               VerticalAlignment="Center"/>
                                </StackPanel>
                            </Border>

                            <!-- Close / Disconnect Button -->
                            <Button x:Name="BtnClose"
                                    Grid.Column="3"
                                    Style="{StaticResource HeaderCloseBtn}"
                                    ToolTip="Desconectar sessão e fechar Suporte CRD">
                                <Viewbox Width="11" Height="11">
                                    <Canvas Width="24" Height="24">
                                        <Path Stroke="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}"
                                              StrokeThickness="2.6"
                                              StrokeStartLineCap="Round"
                                              StrokeEndLineCap="Round"
                                              Data="M5,5 L19,19 M19,5 L5,19"/>
                                    </Canvas>
                                </Viewbox>
                            </Button>
                        </Grid>

                        <!-- 6 Shortcut Tiles Row -->
                        <UniformGrid Columns="6">
                            <!-- 1. Print / Captura -->
                            <Button x:Name="BtnCapture"
                                    Style="{StaticResource ToolbarTileBtn}"
                                    ToolTip="Capturar tela (salva em Desktop\Suporte CRD\Capturas e copia)">
                                <StackPanel HorizontalAlignment="Center" VerticalAlignment="Center">
                                    <Viewbox Width="16" Height="16" Margin="0,0,0,2">
                                        <Canvas Width="24" Height="24">
                                            <Path Fill="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}"
                                                  Data="M4,6 C2.9,6 2,6.9 2,8 L2,16 C2,17.1 2.9,18 4,18 L14,18 C15.1,18 16,17.1 16,16 L16,13.5 L21,17 L21,7 L16,10.5 L16,8 C16,6.9 15.1,6 14,6 Z"/>
                                        </Canvas>
                                    </Viewbox>
                                    <TextBlock Text="Print" FontFamily="Segoe UI" FontSize="8.5" Foreground="#C8DFD7" HorizontalAlignment="Center"/>
                                </StackPanel>
                            </Button>

                            <!-- 2. Áudio / Som -->
                            <Button x:Name="BtnAudio"
                                    Style="{StaticResource ToolbarTileBtn}"
                                    ToolTip="Áudio e Microfone (Mudo / Mixer / Configurações)">
                                <StackPanel HorizontalAlignment="Center" VerticalAlignment="Center">
                                    <Viewbox Width="16" Height="16" Margin="0,0,0,2">
                                        <Canvas Width="24" Height="24">
                                            <Path Fill="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}"
                                                  Data="M12,3 C7.03,3 3,7.03 3,12 L3,18 C3,19.66 4.34,21 6,21 L9,21 L9,13 L5,13 L5,12 C5,8.13 8.13,5 12,5 C15.87,5 19,8.13 19,12 L19,13 L15,13 L15,21 L18,21 C19.66,21 21,19.66 21,18 L21,12 C21,7.03 16.97,3 12,3 Z"/>
                                        </Canvas>
                                    </Viewbox>
                                    <TextBlock Text="Som" FontFamily="Segoe UI" FontSize="8.5" Foreground="#C8DFD7" HorizontalAlignment="Center"/>
                                </StackPanel>
                            </Button>

                            <!-- 3. Chat ao Vivo -->
                            <Button x:Name="BtnChat"
                                    Style="{StaticResource ToolbarTileBtn}"
                                    ToolTip="Chat ao vivo com a equipe de TI">
                                <Grid>
                                    <StackPanel HorizontalAlignment="Center" VerticalAlignment="Center">
                                        <Viewbox Width="16" Height="16" Margin="0,0,0,2">
                                            <Canvas Width="24" Height="24">
                                                <Path Fill="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}"
                                                      Data="M20,3 L4,3 C2.9,3 2,3.9 2,5 L2,15 C2,16.1 2.9,17 4,17 L7,17 L7,21 L12,17 L20,17 C21.1,17 22,16.1 22,15 L22,5 C22,3.9 21.1,3 20,3 Z"/>
                                            </Canvas>
                                        </Viewbox>
                                        <TextBlock Text="Chat" FontFamily="Segoe UI" FontSize="8.5" Foreground="#C8DFD7" HorizontalAlignment="Center"/>
                                    </StackPanel>
                                    <Border x:Name="ChatUnreadBadge"
                                            MinWidth="14" Height="14"
                                            CornerRadius="7"
                                            Background="#95BF74"
                                            BorderBrush="#1E332F"
                                            BorderThickness="1.2"
                                            HorizontalAlignment="Right"
                                            VerticalAlignment="Top"
                                            Margin="0,-1,2,0"
                                            Padding="3,0"
                                            Visibility="Collapsed">
                                        <TextBlock x:Name="ChatUnreadText"
                                                   Text="1"
                                                   Foreground="#090C0B"
                                                   FontFamily="Segoe UI"
                                                   FontSize="8.5"
                                                   FontWeight="Bold"
                                                   HorizontalAlignment="Center"
                                                   VerticalAlignment="Center"/>
                                    </Border>
                                </Grid>
                            </Button>

                            <!-- 4. Pasta Suporte CRD -->
                            <Button x:Name="BtnFiles"
                                    Style="{StaticResource ToolbarTileBtn}"
                                    ToolTip="Abrir pasta 'Suporte CRD' na Área de Trabalho">
                                <StackPanel HorizontalAlignment="Center" VerticalAlignment="Center">
                                    <Viewbox Width="16" Height="16" Margin="0,0,0,2">
                                        <Canvas Width="24" Height="24">
                                            <Path Fill="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}"
                                                  Data="M10,4 L4,4 C2.9,4 2,4.9 2,6 L2,18 C2,19.1 2.9,20 4,20 L20,20 C21.1,20 22,19.1 22,18 L22,8 C22,6.9 21.1,6 20,6 L12,6 Z"/>
                                        </Canvas>
                                    </Viewbox>
                                    <TextBlock Text="Pasta" FontFamily="Segoe UI" FontSize="8.5" Foreground="#C8DFD7" HorizontalAlignment="Center"/>
                                </StackPanel>
                            </Button>

                            <!-- 5. Anotar na Tela (Direto!) -->
                            <Button x:Name="BtnAnnotate"
                                    Style="{StaticResource ToolbarTileBtn}"
                                    ToolTip="Anotar / destacar na tela (Quadro interativo)">
                                <StackPanel HorizontalAlignment="Center" VerticalAlignment="Center">
                                    <Viewbox Width="16" Height="16" Margin="0,0,0,2">
                                        <Canvas Width="24" Height="24">
                                            <Path Fill="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}"
                                                  Data="M3,17.25 L3,21 L6.75,21 L17.81,9.94 L14.06,6.19 Z M20.71,7.04 C21.1,6.65 21.1,6.02 20.71,5.63 L18.37,3.29 C17.98,2.9 17.35,2.9 16.96,3.29 L15.13,5.12 L18.88,8.87 Z"/>
                                        </Canvas>
                                    </Viewbox>
                                    <TextBlock Text="Anotar" FontFamily="Segoe UI" FontSize="8.5" Foreground="#C8DFD7" HorizontalAlignment="Center"/>
                                </StackPanel>
                            </Button>

                            <!-- 6. Recolher para Borda -->
                            <Button x:Name="BtnCollapse"
                                    Style="{StaticResource ToolbarTileBtn}"
                                    ToolTip="Recolher atalho para a borda direita">
                                <StackPanel HorizontalAlignment="Center" VerticalAlignment="Center">
                                    <Viewbox Width="16" Height="16" Margin="0,0,0,2">
                                        <Canvas Width="24" Height="24">
                                            <Path Stroke="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}"
                                                  StrokeThickness="2.4"
                                                  StrokeStartLineCap="Round"
                                                  StrokeEndLineCap="Round"
                                                  StrokeLineJoin="Round"
                                                  Data="M11,7 L6,12 L11,17 M18,7 L13,12 L18,17"/>
                                        </Canvas>
                                    </Viewbox>
                                    <TextBlock Text="Ocultar" FontFamily="Segoe UI" FontSize="8.5" Foreground="#C8DFD7" HorizontalAlignment="Center"/>
                                </StackPanel>
                            </Button>
                        </UniformGrid>
                    </StackPanel>
                </Border>

                <!-- GRADIENT ACCENT DIVIDER -->
                <Border Height="3">
                    <Border.Background>
                        <LinearGradientBrush StartPoint="0,0" EndPoint="1,0">
                            <GradientStop Color="#99DDC8" Offset="0"/>
                            <GradientStop Color="#95BF74" Offset="0.5"/>
                            <GradientStop Color="#659B5E" Offset="1"/>
                        </LinearGradientBrush>
                    </Border.Background>
                </Border>

                <!-- WHITE BODY: SESSIONS + PC INFO + LIVE CHAT -->
                <Border Background="#FFFFFF" CornerRadius="0,0,11,11" Padding="11,8,11,10">
                    <StackPanel>
                        <!-- Session List Header -->
                        <Grid Margin="0,0,0,6">
                            <Grid.ColumnDefinitions>
                                <ColumnDefinition Width="*"/>
                                <ColumnDefinition Width="Auto"/>
                            </Grid.ColumnDefinitions>

                            <Button x:Name="BtnToggleSessions"
                                    Grid.Column="0"
                                    Background="Transparent"
                                    BorderThickness="0"
                                    HorizontalContentAlignment="Left"
                                    Cursor="Hand"
                                    Padding="0"
                                    FocusVisualStyle="{x:Null}">
                                <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
                                    <TextBlock x:Name="SessionArrow"
                                               Text="▾"
                                               Foreground="#556F44"
                                               FontSize="12"
                                               Margin="0,0,5,0"
                                               VerticalAlignment="Center"/>
                                    <TextBlock Text="Sessão de Suporte Ativa"
                                               Foreground="#283F3B"
                                               FontFamily="Segoe UI"
                                               FontSize="11.5"
                                               FontWeight="SemiBold"
                                               VerticalAlignment="Center"/>
                                </StackPanel>
                            </Button>

                            <!-- Quick TI Tools Gear -->
                            <Button x:Name="BtnSettings"
                                    Grid.Column="1"
                                    Style="{StaticResource LightIconBtn}"
                                    ToolTip="Ferramentas rápidas de TI">
                                <Viewbox Width="15" Height="15">
                                    <Canvas Width="24" Height="24">
                                        <Path Fill="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}"
                                              Data="M19.14,12.94 C19.18,12.64 19.2,12.33 19.2,12 C19.2,11.68 19.18,11.36 19.13,11.06 L21.16,9.48 C21.34,9.34 21.39,9.07 21.28,8.87 L19.36,5.55 C19.24,5.33 18.99,5.26 18.77,5.33 L16.38,6.29 C15.88,5.91 15.35,5.59 14.76,5.35 L14.4,2.81 C14.36,2.57 14.16,2.4 13.92,2.4 L10.08,2.4 C9.84,2.4 9.65,2.57 9.61,2.81 L9.25,5.35 C8.66,5.59 8.12,5.92 7.63,6.29 L5.24,5.33 C5.02,5.25 4.77,5.33 4.65,5.55 L2.74,8.87 C2.62,9.08 2.66,9.34 2.86,9.48 L4.89,11.06 C4.84,11.36 4.8,11.69 4.8,12 C4.8,12.31 4.82,12.64 4.87,12.94 L2.84,14.52 C2.66,14.66 2.61,14.93 2.72,15.13 L4.64,18.45 C4.76,18.67 5.01,18.74 5.23,18.67 L7.62,17.71 C8.12,18.09 8.65,18.41 9.24,18.65 L9.6,21.19 C9.65,21.43 9.84,21.6 10.08,21.6 L13.92,21.6 C14.16,21.6 14.36,21.43 14.39,21.19 L14.75,18.65 C15.34,18.41 15.88,18.09 16.37,17.71 L18.76,18.67 C18.98,18.75 19.23,18.67 19.35,18.45 L21.27,15.13 C21.39,14.91 21.34,14.66 21.15,14.52 Z M12,15.6 C10.02,15.6 8.4,13.98 8.4,12 C8.4,10.02 10.02,8.4 12,8.4 C13.98,8.4 15.6,10.02 15.6,12 C15.6,13.98 13.98,15.6 12,15.6 Z"/>
                                    </Canvas>
                                </Viewbox>
                            </Button>
                        </Grid>

                        <!-- Active Session Card -->
                        <StackPanel x:Name="SessionListContainer">
                            <Border Background="#F4F9F6"
                                    BorderBrush="#D5E6DD"
                                    BorderThickness="1"
                                    CornerRadius="9"
                                    Padding="9,8">
                                <StackPanel>
                                    <!-- Technician Row -->
                                    <Grid>
                                        <Grid.ColumnDefinitions>
                                            <ColumnDefinition Width="Auto"/>
                                            <ColumnDefinition Width="*"/>
                                            <ColumnDefinition Width="Auto"/>
                                        </Grid.ColumnDefinitions>

                                        <!-- Branded TI Avatar -->
                                        <Grid Grid.Column="0" Width="32" Height="32" Margin="0,0,9,0" VerticalAlignment="Center">
                                            <Border CornerRadius="16" Background="#283F3B">
                                                <TextBlock Text="TI"
                                                           Foreground="#99DDC8"
                                                           FontFamily="Segoe UI"
                                                           FontSize="11"
                                                           FontWeight="Bold"
                                                           HorizontalAlignment="Center"
                                                           VerticalAlignment="Center"/>
                                            </Border>
                                            <Ellipse Width="9" Height="9"
                                                     Fill="#659B5E"
                                                     Stroke="#F4F9F6"
                                                     StrokeThickness="1.8"
                                                     HorizontalAlignment="Right"
                                                     VerticalAlignment="Bottom"/>
                                        </Grid>

                                        <!-- Org + Tech + Live Duration Pill -->
                                        <StackPanel Grid.Column="1" VerticalAlignment="Center">
                                            <TextBlock x:Name="OrgNameText"
                                                       Text="TI CRD MEDICINA DIAGNÓSTICA"
                                                       Foreground="#090C0B"
                                                       FontFamily="Segoe UI"
                                                       FontSize="10.5"
                                                       FontWeight="Bold"
                                                       TextTrimming="CharacterEllipsis"/>
                                            <StackPanel Orientation="Horizontal" Margin="0,3,0,0" VerticalAlignment="Center">
                                                <TextBlock x:Name="TechNameText"
                                                           Text="wallison"
                                                           Foreground="#3C504D"
                                                           FontFamily="Segoe UI"
                                                           FontSize="10"
                                                           FontWeight="SemiBold"
                                                           VerticalAlignment="Center"/>
                                                <Border Background="#E1F2E9"
                                                        BorderBrush="#BDDAC9"
                                                        BorderThickness="1"
                                                        CornerRadius="5"
                                                        Padding="5,1"
                                                        Margin="6,0,0,0"
                                                        VerticalAlignment="Center">
                                                    <TextBlock x:Name="TimerPillText"
                                                               Text="00:00:00"
                                                               Foreground="#283F3B"
                                                               FontFamily="Consolas"
                                                               FontSize="9.5"
                                                               FontWeight="Bold"/>
                                                </Border>
                                            </StackPanel>
                                        </StackPanel>

                                        <!-- Active Control Pointer Indicator -->
                                        <Button x:Name="BtnPointerInfo"
                                                Grid.Column="2"
                                                Style="{StaticResource LightIconBtn}"
                                                ToolTip="Controle remoto ativo — clique para ver detalhes">
                                            <Viewbox Width="13" Height="13">
                                                <Canvas Width="24" Height="24">
                                                    <Path Fill="#659B5E" Data="M5,3 L19,12 L12,13.5 L9,20 Z"/>
                                                </Canvas>
                                            </Viewbox>
                                        </Button>
                                    </Grid>

                                    <!-- Subtle Separator -->
                                    <Border Height="1" Background="#DFEBE4" Margin="0,7,0,6"/>

                                    <!-- PC Hostname + IP Quick Strip -->
                                    <Grid>
                                        <Grid.ColumnDefinitions>
                                            <ColumnDefinition Width="*"/>
                                            <ColumnDefinition Width="Auto"/>
                                        </Grid.ColumnDefinitions>

                                        <TextBlock x:Name="PcInfoStripText"
                                                   Grid.Column="0"
                                                   Text="PC: --- • IP: ---"
                                                   Foreground="#3C504D"
                                                   FontFamily="Segoe UI"
                                                   FontSize="9.5"
                                                   VerticalAlignment="Center"
                                                   TextTrimming="CharacterEllipsis"/>

                                        <Button x:Name="BtnCopyInfo"
                                                Grid.Column="1"
                                                Style="{StaticResource LightIconBtn}"
                                                Width="24" Height="22"
                                                ToolTip="Copiar Hostname, IP e dados do PC">
                                            <Viewbox Width="13" Height="13">
                                                <Canvas Width="24" Height="24">
                                                    <Path Fill="#3C504D" Data="M16,1 L4,1 C2.9,1 2,1.9 2,3 L2,17 L4,17 L4,3 L16,3 Z M19,5 L8,5 C6.9,5 6,5.9 6,7 L6,21 C6,22.1 6.9,23 8,23 L19,23 C20.1,23 21,22.1 21,21 L21,7 C21,5.9 20.1,5 19,5 Z M19,21 L8,21 L8,7 L19,7 Z"/>
                                                </Canvas>
                                            </Viewbox>
                                        </Button>
                                    </Grid>
                                </StackPanel>
                            </Border>
                        </StackPanel>

                        <!-- Inline Feedback Toast -->
                        <Border x:Name="ToastBar"
                                Background="#E6F5EE"
                                BorderBrush="#99DDC8"
                                BorderThickness="1"
                                CornerRadius="7"
                                Padding="8,5"
                                Margin="0,7,0,0"
                                Visibility="Collapsed">
                            <TextBlock x:Name="ToastText"
                                       Text=""
                                       Foreground="#1E332F"
                                       FontFamily="Segoe UI"
                                       FontSize="10"
                                       FontWeight="SemiBold"
                                       TextWrapping="Wrap"/>
                        </Border>

                        <!-- Collapsible Live Chat Drawer -->
                        <Border x:Name="ChatPanel"
                                Background="#F4F8F6"
                                BorderBrush="#CFE0D8"
                                BorderThickness="1"
                                CornerRadius="9"
                                Margin="0,8,0,0"
                                Padding="7"
                                Visibility="Collapsed">
                            <StackPanel>
                                <Grid Margin="2,0,2,5">
                                    <Grid.ColumnDefinitions>
                                        <ColumnDefinition Width="*"/>
                                        <ColumnDefinition Width="Auto"/>
                                    </Grid.ColumnDefinitions>
                                    <TextBlock Text="Chat — Suporte CRD"
                                               Foreground="#283F3B"
                                               FontFamily="Segoe UI"
                                               FontSize="11"
                                               FontWeight="Bold"
                                               VerticalAlignment="Center"/>
                                    <Button x:Name="BtnCloseChat"
                                            Grid.Column="1"
                                            Style="{StaticResource LightIconBtn}"
                                            Width="22" Height="22"
                                            ToolTip="Ocultar chat">
                                        <TextBlock Text="×" FontSize="13" FontWeight="Bold" Foreground="#3C504D"/>
                                    </Button>
                                </Grid>

                                <ScrollViewer x:Name="ChatScroll"
                                              Height="145"
                                              VerticalScrollBarVisibility="Auto"
                                              HorizontalScrollBarVisibility="Disabled"
                                              Background="#FFFFFF"
                                              Padding="5">
                                    <StackPanel x:Name="ChatMessagesStack"/>
                                </ScrollViewer>

                                <Grid Margin="0,6,0,0">
                                    <Grid.ColumnDefinitions>
                                        <ColumnDefinition Width="*"/>
                                        <ColumnDefinition Width="Auto"/>
                                    </Grid.ColumnDefinitions>
                                    <TextBox x:Name="ChatInput"
                                             Grid.Column="0"
                                             Height="28"
                                             Padding="7,4"
                                             FontFamily="Segoe UI"
                                             FontSize="11"
                                             Foreground="#090C0B"
                                             Background="#FFFFFF"
                                             BorderBrush="#B9CFC5"
                                             BorderThickness="1"
                                             VerticalContentAlignment="Center"/>
                                    <Button x:Name="BtnSendChat"
                                            Grid.Column="1"
                                            Content="Enviar"
                                            Style="{StaticResource PrimaryBtn}"
                                            Margin="6,0,0,0"/>
                                </Grid>
                            </StackPanel>
                        </Border>
                    </StackPanel>
                </Border>
            </StackPanel>
        </Border>

        <!-- COLLAPSED RIGHT-EDGE VERTICAL TAB -->
        <Border x:Name="CollapsedTab"
                Visibility="Collapsed"
                CornerRadius="10,0,0,10"
                BorderBrush="#4A6C65"
                BorderThickness="1,1,0,1"
                Cursor="Hand"
                ToolTip="Clique para expandir o painel Suporte CRD">
            <Border.Background>
                <LinearGradientBrush StartPoint="0,0" EndPoint="0,1">
                    <GradientStop Color="#1E332F" Offset="0"/>
                    <GradientStop Color="#283F3B" Offset="1"/>
                </LinearGradientBrush>
            </Border.Background>
            <Border.Effect>
                <DropShadowEffect BlurRadius="16" ShadowDepth="3" Direction="225" Color="#090C0B" Opacity="0.34"/>
            </Border.Effect>
            <Grid>
                <Grid.ColumnDefinitions>
                    <ColumnDefinition Width="4"/>
                    <ColumnDefinition Width="Auto"/>
                </Grid.ColumnDefinitions>
                <Border Grid.Column="0" CornerRadius="9,0,0,9">
                    <Border.Background>
                        <LinearGradientBrush StartPoint="0,0" EndPoint="0,1">
                            <GradientStop Color="#99DDC8" Offset="0"/>
                            <GradientStop Color="#659B5E" Offset="1"/>
                        </LinearGradientBrush>
                    </Border.Background>
                </Border>
                <StackPanel Grid.Column="1" Margin="8,10,8,10" HorizontalAlignment="Center">
                    <Ellipse Width="7" Height="7" Fill="#95BF74" HorizontalAlignment="Center" Margin="0,0,0,5"/>
                    <TextBlock Text="»"
                               Foreground="#99DDC8"
                               FontSize="13"
                               FontWeight="Bold"
                               HorizontalAlignment="Center"
                               Margin="0,0,0,6"/>
                    <TextBlock x:Name="CollapsedBrandText"
                               Text="Suporte CRD"
                               Foreground="#FFFFFF"
                               FontFamily="Segoe UI"
                               FontSize="11"
                               FontWeight="Bold"
                               HorizontalAlignment="Center">
                        <TextBlock.LayoutTransform>
                            <RotateTransform Angle="-90"/>
                        </TextBlock.LayoutTransform>
                    </TextBlock>
                </StackPanel>
            </Grid>
        </Border>
    </Grid>
</Window>
"@

$app = [System.Windows.Application]::Current
if (-not $app) {
    $app = New-Object System.Windows.Application
}
$app.ShutdownMode = [System.Windows.ShutdownMode]::OnExplicitShutdown

$reader = New-Object System.Xml.XmlNodeReader($xaml)
$win = [Windows.Markup.XamlReader]::Load($reader)

# Lookup UI controls
$ExpandedPanel        = $win.FindName("ExpandedPanel")
$CollapsedTab         = $win.FindName("CollapsedTab")
$HeaderDragBar        = $win.FindName("HeaderDragBar")
$BrandTitleText       = $win.FindName("BrandTitleText")
$CollapsedBrandText   = $win.FindName("CollapsedBrandText")
$OrgNameText          = $win.FindName("OrgNameText")
$TechNameText         = $win.FindName("TechNameText")
$TimerPillText        = $win.FindName("TimerPillText")
$PcInfoStripText      = $win.FindName("PcInfoStripText")
$SessionArrow         = $win.FindName("SessionArrow")
$SessionListContainer = $win.FindName("SessionListContainer")
$ToastBar             = $win.FindName("ToastBar")
$ToastText            = $win.FindName("ToastText")
$ChatPanel            = $win.FindName("ChatPanel")
$ChatUnreadBadge      = $win.FindName("ChatUnreadBadge")
$ChatUnreadText       = $win.FindName("ChatUnreadText")
$ChatScroll           = $win.FindName("ChatScroll")
$ChatMessagesStack    = $win.FindName("ChatMessagesStack")
$ChatInput            = $win.FindName("ChatInput")

$BtnClose             = $win.FindName("BtnClose")
$BtnCapture           = $win.FindName("BtnCapture")
$BtnAudio             = $win.FindName("BtnAudio")
$BtnChat              = $win.FindName("BtnChat")
$BtnCloseChat         = $win.FindName("BtnCloseChat")
$BtnSendChat          = $win.FindName("BtnSendChat")
$BtnFiles             = $win.FindName("BtnFiles")
$BtnAnnotate          = $win.FindName("BtnAnnotate")
$BtnCollapse          = $win.FindName("BtnCollapse")
$BtnToggleSessions    = $win.FindName("BtnToggleSessions")
$BtnSettings          = $win.FindName("BtnSettings")
$BtnPointerInfo       = $win.FindName("BtnPointerInfo")
$BtnCopyInfo          = $win.FindName("BtnCopyInfo")

# Populate initial brand & session labels
$BrandTitleText.Text = $cfg.brand_name
$CollapsedBrandText.Text = $cfg.brand_name
$OrgNameText.Text = $cfg.org_name
$TechNameText.Text = "Técnico: $($cfg.technician)"
$TimerPillText.Text = "00:00:00"
$PcInfoStripText.Text = "PC: $($cfg.hostname)  •  IP: $($script:cachedLocalIp)"

$script:startTime = Get-Date
$script:lastMsgId = 0
$script:unreadCount = 0
$script:isCollapsed = $false
$script:isVisible = $false
$script:isShuttingDown = $false
$script:activeAnnotationWin = $null
$script:manualShowOverride = ($cfg.launch_mode -eq "manual" -and $cfg.initial_state -eq "active")
$script:serverSuppressed = $false
$script:sawLocalKvm = Test-LocalMeshKvmActive
$script:noLocalKvmStreak = 0

function Close-ActiveAnnotationOverlay {
    if ($script:activeAnnotationWin) {
        try { $script:activeAnnotationWin.Close() } catch {}
        $script:activeAnnotationWin = $null
    }
}

function Format-LocalChatTs($msgObj) {
    if ($msgObj -and $msgObj.ts_iso) {
        try {
            return ([System.DateTimeOffset]::Parse([string]$msgObj.ts_iso)).ToLocalTime().ToString("HH:mm")
        } catch {}
    }
    if ($msgObj -and $msgObj.ts) { return [string]$msgObj.ts }
    return (Get-Date -Format "HH:mm")
}

function Position-BottomRight {
    try {
        $win.UpdateLayout()
        $wa = [System.Windows.SystemParameters]::WorkArea
        $w = if ($win.ActualWidth -gt 10) { $win.ActualWidth } else { 332 }
        $h = if ($win.ActualHeight -gt 10) { $win.ActualHeight } else { 245 }
        if ($script:isCollapsed) {
            $win.Left = $wa.Right - $w + 10
        } else {
            $win.Left = $wa.Right - $w - 6
        }
        $win.Top = $wa.Bottom - $h - 6
    } catch {}
}

$toastTimer = New-Object System.Windows.Threading.DispatcherTimer
$toastTimer.Interval = [TimeSpan]::FromSeconds(3.2)
$toastTimer.Add_Tick({
    $ToastBar.Visibility = "Collapsed"
    $toastTimer.Stop()
    Position-BottomRight
})

function Show-Toast([string]$message) {
    $ToastText.Text = $message
    $ToastBar.Visibility = "Visible"
    $toastTimer.Stop()
    $toastTimer.Start()
    Position-BottomRight
}

function Add-ChatBubble([string]$sender, [string]$author, [string]$text, [string]$ts) {
    $isTech = ($sender -eq "tech")
    $outer = New-Object System.Windows.Controls.Border
    $outer.CornerRadius = [System.Windows.CornerRadius]::new(9)
    $outer.Padding = [System.Windows.Thickness]::new(8, 5, 8, 5)
    $outer.Margin = if ($isTech) { [System.Windows.Thickness]::new(0, 2, 22, 4) } else { [System.Windows.Thickness]::new(22, 2, 0, 4) }
    $outer.HorizontalAlignment = if ($isTech) { "Left" } else { "Right" }
    $brushConv = New-Object System.Windows.Media.BrushConverter
    $outer.Background = $brushConv.ConvertFromString($(if ($isTech) { "#283F3B" } else { "#99DDC8" }))

    $sp = New-Object System.Windows.Controls.StackPanel
    $hdr = New-Object System.Windows.Controls.TextBlock
    $hdr.Text = "$author • $ts"
    $hdr.FontFamily = New-Object System.Windows.Media.FontFamily("Segoe UI")
    $hdr.FontSize = 8.5
    $hdr.FontWeight = "SemiBold"
    $hdr.Foreground = $brushConv.ConvertFromString($(if ($isTech) { "#99DDC8" } else { "#1E332F" }))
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

Add-ChatBubble "tech" $cfg.brand_name "Sessão remota iniciada por $($cfg.technician). Use este chat se precisar falar com a TI." (Get-Date -Format "HH:mm")

function Post-ClientAction([string]$actionName, [hashtable]$extra = $null) {
    if (-not ($cfg.api_base_url -and $cfg.session_id -and $cfg.token)) { return $null }
    try {
        $url = "$($cfg.api_base_url)/agents/support-overlay/client/$($cfg.session_id)/"
        $payload = @{ token = $cfg.token; action = $actionName }
        if ($extra) {
            foreach ($k in $extra.Keys) { $payload[$k] = $extra[$k] }
        }
        $json = ($payload | ConvertTo-Json -Compress)
        return Invoke-RestMethod -Uri $url -Method Post -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($json)) -TimeoutSec 3
    } catch {
        return $null
    }
}

function Show-SupportWidget([bool]$notifyServer = $true) {
    if ($script:isVisible) { return }
    $script:isVisible = $true
    $script:startTime = Get-Date
    $TimerPillText.Text = "00:00:00"
    $script:cachedLocalIp = Get-PrimaryIPv4
    $PcInfoStripText.Text = "PC: $($cfg.hostname)  •  IP: $($script:cachedLocalIp)"
    $script:isCollapsed = $false
    $CollapsedTab.Visibility = "Collapsed"
    $ExpandedPanel.Visibility = "Visible"

    $win.Opacity = 0
    $win.Show()
    Position-BottomRight
    try {
        $anim = New-Object System.Windows.Media.Animation.DoubleAnimation(0.0, 1.0, [System.Windows.Duration]::new([TimeSpan]::FromMilliseconds(150)))
        $win.BeginAnimation([System.Windows.UIElement]::OpacityProperty, $anim)
    } catch {
        $win.Opacity = 1
    }
    if ($notifyServer) {
        Post-ClientAction "widget_shown" | Out-Null
    }
}

function Hide-SupportWidget([bool]$notifyServer = $true) {
    Close-ActiveAnnotationOverlay
    if (-not $script:isVisible) { return }
    $script:isVisible = $false
    $script:manualShowOverride = $false
    $ChatPanel.Visibility = "Collapsed"
    $ToastBar.Visibility = "Collapsed"
    try {
        $win.BeginAnimation([System.Windows.UIElement]::OpacityProperty, $null)
        $win.Opacity = 1
        $win.Hide()
    } catch {}
    if ($notifyServer) {
        Post-ClientAction "widget_hidden" | Out-Null
    }
}

function Shutdown-SupportWidget([bool]$notifyUserDisconnect = $false) {
    if ($script:isShuttingDown) { return }
    $script:isShuttingDown = $true
    Close-ActiveAnnotationOverlay
    try { $kvmTimer.Stop() } catch {}
    try { $pollTimer.Stop() } catch {}
    try { $clockTimer.Stop() } catch {}
    try { $toastTimer.Stop() } catch {}
    if ($notifyUserDisconnect) {
        Post-ClientAction "disconnect_session" | Out-Null
    }
    try {
        if (-not $RenderPreviewPath -and (Test-Path $pidFile) -and ((Get-Content $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1) -eq "$PID")) {
            Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
        }
    } catch {}
    try { $win.Close() } catch {}
    try { $app.Shutdown() } catch {}
}

function Send-UserChatMessage {
    $txt = $ChatInput.Text.Trim()
    if (-not $txt) { return }
    $ChatInput.Text = ""
    $nowStr = Get-Date -Format "HH:mm"
    $res = Post-ClientAction "send_message" @{ text = $txt; author = $env:USERNAME }
    if ($res -and $res.message -and $res.message.id) {
        $script:lastMsgId = [Math]::Max($script:lastMsgId, [int]$res.message.id)
    }
    Add-ChatBubble "user" $env:USERNAME $txt $nowStr
}

function Capture-ScreenNow {
    try {
        if (-not (Test-Path $capturesFolder)) { New-Item -ItemType Directory -Path $capturesFolder -Force | Out-Null }
        $win.Opacity = 0
        Start-Sleep -Milliseconds 120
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
}

# Screen annotation whiteboard overlay (clean XAML, exact multi-monitor bounds, zero click-through, toggleable)
function Open-ScreenAnnotationOverlay {
    # Clicking Anotar again cleanly closes the active annotation overlay
    if ($script:activeAnnotationWin) {
        Close-ActiveAnnotationOverlay
        Show-Toast "Modo anotação encerrado."
        return
    }

    [xml]$annXaml = @"
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="Suporte CRD — Anotação na Tela"
        WindowStyle="None"
        AllowsTransparency="True"
        Background="Transparent"
        Topmost="True"
        ShowInTaskbar="False"
        ResizeMode="NoResize"
        WindowStartupLocation="Manual"
        UseLayoutRounding="True"
        SnapsToDevicePixels="True">
    <Window.Resources>
        <Style x:Key="AnnToolBtn" TargetType="Button">
            <Setter Property="Background" Value="#2D4742"/>
            <Setter Property="Foreground" Value="#E6F4EE"/>
            <Setter Property="BorderBrush" Value="#486B63"/>
            <Setter Property="BorderThickness" Value="1"/>
            <Setter Property="Cursor" Value="Hand"/>
            <Setter Property="Padding" Value="9,4"/>
            <Setter Property="Margin" Value="3,0"/>
            <Setter Property="FontFamily" Value="Segoe UI"/>
            <Setter Property="FontSize" Value="11"/>
            <Setter Property="FontWeight" Value="SemiBold"/>
            <Setter Property="FocusVisualStyle" Value="{x:Null}"/>
            <Setter Property="Template">
                <Setter.Value>
                    <ControlTemplate TargetType="Button">
                        <Border x:Name="bd"
                                Background="{TemplateBinding Background}"
                                BorderBrush="{TemplateBinding BorderBrush}"
                                BorderThickness="{TemplateBinding BorderThickness}"
                                CornerRadius="7"
                                Padding="{TemplateBinding Padding}">
                            <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
                        </Border>
                        <ControlTemplate.Triggers>
                            <Trigger Property="IsMouseOver" Value="True">
                                <Setter TargetName="bd" Property="Background" Value="#3E615A"/>
                                <Setter TargetName="bd" Property="BorderBrush" Value="#99DDC8"/>
                            </Trigger>
                        </ControlTemplate.Triggers>
                    </ControlTemplate>
                </Setter.Value>
            </Setter>
        </Style>

        <Style x:Key="AnnColorBtn" TargetType="Button">
            <Setter Property="Width" Value="22"/>
            <Setter Property="Height" Value="22"/>
            <Setter Property="Margin" Value="3,0"/>
            <Setter Property="Cursor" Value="Hand"/>
            <Setter Property="BorderBrush" Value="#3C5A54"/>
            <Setter Property="BorderThickness" Value="2"/>
            <Setter Property="FocusVisualStyle" Value="{x:Null}"/>
            <Setter Property="Template">
                <Setter.Value>
                    <ControlTemplate TargetType="Button">
                        <Border x:Name="dot"
                                Width="{TemplateBinding Width}"
                                Height="{TemplateBinding Height}"
                                CornerRadius="11"
                                Background="{TemplateBinding Background}"
                                BorderBrush="{TemplateBinding BorderBrush}"
                                BorderThickness="{TemplateBinding BorderThickness}"/>
                        <ControlTemplate.Triggers>
                            <Trigger Property="IsMouseOver" Value="True">
                                <Setter TargetName="dot" Property="BorderBrush" Value="#FFFFFF"/>
                            </Trigger>
                        </ControlTemplate.Triggers>
                    </ControlTemplate>
                </Setter.Value>
            </Setter>
        </Style>
    </Window.Resources>

    <Grid>
        <!-- Subtle 1%-alpha InkCanvas guarantees 100% reliable WPF mouse capture with zero click-through -->
        <InkCanvas x:Name="AnnInkCanvas"
                   Background="#01000000"
                   Cursor="Pen"
                   Focusable="True"/>

        <!-- Floating Draggable CRD Pill Toolbar -->
        <Border x:Name="AnnToolbar"
                HorizontalAlignment="Center"
                VerticalAlignment="Top"
                Margin="0,16,0,0"
                CornerRadius="12"
                BorderBrush="#99DDC8"
                BorderThickness="1.3"
                Padding="10,6">
            <Border.Background>
                <LinearGradientBrush StartPoint="0,0" EndPoint="0,1">
                    <GradientStop Color="#1C302C" Offset="0"/>
                    <GradientStop Color="#283F3B" Offset="1"/>
                </LinearGradientBrush>
            </Border.Background>
            <Border.Effect>
                <DropShadowEffect BlurRadius="18" ShadowDepth="4" Direction="270" Color="#090C0B" Opacity="0.42"/>
            </Border.Effect>

            <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
                <StackPanel Orientation="Horizontal" VerticalAlignment="Center" Margin="0,0,8,0">
                    <Ellipse Width="7" Height="7" Fill="#95BF74" Margin="0,0,6,0" VerticalAlignment="Center"/>
                    <TextBlock Text="Anotar • Suporte CRD"
                               Foreground="#FFFFFF"
                               FontFamily="Segoe UI"
                               FontSize="11.5"
                               FontWeight="Bold"
                               VerticalAlignment="Center"/>
                </StackPanel>

                <!-- Color Swatches -->
                <Border Width="1" Height="18" Background="#44645D" Margin="2,0,6,0"/>
                <Button x:Name="AnnColorGreen"  Style="{StaticResource AnnColorBtn}" Background="#659B5E" BorderBrush="#FFFFFF" ToolTip="Verde CRD"/>
                <Button x:Name="AnnColorRed"    Style="{StaticResource AnnColorBtn}" Background="#EF4444" ToolTip="Vermelho"/>
                <Button x:Name="AnnColorYellow" Style="{StaticResource AnnColorBtn}" Background="#F59E0B" ToolTip="Amarelo"/>
                <Button x:Name="AnnColorBlue"   Style="{StaticResource AnnColorBtn}" Background="#38BDF8" ToolTip="Azul"/>

                <!-- Tool Mode Buttons -->
                <Border Width="1" Height="18" Background="#44645D" Margin="7,0,5,0"/>
                <Button x:Name="AnnModePen"    Style="{StaticResource AnnToolBtn}" Content="Caneta"   Background="#659B5E" BorderBrush="#99DDC8" Foreground="#FFFFFF" ToolTip="Desenhar livremente"/>
                <Button x:Name="AnnModeMark"   Style="{StaticResource AnnToolBtn}" Content="Destaque" ToolTip="Marca-texto transparente"/>
                <Button x:Name="AnnModeErase"  Style="{StaticResource AnnToolBtn}" Content="Borracha" ToolTip="Clique em um traço para apagar"/>

                <!-- Actions -->
                <Border Width="1" Height="18" Background="#44645D" Margin="5,0,5,0"/>
                <Button x:Name="AnnBtnUndo"  Style="{StaticResource AnnToolBtn}" Content="Desfazer" ToolTip="Desfazer último traço (Ctrl+Z)"/>
                <Button x:Name="AnnBtnClear" Style="{StaticResource AnnToolBtn}" Content="Limpar"   ToolTip="Limpar tudo (C)"/>
                <Button x:Name="AnnBtnExit"  Style="{StaticResource AnnToolBtn}" Content="Sair (ESC)" Background="#C83E3E" BorderBrush="#F87171" Foreground="#FFFFFF" Margin="5,0,0,0" ToolTip="Encerrar anotação (ESC)"/>
            </StackPanel>
        </Border>
    </Grid>
</Window>
"@

    $annReader = New-Object System.Xml.XmlNodeReader($annXaml)
    $annWin = [Windows.Markup.XamlReader]::Load($annReader)
    $script:activeAnnotationWin = $annWin

    # Cover the exact virtual screen (multi-monitor + DPI aware, avoids broken Maximized+AllowsTransparency)
    $annWin.Left   = [System.Windows.SystemParameters]::VirtualScreenLeft
    $annWin.Top    = [System.Windows.SystemParameters]::VirtualScreenTop
    $annWin.Width  = [System.Windows.SystemParameters]::VirtualScreenWidth
    $annWin.Height = [System.Windows.SystemParameters]::VirtualScreenHeight

    $script:ann = @{
        Win         = $annWin
        Canvas      = $annWin.FindName("AnnInkCanvas")
        ColorGreen  = $annWin.FindName("AnnColorGreen")
        ColorRed    = $annWin.FindName("AnnColorRed")
        ColorYellow = $annWin.FindName("AnnColorYellow")
        ColorBlue   = $annWin.FindName("AnnColorBlue")
        ModePen     = $annWin.FindName("AnnModePen")
        ModeMark    = $annWin.FindName("AnnModeMark")
        ModeErase   = $annWin.FindName("AnnModeErase")
        BtnUndo     = $annWin.FindName("AnnBtnUndo")
        BtnClear    = $annWin.FindName("AnnBtnClear")
        BtnExit     = $annWin.FindName("AnnBtnExit")
        BrushConv   = (New-Object System.Windows.Media.BrushConverter)
        Color       = [System.Windows.Media.Color]::FromRgb(101, 155, 94)
        Mode        = "pen"
    }

    Update-AnnotationBrush

    $script:ann.ColorGreen.Add_Click({  Select-AnnotationColor ([System.Windows.Media.Color]::FromRgb(101, 155, 94)) $script:ann.ColorGreen })
    $script:ann.ColorRed.Add_Click({    Select-AnnotationColor ([System.Windows.Media.Color]::FromRgb(239, 68, 68))  $script:ann.ColorRed })
    $script:ann.ColorYellow.Add_Click({ Select-AnnotationColor ([System.Windows.Media.Color]::FromRgb(245, 158, 11)) $script:ann.ColorYellow })
    $script:ann.ColorBlue.Add_Click({   Select-AnnotationColor ([System.Windows.Media.Color]::FromRgb(56, 189, 248)) $script:ann.ColorBlue })

    $script:ann.ModePen.Add_Click({   $script:ann.Mode = "pen";   Update-AnnotationBrush })
    $script:ann.ModeMark.Add_Click({  $script:ann.Mode = "mark";  Update-AnnotationBrush })
    $script:ann.ModeErase.Add_Click({ $script:ann.Mode = "erase"; Update-AnnotationBrush })

    $script:ann.BtnUndo.Add_Click({ Undo-AnnotationStroke })
    $script:ann.BtnClear.Add_Click({ if ($script:ann -and $script:ann.Canvas) { $script:ann.Canvas.Strokes.Clear() } })
    $script:ann.BtnExit.Add_Click({ Close-ActiveAnnotationOverlay })

    $annWin.Add_KeyDown({
        if ($_.Key -eq [System.Windows.Input.Key]::Escape) {
            Close-ActiveAnnotationOverlay
        } elseif ($_.Key -eq [System.Windows.Input.Key]::C) {
            if ($script:ann -and $script:ann.Canvas) { $script:ann.Canvas.Strokes.Clear() }
        } elseif ($_.Key -eq [System.Windows.Input.Key]::Z -and ([System.Windows.Input.Keyboard]::Modifiers -band [System.Windows.Input.ModifierKeys]::Control)) {
            Undo-AnnotationStroke
        }
    })
    $annWin.Add_Closed({
        $script:activeAnnotationWin = $null
        $script:ann = $null
    })

    $annWin.Show()
    $annWin.Activate() | Out-Null
    $script:ann.Canvas.Focus() | Out-Null
}

function Update-AnnotationBrush {
    if (-not $script:ann -or -not $script:ann.Canvas) { return }
    $c = $script:ann.Canvas
    $bc = $script:ann.BrushConv
    if ($script:ann.Mode -eq "erase") {
        $c.EditingMode = [System.Windows.Controls.InkCanvasEditingMode]::EraseByStroke
        $c.Cursor = [System.Windows.Input.Cursors]::Cross
    } else {
        $c.EditingMode = [System.Windows.Controls.InkCanvasEditingMode]::Ink
        $c.Cursor = [System.Windows.Input.Cursors]::Pen
        $da = New-Object System.Windows.Ink.DrawingAttributes
        $da.Color = $script:ann.Color
        $da.FitToCurve = $true
        if ($script:ann.Mode -eq "mark") {
            $da.IsHighlighter = $true
            $da.Width = 18
            $da.Height = 18
        } else {
            $da.IsHighlighter = $false
            $da.Width = 4.2
            $da.Height = 4.2
        }
        $c.DefaultDrawingAttributes = $da
    }

    foreach ($pair in @(
        @{ Btn = $script:ann.ModePen;   Key = "pen" },
        @{ Btn = $script:ann.ModeMark;  Key = "mark" },
        @{ Btn = $script:ann.ModeErase; Key = "erase" }
    )) {
        if ($script:ann.Mode -eq $pair.Key) {
            $pair.Btn.Background = $bc.ConvertFromString("#659B5E")
            $pair.Btn.BorderBrush = $bc.ConvertFromString("#99DDC8")
        } else {
            $pair.Btn.Background = $bc.ConvertFromString("#2D4742")
            $pair.Btn.BorderBrush = $bc.ConvertFromString("#486B63")
        }
    }
}

function Select-AnnotationColor([System.Windows.Media.Color]$col, $activeBtn) {
    if (-not $script:ann) { return }
    $bc = $script:ann.BrushConv
    $script:ann.Color = $col
    if ($script:ann.Mode -eq "erase") { $script:ann.Mode = "pen" }
    foreach ($cb in @($script:ann.ColorGreen, $script:ann.ColorRed, $script:ann.ColorYellow, $script:ann.ColorBlue)) {
        $cb.BorderBrush = $bc.ConvertFromString($(if ($cb -eq $activeBtn) { "#FFFFFF" } else { "#3C5A54" }))
    }
    Update-AnnotationBrush
}

function Undo-AnnotationStroke {
    if ($script:ann -and $script:ann.Canvas -and $script:ann.Canvas.Strokes.Count -gt 0) {
        $script:ann.Canvas.Strokes.RemoveAt($script:ann.Canvas.Strokes.Count - 1)
    }
}

function New-MenuEntry([string]$header, [scriptblock]$action) {
    $mi = New-Object System.Windows.Controls.MenuItem
    $mi.Header = $header
    $mi.Add_Click($action)
    return $mi
}

$audioMenu = New-Object System.Windows.Controls.ContextMenu
$audioMenu.Items.Add((New-MenuEntry "Alternar Mudo / Som do Computador" { Toggle-SystemMute; Show-Toast "Áudio alternado (mudo/som)." })) | Out-Null
$audioMenu.Items.Add((New-MenuEntry "Abrir Mixer de Volume" { Start-Process "sndvol.exe"; Show-Toast "Mixer de volume aberto." })) | Out-Null
$audioMenu.Items.Add((New-MenuEntry "Configurações de Som e Microfone" { Start-Process "ms-settings:sound"; Show-Toast "Configurações de som abertas." })) | Out-Null

$toolsMenu = New-Object System.Windows.Controls.ContextMenu
$toolsMenu.Items.Add((New-MenuEntry "Anotar / Destacar na Tela (Quadro)" { Open-ScreenAnnotationOverlay })) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Capturar Tela Agora" { Capture-ScreenNow })) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Copiar Dados do PC (Nome, IP, Usuário)" { Copy-PcSupportSummary; Show-Toast "Dados do PC copiados para a área de transferência!" })) | Out-Null
$toolsMenu.Items.Add((New-Object System.Windows.Controls.Separator)) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Gerenciador de Tarefas" { Start-Process "taskmgr.exe" })) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Reiniciar Barra de Tarefas (Explorer)" {
    try {
        Stop-Process -Name "explorer" -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 350
        Start-Process "explorer.exe"
        Show-Toast "Explorer reiniciado!"
    } catch {}
})) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Impressoras e Scanners" { Start-Process "ms-settings:printers" })) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Conexões de Rede" { Start-Process "ncpa.cpl" })) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Limpar Arquivos Temporários do Usuário" {
    try {
        Get-ChildItem -Path $env:TEMP -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        Show-Toast "Arquivos temporários limpos com sucesso!"
    } catch { Show-Toast "Limpeza parcial concluída." }
})) | Out-Null
$toolsMenu.Items.Add((New-Object System.Windows.Controls.Separator)) | Out-Null
$toolsMenu.Items.Add((New-MenuEntry "Desconectar e Encerrar Suporte CRD" { Shutdown-SupportWidget $true })) | Out-Null

# Event Handlers
$HeaderDragBar.Add_MouseLeftButtonDown({
    try { $win.DragMove() } catch {}
})

$BtnClose.Add_Click({
    Shutdown-SupportWidget $true
})

$BtnCapture.Add_Click({ Capture-ScreenNow })

$BtnAudio.Add_Click({
    $audioMenu.PlacementTarget = $BtnAudio
    $audioMenu.IsOpen = $true
})

$BtnChat.Add_Click({
    if ($ChatPanel.Visibility -eq "Visible") {
        $ChatPanel.Visibility = "Collapsed"
    } else {
        $ChatPanel.Visibility = "Visible"
        $script:unreadCount = 0
        $ChatUnreadBadge.Visibility = "Collapsed"
        $ChatInput.Focus() | Out-Null
        Post-ClientAction "chat_opened" | Out-Null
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

$BtnAnnotate.Add_Click({ Open-ScreenAnnotationOverlay })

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
    Show-Toast "Dados do PC copiados!"
})

$BtnPointerInfo.Add_Click({
    Show-Toast "Controle ativo: $($cfg.technician) | $($cfg.hostname) ($($script:cachedLocalIp))"
})

# Optional headless preview PNG export mode (for visual verification only)
if ($RenderPreviewPath) {
    $win.Show()
    $win.Opacity = 1
    $win.UpdateLayout()
    $renderTimer = New-Object System.Windows.Threading.DispatcherTimer
    $renderTimer.Interval = [TimeSpan]::FromMilliseconds(220)
    $renderTimer.Add_Tick({
        $renderTimer.Stop()
        try {
            $win.UpdateLayout()
            $w = [int][Math]::Ceiling($win.ActualWidth)
            $h = [int][Math]::Ceiling($win.ActualHeight)
            $rtb = New-Object System.Windows.Media.Imaging.RenderTargetBitmap($w, $h, 96, 96, [System.Windows.Media.PixelFormats]::Pbgra32)
            $rtb.Render($win)
            $enc = New-Object System.Windows.Media.Imaging.PngBitmapEncoder
            $enc.Frames.Add([System.Windows.Media.Imaging.BitmapFrame]::Create($rtb))
            $fs = [System.IO.File]::Open($RenderPreviewPath, [System.IO.FileMode]::Create)
            $enc.Save($fs)
            $fs.Close()
        } catch {}
        Shutdown-SupportWidget $false
    })
    $renderTimer.Start()
    $app.Run() | Out-Null
    exit 0
}

# Live 1-second session elapsed timer (updates only while visible)
$clockTimer = New-Object System.Windows.Threading.DispatcherTimer
$clockTimer.Interval = [TimeSpan]::FromSeconds(1)
$clockTimer.Add_Tick({
    if ($script:isVisible) {
        $elapsed = (Get-Date) - $script:startTime
        $TimerPillText.Text = $elapsed.ToString('hh\:mm\:ss')
    }
})
$clockTimer.Start()

# Ultra-fast 150ms local KVM detector for INSTANT appear on 'Conectar' & fast vanish on 'Desconectar'
$kvmTimer = New-Object System.Windows.Threading.DispatcherTimer
$kvmTimer.Interval = [TimeSpan]::FromMilliseconds(150)
$kvmTimer.Add_Tick({
    $kvmNow = Test-LocalMeshKvmActive
    if ($kvmNow) {
        $script:sawLocalKvm = $true
        $script:noLocalKvmStreak = 0
        if (-not $script:isVisible -and -not $script:serverSuppressed) {
            Show-SupportWidget $true
        }
    } else {
        # Once disconnected, clear manual hide suppression so the next 'Conectar' pops up instantly again
        $script:serverSuppressed = $false
        if ($script:sawLocalKvm) {
            $script:noLocalKvmStreak++
            if ($script:noLocalKvmStreak -ge 6) {
                $script:sawLocalKvm = $false
                $script:noLocalKvmStreak = 0
                if ($script:isVisible -and -not $script:manualShowOverride) {
                    Hide-SupportWidget $true
                }
            }
        }
    }
})
$kvmTimer.Start()

# Server sync timer (chat messages, manual show/hide commands, & clean process exit when tab closes)
$pollTimer = New-Object System.Windows.Threading.DispatcherTimer
$pollTimer.Interval = [TimeSpan]::FromMilliseconds([Math]::Max(750, [int]$cfg.poll_interval_ms))
$pollTimer.Add_Tick({
    if (-not ($cfg.api_base_url -and $cfg.session_id -and $cfg.token)) { return }
    try {
        $qToken = [System.Uri]::EscapeDataString($cfg.token)
        $url = "$($cfg.api_base_url)/agents/support-overlay/client/$($cfg.session_id)/?token=$qToken&since=$($script:lastMsgId)"
        $res = Invoke-RestMethod -Uri $url -Method Get -TimeoutSec 3
        if (-not $res) { return }

        if ($res.status -eq "closed" -or $res.status -eq "disconnected_by_user") {
            Shutdown-SupportWidget $false
            return
        }

        $script:serverSuppressed = [bool]$res.suppressed
        if ($res.status -eq "standby") {
            if ($script:isVisible -and ($script:serverSuppressed -or -not (Test-LocalMeshKvmActive))) {
                Hide-SupportWidget $false
            }
        } elseif ($res.status -eq "active") {
            if ($res.mode -eq "manual") {
                $script:manualShowOverride = $true
            }
            if (-not $script:isVisible -and -not $script:serverSuppressed) {
                Show-SupportWidget $false
            }
        }

        if ($res.messages) {
            $gotTechMsg = $false
            foreach ($m in $res.messages) {
                $mid = [int]$m.id
                if ($mid -gt $script:lastMsgId) {
                    $script:lastMsgId = $mid
                    $localTs = Format-LocalChatTs $m
                    Add-ChatBubble ([string]$m.sender) ([string]$m.author) ([string]$m.text) $localTs
                    if ($m.sender -eq "tech") { $gotTechMsg = $true }
                }
            }
            if ($gotTechMsg) {
                if (-not $script:isVisible) {
                    $script:manualShowOverride = $true
                    Show-SupportWidget $false
                }
                if ($script:isCollapsed) {
                    $script:isCollapsed = $false
                    $CollapsedTab.Visibility = "Collapsed"
                    $ExpandedPanel.Visibility = "Visible"
                }
                if ($ChatPanel.Visibility -ne "Visible") {
                    $ChatPanel.Visibility = "Visible"
                    $script:unreadCount = 0
                    $ChatUnreadBadge.Visibility = "Collapsed"
                }
                try { [System.Media.SystemSounds]::Asterisk.Play() } catch {}
                Position-BottomRight
            }
        }
    } catch {}
})
$pollTimer.Start()

# Show immediately ONLY if KVM is already connected OR explicitly launched in active manual mode
if ($script:sawLocalKvm -or ($cfg.initial_state -eq "active" -and $cfg.launch_mode -eq "manual")) {
    Show-SupportWidget $false
}

$app.Run() | Out-Null
