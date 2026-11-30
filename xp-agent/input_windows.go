package main

import (
	"os/exec"
	"time"
	"unicode/utf16"
	"unsafe"
)

var (
	procSetCursorPos = modUser32.NewProc("SetCursorPos")
	procMouseEvent   = modUser32.NewProc("mouse_event")
	procKeybdEvent   = modUser32.NewProc("keybd_event")
	procSendInput    = modUser32.NewProc("SendInput")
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

	inputKeyboard = 1
)

// Exact Win32 INPUT struct for 32-bit x86 (28 bytes: 4-byte Type + 24-byte union).
// On 64-bit, uintptr alignment makes it 40 bytes automatically.
type keyboardInput32 struct {
	InputType   uint32
	Vk          uint16
	Scan        uint16
	Flags       uint32
	Time        uint32
	ExtraInfo   uintptr
	Padding     [8]byte
}

type RemoteInputEvent struct {
	Type    string  `json:"type"`              // move, mousedown, mouseup, click, dblclick, wheel, keydown, keyup, text, special
	X       float64 `json:"x,omitempty"`       // normalized 0..1
	Y       float64 `json:"y,omitempty"`       // normalized 0..1
	Button  string  `json:"button,omitempty"`  // left, right, middle
	DeltaY  int     `json:"delta_y,omitempty"` // wheel delta
	VK      int     `json:"vk,omitempty"`      // Win32 virtual keycode
	Text    string  `json:"text,omitempty"`    // Unicode text string
	Special string  `json:"special,omitempty"` // win, alt_tab, taskmgr, ctrl_esc
}

func moveMouseNormalized(nx, ny float64) {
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
	px := int(nx * float64(w-1))
	py := int(ny * float64(h-1))
	procSetCursorPos.Call(uintptr(px), uintptr(py))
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

func sendVK(vk byte, up bool) {
	var flags uintptr
	if up {
		flags |= keyEventfKeyUp
	}
	// Extended keys (arrows, insert, delete, home, end, pgup, pgdn, win)
	switch vk {
	case 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0x5C:
		flags |= keyEventfExtendedKey
	}
	procKeybdEvent.Call(uintptr(vk), 0, flags, 0)
}

func sendUnicodeText(s string) {
	if s == "" {
		return
	}
	units := utf16.Encode([]rune(s))
	for _, u := range units {
		if u == '\r' {
			continue
		}
		if u == '\n' {
			sendVK(0x0D, false)
			sendVK(0x0D, true)
			continue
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
		moveMouseNormalized(ev.X, ev.Y)
		delta := -120
		if ev.DeltaY < 0 {
			delta = 120
		}
		procMouseEvent.Call(mouseEventfWheel, 0, 0, uintptr(uint32(int32(delta))), 0)
	case "keydown":
		if ev.VK > 0 && ev.VK < 256 {
			sendVK(byte(ev.VK), false)
		}
	case "keyup":
		if ev.VK > 0 && ev.VK < 256 {
			sendVK(byte(ev.VK), true)
		}
	case "text":
		sendUnicodeText(ev.Text)
	case "special":
		switch ev.Special {
		case "win":
			sendVK(0x5B, false)
			time.Sleep(20 * time.Millisecond)
			sendVK(0x5B, true)
		case "ctrl_esc":
			sendVK(0x11, false)
			sendVK(0x1B, false)
			time.Sleep(20 * time.Millisecond)
			sendVK(0x1B, true)
			sendVK(0x11, true)
		case "alt_tab":
			sendVK(0x12, false)
			sendVK(0x09, false)
			time.Sleep(20 * time.Millisecond)
			sendVK(0x09, true)
			sendVK(0x12, true)
		case "taskmgr":
			cmd := exec.Command("taskmgr.exe")
			cmd.Start()
		}
	}
}
