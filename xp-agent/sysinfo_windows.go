package main

import (
	"fmt"
	"net"
	"os"
	"runtime"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

var (
	modKernel32             = syscall.NewLazyDLL("kernel32.dll")
	modAdvapi32             = syscall.NewLazyDLL("advapi32.dll")
	procGlobalMemoryStatus  = modKernel32.NewProc("GlobalMemoryStatusEx")
	procGetDiskFreeSpaceExW = modKernel32.NewProc("GetDiskFreeSpaceExW")
	procGetTickCount        = modKernel32.NewProc("GetTickCount")
	procGetVersionExW       = modKernel32.NewProc("GetVersionExW")
	procCreateMutexW        = modKernel32.NewProc("CreateMutexW")
	procGetUserNameW        = modAdvapi32.NewProc("GetUserNameW")
	procRegOpenKeyExW       = modAdvapi32.NewProc("RegOpenKeyExW")
	procRegQueryValueExW    = modAdvapi32.NewProc("RegQueryValueExW")
	procRegCloseKey         = modAdvapi32.NewProc("RegCloseKey")
)

type memoryStatusEx struct {
	dwLength                uint32
	dwMemoryLoad            uint32
	ullTotalPhys            uint64
	ullAvailPhys            uint64
	ullTotalPageFile        uint64
	ullAvailPageFile        uint64
	ullTotalVirtual         uint64
	ullAvailVirtual         uint64
	ullAvailExtendedVirtual uint64
}

type osVersionInfoExW struct {
	dwOSVersionInfoSize uint32
	dwMajorVersion      uint32
	dwMinorVersion      uint32
	dwBuildNumber       uint32
	dwPlatformId        uint32
	szCSDVersion        [128]uint16
	wServicePackMajor   uint16
	wServicePackMinor   uint16
	wSuiteMask          uint16
	wProductType        byte
	wReserved           byte
}

type DiskTelemetry struct {
	Device  string `json:"device"`
	FSType  string `json:"fstype"`
	Total   string `json:"total"`
	Used    string `json:"used"`
	Free    string `json:"free"`
	Percent int    `json:"percent"`
}

type SystemTelemetry struct {
	Hostname         string          `json:"hostname"`
	OperatingSystem  string          `json:"operating_system"`
	LoggedInUser     string          `json:"logged_in_username"`
	LocalIPs         []string        `json:"local_ips"`
	TotalRAMGB       int             `json:"total_ram"`
	RAMUsagePct      int             `json:"ram_percent"`
	BootTime         int64           `json:"boot_time"`
	CPUName          string          `json:"cpu_name"`
	CPUCores         int             `json:"cpu_cores"`
	Manufacturer     string          `json:"manufacturer"`
	Model            string          `json:"model"`
	Disks            []DiskTelemetry `json:"disks"`
	ScreenWidth      int             `json:"screen_width"`
	ScreenHeight     int             `json:"screen_height"`
}

func acquireSingleInstanceMutex(name string) bool {
	ptr, err := syscall.UTF16PtrFromString(name)
	if err != nil {
		return true
	}
	h, _, callErr := procCreateMutexW.Call(0, 0, uintptr(unsafe.Pointer(ptr)))
	if h == 0 {
		return true
	}
	// ERROR_ALREADY_EXISTS == 183
	if callErr == syscall.Errno(183) {
		return false
	}
	return true
}

func readRegString(root syscall.Handle, subKey, valName string) string {
	subPtr, err := syscall.UTF16PtrFromString(subKey)
	if err != nil {
		return ""
	}
	var hKey syscall.Handle
	// KEY_READ == 0x20019
	r1, _, _ := procRegOpenKeyExW.Call(
		uintptr(root),
		uintptr(unsafe.Pointer(subPtr)),
		0,
		0x20019,
		uintptr(unsafe.Pointer(&hKey)),
	)
	if r1 != 0 {
		return ""
	}
	defer procRegCloseKey.Call(uintptr(hKey))

	valPtr, err := syscall.UTF16PtrFromString(valName)
	if err != nil {
		return ""
	}
	buf := make([]uint16, 256)
	bufLen := uint32(len(buf) * 2)
	var valType uint32
	r2, _, _ := procRegQueryValueExW.Call(
		uintptr(hKey),
		uintptr(unsafe.Pointer(valPtr)),
		0,
		uintptr(unsafe.Pointer(&valType)),
		uintptr(unsafe.Pointer(&buf[0])),
		uintptr(unsafe.Pointer(&bufLen)),
	)
	if r2 != 0 {
		return ""
	}
	return strings.TrimSpace(syscall.UTF16ToString(buf))
}

func getOSDescription() string {
	// Prefer registry ProductName + CSDVersion (accurate across XP, 2003, 7, 10, 11)
	const hklm = syscall.Handle(0x80000002)
	prod := readRegString(hklm, `SOFTWARE\Microsoft\Windows NT\CurrentVersion`, "ProductName")
	csd := readRegString(hklm, `SOFTWARE\Microsoft\Windows NT\CurrentVersion`, "CSDVersion")
	build := readRegString(hklm, `SOFTWARE\Microsoft\Windows NT\CurrentVersion`, "CurrentBuildNumber")

	if prod == "" {
		var vi osVersionInfoExW
		vi.dwOSVersionInfoSize = uint32(unsafe.Sizeof(vi))
		r, _, _ := procGetVersionExW.Call(uintptr(unsafe.Pointer(&vi)))
		if r != 0 {
			csd = strings.TrimSpace(syscall.UTF16ToString(vi.szCSDVersion[:]))
			build = fmt.Sprintf("%d", vi.dwBuildNumber)
			if vi.dwMajorVersion == 5 && vi.dwMinorVersion == 1 {
				prod = "Microsoft Windows XP"
			} else if vi.dwMajorVersion == 5 && vi.dwMinorVersion == 2 {
				prod = "Microsoft Windows Server 2003 / XP x64"
			} else {
				prod = fmt.Sprintf("Microsoft Windows %d.%d", vi.dwMajorVersion, vi.dwMinorVersion)
			}
		} else {
			prod = "Microsoft Windows XP"
		}
	}

	parts := []string{prod}
	if csd != "" && !strings.Contains(strings.ToLower(prod), strings.ToLower(csd)) {
		parts = append(parts, csd)
	}
	archBits := "32-bit"
	if runtime.GOARCH == "amd64" {
		archBits = "64-bit"
	}
	if build != "" {
		parts = append(parts, fmt.Sprintf("(Build %s, %s)", build, archBits))
	} else {
		parts = append(parts, fmt.Sprintf("(%s)", archBits))
	}
	return strings.Join(parts, " ")
}

func getLoggedInUser() string {
	buf := make([]uint16, 256)
	size := uint32(len(buf))
	r, _, _ := procGetUserNameW.Call(uintptr(unsafe.Pointer(&buf[0])), uintptr(unsafe.Pointer(&size)))
	if r != 0 {
		u := strings.TrimSpace(syscall.UTF16ToString(buf))
		if u != "" {
			return u
		}
	}
	if u := os.Getenv("USERNAME"); u != "" {
		return u
	}
	return "XP-User"
}

func getLocalIPv4List() []string {
	var ips []string
	ifaces, err := net.Interfaces()
	if err != nil {
		return ips
	}
	for _, iface := range ifaces {
		if (iface.Flags&net.FlagUp) == 0 || (iface.Flags&net.FlagLoopback) != 0 {
			continue
		}
		addrs, err := iface.Addrs()
		if err != nil {
			continue
		}
		for _, a := range addrs {
			ipNet, ok := a.(*net.IPNet)
			if !ok || ipNet.IP == nil {
				continue
			}
			v4 := ipNet.IP.To4()
			if v4 == nil {
				continue
			}
			s := v4.String()
			if strings.HasPrefix(s, "127.") || strings.HasPrefix(s, "169.254.") {
				continue
			}
			ips = append(ips, s)
		}
	}
	return ips
}

func getMemoryInfo() (totalGB int, pct int) {
	var ms memoryStatusEx
	ms.dwLength = uint32(unsafe.Sizeof(ms))
	r, _, _ := procGlobalMemoryStatus.Call(uintptr(unsafe.Pointer(&ms)))
	if r == 0 {
		return 1, 0
	}
	gb := int((ms.ullTotalPhys + (512 * 1024 * 1024)) / (1024 * 1024 * 1024))
	if gb < 1 {
		gb = 1
	}
	return gb, int(ms.dwMemoryLoad)
}

func formatBytesGB(b uint64) string {
	gb := float64(b) / (1024.0 * 1024.0 * 1024.0)
	return fmt.Sprintf("%.1f GB", gb)
}

func getDisksInfo() []DiskTelemetry {
	var disks []DiskTelemetry
	for ch := byte('C'); ch <= byte('Z'); ch++ {
		root := fmt.Sprintf("%c:\\", ch)
		ptr, err := syscall.UTF16PtrFromString(root)
		if err != nil {
			continue
		}
		var freeAvail, totalBytes, totalFree uint64
		r, _, _ := procGetDiskFreeSpaceExW.Call(
			uintptr(unsafe.Pointer(ptr)),
			uintptr(unsafe.Pointer(&freeAvail)),
			uintptr(unsafe.Pointer(&totalBytes)),
			uintptr(unsafe.Pointer(&totalFree)),
		)
		if r == 0 || totalBytes == 0 {
			continue
		}
		used := totalBytes - totalFree
		pct := int((used * 100) / totalBytes)
		disks = append(disks, DiskTelemetry{
			Device:  fmt.Sprintf("%c:", ch),
			FSType:  "NTFS",
			Total:   formatBytesGB(totalBytes),
			Used:    formatBytesGB(used),
			Free:    formatBytesGB(totalFree),
			Percent: pct,
		})
	}
	return disks
}

func collectSystemTelemetry() SystemTelemetry {
	const hklm = syscall.Handle(0x80000002)
	host, _ := os.Hostname()
	if host == "" {
		host = os.Getenv("COMPUTERNAME")
	}
	if host == "" {
		host = "WINXP-PC"
	}

	totalRAM, ramPct := getMemoryInfo()
	ticks, _, _ := procGetTickCount.Call()
	uptimeSec := int64(uint32(ticks)) / 1000
	bootTime := time.Now().Unix() - uptimeSec

	cpuName := readRegString(hklm, `HARDWARE\DESCRIPTION\System\CentralProcessor\0`, "ProcessorNameString")
	if cpuName == "" {
		cpuName = os.Getenv("PROCESSOR_IDENTIFIER")
	}
	if cpuName == "" {
		cpuName = "x86 Processor (Windows XP)"
	}

	makeStr := readRegString(hklm, `HARDWARE\DESCRIPTION\System\BIOS`, "SystemManufacturer")
	modelStr := readRegString(hklm, `HARDWARE\DESCRIPTION\System\BIOS`, "SystemProductName")
	if makeStr == "" {
		makeStr = "Estação Legada"
	}
	if modelStr == "" {
		modelStr = "Windows XP"
	}

	w, h := getScreenDimensions()

	return SystemTelemetry{
		Hostname:        host,
		OperatingSystem: getOSDescription(),
		LoggedInUser:    getLoggedInUser(),
		LocalIPs:        getLocalIPv4List(),
		TotalRAMGB:      totalRAM,
		RAMUsagePct:     ramPct,
		BootTime:        bootTime,
		CPUName:         cpuName,
		CPUCores:        runtime.NumCPU(),
		Manufacturer:    makeStr,
		Model:           modelStr,
		Disks:           getDisksInfo(),
		ScreenWidth:     w,
		ScreenHeight:    h,
	}
}
