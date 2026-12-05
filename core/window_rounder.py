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
from ctypes import wintypes

from PySide6.QtCore import QObject, QTimer, Signal

from core.bezel_overlay import (
    CLIP_INSET_WITH_BEZEL_PX,
    BezelOverlay,
    sample_squircle_polygon,
)
from core.hardware_advisor import sys_build_number

IS_WINDOWS = sys.platform == "win32"

# Win32 constants
GW_OWNER = 4
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080

EVENT_SYSTEM_FOREGROUND = 0x0003
EVENT_SYSTEM_MINIMIZESTART = 0x0016
EVENT_SYSTEM_MINIMIZEEND = 0x0017
EVENT_OBJECT_SHOW = 0x8002
EVENT_OBJECT_HIDE = 0x8003
EVENT_OBJECT_LOCATIONCHANGE = 0x800B
WINEVENT_OUTOFCONTEXT = 0x0000
WINEVENT_SKIPOWNPROCESS = 0x0002
OBJID_WINDOW = 0

MONITOR_DEFAULTTONEAREST = 2
ALTERNATE = 1

DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWCP_DEFAULT = 0
DWMWCP_DONOTROUND = 1
DWMWCP_ROUND = 2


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

    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(_RECT)]
    _user32.GetWindowRect.restype = wintypes.BOOL

    _user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
    _user32.SetWindowRgn.restype = ctypes.c_int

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
    """Attaches to a running scrcpy process and maintains smooth rounded window corners live."""

    attached = Signal(int)  # hwnd

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pid: int = 0
        self._hwnd: int | None = None
        self._enabled: bool = True
        self._radius: int = 24
        self._mode: str = "custom"  # "custom" | "native"
        self._smooth_bezel: bool = True

        self._bezel = BezelOverlay()

        self._pid_hook: int | None = None
        self._pid_cb_ref = None
        self._fg_hook: int | None = None
        self._fg_cb_ref = None

        # Region cache avoids redundant SetWindowRgn calls during pure window dragging
        self._last_rgn_state: tuple[int, int, int, int, str, bool, bool] | None = None

        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._on_poll_tick)

    def attach(
        self,
        pid: int,
        enabled: bool,
        radius: int,
        mode: str = "custom",
        smooth_bezel: bool = True,
    ) -> None:
        """Start monitoring `pid` and apply rounded corners as soon as its window appears."""
        self.detach()
        if not IS_WINDOWS or pid <= 0:
            return

        self._pid = int(pid)
        self._hwnd = None
        self._enabled = bool(enabled)
        self._radius = max(0, int(radius))
        self._mode = "native" if (mode == "native" and is_win11_or_newer()) else "custom"
        self._smooth_bezel = bool(smooth_bezel)
        self._last_rgn_state = None

        # Hook 1: Scoped strictly to scrcpy PID (show/hide/move/resize/minimize)
        self._pid_cb_ref = _WINEVENTPROC(self._on_pid_win_event)
        pid_hook = _user32.SetWinEventHook(
            EVENT_SYSTEM_MINIMIZESTART,
            EVENT_OBJECT_LOCATIONCHANGE,
            None,
            self._pid_cb_ref,
            self._pid,
            0,
            WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS,
        )
        if pid_hook:
            self._pid_hook = int(pid_hook)

        # Hook 2: Foreground change only (keeps overlay Z-order accurately beneath active apps)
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
    ) -> None:
        """Update corner rounding & anti-aliased bezel LIVE without restarting scrcpy."""
        self._enabled = bool(enabled)
        self._radius = max(0, int(radius))
        self._mode = "native" if (mode == "native" and is_win11_or_newer()) else "custom"
        self._smooth_bezel = bool(smooth_bezel)
        self._last_rgn_state = None
        if self._hwnd and IS_WINDOWS and _user32.IsWindow(self._hwnd):
            self._apply_to_hwnd(self._hwnd, force=True)

    def detach(self) -> None:
        """Unhook WinEventHooks, destroy bezel overlay, and release references cleanly."""
        self._poll_timer.stop()
        self._bezel.destroy()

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
        self._last_rgn_state = None

    # -------------------------------------------------------------- Internals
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
        if event not in (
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
        elif int(hwnd) == self._hwnd:
            if event in (EVENT_OBJECT_HIDE, EVENT_SYSTEM_MINIMIZESTART):
                self._bezel.hide()
            elif event in (EVENT_OBJECT_SHOW, EVENT_SYSTEM_MINIMIZEEND, EVENT_OBJECT_LOCATIONCHANGE):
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
        if self._hwnd and IS_WINDOWS and _user32.IsWindow(self._hwnd):
            self._bezel.sync_z_order(self._hwnd)

    def _on_poll_tick(self) -> None:
        if not IS_WINDOWS or self._pid <= 0:
            self._poll_timer.stop()
            return

        if self._hwnd is None or not _user32.IsWindow(self._hwnd):
            self._bezel.hide()
            found = _find_scrcpy_window(self._pid)
            if found:
                self._bind_hwnd(found)
            return

        self._apply_to_hwnd(self._hwnd, force=False)

    def _bind_hwnd(self, hwnd: int) -> None:
        self._hwnd = int(hwnd)
        if self._poll_timer.interval() != 300:
            self._poll_timer.setInterval(300)
        self._apply_to_hwnd(self._hwnd, force=True)
        self.attached.emit(self._hwnd)

    def _apply_to_hwnd(self, hwnd: int, force: bool = False) -> None:
        if not IS_WINDOWS or not _user32.IsWindow(hwnd):
            self._bezel.hide()
            return
        if _user32.IsIconic(hwnd) or not _user32.IsWindowVisible(hwnd):
            self._bezel.hide()
            return

        rect = _RECT()
        if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return

        width = rect.right - rect.left
        height = rect.bottom - rect.top
        if width < 40 or height < 40:
            return

        fullscreen = _is_fullscreen_or_maximized(hwnd, rect)
        dpi = _get_window_dpi(hwnd)
        scaled_radius = max(0, int(round(self._radius * dpi / 96.0)))
        effective_enabled = self._enabled and not fullscreen and (
            self._mode == "native" or scaled_radius > 0
        )
        use_bezel = effective_enabled and self._mode == "custom" and self._smooth_bezel

        max_r = max(1, min(width, height) // 3)
        clamped_r = min(scaled_radius, max_r)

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

        # 2. Keep anti-aliased bezel overlay synced in exact physical coordinates & Z-order
        if use_bezel:
            self._bezel.sync(hwnd, rect.left, rect.top, width, height, clamped_r, dpi)
        else:
            self._bezel.hide()
