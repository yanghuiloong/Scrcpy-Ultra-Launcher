"""Per-Pixel Alpha anti-aliased click-through Apple G2 squircle bezel overlay.

Uses exact Apple iOS continuous-curvature squircle geometry (G2 smooth transition,
eliminating the abrupt G1 kink of circular arcs) rendered into a native Win32
layered window via `UpdateLayeredWindow`.

Key properties:
- Ultra-minimal physical thickness (~1.95 physical px regardless of DPI; ~1.3 logical px
  at 150% scaling) — just enough to completely bury 1-bit SetWindowRgn quantization
  with zero white rim and zero stepped shadow halo.
- 100% click-through (`WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW`),
  zero focus stealing, zero frame-rate impact.
"""

from __future__ import annotations

import ctypes
import math
import sys
from ctypes import wintypes

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath

IS_WINDOWS = sys.platform == "win32"

# Exact Apple iOS UIBezierPath continuous-curvature corner constants (Figma ~60% smoothing)
APPLE_CORNER_EXTENT = 1.52866483
APPLE_BEZIER_1 = ((1.08849323, 0.0), (0.86840689, 0.0), (0.63149399, 0.07491176))
APPLE_BEZIER_2 = ((0.37282392, 0.16906013), (0.16906013, 0.37282392), (0.07491176, 0.63149399))
APPLE_BEZIER_3 = ((0.0, 0.86840689), (0.0, 1.08849323), (0.0, 1.52866483))

# Physical-pixel minimal bezel geometry (independent of DPI because Win32 SetWindowRgn
# quantization is always +/-0.5 physical pixels, keeping the edge razor-thin on HiDPI!)
BEZEL_OUTER_OUTSET_PX = 0.45
BEZEL_INNER_INSET_PX = 1.50
CLIP_INSET_WITH_BEZEL_PX = 0.55

# Floating ambient glow outer canvas padding in logical px (scaled by window DPI)
GLOW_PAD_LOGICAL_PX = 24

# Win32 constants
WS_POPUP = 0x80000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4

HWND_TOP = 0
HWND_TOPMOST = -1

GW_HWNDPREV = 3
GWL_EXSTYLE = -20

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_NOOWNERZORDER = 0x0200

ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
DIB_RGB_COLORS = 0
BI_RGB = 0


def build_squircle_path(rect: QRectF, radius: float) -> QPainterPath:
    """Construct an Apple iOS G2 continuous-curvature squircle QPainterPath."""
    x0, y0, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    x1, y1 = x0 + w, y0 + h
    max_r = min(w, h) / (2.0 * APPLE_CORNER_EXTENT)
    r = max(0.0, min(float(radius), max_r))

    path = QPainterPath()
    if r <= 0.01:
        path.addRect(rect)
        return path

    p = APPLE_CORNER_EXTENT * r
    path.moveTo(x0 + p, y0)

    # Top edge -> Top-Right corner
    path.lineTo(x1 - p, y0)
    for c1, c2, ep in (APPLE_BEZIER_1, APPLE_BEZIER_2, APPLE_BEZIER_3):
        path.cubicTo(
            x1 - c1[0] * r, y0 + c1[1] * r,
            x1 - c2[0] * r, y0 + c2[1] * r,
            x1 - ep[0] * r, y0 + ep[1] * r,
        )

    # Right edge -> Bottom-Right corner
    path.lineTo(x1, y1 - p)
    for c1, c2, ep in (APPLE_BEZIER_1, APPLE_BEZIER_2, APPLE_BEZIER_3):
        path.cubicTo(
            x1 - c1[1] * r, y1 - c1[0] * r,
            x1 - c2[1] * r, y1 - c2[0] * r,
            x1 - ep[1] * r, y1 - ep[0] * r,
        )

    # Bottom edge -> Bottom-Left corner
    path.lineTo(x0 + p, y1)
    for c1, c2, ep in (APPLE_BEZIER_1, APPLE_BEZIER_2, APPLE_BEZIER_3):
        path.cubicTo(
            x0 + c1[0] * r, y1 - c1[1] * r,
            x0 + c2[0] * r, y1 - c2[1] * r,
            x0 + ep[0] * r, y1 - ep[1] * r,
        )

    # Left edge -> Top-Left corner
    path.lineTo(x0, y0 + p)
    for c1, c2, ep in (APPLE_BEZIER_1, APPLE_BEZIER_2, APPLE_BEZIER_3):
        path.cubicTo(
            x0 + c1[1] * r, y0 + c1[0] * r,
            x0 + c2[1] * r, y0 + c2[0] * r,
            x0 + ep[1] * r, y0 + ep[0] * r,
        )

    path.closeSubpath()
    return path


def _eval_cubic(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    t: float,
) -> tuple[float, float]:
    mt = 1.0 - t
    mt2 = mt * mt
    t2 = t * t
    a = mt2 * mt
    b = 3.0 * mt2 * t
    c = 3.0 * mt * t2
    d = t2 * t
    return (
        a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
        a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1],
    )


def sample_squircle_polygon(
    width: int,
    height: int,
    radius: float,
    inset: float = 0.0,
) -> list[tuple[int, int]]:
    """Sample integer polygon points along the exact Apple G2 squircle for CreatePolygonRgn."""
    x0 = float(inset)
    y0 = float(inset)
    x1 = float(width) - float(inset)
    y1 = float(height) - float(inset)
    w = max(2.0, x1 - x0)
    h = max(2.0, y1 - y0)

    max_r = min(w, h) / (2.0 * APPLE_CORNER_EXTENT)
    r = max(1.0, min(float(radius) - float(inset), max_r))
    p = APPLE_CORNER_EXTENT * r

    # 10 samples per Bezier segment (30 samples per corner -> <0.02px chord deviation)
    segs = max(6, min(12, int(r * 0.35)))
    pts: list[tuple[int, int]] = []

    def _append(fx: float, fy: float) -> None:
        pt = (int(round(fx)), int(round(fy)))
        if not pts or pts[-1] != pt:
            pts.append(pt)

    def _sample_corner(start_pt: tuple[float, float], transform) -> None:
        cur = start_pt
        _append(cur[0], cur[1])
        for c1, c2, ep in (APPLE_BEZIER_1, APPLE_BEZIER_2, APPLE_BEZIER_3):
            q1 = transform(c1[0] * r, c1[1] * r)
            q2 = transform(c2[0] * r, c2[1] * r)
            q3 = transform(ep[0] * r, ep[1] * r)
            for i in range(1, segs + 1):
                px, py = _eval_cubic(cur, q1, q2, q3, i / segs)
                _append(px, py)
            cur = q3

    # Top-Right
    _sample_corner((x1 - p, y0), lambda dx, dy: (x1 - dx, y0 + dy))
    # Bottom-Right
    _sample_corner((x1, y1 - p), lambda dx, dy: (x1 - dy, y1 - dx))
    # Bottom-Left
    _sample_corner((x0 + p, y1), lambda dx, dy: (x0 + dx, y1 - dy))
    # Top-Left
    _sample_corner((x0, y0 + p), lambda dx, dy: (x0 + dy, y0 + dx))

    if len(pts) > 1 and pts[-1] == pts[0]:
        pts.pop()
    return pts


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class _BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_ubyte),
        ("BlendFlags", ctypes.c_ubyte),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", ctypes.c_ubyte),
    ]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", ctypes.c_long),
        ("biHeight", ctypes.c_long),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [
        ("bmiHeader", _BITMAPINFOHEADER),
        ("bmiColors", wintypes.DWORD * 3),
    ]


if IS_WINDOWS:
    _user32 = ctypes.windll.user32
    _gdi32 = ctypes.windll.gdi32
    _kernel32 = ctypes.windll.kernel32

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
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    ]
    _user32.DefWindowProcW.restype = ctypes.c_ssize_t

    _user32.RegisterClassExW.argtypes = [ctypes.POINTER(_WNDCLASSEXW)]
    _user32.RegisterClassExW.restype = wintypes.ATOM

    _user32.CreateWindowExW.argtypes = [
        wintypes.DWORD,
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        wintypes.DWORD,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.HWND,
        wintypes.HMENU,
        wintypes.HINSTANCE,
        wintypes.LPVOID,
    ]
    _user32.CreateWindowExW.restype = wintypes.HWND

    _user32.DestroyWindow.argtypes = [wintypes.HWND]
    _user32.DestroyWindow.restype = wintypes.BOOL

    _user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.ShowWindow.restype = wintypes.BOOL

    _user32.IsWindow.argtypes = [wintypes.HWND]
    _user32.IsWindow.restype = wintypes.BOOL

    _user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    _user32.GetWindow.restype = wintypes.HWND

    _user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.GetWindowLongW.restype = ctypes.c_long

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

    _user32.GetDC.argtypes = [wintypes.HWND]
    _user32.GetDC.restype = wintypes.HDC

    _user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    _user32.ReleaseDC.restype = ctypes.c_int

    _user32.UpdateLayeredWindow.argtypes = [
        wintypes.HWND,
        wintypes.HDC,
        ctypes.POINTER(_POINT),
        ctypes.POINTER(_SIZE),
        wintypes.HDC,
        ctypes.POINTER(_POINT),
        wintypes.COLORREF,
        ctypes.POINTER(_BLENDFUNCTION),
        wintypes.DWORD,
    ]
    _user32.UpdateLayeredWindow.restype = wintypes.BOOL

    _gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    _gdi32.CreateCompatibleDC.restype = wintypes.HDC

    _gdi32.DeleteDC.argtypes = [wintypes.HDC]
    _gdi32.DeleteDC.restype = wintypes.BOOL

    _gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    _gdi32.SelectObject.restype = wintypes.HGDIOBJ

    _gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    _gdi32.DeleteObject.restype = wintypes.BOOL

    _gdi32.CreateDIBSection.argtypes = [
        wintypes.HDC,
        ctypes.POINTER(_BITMAPINFO),
        wintypes.UINT,
        ctypes.POINTER(ctypes.c_void_p),
        wintypes.HANDLE,
        wintypes.DWORD,
    ]
    _gdi32.CreateDIBSection.restype = wintypes.HBITMAP

    _OVERLAY_CLASS_NAME = "ScrcpyUltraBezelOverlayClass"
    _CLASS_REGISTERED = False
    _WNDPROC_REF = None

    def _def_wndproc(hwnd, msg, wparam, lparam):
        return _user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _ensure_window_class() -> bool:
        global _CLASS_REGISTERED, _WNDPROC_REF
        if _CLASS_REGISTERED:
            return True
        hinst = _kernel32.GetModuleHandleW(None)
        _WNDPROC_REF = _WNDPROC(_def_wndproc)
        wc = _WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
        wc.lpfnWndProc = _WNDPROC_REF
        wc.hInstance = hinst
        wc.lpszClassName = _OVERLAY_CLASS_NAME
        atom = _user32.RegisterClassExW(ctypes.byref(wc))
        if atom != 0 or _kernel32.GetLastError() == 1410:
            _CLASS_REGISTERED = True
            return True
        return False


def _draw_gaussian_contour_field(
    painter: QPainter,
    base_rect: QRectF,
    base_radius: float,
    max_spread: float,
    sigma: float,
    peak_opacity: float,
    rgb: tuple[int, int, int],
    steps: int,
    dy: float = 0.0,
    dx: float = 0.0,
    inset_x: float = 0.0,
) -> None:
    """Render a smooth Gaussian-falloff ambient halo/shadow field using concentric filled squircles.

    Uses exact inverse-SourceOver incremental alpha (`(C_k - C_{k-1}) / (1 - C_{k-1})`) so
    cumulative opacity follows `peak_opacity * exp(-(d / sigma)^2)` monotonically with zero
    banding and zero corner miter artifacts.
    """
    if steps <= 0 or max_spread <= 0.1 or peak_opacity <= 0.001:
        return
    r_col, g_col, b_col = rgb
    painter.setPen(Qt.NoPen)

    prev_cum = 0.0
    for i in range(steps):
        # Outer (i=0, spread=max_spread) -> Inner (i=steps-1, spread≈0.8)
        frac = 1.0 - (i / float(max(1, steps - 1)))
        d = max_spread * (frac ** 1.15)
        target_cum = peak_opacity * math.exp(-((d / max(1.0, sigma)) ** 2))
        if target_cum <= prev_cum + 1e-4:
            continue
        inc = (target_cum - prev_cum) / max(1e-4, 1.0 - prev_cum)
        alpha_i = int(round(inc * 255.0))
        if alpha_i <= 0:
            continue
        actual_inc = alpha_i / 255.0
        prev_cum = prev_cum + (1.0 - prev_cum) * actual_inc

        exp_rect = QRectF(
            base_rect.x() + dx + inset_x - d,
            base_rect.y() + dy - d,
            max(4.0, base_rect.width() - inset_x * 2.0 + d * 2.0),
            max(4.0, base_rect.height() + d * 2.0),
        )
        exp_r = base_radius + d * 0.85
        painter.setBrush(QColor(r_col, g_col, b_col, min(255, alpha_i)))
        painter.drawPath(build_squircle_path(exp_rect, exp_r))


def render_bezel_image(
    win_width: int,
    win_height: int,
    radius_px: float,
    dpi: int = 96,
    *,
    draw_bezel: bool = True,
    draw_glow: bool = False,
) -> tuple[QImage, int]:
    """Render ultra-thin (~1.95 physical px) Apple G2 bezel and/or Floating Ambient Glow.

    - When `draw_glow=False`: compact 2px padding, pure ~1.95px anti-aliased G2 bezel.
    - When `draw_glow=True`: expands transparent canvas by ~24 logical px outside all edges
      and composites a subtle VisionOS-style dual optical layer (soft downward ambient drop
      shadow + cool-white atmospheric halo) strictly outside the video boundary, punching
      out the entire interior to alpha=0 so zero glow bleeds over phone content.
    """
    scale = max(1.0, float(dpi) / 96.0)
    pad = max(GLOW_PAD_LOGICAL_PX, int(round(GLOW_PAD_LOGICAL_PX * scale))) if draw_glow else 2
    img_w = win_width + pad * 2
    img_h = win_height + pad * 2

    img = QImage(img_w, img_h, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)

    if not draw_bezel and not draw_glow:
        return img, pad

    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    win_rect = QRectF(float(pad), float(pad), float(win_width), float(win_height))
    has_round = radius_px > 0.5

    if draw_glow:
        glow_r = float(radius_px) if has_round else max(1.5, 1.5 * scale)

        # Layer 1: Elevated soft ambient drop shadow (slightly shifted downward for floating depth)
        _draw_gaussian_contour_field(
            painter,
            base_rect=win_rect,
            base_radius=glow_r,
            max_spread=20.0 * scale,
            sigma=9.2 * scale,
            peak_opacity=0.22,
            rgb=(6, 10, 20),
            steps=16,
            dy=4.0 * scale,
            inset_x=0.8 * scale,
        )

        # Layer 2: Delicate VisionOS cool-white / pale-ice atmospheric outer halo (all 4 sides)
        _draw_gaussian_contour_field(
            painter,
            base_rect=win_rect,
            base_radius=glow_r,
            max_spread=12.5 * scale,
            sigma=5.4 * scale,
            peak_opacity=0.135,
            rgb=(208, 226, 255),
            steps=12,
            dy=0.0,
        )

        # Subtle outer glass catchlight hugging the perimeter (adds definition on dark wallpapers)
        rim_pad = 0.85 * scale
        rim_rect = QRectF(
            win_rect.x() - rim_pad,
            win_rect.y() - rim_pad,
            win_rect.width() + rim_pad * 2.0,
            win_rect.height() + rim_pad * 2.0,
        )
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(232, 242, 255, 36))
        painter.drawPath(build_squircle_path(rim_rect, glow_r + rim_pad))

        # Punch out 100% of interior phone area to alpha=0 (zero bleed into video pixels)
        painter.setCompositionMode(QPainter.CompositionMode_Clear)
        painter.setPen(Qt.NoPen)
        painter.setBrush(Qt.transparent)
        if has_round:
            painter.drawPath(build_squircle_path(win_rect, float(radius_px)))
        else:
            painter.drawRect(win_rect)
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)

    if draw_bezel:
        outer_rect = QRectF(
            pad - BEZEL_OUTER_OUTSET_PX,
            pad - BEZEL_OUTER_OUTSET_PX,
            win_width + BEZEL_OUTER_OUTSET_PX * 2.0,
            win_height + BEZEL_OUTER_OUTSET_PX * 2.0,
        )
        inner_rect = QRectF(
            pad + BEZEL_INNER_INSET_PX,
            pad + BEZEL_INNER_INSET_PX,
            max(4.0, win_width - BEZEL_INNER_INSET_PX * 2.0),
            max(4.0, win_height - BEZEL_INNER_INSET_PX * 2.0),
        )

        outer_r = radius_px + BEZEL_OUTER_OUTSET_PX
        inner_r = max(2.0, radius_px - BEZEL_INNER_INSET_PX)

        ring_path = QPainterPath()
        ring_path.setFillRule(Qt.OddEvenFill)
        ring_path.addPath(build_squircle_path(outer_rect, outer_r))
        ring_path.addPath(build_squircle_path(inner_rect, inner_r))

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(18, 20, 24, 255))
        painter.drawPath(ring_path)

    painter.end()
    return img, pad


class BezelOverlay:
    """Manages a single click-through native layered bezel/glow window tracking a target HWND."""

    def __init__(self) -> None:
        self._hwnd: int | None = None
        self._visible: bool = False
        self._pad: int = 2
        self._master_alpha: int = 255
        self._rendered_key: tuple[int, int, int, int, bool, bool] | None = None
        self._last_pos: tuple[int, int] | None = None

    @property
    def hwnd(self) -> int | None:
        return self._hwnd

    @property
    def is_visible(self) -> bool:
        return self._visible and bool(self._hwnd)

    @property
    def pad(self) -> int:
        return self._pad

    @property
    def master_alpha(self) -> int:
        return self._master_alpha

    def _ensure_created(self) -> int | None:
        if not IS_WINDOWS:
            return None
        if self._hwnd and _user32.IsWindow(self._hwnd):
            return self._hwnd
        if not _ensure_window_class():
            return None

        ex_style = (
            WS_EX_LAYERED
            | WS_EX_TRANSPARENT
            | WS_EX_TOOLWINDOW
            | WS_EX_NOACTIVATE
        )
        hinst = _kernel32.GetModuleHandleW(None)
        hwnd = _user32.CreateWindowExW(
            ex_style,
            _OVERLAY_CLASS_NAME,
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
        if hwnd:
            self._hwnd = int(hwnd)
            self._visible = False
            self._rendered_key = None
            self._last_pos = None
            return self._hwnd
        return None

    def sync(
        self,
        target_hwnd: int,
        left: int,
        top: int,
        width: int,
        height: int,
        radius_px: int,
        dpi: int,
        *,
        draw_bezel: bool = True,
        draw_glow: bool = False,
        master_alpha: int | None = None,
        manage_z_order: bool = True,
    ) -> None:
        """Render (when geometry/flags change) and position the overlay above `target_hwnd`."""
        overlay_hwnd = self._ensure_created()
        if not overlay_hwnd:
            return

        eff_alpha = (
            max(0, min(255, int(master_alpha)))
            if master_alpha is not None
            else self._master_alpha
        )
        render_key = (width, height, radius_px, dpi, bool(draw_bezel), bool(draw_glow))
        need_redraw = render_key != self._rendered_key

        if need_redraw:
            img, pad = render_bezel_image(
                width,
                height,
                float(radius_px),
                dpi=dpi,
                draw_bezel=draw_bezel,
                draw_glow=draw_glow,
            )
            self._pad = pad
            pos_x = left - pad
            pos_y = top - pad
            if self._push_image(overlay_hwnd, img, pos_x, pos_y, master_alpha=eff_alpha):
                self._rendered_key = render_key
                self._last_pos = (pos_x, pos_y)
                self._master_alpha = eff_alpha
        else:
            pos_x = left - self._pad
            pos_y = top - self._pad
            if self._last_pos != (pos_x, pos_y):
                _user32.SetWindowPos(
                    overlay_hwnd,
                    0,
                    pos_x,
                    pos_y,
                    0,
                    0,
                    SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER,
                )
                self._last_pos = (pos_x, pos_y)
            if eff_alpha != self._master_alpha:
                self.set_master_alpha(eff_alpha)

        if not self._visible:
            _user32.ShowWindow(overlay_hwnd, SW_SHOWNOACTIVATE)
            self._visible = True

        if manage_z_order:
            self.sync_z_order(target_hwnd)

    def set_master_alpha(self, alpha: int) -> bool:
        """Fast GPU-only `SourceConstantAlpha` update via UpdateLayeredWindow (zero redraw)."""
        clamped = max(0, min(255, int(alpha)))
        if not IS_WINDOWS or not self._hwnd or not _user32.IsWindow(self._hwnd):
            self._master_alpha = clamped
            return False
        blend = _BLENDFUNCTION(AC_SRC_OVER, 0, clamped, AC_SRC_ALPHA)
        ok = _user32.UpdateLayeredWindow(
            self._hwnd,
            0,
            None,
            None,
            0,
            None,
            0,
            ctypes.byref(blend),
            ULW_ALPHA,
        )
        if ok:
            self._master_alpha = clamped
        return bool(ok)

    def sync_z_order(self, target_hwnd: int) -> None:
        """Keep overlay immediately above `target_hwnd` and strictly below anything covering it."""
        if not IS_WINDOWS or not self._hwnd or not self._visible:
            return
        if not _user32.IsWindow(self._hwnd) or not _user32.IsWindow(target_hwnd):
            return

        prev_hwnd = _user32.GetWindow(target_hwnd, GW_HWNDPREV)
        if prev_hwnd and int(prev_hwnd) == self._hwnd:
            return

        target_ex = int(_user32.GetWindowLongW(target_hwnd, GWL_EXSTYLE))
        target_topmost = bool(target_ex & WS_EX_TOPMOST)

        if prev_hwnd:
            insert_after = int(prev_hwnd)
        else:
            insert_after = HWND_TOPMOST if target_topmost else HWND_TOP

        _user32.SetWindowPos(
            self._hwnd,
            insert_after,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER,
        )

    def hide(self) -> None:
        if IS_WINDOWS and self._hwnd and self._visible and _user32.IsWindow(self._hwnd):
            _user32.ShowWindow(self._hwnd, SW_HIDE)
        self._visible = False

    def destroy(self) -> None:
        if IS_WINDOWS and self._hwnd:
            if _user32.IsWindow(self._hwnd):
                _user32.DestroyWindow(self._hwnd)
        self._hwnd = None
        self._visible = False
        self._master_alpha = 255
        self._rendered_key = None
        self._last_pos = None

    @staticmethod
    def _push_image(
        hwnd: int,
        img: QImage,
        x: int,
        y: int,
        *,
        master_alpha: int = 255,
    ) -> bool:
        """Upload a premultiplied ARGB32 QImage directly via Win32 UpdateLayeredWindow."""
        w = img.width()
        h = img.height()
        if w <= 0 or h <= 0:
            return False

        screen_dc = _user32.GetDC(0)
        if not screen_dc:
            return False

        mem_dc = _gdi32.CreateCompatibleDC(screen_dc)
        if not mem_dc:
            _user32.ReleaseDC(0, screen_dc)
            return False

        hbitmap = None
        old_obj = None
        try:
            bmi = _BITMAPINFO()
            bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
            bmi.bmiHeader.biWidth = w
            bmi.bmiHeader.biHeight = -h
            bmi.bmiHeader.biPlanes = 1
            bmi.bmiHeader.biBitCount = 32
            bmi.bmiHeader.biCompression = BI_RGB

            bits_ptr = ctypes.c_void_p()
            hbitmap = _gdi32.CreateDIBSection(
                screen_dc,
                ctypes.byref(bmi),
                DIB_RGB_COLORS,
                ctypes.byref(bits_ptr),
                0,
                0,
            )
            if not hbitmap or not bits_ptr.value:
                return False

            buf_size = img.sizeInBytes()
            src_view = memoryview(img.constBits())
            dst_arr = (ctypes.c_ubyte * buf_size).from_address(bits_ptr.value)
            ctypes.memmove(dst_arr, src_view.tobytes(), buf_size)

            old_obj = _gdi32.SelectObject(mem_dc, hbitmap)
            pt_dst = _POINT(x, y)
            pt_src = _POINT(0, 0)
            sz = _SIZE(w, h)
            blend = _BLENDFUNCTION(AC_SRC_OVER, 0, max(0, min(255, int(master_alpha))), AC_SRC_ALPHA)

            ok = _user32.UpdateLayeredWindow(
                hwnd,
                screen_dc,
                ctypes.byref(pt_dst),
                ctypes.byref(sz),
                mem_dc,
                ctypes.byref(pt_src),
                0,
                ctypes.byref(blend),
                ULW_ALPHA,
            )
            return bool(ok)
        finally:
            if old_obj:
                _gdi32.SelectObject(mem_dc, old_obj)
            if hbitmap:
                _gdi32.DeleteObject(hbitmap)
            _gdi32.DeleteDC(mem_dc)
            _user32.ReleaseDC(0, screen_dc)
