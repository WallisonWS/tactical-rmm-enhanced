// +build windows,amd64

package main

// Exact Win32 INPUT struct for INPUT_MOUSE on 64-bit x64 (40 bytes: 4-byte Type + 4-byte pad + 32-byte union).
type mouseInputWin32 struct {
	InputType uint32
	_pad0     uint32
	Dx        int32
	Dy        int32
	MouseData uint32
	Flags     uint32
	Time      uint32
	_pad1     uint32
	ExtraInfo uintptr
}

// Exact Win32 INPUT struct for INPUT_KEYBOARD on 64-bit x64 (40 bytes: 4-byte Type + 4-byte pad + 32-byte union).
type keyboardInputWin32 struct {
	InputType uint32
	_pad0     uint32
	Vk        uint16
	Scan      uint16
	Flags     uint32
	Time      uint32
	_pad1     uint32
	ExtraInfo uintptr
	Padding   [8]byte
}
