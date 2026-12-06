"""Bento Control Center MainWindow built on qframelesswindow FramelessWindow.

Features:
- Compact sidebar-free companion window (default 780x530, min 740x520)
- Integrated 48px frosted top header bar with centered Apple segmented capsule navigation
- Real Windows Acrylic / Mica / Solid material engine synced live with Light/Dark theme
- Full preservation of all async core/ services (ADB recovery, hotplug, wireless,
  non-deadlocking Scrcpy runner, AltSnap, and Apple G2 squircle WindowRounder)
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys

from PySide6.QtCore import QPoint, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QGuiApplication,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from qframelesswindow import FramelessWindow, TitleBarBase
from qframelesswindow.titlebar import TitleBarButton
from qframelesswindow.utils import startSystemMove
from qfluentwidgets import (
    FluentIcon,
    InfoBar,
    InfoBarPosition,
    MessageBox,
    Theme,
    isDarkTheme,
    qconfig,
    setTheme,
    setThemeColor,
)

from core.adb_manager import (
    DeviceInfo,
    DeviceMonitorWorker,
    DeviceScanWorker,
    ScanResult,
    WirelessConnectWorker,
    WirelessDisconnectWorker,
    WirelessWizardWorker,
    extract_ip,
)
from core.altsnap_manager import AltSnapManager
from core.config import AppConfig, ConfigManager, codec_to_cli, normalize_wireless_address
from core.hardware_advisor import SCENE_PRESETS, HardwareAdvisor, SmartRecommendation
from core.i18n import I18n
from core.paths import AppPaths
from core.scrcpy_runner import (
    LaunchSpec,
    ScrcpyWorker,
    build_scrcpy_command,
    build_scrcpy_env_overrides,
    extract_resolution_max_size,
)
from core.window_rounder import WindowRounder, clamp_mirror_rect_to_monitors, is_win11_or_newer
from ui.components.tutorial_dialog import TutorialDialog
from ui.pages.home_page import HomePage
from ui.pages.monitor_page import MonitorPage
from ui.pages.settings_page import SettingsPage
from ui.pages.wireless_page import WirelessPage
from ui.styles.theme_qss import build_app_qss, current_palette


class _DwmMargins(ctypes.Structure):
    _fields_ = [
        ("cxLeftWidth", ctypes.c_int),
        ("cxRightWidth", ctypes.c_int),
        ("cyTopHeight", ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


class _AccentPolicy(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_uint),
        ("AccentFlags", ctypes.c_uint),
        ("GradientColor", ctypes.c_uint),
        ("AnimationId", ctypes.c_uint),
    ]


class _WindowCompAttrData(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.POINTER(_AccentPolicy)),
        ("SizeOfData", ctypes.c_size_t),
    ]


ACCENT_DISABLED = 0
ACCENT_ENABLE_BLURBEHIND = 3  # Zero-lag native Win10 DWM Gaussian blur (no drag stall!)
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4  # Win11 native Acrylic (never used on Win10!)
ACCENT_BORDER_ALL = 0x20 | 0x40 | 0x80 | 0x100
WM_ENTERSIZEMOVE = 0x0231
WM_EXITSIZEMOVE = 0x0232


def _set_win_accent_policy(
    hwnd: int,
    accent_state: int,
    gradient_abgr: int = 0,
    accent_flags: int = 0,
) -> bool:
    """Invoke Win32 SetWindowCompositionAttribute with a fresh AccentPolicy (zero stale state)."""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        set_wca = user32.SetWindowCompositionAttribute
        set_wca.argtypes = [wintypes.HWND, ctypes.POINTER(_WindowCompAttrData)]
        set_wca.restype = wintypes.BOOL
        policy = _AccentPolicy(accent_state, accent_flags, gradient_abgr, 0)
        data = _WindowCompAttrData(19, ctypes.pointer(policy), ctypes.sizeof(policy))
        return bool(set_wca(wintypes.HWND(int(hwnd)), ctypes.byref(data)))
    except Exception:
        return False


def _rgba_hex_to_abgr_uint(rgba_hex: str) -> int:
    """Convert RRGGBBAA hex string into Win32 AABBGGRR unsigned int."""
    abgr = "".join(rgba_hex[i : i + 2] for i in range(6, -1, -2))
    return int(abgr, 16)


def _set_dwm_frame_margins(hwnd: int, left: int, right: int, top: int, bottom: int) -> None:
    """Explicitly configure DwmExtendFrameIntoClientArea without leaking -1 white sheet on Win10."""
    if sys.platform != "win32":
        return
    try:
        dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
        margins = _DwmMargins(left, right, top, bottom)
        dwmapi.DwmExtendFrameIntoClientArea(wintypes.HWND(int(hwnd)), ctypes.byref(margins))
    except Exception:
        pass


def _notify_dwm_frame_changed(hwnd: int) -> None:
    """Ask Win32/DWM to refresh non-client/composition state on an already-visible HWND."""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        # SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED
        flags = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020
        user32.SetWindowPos(wintypes.HWND(int(hwnd)), 0, 0, 0, 0, 0, flags)
    except Exception:
        pass


def _strip_native_caption_buttons(hwnd: int) -> None:
    """Strip WS_SYSMENU & WS_MAXIMIZEBOX so Windows 10 DWM never paints ghost black — □ × buttons."""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        gwl_style = -16
        ws_sysmenu = 0x00080000
        ws_maximizebox = 0x00010000
        swp_flags = 0x0001 | 0x0002 | 0x0004 | 0x0020  # NOSIZE | NOMOVE | NOZORDER | FRAMECHANGED
        cur = user32.GetWindowLongW(wintypes.HWND(int(hwnd)), gwl_style)
        desired = cur & ~ws_sysmenu & ~ws_maximizebox
        if desired != cur:
            user32.SetWindowLongW(wintypes.HWND(int(hwnd)), gwl_style, desired)
            user32.SetWindowPos(wintypes.HWND(int(hwnd)), 0, 0, 0, 0, 0, swp_flags)
    except Exception:
        pass


def _is_windows_transparency_enabled() -> bool:
    """Check whether Windows Settings -> Personalization -> Colors -> Transparency effects is ON."""
    if sys.platform != "win32":
        return True
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            val, _ = winreg.QueryValueEx(key, "EnableTransparency")
            return bool(val)
    except Exception:
        return True


class ThinHelpTitleButton(TitleBarButton):
    """Lightweight hairline-stroke circular '?' button matching Windows — and × stroke weight."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(46, 32)
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color, bg_color = self._getColors()

        # Subtle hover/press tile matching minBtn/closeBtn
        painter.setPen(Qt.NoPen)
        painter.setBrush(bg_color)
        painter.drawRoundedRect(self.rect().adjusted(4, 2, -4, -2), 6, 6)

        cx = self.width() / 2.0
        cy = self.height() / 2.0

        # Hairline circle matching MinimizeButton/CloseButton 1.1px visual weight
        pen = QPen(color, 1.15)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        r = 6.2
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2.0, r * 2.0))

        # Delicate '?' curve
        path = QPainterPath()
        path.moveTo(cx - 1.9, cy - 1.9)
        path.cubicTo(cx - 1.9, cy - 3.6, cx + 2.0, cy - 3.6, cx + 2.0, cy - 1.6)
        path.cubicTo(cx + 2.0, cy - 0.3, cx, cy - 0.1, cx, cy + 1.15)
        painter.drawPath(path)

        # Tiny bottom dot
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QRectF(cx - 0.75, cy + 2.55, 1.5, 1.5))


class EngineCheckWorker(QThread):
    """Read-only background detector for internal/scrcpy.exe, adb.exe, and tools/AltSnap.exe."""

    checked = Signal(bool, str, bool, str, bool)

    def __init__(self, paths: AppPaths, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._paths = paths

    def run(self) -> None:
        scrcpy_ok, scrcpy_ver = self._paths.detect_scrcpy_version()
        adb_ok, adb_detail = self._paths.detect_adb_status()
        altsnap_ok = self._paths.locate_altsnap().is_file()
        self.checked.emit(scrcpy_ok, scrcpy_ver, adb_ok, adb_detail, altsnap_ok)


class BentoTitleBar(TitleBarBase):
    """48px frosted top header: Logo + Title | Segmented Capsule Nav | Help + Min + Close."""

    page_requested = Signal(str)
    help_requested = Signal()

    def __init__(self, paths: AppPaths, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("TopHeaderBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(48)
        self.setDoubleClickEnabled(False)

        # Compact control center does not need a maximize button; keep hidden/disabled for eventFilter safety
        self.maxBtn.hide()
        self.maxBtn.setFixedSize(0, 0)
        self.maxBtn.setDisabled(True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 6, 0)
        layout.setSpacing(8)

        # Left: crisp logo + concise app name (balanced width for true center alignment)
        left_box = QWidget(self)
        left_box.setFixedWidth(154)
        left_row = QHBoxLayout(left_box)
        left_row.setContentsMargins(0, 0, 0, 0)
        left_row.setSpacing(8)

        self._logo_label = QLabel(left_box)
        self._logo_label.setFixedSize(20, 20)
        logo_path = paths.locate_logo_png()
        if logo_path is not None and logo_path.is_file():
            pix = QPixmap(str(logo_path)).scaled(20, 20, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._logo_label.setPixmap(pix)
        left_row.addWidget(self._logo_label, 0, Qt.AlignVCenter)

        self._title_label = QLabel("Scrcpy Ultra", left_box)
        self._title_label.setObjectName("HeaderAppName")
        left_row.addWidget(self._title_label, 1, Qt.AlignVCenter)
        layout.addWidget(left_box, 0, Qt.AlignVCenter)

        layout.addStretch(1)

        # Center: Apple segmented capsule navigation bar
        self._nav_track = QFrame(self)
        self._nav_track.setObjectName("NavCapsuleTrack")
        self._nav_track.setAttribute(Qt.WA_StyledBackground, True)
        nav_row = QHBoxLayout(self._nav_track)
        nav_row.setContentsMargins(3, 3, 3, 3)
        nav_row.setSpacing(2)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: dict[str, QPushButton] = {}

        for key in ("home", "wireless", "monitor", "settings"):
            btn = QPushButton("", self._nav_track)
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.setFixedHeight(28)
            btn.setMinimumWidth(62)
            btn.setProperty("navCapsule", "true")
            btn.clicked.connect(lambda _=False, k=key: self.page_requested.emit(k))
            self._nav_group.addButton(btn)
            self._nav_buttons[key] = btn
            nav_row.addWidget(btn)

        self._nav_buttons["home"].setChecked(True)
        layout.addWidget(self._nav_track, 0, Qt.AlignVCenter)

        layout.addStretch(1)

        # Right: unified thin-stroke Help (?) + Minimize (—) + Close (×) trio
        right_box = QWidget(self)
        right_box.setFixedWidth(154)
        right_row = QHBoxLayout(right_box)
        right_row.setContentsMargins(0, 0, 0, 0)
        right_row.setSpacing(0)
        right_row.addStretch(1)

        self._help_btn = ThinHelpTitleButton(right_box)
        self._help_btn.setCursor(Qt.PointingHandCursor)
        self._help_btn.clicked.connect(self.help_requested.emit)
        right_row.addWidget(self._help_btn, 0, Qt.AlignVCenter)

        self.minBtn.setParent(right_box)
        self.minBtn.setFixedSize(46, 32)
        self.minBtn.setFocusPolicy(Qt.NoFocus)
        right_row.addWidget(self.minBtn, 0, Qt.AlignVCenter)

        self.closeBtn.setParent(right_box)
        self.closeBtn.setFixedSize(46, 32)
        self.closeBtn.setFocusPolicy(Qt.NoFocus)
        right_row.addWidget(self.closeBtn, 0, Qt.AlignVCenter)

        layout.addWidget(right_box, 0, Qt.AlignVCenter)
        self.sync_theme()

    def set_nav_labels(self, labels: dict[str, str], app_title: str, help_tooltip: str) -> None:
        self._title_label.setText(app_title)
        self._help_btn.setToolTip(help_tooltip)
        for key, text in labels.items():
            btn = self._nav_buttons.get(key)
            if btn is not None:
                btn.setText(text)

    def set_active_tab(self, route_key: str) -> None:
        btn = self._nav_buttons.get(route_key)
        if btn is not None:
            btn.setChecked(True)

    def sync_theme(self) -> None:
        """Keep Help (?), Minimize (—), and Close (×) crisp and visually unified across Light & Dark."""
        dark = isDarkTheme()
        fg = QColor("#F1F5F9") if dark else QColor("#0F172A")
        hover_bg = QColor(255, 255, 255, 22) if dark else QColor(15, 23, 42, 16)
        press_bg = QColor(255, 255, 255, 38) if dark else QColor(15, 23, 42, 28)

        for btn in (self._help_btn, self.minBtn):
            btn.setNormalColor(fg)
            btn.setHoverColor(fg)
            btn.setPressedColor(fg)
            btn.setHoverBackgroundColor(hover_bg)
            btn.setPressedBackgroundColor(press_bg)

        self.closeBtn.setNormalColor(fg)
        self.closeBtn.setHoverColor(QColor("#FFFFFF"))
        self.closeBtn.setPressedColor(QColor("#FFFFFF"))
        self.closeBtn.setHoverBackgroundColor(QColor("#E81123"))
        self.closeBtn.setPressedBackgroundColor(QColor("#C50F1F"))

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        """Always delegate window drag to native Win32 SC_MOVE | HTCAPTION (zero Python move loop)."""
        if sys.platform != "win32" or not (e.buttons() & Qt.LeftButton) or not self.canDrag(e.pos()):
            return
        startSystemMove(self.window(), e.globalPosition().toPoint())

    def canDrag(self, pos: QPoint) -> bool:  # noqa: N802
        """Allow dragging from blank header space and brand title, never interactive buttons."""
        child = self.childAt(pos)
        if child is None:
            return True
        if child in (self._title_label, self._logo_label):
            return True
        cur = child
        while cur is not None and cur is not self:
            if isinstance(cur, (QPushButton, TitleBarButton)) or cur is self._nav_track:
                return False
            cur = cur.parentWidget()
        return True


class MainWindow(FramelessWindow):
    """Compact sidebar-free frosted glass Bento Control Center."""

    def __init__(self) -> None:
        super().__init__()

        # Core services (100% preserved)
        self._paths = AppPaths()
        self._config_existed_on_start = self._paths.config_path.is_file()
        self._config_manager = ConfigManager(self._paths.config_path)
        self._config: AppConfig = self._config_manager.load()
        self._i18n = I18n(self._config.language)
        self._altsnap = AltSnapManager(self._paths)
        self._window_rounder = WindowRounder(self)
        self._window_rounder.attached.connect(self._on_window_rounder_attached)
        self._window_rounder.mirror_geometry_changed.connect(self._on_mirror_geometry_changed)
        self._pc_info = HardwareAdvisor.get_pc_info()

        # Runtime state
        self._devices: list[DeviceInfo] = []
        self._selected_serial: str = self._config.last_device_serial
        self._pending_wireless_serial: str | None = None
        self._smart_rec: SmartRecommendation | None = None
        self._auto_config_done_once = False
        self._shutting_down = False
        self._hidden_for_pure_mode = False
        self._is_frosted_active = False
        self._native_win11_mica = False
        self._active_accent_state = ACCENT_DISABLED
        self._win11_acrylic_abgr = 0
        self._in_size_move = False
        self._win10_blur_initialized = False
        self._applying_theme = False
        self._session_borderless = False
        self._session_codec_cli: str = "h265"
        self._stopping_mirroring = False
        self._pending_texture_event: tuple[int, int, bool] | None = None
        self._launcher_geo_ready = False
        self._last_normal_launcher_geo: tuple[int, int, int, int] | None = None

        # Background workers
        self._monitor_worker: DeviceMonitorWorker | None = None
        self._scan_worker: DeviceScanWorker | None = None
        self._engine_worker: EngineCheckWorker | None = None
        self._wizard_worker: WirelessWizardWorker | None = None
        self._connect_worker: WirelessConnectWorker | None = None
        self._disconnect_worker: WirelessDisconnectWorker | None = None
        self._scrcpy_worker: ScrcpyWorker | None = None

        # Debounce timer for hotplug refresh
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(1000)
        self._debounce_timer.timeout.connect(self._on_hotplug_debounced)

        # Debounce timer for persisting launcher / mirror window geometry changes
        self._geo_save_timer = QTimer(self)
        self._geo_save_timer.setSingleShot(True)
        self._geo_save_timer.setInterval(500)
        self._geo_save_timer.timeout.connect(self._persist_remembered_geometries)

        # Build frameless frosted shell & pages
        self._setup_shell()
        self._init_pages()
        self._apply_theme(self._config.theme_mode, persist=False)
        qconfig.themeChanged.connect(self._on_system_theme_changed)
        self._retranslate_all()
        self._restore_launcher_geometry()

        # Non-blocking startup tasks
        QTimer.singleShot(80, self._startup_sequence)

    # ------------------------------------------------------------ Frameless & Material
    def updateFrameless(self) -> None:  # noqa: N802
        """Use Qt 6.10+ safe frameless flags, immutable WA_TranslucentBackground, and zero native buttons."""
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAutoFillBackground(False)
        self.setWindowFlags(Qt.Window | Qt.NoTitleBarBackgroundHint)
        hwnd = int(self.winId())
        self.windowEffect.addWindowAnimation(hwnd)
        _strip_native_caption_buttons(hwnd)

    def nativeEvent(self, eventType, message):  # noqa: N802
        """Safeguard drag/resize against Win32 state-4 Acrylic latency via WM_ENTERSIZEMOVE/EXITSIZEMOVE."""
        if sys.platform == "win32":
            try:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_ENTERSIZEMOVE:
                    if self._active_accent_state == ACCENT_ENABLE_ACRYLICBLURBEHIND:
                        self._in_size_move = True
                        _set_win_accent_policy(
                            int(self.winId()),
                            ACCENT_ENABLE_BLURBEHIND,
                            gradient_abgr=0,
                            accent_flags=ACCENT_BORDER_ALL,
                        )
                elif msg.message == WM_EXITSIZEMOVE and self._in_size_move:
                    self._in_size_move = False
                    if self._active_accent_state == ACCENT_ENABLE_ACRYLICBLURBEHIND:
                        _set_win_accent_policy(
                            int(self.winId()),
                            ACCENT_ENABLE_ACRYLICBLURBEHIND,
                            gradient_abgr=self._win11_acrylic_abgr,
                            accent_flags=ACCENT_BORDER_ALL,
                        )
            except Exception:
                pass
        return super().nativeEvent(eventType, message)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        _strip_native_caption_buttons(int(self.winId()))

    def paintEvent(self, event) -> None:  # noqa: N802
        """Render 0%-noise silky Apple liquid glass glaze, subtle optical sheen, and 1px specular rim."""
        painter = QPainter(self)
        rect = self.rect()
        dark = isDarkTheme()

        if self._is_frosted_active:
            if self._native_win11_mica:
                painter.setCompositionMode(QPainter.CompositionMode_Source)
                painter.fillRect(rect, Qt.transparent)
            else:
                # Pure noise-free single-layer glaze aligned to macOS NSVisualEffectView aesthetics
                mat = self._config.window_material
                if dark:
                    glaze = QColor(20, 23, 32, 199) if mat == "mica" else QColor(17, 21, 30, 143)
                else:
                    glaze = QColor(245, 248, 253, 204) if mat == "mica" else QColor(246, 249, 254, 173)

                painter.setCompositionMode(QPainter.CompositionMode_Source)
                painter.fillRect(rect, glaze)

                # Smooth linear top optical sheen (zero speckles, soft light refraction across top glass)
                painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
                sheen = QLinearGradient(0, 0, 0, rect.height())
                if dark:
                    top_alpha = 7 if mat == "mica" else 12  # ~2.7% soft / ~4.7% acrylic
                    sheen.setColorAt(0.0, QColor(255, 255, 255, top_alpha))
                    sheen.setColorAt(0.55, QColor(255, 255, 255, 0))
                    sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
                else:
                    top_alpha = 32 if mat == "mica" else 44
                    sheen.setColorAt(0.0, QColor(255, 255, 255, top_alpha))
                    sheen.setColorAt(0.45, QColor(255, 255, 255, 0))
                    sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
                painter.fillRect(rect, sheen)

                # Crisp 1px inner specular glass rim highlight
                rim_color = QColor(255, 255, 255, 34) if dark else QColor(255, 255, 255, 190)
                painter.setPen(QPen(rim_color, 1))
                painter.setBrush(Qt.NoBrush)
                painter.drawRect(rect.adjusted(0, 0, -1, -1))
                if dark:
                    painter.setPen(QPen(QColor(255, 255, 255, 50), 1))
                    painter.drawLine(1, 0, rect.width() - 2, 0)
        else:
            p = current_palette(dark)
            painter.setCompositionMode(QPainter.CompositionMode_Source)
            painter.fillRect(rect, QColor(p.solid_canvas_bg))
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            edge = QColor(255, 255, 255, 18) if dark else QColor(15, 23, 42, 20)
            painter.setPen(QPen(edge, 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(rect.adjusted(0, 0, -1, -1))
        painter.end()

    def _setup_shell(self) -> None:
        self.setWindowTitle(self._i18n.t("app_title"))
        self.resize(780, 530)
        self.setMinimumSize(740, 520)

        # Keep WA_TranslucentBackground=True & autoFillBackground=False IMMUTABLE for the entire
        # lifetime of MainWindow (never toggled at runtime; solid mode simply paints alpha=255 in paintEvent).
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAutoFillBackground(False)
        self.setStyleSheet("MainWindow { background: transparent; }")

        # Windows 10 (Build 19045): initialize DwmEnableBlurBehindWindow + ACCENT_ENABLE_BLURBEHIND (3)
        # ONCE before first show() regardless of initial material (acrylic/mica/solid) and NEVER
        # disable or mutate DWM state at runtime (calling ACCENT_DISABLED on a visible Win10 HWND
        # degrades DWM blur luminance permanently until restart).
        if not is_win11_or_newer() and _is_windows_transparency_enabled():
            try:
                hwnd = int(self.winId())
                self.windowEffect.enableBlurBehindWindow(hwnd)
                _set_win_accent_policy(
                    hwnd,
                    ACCENT_ENABLE_BLURBEHIND,
                    gradient_abgr=0,
                    accent_flags=ACCENT_BORDER_ALL,
                )
                self._win10_blur_initialized = True
                self._active_accent_state = ACCENT_ENABLE_BLURBEHIND
            except Exception:
                pass

        icon_path = self._paths.locate_icon()
        if icon_path is not None:
            self.setWindowIcon(QIcon(str(icon_path)))

        # Replace default TitleBar with our 48px integrated frosted BentoTitleBar
        self._bento_title_bar = BentoTitleBar(self._paths, self)
        self._bento_title_bar.page_requested.connect(self.switch_page)
        self._bento_title_bar.help_requested.connect(self._open_tutorial_dialog)
        self.setTitleBar(self._bento_title_bar)

        # Main vertical layout: TitleBar (48px) -> Page Stack (expanding)
        self._root_widget = QWidget(self)
        self._root_widget.setObjectName("MainRoot")
        self._root_widget.setAttribute(Qt.WA_StyledBackground, True)
        self._root_widget.setAutoFillBackground(False)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._root_widget)

        root_v = QVBoxLayout(self._root_widget)
        root_v.setContentsMargins(0, 0, 0, 0)
        root_v.setSpacing(0)
        root_v.addWidget(self._bento_title_bar, 0)

        self._stack = QStackedWidget(self._root_widget)
        self._stack.setAutoFillBackground(False)
        self._stack.setStyleSheet("QStackedWidget { background: transparent; border: none; }")
        root_v.addWidget(self._stack, 1)

        self._center_on_screen()

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = geo.x() + (geo.width() - self.width()) // 2
        y = geo.y() + (geo.height() - self.height()) // 2
        self.move(max(geo.x(), x), max(geo.y(), y))

    def _restore_launcher_geometry(self) -> None:
        """Restore remembered launcher window size & position safely onto connected screens."""
        cfg = self._config
        w = cfg.launcher_window_width if cfg.launcher_window_width is not None else 780
        h = cfg.launcher_window_height if cfg.launcher_window_height is not None else 530
        w = max(self.minimumWidth(), int(w))
        h = max(self.minimumHeight(), int(h))

        target_screen = QGuiApplication.primaryScreen()
        if cfg.launcher_window_x is not None and cfg.launcher_window_y is not None:
            cx = int(cfg.launcher_window_x) + w // 2
            cy = int(cfg.launcher_window_y) + h // 2
            for scr in QGuiApplication.screens():
                if scr.availableGeometry().contains(cx, cy):
                    target_screen = scr
                    break

        if target_screen is not None:
            avail = target_screen.availableGeometry()
            w = min(w, avail.width())
            h = min(h, avail.height())
            self.resize(w, h)
            if cfg.launcher_window_x is not None and cfg.launcher_window_y is not None:
                min_x = avail.left()
                max_x = max(min_x, avail.right() - w + 1)
                min_y = avail.top()
                max_y = max(min_y, avail.bottom() - h + 1)
                nx = max(min_x, min(int(cfg.launcher_window_x), max_x))
                ny = max(min_y, min(int(cfg.launcher_window_y), max_y))
                self.move(nx, ny)
                self._last_normal_launcher_geo = (nx, ny, w, h)
                return
            self._center_on_screen()
            self._last_normal_launcher_geo = (int(self.x()), int(self.y()), int(self.width()), int(self.height()))
        else:
            self.resize(w, h)
            self._center_on_screen()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not hasattr(self, "_launcher_geo_ready"):
            return
        self._launcher_geo_ready = True
        if not self.isMinimized() and not self.isMaximized() and not self._hidden_for_pure_mode:
            self._last_normal_launcher_geo = (int(self.x()), int(self.y()), int(self.width()), int(self.height()))

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        self._record_launcher_geometry()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._record_launcher_geometry()

    def _record_launcher_geometry(self) -> None:
        if (
            not getattr(self, "_launcher_geo_ready", False)
            or getattr(self, "_shutting_down", False)
            or getattr(self, "_hidden_for_pure_mode", False)
            or not self.isVisible()
            or self.isMinimized()
            or self.isMaximized()
        ):
            return
        w, h = int(self.width()), int(self.height())
        if w >= self.minimumWidth() and h >= self.minimumHeight():
            geo = (int(self.x()), int(self.y()), w, h)
            if geo != self._last_normal_launcher_geo:
                self._last_normal_launcher_geo = geo
                self._geo_save_timer.start()

    def _on_mirror_geometry_changed(self, x: int, y: int, w: int, h: int) -> None:
        if not self._config.remember_window_geometry:
            return
        self._config.mirror_window_x = int(x)
        self._config.mirror_window_y = int(y)
        self._config.mirror_window_width = int(w)
        self._config.mirror_window_height = int(h)
        self._sync_window_geometry_ui()
        if not self._shutting_down:
            self._geo_save_timer.start()

    def _capture_mirror_geometry_to_config(self, *, save: bool = False) -> None:
        if not self._config.remember_window_geometry:
            return
        rect = self._window_rounder.last_valid_client_rect
        if rect is not None:
            self._config.mirror_window_x = int(rect[0])
            self._config.mirror_window_y = int(rect[1])
            self._config.mirror_window_width = int(rect[2])
            self._config.mirror_window_height = int(rect[3])
            self._sync_window_geometry_ui()
        if save:
            self._config_manager.save(self._config)

    def _sync_window_geometry_ui(self) -> None:
        if hasattr(self, "_home_page"):
            self._home_page.sync_window_geometry_indicator()

    def _reset_mirror_window_geometry(self) -> None:
        """Clear saved mirror window size/position, reset preset to center, and notify user."""
        self._config.clear_mirror_geometry()
        self._config.window_position = "center"
        self._config.user_has_custom_settings = True
        self._config_manager.save(self._config)
        self._home_page.apply_config_to_ui(self._config)
        self._toast_success(self._i18n.t("toast_window_geo_reset"))

    def _persist_remembered_geometries(self) -> None:
        if self._last_normal_launcher_geo is not None:
            lx, ly, lw, lh = self._last_normal_launcher_geo
            self._config.launcher_window_x = lx
            self._config.launcher_window_y = ly
            self._config.launcher_window_width = lw
            self._config.launcher_window_height = lh
        self._capture_mirror_geometry_to_config(save=False)
        self._config_manager.save(self._config)

    def _enforce_transparent_containers(self) -> None:
        """Guarantee no top-level or scroll container acquires an opaque fill after setTheme()."""
        if self._shutting_down:
            return
        from PySide6.QtWidgets import QScrollArea

        self.setAutoFillBackground(False)
        self._root_widget.setAutoFillBackground(False)
        self._stack.setAutoFillBackground(False)
        if hasattr(self, "_pages"):
            for page in self._pages.values():
                page.setAutoFillBackground(False)
        for sa in self.findChildren(QScrollArea):
            sa.setAutoFillBackground(False)
            sa.setStyleSheet("QScrollArea { border: none; background: transparent; }")
            if sa.viewport() is not None:
                sa.viewport().setAutoFillBackground(False)
                sa.viewport().setStyleSheet("background: transparent;")
        self.update()
        self._root_widget.update()

    def _apply_window_material(self, material: str, persist: bool = True) -> None:
        material = material if material in ("acrylic", "mica", "solid") else "acrylic"
        self._config.window_material = material

        dark = isDarkTheme()
        hwnd = int(self.winId())
        can_frost = material in ("acrylic", "mica") and _is_windows_transparency_enabled()
        frosted = False
        native_mica = False
        desired_accent = ACCENT_DISABLED
        desired_abgr = 0

        try:
            _strip_native_caption_buttons(hwnd)

            if is_win11_or_newer():
                # Windows 11 path: native Acrylic (state 4) or native Mica
                if material == "mica" and can_frost:
                    if not self._native_win11_mica or self._active_accent_state != ACCENT_DISABLED:
                        _set_win_accent_policy(hwnd, ACCENT_DISABLED)
                    self.windowEffect.setMicaEffect(hwnd, isDarkMode=dark)
                    frosted = True
                    native_mica = True
                    desired_accent = ACCENT_DISABLED
                elif material == "acrylic" and can_frost:
                    if self._native_win11_mica:
                        _set_dwm_frame_margins(hwnd, 0, 0, 0, 0)
                    tint_hex = "10141E28" if dark else "F4F7FC30"
                    desired_abgr = _rgba_hex_to_abgr_uint(tint_hex)
                    if self._active_accent_state != ACCENT_ENABLE_ACRYLICBLURBEHIND or self._win11_acrylic_abgr != desired_abgr:
                        self.windowEffect.enableBlurBehindWindow(hwnd)
                        _set_win_accent_policy(
                            hwnd,
                            ACCENT_ENABLE_ACRYLICBLURBEHIND,
                            gradient_abgr=desired_abgr,
                            accent_flags=ACCENT_BORDER_ALL,
                        )
                    frosted = True
                    desired_accent = ACCENT_ENABLE_ACRYLICBLURBEHIND
                else:
                    if self._native_win11_mica:
                        _set_dwm_frame_margins(hwnd, 0, 0, 1, 0)
                    if self._active_accent_state != ACCENT_DISABLED:
                        _set_win_accent_policy(hwnd, ACCENT_DISABLED)
                    frosted = False
                    desired_accent = ACCENT_DISABLED
            else:
                # Windows 10 (Build 19045) zero-runtime-DWM-mutation path:
                # State 3 (ACCENT_ENABLE_BLURBEHIND) stays permanently active for the entire window
                # lifetime. Solid mode paints 100% opaque alpha=255 in paintEvent + opaque card QSS
                # (zero bleed, zero drag latency, zero DWM brightness degradation on round-trip!).
                if not self._win10_blur_initialized and _is_windows_transparency_enabled():
                    self.windowEffect.enableBlurBehindWindow(hwnd)
                    _set_win_accent_policy(
                        hwnd,
                        ACCENT_ENABLE_BLURBEHIND,
                        gradient_abgr=0,
                        accent_flags=ACCENT_BORDER_ALL,
                    )
                    self._win10_blur_initialized = True
                    self._active_accent_state = ACCENT_ENABLE_BLURBEHIND

                frosted = bool(material in ("acrylic", "mica") and can_frost)
                desired_accent = self._active_accent_state
        except Exception:
            frosted = False
            native_mica = False
            desired_accent = ACCENT_DISABLED

        self._is_frosted_active = frosted
        self._native_win11_mica = native_mica
        self._active_accent_state = desired_accent
        self._win11_acrylic_abgr = desired_abgr
        self._in_size_move = False

        # Never mutate top-level MainWindow stylesheet at runtime; style ONLY child MainRoot!
        self._root_widget.setStyleSheet(build_app_qss(dark=dark, frosted=frosted, material=material))
        if hasattr(self, "_settings_page"):
            self._settings_page.set_material_selection(material)
        self._enforce_transparent_containers()
        if persist:
            self._config_manager.save(self._config)

    # ------------------------------------------------------------ Pages & Nav
    def _init_pages(self) -> None:
        self._home_page = HomePage(self._i18n, self._config, self._stack)
        self._wireless_page = WirelessPage(self._i18n, self._config.last_ip, self._stack)
        self._monitor_page = MonitorPage(self._i18n, self._stack)
        self._settings_page = SettingsPage(
            self._i18n, self._paths, self._pc_info, self._config, self._stack
        )

        self._pages: dict[str, QWidget] = {
            "home": self._home_page,
            "wireless": self._wireless_page,
            "monitor": self._monitor_page,
            "settings": self._settings_page,
        }
        for page in self._pages.values():
            self._stack.addWidget(page)

        # Home page connections
        self._home_page.refresh_requested.connect(
            lambda: self._trigger_device_scan(allow_auto_recovery=True)
        )
        self._home_page.reset_adb_requested.connect(self._trigger_deep_adb_reset)
        self._home_page.open_wireless_requested.connect(lambda: self.switch_page("wireless"))
        self._home_page.device_selected.connect(self._on_device_selected)
        self._home_page.preset_selected.connect(self._on_preset_selected)
        self._home_page.params_changed.connect(self._on_config_mutated)
        self._home_page.av1_selected_notice.connect(self._on_av1_selected)
        self._home_page.screen_off_enabled_notice.connect(self._on_screen_off_enabled_notice)
        self._home_page.reset_window_geometry_requested.connect(self._reset_mirror_window_geometry)
        self._home_page.rounded_corners_changed.connect(self._on_rounded_corners_changed)
        self._home_page.altsnap_toggled.connect(self._on_altsnap_toggled)
        self._home_page.start_mirror_requested.connect(self._start_mirroring)
        self._home_page.stop_mirror_requested.connect(self._stop_mirroring)

        # Wireless page connections
        self._wireless_page.refresh_requested.connect(
            lambda: self._trigger_device_scan(allow_auto_recovery=True)
        )
        self._wireless_page.wizard_requested.connect(self._start_wireless_wizard)
        self._wireless_page.manual_connect_requested.connect(self._start_manual_connect)
        self._wireless_page.disconnect_requested.connect(self._confirm_disconnect_one)
        self._wireless_page.disconnect_all_requested.connect(self._confirm_disconnect_all)
        self._wireless_page.delete_history_requested.connect(self._delete_wireless_history)

        # Monitor page connections
        self._monitor_page.set_auto_scroll(self._config.log_auto_scroll)
        self._monitor_page.set_print_fps_enabled(self._config.print_fps)
        self._monitor_page.back_to_home_requested.connect(lambda: self.switch_page("home"))
        self._monitor_page.start_mirror_requested.connect(self._start_mirroring)
        self._monitor_page.stop_mirror_requested.connect(self._stop_mirroring)
        self._monitor_page.auto_scroll_changed.connect(self._on_log_auto_scroll_changed)
        self._monitor_page.logs_copied.connect(
            lambda: self._toast_success(self._i18n.t("log_copied_toast"))
        )
        self._monitor_page.logs_cleared.connect(
            lambda: self._toast_info(self._i18n.t("log_cleared_toast"))
        )

        # Settings page connections
        self._settings_page.theme_changed.connect(lambda mode: self._apply_theme(mode, persist=True))
        self._settings_page.material_changed.connect(
            lambda mat: self._apply_window_material(mat, persist=True)
        )
        self._settings_page.language_changed.connect(self._on_language_changed)
        self._settings_page.runtime_pref_changed.connect(self._on_config_mutated)
        self._settings_page.rescan_engine_requested.connect(lambda: self._run_engine_check(notify=True))

        self.switch_page("home")

    def switch_page(self, route_key: str) -> None:
        page = self._pages.get(route_key)
        if page is not None:
            self._stack.setCurrentWidget(page)
            self._bento_title_bar.set_active_tab(route_key)

    # ------------------------------------------------------------ Startup Flow
    def _startup_sequence(self) -> None:
        if self._shutting_down:
            return

        self._run_engine_check(notify=False)

        altsnap_available = self._altsnap.is_available()
        self._home_page.set_altsnap_available(altsnap_available)
        if self._config.altsnap_enabled:
            self._start_altsnap_if_available()

        # Run initial ADB scan BEFORE starting DeviceMonitorWorker to prevent cold-start daemon race
        self._trigger_device_scan(allow_auto_recovery=True)

        if self._config.show_tutorial:
            QTimer.singleShot(650, self._open_tutorial_dialog)

    # ---------------------------------------------------------- Theme & Locale
    def _apply_theme(self, mode: str, persist: bool = True) -> None:
        mode = mode if mode in ("light", "dark", "auto") else "auto"
        self._config.theme_mode = mode

        theme_map = {"light": Theme.LIGHT, "dark": Theme.DARK, "auto": Theme.AUTO}
        self._applying_theme = True
        try:
            setTheme(theme_map[mode], save=False)
            setThemeColor("#0A84FF" if isDarkTheme() else "#007AFF", save=False)
        finally:
            self._applying_theme = False

        self._bento_title_bar.sync_theme()
        self._apply_window_material(self._config.window_material, persist=False)

        if hasattr(self, "_monitor_page"):
            self._monitor_page.recolor_logs()
        if hasattr(self, "_settings_page"):
            self._settings_page.set_theme_selection(mode)

        # Post-signal safeguard after qfluentwidgets finishes internal style updates
        QTimer.singleShot(0, self._enforce_transparent_containers)

        if persist:
            self._config_manager.save(self._config)

    def _on_system_theme_changed(self, _theme: Theme) -> None:
        if self._shutting_down or self._applying_theme:
            return
        self._applying_theme = True
        try:
            setThemeColor("#0A84FF" if isDarkTheme() else "#007AFF", save=False)
        finally:
            self._applying_theme = False
        self._bento_title_bar.sync_theme()
        self._apply_window_material(self._config.window_material, persist=False)
        self._monitor_page.recolor_logs()
        QTimer.singleShot(0, self._enforce_transparent_containers)

    def _on_language_changed(self, lang: str) -> None:
        if lang == self._i18n.lang:
            return
        self._i18n.set_language(lang)
        self._config.language = self._i18n.lang
        self._config_manager.save(self._config)
        self._retranslate_all()

    def _retranslate_all(self) -> None:
        t = self._i18n.t
        self.setWindowTitle(t("app_title"))
        self._bento_title_bar.set_nav_labels(
            {
                "home": t("nav_home"),
                "wireless": t("nav_wireless"),
                "monitor": t("nav_monitor"),
                "settings": t("nav_settings"),
            },
            app_title=t("app_title"),
            help_tooltip=t("nav_guide"),
        )
        self._home_page.retranslate_ui()
        self._wireless_page.retranslate_ui()
        self._monitor_page.retranslate_ui()
        self._settings_page.retranslate_ui()

    # ---------------------------------------------------------- Engine & Tools
    def _run_engine_check(self, notify: bool = False) -> None:
        if self._engine_worker is not None and self._engine_worker.isRunning():
            return
        worker = EngineCheckWorker(self._paths, self)
        worker.checked.connect(
            lambda sc_ok, sc_ver, adb_ok, adb_det, alt_ok: self._on_engine_checked(
                sc_ok, sc_ver, adb_ok, adb_det, alt_ok, notify
            )
        )
        worker.finished.connect(worker.deleteLater)
        self._engine_worker = worker
        worker.start()

    def _on_engine_checked(
        self,
        scrcpy_ok: bool,
        scrcpy_ver: str,
        adb_ok: bool,
        adb_detail: str,
        altsnap_ok: bool,
        notify: bool,
    ) -> None:
        self._engine_worker = None
        self._settings_page.set_engine_status(scrcpy_ok, scrcpy_ver, adb_ok, adb_detail, altsnap_ok)
        self._home_page.set_altsnap_available(altsnap_ok)
        if notify:
            self._toast_info(self._i18n.t("toast_engine_refreshed"))

    def _start_altsnap_if_available(self) -> None:
        ok, status = self._altsnap.ensure_running()
        if status == "started":
            self._log(self._i18n.t("log_altsnap_started"))
        elif status == "already_running":
            self._log(self._i18n.t("log_altsnap_running"))
        elif status == "missing":
            self._log(self._i18n.t("log_altsnap_missing"))
        elif not ok:
            self._log("[WARN] Failed to launch tools/AltSnap.exe")

    def _on_altsnap_toggled(self, enabled: bool) -> None:
        if enabled:
            self._start_altsnap_if_available()
        else:
            if self._altsnap.stop():
                self._log(self._i18n.t("log_altsnap_stopped"))

    def _on_av1_selected(self) -> None:
        self._toast_warning(
            self._i18n.t("av1_warning_text"),
            title=self._i18n.t("av1_warning_title"),
            duration=5500,
        )

    def _on_screen_off_enabled_notice(self) -> None:
        self._toast_warning(
            self._i18n.t("screen_off_warning"),
            title=self._i18n.t("screen_off_warning_title"),
            duration=5500,
        )

    def _on_rounded_corners_changed(
        self,
        enabled: bool,
        radius: int,
        style: str,
        smooth_bezel: bool,
        window_glow: bool,
    ) -> None:
        if not self._session_borderless:
            return
        self._window_rounder.update_settings(
            enabled=enabled,
            radius=radius,
            mode=style,
            smooth_bezel=smooth_bezel,
            window_glow=window_glow,
        )

    def _on_window_rounder_attached(self, _hwnd: int) -> None:
        if not self._session_borderless:
            return
        if not self._config.rounded_corners:
            self._log(self._i18n.t("log_borderless_resizer_attached"))
            return
        if self._config.corner_style == "native" and is_win11_or_newer():
            self._log(self._i18n.t("log_rounder_attached_native"))
        else:
            bezel_state = "ON" if self._config.smooth_bezel else "OFF"
            self._log(
                self._i18n.t(
                    "log_rounder_attached",
                    radius=self._config.corner_radius,
                    bezel=bezel_state,
                )
            )

    # -------------------------------------------------------- Device Discovery
    def _start_device_monitor(self) -> None:
        if self._monitor_worker is not None and self._monitor_worker.isRunning():
            return
        worker = DeviceMonitorWorker(self._paths.locate_adb(), self)
        worker.devices_changed.connect(self._on_hotplug_signal)
        worker.log_message.connect(self._log)
        self._monitor_worker = worker
        worker.start()
        self._log(self._i18n.t("log_hotplug_started"))

    def _on_hotplug_signal(self) -> None:
        if not self._shutting_down:
            self._debounce_timer.start()

    def _on_hotplug_debounced(self) -> None:
        if self._shutting_down:
            return
        self._log(self._i18n.t("log_hotplug_triggered"))
        self._trigger_device_scan()

    def _trigger_device_scan(
        self,
        *,
        allow_auto_recovery: bool = False,
        force_deep_reset: bool = False,
    ) -> None:
        if self._shutting_down:
            return
        if self._scan_worker is not None and self._scan_worker.isRunning():
            return

        self._home_page.set_scanning(True)
        self._log(self._i18n.t("log_resetting_adb" if force_deep_reset else "log_refreshing"))

        worker = DeviceScanWorker(
            self._paths.locate_adb(),
            allow_auto_recovery=allow_auto_recovery,
            force_deep_reset=force_deep_reset,
            parent=self,
        )
        worker.log_message.connect(self._log)
        worker.scan_finished.connect(self._on_scan_finished)
        worker.finished.connect(worker.deleteLater)
        self._scan_worker = worker
        worker.start()

    def _trigger_deep_adb_reset(self) -> None:
        if self._shutting_down:
            return
        if self._scan_worker is not None and self._scan_worker.isRunning():
            return
        if self._monitor_worker is not None:
            self._monitor_worker.stop()
            self._monitor_worker = None
        self._trigger_device_scan(allow_auto_recovery=True, force_deep_reset=True)

    def _on_scan_finished(self, result: ScanResult) -> None:
        self._scan_worker = None
        if self._shutting_down:
            return

        t = self._i18n.t
        if result.error_code == "adb_not_found":
            self._log(t("log_adb_not_found"))
        elif result.error_code == "timeout":
            self._log(t("log_adb_timeout"))
        elif result.error_code == "exception":
            self._log(t("log_scan_failed", e=result.error_detail))

        if result.offline_serials:
            self._log(t("log_device_offline", devices=", ".join(result.offline_serials)))
        if result.unauthorized_serials:
            self._log(t("log_device_unauth", devices=", ".join(result.unauthorized_serials)))

        self._devices = result.ready_devices

        available_serials = [d.serial for d in self._devices]
        if self._pending_wireless_serial and self._pending_wireless_serial in available_serials:
            self._selected_serial = self._pending_wireless_serial
            self._pending_wireless_serial = None
            dev = self._find_device(self._selected_serial)
            if dev is not None:
                self._log(t("log_auto_select", name=dev.display_name(t("device_wireless_suffix"))))
                self._config.last_device_serial = dev.serial
                self._config_manager.record_wireless_connection(
                    self._config, dev.serial, dev.friendly_model
                )
                self._config_manager.save(self._config)
        elif self._selected_serial in available_serials:
            pass
        elif self._config.last_device_serial and self._config.last_device_serial in available_serials:
            self._selected_serial = self._config.last_device_serial
        else:
            self._selected_serial = available_serials[0] if available_serials else ""

        history_updated = False
        for dev in self._devices:
            if dev.is_wireless:
                for rec in self._config.wireless_history:
                    if rec.get("address") == dev.serial and not rec.get("name") and dev.friendly_model != dev.serial:
                        rec["name"] = dev.friendly_model
                        history_updated = True
        if history_updated:
            self._config_manager.save(self._config)

        self._home_page.set_devices(
            self._devices,
            self._selected_serial,
            offline_count=len(result.offline_serials),
            unauth_count=len(result.unauthorized_serials),
            usb_hint=result.usb_hint,
        )
        self._wireless_page.set_devices_and_history(
            self._devices,
            self._config.wireless_history,
            last_ip=self._config.last_ip,
        )
        self._monitor_page.set_has_device(bool(self._devices))

        if self._monitor_worker is None or not self._monitor_worker.isRunning():
            self._start_device_monitor()

        if result.recovered_via_reset:
            self._log(t("log_adb_recovered"))
            self._toast_success(t("toast_adb_recovered"))

        if self._devices:
            self._log(t("log_found_devices", count=len(self._devices)))
            current = self._find_device(self._selected_serial)
            if current is not None:
                self._smart_rec = HardwareAdvisor.generate_recommendation(
                    current.screen_size, current.friendly_model, self._pc_info.ram_gb
                )
                # Only run automatic smart recommendation ONCE on a truly fresh install (no config.json yet).
                # Once any config exists, NEVER overwrite user settings automatically on startup!
                if (
                    not self._config_existed_on_start
                    and not self._config.user_has_custom_settings
                    and not self._auto_config_done_once
                ):
                    self._apply_smart_recommendation(current, show_toast=False)
                elif not self._auto_config_done_once:
                    self._log(t("log_using_saved_params"))
                    self._home_page.set_smart_recommendation(self._smart_rec, active=False)
                self._auto_config_done_once = True
        else:
            self._log(t("log_no_device"))

    def _on_device_selected(self, serial: str) -> None:
        self._selected_serial = serial
        if serial and serial != self._config.last_device_serial:
            self._config.last_device_serial = serial
            self._config_manager.save(self._config)
        dev = self._find_device(serial)
        if dev is not None:
            self._smart_rec = HardwareAdvisor.generate_recommendation(
                dev.screen_size, dev.friendly_model, self._pc_info.ram_gb
            )
            self._home_page.set_smart_recommendation(self._smart_rec, active=False)

    def _find_device(self, serial: str) -> DeviceInfo | None:
        for dev in self._devices:
            if dev.serial == serial:
                return dev
        return None

    # ---------------------------------------------------- Presets & Parameters
    def _on_preset_selected(self, key: str) -> None:
        t = self._i18n.t
        if key == "smart":
            dev = self._find_device(self._selected_serial)
            self._apply_smart_recommendation(dev, show_toast=True)
            return

        profile = SCENE_PRESETS.get(key)
        if profile is None:
            return

        self._config.resolution = profile.resolution
        self._config.fps = profile.fps
        self._config.bitrate = profile.bitrate
        self._config.codec = profile.codec
        self._config.user_has_custom_settings = True
        self._home_page.apply_config_to_ui(self._config)
        self._config_manager.save(self._config)

        label_map = {
            "ultra_quality": t("preset_ultra"),
            "gaming": t("preset_gaming"),
            "low_latency": t("preset_low_latency"),
        }
        self._toast_success(t("preset_applied_toast", name=label_map.get(key, key)))

    def _apply_smart_recommendation(self, dev: DeviceInfo | None, show_toast: bool = False) -> None:
        t = self._i18n.t
        screen_size = dev.screen_size if dev else None
        model = dev.friendly_model if dev else "PC"
        rec = HardwareAdvisor.generate_recommendation(screen_size, model, self._pc_info.ram_gb)
        self._smart_rec = rec

        self._config.resolution = rec.resolution
        self._config.fps = rec.fps
        self._config.bitrate = rec.bitrate
        self._config.codec = rec.codec
        self._config.user_has_custom_settings = True
        self._home_page.apply_config_to_ui(self._config)
        self._home_page.set_smart_recommendation(rec, active=True)
        self._config_manager.save(self._config)

        screen_str = f"{rec.screen_size[0]}x{rec.screen_size[1]}" if rec.screen_size else "Unknown"
        self._log(t("log_autoconfig_summary", model=rec.device_model, screen=screen_str, ram=rec.pc_ram))
        self._log(
            t(
                "log_autoconfig_recommend",
                res=rec.resolution,
                fps=rec.fps,
                bitrate=rec.bitrate,
                codec=rec.codec,
            )
        )
        if show_toast:
            self._toast_success(t("preset_applied_toast", name=t("preset_smart")))

    def _on_config_mutated(self) -> None:
        self._config.user_has_custom_settings = True
        self._monitor_page.set_print_fps_enabled(self._config.print_fps)
        self._home_page.sync_print_fps_state(self._config.print_fps)
        self._sync_window_geometry_ui()
        self._config_manager.save(self._config)

    def _on_log_auto_scroll_changed(self, enabled: bool) -> None:
        self._config.log_auto_scroll = bool(enabled)
        self._config_manager.save(self._config)

    # ------------------------------------------------------- Wireless Actions
    def _start_wireless_wizard(self, usb_serial: str) -> None:
        if self._wizard_worker is not None and self._wizard_worker.isRunning():
            return

        self._log(self._i18n.t("log_wireless_detecting_ip", device=usb_serial))
        self._wireless_page.set_wizard_state(running=True, current_step=1)

        worker = WirelessWizardWorker(self._paths.locate_adb(), usb_serial, self)
        worker.step_changed.connect(self._on_wizard_step_changed)
        worker.log_message.connect(self._log)
        worker.finished_result.connect(self._on_wizard_finished)
        worker.finished.connect(worker.deleteLater)
        self._wizard_worker = worker
        worker.start()

    def _on_wizard_step_changed(self, step: int, detail: str) -> None:
        t = self._i18n.t
        self._wireless_page.set_wizard_state(running=True, current_step=step)
        if step == 2:
            ip = extract_ip(detail)
            self._log(t("log_wireless_ip_found", ip=ip))
            self._log(t("log_wireless_tcpip", device=detail))
            self._log(t("log_wireless_wait"))
            self._wireless_page.set_ip_text(ip)
        elif step == 3:
            self._log(t("log_wireless_connecting", target=detail))

    def _on_wizard_finished(self, success: bool, target: str, detail: str) -> None:
        self._wizard_worker = None
        t = self._i18n.t

        if success:
            self._wireless_page.set_wizard_state(running=False, succeeded=True)
            self._log(t("log_wireless_connected", target=target))
            self._pending_wireless_serial = target
            self._config_manager.record_wireless_connection(self._config, target)
            self._config_manager.save(self._config)
            self._wireless_page.set_devices_and_history(
                self._devices, self._config.wireless_history, last_ip=self._config.last_ip
            )
            self._toast_success(
                t("wizard_success_msg", target=target),
                title=t("wizard_success_title"),
                duration=5000,
            )
            QTimer.singleShot(450, self._trigger_device_scan)
        else:
            self._wireless_page.set_wizard_state(running=False, succeeded=False)
            if detail == "ip_not_found":
                msg = t("log_wireless_ip_failed")
            elif detail == "timeout":
                msg = t("log_adb_timeout")
            else:
                msg = t("log_wireless_failed", output=detail)
            self._log(msg)
            self._toast_warning(msg)

    def _start_manual_connect(self, raw_address: str) -> None:
        t = self._i18n.t
        target = normalize_wireless_address(raw_address)
        if not target:
            self._toast_warning(t("manual_ip_empty"))
            return
        if self._connect_worker is not None and self._connect_worker.isRunning():
            return

        self._wireless_page.set_connecting_state(True)
        self._log(t("log_wireless_connecting", target=target))

        worker = WirelessConnectWorker(self._paths.locate_adb(), target, self)
        worker.log_message.connect(self._log)
        worker.finished_result.connect(self._on_manual_connect_finished)
        worker.finished.connect(worker.deleteLater)
        self._connect_worker = worker
        worker.start()

    def _on_manual_connect_finished(self, success: bool, target: str, detail: str) -> None:
        self._connect_worker = None
        self._wireless_page.set_connecting_state(False)
        t = self._i18n.t

        if success:
            self._log(t("log_wireless_connected", target=target))
            self._pending_wireless_serial = target
            self._config_manager.record_wireless_connection(self._config, target)
            self._config_manager.save(self._config)
            self._wireless_page.set_ip_text(extract_ip(target))
            self._wireless_page.set_devices_and_history(
                self._devices, self._config.wireless_history, last_ip=self._config.last_ip
            )
            self._toast_success(
                t("wizard_success_msg", target=target),
                title=t("wizard_success_title"),
                duration=4000,
            )
            QTimer.singleShot(450, self._trigger_device_scan)
        else:
            msg = t("log_adb_timeout") if detail == "timeout" else t("log_wireless_failed", output=detail)
            self._log(msg)
            self._toast_warning(msg)

    def _confirm_disconnect_one(self, serial: str) -> None:
        t = self._i18n.t
        dlg = MessageBox(
            t("confirm_disconnect_title"),
            t("confirm_disconnect_msg", device=serial),
            self,
        )
        dlg.yesButton.setText(t("btn_disconnect"))
        dlg.cancelButton.setText(t("btn_cancel"))
        if dlg.exec():
            self._run_disconnect([serial], is_all=False)

    def _confirm_disconnect_all(self) -> None:
        wireless_serials = [d.serial for d in self._devices if d.is_wireless]
        if not wireless_serials:
            return
        t = self._i18n.t
        dlg = MessageBox(
            t("confirm_disconnect_title"),
            t("confirm_disconnect_all_msg", count=len(wireless_serials)),
            self,
        )
        dlg.yesButton.setText(t("btn_disconnect_all"))
        dlg.cancelButton.setText(t("btn_cancel"))
        if dlg.exec():
            self._run_disconnect(wireless_serials, is_all=True)

    def _run_disconnect(self, serials: list[str], is_all: bool) -> None:
        if self._disconnect_worker is not None and self._disconnect_worker.isRunning():
            return
        worker = WirelessDisconnectWorker(self._paths.locate_adb(), serials, self)
        worker.finished_result.connect(lambda ok, items, err: self._on_disconnect_finished(ok, items, err, is_all))
        worker.finished.connect(worker.deleteLater)
        self._disconnect_worker = worker
        worker.start()

    def _on_disconnect_finished(self, _ok: bool, items: list[str], err: str, is_all: bool) -> None:
        self._disconnect_worker = None
        t = self._i18n.t
        if is_all:
            self._log(t("log_wireless_disconnected_all"))
            self._toast_info(t("log_wireless_disconnected_all").replace("[INFO] ", ""))
        else:
            for serial in items:
                self._log(t("log_wireless_disconnected", device=serial))
            if items:
                self._toast_info(t("log_wireless_disconnected", device=items[0]).replace("[INFO] ", ""))
        if err:
            self._log(f"[ERROR] {err}")
        QTimer.singleShot(450, self._trigger_device_scan)

    def _delete_wireless_history(self, address: str) -> None:
        self._config_manager.remove_wireless_record(self._config, address)
        self._config_manager.save(self._config)
        self._wireless_page.set_devices_and_history(
            self._devices, self._config.wireless_history, last_ip=self._config.last_ip
        )

    # -------------------------------------------------------- Scrcpy Lifecycle
    def _start_mirroring(self) -> None:
        t = self._i18n.t
        if self._stopping_mirroring:
            return
        if self._scrcpy_worker is not None and self._scrcpy_worker.isRunning():
            return

        dev = self._home_page.current_device()
        if dev is None:
            self._log(t("log_no_valid_device"))
            self._toast_warning(t("toast_no_device"))
            return

        scrcpy_exe = self._paths.locate_scrcpy()
        if not scrcpy_exe.is_file():
            self._log(t("log_scrcpy_not_found", path=str(scrcpy_exe)))
            self._toast_error(t("toast_scrcpy_missing"))
            return

        self._config.user_has_custom_settings = True
        self._config_manager.save(self._config)

        if self._config.altsnap_enabled and self._altsnap.is_available():
            self._altsnap.ensure_running()

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            screen_width = int(round(screen.geometry().width() * screen.devicePixelRatio()))
        else:
            screen_width = 1920

        if self._config.remember_window_geometry:
            restore_rect = clamp_mirror_rect_to_monitors(
                self._config.mirror_window_x,
                self._config.mirror_window_y,
                self._config.mirror_window_width,
                self._config.mirror_window_height,
                borderless=self._config.borderless,
            )
        else:
            restore_rect = (None, None, None, None)
        command = build_scrcpy_command(
            scrcpy_exe,
            dev.serial,
            self._config,
            screen_width=screen_width,
            restore_rect=restore_rect,
        )
        env_overrides = tuple(sorted(build_scrcpy_env_overrides(self._config).items()))
        codec_cli = codec_to_cli(self._config.codec)
        codec_short = codec_cli.upper()
        max_size = extract_resolution_max_size(self._config.resolution)
        res_detail = f"{self._config.resolution} (-m {max_size})" if max_size is not None else "Native (无 -m)"
        pacing_detail = " · 防抖缓冲 40ms + VSync" if self._config.smooth_video_pacing else ""
        profile_summary = f"{self._config.resolution} · {self._config.fps} · {codec_short} · {self._config.bitrate}M"
        params_log_line = (
            f"{res_detail} · {self._config.fps} · {codec_short} · {self._config.bitrate}M{pacing_detail}"
        )
        display_name = dev.display_name(t("device_wireless_suffix"))

        spec = LaunchSpec(
            scrcpy_exe=scrcpy_exe,
            device_serial=dev.serial,
            device_display_name=display_name,
            command=command,
            cwd=scrcpy_exe.parent,
            profile_summary=profile_summary,
            adb_exe=self._paths.locate_adb(),
            codec_cli=codec_cli,
            env_overrides=env_overrides,
            retry_log_message=t("log_handshake_auto_retry"),
        )

        self._log("=" * 52)
        self._log(f"[Device] {display_name}")
        self._log(f"[Params] {params_log_line}")
        if env_overrides:
            env_str = " ".join(f"{k}={v}" for k, v in env_overrides)
            self._log(f"[Env] {env_str}")
        self._log(f"[Command] {' '.join(command)}")
        self._log("=" * 52)

        self._pending_texture_event = None
        session_borderless = bool(self._config.borderless)
        self._session_codec_cli = codec_cli
        dev_screen_size = dev.screen_size
        worker = ScrcpyWorker(spec, self)
        worker.started_ok.connect(
            lambda pid, w=worker, bl=session_borderless, ds=dev_screen_size: (
                self._on_scrcpy_started(spec, pid, bl, ds) if w is self._scrcpy_worker else None
            )
        )
        worker.launch_failed.connect(
            lambda err, w=worker: self._on_scrcpy_launch_failed(err) if w is self._scrcpy_worker else None
        )
        worker.log_line.connect(self._log)
        worker.fps_updated.connect(self._on_scrcpy_fps_updated)
        worker.texture_size_changed.connect(self._on_scrcpy_texture_size_changed)
        worker.orientation_changed.connect(self._on_scrcpy_orientation_changed)
        worker.process_exited.connect(
            lambda rc, stopped, kind, w=worker: (
                self._on_scrcpy_exited(rc, stopped, kind) if w is self._scrcpy_worker else None
            )
        )
        worker.finished.connect(worker.deleteLater)
        self._scrcpy_worker = worker
        worker.start()

    def _stop_mirroring(self) -> None:
        if self._stopping_mirroring:
            return
        self._stopping_mirroring = True
        try:
            self._capture_mirror_geometry_to_config(save=True)
            self._window_rounder.detach()
            if self._scrcpy_worker is not None and self._scrcpy_worker.isRunning():
                self._log(self._i18n.t("log_scrcpy_stopping"))
                self._scrcpy_worker.stop_session()
        finally:
            self._stopping_mirroring = False

    def _on_scrcpy_started(
        self,
        spec: LaunchSpec,
        pid: int,
        borderless: bool,
        device_screen_size: tuple[int, int] | None = None,
    ) -> None:
        t = self._i18n.t
        self._log(t("log_scrcpy_launched"))
        self._session_borderless = bool(borderless)
        if self._session_borderless:
            self._window_rounder.attach(
                pid=pid,
                borderless=True,
                enabled=self._config.rounded_corners,
                radius=self._config.corner_radius,
                mode=self._config.corner_style,
                smooth_bezel=self._config.smooth_bezel,
                window_glow=self._config.window_glow,
                device_screen_size=device_screen_size,
            )
            if self._pending_texture_event is not None:
                tw, th, is_hw = self._pending_texture_event
                self._window_rounder.set_true_aspect_ratio(tw, th, is_hw_padded=is_hw)
        else:
            # Bordered mode: 100% pure native Windows scrcpy window (zero SetWindowRgn/overlays),
            # with read-only client-area geometry tracking so last position & size are still remembered.
            self._window_rounder.track_geometry_only(pid)
        self._home_page.set_mirroring_state(True, print_fps_enabled=self._config.print_fps)
        self._monitor_page.set_session_state(
            running=True,
            device_name=spec.device_display_name,
            profile_summary=spec.profile_summary,
            print_fps_enabled=self._config.print_fps,
        )

        if self._config.show_log_on_start:
            self.switch_page("monitor")
        else:
            self._log(t("log_scrcpy_pure_mode"))
            self._hidden_for_pure_mode = True
            self.hide()

    def _on_scrcpy_launch_failed(self, err: str) -> None:
        self._scrcpy_worker = None
        self._session_borderless = False
        self._pending_texture_event = None
        self._window_rounder.detach()
        msg = self._i18n.t("log_launch_failed", e=err)
        self._log(msg)
        self._toast_error(msg)
        self._home_page.set_mirroring_state(False)
        self._monitor_page.set_session_state(running=False, print_fps_enabled=self._config.print_fps)

    def _on_scrcpy_fps_updated(self, fps: float) -> None:
        self._monitor_page.update_fps(fps)
        self._home_page.set_mirroring_state(True, live_fps=fps)

    def _on_scrcpy_texture_size_changed(self, tex_w: int, tex_h: int, is_hw_padded: bool) -> None:
        self._pending_texture_event = (tex_w, tex_h, is_hw_padded)
        if self._session_borderless:
            self._window_rounder.set_true_aspect_ratio(tex_w, tex_h, is_hw_padded=is_hw_padded)

    def _on_scrcpy_orientation_changed(self) -> None:
        if self._session_borderless:
            self._window_rounder.notify_orientation_changed()

    def _on_scrcpy_exited(
        self,
        return_code: int,
        was_user_stopped: bool,
        error_kind: str = "",
    ) -> None:
        self._capture_mirror_geometry_to_config(save=True)
        self._scrcpy_worker = None
        self._session_borderless = False
        self._pending_texture_event = None
        self._window_rounder.detach()
        if self._shutting_down:
            return

        t = self._i18n.t
        self._home_page.set_mirroring_state(False)
        self._monitor_page.set_session_state(running=False, print_fps_enabled=self._config.print_fps)

        if return_code == 0 or was_user_stopped:
            self._log(t("log_scrcpy_exited_ok"))
        else:
            self._log(t("log_scrcpy_exited_err", code=return_code))
            if return_code == 2:
                self._log(t("diag_code_2"))
            elif return_code == 1:
                if error_kind == "handshake":
                    self._log(t("diag_code_1_handshake"))
                elif self._session_codec_cli == "h264":
                    self._log(t("diag_code_1_h264"))
                else:
                    self._log(t("diag_code_1"))

        if self._config.auto_exit_on_close and not was_user_stopped:
            self.close()
            return

        if self._hidden_for_pure_mode:
            self._hidden_for_pure_mode = False
            self.showNormal()
            self.raise_()
            self.activateWindow()

        if return_code != 0 and not was_user_stopped:
            self.switch_page("monitor")
            self._toast_warning(t("toast_mirror_ended_err", code=return_code), duration=5000)

        QTimer.singleShot(500, self._trigger_device_scan)

    # --------------------------------------------------------- Dialogs & Logs
    def _open_tutorial_dialog(self) -> None:
        dlg = TutorialDialog(self._i18n, self, window_material=self._config.window_material)
        dlg.exec()
        if dlg.dont_show_again and self._config.show_tutorial:
            self._config.show_tutorial = False
            self._config_manager.save(self._config)

    def _log(self, message: str) -> None:
        self._monitor_page.append_log(message)

    def _toast_info(self, text: str, title: str = "", duration: int = 2600) -> None:
        InfoBar.info(
            title=title or self._i18n.t("app_title"),
            content=text,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=duration,
            parent=self,
        )

    def _toast_success(self, text: str, title: str = "", duration: int = 3000) -> None:
        InfoBar.success(
            title=title or self._i18n.t("app_title"),
            content=text,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=duration,
            parent=self,
        )

    def _toast_warning(self, text: str, title: str = "", duration: int = 4000) -> None:
        use_vertical = len(text) > 32
        bar = InfoBar.warning(
            title=title or self._i18n.t("app_title"),
            content=text,
            orient=Qt.Vertical if use_vertical else Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP if use_vertical else InfoBarPosition.TOP_RIGHT,
            duration=duration,
            parent=self,
        )
        if use_vertical and bar is not None:
            bar.setMaximumWidth(min(540, max(340, self.width() - 48)))

    def _toast_error(self, text: str, title: str = "", duration: int = 5000) -> None:
        InfoBar.error(
            title=title or self._i18n.t("app_title"),
            content=text,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=duration,
            parent=self,
        )

    # -------------------------------------------------------- Unified Cleanup
    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Terminate all workers, overlays, and child processes cleanly on exit."""
        self._shutting_down = True
        self._debounce_timer.stop()
        self._geo_save_timer.stop()
        self._persist_remembered_geometries()

        if self._monitor_worker is not None:
            self._monitor_worker.stop()
            self._monitor_worker = None

        self._window_rounder.detach()
        if self._scrcpy_worker is not None:
            self._scrcpy_worker.stop_session()
            self._scrcpy_worker = None

        for attr in ("_scan_worker", "_engine_worker", "_wizard_worker", "_connect_worker", "_disconnect_worker"):
            worker = getattr(self, attr, None)
            if worker is not None and worker.isRunning():
                worker.quit()
                worker.wait(1500)
            setattr(self, attr, None)

        self._altsnap.stop()
        self._config_manager.save(self._config)
        super().closeEvent(event)
