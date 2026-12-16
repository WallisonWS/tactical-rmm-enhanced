// +build windows,386

package main

// Exact Win32 INPUT struct for INPUT_MOUSE on 32-bit x86 (28 bytes).
type mouseInputWin32 struct {
	InputType uint32
	Dx        int32
	Dy        int32
	MouseData uint32
	Flags     uint32
	Time      uint32
	ExtraInfo uintptr
}

// Exact Win32 INPUT struct for INPUT_KEYBOARD on 32-bit x86 (28 bytes: 4-byte Type + 24-byte union).
type keyboardInputWin32 struct {
	InputType uint32
	Vk        uint16
	Scan      uint16
	Flags     uint32
	Time      uint32
	ExtraInfo uintptr
	Padding   [8]byte
}
