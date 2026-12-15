package main

import (
	"bytes"
	"errors"
	"hash/fnv"
	"image"
	"image/jpeg"
	"sync"
	"syscall"
	"unsafe"
)

var (
	screenCapMu sync.Mutex
	capRawBuf   []byte
	capRGBA     *image.RGBA
	capJPEGBuf  bytes.Buffer
)

var (
	modUser32                 = syscall.NewLazyDLL("user32.dll")
	modGdi32                  = syscall.NewLazyDLL("gdi32.dll")
	procGetSystemMetrics      = modUser32.NewProc("GetSystemMetrics")
	procGetDC                 = modUser32.NewProc("GetDC")
	procReleaseDC             = modUser32.NewProc("ReleaseDC")
	procGetCursorInfo         = modUser32.NewProc("GetCursorInfo")
	procDrawIcon              = modUser32.NewProc("DrawIcon")
	procCreateCompatibleDC    = modGdi32.NewProc("CreateCompatibleDC")
	procCreateCompatibleBmp   = modGdi32.NewProc("CreateCompatibleBitmap")
	procSelectObject          = modGdi32.NewProc("SelectObject")
	procBitBlt                = modGdi32.NewProc("BitBlt")
	procGetDIBits             = modGdi32.NewProc("GetDIBits")
	procDeleteObject          = modGdi32.NewProc("DeleteObject")
	procDeleteDC              = modGdi32.NewProc("DeleteDC")
)

const (
	smCXScreen = 0
	smCYScreen = 1
	srccopy    = 0x00CC0020
	dibRGBCols = 0
)

type bitmapInfoHeader struct {
	biSize          uint32
	biWidth         int32
	biHeight        int32
	biPlanes        uint16
	biBitCount      uint16
	biCompression   uint32
	biSizeImage     uint32
	biXPelsPerMeter int32
	biYPelsPerMeter int32
	biClrUsed       uint32
	biClrImportant  uint32
}

type bitmapInfo struct {
	bmiHeader bitmapInfoHeader
	bmiColors [1]uint32
}

type cursorInfo struct {
	cbSize      uint32
	flags       uint32
	hCursor     uintptr
	ptScreenPos struct {
		X int32
		Y int32
	}
}

func getScreenDimensions() (int, int) {
	w, _, _ := procGetSystemMetrics.Call(smCXScreen)
	h, _, _ := procGetSystemMetrics.Call(smCYScreen)
	if w == 0 || h == 0 {
		return 1024, 768
	}
	return int(w), int(h)
}

// captureScreenJPEG captures the primary desktop via pure Win32 GDI (Windows 95/XP+),
// optionally downscales wide monitors (>1280px) cleanly, and encodes JPEG.
func captureScreenJPEG(quality int, maxWidth int) ([]byte, uint64, int, int, error) {
	w, h := getScreenDimensions()
	if w <= 0 || h <= 0 {
		return nil, 0, 0, 0, errors.New("invalid screen size")
	}

	hdcScreen, _, _ := procGetDC.Call(0)
	if hdcScreen == 0 {
		return nil, 0, 0, 0, errors.New("GetDC failed")
	}
	defer procReleaseDC.Call(0, hdcScreen)

	hdcMem, _, _ := procCreateCompatibleDC.Call(hdcScreen)
	if hdcMem == 0 {
		return nil, 0, 0, 0, errors.New("CreateCompatibleDC failed")
	}
	defer procDeleteDC.Call(hdcMem)

	hBmp, _, _ := procCreateCompatibleBmp.Call(hdcScreen, uintptr(w), uintptr(h))
	if hBmp == 0 {
		return nil, 0, 0, 0, errors.New("CreateCompatibleBitmap failed")
	}
	defer procDeleteObject.Call(hBmp)

	oldObj, _, _ := procSelectObject.Call(hdcMem, hBmp)
	defer procSelectObject.Call(hdcMem, oldObj)

	ok, _, bitErr := procBitBlt.Call(
		hdcMem,
		0, 0,
		uintptr(w), uintptr(h),
		hdcScreen,
		0, 0,
		srccopy,
	)
	if ok == 0 {
		return nil, 0, 0, 0, errors.New("BitBlt failed: " + bitErr.Error())
	}

	// Overlay the live Windows mouse cursor onto the captured frame (Win2000/XP+ API)
	var ci cursorInfo
	ci.cbSize = uint32(unsafe.Sizeof(ci))
	if r, _, _ := procGetCursorInfo.Call(uintptr(unsafe.Pointer(&ci))); r != 0 && (ci.flags&1) != 0 && ci.hCursor != 0 {
		procDrawIcon.Call(hdcMem, uintptr(ci.ptScreenPos.X), uintptr(ci.ptScreenPos.Y), ci.hCursor)
	}

	var bi bitmapInfo
	bi.bmiHeader.biSize = uint32(unsafe.Sizeof(bi.bmiHeader))
	bi.bmiHeader.biWidth = int32(w)
	bi.bmiHeader.biHeight = -int32(h) // top-down DIB
	bi.bmiHeader.biPlanes = 1
	bi.bmiHeader.biBitCount = 32
	bi.bmiHeader.biCompression = 0 // BI_RGB

	screenCapMu.Lock()
	defer screenCapMu.Unlock()

	neededRaw := w * h * 4
	if len(capRawBuf) != neededRaw {
		capRawBuf = make([]byte, neededRaw)
	}
	raw := capRawBuf
	lines, _, _ := procGetDIBits.Call(
		hdcMem,
		hBmp,
		0,
		uintptr(h),
		uintptr(unsafe.Pointer(&raw[0])),
		uintptr(unsafe.Pointer(&bi)),
		dibRGBCols,
	)
	if lines == 0 {
		return nil, 0, 0, 0, errors.New("GetDIBits failed")
	}

	// Fast sampled FNV-64a hash to skip unchanged idle frames (saves bandwidth & XP CPU)
	hasher := fnv.New64a()
	step := 64
	for i := 0; i < len(raw); i += step {
		end := i + 16
		if end > len(raw) {
			end = len(raw)
		}
		hasher.Write(raw[i:end])
	}
	frameHash := hasher.Sum64()

	// Convert BGRA -> RGBA (and nearest-neighbor downscale if wider than maxWidth)
	outW, outH := w, h
	if maxWidth > 0 && w > maxWidth {
		outW = maxWidth
		outH = (h * maxWidth) / w
		if outH < 1 {
			outH = 1
		}
	}

	if capRGBA == nil || capRGBA.Bounds().Dx() != outW || capRGBA.Bounds().Dy() != outH {
		capRGBA = image.NewRGBA(image.Rect(0, 0, outW, outH))
	}
	img := capRGBA
	dst := img.Pix

	if outW == w && outH == h {
		for i := 0; i < len(raw); i += 4 {
			dst[i+0] = raw[i+2] // R
			dst[i+1] = raw[i+1] // G
			dst[i+2] = raw[i+0] // B
			dst[i+3] = 255      // A
		}
	} else {
		for y := 0; y < outH; y++ {
			sy := (y * h) / outH
			srcRow := sy * w * 4
			dstRow := y * outW * 4
			for x := 0; x < outW; x++ {
				sx := (x * w) / outW
				si := srcRow + sx*4
				di := dstRow + x*4
				dst[di+0] = raw[si+2]
				dst[di+1] = raw[si+1]
				dst[di+2] = raw[si+0]
				dst[di+3] = 255
			}
		}
	}

	if quality < 25 {
		quality = 25
	}
	if quality > 92 {
		quality = 92
	}

	capJPEGBuf.Reset()
	if err := jpeg.Encode(&capJPEGBuf, img, &jpeg.Options{Quality: quality}); err != nil {
		return nil, 0, 0, 0, err
	}
	outBytes := make([]byte, capJPEGBuf.Len())
	copy(outBytes, capJPEGBuf.Bytes())
	return outBytes, frameHash, w, h, nil
}
