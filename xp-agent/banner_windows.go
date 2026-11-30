package main

import (
	"runtime"
	"sync"
	"syscall"
	"unsafe"
)

// Pure Win32 GDI topmost corner badge for Windows XP (zero .NET / WPF required).
// Appears cleanly in the bottom-right corner when TI clicks 'Conectar' and hides on 'Desconectar'.

var (
	procRegisterClassExW = modUser32.NewProc("RegisterClassExW")
	procCreateWindowExW  = modUser32.NewProc("CreateWindowExW")
	procDefWindowProcW   = modUser32.NewProc("DefWindowProcW")
	procGetMessageW      = modUser32.NewProc("GetMessageW")
	procTranslateMessage = modUser32.NewProc("TranslateMessage")
	procDispatchMessageW = modUser32.NewProc("DispatchMessageW")
	procShowWindow       = modUser32.NewProc("ShowWindow")
	procSetWindowPos     = modUser32.NewProc("SetWindowPos")
	procBeginPaint       = modUser32.NewProc("BeginPaint")
	procEndPaint         = modUser32.NewProc("EndPaint")
	procFillRect         = modUser32.NewProc("FillRect")
	procDrawTextW        = modUser32.NewProc("DrawTextW")
	procInvalidateRect   = modUser32.NewProc("InvalidateRect")
	procPostMessageW     = modUser32.NewProc("PostMessageW")
	procCreateSolidBrush = modGdi32.NewProc("CreateSolidBrush")
	procCreateFontW      = modGdi32.NewProc("CreateFontW")
	procSetBkMode        = modGdi32.NewProc("SetBkMode")
	procSetTextColor     = modGdi32.NewProc("SetTextColor")
)

const (
	wsPopup          = 0x80000000
	wsExTopmost      = 0x00000008
	wsExToolWindow   = 0x00000080
	wsExNoActivate   = 0x08000000
	swHide           = 0
	swShowNoActivate = 4
	wmPaint          = 0x000F
	wmUserToggle     = 0x0400 + 42
	swpNoActivate    = 0x0010
	dtLeft           = 0x00000000
	dtSingleLine     = 0x00000020
	dtVCenter        = 0x00000004
)

type wndClassExW struct {
	cbSize        uint32
	style         uint32
	lpfnWndProc   uintptr
	cbClsExtra    int32
	cbWndExtra    int32
	hInstance     syscall.Handle
	hIcon         syscall.Handle
	hCursor       syscall.Handle
	hbrBackground syscall.Handle
	lpszMenuName  *uint16
	lpszClassName *uint16
	hIconSm       syscall.Handle
}

type rectWin32 struct {
	Left, Top, Right, Bottom int32
}

type paintStruct struct {
	hdc         uintptr
	fErase      int32
	rcPaint     rectWin32
	fRestore    int32
	fIncUpdate  int32
	rgbReserved [32]byte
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

var (
	bannerMu      sync.Mutex
	bannerHwnd    uintptr
	bannerTitle   = "Suporte CRD  |  TI Conectada"
	bannerSubtext = "TI CRD MEDICINA DIAGNOSTICA"
	bannerVisible bool
)

func rgbColor(r, g, b byte) uintptr {
	return uintptr(uint32(r) | (uint32(g) << 8) | (uint32(b) << 16))
}

func bannerWndProc(hwnd uintptr, msg uint32, wParam, lParam uintptr) uintptr {
	switch msg {
	case wmUserToggle:
		if wParam == 1 {
			w, h := getScreenDimensions()
			bw, bh := 250, 56
			x := w - bw - 14
			y := h - bh - 44
			if x < 0 {
				x = 0
			}
			if y < 0 {
				y = 0
			}
			// HWND_TOPMOST == ^uintptr(0)
			procSetWindowPos.Call(hwnd, ^uintptr(0), uintptr(x), uintptr(y), uintptr(bw), uintptr(bh), swpNoActivate)
			procShowWindow.Call(hwnd, swShowNoActivate)
			procInvalidateRect.Call(hwnd, 0, 1)
		} else {
			procShowWindow.Call(hwnd, swHide)
		}
		return 0

	case wmPaint:
		var ps paintStruct
		hdc, _, _ := procBeginPaint.Call(hwnd, uintptr(unsafe.Pointer(&ps)))
		if hdc != 0 {
			// Deep Slate #283F3B background
			brBg, _, _ := procCreateSolidBrush.Call(rgbColor(0x28, 0x3F, 0x3B))
			rcFull := rectWin32{0, 0, 250, 56}
			procFillRect.Call(hdc, uintptr(unsafe.Pointer(&rcFull)), brBg)
			procDeleteObject.Call(brBg)

			// Mint #99DDC8 left accent stripe + Leaf #659B5E bottom accent stripe
			brMint, _, _ := procCreateSolidBrush.Call(rgbColor(0x99, 0xDD, 0xC8))
			rcLeft := rectWin32{0, 0, 5, 56}
			procFillRect.Call(hdc, uintptr(unsafe.Pointer(&rcLeft)), brMint)
			procDeleteObject.Call(brMint)

			brGreen, _, _ := procCreateSolidBrush.Call(rgbColor(0x65, 0x9B, 0x5E))
			rcBot := rectWin32{5, 52, 250, 56}
			procFillRect.Call(hdc, uintptr(unsafe.Pointer(&rcBot)), brGreen)
			procDeleteObject.Call(brGreen)

			procSetBkMode.Call(hdc, 1) // TRANSPARENT

			fontFace, _ := syscall.UTF16PtrFromString("Tahoma")
			hFontTitle, _, _ := procCreateFontW.Call(
				uintptr(uint32(^uint32(14)+1)), 0, 0, 0, 700, 0, 0, 0, 0, 0, 0, 0, 0,
				uintptr(unsafe.Pointer(fontFace)),
			)
			hFontSub, _, _ := procCreateFontW.Call(
				uintptr(uint32(^uint32(11)+1)), 0, 0, 0, 400, 0, 0, 0, 0, 0, 0, 0, 0,
				uintptr(unsafe.Pointer(fontFace)),
			)

			bannerMu.Lock()
			t1 := bannerTitle
			t2 := bannerSubtext
			bannerMu.Unlock()

			oldF, _, _ := procSelectObject.Call(hdc, hFontTitle)
			procSetTextColor.Call(hdc, rgbColor(0xFF, 0xFF, 0xFF))
			rc1 := rectWin32{14, 7, 242, 28}
			p1, _ := syscall.UTF16PtrFromString(t1)
			procDrawTextW.Call(hdc, uintptr(unsafe.Pointer(p1)), ^uintptr(0), uintptr(unsafe.Pointer(&rc1)), dtLeft|dtSingleLine|dtVCenter)

			procSelectObject.Call(hdc, hFontSub)
			procSetTextColor.Call(hdc, rgbColor(0x99, 0xDD, 0xC8))
			rc2 := rectWin32{14, 28, 242, 48}
			p2, _ := syscall.UTF16PtrFromString(t2)
			procDrawTextW.Call(hdc, uintptr(unsafe.Pointer(p2)), ^uintptr(0), uintptr(unsafe.Pointer(&rc2)), dtLeft|dtSingleLine|dtVCenter)

			procSelectObject.Call(hdc, oldF)
			procDeleteObject.Call(hFontTitle)
			procDeleteObject.Call(hFontSub)
			procEndPaint.Call(hwnd, uintptr(unsafe.Pointer(&ps)))
		}
		return 0
	}
	ret, _, _ := procDefWindowProcW.Call(hwnd, uintptr(msg), wParam, lParam)
	return ret
}

func startXPStatusBannerThread() {
	go func() {
		runtime.LockOSThread()
		className, _ := syscall.UTF16PtrFromString("SuporteCRDXPBannerClass")
		winTitle, _ := syscall.UTF16PtrFromString("Suporte CRD")

		var wc wndClassExW
		wc.cbSize = uint32(unsafe.Sizeof(wc))
		wc.lpfnWndProc = syscall.NewCallback(bannerWndProc)
		wc.lpszClassName = className
		procRegisterClassExW.Call(uintptr(unsafe.Pointer(&wc)))

		hwnd, _, _ := procCreateWindowExW.Call(
			wsExTopmost|wsExToolWindow|wsExNoActivate,
			uintptr(unsafe.Pointer(className)),
			uintptr(unsafe.Pointer(winTitle)),
			wsPopup,
			0, 0, 250, 56,
			0, 0, 0, 0,
		)
		if hwnd == 0 {
			return
		}
		bannerMu.Lock()
		bannerHwnd = hwnd
		bannerMu.Unlock()

		var m msgWin32
		for {
			r, _, _ := procGetMessageW.Call(uintptr(unsafe.Pointer(&m)), 0, 0, 0)
			if int32(r) <= 0 {
				break
			}
			procTranslateMessage.Call(uintptr(unsafe.Pointer(&m)))
			procDispatchMessageW.Call(uintptr(unsafe.Pointer(&m)))
		}
	}()
}

func setXPBannerVisible(visible bool, techName string) {
	bannerMu.Lock()
	hwnd := bannerHwnd
	changed := (bannerVisible != visible)
	bannerVisible = visible
	if techName != "" {
		bannerSubtext = "Tecnico: " + techName + "  |  TI CRD"
	} else {
		bannerSubtext = "TI CRD MEDICINA DIAGNOSTICA"
	}
	bannerMu.Unlock()

	if hwnd == 0 || !changed {
		return
	}
	var flag uintptr
	if visible {
		flag = 1
	}
	procPostMessageW.Call(hwnd, wmUserToggle, flag, 0)
}
