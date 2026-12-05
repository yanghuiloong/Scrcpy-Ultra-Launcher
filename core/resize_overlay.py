"""Non-intrusive outer 8-direction invisible resize overlay for borderless scrcpy windows.

Operates strictly out-of-process without ever adding `WS_THICKFRAME` to `scrcpy.exe`
(avoiding the white Windows 10/11 OS top border bar):
- Mounts a single lightweight native Win32 hollow-ring `WS_POPUP` layered window
  (`WS_EX_LAYERED | WS_EX_TOOLWINDOW`, shown via `SW_SHOWNOACTIVATE`, alpha=1/255 =
  invisible yet hit-testable) extending ~6 logical px outward and <=2 physical px inward.
- Carves out the entire interior via `SetWindowRgn(RGN_DIFF)` (matching the G2 squircle
  curve when rounded corners are active) so 100% of phone screen touches and side
  swipe-back gestures pass straight through to `scrcpy.exe`.
- Supports all 8 directions (4 edges + 4 corners) with native directional cursors and
  live aspect-ratio-locked proportional resizing clamped safely inside the monitor work area.
"""

from __future__ import annotations

import ctypes
import math
import sys
import time
from ctypes import wintypes
from typing import Callable

from core.bezel_overlay import sample_squircle_polygon

IS_WINDOWS = sys.platform == "win32"

# Hit-test zone identifiers (8 directions)
HIT_NONE = 0
HIT_LEFT = 1
HIT_RIGHT = 2
HIT_TOP = 3
HIT_BOTTOM = 4
HIT_TOPLEFT = 5
HIT_TOPRIGHT = 6
HIT_BOTTOMLEFT = 7
HIT_BOTTOMRIGHT = 8

# Geometry constants
OUTSET_BASE_PX = 6          # ~6 logical px outside window edge
INSET_MAX_PX = 2            # <= 2 physical px inward (never blocks edge swipe-back)
CORNER_BASE_PX = 14         # ~14 logical px corner hit-zone arm
MIN_SHORT_EDGE_PX = 220     # Minimum short edge in physical px
DRAG_THROTTLE_SEC = 0.012   # ~83 Hz smooth throttle during active drag

# Win32 constants
WS_POPUP = 0x80000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000

LWA_ALPHA = 0x00000002
SW_HIDE = 0
SW_SHOWNOACTIVATE = 4

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_NOOWNERZORDER = 0x0200

RGN_DIFF = 4
ALTERNATE = 1
MONITOR_DEFAULTTONEAREST = 2
BLACK_BRUSH = 4

WM_PAINT = 0x000F
WM_ERASEBKGND = 0x0014
WM_SETCURSOR = 0x0020
WM_MOUSEACTIVATE = 0x0021
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_CAPTURECHANGED = 0x0215

MA_ACTIVATE = 1
HTCLIENT = 1

IDC_ARROW = 32512
IDC_SIZENWSE = 32642
IDC_SIZENESW = 32643
IDC_SIZEWE = 32644
IDC_SIZENS = 32645

_HIT_CURSOR_ID: dict[int, int] = {
    HIT_NONE: IDC_ARROW,
    HIT_LEFT: IDC_SIZEWE,
    HIT_RIGHT: IDC_SIZEWE,
    HIT_TOP: IDC_SIZENS,
    HIT_BOTTOM: IDC_SIZENS,
    HIT_TOPLEFT: IDC_SIZENWSE,
    HIT_BOTTOMRIGHT: IDC_SIZENWSE,
    HIT_TOPRIGHT: IDC_SIZENESW,
    HIT_BOTTOMLEFT: IDC_SIZENESW,
}


def _aspect_clamped_bounds(
    aspect: float,
    work_w: int,
    work_h: int,
    min_short: int = MIN_SHORT_EDGE_PX,
) -> tuple[int, int, int, int]:
    """Return `(min_w, min_h, max_w, max_h)` strictly preserving `aspect` inside `work_w x work_h`."""
    if aspect >= 1.0:
        min_h = min(min_short, work_h)
        min_w = max(1, int(round(min_h * aspect)))
        if min_w > work_w:
            min_w = work_w
            min_h = max(1, int(round(min_w / aspect)))
    else:
        min_w = min(min_short, work_w)
        min_h = max(1, int(round(min_w / aspect)))
        if min_h > work_h:
            min_h = work_h
            min_w = max(1, int(round(min_h * aspect)))

    max_w = min(work_w, int(work_h * aspect))
    max_w = max(min_w, max_w)
    max_h = max(min_h, min(work_h, int(round(max_w / aspect))))
    return (min_w, min_h, max_w, max_h)


def compute_snapped_rect(
    prev_rect: tuple[int, int, int, int] | None,
    cur_rect: tuple[int, int, int, int],
    target_aspect: float,
    work_rect: tuple[int, int, int, int],
    min_short: int = MIN_SHORT_EDGE_PX,
) -> tuple[int, int, int, int]:
    """Snap an externally distorted window rect back to `target_aspect` with zero black bars.

    Follows the user's dominant stretch axis when `prev_rect` is known (or preserves area
    for diagonal stretches), keeps the window center stable, enforces `min(w, h) >= min_short`,
    and stays strictly within `work_rect`.
    """
    cx, cy, cw, ch = cur_rect
    wx0, wy0, wx1, wy1 = work_rect
    if cw <= 0 or ch <= 0 or target_aspect <= 0.05:
        return cur_rect

    work_w = max(min_short, wx1 - wx0)
    work_h = max(min_short, wy1 - wy0)
    min_w, min_h, max_w, max_h = _aspect_clamped_bounds(target_aspect, work_w, work_h, min_short)

    if prev_rect is not None and prev_rect[2] > 0 and prev_rect[3] > 0:
        pw, ph = prev_rect[2], prev_rect[3]
        dw_rel = abs(cw - pw) / float(pw)
        dh_rel = abs(ch - ph) / float(ph)
        if dw_rel >= dh_rel * 1.15 and dw_rel > 0.005:
            raw_w = float(cw)
        elif dh_rel >= dw_rel * 1.15 and dh_rel > 0.005:
            raw_w = float(ch) * target_aspect
        else:
            raw_w = math.sqrt(float(cw * ch) * target_aspect)
    else:
        raw_w = math.sqrt(float(cw * ch) * target_aspect)

    nw = max(min_w, min(max_w, int(round(raw_w))))
    nh = int(round(nw / target_aspect))
    if nh < min_h:
        nh = min_h
        nw = max(min_w, min(max_w, int(round(nh * target_aspect))))
    elif nh > max_h:
        nh = max_h
        nw = max(min_w, min(max_w, int(round(nh * target_aspect))))

    center_x = cx + cw / 2.0
    center_y = cy + ch / 2.0
    nx = int(round(center_x - nw / 2.0))
    ny = int(round(center_y - nh / 2.0))
    nx = max(wx0, min(nx, wx1 - nw))
    ny = max(wy0, min(ny, wy1 - nh))
    return (int(nx), int(ny), int(nw), int(nh))


def compute_aspect_locked_rect(
    hit: int,
    orig_rect: tuple[int, int, int, int],
    dx: int,
    dy: int,
    work_rect: tuple[int, int, int, int],
    min_short: int = MIN_SHORT_EDGE_PX,
    target_aspect: float | None = None,
) -> tuple[int, int, int, int]:
    """Compute aspect-ratio-locked `(x, y, w, h)` for any of the 8 drag directions.

    Preserves `target_aspect` when provided (true texture aspect ratio from scrcpy) or
    falls back to the live aspect ratio `w0 / h0`, anchors the opposite edge or corner,
    enforces `min(w, h) >= min_short`, and keeps the window inside `work_rect`.
    """
    x0, y0, w0, h0 = orig_rect
    wx0, wy0, wx1, wy1 = work_rect
    if w0 <= 0 or h0 <= 0 or hit == HIT_NONE:
        return orig_rect

    aspect = float(target_aspect) if (target_aspect is not None and target_aspect > 0.05) else (float(w0) / float(h0))
    work_w = max(min_short, wx1 - wx0)
    work_h = max(min_short, wy1 - wy0)
    min_w, min_h, max_w, max_h = _aspect_clamped_bounds(aspect, work_w, work_h, min_short)

    # Desired width along aspect-locked constraint
    if hit == HIT_RIGHT:
        raw_w = float(w0 + dx)
    elif hit == HIT_LEFT:
        raw_w = float(w0 - dx)
    elif hit == HIT_BOTTOM:
        raw_w = float(h0 + dy) * aspect
    elif hit == HIT_TOP:
        raw_w = float(h0 - dy) * aspect
    else:
        # Four corners: orthogonal projection of outward delta onto aspect ray (aspect, 1)
        if hit == HIT_BOTTOMRIGHT:
            sx, sy = float(dx), float(dy)
        elif hit == HIT_TOPLEFT:
            sx, sy = float(-dx), float(-dy)
        elif hit == HIT_TOPRIGHT:
            sx, sy = float(dx), float(-dy)
        else:  # HIT_BOTTOMLEFT
            sx, sy = float(-dx), float(dy)
        dh_proj = (sx * aspect + sy) / (aspect * aspect + 1.0)
        raw_w = float(w0) + dh_proj * aspect

    nw = max(min_w, min(max_w, int(round(raw_w))))
    nh = int(round(nw / aspect))
    if nh < min_h:
        nh = min_h
        nw = max(min_w, min(max_w, int(round(nh * aspect))))
    elif nh > max_h:
        nh = max_h
        nw = max(min_w, min(max_w, int(round(nh * aspect))))

    r0 = x0 + w0
    b0 = y0 + h0
    cx0 = x0 + w0 / 2.0
    cy0 = y0 + h0 / 2.0

    if hit == HIT_BOTTOMRIGHT:
        nx, ny = x0, y0
    elif hit == HIT_TOPLEFT:
        nx, ny = r0 - nw, b0 - nh
    elif hit == HIT_TOPRIGHT:
        nx, ny = x0, b0 - nh
    elif hit == HIT_BOTTOMLEFT:
        nx, ny = r0 - nw, y0
    elif hit == HIT_RIGHT:
        nx, ny = x0, int(round(cy0 - nh / 2.0))
    elif hit == HIT_LEFT:
        nx, ny = r0 - nw, int(round(cy0 - nh / 2.0))
    elif hit == HIT_BOTTOM:
        nx, ny = int(round(cx0 - nw / 2.0)), y0
    else:  # HIT_TOP
        nx, ny = int(round(cx0 - nw / 2.0)), b0 - nh

    # Keep inside current monitor work area
    nx = max(wx0, min(nx, wx1 - nw))
    ny = max(wy0, min(ny, wy1 - nh))
    return (int(nx), int(ny), int(nw), int(nh))


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", _RECT),
        ("rcWork", _RECT),
        ("dwFlags", wintypes.DWORD),
    ]


class _PAINTSTRUCT(ctypes.Structure):
    _fields_ = [
        ("hdc", wintypes.HDC),
        ("fErase", wintypes.BOOL),
        ("rcPaint", _RECT),
        ("fRestore", wintypes.BOOL),
        ("fIncUpdate", wintypes.BOOL),
        ("rgbReserved", ctypes.c_ubyte * 32),
    ]


if IS_WINDOWS:
    # Private WinDLL handles prevent argtypes collisions with other modules
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _WNDPROC = ctypes.WINFUNCTYPE(
        ctypes.c_ssize_t,
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    )

    class _WNDCLASSEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.UINT),
            ("style", wintypes.UINT),
            ("lpfnWndProc", _WNDPROC),
            ("cbClsExtra", ctypes.c_int),
            ("cbWndExtra", ctypes.c_int),
            ("hInstance", wintypes.HINSTANCE),
            ("hIcon", wintypes.HICON),
            ("hCursor", wintypes.HANDLE),
            ("hbrBackground", wintypes.HBRUSH),
            ("lpszMenuName", wintypes.LPCWSTR),
            ("lpszClassName", wintypes.LPCWSTR),
            ("hIconSm", wintypes.HICON),
        ]

    _kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    _kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    _kernel32.GetLastError.argtypes = []
    _kernel32.GetLastError.restype = wintypes.DWORD

    _user32.DefWindowProcW.argtypes = [
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
    ]
    _user32.DefWindowProcW.restype = ctypes.c_ssize_t

    _user32.RegisterClassExW.argtypes = [ctypes.POINTER(_WNDCLASSEXW)]
    _user32.RegisterClassExW.restype = wintypes.ATOM

    _user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
    ]
    _user32.CreateWindowExW.restype = wintypes.HWND

    _user32.DestroyWindow.argtypes = [wintypes.HWND]
    _user32.DestroyWindow.restype = wintypes.BOOL

    _user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.ShowWindow.restype = wintypes.BOOL

    _user32.IsWindow.argtypes = [wintypes.HWND]
    _user32.IsWindow.restype = wintypes.BOOL

    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(_RECT)]
    _user32.GetWindowRect.restype = wintypes.BOOL

    _user32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.UINT,
    ]
    _user32.SetWindowPos.restype = wintypes.BOOL

    _user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
    _user32.SetWindowRgn.restype = ctypes.c_int

    _user32.SetLayeredWindowAttributes.argtypes = [
        wintypes.HWND, wintypes.COLORREF, ctypes.c_ubyte, wintypes.DWORD,
    ]
    _user32.SetLayeredWindowAttributes.restype = wintypes.BOOL

    _user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
    _user32.LoadCursorW.restype = wintypes.HANDLE

    _user32.SetCursor.argtypes = [wintypes.HANDLE]
    _user32.SetCursor.restype = wintypes.HANDLE

    _user32.GetCursorPos.argtypes = [ctypes.POINTER(_POINT)]
    _user32.GetCursorPos.restype = wintypes.BOOL

    _user32.ScreenToClient.argtypes = [wintypes.HWND, ctypes.POINTER(_POINT)]
    _user32.ScreenToClient.restype = wintypes.BOOL

    _user32.SetCapture.argtypes = [wintypes.HWND]
    _user32.SetCapture.restype = wintypes.HWND

    _user32.GetCapture.argtypes = []
    _user32.GetCapture.restype = wintypes.HWND

    _user32.ReleaseCapture.argtypes = []
    _user32.ReleaseCapture.restype = wintypes.BOOL

    _user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    _user32.SetForegroundWindow.restype = wintypes.BOOL

    _user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    _user32.MonitorFromWindow.restype = wintypes.HMONITOR

    _user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFO)]
    _user32.GetMonitorInfoW.restype = wintypes.BOOL

    _user32.BeginPaint.argtypes = [wintypes.HWND, ctypes.POINTER(_PAINTSTRUCT)]
    _user32.BeginPaint.restype = wintypes.HDC

    _user32.EndPaint.argtypes = [wintypes.HWND, ctypes.POINTER(_PAINTSTRUCT)]
    _user32.EndPaint.restype = wintypes.BOOL

    _user32.FillRect.argtypes = [wintypes.HDC, ctypes.POINTER(_RECT), wintypes.HBRUSH]
    _user32.FillRect.restype = ctypes.c_int

    _gdi32.CreateRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    _gdi32.CreateRectRgn.restype = wintypes.HRGN

    _gdi32.CreatePolygonRgn.argtypes = [ctypes.POINTER(_POINT), ctypes.c_int, ctypes.c_int]
    _gdi32.CreatePolygonRgn.restype = wintypes.HRGN

    _gdi32.CombineRgn.argtypes = [wintypes.HRGN, wintypes.HRGN, wintypes.HRGN, ctypes.c_int]
    _gdi32.CombineRgn.restype = ctypes.c_int

    _gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    _gdi32.DeleteObject.restype = wintypes.BOOL

    _gdi32.GetStockObject.argtypes = [ctypes.c_int]
    _gdi32.GetStockObject.restype = wintypes.HGDIOBJ

    _RESIZE_CLASS_NAME = "ScrcpyUltraResizeOverlayClass"
    _CLASS_REGISTERED = False
    _WNDPROC_REF = None
    _INSTANCES: dict[int, "ResizeOverlay"] = {}
    _CURSOR_CACHE: dict[int, int] = {}

    def _get_cursor(cursor_id: int) -> int:
        cur = _CURSOR_CACHE.get(cursor_id)
        if not cur:
            h = _user32.LoadCursorW(0, ctypes.c_void_p(cursor_id))
            cur = int(h) if h else 0
            if cur:
                _CURSOR_CACHE[cursor_id] = cur
        return cur

    def _dispatch_wndproc(hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        inst = _INSTANCES.get(int(hwnd))
        if inst is not None:
            try:
                res = inst._handle_message(int(hwnd), int(msg), int(wparam), int(lparam))
                if res is not None:
                    return int(res)
            except Exception:
                pass
        return int(_user32.DefWindowProcW(hwnd, msg, wparam, lparam))

    def _ensure_window_class() -> bool:
        global _CLASS_REGISTERED, _WNDPROC_REF
        if _CLASS_REGISTERED:
            return True
        hinst = _kernel32.GetModuleHandleW(None)
        _WNDPROC_REF = _WNDPROC(_dispatch_wndproc)
        wc = _WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
        wc.lpfnWndProc = _WNDPROC_REF
        wc.hInstance = hinst
        wc.hCursor = 0
        wc.hbrBackground = 0
        wc.lpszClassName = _RESIZE_CLASS_NAME
        atom = _user32.RegisterClassExW(ctypes.byref(wc))
        if atom != 0 or _kernel32.GetLastError() == 1410:
            _CLASS_REGISTERED = True
            return True
        return False


def _get_work_area(target_hwnd: int) -> tuple[int, int, int, int]:
    """Return `(left, top, right, bottom)` work area of the monitor containing `target_hwnd`."""
    if IS_WINDOWS and target_hwnd:
        hmon = _user32.MonitorFromWindow(target_hwnd, MONITOR_DEFAULTTONEAREST)
        if hmon:
            mi = _MONITORINFO()
            mi.cbSize = ctypes.sizeof(_MONITORINFO)
            if _user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                w = mi.rcWork
                return (int(w.left), int(w.top), int(w.right), int(w.bottom))
    return (0, 0, 1920, 1080)


def _get_cursor_pos() -> tuple[int, int]:
    pt = _POINT()
    if IS_WINDOWS and _user32.GetCursorPos(ctypes.byref(pt)):
        return (int(pt.x), int(pt.y))
    return (0, 0)


def _build_hollow_ring_rgn(
    target_w: int,
    target_h: int,
    outset: int,
    inset: int,
    radius_px: int,
) -> int:
    """Build hollow ring HRGN: outer rect minus concentric inner target area (squircle or rect)."""
    ow = target_w + 2 * outset
    oh = target_h + 2 * outset
    outer_rgn = _gdi32.CreateRectRgn(0, 0, ow, oh)
    if not outer_rgn:
        return 0

    inner_rgn = 0
    if radius_px > 0 and target_w > inset * 2 + 8 and target_h > inset * 2 + 8:
        pts = sample_squircle_polygon(target_w, target_h, float(radius_px), inset=float(inset))
        if len(pts) >= 4:
            arr = (_POINT * len(pts))(*(_POINT(px + outset, py + outset) for px, py in pts))
            inner_rgn = _gdi32.CreatePolygonRgn(arr, len(pts), ALTERNATE)

    if not inner_rgn:
        ix0 = outset + inset
        iy0 = outset + inset
        ix1 = max(ix0 + 1, outset + target_w - inset)
        iy1 = max(iy0 + 1, outset + target_h - inset)
        inner_rgn = _gdi32.CreateRectRgn(ix0, iy0, ix1, iy1)

    if not inner_rgn:
        _gdi32.DeleteObject(outer_rgn)
        return 0

    ring_rgn = _gdi32.CreateRectRgn(0, 0, 0, 0)
    if not ring_rgn:
        _gdi32.DeleteObject(outer_rgn)
        _gdi32.DeleteObject(inner_rgn)
        return 0

    _gdi32.CombineRgn(ring_rgn, outer_rgn, inner_rgn, RGN_DIFF)
    _gdi32.DeleteObject(outer_rgn)
    _gdi32.DeleteObject(inner_rgn)
    return int(ring_rgn)


class ResizeOverlay:
    """Manages an invisible hollow-ring Win32 resize overlay around a borderless target HWND."""

    def __init__(
        self,
        on_resized: Callable[[int, int, int, int, int, bool], None] | None = None,
    ) -> None:
        self._on_resized = on_resized
        self._hwnd: int | None = None
        self._target_hwnd: int | None = None
        self._visible: bool = False

        # Cached overlay geometry
        self._overlay_x: int = 0
        self._overlay_y: int = 0
        self._overlay_w: int = 0
        self._overlay_h: int = 0
        self._outset: int = OUTSET_BASE_PX
        self._inset: int = INSET_MAX_PX
        self._corner_reach: int = OUTSET_BASE_PX + CORNER_BASE_PX
        self._last_rgn_key: tuple[int, int, int, int, int] | None = None
        self._last_geom: tuple[int, int, int, int] | None = None

        # Active drag session state
        self._true_aspect: float | None = None
        self._dragging: bool = False
        self._drag_hit: int = HIT_NONE
        self._drag_start_cursor: tuple[int, int] = (0, 0)
        self._drag_orig_rect: tuple[int, int, int, int] = (0, 0, 0, 0)
        self._drag_work_rect: tuple[int, int, int, int] = (0, 0, 1920, 1080)
        self._drag_last_rect: tuple[int, int, int, int] | None = None
        self._drag_last_ts: float = 0.0

    @property
    def hwnd(self) -> int | None:
        return self._hwnd

    @property
    def is_visible(self) -> bool:
        return self._visible and bool(self._hwnd)

    @property
    def is_dragging(self) -> bool:
        return self._dragging

    @property
    def outset_px(self) -> int:
        return self._outset

    @property
    def inset_px(self) -> int:
        return self._inset

    @property
    def true_aspect_ratio(self) -> float | None:
        return self._true_aspect

    def set_true_aspect_ratio(self, aspect: float | None) -> None:
        """Set the authoritative phone video aspect ratio (never overwritten by distorted windows)."""
        if aspect is not None and aspect > 0.05:
            self._true_aspect = float(aspect)
        else:
            self._true_aspect = None

    def hit_test_local(self, lx: int, ly: int) -> int:
        """Classify a local overlay coordinate `(lx, ly)` into one of the 8 resize directions."""
        ow, oh = self._overlay_w, self._overlay_h
        if ow <= 0 or oh <= 0 or lx < 0 or ly < 0 or lx >= ow or ly >= oh:
            return HIT_NONE

        c = min(self._corner_reach, max(1, min(ow, oh) // 3))
        near_left = lx < c
        near_right = lx >= ow - c
        near_top = ly < c
        near_bottom = ly >= oh - c

        if near_top and near_left:
            return HIT_TOPLEFT
        if near_top and near_right:
            return HIT_TOPRIGHT
        if near_bottom and near_left:
            return HIT_BOTTOMLEFT
        if near_bottom and near_right:
            return HIT_BOTTOMRIGHT

        band = self._outset + self._inset + 2
        if lx < band:
            return HIT_LEFT
        if lx >= ow - band:
            return HIT_RIGHT
        if ly < band:
            return HIT_TOP
        if ly >= oh - band:
            return HIT_BOTTOM
        return HIT_NONE

    def _ensure_created(self) -> int | None:
        if not IS_WINDOWS:
            return None
        if self._hwnd and _user32.IsWindow(self._hwnd):
            return self._hwnd
        if not _ensure_window_class():
            return None

        # Do NOT set WS_EX_NOACTIVATE: ShowWindow uses SW_SHOWNOACTIVATE so syncing never
        # steals focus, while clicking an edge activates the unowned toolwindow so Win32
        # SetCapture delivers full system-wide WM_MOUSEMOVE even outside the thin ring.
        ex_style = WS_EX_LAYERED | WS_EX_TOOLWINDOW
        hinst = _kernel32.GetModuleHandleW(None)
        hwnd = _user32.CreateWindowExW(
            ex_style,
            _RESIZE_CLASS_NAME,
            "",
            WS_POPUP,
            0,
            0,
            1,
            1,
            0,
            0,
            hinst,
            None,
        )
        if not hwnd:
            return None

        hwnd_int = int(hwnd)
        # Alpha 1/255 = visually 100% invisible, while preserving Win32 mouse hit-testing
        _user32.SetLayeredWindowAttributes(hwnd_int, 0, 1, LWA_ALPHA)
        self._hwnd = hwnd_int
        _INSTANCES[hwnd_int] = self
        self._visible = False
        self._last_rgn_key = None
        self._last_geom = None
        return hwnd_int

    def sync(
        self,
        target_hwnd: int,
        left: int,
        top: int,
        width: int,
        height: int,
        radius_px: int,
        dpi: int,
    ) -> None:
        """Position and reshape the hollow resize ring tightly around `target_hwnd`."""
        overlay_hwnd = self._ensure_created()
        if not overlay_hwnd or width < 40 or height < 40:
            return

        self._target_hwnd = int(target_hwnd)
        scale = max(1.0, float(dpi) / 96.0)
        outset = max(OUTSET_BASE_PX, int(round(OUTSET_BASE_PX * scale)))
        inset = INSET_MAX_PX
        corner_arm = max(CORNER_BASE_PX, int(round(CORNER_BASE_PX * scale)))
        eff_radius = max(0, int(radius_px))
        # Extend corner grab slightly along rounded bezel arc so users hit diagonal right on the curve
        corner_reach = outset + max(corner_arm, int(round(eff_radius * 0.85)))

        ox = int(left) - outset
        oy = int(top) - outset
        ow = int(width) + 2 * outset
        oh = int(height) + 2 * outset

        self._outset = outset
        self._inset = inset
        self._corner_reach = corner_reach
        self._overlay_x = ox
        self._overlay_y = oy
        self._overlay_w = ow
        self._overlay_h = oh

        geom = (ox, oy, ow, oh)
        if geom != self._last_geom:
            if self._last_geom is not None and self._last_geom[2:] == (ow, oh):
                _user32.SetWindowPos(
                    overlay_hwnd,
                    0,
                    ox,
                    oy,
                    0,
                    0,
                    SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER,
                )
            else:
                _user32.SetWindowPos(
                    overlay_hwnd,
                    0,
                    ox,
                    oy,
                    ow,
                    oh,
                    SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER,
                )
            self._last_geom = geom

        rgn_key = (int(width), int(height), eff_radius, outset, inset)
        if rgn_key != self._last_rgn_key:
            hrgn = _build_hollow_ring_rgn(int(width), int(height), outset, inset, eff_radius)
            if hrgn:
                res = _user32.SetWindowRgn(overlay_hwnd, hrgn, False)
                if res == 0:
                    _gdi32.DeleteObject(hrgn)
                else:
                    self._last_rgn_key = rgn_key

        if not self._visible:
            _user32.ShowWindow(overlay_hwnd, SW_SHOWNOACTIVATE)
            self._visible = True

    def hide(self) -> None:
        self._cancel_drag_capture()
        if IS_WINDOWS and self._hwnd and self._visible and _user32.IsWindow(self._hwnd):
            _user32.ShowWindow(self._hwnd, SW_HIDE)
        self._visible = False

    def destroy(self) -> None:
        self._cancel_drag_capture()
        if IS_WINDOWS and self._hwnd:
            _INSTANCES.pop(self._hwnd, None)
            if _user32.IsWindow(self._hwnd):
                _user32.DestroyWindow(self._hwnd)
        self._hwnd = None
        self._target_hwnd = None
        self._true_aspect = None
        self._visible = False
        self._last_rgn_key = None
        self._last_geom = None

    # -------------------------------------------------------- Drag Operations
    def _cancel_drag_capture(self) -> None:
        was_dragging = self._dragging
        self._dragging = False
        self._drag_hit = HIT_NONE
        if was_dragging and IS_WINDOWS and self._hwnd:
            try:
                if int(_user32.GetCapture() or 0) == self._hwnd:
                    _user32.ReleaseCapture()
            except Exception:
                pass

    def _hit_test_screen_cursor(self) -> int:
        if not IS_WINDOWS or not self._hwnd:
            return HIT_NONE
        pt = _POINT()
        if not _user32.GetCursorPos(ctypes.byref(pt)):
            return HIT_NONE
        _user32.ScreenToClient(self._hwnd, ctypes.byref(pt))
        return self.hit_test_local(int(pt.x), int(pt.y))

    def begin_drag(self, hit: int, start_screen_x: int, start_screen_y: int, capture: bool = True) -> bool:
        """Start an aspect-locked resize drag for `hit` from screen coordinates."""
        if not IS_WINDOWS or hit == HIT_NONE:
            return False
        target = self._target_hwnd
        if not target or not _user32.IsWindow(target):
            return False

        rect = _RECT()
        if not _user32.GetWindowRect(target, ctypes.byref(rect)):
            return False
        w0 = int(rect.right - rect.left)
        h0 = int(rect.bottom - rect.top)
        if w0 < 40 or h0 < 40:
            return False

        self._dragging = True
        self._drag_hit = hit
        self._drag_start_cursor = (int(start_screen_x), int(start_screen_y))
        self._drag_orig_rect = (int(rect.left), int(rect.top), w0, h0)
        self._drag_work_rect = _get_work_area(target)
        self._drag_last_rect = self._drag_orig_rect
        self._drag_last_ts = 0.0

        if capture and self._hwnd:
            # Place target_hwnd right beneath overlay_hwnd so it rises cleanly together
            _user32.SetWindowPos(
                target,
                self._hwnd,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER,
            )
            _user32.SetCapture(self._hwnd)
            if self._on_resized is not None:
                self._on_resized(target, *self._drag_orig_rect, False)
        cur = _get_cursor(_HIT_CURSOR_ID.get(hit, IDC_ARROW))
        if cur:
            _user32.SetCursor(cur)
        return True

    def update_drag(self, screen_x: int, screen_y: int, *, is_final: bool = False) -> tuple[int, int, int, int] | None:
        """Apply proportional resize for the current screen cursor position."""
        if not self._dragging or not IS_WINDOWS:
            return None
        target = self._target_hwnd
        if not target or not _user32.IsWindow(target):
            self._cancel_drag_capture()
            return None

        now = time.perf_counter()
        if not is_final and (now - self._drag_last_ts) < DRAG_THROTTLE_SEC:
            return None

        dx = int(screen_x) - self._drag_start_cursor[0]
        dy = int(screen_y) - self._drag_start_cursor[1]
        new_rect = compute_aspect_locked_rect(
            self._drag_hit,
            self._drag_orig_rect,
            dx,
            dy,
            self._drag_work_rect,
            min_short=MIN_SHORT_EDGE_PX,
            target_aspect=self._true_aspect,
        )

        if new_rect != self._drag_last_rect:
            nx, ny, nw, nh = new_rect
            _user32.SetWindowPos(
                target,
                0,
                nx,
                ny,
                nw,
                nh,
                SWP_NOZORDER | SWP_NOACTIVATE,
            )
            self._drag_last_rect = new_rect
            self._drag_last_ts = now
            if self._on_resized is not None:
                self._on_resized(target, nx, ny, nw, nh, is_final)
        elif is_final and self._on_resized is not None:
            nx, ny, nw, nh = new_rect
            self._on_resized(target, nx, ny, nw, nh, True)

        return new_rect

    def end_drag(self, screen_x: int | None = None, screen_y: int | None = None) -> tuple[int, int, int, int] | None:
        """Finish an active drag with an unthrottled exact sync and release mouse capture."""
        if not self._dragging:
            return None
        result: tuple[int, int, int, int] | None = None
        if screen_x is not None and screen_y is not None:
            result = self.update_drag(screen_x, screen_y, is_final=True)
        elif self._target_hwnd and IS_WINDOWS and _user32.IsWindow(self._target_hwnd):
            rect = _RECT()
            if _user32.GetWindowRect(self._target_hwnd, ctypes.byref(rect)):
                result = (
                    int(rect.left),
                    int(rect.top),
                    int(rect.right - rect.left),
                    int(rect.bottom - rect.top),
                )
                if self._on_resized is not None:
                    self._on_resized(self._target_hwnd, *result, True)
        target = self._target_hwnd
        self._cancel_drag_capture()
        # Hand foreground keyboard focus cleanly back to scrcpy after drag completes
        if IS_WINDOWS and target and _user32.IsWindow(target):
            try:
                _user32.SetForegroundWindow(target)
            except Exception:
                pass
        return result

    # ----------------------------------------------------------- Win32 WndProc
    def _handle_message(self, hwnd: int, msg: int, _wparam: int, lparam: int) -> int | None:
        if msg == WM_MOUSEACTIVATE:
            return MA_ACTIVATE

        if msg == WM_ERASEBKGND:
            return 1

        if msg == WM_PAINT:
            ps = _PAINTSTRUCT()
            hdc = _user32.BeginPaint(hwnd, ctypes.byref(ps))
            if hdc:
                brush = _gdi32.GetStockObject(BLACK_BRUSH)
                _user32.FillRect(hdc, ctypes.byref(ps.rcPaint), brush)
            _user32.EndPaint(hwnd, ctypes.byref(ps))
            return 0

        if msg == WM_SETCURSOR:
            if (lparam & 0xFFFF) == HTCLIENT:
                hit = self._drag_hit if self._dragging else self._hit_test_screen_cursor()
                cur = _get_cursor(_HIT_CURSOR_ID.get(hit, IDC_ARROW))
                if cur:
                    _user32.SetCursor(cur)
                return 1
            return None

        if msg == WM_LBUTTONDOWN:
            hit = self._hit_test_screen_cursor()
            if hit == HIT_NONE:
                lx = ctypes.c_short(lparam & 0xFFFF).value
                ly = ctypes.c_short((lparam >> 16) & 0xFFFF).value
                hit = self.hit_test_local(int(lx), int(ly))
            cx, cy = _get_cursor_pos()
            self.begin_drag(hit, cx, cy, capture=True)
            return 0

        if msg == WM_MOUSEMOVE:
            if self._dragging:
                cx, cy = _get_cursor_pos()
                self.update_drag(cx, cy, is_final=False)
            return 0

        if msg == WM_LBUTTONUP:
            if self._dragging:
                cx, cy = _get_cursor_pos()
                self.end_drag(cx, cy)
            return 0

        if msg == WM_CAPTURECHANGED:
            if self._dragging:
                self.end_drag()
            return 0

        return None
