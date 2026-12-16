package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"net"
	"net/url"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"syscall"
	"time"
	"unsafe"
)

// Pure Win32 GUI 1-Click Installer for Windows XP (x86 SP1/SP2/SP3 & x64 Edition SP2 / Server 2003).
// ZERO cmd.exe, ZERO .bat, ZERO .vbs, ZERO external tools required — works even on restricted medical/Philips consoles!

var (
	modKernel32 = syscall.NewLazyDLL("kernel32.dll")
	modUser32   = syscall.NewLazyDLL("user32.dll")
	modGdi32    = syscall.NewLazyDLL("gdi32.dll")
	modAdvapi32 = syscall.NewLazyDLL("advapi32.dll")

	procGetWindowsDirectoryW      = modKernel32.NewProc("GetWindowsDirectoryW")
	procGetCurrentProcess         = modKernel32.NewProc("GetCurrentProcess")
	procIsWow64Process            = modKernel32.NewProc("IsWow64Process")
	procCreateToolhelp32Snapshot  = modKernel32.NewProc("CreateToolhelp32Snapshot")
	procProcess32FirstW           = modKernel32.NewProc("Process32FirstW")
	procProcess32NextW            = modKernel32.NewProc("Process32NextW")
	procOpenProcess               = modKernel32.NewProc("OpenProcess")
	procTerminateProcess          = modKernel32.NewProc("TerminateProcess")
	procCloseHandle               = modKernel32.NewProc("CloseHandle")
	procCreateProcessW            = modKernel32.NewProc("CreateProcessW")
	procGetExitCodeProcess        = modKernel32.NewProc("GetExitCodeProcess")
	procWaitForSingleObject       = modKernel32.NewProc("WaitForSingleObject")

	procRegCreateKeyExW  = modAdvapi32.NewProc("RegCreateKeyExW")
	procRegSetValueExW   = modAdvapi32.NewProc("RegSetValueExW")
	procRegOpenKeyExW    = modAdvapi32.NewProc("RegOpenKeyExW")
	procRegQueryValueExW = modAdvapi32.NewProc("RegQueryValueExW")
	procRegCloseKey      = modAdvapi32.NewProc("RegCloseKey")

	procRegisterClassExW = modUser32.NewProc("RegisterClassExW")
	procCreateWindowExW  = modUser32.NewProc("CreateWindowExW")
	procDefWindowProcW   = modUser32.NewProc("DefWindowProcW")
	procGetMessageW      = modUser32.NewProc("GetMessageW")
	procTranslateMessage = modUser32.NewProc("TranslateMessage")
	procDispatchMessageW = modUser32.NewProc("DispatchMessageW")
	procPostQuitMessage  = modUser32.NewProc("PostQuitMessage")
	procPostMessageW     = modUser32.NewProc("PostMessageW")
	procSendMessageW     = modUser32.NewProc("SendMessageW")
	procSetWindowTextW   = modUser32.NewProc("SetWindowTextW")
	procShowWindow       = modUser32.NewProc("ShowWindow")
	procUpdateWindow     = modUser32.NewProc("UpdateWindow")
	procDestroyWindow    = modUser32.NewProc("DestroyWindow")
	procEnableWindow     = modUser32.NewProc("EnableWindow")
	procMessageBoxW      = modUser32.NewProc("MessageBoxW")
	procGetSystemMetrics = modUser32.NewProc("GetSystemMetrics")
	procLoadCursorW      = modUser32.NewProc("LoadCursorW")

	procCreateFontW    = modGdi32.NewProc("CreateFontW")
	procGetStockObject = modGdi32.NewProc("GetStockObject")
)

const (
	hkeyCurrentUser  = uintptr(0x80000001)
	hkeyLocalMachine = uintptr(0x80000002)
	keyWrite         = 0x20006
	keyRead          = 0x20019
	keyWow6464Key    = 0x0100
	keyWow6432Key    = 0x0200
	regSZ            = 1

	th32csSnapProcess = 0x00000002
	processTerminate  = 0x0001
	processQueryInfo  = 0x0400
	stillActive       = 259
	createNoWindow    = 0x08000000
	detachedProcess   = 0x00000008

	wsOverlapped  = 0x00000000
	wsCaption     = 0x00C00000
	wsSysMenu     = 0x00080000
	wsMinimizeBox = 0x00020000
	wsVisible     = 0x10000000
	wsChild       = 0x40000000
	wsVScroll     = 0x00200000
	wsBorder      = 0x00800000
	wsTabStop     = 0x00010000
	esMultiline   = 0x0004
	esReadOnly    = 0x0800
	esAutoVScroll = 0x0040
	bsPushButton  = 0x0000
	bsDefPushBtn  = 0x0001

	wmDestroy   = 0x0002
	wmCommand   = 0x0111
	wmSetFont   = 0x0030
	wmUserLog   = 0x0400 + 101
	wmUserDone  = 0x0400 + 102
	emSetSel    = 0x00B1
	emReplace   = 0x00C2
	swShow      = 5
	colorWindow = 5
	idcArrow    = 32512
	idBtnClose  = 1001
)

type processEntry32W struct {
	dwSize              uint32
	cntUsage            uint32
	th32ProcessID       uint32
	th32DefaultHeapID   uintptr
	th32ModuleID        uint32
	cntThreads          uint32
	th32ParentProcessID uint32
	pcPriClassBase      int32
	dwFlags             uint32
	szExeFile           [260]uint16
}

type startupInfoW struct {
	cb              uint32
	lpReserved      *uint16
	lpDesktop       *uint16
	lpTitle         *uint16
	dwX             uint32
	dwY             uint32
	dwXSize         uint32
	dwYSize         uint32
	dwXCountChars   uint32
	dwYCountChars   uint32
	dwFillAttribute uint32
	dwFlags         uint32
	wShowWindow     uint16
	cbReserved2     uint16
	lpReserved2     *byte
	hStdInput       uintptr
	hStdOutput      uintptr
	hStdError       uintptr
}

type processInformation struct {
	hProcess    uintptr
	hThread     uintptr
	dwProcessId uint32
	dwThreadId  uint32
}

type wndClassExW struct {
	cbSize        uint32
	style         uint32
	lpfnWndProc   uintptr
	cbClsExtra    int32
	cbWndExtra    int32
	hInstance     uintptr
	hIcon         uintptr
	hCursor       uintptr
	hbrBackground uintptr
	lpszMenuName  *uint16
	lpszClassName *uint16
	hIconSm       uintptr
}

type msgWin32 struct {
	hwnd    uintptr
	message uint32
	wParam  uintptr
	lParam  uintptr
	time    uint32
	ptX     int32
	ptY     int32
}

type installerConfig struct {
	APIURL     string `json:"api_url"`
	FallbackIP string `json:"fallback_ip,omitempty"`
	SiteID     int    `json:"site_id,omitempty"`
}

var (
	uiMu        sync.Mutex
	mainHwnd    uintptr
	statusHwnd  uintptr
	editHwnd    uintptr
	closeHwnd   uintptr
	logLinesBuf []string
	fullLogText string
	finalStatus string
)

func utf16Ptr(s string) *uint16 {
	p, _ := syscall.UTF16PtrFromString(s)
	return p
}

func appendLog(line string) {
	uiMu.Lock()
	logLinesBuf = append(logLinesBuf, line)
	fullLogText = strings.Join(logLinesBuf, "\r\n")
	hwnd := mainHwnd
	uiMu.Unlock()
	if hwnd != 0 {
		procPostMessageW.Call(hwnd, wmUserLog, 0, 0)
	}
}

func setFinalUI(banner string) {
	uiMu.Lock()
	finalStatus = banner
	hwnd := mainHwnd
	uiMu.Unlock()
	if hwnd != 0 {
		procPostMessageW.Call(hwnd, wmUserDone, 0, 0)
	}
}

func is64BitOS() bool {
	if runtime.GOARCH == "amd64" {
		return true
	}
	if err := procIsWow64Process.Find(); err != nil {
		return false
	}
	hProc, _, _ := procGetCurrentProcess.Call()
	var wow64 int32
	r, _, _ := procIsWow64Process.Call(hProc, uintptr(unsafe.Pointer(&wow64)))
	return r != 0 && wow64 != 0
}

func getSystemDrive() string {
	buf := make([]uint16, 260)
	n, _, _ := procGetWindowsDirectoryW.Call(uintptr(unsafe.Pointer(&buf[0])), uintptr(len(buf)))
	if n >= 2 {
		winDir := syscall.UTF16ToString(buf[:n])
		if len(winDir) >= 2 && winDir[1] == ':' {
			return strings.ToUpper(winDir[:2])
		}
	}
	if drv := strings.TrimSpace(os.Getenv("SystemDrive")); len(drv) >= 2 && drv[1] == ':' {
		return strings.ToUpper(drv[:2])
	}
	return "C:"
}

func readRegSZ(root uintptr, subKey, valName string, extraFlags uintptr) string {
	var hKey uintptr
	r1, _, _ := procRegOpenKeyExW.Call(
		root,
		uintptr(unsafe.Pointer(utf16Ptr(subKey))),
		0,
		keyRead|extraFlags,
		uintptr(unsafe.Pointer(&hKey)),
	)
	if r1 != 0 {
		return ""
	}
	defer procRegCloseKey.Call(hKey)
	buf := make([]uint16, 256)
	bufBytes := uint32(len(buf) * 2)
	var vtype uint32
	r2, _, _ := procRegQueryValueExW.Call(
		hKey,
		uintptr(unsafe.Pointer(utf16Ptr(valName))),
		0,
		uintptr(unsafe.Pointer(&vtype)),
		uintptr(unsafe.Pointer(&buf[0])),
		uintptr(unsafe.Pointer(&bufBytes)),
	)
	if r2 != 0 {
		return ""
	}
	return strings.TrimSpace(syscall.UTF16ToString(buf))
}

func writeRegRun(root uintptr, valName, valData string, extraFlags uintptr) bool {
	var hKey uintptr
	var disp uint32
	subKey := `SOFTWARE\Microsoft\Windows\CurrentVersion\Run`
	r1, _, _ := procRegCreateKeyExW.Call(
		root,
		uintptr(unsafe.Pointer(utf16Ptr(subKey))),
		0,
		0,
		0,
		keyWrite|extraFlags,
		0,
		uintptr(unsafe.Pointer(&hKey)),
		uintptr(unsafe.Pointer(&disp)),
	)
	if r1 != 0 {
		return false
	}
	defer procRegCloseKey.Call(hKey)
	u16, _ := syscall.UTF16FromString(valData)
	r2, _, _ := procRegSetValueExW.Call(
		hKey,
		uintptr(unsafe.Pointer(utf16Ptr(valName))),
		0,
		regSZ,
		uintptr(unsafe.Pointer(&u16[0])),
		uintptr(len(u16)*2),
	)
	return r2 == 0
}

func killProcessByName(targetName string) int {
	killed := 0
	snap, _, _ := procCreateToolhelp32Snapshot.Call(th32csSnapProcess, 0)
	if snap == 0 || snap == ^uintptr(0) {
		return 0
	}
	defer procCloseHandle.Call(snap)

	var pe processEntry32W
	pe.dwSize = uint32(unsafe.Sizeof(pe))
	r, _, _ := procProcess32FirstW.Call(snap, uintptr(unsafe.Pointer(&pe)))
	for r != 0 {
		name := syscall.UTF16ToString(pe.szExeFile[:])
		if strings.EqualFold(name, targetName) {
			hProc, _, _ := procOpenProcess.Call(processTerminate, 0, uintptr(pe.th32ProcessID))
			if hProc != 0 {
				procTerminateProcess.Call(hProc, 0)
				procWaitForSingleObject.Call(hProc, 1500)
				procCloseHandle.Call(hProc)
				killed++
			}
		}
		r, _, _ = procProcess32NextW.Call(snap, uintptr(unsafe.Pointer(&pe)))
	}
	return killed
}

func copyFile(src, dst string) error {
	in, err := os.Open(src)
	if err != nil {
		return err
	}
	defer in.Close()
	out, err := os.OpenFile(dst, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0755)
	if err != nil {
		return err
	}
	defer out.Close()
	if _, err := io.Copy(out, in); err != nil {
		return err
	}
	return out.Sync()
}

func isDirWritable(dir string) bool {
	if err := os.MkdirAll(dir, 0755); err != nil {
		return false
	}
	probe := filepath.Join(dir, "_crd_write_test.tmp")
	if err := ioutil.WriteFile(probe, []byte("ok"), 0644); err != nil {
		return false
	}
	os.Remove(probe)
	return true
}

func pickInstallDir(sysDrive string) string {
	candidates := []string{
		filepath.Join(sysDrive+`\`, "SuporteCRD-XP"),
	}
	if allUsers := strings.TrimSpace(os.Getenv("ALLUSERSPROFILE")); allUsers != "" {
		candidates = append(candidates, filepath.Join(allUsers, "Application Data", "SuporteCRD-XP"))
	}
	if appData := strings.TrimSpace(os.Getenv("APPDATA")); appData != "" {
		candidates = append(candidates, filepath.Join(appData, "SuporteCRD-XP"))
	}
	if tmp := strings.TrimSpace(os.Getenv("TEMP")); tmp != "" {
		candidates = append(candidates, filepath.Join(tmp, "SuporteCRD-XP"))
	}
	for _, d := range candidates {
		if isDirWritable(d) {
			return d
		}
	}
	return filepath.Join(sysDrive+`\`, "SuporteCRD-XP")
}

func startDetachedProcess(exePath, workDir string) (uintptr, error) {
	cmdLine := fmt.Sprintf(`"%s"`, exePath)
	cmdU16, err := syscall.UTF16FromString(cmdLine)
	if err != nil {
		return 0, err
	}
	var si startupInfoW
	si.cb = uint32(unsafe.Sizeof(si))
	var pi processInformation
	r, _, callErr := procCreateProcessW.Call(
		uintptr(unsafe.Pointer(utf16Ptr(exePath))),
		uintptr(unsafe.Pointer(&cmdU16[0])),
		0,
		0,
		0,
		createNoWindow|detachedProcess,
		0,
		uintptr(unsafe.Pointer(utf16Ptr(workDir))),
		uintptr(unsafe.Pointer(&si)),
		uintptr(unsafe.Pointer(&pi)),
	)
	if r == 0 {
		return 0, fmt.Errorf("CreateProcessW falhou: %v", callErr)
	}
	procCloseHandle.Call(pi.hThread)
	return pi.hProcess, nil
}

func runSilentTool(appPath, args string, timeoutMs uint32) {
	cmdLine := fmt.Sprintf(`"%s" %s`, appPath, args)
	cmdU16, err := syscall.UTF16FromString(cmdLine)
	if err != nil {
		return
	}
	var si startupInfoW
	si.cb = uint32(unsafe.Sizeof(si))
	var pi processInformation
	r, _, _ := procCreateProcessW.Call(
		0,
		uintptr(unsafe.Pointer(&cmdU16[0])),
		0,
		0,
		0,
		createNoWindow,
		0,
		0,
		uintptr(unsafe.Pointer(&si)),
		uintptr(unsafe.Pointer(&pi)),
	)
	if r != 0 {
		procWaitForSingleObject.Call(pi.hProcess, uintptr(timeoutMs))
		procCloseHandle.Call(pi.hThread)
		procCloseHandle.Call(pi.hProcess)
	}
}

func getLocalIPsText() string {
	var ips []string
	ifaces, err := net.Interfaces()
	if err == nil {
		for _, iface := range ifaces {
			if (iface.Flags&net.FlagUp) == 0 || (iface.Flags&net.FlagLoopback) != 0 {
				continue
			}
			addrs, _ := iface.Addrs()
			for _, a := range addrs {
				if ipNet, ok := a.(*net.IPNet); ok && ipNet.IP.To4() != nil {
					ips = append(ips, ipNet.IP.String())
				}
			}
		}
	}
	if len(ips) == 0 {
		return "(nenhum IPv4 ativo detectado)"
	}
	return strings.Join(ips, ", ")
}

func checkConnectivity(apiURL, fallbackIP string) string {
	u, err := url.Parse(apiURL)
	if err != nil || u.Host == "" {
		return "URL invalida no config.json"
	}
	host := u.Host
	port := "443"
	if h, p, spErr := net.SplitHostPort(host); spErr == nil {
		host, port = h, p
	}
	dialer := &net.Dialer{Timeout: 4 * time.Second}
	if c, dErr := dialer.Dial("tcp", net.JoinHostPort(host, port)); dErr == nil {
		c.Close()
		return "OK (DNS + TCP " + host + ":" + port + " alcancavel)"
	} else {
		if fallbackIP != "" {
			if c2, fbErr := dialer.Dial("tcp", net.JoinHostPort(fallbackIP, port)); fbErr == nil {
				c2.Close()
				return "OK via rota LAN direta (" + fallbackIP + ":" + port + "; DNS externo ausente)"
			} else {
				return "BLOQUEADO: DNS falhou (" + dErr.Error() + ") e LAN " + fallbackIP + ":" + port + " falhou (" + fbErr.Error() + ")"
			}
		}
		return "FALHA DE REDE: " + dErr.Error()
	}
}

func runInstallation() {
	exePath, _ := os.Executable()
	exeDir := filepath.Dir(exePath)
	srcDir := filepath.Join(exeDir, "dados")
	if _, err := os.Stat(filepath.Join(srcDir, "config.json")); err != nil {
		srcDir = exeDir
	}

	is64 := is64BitOS()
	archLabel := "32-bit (x86)"
	regFlag := uintptr(0)
	if is64 {
		archLabel = "64-bit (x64)"
		regFlag = keyWow6464Key
	}

	prod := readRegSZ(hkeyLocalMachine, `SOFTWARE\Microsoft\Windows NT\CurrentVersion`, "ProductName", regFlag)
	csd := readRegSZ(hkeyLocalMachine, `SOFTWARE\Microsoft\Windows NT\CurrentVersion`, "CSDVersion", regFlag)
	build := readRegSZ(hkeyLocalMachine, `SOFTWARE\Microsoft\Windows NT\CurrentVersion`, "CurrentBuildNumber", regFlag)
	if prod == "" {
		prod = readRegSZ(hkeyLocalMachine, `SOFTWARE\Microsoft\Windows NT\CurrentVersion`, "ProductName", 0)
	}
	host, _ := os.Hostname()
	sysDrive := getSystemDrive()

	appendLog("==============================================================")
	appendLog("  SUPORTE CRD - INSTALADOR NATIVO WINDOWS XP (SEM CMD/BAT)")
	appendLog("==============================================================")
	appendLog(fmt.Sprintf("Computador : %s  |  Usuario: %s", host, os.Getenv("USERNAME")))
	appendLog(fmt.Sprintf("Sistema    : %s %s (Build %s) - %s", prod, csd, build, archLabel))
	appendLog(fmt.Sprintf("Particao   : %s  |  IPs locais: %s", sysDrive, getLocalIPsText()))
	appendLog(fmt.Sprintf("Origem     : %s", srcDir))
	appendLog("")

	cfgSrc := filepath.Join(srcDir, "config.json")
	cfgBytes, err := ioutil.ReadFile(cfgSrc)
	if err != nil {
		appendLog("[ERRO] config.json nao encontrado em: " + cfgSrc)
		savePenDriveLog(srcDir)
		setFinalUI("ERRO: config.json nao encontrado no pen drive.")
		return
	}
	cfgBytes = bytes.TrimPrefix(cfgBytes, []byte{0xEF, 0xBB, 0xBF})
	var cfg installerConfig
	_ = json.Unmarshal(cfgBytes, &cfg)

	binX86 := filepath.Join(srcDir, "SuporteCRD-XP.exe")
	binX64 := filepath.Join(srcDir, "SuporteCRD-XP-x64.exe")
	chosenBin := binX86
	chosenArch := "x86 (32-bit)"
	if is64 {
		if fi, sErr := os.Stat(binX64); sErr == nil && fi.Size() > 100000 {
			chosenBin = binX64
			chosenArch = "x64 (64-bit nativo XP Pro x64)"
		}
	}
	if _, sErr := os.Stat(chosenBin); sErr != nil {
		appendLog("[ERRO] Binario do agente nao encontrado: " + chosenBin)
		savePenDriveLog(srcDir)
		setFinalUI("ERRO: Binario SuporteCRD-XP.exe ausente no pen drive.")
		return
	}

	appendLog("[1/6] Verificando conectividade com o servidor Tactical RMM...")
	netStatus := checkConnectivity(cfg.APIURL, cfg.FallbackIP)
	appendLog("      Rede: " + netStatus)

	appendLog("[2/6] Encerrando instancia anterior do SuporteCRD-XP (sem tocar outros apps)...")
	killed := killProcessByName("SuporteCRD-XP.exe")
	if killed > 0 {
		appendLog(fmt.Sprintf("      %d instancia(s) anterior(es) encerrada(s).", killed))
		time.Sleep(1200 * time.Millisecond)
	} else {
		appendLog("      Nenhuma instancia anterior em execucao.")
	}

	appendLog("[3/6] Preparando pasta de instalacao em " + sysDrive + "...")
	dstDir := pickInstallDir(sysDrive)
	appendLog("      Pasta destino: " + dstDir)
	dstExe := filepath.Join(dstDir, "SuporteCRD-XP.exe")
	dstCfg := filepath.Join(dstDir, "config.json")
	dstLog := filepath.Join(dstDir, "agent.log")
	os.Remove(dstLog)

	appendLog("[4/6] Copiando agente (" + chosenArch + ") e configuracao...")
	if err := copyFile(chosenBin, dstExe); err != nil {
		appendLog("[ERRO] Falha ao copiar binario para " + dstExe + ": " + err.Error())
		savePenDriveLog(srcDir)
		setFinalUI("ERRO ao copiar agente para o disco.")
		return
	}
	if err := copyFile(cfgSrc, dstCfg); err != nil {
		appendLog("[ERRO] Falha ao copiar config.json: " + err.Error())
		savePenDriveLog(srcDir)
		setFinalUI("ERRO ao copiar config.json.")
		return
	}

	appendLog("[5/6] Configurando inicio automatico (Registro Win32 nativo)...")
	runVal := fmt.Sprintf(`"%s"`, dstExe)
	okHKLM := writeRegRun(hkeyLocalMachine, "SuporteCRD_XP", runVal, regFlag)
	if is64 {
		// Also write 32-bit view just in case, or keep clean
		_ = writeRegRun(hkeyLocalMachine, "SuporteCRD_XP", runVal, keyWow6432Key)
	}
	okHKCU := writeRegRun(hkeyCurrentUser, "SuporteCRD_XP", runVal, 0)
	appendLog(fmt.Sprintf("      Autorun: HKLM=%v  HKCU=%v", okHKLM, okHKCU))

	// Silently add Windows Firewall allow rule for this binary only (non-invasive, ignored if disabled)
	netshPath := filepath.Join(sysDrive+`\`, "WINDOWS", "system32", "netsh.exe")
	if _, err := os.Stat(netshPath); err == nil {
		runSilentTool(netshPath, fmt.Sprintf(`firewall add allowedprogram "%s" "Suporte CRD XP" ENABLE`, dstExe), 3000)
	}

	appendLog("[6/6] Iniciando SuporteCRD-XP.exe e confirmando conexao ONLINE...")
	hProc, err := startDetachedProcess(dstExe, dstDir)
	if err != nil {
		appendLog("[AVISO] Falha ao iniciar " + chosenArch + ": " + err.Error())
	} else {
		time.Sleep(900 * time.Millisecond)
		var exitCode uint32
		procGetExitCodeProcess.Call(hProc, uintptr(unsafe.Pointer(&exitCode)))
		procCloseHandle.Call(hProc)
		if exitCode != stillActive && is64 && chosenBin == binX64 {
			if _, fErr := os.Stat(binX86); fErr == nil {
				appendLog(fmt.Sprintf("      Binario x64 encerrou (cod %d); alternando automaticamente para x86 WOW64...", exitCode))
				if copyFile(binX86, dstExe) == nil {
					if h2, e2 := startDetachedProcess(dstExe, dstDir); e2 == nil {
						procCloseHandle.Call(h2)
					}
				}
			}
		}
	}

	registered := false
	var lastLogContent string
	deadline := time.Now().Add(15 * time.Second)
	for time.Now().Before(deadline) {
		if raw, rErr := ioutil.ReadFile(dstLog); rErr == nil && len(raw) > 0 {
			lastLogContent = strings.TrimSpace(string(raw))
			low := strings.ToLower(lastLogContent)
			if strings.Contains(low, "registrado com sucesso") || strings.Contains(low, "online no painel") {
				registered = true
				break
			}
		}
		time.Sleep(1 * time.Second)
	}

	appendLog("")
	appendLog("--- Log do Agente (" + dstLog + ") ---")
	if lastLogContent != "" {
		for _, ln := range strings.Split(strings.Replace(lastLogContent, "\r\n", "\n", -1), "\n") {
			appendLog("  " + ln)
		}
	} else {
		appendLog("  (agent.log ainda vazio - verifique rede/permissao da maquina)")
	}
	appendLog("")

	if registered {
		appendLog("==============================================================")
		appendLog("  SUCESSO! MAQUINA REGISTRADA E ONLINE NO SUPORTE CRD!")
		appendLog("  Ja pode clicar em Fechar e remover o pen drive com seguranca.")
		appendLog("==============================================================")
		savePenDriveLog(srcDir)
		setFinalUI("SUCESSO! Maquina ONLINE no Suporte CRD. Pode remover o pen drive.")
	} else {
		appendLog("==============================================================")
		appendLog("  AGENTE INSTALADO EM: " + dstDir)
		appendLog("  NAO CONFIRMOU ONLINE EM 15s (verifique linha 'Rede:' acima).")
		appendLog("  Log completo salvo no pen drive em dados\\ULTIMA_INSTALACAO_LOG.txt")
		appendLog("==============================================================")
		savePenDriveLog(srcDir)
		setFinalUI("Instalado, mas sem confirmacao ONLINE. Veja o diagnostico abaixo.")
	}
}

func savePenDriveLog(srcDir string) {
	uiMu.Lock()
	txt := fullLogText
	uiMu.Unlock()
	_ = ioutil.WriteFile(filepath.Join(srcDir, "ULTIMA_INSTALACAO_LOG.txt"), []byte(txt+"\r\n"), 0644)
}

func wndProc(hwnd uintptr, msg uint32, wParam, lParam uintptr) uintptr {
	switch msg {
	case wmUserLog:
		uiMu.Lock()
		txt := fullLogText
		uiMu.Unlock()
		if editHwnd != 0 {
			procSetWindowTextW.Call(editHwnd, uintptr(unsafe.Pointer(utf16Ptr(txt))))
		}
		return 0
	case wmUserDone:
		uiMu.Lock()
		st := finalStatus
		txt := fullLogText
		uiMu.Unlock()
		if editHwnd != 0 {
			procSetWindowTextW.Call(editHwnd, uintptr(unsafe.Pointer(utf16Ptr(txt))))
		}
		if statusHwnd != 0 {
			procSetWindowTextW.Call(statusHwnd, uintptr(unsafe.Pointer(utf16Ptr(st))))
		}
		if closeHwnd != 0 {
			procEnableWindow.Call(closeHwnd, 1)
			procSetWindowTextW.Call(closeHwnd, uintptr(unsafe.Pointer(utf16Ptr("Fechar (OK)"))))
		}
		return 0
	case wmCommand:
		if (wParam & 0xFFFF) == idBtnClose {
			procDestroyWindow.Call(hwnd)
			return 0
		}
	case wmDestroy:
		procPostQuitMessage.Call(0)
		return 0
	}
	ret, _, _ := procDefWindowProcW.Call(hwnd, uintptr(msg), wParam, lParam)
	return ret
}

func main() {
	runtime.LockOSThread()

	className := utf16Ptr("SuporteCRDXPInstallerWnd")
	hCursor, _, _ := procLoadCursorW.Call(0, idcArrow)
	var wc wndClassExW
	wc.cbSize = uint32(unsafe.Sizeof(wc))
	wc.lpfnWndProc = syscall.NewCallback(wndProc)
	wc.hCursor = hCursor
	wc.hbrBackground = colorWindow + 1
	wc.lpszClassName = className
	procRegisterClassExW.Call(uintptr(unsafe.Pointer(&wc)))

	winW, winH := 680, 470
	scrW, _, _ := procGetSystemMetrics.Call(0)
	scrH, _, _ := procGetSystemMetrics.Call(1)
	x := (int(scrW) - winW) / 2
	y := (int(scrH) - winH) / 2
	if x < 20 {
		x = 20
	}
	if y < 20 {
		y = 20
	}

	hwnd, _, _ := procCreateWindowExW.Call(
		0,
		uintptr(unsafe.Pointer(className)),
		uintptr(unsafe.Pointer(utf16Ptr("Instalador Suporte CRD - Windows XP (x86 / x64)"))),
		wsOverlapped|wsCaption|wsSysMenu|wsMinimizeBox|wsVisible,
		uintptr(x), uintptr(y), uintptr(winW), uintptr(winH),
		0, 0, 0, 0,
	)
	if hwnd == 0 {
		// Ultra-safe fallback: run installation and display native MessageBoxW
		runInstallation()
		uiMu.Lock()
		txt := fullLogText
		uiMu.Unlock()
		procMessageBoxW.Call(
			0,
			uintptr(unsafe.Pointer(utf16Ptr(txt))),
			uintptr(unsafe.Pointer(utf16Ptr("Suporte CRD - Instalador Windows XP"))),
			0x00000040,
		)
		return
	}
	mainHwnd = hwnd

	fontUI, _, _ := procCreateFontW.Call(
		uintptr(uint32(^uint32(15)+1)), 0, 0, 0, 700, 0, 0, 0, 0, 0, 0, 0, 0,
		uintptr(unsafe.Pointer(utf16Ptr("Tahoma"))),
	)
	fontMono, _, _ := procCreateFontW.Call(
		uintptr(uint32(^uint32(13)+1)), 0, 0, 0, 400, 0, 0, 0, 0, 0, 0, 0, 0,
		uintptr(unsafe.Pointer(utf16Ptr("Courier New"))),
	)

	statusHwnd, _, _ = procCreateWindowExW.Call(
		0,
		uintptr(unsafe.Pointer(utf16Ptr("STATIC"))),
		uintptr(unsafe.Pointer(utf16Ptr("Instalando Agente Suporte CRD... Aguarde alguns segundos."))),
		wsChild|wsVisible,
		14, 12, uintptr(winW-36), 24,
		hwnd, 0, 0, 0,
	)
	if fontUI != 0 {
		procSendMessageW.Call(statusHwnd, wmSetFont, fontUI, 1)
	}

	editHwnd, _, _ = procCreateWindowExW.Call(
		0x00000200, // WS_EX_CLIENTEDGE
		uintptr(unsafe.Pointer(utf16Ptr("EDIT"))),
		uintptr(unsafe.Pointer(utf16Ptr("Iniciando instalador nativo Win32...\r\n"))),
		wsChild|wsVisible|wsVScroll|wsBorder|esMultiline|esReadOnly|esAutoVScroll,
		14, 42, uintptr(winW-36), uintptr(winH-128),
		hwnd, 0, 0, 0,
	)
	if fontMono != 0 {
		procSendMessageW.Call(editHwnd, wmSetFont, fontMono, 1)
	}

	closeHwnd, _, _ = procCreateWindowExW.Call(
		0,
		uintptr(unsafe.Pointer(utf16Ptr("BUTTON"))),
		uintptr(unsafe.Pointer(utf16Ptr("Aguarde..."))),
		wsChild|wsVisible|wsTabStop|bsDefPushBtn,
		uintptr(winW-166), uintptr(winH-74), 144, 30,
		hwnd, idBtnClose, 0, 0,
	)
	if fontUI != 0 {
		procSendMessageW.Call(closeHwnd, wmSetFont, fontUI, 1)
	}
	procEnableWindow.Call(closeHwnd, 0)

	procShowWindow.Call(hwnd, swShow)
	procUpdateWindow.Call(hwnd)

	go runInstallation()

	var m msgWin32
	for {
		ret, _, _ := procGetMessageW.Call(uintptr(unsafe.Pointer(&m)), 0, 0, 0)
		if int32(ret) <= 0 {
			break
		}
		procTranslateMessage.Call(uintptr(unsafe.Pointer(&m)))
		procDispatchMessageW.Call(uintptr(unsafe.Pointer(&m)))
	}
}
