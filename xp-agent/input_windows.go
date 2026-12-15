package main

import (
	"math"
	"os/exec"
	"time"
	"unicode/utf16"
	"unsafe"
)

// All Win32 APIs below exist natively since Windows NT 4.0 / 2000 / XP RTM (100% XP SP1/SP2/SP3 safe).
var (
	procSetCursorPos             = modUser32.NewProc("SetCursorPos")
	procMouseEvent               = modUser32.NewProc("mouse_event")
	procKeybdEvent               = modUser32.NewProc("keybd_event")
	procSendInput                = modUser32.NewProc("SendInput")
	procMapVirtualKeyW           = modUser32.NewProc("MapVirtualKeyW")
	procVkKeyScanW               = modUser32.NewProc("VkKeyScanW")
	procVkKeyScanExW             = modUser32.NewProc("VkKeyScanExW")
	procGetAsyncKeyState         = modUser32.NewProc("GetAsyncKeyState")
	procGetKeyState              = modUser32.NewProc("GetKeyState")
	procGetForegroundWindow      = modUser32.NewProc("GetForegroundWindow")
	procGetWindowThreadProcessId = modUser32.NewProc("GetWindowThreadProcessId")
	procGetKeyboardLayout        = modUser32.NewProc("GetKeyboardLayout")
	procWindowFromPoint          = modUser32.NewProc("WindowFromPoint")
	procGetAncestor              = modUser32.NewProc("GetAncestor")
	procLockWorkStation          = modUser32.NewProc("LockWorkStation")
)

const (
	mouseEventfLeftDown   = 0x0002
	mouseEventfLeftUp     = 0x0004
	mouseEventfRightDown  = 0x0008
	mouseEventfRightUp    = 0x0010
	mouseEventfMiddleDown = 0x0020
	mouseEventfMiddleUp   = 0x0040
	mouseEventfWheel      = 0x0800

	keyEventfExtendedKey = 0x0001
	keyEventfKeyUp       = 0x0002
	keyEventfUnicode     = 0x0004

	inputMouse    = 0
	inputKeyboard = 1

	wmMouseWheel = 0x020A
	gaRoot       = 2

	vkShift   = 0x10
	vkControl = 0x11
	vkMenu    = 0x12
	vkCapital = 0x14
	vkLWin    = 0x5B
	vkRWin    = 0x5C
)

// Exact Win32 INPUT struct for INPUT_MOUSE on 32-bit x86 (28 bytes).
type mouseInput32 struct {
	InputType uint32
	Dx        int32
	Dy        int32
	MouseData uint32
	Flags     uint32
	Time      uint32
	ExtraInfo uintptr
}

// Exact Win32 INPUT struct for INPUT_KEYBOARD on 32-bit x86 (28 bytes: 4-byte Type + 24-byte union).
type keyboardInput32 struct {
	InputType uint32
	Vk        uint16
	Scan      uint16
	Flags     uint32
	Time      uint32
	ExtraInfo uintptr
	Padding   [8]byte
}

type RemoteInputEvent struct {
	Type    string  `json:"type"`              // move, mousedown, mouseup, click, dblclick, wheel, keydown, keyup, combo, text, special
	X       float64 `json:"x,omitempty"`       // normalized 0..1
	Y       float64 `json:"y,omitempty"`       // normalized 0..1
	Button  string  `json:"button,omitempty"`  // left, right, middle
	DeltaY  float64 `json:"delta_y,omitempty"` // wheel delta (float64 so HiDPI browser floats never fail JSON decode)
	VK      int     `json:"vk,omitempty"`      // Win32 virtual keycode
	Ctrl    bool    `json:"ctrl,omitempty"`
	Shift   bool    `json:"shift,omitempty"`
	Alt     bool    `json:"alt,omitempty"`
	Meta    bool    `json:"meta,omitempty"`
	Text    string  `json:"text,omitempty"`    // Unicode text string
	Special string  `json:"special,omitempty"` // win, win_r, win_e, win_d, win_x, win_l, alt_tab, alt_f4, taskmgr, ctrl_shift_esc, ctrl_esc, release_modifiers
}

func moveMouseNormalized(nx, ny float64) (int, int) {
	w, h := getScreenDimensions()
	if nx < 0 {
		nx = 0
	}
	if nx > 1 {
		nx = 1
	}
	if ny < 0 {
		ny = 0
	}
	if ny > 1 {
		ny = 1
	}
	px := int(math.Round(nx * float64(w-1)))
	py := int(math.Round(ny * float64(h-1)))
	procSetCursorPos.Call(uintptr(px), uintptr(py))
	return px, py
}

func mouseFlagDown(btn string) uintptr {
	switch btn {
	case "right":
		return mouseEventfRightDown
	case "middle":
		return mouseEventfMiddleDown
	default:
		return mouseEventfLeftDown
	}
}

func mouseFlagUp(btn string) uintptr {
	switch btn {
	case "right":
		return mouseEventfRightUp
	case "middle":
		return mouseEventfMiddleUp
	default:
		return mouseEventfLeftUp
	}
}

func isKeyDown(vk byte) bool {
	st, _, _ := procGetAsyncKeyState.Call(uintptr(vk))
	return (uint16(st) & 0x8000) != 0
}

func isCapsLockOn() bool {
	st, _, _ := procGetKeyState.Call(uintptr(vkCapital))
	return (uint16(st) & 0x0001) != 0
}

func sendVK(vk byte, up bool) {
	var flags uintptr
	if up {
		flags |= keyEventfKeyUp
	}
	// Extended keys (arrows, insert, delete, home, end, pgup, pgdn, win, apps, numpad divide, right ctrl/alt)
	switch vk {
	case 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0x5C, 0x5D, 0x6F, 0xA3, 0xA5:
		flags |= keyEventfExtendedKey
	}
	scan, _, _ := procMapVirtualKeyW.Call(uintptr(vk), 0)
	procKeybdEvent.Call(uintptr(vk), scan&0xFF, flags, 0)
}

func releaseAllModifiers() {
	mods := []byte{
		vkShift, 0xA0, 0xA1,
		vkControl, 0xA2, 0xA3,
		vkMenu, 0xA4, 0xA5,
		vkLWin, vkRWin,
	}
	for _, vk := range mods {
		if isKeyDown(vk) {
			sendVK(vk, true)
		}
	}
}

func getForegroundHKL() uintptr {
	fg, _, _ := procGetForegroundWindow.Call()
	if fg != 0 {
		tid, _, _ := procGetWindowThreadProcessId.Call(fg, 0)
		if tid != 0 {
			hkl, _, _ := procGetKeyboardLayout.Call(tid)
			if hkl != 0 {
				return hkl
			}
		}
	}
	hkl, _, _ := procGetKeyboardLayout.Call(0)
	return hkl
}

func sendUnicodeUnitFallback(u uint16) {
	// Ensure Shift/Ctrl/Alt are not interfering with KEYEVENTF_UNICODE
	hadShift := isKeyDown(vkShift)
	if hadShift {
		sendVK(vkShift, true)
	}
	var inputs [2]keyboardInput32
	inputs[0] = keyboardInput32{
		InputType: inputKeyboard,
		Scan:      u,
		Flags:     keyEventfUnicode,
	}
	inputs[1] = keyboardInput32{
		InputType: inputKeyboard,
		Scan:      u,
		Flags:     keyEventfUnicode | keyEventfKeyUp,
	}
	procSendInput.Call(
		2,
		uintptr(unsafe.Pointer(&inputs[0])),
		unsafe.Sizeof(inputs[0]),
	)
	if hadShift {
		sendVK(vkShift, false)
	}
}

// sendUnicodeText types text universally across ALL Windows XP apps (Explorer, Run, Notepad, cmd.exe,
// browsers, medical Win32 software) by resolving real VK + scan codes via VkKeyScanExW against the
// active foreground keyboard layout (ABNT2 PT-BR / EN-US) and falling back to KEYEVENTF_UNICODE for
// dead-key accented characters (ã, é, ô, á, ú, etc.).
func sendUnicodeText(s string) {
	if s == "" {
		return
	}
	hkl := getForegroundHKL()
	capsOn := isCapsLockOn()

	for _, r := range s {
		if r == '\r' {
			continue
		}
		if r == '\n' {
			sendVK(0x0D, false)
			sendVK(0x0D, true)
			continue
		}
		if r == '\t' {
			sendVK(0x09, false)
			sendVK(0x09, true)
			continue
		}

		if r <= 0xFFFF {
			var vks uintptr
			if hkl != 0 {
				vks, _, _ = procVkKeyScanExW.Call(uintptr(uint16(r)), hkl)
			} else {
				vks, _, _ = procVkKeyScanW.Call(uintptr(uint16(r)))
			}
			res := int16(vks)
			if res != -1 {
				vk := byte(res & 0xFF)
				shiftState := byte((uint16(res) >> 8) & 0xFF)
				wantShift := (shiftState & 1) != 0
				wantCtrl := (shiftState & 2) != 0
				wantAlt := (shiftState & 4) != 0

				// Compensate for remote CapsLock state on ASCII letters so case always matches the technician's key
				if capsOn && ((r >= 'a' && r <= 'z') || (r >= 'A' && r <= 'Z')) {
					wantShift = !wantShift
				}

				curShift := isKeyDown(vkShift)
				curCtrl := isKeyDown(vkControl)
				curAlt := isKeyDown(vkMenu)

				// Temporarily align modifiers cleanly
				if curShift && !wantShift {
					sendVK(vkShift, true)
				}
				if curCtrl && !wantCtrl {
					sendVK(vkControl, true)
				}
				if curAlt && !wantAlt {
					sendVK(vkMenu, true)
				}

				if wantCtrl && !curCtrl {
					sendVK(vkControl, false)
				}
				if wantAlt && !curAlt {
					sendVK(vkMenu, false)
				}
				if wantShift && !curShift {
					sendVK(vkShift, false)
				}

				sendVK(vk, false)
				time.Sleep(4 * time.Millisecond)
				sendVK(vk, true)

				// Release any modifiers we pressed for this character
				if wantShift && !curShift {
					sendVK(vkShift, true)
				}
				if wantAlt && !curAlt {
					sendVK(vkMenu, true)
				}
				if wantCtrl && !curCtrl {
					sendVK(vkControl, true)
				}

				// Restore any modifiers that were externally held
				if curAlt && !wantAlt {
					sendVK(vkMenu, false)
				}
				if curCtrl && !wantCtrl {
					sendVK(vkControl, false)
				}
				if curShift && !wantShift {
					sendVK(vkShift, false)
				}
				continue
			}
		}

		// Fallback for composed Unicode characters (e.g. ã, é, ô, á, ú, €, º)
		for _, u := range utf16.Encode([]rune{r}) {
			sendUnicodeUnitFallback(u)
		}
	}
}

func windowFromPoint(px, py int) uintptr {
	// On 32-bit x86 stdcall, POINT {LONG x, LONG y} by value is 2 sequential uintptr args.
	if unsafe.Sizeof(uintptr(0)) == 4 {
		hwnd, _, _ := procWindowFromPoint.Call(uintptr(int32(px)), uintptr(int32(py)))
		return hwnd
	}
	packed := uintptr(uint32(int32(px))) | (uintptr(uint32(int32(py))) << 32)
	hwnd, _, _ := procWindowFromPoint.Call(packed)
	return hwnd
}

func sendWheelAt(px, py int, deltaY float64) {
	if deltaY == 0 {
		return
	}
	// Browser deltaY: positive = scroll DOWN (-120 Win32), negative = scroll UP (+120 Win32).
	ticks := int(math.Round(math.Abs(deltaY) / 100.0))
	if ticks < 1 {
		ticks = 1
	}
	if ticks > 6 {
		ticks = 6
	}
	wheelDelta := int32(-120 * ticks)
	if deltaY < 0 {
		wheelDelta = int32(120 * ticks)
	}

	// On Windows XP, mouse_event/SendInput scrolls only the focused window.
	// If the technician hovers an inactive window (Windows 10 / TeamViewer style), route WM_MOUSEWHEEL to it directly!
	hwnd := windowFromPoint(px, py)
	fg, _, _ := procGetForegroundWindow.Call()
	if hwnd != 0 && fg != 0 {
		root, _, _ := procGetAncestor.Call(hwnd, gaRoot)
		if root != 0 && root != fg {
			wParam := uintptr(uint32(uint16(int16(wheelDelta))) << 16)
			lParam := uintptr((uint32(uint16(int16(py))) << 16) | uint32(uint16(int16(px))))
			procPostMessageW.Call(hwnd, wmMouseWheel, wParam, lParam)
			return
		}
	}

	// Active window: use native SendInput (INPUT_MOUSE + MOUSEEVENTF_WHEEL) with mouse_event fallback.
	var mi mouseInput32
	mi.InputType = inputMouse
	mi.MouseData = uint32(wheelDelta)
	mi.Flags = mouseEventfWheel
	sent, _, _ := procSendInput.Call(
		1,
		uintptr(unsafe.Pointer(&mi)),
		unsafe.Sizeof(mi),
	)
	if sent == 0 {
		procMouseEvent.Call(mouseEventfWheel, 0, 0, uintptr(uint32(wheelDelta)), 0)
	}
}

func sendCombo(vk byte, ctrl, shift, alt, meta bool) {
	if ctrl {
		sendVK(vkControl, false)
	}
	if alt {
		sendVK(vkMenu, false)
	}
	if shift {
		sendVK(vkShift, false)
	}
	if meta {
		sendVK(vkLWin, false)
	}
	time.Sleep(8 * time.Millisecond)
	sendVK(vk, false)
	time.Sleep(16 * time.Millisecond)
	sendVK(vk, true)
	time.Sleep(8 * time.Millisecond)
	if meta {
		sendVK(vkLWin, true)
	}
	if shift {
		sendVK(vkShift, true)
	}
	if alt {
		sendVK(vkMenu, true)
	}
	if ctrl {
		sendVK(vkControl, true)
	}
}

func executeRemoteInput(ev RemoteInputEvent) {
	switch ev.Type {
	case "move":
		moveMouseNormalized(ev.X, ev.Y)
	case "mousedown":
		moveMouseNormalized(ev.X, ev.Y)
		procMouseEvent.Call(mouseFlagDown(ev.Button), 0, 0, 0, 0)
	case "mouseup":
		moveMouseNormalized(ev.X, ev.Y)
		procMouseEvent.Call(mouseFlagUp(ev.Button), 0, 0, 0, 0)
	case "click":
		moveMouseNormalized(ev.X, ev.Y)
		procMouseEvent.Call(mouseFlagDown(ev.Button), 0, 0, 0, 0)
		time.Sleep(12 * time.Millisecond)
		procMouseEvent.Call(mouseFlagUp(ev.Button), 0, 0, 0, 0)
	case "dblclick":
		moveMouseNormalized(ev.X, ev.Y)
		for i := 0; i < 2; i++ {
			procMouseEvent.Call(mouseFlagDown("left"), 0, 0, 0, 0)
			time.Sleep(10 * time.Millisecond)
			procMouseEvent.Call(mouseFlagUp("left"), 0, 0, 0, 0)
			time.Sleep(25 * time.Millisecond)
		}
	case "wheel":
		px, py := moveMouseNormalized(ev.X, ev.Y)
		sendWheelAt(px, py, ev.DeltaY)
	case "keydown":
		if ev.VK > 0 && ev.VK < 256 {
			sendVK(byte(ev.VK), false)
		}
	case "keyup":
		if ev.VK > 0 && ev.VK < 256 {
			sendVK(byte(ev.VK), true)
		}
	case "combo":
		if ev.VK > 0 && ev.VK < 256 {
			sendCombo(byte(ev.VK), ev.Ctrl, ev.Shift, ev.Alt, ev.Meta)
		}
	case "text":
		sendUnicodeText(ev.Text)
	case "special":
		switch ev.Special {
		case "win":
			sendVK(vkLWin, false)
			time.Sleep(20 * time.Millisecond)
			sendVK(vkLWin, true)
		case "win_r":
			sendCombo('R', false, false, false, true)
		case "win_e":
			sendCombo('E', false, false, false, true)
		case "win_d":
			sendCombo('D', false, false, false, true)
		case "win_x":
			sendCombo('X', false, false, false, true)
		case "win_l":
			procLockWorkStation.Call()
		case "ctrl_esc":
			sendCombo(0x1B, true, false, false, false)
		case "alt_tab":
			sendCombo(0x09, false, false, true, false)
		case "alt_f4":
			sendCombo(0x73, false, false, true, false)
		case "taskmgr", "ctrl_shift_esc":
			cmd := exec.Command("taskmgr.exe")
			cmd.Start()
		case "release_modifiers":
			releaseAllModifiers()
		}
	}
}
