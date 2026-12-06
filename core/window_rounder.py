"""External Win32 rounded-corner manager for official scrcpy mirror windows.

Operates strictly out-of-process via Win32 APIs (zero modification to `internal/`):
- Windows 10 & Windows 11 (custom radius): Precision circular-arc `CreatePolygonRgn`
  + `SetWindowRgn`, optionally paired with an 8-bit Per-Pixel Alpha click-through
  slim bezel (`BezelOverlay`) that completely conceals 1-bit GDI staircase edges
  on both the inner (video) and outer (desktop) curves.
- Windows 11 (native mode, Build >= 22000): `DwmSetWindowAttribute` with
  `DWMWA_WINDOW_CORNER_PREFERENCE = DWMWCP_ROUND` for GPU anti-aliased corners.
"""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes

from PySide6.QtCore import QObject, QTimer, Signal

from core.bezel_overlay import (
    CLIP_INSET_WITH_BEZEL_PX,
    BezelOverlay,
    sample_squircle_polygon,
)
from core.hardware_advisor import sys_build_number
from core.resize_overlay import MIN_SHORT_EDGE_PX, ResizeOverlay, compute_snapped_rect

IS_WINDOWS = sys.platform == "win32"

# Win32 constants
GW_HWNDPREV = 3
GW_OWNER = 4
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080

HWND_TOP = 0
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_NOOWNERZORDER = 0x0200

VK_LBUTTON = 0x01
VK_RBUTTON = 0x02

EVENT_SYSTEM_FOREGROUND = 0x0003
EVENT_SYSTEM_MOVESIZESTART = 0x000A
EVENT_SYSTEM_MOVESIZEEND = 0x000B
EVENT_SYSTEM_MINIMIZESTART = 0x0016
EVENT_SYSTEM_MINIMIZEEND = 0x0017
EVENT_OBJECT_SHOW = 0x8002
EVENT_OBJECT_HIDE = 0x8003
EVENT_OBJECT_LOCATIONCHANGE = 0x800B
WINEVENT_OUTOFCONTEXT = 0x0000
WINEVENT_SKIPOWNPROCESS = 0x0002
OBJID_WINDOW = 0

MONITOR_DEFAULTTONULL = 0
MONITOR_DEFAULTTOPRIMARY = 1
MONITOR_DEFAULTTONEAREST = 2
ALTERNATE = 1

DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWCP_DEFAULT = 0
DWMWCP_DONOTROUND = 1
DWMWCP_ROUND = 2

# Aspect-ratio snap & Win+D restore fade tuning
ASPECT_MAX_PIXEL_ERR = 2.0      # Snap whenever width/height deviates by > 2 physical px
ASPECT_TOLERANCE = 0.0025       # Secondary relative tolerance (< 0.25%)
ASPECT_SNAP_DEBOUNCE_MS = 120   # Settle delay after external AltSnap drag finishes
ROTATION_RESYNC_MS = 70         # Brief settle delay after scrcpy rotates its own window
RESTORE_MIN_DELAY_SEC = 0.24    # Covers Win10 ~180-240ms restore/Win+D animation
RESTORE_MAX_WAIT_SEC = 0.45     # Upper bound so restore never stalls
FADE_DURATION_SEC = 0.105       # ~105ms silky 0 -> 255 cubic ease-out fade-in


def _aspect_pixel_error(width: int, height: int, target_ar: float) -> float:
    """Return physical pixel error from `target_ar` (min across width and height adjustments)."""
    if width <= 0 or height <= 0 or target_ar <= 0.05:
        return 0.0
    err_h = abs(float(height) - (float(width) / target_ar))
    err_w = abs(float(width) - (float(height) * target_ar))
    return min(err_w, err_h)


def _needs_aspect_snap(width: int, height: int, target_ar: float) -> bool:
    """Return True when window aspect deviates enough to produce visible black bars (> 2px)."""
    if width <= 0 or height <= 0 or target_ar <= 0.05:
        return False
    cur_ar = float(width) / float(height)
    rel_err = abs(cur_ar - target_ar) / target_ar
    return _aspect_pixel_error(width, height, target_ar) > ASPECT_MAX_PIXEL_ERR and rel_err > ASPECT_TOLERANCE


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class _POINT(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_long),
        ("y", ctypes.c_long),
    ]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", _RECT),
        ("rcWork", _RECT),
        ("dwFlags", wintypes.DWORD),
    ]


if IS_WINDOWS:
    _user32 = ctypes.windll.user32
    _gdi32 = ctypes.windll.gdi32
    try:
        _dwmapi = ctypes.windll.dwmapi
    except Exception:
        _dwmapi = None

    _ENUMWINDOWSPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _WINEVENTPROC = ctypes.WINFUNCTYPE(
        None,
        wintypes.HANDLE,  # hWinEventHook
        wintypes.DWORD,   # event
        wintypes.HWND,    # hwnd
        wintypes.LONG,    # idObject
        wintypes.LONG,    # idChild
        wintypes.DWORD,   # dwEventThread
        wintypes.DWORD,   # dwmsEventTime
    )

    # Explicitly declare x64-safe argtypes & restypes (prevents 32-bit handle truncation)
    _user32.EnumWindows.argtypes = [_ENUMWINDOWSPROC, wintypes.LPARAM]
    _user32.EnumWindows.restype = wintypes.BOOL

    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _user32.GetWindowThreadProcessId.restype = wintypes.DWORD

    _user32.IsWindow.argtypes = [wintypes.HWND]
    _user32.IsWindow.restype = wintypes.BOOL

    _user32.IsWindowVisible.argtypes = [wintypes.HWND]
    _user32.IsWindowVisible.restype = wintypes.BOOL

    _user32.IsZoomed.argtypes = [wintypes.HWND]
    _user32.IsZoomed.restype = wintypes.BOOL

    _user32.IsIconic.argtypes = [wintypes.HWND]
    _user32.IsIconic.restype = wintypes.BOOL

    _user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    _user32.GetWindow.restype = wintypes.HWND

    _user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.GetWindowLongW.restype = ctypes.c_long

    _user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user32.GetClassNameW.restype = ctypes.c_int

    _user32.FindWindowExW.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
    ]
    _user32.FindWindowExW.restype = wintypes.HWND

    _user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    _user32.GetAsyncKeyState.restype = ctypes.c_short

    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(_RECT)]
    _user32.GetWindowRect.restype = wintypes.BOOL

    _user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(_RECT)]
    _user32.GetClientRect.restype = wintypes.BOOL

    _user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(_POINT)]
    _user32.ClientToScreen.restype = wintypes.BOOL

    _user32.MonitorFromRect.argtypes = [ctypes.POINTER(_RECT), wintypes.DWORD]
    _user32.MonitorFromRect.restype = wintypes.HMONITOR

    _user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
    _user32.SetWindowRgn.restype = ctypes.c_int

    _user32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    _user32.SetWindowPos.restype = wintypes.BOOL

    _user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    _user32.MonitorFromWindow.restype = wintypes.HMONITOR

    _user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFO)]
    _user32.GetMonitorInfoW.restype = wintypes.BOOL

    _user32.SetWinEventHook.argtypes = [
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HMODULE,
        _WINEVENTPROC,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
    ]
    _user32.SetWinEventHook.restype = wintypes.HANDLE

    _user32.UnhookWinEvent.argtypes = [wintypes.HANDLE]
    _user32.UnhookWinEvent.restype = wintypes.BOOL

    _gdi32.CreateRoundRectRgn.argtypes = [
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
    ]
    _gdi32.CreateRoundRectRgn.restype = wintypes.HRGN

    _gdi32.CreatePolygonRgn.argtypes = [
        ctypes.POINTER(_POINT),
        ctypes.c_int,
        ctypes.c_int,
    ]
    _gdi32.CreatePolygonRgn.restype = wintypes.HRGN

    _gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    _gdi32.DeleteObject.restype = wintypes.BOOL

    try:
        _user32.GetDpiForWindow.argtypes = [wintypes.HWND]
        _user32.GetDpiForWindow.restype = wintypes.UINT
        _HAS_DPI_API = True
    except AttributeError:
        _HAS_DPI_API = False

    if _dwmapi is not None:
        _dwmapi.DwmSetWindowAttribute.argtypes = [
            wintypes.HWND,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        _dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long

        _dwmapi.DwmGetWindowAttribute.argtypes = [
            wintypes.HWND,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        _dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long


def is_win11_or_newer() -> bool:
    """Return True on Windows 11+ (Build >= 22000) where DWM native rounding exists."""
    return IS_WINDOWS and sys_build_number() >= 22000


def _get_window_dpi(hwnd: int) -> int:
    if not IS_WINDOWS or not _HAS_DPI_API:
        return 96
    try:
        dpi = int(_user32.GetDpiForWindow(hwnd))
        return dpi if dpi >= 72 else 96
    except Exception:
        return 96


def _get_client_screen_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    """Return physical `(client_x, client_y, client_w, client_h)` matching scrcpy --window-* flags.

    In borderless mode this equals GetWindowRect; in bordered mode it excludes OS borders
    and titlebar so passing it back to scrcpy --window-x/y/width/height produces zero drift.
    """
    if not IS_WINDOWS or not hwnd:
        return None
    cr = _RECT()
    if not _user32.GetClientRect(hwnd, ctypes.byref(cr)):
        return None
    cw = int(cr.right - cr.left)
    ch = int(cr.bottom - cr.top)
    if cw < 40 or ch < 40:
        return None
    pt = _POINT(0, 0)
    if not _user32.ClientToScreen(hwnd, ctypes.byref(pt)):
        return None
    return (int(pt.x), int(pt.y), cw, ch)


def clamp_mirror_rect_to_monitors(
    x: int | None,
    y: int | None,
    w: int | None,
    h: int | None,
    *,
    borderless: bool = True,
) -> tuple[int | None, int | None, int | None, int | None]:
    """Clamp remembered physical mirror client-area geometry safely onto connected monitors.

    If saved `(x, y)` no longer intersects ANY connected monitor (e.g., an external display
    was unplugged), `(x, y)` gracefully falls back to `(None, None)` so scrcpy centers on the
    primary display instead of opening off-screen or jammed against an edge.
    """
    has_size = w is not None and h is not None and int(w) >= 160 and int(h) >= 160
    has_pos = x is not None and y is not None
    if not has_size and not has_pos:
        return (None, None, None, None)

    rw = int(w) if has_size else None
    rh = int(h) if has_size else None
    rx = int(x) if has_pos else None
    ry = int(y) if has_pos else None

    if not IS_WINDOWS:
        return (rx, ry, rw, rh)

    probe_w = rw if rw is not None else 540
    probe_h = rh if rh is not None else 360
    probe_x = rx if rx is not None else 100
    probe_y = ry if ry is not None else 100
    probe = _RECT(probe_x, probe_y, probe_x + probe_w, probe_y + probe_h)

    if has_pos:
        hmon_exact = _user32.MonitorFromRect(ctypes.byref(probe), MONITOR_DEFAULTTONULL)
        if not hmon_exact:
            # Saved coordinates are completely outside all connected displays -> fall back to center
            rx = None
            ry = None
            hmon = _user32.MonitorFromRect(ctypes.byref(probe), MONITOR_DEFAULTTOPRIMARY)
        else:
            hmon = hmon_exact
    else:
        hmon = _user32.MonitorFromRect(ctypes.byref(probe), MONITOR_DEFAULTTOPRIMARY)

    if not hmon:
        return (rx, ry, rw, rh)

    mi = _MONITORINFO()
    mi.cbSize = ctypes.sizeof(_MONITORINFO)
    if not _user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
        return (rx, ry, rw, rh)

    work = mi.rcWork
    work_w = max(240, int(work.right - work.left))
    work_h = max(240, int(work.bottom - work.top))
    top_margin = 0 if borderless else 48
    side_margin = 0 if borderless else 16

    if rw is not None and rh is not None:
        max_w = max(220, work_w - side_margin * 2)
        max_h = max(220, work_h - top_margin - side_margin)
        if rw > max_w or rh > max_h:
            scale = min(max_w / float(rw), max_h / float(rh))
            rw = max(160, int(round(rw * scale)))
            rh = max(160, int(round(rh * scale)))

    if rx is not None and ry is not None:
        eff_w = rw if rw is not None else min(540, work_w)
        eff_h = rh if rh is not None else min(360, work_h)
        min_x = int(work.left) + side_margin
        max_x = max(min_x, int(work.right) - eff_w - side_margin)
        min_y = int(work.top) + top_margin
        max_y = max(min_y, int(work.bottom) - eff_h - side_margin)
        rx = max(min_x, min(rx, max_x))
        ry = max(min_y, min(ry, max_y))

    return (rx, ry, rw, rh)


def _get_work_area_for_hwnd(hwnd: int) -> tuple[int, int, int, int]:
    if IS_WINDOWS and hwnd:
        hmon = _user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
        if hmon:
            mi = _MONITORINFO()
            mi.cbSize = ctypes.sizeof(_MONITORINFO)
            if _user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                w = mi.rcWork
                return (int(w.left), int(w.top), int(w.right), int(w.bottom))
    return (0, 0, 1920, 1080)


def _is_window_cloaked(hwnd: int) -> bool:
    if not IS_WINDOWS or _dwmapi is None or not hwnd:
        return False
    cloaked = ctypes.c_uint32(0)
    try:
        hr = _dwmapi.DwmGetWindowAttribute(
            hwnd,
            DWMWA_CLOAKED,
            ctypes.byref(cloaked),
            ctypes.sizeof(cloaked),
        )
        return hr == 0 and cloaked.value != 0
    except Exception:
        return False


def _get_dwm_extended_bounds(hwnd: int) -> tuple[int, int, int, int] | None:
    if not IS_WINDOWS or _dwmapi is None or not hwnd:
        return None
    r = _RECT()
    try:
        hr = _dwmapi.DwmGetWindowAttribute(
            hwnd,
            DWMWA_EXTENDED_FRAME_BOUNDS,
            ctypes.byref(r),
            ctypes.sizeof(r),
        )
        if hr == 0:
            return (int(r.left), int(r.top), int(r.right - r.left), int(r.bottom - r.top))
    except Exception:
        pass
    return None


def _is_covered_by_desktop_shell(hwnd: int) -> bool:
    """Detect Windows 10 Win+D 'Show Desktop' where WorkerW/Progman rises above `hwnd`."""
    if not IS_WINDOWS or not hwnd:
        return False
    buf = ctypes.create_unicode_buffer(64)
    cur = int(_user32.GetWindow(hwnd, GW_HWNDPREV) or 0)
    hops = 0
    while cur and hops < 80:
        if _user32.IsWindowVisible(cur):
            n = _user32.GetClassNameW(cur, buf, 64)
            if n > 0 and buf.value in ("WorkerW", "Progman"):
                if _user32.FindWindowExW(cur, 0, "SHELLDLL_DefView", None):
                    return True
        cur = int(_user32.GetWindow(cur, GW_HWNDPREV) or 0)
        hops += 1
    return False


def _is_target_hidden_state(hwnd: int) -> bool:
    """Return True if target window is minimized, invisible, DWM-cloaked, offscreen, or behind Win+D."""
    if not IS_WINDOWS or not hwnd or not _user32.IsWindow(hwnd):
        return True
    if not _user32.IsWindowVisible(hwnd) or _user32.IsIconic(hwnd):
        return True
    if _is_window_cloaked(hwnd):
        return True
    rect = _RECT()
    if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return True
    if rect.left <= -30000 or rect.top <= -30000:
        return True
    if (rect.right - rect.left) < 40 or (rect.bottom - rect.top) < 40:
        return True
    if _is_covered_by_desktop_shell(hwnd):
        return True
    return False


def _is_fullscreen_or_maximized(hwnd: int, rect: _RECT) -> bool:
    """Detect whether target window is maximized or covering the entire monitor."""
    if _user32.IsZoomed(hwnd):
        return True
    hmon = _user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
    if not hmon:
        return False
    mi = _MONITORINFO()
    mi.cbSize = ctypes.sizeof(_MONITORINFO)
    if not _user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
        return False
    mon = mi.rcMonitor
    tol = 2
    return (
        rect.left <= mon.left + tol
        and rect.top <= mon.top + tol
        and rect.right >= mon.right - tol
        and rect.bottom >= mon.bottom - tol
    )


def _find_scrcpy_window(pid: int) -> int | None:
    """Locate the primary visible top-level window belonging to `pid`."""
    if not IS_WINDOWS or pid <= 0:
        return None

    found: list[tuple[int, int]] = []  # (area, hwnd)

    def _enum_cb(hwnd: int, _lparam: int) -> bool:
        wpid = wintypes.DWORD(0)
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if int(wpid.value) != pid:
            return True
        if not _user32.IsWindowVisible(hwnd):
            return True
        if _user32.GetWindow(hwnd, GW_OWNER):
            return True
        ex_style = int(_user32.GetWindowLongW(hwnd, GWL_EXSTYLE))
        if ex_style & WS_EX_TOOLWINDOW:
            return True
        rect = _RECT()
        if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return True
        w = rect.right - rect.left
        h = rect.bottom - rect.top
        if w >= 80 and h >= 80:
            found.append((w * h, int(hwnd)))
        return True

    cb = _ENUMWINDOWSPROC(_enum_cb)
    _user32.EnumWindows(cb, 0)
    if not found:
        return None
    found.sort(key=lambda item: item[0], reverse=True)
    return found[0][1]


def _create_smooth_round_rect_rgn(width: int, height: int, radius: int, inset: float = 0.0) -> int:
    """Build an Apple G2 continuous-curvature squircle HRGN via CreatePolygonRgn.

    Samples directly from the exact same Apple iOS G2 Bezier curve used by
    `BezelOverlay`, so the 1-bit window clip and the ultra-thin anti-aliased edge
    remain strictly concentric at every angle.
    """
    pts = sample_squircle_polygon(width, height, float(radius), inset=inset)
    if len(pts) >= 4:
        arr = (_POINT * len(pts))(*(_POINT(px, py) for px, py in pts))
        hrgn = _gdi32.CreatePolygonRgn(arr, len(pts), ALTERNATE)
        if hrgn:
            return int(hrgn)
    ins_i = int(round(inset))
    return int(
        _gdi32.CreateRoundRectRgn(
            ins_i, ins_i, width - ins_i + 1, height - ins_i + 1, radius * 2, radius * 2
        )
    )


def _set_dwm_corner_preference(hwnd: int, pref: int) -> bool:
    if not IS_WINDOWS or _dwmapi is None or not is_win11_or_newer():
        return False
    val = ctypes.c_int(pref)
    hr = _dwmapi.DwmSetWindowAttribute(
        hwnd,
        DWMWA_WINDOW_CORNER_PREFERENCE,
        ctypes.byref(val),
        ctypes.sizeof(val),
    )
    return hr == 0


class WindowRounder(QObject):
    """Attaches to a borderless scrcpy process to maintain G2 corners, bezel, glow, and 8-way resize.

    Also provides 100% read-only client-area geometry tracking (`track_geometry_only`) for
    bordered mode so both bordered and borderless sessions remember their last size & position.
    """

    attached = Signal(int)  # hwnd (borderless mode only)
    mirror_geometry_changed = Signal(int, int, int, int)  # client_x, client_y, client_w, client_h

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pid: int = 0
        self._hwnd: int | None = None
        self._track_hwnd: int | None = None
        self._borderless: bool = False
        self._track_geometry_only: bool = False
        self._enabled: bool = True
        self._radius: int = 24
        self._mode: str = "custom"  # "custom" | "native"
        self._smooth_bezel: bool = True
        self._window_glow: bool = False

        self._bezel = BezelOverlay()
        self._resizer = ResizeOverlay(on_resized=self._on_resizer_drag_resized)

        self._pid_hook: int | None = None
        self._pid_cb_ref = None
        self._fg_hook: int | None = None
        self._fg_cb_ref = None

        # True visible video aspect ratio (never polluted by hardware-padded D3D11VA surfaces)
        self._true_aspect: float | None = None
        self._fallback_aspect: float | None = None
        self._device_screen_size: tuple[int, int] | None = None
        self._hw_tex_events: int = 0
        self._expected_hw_landscape: bool | None = None
        self._last_good_rect: tuple[int, int, int, int] | None = None
        self._last_valid_client_rect: tuple[int, int, int, int] | None = None

        # Win+D / minimize restore animation synchronization + smooth fade-in state
        self._needs_restore_sync: bool = False
        self._restore_pending: bool = False
        self._restore_started_ts: float = 0.0
        self._restore_last_bounds: tuple[int, int, int, int] | None = None
        self._restore_stable_ticks: int = 0
        self._fade_start_ts: float = 0.0

        # Region cache avoids redundant SetWindowRgn calls during pure window dragging
        self._last_rgn_state: tuple[int, int, int, int, str, bool, bool] | None = None

        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._on_poll_tick)

        self._snap_timer = QTimer(self)
        self._snap_timer.setSingleShot(True)
        self._snap_timer.timeout.connect(self._on_aspect_snap_timeout)

        self._rotation_timer = QTimer(self)
        self._rotation_timer.setSingleShot(True)
        self._rotation_timer.timeout.connect(self._on_rotation_resync_timeout)

        self._restore_timer = QTimer(self)
        self._restore_timer.setInterval(25)
        self._restore_timer.timeout.connect(self._on_restore_poll_tick)

        self._fade_timer = QTimer(self)
        self._fade_timer.setInterval(16)
        self._fade_timer.timeout.connect(self._on_fade_tick)

    @property
    def target_hwnd(self) -> int | None:
        return self._hwnd

    @property
    def bezel_hwnd(self) -> int | None:
        return self._bezel.hwnd

    @property
    def resizer_hwnd(self) -> int | None:
        return self._resizer.hwnd

    @property
    def resizer(self) -> ResizeOverlay:
        return self._resizer

    @property
    def bezel(self) -> BezelOverlay:
        return self._bezel

    @property
    def true_aspect_ratio(self) -> float | None:
        return self._true_aspect or self._fallback_aspect

    @property
    def is_restore_pending(self) -> bool:
        return self._restore_pending

    @property
    def last_valid_client_rect(self) -> tuple[int, int, int, int] | None:
        """Last non-minimized, non-fullscreen physical client rect `(x, y, w, h)`."""
        return self._last_valid_client_rect

    def track_geometry_only(self, pid: int) -> None:
        """Read-only window geometry tracking for bordered mode (zero SetWindowRgn/overlays)."""
        self.detach()
        if not IS_WINDOWS or pid <= 0:
            return

        self._pid = int(pid)
        self._hwnd = None
        self._track_hwnd = None
        self._borderless = False
        self._track_geometry_only = True

        self._pid_cb_ref = _WINEVENTPROC(self._on_pid_win_event)
        pid_hook = _user32.SetWinEventHook(
            EVENT_SYSTEM_MOVESIZESTART,
            EVENT_OBJECT_LOCATIONCHANGE,
            None,
            self._pid_cb_ref,
            self._pid,
            0,
            WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS,
        )
        if pid_hook:
            self._pid_hook = int(pid_hook)

        self._poll_timer.start(150)
        self._on_poll_tick()

    def _record_valid_client_rect(self, hwnd: int) -> None:
        """Record non-minimized, non-fullscreen client geometry for session persistence."""
        if not IS_WINDOWS or not hwnd or _is_target_hidden_state(hwnd):
            return
        wrect = _RECT()
        if not _user32.GetWindowRect(hwnd, ctypes.byref(wrect)):
            return
        if _is_fullscreen_or_maximized(hwnd, wrect):
            return
        crect = _get_client_screen_rect(hwnd)
        if crect is None or crect[2] < 160 or crect[3] < 160:
            return
        if crect != self._last_valid_client_rect:
            self._last_valid_client_rect = crect
            self.mirror_geometry_changed.emit(*crect)

    def _refine_aspect_with_device(self, raw_ar: float) -> float:
        """Refine an integer-rounded client AR with exact ADB screen ratio when within 0.8%."""
        if raw_ar <= 0.05:
            return raw_ar
        if self._device_screen_size is not None:
            dw, dh = self._device_screen_size
            if dw > 0 and dh > 0:
                hi, lo = float(max(dw, dh)), float(min(dw, dh))
                dev_ar = (hi / lo) if raw_ar >= 1.0 else (lo / hi)
                if abs(raw_ar - dev_ar) / dev_ar <= 0.008:
                    return dev_ar
        return raw_ar

    def set_true_aspect_ratio(
        self,
        tex_width: int,
        tex_height: int,
        *,
        is_hw_padded: bool = False,
    ) -> None:
        """Handle scrcpy texture telemetry without letting hardware-padded surfaces pollute AR.

        - `is_hw_padded=False` (unpadded `Texture: WxH`): authoritative exact visible frame size.
        - `is_hw_padded=True` (`Texture (D3D11VA): WxH` etc.): GPU surface is padded to 16/64/128px
          hardware stride (e.g. 2560x1792 for 2520x1680 HEVC), so NEVER adopt `tex_width/tex_height`!
          Instead use subsequent events as rotation/resize triggers to re-read scrcpy's exact
          unpadded client aspect ratio (which scrcpy itself sets via SDL_SetWindowSize).
        """
        if tex_width <= 0 or tex_height <= 0:
            return

        if not is_hw_padded:
            ar = float(tex_width) / float(tex_height)
            self._true_aspect = ar
            self._resizer.set_true_aspect_ratio(ar)
            self._rotation_timer.stop()
            if (
                self._borderless
                and self._hwnd
                and not self._resizer.is_dragging
                and not self._restore_pending
                and not self._needs_restore_sync
                and IS_WINDOWS
                and _user32.IsWindow(self._hwnd)
            ):
                self._calibrate_hwnd_aspect_now(self._hwnd)
            return

        # Hardware-padded surface (D3D11VA / VA-API / VideoToolbox)
        self._hw_tex_events += 1
        hw_is_landscape = tex_width >= tex_height
        prev_ar = self._true_aspect or self._fallback_aspect
        flipped = prev_ar is not None and (hw_is_landscape != (prev_ar >= 1.0))

        if self._hw_tex_events == 1 and not flipped:
            # Startup D3D11VA surface creation: scrcpy already opened with exact unpadded client AR.
            if self._true_aspect is None and self._hwnd and IS_WINDOWS and _user32.IsWindow(self._hwnd):
                crect = _get_client_screen_rect(self._hwnd)
                if crect is not None and crect[2] >= 40 and crect[3] >= 40:
                    ar = self._refine_aspect_with_device(crect[2] / float(crect[3]))
                    self._true_aspect = ar
                    self._resizer.set_true_aspect_ratio(ar)
            return

        # Subsequent hardware surface recreation (phone portrait <-> landscape rotation / display change)
        self._snap_timer.stop()
        self._expected_hw_landscape = hw_is_landscape
        if flipped and prev_ar is not None and prev_ar > 0.05:
            inv_ar = self._refine_aspect_with_device(1.0 / prev_ar)
            self._true_aspect = inv_ar
            self._resizer.set_true_aspect_ratio(inv_ar)
        self._rotation_timer.start(ROTATION_RESYNC_MS)

    def notify_orientation_changed(self) -> None:
        """Re-sample scrcpy's exact client aspect ratio after display rotation (e.g. LCtrl+arrows)."""
        if not self._borderless:
            return
        self._snap_timer.stop()
        self._expected_hw_landscape = None
        self._rotation_timer.start(ROTATION_RESYNC_MS)

    def _on_rotation_resync_timeout(self) -> None:
        if (
            not self._borderless
            or not self._hwnd
            or self._resizer.is_dragging
            or self._restore_pending
            or self._needs_restore_sync
            or not IS_WINDOWS
            or not _user32.IsWindow(self._hwnd)
        ):
            return
        if _is_target_hidden_state(self._hwnd):
            return
        wrect = _RECT()
        if not _user32.GetWindowRect(self._hwnd, ctypes.byref(wrect)):
            return
        if _is_fullscreen_or_maximized(self._hwnd, wrect):
            return
        crect = _get_client_screen_rect(self._hwnd)
        if crect is None or crect[2] < 40 or crect[3] < 40:
            return

        cw, ch = crect[2], crect[3]
        raw_ar = float(cw) / float(ch)
        if self._expected_hw_landscape is not None and ((raw_ar >= 1.0) != self._expected_hw_landscape):
            # scrcpy hasn't finished resizing to the new orientation yet; calibrate with inverted AR
            target_ar = self._true_aspect or self._fallback_aspect
            if target_ar is not None:
                self._calibrate_hwnd_aspect_now(self._hwnd)
            return

        refined_ar = self._refine_aspect_with_device(raw_ar)
        self._true_aspect = refined_ar
        self._resizer.set_true_aspect_ratio(refined_ar)
        self._last_good_rect = crect
        self._expected_hw_landscape = None
        if _needs_aspect_snap(cw, ch, refined_ar):
            self._calibrate_hwnd_aspect_now(self._hwnd)
        else:
            self._apply_to_hwnd(self._hwnd, force=True)

    def _calibrate_hwnd_aspect_now(self, hwnd: int) -> None:
        """Immediately snap `hwnd` to `self._true_aspect` if deviation exceeds 2px."""
        if (
            not self._borderless
            or not hwnd
            or self._resizer.is_dragging
            or self._restore_pending
            or self._needs_restore_sync
            or not IS_WINDOWS
            or _is_target_hidden_state(hwnd)
        ):
            return
        rect = _RECT()
        if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return
        if _is_fullscreen_or_maximized(hwnd, rect):
            return
        width = int(rect.right - rect.left)
        height = int(rect.bottom - rect.top)
        target_ar = self._true_aspect or self._fallback_aspect
        if target_ar is None or not _needs_aspect_snap(width, height, target_ar):
            return

        cur_rect = (int(rect.left), int(rect.top), width, height)
        work_rect = _get_work_area_for_hwnd(hwnd)
        nx, ny, nw, nh = compute_snapped_rect(
            self._last_good_rect,
            cur_rect,
            target_ar,
            work_rect,
            min_short=MIN_SHORT_EDGE_PX,
        )
        if (nx, ny, nw, nh) != cur_rect:
            _user32.SetWindowPos(
                hwnd,
                0,
                nx,
                ny,
                nw,
                nh,
                SWP_NOZORDER | SWP_NOACTIVATE,
            )
            self._last_good_rect = (nx, ny, nw, nh)
            self._apply_to_hwnd(hwnd, force=True)

    def attach(
        self,
        pid: int,
        enabled: bool,
        radius: int,
        mode: str = "custom",
        smooth_bezel: bool = True,
        window_glow: bool = False,
        *,
        borderless: bool = True,
        device_screen_size: tuple[int, int] | None = None,
    ) -> None:
        """Monitor a borderless scrcpy `pid` and manage G2 corners, bezel, glow, and 8-way resize.

        Strictly no-ops when `borderless=False` so native bordered windows remain 100%
        untouched (zero SetWindowRgn, zero overlays, intact native titlebar and close button).
        """
        self.detach()
        if not IS_WINDOWS or pid <= 0 or not borderless:
            return

        self._pid = int(pid)
        self._hwnd = None
        self._borderless = True
        self._enabled = bool(enabled)
        self._radius = max(0, int(radius))
        self._mode = "native" if (mode == "native" and is_win11_or_newer()) else "custom"
        self._smooth_bezel = bool(smooth_bezel)
        self._window_glow = bool(window_glow)
        self._device_screen_size = device_screen_size
        self._hw_tex_events = 0
        self._expected_hw_landscape = None
        self._last_rgn_state = None

        # Hook 1: Scoped strictly to scrcpy PID (movesize/minimize/show/hide/move/resize)
        self._pid_cb_ref = _WINEVENTPROC(self._on_pid_win_event)
        pid_hook = _user32.SetWinEventHook(
            EVENT_SYSTEM_MOVESIZESTART,
            EVENT_OBJECT_LOCATIONCHANGE,
            None,
            self._pid_cb_ref,
            self._pid,
            0,
            WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS,
        )
        if pid_hook:
            self._pid_hook = int(pid_hook)

        # Hook 2: Foreground change only (keeps overlay Z-order & Win+D hide/restore responsive)
        self._fg_cb_ref = _WINEVENTPROC(self._on_foreground_event)
        fg_hook = _user32.SetWinEventHook(
            EVENT_SYSTEM_FOREGROUND,
            EVENT_SYSTEM_FOREGROUND,
            None,
            self._fg_cb_ref,
            0,
            0,
            WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS,
        )
        if fg_hook:
            self._fg_hook = int(fg_hook)

        # Fast discovery poll (100ms) until window shows, then gentle 300ms sanity guard
        self._poll_timer.start(100)
        self._on_poll_tick()

    def update_settings(
        self,
        enabled: bool,
        radius: int,
        mode: str = "custom",
        smooth_bezel: bool = True,
        window_glow: bool | None = None,
    ) -> None:
        """Update corner rounding, anti-aliased bezel & Floating Glow LIVE without restarting scrcpy."""
        self._enabled = bool(enabled)
        self._radius = max(0, int(radius))
        self._mode = "native" if (mode == "native" and is_win11_or_newer()) else "custom"
        self._smooth_bezel = bool(smooth_bezel)
        if window_glow is not None:
            self._window_glow = bool(window_glow)
        self._last_rgn_state = None
        if (
            self._borderless
            and self._hwnd
            and not self._restore_pending
            and not self._needs_restore_sync
            and IS_WINDOWS
            and _user32.IsWindow(self._hwnd)
        ):
            self._apply_to_hwnd(self._hwnd, force=True)

    def detach(self) -> None:
        """Unhook WinEventHooks, destroy bezel/glow & resize overlays, and release references cleanly."""
        self._poll_timer.stop()
        self._snap_timer.stop()
        self._rotation_timer.stop()
        self._restore_timer.stop()
        self._fade_timer.stop()
        self._bezel.destroy()
        self._resizer.destroy()

        if IS_WINDOWS:
            for attr in ("_pid_hook", "_fg_hook"):
                h = getattr(self, attr, None)
                if h:
                    try:
                        _user32.UnhookWinEvent(h)
                    except Exception:
                        pass
                setattr(self, attr, None)

        self._pid_cb_ref = None
        self._fg_cb_ref = None
        self._pid = 0
        self._hwnd = None
        self._track_hwnd = None
        self._borderless = False
        self._track_geometry_only = False
        self._true_aspect = None
        self._fallback_aspect = None
        self._device_screen_size = None
        self._hw_tex_events = 0
        self._expected_hw_landscape = None
        self._last_good_rect = None
        self._last_valid_client_rect = None
        self._needs_restore_sync = False
        self._restore_pending = False
        self._restore_last_bounds = None
        self._restore_stable_ticks = 0
        self._last_rgn_state = None

    # -------------------------------------------------------------- Internals
    def _hide_overlays(self) -> None:
        self._fade_timer.stop()
        self._bezel.hide()
        self._resizer.hide()

    def _enter_hidden_state(self) -> None:
        """Immediately hide all overlays on minimize/hide/cloak/Win+D and arm restore sync."""
        self._restore_timer.stop()
        self._snap_timer.stop()
        self._hide_overlays()
        self._needs_restore_sync = True
        self._restore_pending = False
        self._restore_last_bounds = None
        self._restore_stable_ticks = 0

    def _begin_restore_sync(self) -> None:
        """Wait for Windows restore animation to finish before fading overlays back in."""
        if self._restore_pending or not self._hwnd:
            return
        self._hide_overlays()
        self._restore_pending = True
        self._restore_started_ts = time.perf_counter()
        self._restore_last_bounds = _get_dwm_extended_bounds(self._hwnd)
        self._restore_stable_ticks = 0
        self._restore_timer.start(25)

    def _on_restore_poll_tick(self) -> None:
        if not self._borderless or not self._hwnd or not IS_WINDOWS:
            self._restore_timer.stop()
            self._restore_pending = False
            return

        if _is_target_hidden_state(self._hwnd):
            # Re-minimized or re-hidden during restore animation -> abort cleanly
            self._enter_hidden_state()
            return

        bounds = _get_dwm_extended_bounds(self._hwnd)
        if bounds is None:
            r = _RECT()
            if _user32.GetWindowRect(self._hwnd, ctypes.byref(r)):
                bounds = (int(r.left), int(r.top), int(r.right - r.left), int(r.bottom - r.top))

        if bounds is not None and bounds == self._restore_last_bounds:
            self._restore_stable_ticks += 1
        else:
            self._restore_last_bounds = bounds
            self._restore_stable_ticks = 0

        elapsed = time.perf_counter() - self._restore_started_ts
        if elapsed >= RESTORE_MIN_DELAY_SEC and (
            self._restore_stable_ticks >= 2 or elapsed >= RESTORE_MAX_WAIT_SEC
        ):
            self._restore_timer.stop()
            self._restore_pending = False
            self._needs_restore_sync = False
            self._apply_to_hwnd(self._hwnd, force=True, start_fade_in=True)

    def _on_fade_tick(self) -> None:
        if (
            not self._borderless
            or not self._hwnd
            or not self._bezel.is_visible
            or _is_target_hidden_state(self._hwnd)
        ):
            self._fade_timer.stop()
            return

        t = min(1.0, (time.perf_counter() - self._fade_start_ts) / FADE_DURATION_SEC)
        eased = 1.0 - (1.0 - t) ** 3
        alpha = int(round(255.0 * eased))
        self._bezel.set_master_alpha(alpha)
        if t >= 1.0:
            self._bezel.set_master_alpha(255)
            self._fade_timer.stop()

    def _on_aspect_snap_timeout(self) -> None:
        """Snap an externally distorted borderless window (e.g. AltSnap Alt+RMB) back to true AR."""
        if (
            not self._borderless
            or not self._hwnd
            or self._resizer.is_dragging
            or self._restore_pending
            or self._needs_restore_sync
            or not IS_WINDOWS
        ):
            return

        # Never fight AltSnap while user is still holding RMB or LMB during a drag
        if (_user32.GetAsyncKeyState(VK_RBUTTON) & 0x8000) or (
            _user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000
        ):
            self._snap_timer.start(80)
            return

        hwnd = self._hwnd
        if _is_target_hidden_state(hwnd):
            return

        rect = _RECT()
        if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return
        if _is_fullscreen_or_maximized(hwnd, rect):
            return

        width = int(rect.right - rect.left)
        height = int(rect.bottom - rect.top)
        if width < 40 or height < 40:
            return

        target_ar = self._true_aspect or self._fallback_aspect
        if target_ar is None or target_ar <= 0.05:
            return

        cur_rect = (int(rect.left), int(rect.top), width, height)
        if not _needs_aspect_snap(width, height, target_ar):
            self._last_good_rect = cur_rect
            return

        work_rect = _get_work_area_for_hwnd(hwnd)
        nx, ny, nw, nh = compute_snapped_rect(
            self._last_good_rect,
            cur_rect,
            target_ar,
            work_rect,
            min_short=MIN_SHORT_EDGE_PX,
        )
        if (nx, ny, nw, nh) != cur_rect:
            _user32.SetWindowPos(
                hwnd,
                0,
                nx,
                ny,
                nw,
                nh,
                SWP_NOZORDER | SWP_NOACTIVATE,
            )
            self._last_good_rect = (nx, ny, nw, nh)
            self._apply_to_hwnd(hwnd, force=True)

    def _on_resizer_drag_resized(
        self,
        hwnd: int,
        nx: int,
        ny: int,
        nw: int,
        nh: int,
        is_final: bool,
    ) -> None:
        """Synchronously re-clip G2 corners, bezel/glow, and resize ring during & after drag."""
        if self._borderless and self._hwnd and int(hwnd) == self._hwnd:
            self._snap_timer.stop()
            self._last_good_rect = (int(nx), int(ny), int(nw), int(nh))
            self._apply_to_hwnd(self._hwnd, force=is_final)

    def _sync_overlays_z_order(self, target_hwnd: int) -> None:
        """Keep [BezelOverlay] -> [ResizeOverlay] -> [target_hwnd] strictly stacked with zero ping-pong."""
        if not IS_WINDOWS or not _user32.IsWindow(target_hwnd):
            return

        bezel_h = self._bezel.hwnd if self._bezel.is_visible else None
        resize_h = self._resizer.hwnd if self._resizer.is_visible else None
        if bezel_h and not _user32.IsWindow(bezel_h):
            bezel_h = None
        if resize_h and not _user32.IsWindow(resize_h):
            resize_h = None

        if not bezel_h and not resize_h:
            return

        # Fast-path check: already in exact order [bezel -> resize -> target] (or single overlay -> target)
        prev_of_target = int(_user32.GetWindow(target_hwnd, GW_HWNDPREV) or 0)
        if bezel_h and resize_h:
            if prev_of_target == resize_h:
                prev_of_resize = int(_user32.GetWindow(resize_h, GW_HWNDPREV) or 0)
                if prev_of_resize == bezel_h:
                    return
        elif bezel_h and prev_of_target == bezel_h:
            return
        elif resize_h and prev_of_target == resize_h:
            return

        # Find nearest UNRELATED window immediately above target_hwnd so overlays never jump over it
        own_hwnds = {h for h in (bezel_h, resize_h) if h}
        anchor_above = prev_of_target
        hops = 0
        while anchor_above and anchor_above in own_hwnds and hops < 8:
            anchor_above = int(_user32.GetWindow(anchor_above, GW_HWNDPREV) or 0)
            hops += 1

        target_ex = int(_user32.GetWindowLongW(target_hwnd, GWL_EXSTYLE))
        target_topmost = bool(target_ex & WS_EX_TOPMOST)
        insert_after = anchor_above if anchor_above else (HWND_TOPMOST if target_topmost else HWND_TOP)
        flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER

        if bezel_h and resize_h:
            _user32.SetWindowPos(bezel_h, insert_after, 0, 0, 0, 0, flags)
            _user32.SetWindowPos(resize_h, bezel_h, 0, 0, 0, 0, flags)
        elif bezel_h:
            _user32.SetWindowPos(bezel_h, insert_after, 0, 0, 0, 0, flags)
        elif resize_h:
            _user32.SetWindowPos(resize_h, insert_after, 0, 0, 0, 0, flags)

    def _on_pid_win_event(
        self,
        _hook: int,
        event: int,
        hwnd: int,
        id_object: int,
        id_child: int,
        _thread: int,
        _time: int,
    ) -> None:
        if not self._borderless:
            if not self._track_geometry_only:
                return
            if event not in (
                EVENT_SYSTEM_MOVESIZEEND,
                EVENT_OBJECT_SHOW,
                EVENT_OBJECT_LOCATIONCHANGE,
            ):
                return
            if id_object != OBJID_WINDOW or id_child != 0 or not hwnd:
                return
            if self._track_hwnd is None:
                found = _find_scrcpy_window(self._pid)
                if found:
                    self._track_hwnd = found
                    self._poll_timer.setInterval(300)
                    self._record_valid_client_rect(found)
            elif int(hwnd) == self._track_hwnd:
                self._record_valid_client_rect(self._track_hwnd)
            return
        if event not in (
            EVENT_SYSTEM_MOVESIZESTART,
            EVENT_SYSTEM_MOVESIZEEND,
            EVENT_OBJECT_SHOW,
            EVENT_OBJECT_HIDE,
            EVENT_OBJECT_LOCATIONCHANGE,
            EVENT_SYSTEM_MINIMIZESTART,
            EVENT_SYSTEM_MINIMIZEEND,
        ):
            return
        if id_object != OBJID_WINDOW or id_child != 0 or not hwnd:
            return
        if self._hwnd is None:
            if event in (EVENT_OBJECT_SHOW, EVENT_OBJECT_LOCATIONCHANGE):
                found = _find_scrcpy_window(self._pid)
                if found:
                    self._bind_hwnd(found)
            return

        if int(hwnd) != self._hwnd:
            return

        if event in (EVENT_OBJECT_HIDE, EVENT_SYSTEM_MINIMIZESTART):
            self._enter_hidden_state()
        elif event == EVENT_SYSTEM_MINIMIZEEND:
            self._needs_restore_sync = True
            self._begin_restore_sync()
        elif event == EVENT_SYSTEM_MOVESIZEEND:
            if not self._resizer.is_dragging and not self._restore_pending:
                self._apply_to_hwnd(self._hwnd, force=False)
                self._snap_timer.start(45)
        elif event == EVENT_OBJECT_LOCATIONCHANGE and self._resizer.is_dragging:
            # Synchronous resize callback already updated G2 rgn + bezel/glow + resizer
            return
        elif event in (EVENT_OBJECT_SHOW, EVENT_OBJECT_LOCATIONCHANGE):
            if _is_target_hidden_state(self._hwnd):
                self._enter_hidden_state()
            elif self._needs_restore_sync or self._restore_pending:
                self._begin_restore_sync()
            else:
                self._apply_to_hwnd(self._hwnd, force=(event != EVENT_OBJECT_LOCATIONCHANGE))

    def _on_foreground_event(
        self,
        _hook: int,
        _event: int,
        _hwnd: int,
        _id_object: int,
        _id_child: int,
        _thread: int,
        _time: int,
    ) -> None:
        if not self._borderless or not self._hwnd or not IS_WINDOWS or not _user32.IsWindow(self._hwnd):
            return
        if _is_target_hidden_state(self._hwnd):
            self._enter_hidden_state()
        elif self._needs_restore_sync:
            self._begin_restore_sync()
        elif not self._restore_pending:
            self._sync_overlays_z_order(self._hwnd)

    def _on_poll_tick(self) -> None:
        if not IS_WINDOWS or self._pid <= 0 or (not self._borderless and not self._track_geometry_only):
            self._poll_timer.stop()
            return
        if self._track_geometry_only:
            if self._track_hwnd is None or not _user32.IsWindow(self._track_hwnd):
                found = _find_scrcpy_window(self._pid)
                if found:
                    self._track_hwnd = found
                    self._poll_timer.setInterval(300)
                    self._record_valid_client_rect(found)
                return
            self._record_valid_client_rect(self._track_hwnd)
            return
        if self._resizer.is_dragging:
            return

        if self._hwnd is None or not _user32.IsWindow(self._hwnd):
            self._hide_overlays()
            found = _find_scrcpy_window(self._pid)
            if found:
                self._bind_hwnd(found)
            return

        if _is_target_hidden_state(self._hwnd):
            if not self._needs_restore_sync or self._bezel.is_visible or self._resizer.is_visible:
                self._enter_hidden_state()
            return

        if self._needs_restore_sync or self._restore_pending:
            self._begin_restore_sync()
            return

        self._apply_to_hwnd(self._hwnd, force=False)

    def _bind_hwnd(self, hwnd: int) -> None:
        self._hwnd = int(hwnd)
        if self._poll_timer.interval() != 300:
            self._poll_timer.setInterval(300)
        if self._true_aspect is not None:
            self._resizer.set_true_aspect_ratio(self._true_aspect)
        self._apply_to_hwnd(self._hwnd, force=True)
        self.attached.emit(self._hwnd)

    def _apply_to_hwnd(
        self,
        hwnd: int,
        force: bool = False,
        *,
        start_fade_in: bool = False,
    ) -> None:
        if not self._borderless or not IS_WINDOWS or not _user32.IsWindow(hwnd):
            self._hide_overlays()
            return
        if _is_target_hidden_state(hwnd):
            self._enter_hidden_state()
            return
        if (self._needs_restore_sync or self._restore_pending) and not start_fade_in:
            self._begin_restore_sync()
            return

        rect = _RECT()
        if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return

        width = int(rect.right - rect.left)
        height = int(rect.bottom - rect.top)
        if width < 40 or height < 40:
            return

        fullscreen = _is_fullscreen_or_maximized(hwnd, rect)
        dpi = _get_window_dpi(hwnd)
        scaled_radius = max(0, int(round(self._radius * dpi / 96.0)))
        effective_enabled = self._enabled and not fullscreen and (
            self._mode == "native" or scaled_radius > 0
        )
        use_bezel = effective_enabled and self._mode == "custom" and self._smooth_bezel
        use_glow = self._window_glow and not fullscreen
        use_overlay = use_bezel or use_glow

        max_r = max(1, min(width, height) // 3)
        clamped_r = min(scaled_radius, max_r)
        if effective_enabled and self._mode == "custom":
            overlay_r = clamped_r
        elif effective_enabled and self._mode == "native":
            overlay_r = max(1, int(round(8 * dpi / 96.0)))
        else:
            overlay_r = 0

        # Seed authoritative aspect ratio from scrcpy's own initial unpadded client size
        # (refined with exact ADB device ratio when within 0.8%) and detect external distortions.
        if not fullscreen and not self._resizer.is_dragging:
            if self._fallback_aspect is None:
                init_ar = self._refine_aspect_with_device(float(width) / float(height))
                self._fallback_aspect = init_ar
                if self._true_aspect is None:
                    self._true_aspect = init_ar
                    self._resizer.set_true_aspect_ratio(init_ar)

            target_ar = self._true_aspect or self._fallback_aspect
            if target_ar is not None and target_ar > 0.05:
                cur_ar = float(width) / float(height)
                # Detect spontaneous portrait <-> landscape rotation by scrcpy itself (1/ar flip with no button held)
                mouse_down = bool(
                    (_user32.GetAsyncKeyState(VK_RBUTTON) & 0x8000)
                    or (_user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000)
                )
                inv_ar = 1.0 / target_ar
                if (
                    not mouse_down
                    and abs(target_ar - 1.0) > 0.08
                    and abs(cur_ar - inv_ar) / inv_ar <= 0.015
                ):
                    new_ar = self._refine_aspect_with_device(cur_ar)
                    self._true_aspect = new_ar
                    self._resizer.set_true_aspect_ratio(new_ar)
                    self._last_good_rect = (int(rect.left), int(rect.top), width, height)
                    self._snap_timer.stop()
                elif not _needs_aspect_snap(width, height, target_ar):
                    self._last_good_rect = (int(rect.left), int(rect.top), width, height)
                else:
                    # Externally stretched (e.g. AltSnap Alt+RMB) -> debounce snap after release
                    self._snap_timer.start(ASPECT_SNAP_DEBOUNCE_MS)

        # 1. Update Win32 window region ONLY when size / radius / mode / enable state changes
        rgn_state = (hwnd, width, height, clamped_r, self._mode, effective_enabled, use_bezel)
        if force or rgn_state != self._last_rgn_state:
            self._last_rgn_state = rgn_state
            if not effective_enabled:
                _user32.SetWindowRgn(hwnd, None, True)
                if is_win11_or_newer():
                    _set_dwm_corner_preference(
                        hwnd, DWMWCP_DONOTROUND if not self._enabled else DWMWCP_DEFAULT
                    )
            elif self._mode == "native" and is_win11_or_newer():
                _user32.SetWindowRgn(hwnd, None, True)
                _set_dwm_corner_preference(hwnd, DWMWCP_ROUND)
            else:
                # Concentric physical-pixel inset places 100% of 1-bit polygon vertices inside
                # the ~1.95px ultra-thin Apple G2 squircle bezel core (zero leak on either side).
                inset = CLIP_INSET_WITH_BEZEL_PX if use_bezel else 0.0
                hrgn = _create_smooth_round_rect_rgn(width, height, clamped_r, inset=inset)
                if hrgn:
                    res = _user32.SetWindowRgn(hwnd, hrgn, True)
                    if res == 0:
                        _gdi32.DeleteObject(hrgn)

        # 2. Keep anti-aliased bezel & optional Floating Glow synced (fade in after Win+D/minimize)
        if use_overlay:
            if start_fade_in:
                self._fade_timer.stop()
                self._bezel.sync(
                    hwnd,
                    rect.left,
                    rect.top,
                    width,
                    height,
                    overlay_r,
                    dpi,
                    draw_bezel=use_bezel,
                    draw_glow=use_glow,
                    master_alpha=0,
                    manage_z_order=False,
                )
                self._fade_start_ts = time.perf_counter()
                self._fade_timer.start(16)
            else:
                alpha_arg = None if self._fade_timer.isActive() else 255
                self._bezel.sync(
                    hwnd,
                    rect.left,
                    rect.top,
                    width,
                    height,
                    overlay_r,
                    dpi,
                    draw_bezel=use_bezel,
                    draw_glow=use_glow,
                    master_alpha=alpha_arg,
                    manage_z_order=False,
                )
        else:
            self._fade_timer.stop()
            self._bezel.hide()

        # 3. Keep non-intrusive outer 8-direction resize ring synced (hidden in fullscreen)
        if not fullscreen:
            self._resizer.sync(hwnd, rect.left, rect.top, width, height, overlay_r, dpi)
            # Avoid persisting a transient distorted AltSnap rect while aspect-snap debounce is armed
            if not self._snap_timer.isActive() or self._last_valid_client_rect is None:
                self._record_valid_client_rect(hwnd)
        else:
            self._resizer.hide()

        # 4. Coordinate Z-order for both overlays strictly above target_hwnd (and below covering apps)
        self._sync_overlays_z_order(hwnd)
