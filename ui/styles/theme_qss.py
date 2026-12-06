"""Bento Control Center frosted-glass QSS theme system (Light & Dark, Acrylic/Mica/Solid)."""

from __future__ import annotations

from dataclasses import dataclass

from qfluentwidgets import isDarkTheme

FONT_SANS = '"Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI", "PingFang SC", sans-serif'
FONT_DISPLAY = '"Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI", sans-serif'
FONT_MONO = '"Cascadia Mono", "Consolas", "JetBrains Mono", monospace'


@dataclass(frozen=True)
class ThemePalette:
    """Semantic design tokens for frosted glass & solid fallback surfaces."""

    is_dark: bool
    accent: str
    accent_hover: str
    accent_pressed: str
    solid_canvas_bg: str
    header_bg: str
    header_border: str
    footer_bg: str
    footer_border: str
    nav_track_bg: str
    nav_track_border: str
    nav_active_bg: str
    nav_active_border: str
    nav_active_text: str
    card_bg_frosted: str
    card_bg_solid: str
    card_border: str
    well_bg: str
    well_border: str
    divider: str
    text_primary: str
    text_secondary: str
    text_tertiary: str
    chip_bg: str
    chip_hover: str
    chip_border: str
    chip_text: str
    chip_checked_bg: str
    chip_checked_border: str
    chip_checked_text: str
    banner_info_bg: str
    banner_info_border: str
    banner_info_text: str
    banner_warn_bg: str
    banner_warn_border: str
    banner_warn_text: str
    banner_ok_bg: str
    banner_ok_border: str
    banner_ok_text: str
    danger: str
    danger_hover: str
    emerald: str
    amber: str
    console_bg: str
    console_border: str
    console_text: str
    log_info: str
    log_warn: str
    log_error: str
    log_success: str
    log_adb: str
    log_scrcpy: str
    log_muted: str


LIGHT_PALETTE = ThemePalette(
    is_dark=False,
    accent="#007AFF",
    accent_hover="#0066D6",
    accent_pressed="#0055B3",
    solid_canvas_bg="#F2F4F8",
    header_bg="rgba(255, 255, 255, 0.28)",
    header_border="rgba(15, 23, 42, 0.08)",
    footer_bg="rgba(255, 255, 255, 0.36)",
    footer_border="rgba(15, 23, 42, 0.08)",
    nav_track_bg="rgba(15, 23, 42, 0.06)",
    nav_track_border="rgba(15, 23, 42, 0.05)",
    nav_active_bg="rgba(255, 255, 255, 0.94)",
    nav_active_border="rgba(15, 23, 42, 0.08)",
    nav_active_text="#0F172A",
    card_bg_frosted="rgba(255, 255, 255, 0.62)",
    card_bg_solid="#FFFFFF",
    card_border="rgba(15, 23, 42, 0.08)",
    well_bg="rgba(255, 255, 255, 0.52)",
    well_border="rgba(15, 23, 42, 0.06)",
    divider="rgba(15, 23, 42, 0.06)",
    text_primary="#0F172A",
    text_secondary="#475569",
    text_tertiary="#7C8798",
    chip_bg="rgba(15, 23, 42, 0.045)",
    chip_hover="rgba(15, 23, 42, 0.085)",
    chip_border="rgba(15, 23, 42, 0.065)",
    chip_text="#334155",
    chip_checked_bg="rgba(0, 122, 255, 0.12)",
    chip_checked_border="rgba(0, 122, 255, 0.50)",
    chip_checked_text="#0060CC",
    banner_info_bg="rgba(0, 122, 255, 0.08)",
    banner_info_border="rgba(0, 122, 255, 0.22)",
    banner_info_text="#075985",
    banner_warn_bg="rgba(245, 158, 11, 0.11)",
    banner_warn_border="rgba(245, 158, 11, 0.30)",
    banner_warn_text="#92400E",
    banner_ok_bg="rgba(16, 185, 129, 0.10)",
    banner_ok_border="rgba(16, 185, 129, 0.28)",
    banner_ok_text="#065F46",
    danger="#E53935",
    danger_hover="#C62828",
    emerald="#10B981",
    amber="#F59E0B",
    console_bg="rgba(248, 250, 252, 0.80)",
    console_border="rgba(15, 23, 42, 0.08)",
    console_text="#1E293B",
    log_info="#0284C7",
    log_warn="#B45309",
    log_error="#DC2626",
    log_success="#059669",
    log_adb="#4F46E5",
    log_scrcpy="#334155",
    log_muted="#64748B",
)

DARK_PALETTE = ThemePalette(
    is_dark=True,
    accent="#0A84FF",
    accent_hover="#2D96FF",
    accent_pressed="#006DE0",
    solid_canvas_bg="#14161C",
    header_bg="rgba(255, 255, 255, 0.03)",
    header_border="rgba(255, 255, 255, 0.10)",
    footer_bg="rgba(255, 255, 255, 0.04)",
    footer_border="rgba(255, 255, 255, 0.10)",
    nav_track_bg="rgba(0, 0, 0, 0.24)",
    nav_track_border="rgba(255, 255, 255, 0.09)",
    nav_active_bg="rgba(255, 255, 255, 0.15)",
    nav_active_border="rgba(255, 255, 255, 0.16)",
    nav_active_text="#FFFFFF",
    card_bg_frosted="rgba(24, 28, 40, 0.52)",
    card_bg_solid="#1E2028",
    card_border="rgba(255, 255, 255, 0.11)",
    well_bg="rgba(0, 0, 0, 0.20)",
    well_border="rgba(255, 255, 255, 0.08)",
    divider="rgba(255, 255, 255, 0.055)",
    text_primary="#F5F7FA",
    text_secondary="#A1AAB8",
    text_tertiary="#737C8C",
    chip_bg="rgba(255, 255, 255, 0.055)",
    chip_hover="rgba(255, 255, 255, 0.095)",
    chip_border="rgba(255, 255, 255, 0.085)",
    chip_text="#D6DCE5",
    chip_checked_bg="rgba(10, 132, 255, 0.22)",
    chip_checked_border="rgba(10, 132, 255, 0.62)",
    chip_checked_text="#79BCFF",
    banner_info_bg="rgba(56, 189, 248, 0.11)",
    banner_info_border="rgba(56, 189, 248, 0.26)",
    banner_info_text="#7DD3FC",
    banner_warn_bg="rgba(245, 158, 11, 0.13)",
    banner_warn_border="rgba(245, 158, 11, 0.30)",
    banner_warn_text="#FCD34D",
    banner_ok_bg="rgba(16, 185, 129, 0.13)",
    banner_ok_border="rgba(16, 185, 129, 0.30)",
    banner_ok_text="#6EE7B7",
    danger="#FF453A",
    danger_hover="#FF2A1E",
    emerald="#34D399",
    amber="#FBBF24",
    console_bg="rgba(10, 12, 17, 0.72)",
    console_border="rgba(255, 255, 255, 0.085)",
    console_text="#E2E8F0",
    log_info="#67B7FF",
    log_warn="#FBBF24",
    log_error="#FB7185",
    log_success="#34D399",
    log_adb="#A5B4FC",
    log_scrcpy="#CBD5E1",
    log_muted="#94A3B8",
)


def current_palette(dark: bool | None = None) -> ThemePalette:
    """Return the active semantic ThemePalette."""
    use_dark = isDarkTheme() if dark is None else dark
    return DARK_PALETTE if use_dark else LIGHT_PALETTE


def build_app_qss(
    dark: bool | None = None,
    frosted: bool = True,
    material: str = "acrylic",
) -> str:
    """Generate complete Bento frosted-glass QSS for header, cards, pills, buttons, and dock.

    MainRoot is ALWAYS transparent so MainWindow.paintEvent serves as the SINGLE authoritative
    backdrop painter (both frosted translucent glazes and opaque alpha=255 solid mode).
    """
    p = current_palette(dark)
    canvas_bg = "transparent"
    card_bg = p.card_bg_frosted if frosted else p.card_bg_solid
    header_bg = p.header_bg if frosted else p.card_bg_solid
    footer_bg = p.footer_bg if frosted else p.card_bg_solid

    return f"""
    /* Global zero dotted focus rectangle on interactive buttons */
    QPushButton,
    QToolButton,
    QCheckBox {{
        outline: none;
    }}
    QPushButton:focus,
    QToolButton:focus {{
        outline: none;
    }}

    /* Root transparent / frosted glaze / solid canvas */
    QWidget#MainRoot {{
        background-color: {canvas_bg};
        font-family: {FONT_SANS};
    }}

    QWidget#PageRoot,
    QWidget#ScrollContent {{
        background-color: transparent;
        font-family: {FONT_SANS};
    }}

    QScrollArea#PageScrollArea,
    QScrollArea#PageScrollArea > QWidget,
    QScrollArea#PageScrollArea > QWidget > QWidget {{
        background-color: transparent;
        border: none;
    }}

    /* Integrated frosted top header bar */
    QWidget#TopHeaderBar {{
        background-color: {header_bg};
        border-bottom: 1px solid {p.header_border};
    }}

    QLabel#HeaderAppName {{
        font-family: {FONT_DISPLAY};
        font-size: 13.5px;
        font-weight: 700;
        color: {p.text_primary};
        background: transparent;
    }}

    /* Apple segmented capsule navigation bar */
    QFrame#NavCapsuleTrack {{
        background-color: {p.nav_track_bg};
        border: 1px solid {p.nav_track_border};
        border-radius: 10px;
    }}

    QPushButton[navCapsule="true"] {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 7px;
        color: {p.text_secondary};
        font-family: {FONT_SANS};
        font-size: 12.5px;
        font-weight: 600;
        padding: 4px 14px;
        outline: none;
    }}
    QPushButton[navCapsule="true"]:hover {{
        color: {p.text_primary};
    }}
    QPushButton[navCapsule="true"]:checked {{
        background-color: {p.nav_active_bg};
        border: 1px solid {p.nav_active_border};
        color: {p.nav_active_text};
    }}

    /* Bento glass cards */
    QFrame#AppleCard,
    QFrame#DeviceCapsuleBar {{
        background-color: {card_bg};
        border: 1px solid {p.card_border};
        border-radius: 12px;
    }}

    /* Inner wells, metric tiles, device rows */
    QFrame#InnerWell,
    QFrame#MetricTile,
    QFrame#DeviceRow {{
        background-color: {p.well_bg};
        border: 1px solid {p.well_border};
        border-radius: 9px;
    }}

    /* Hairline divider */
    QFrame#HairlineDivider {{
        background-color: {p.divider};
        border: none;
        min-height: 1px;
        max-height: 1px;
    }}

    /* Typography hierarchy */
    QLabel#PageTitle {{
        font-family: {FONT_DISPLAY};
        font-size: 18px;
        font-weight: 700;
        color: {p.text_primary};
        background: transparent;
    }}

    QLabel#PageSubtitle {{
        font-family: {FONT_SANS};
        font-size: 12px;
        color: {p.text_secondary};
        background: transparent;
    }}

    QLabel#CardTitle {{
        font-family: {FONT_DISPLAY};
        font-size: 13.5px;
        font-weight: 600;
        color: {p.text_primary};
        background: transparent;
    }}

    QLabel#RowTitle {{
        font-family: {FONT_SANS};
        font-size: 12.5px;
        font-weight: 600;
        color: {p.text_primary};
        background: transparent;
    }}

    QLabel#RowDesc {{
        font-family: {FONT_SANS};
        font-size: 11.5px;
        color: {p.text_secondary};
        background: transparent;
    }}

    QLabel#MutedCaption {{
        font-family: {FONT_SANS};
        font-size: 11px;
        color: {p.text_tertiary};
        background: transparent;
    }}

    QLabel#MetricValue {{
        font-family: {FONT_DISPLAY};
        font-size: 17px;
        font-weight: 700;
        color: {p.text_primary};
        background: transparent;
    }}

    QLabel#AccentValue {{
        font-family: {FONT_DISPLAY};
        font-size: 13px;
        font-weight: 700;
        color: {p.accent};
        background: transparent;
    }}

    QLabel#MonoPath {{
        font-family: {FONT_MONO};
        font-size: 11.5px;
        color: {p.text_secondary};
        background: transparent;
    }}

    /* Frosted bottom dock */
    QFrame#StickyActionBar {{
        background-color: {footer_bg};
        border-top: 1px solid {p.footer_border};
    }}

    /* Status capsules */
    QFrame#StatusPill[tone="neutral"] {{
        background-color: {p.chip_bg};
        border: 1px solid {p.chip_border};
        border-radius: 9px;
    }}
    QFrame#StatusPill[tone="neutral"] QLabel {{
        color: {p.text_secondary};
        font-size: 11.5px;
        font-weight: 600;
        background: transparent;
    }}

    QFrame#StatusPill[tone="blue"] {{
        background-color: {p.chip_checked_bg};
        border: 1px solid {p.chip_checked_border};
        border-radius: 9px;
    }}
    QFrame#StatusPill[tone="blue"] QLabel {{
        color: {p.chip_checked_text};
        font-size: 11.5px;
        font-weight: 600;
        background: transparent;
    }}

    QFrame#StatusPill[tone="emerald"] {{
        background-color: {p.banner_ok_bg};
        border: 1px solid {p.banner_ok_border};
        border-radius: 9px;
    }}
    QFrame#StatusPill[tone="emerald"] QLabel {{
        color: {p.banner_ok_text};
        font-size: 11.5px;
        font-weight: 600;
        background: transparent;
    }}

    QFrame#StatusPill[tone="amber"] {{
        background-color: {p.banner_warn_bg};
        border: 1px solid {p.banner_warn_border};
        border-radius: 9px;
    }}
    QFrame#StatusPill[tone="amber"] QLabel {{
        color: {p.banner_warn_text};
        font-size: 11.5px;
        font-weight: 600;
        background: transparent;
    }}

    QFrame#StatusPill[tone="rose"] {{
        background-color: rgba(255, 69, 58, 0.14);
        border: 1px solid rgba(255, 69, 58, 0.34);
        border-radius: 9px;
    }}
    QFrame#StatusPill[tone="rose"] QLabel {{
        color: {p.danger};
        font-size: 11.5px;
        font-weight: 600;
        background: transparent;
    }}

    /* Inline contextual banners */
    QFrame#InlineBanner[variant="info"] {{
        background-color: {p.banner_info_bg};
        border: 1px solid {p.banner_info_border};
        border-radius: 8px;
    }}
    QFrame#InlineBanner[variant="info"] QLabel {{
        color: {p.banner_info_text};
        font-size: 11.5px;
        background: transparent;
    }}

    QFrame#InlineBanner[variant="warning"] {{
        background-color: {p.banner_warn_bg};
        border: 1px solid {p.banner_warn_border};
        border-radius: 8px;
    }}
    QFrame#InlineBanner[variant="warning"] QLabel {{
        color: {p.banner_warn_text};
        font-size: 11.5px;
        background: transparent;
    }}

    QFrame#InlineBanner[variant="success"] {{
        background-color: {p.banner_ok_bg};
        border: 1px solid {p.banner_ok_border};
        border-radius: 8px;
    }}
    QFrame#InlineBanner[variant="success"] QLabel {{
        color: {p.banner_ok_text};
        font-size: 11.5px;
        background: transparent;
    }}

    /* Selectable pill chips */
    QPushButton[chipStyle="pill"] {{
        background-color: {p.chip_bg};
        border: 1px solid {p.chip_border};
        border-radius: 7px;
        color: {p.chip_text};
        font-family: {FONT_SANS};
        font-size: 12px;
        font-weight: 600;
        padding: 4px 10px;
        outline: none;
    }}
    QPushButton[chipStyle="pill"]:hover {{
        background-color: {p.chip_hover};
    }}
    QPushButton[chipStyle="pill"]:checked {{
        background-color: {p.chip_checked_bg};
        border: 1px solid {p.chip_checked_border};
        color: {p.chip_checked_text};
    }}

    /* Rich selectable codec cards */
    QPushButton[chipStyle="card"] {{
        background-color: {p.chip_bg};
        border: 1px solid {p.chip_border};
        border-radius: 8px;
        color: {p.text_primary};
        font-family: {FONT_SANS};
        font-size: 12px;
        font-weight: 600;
        padding: 5px 8px;
        text-align: center;
        outline: none;
    }}
    QPushButton[chipStyle="card"]:hover {{
        background-color: {p.chip_hover};
    }}
    QPushButton[chipStyle="card"]:checked {{
        background-color: {p.chip_checked_bg};
        border: 1.5px solid {p.chip_checked_border};
        color: {p.chip_checked_text};
    }}

    /* High-contrast Apple Blue Primary Button (ALWAYS pure white text!) */
    QPushButton#ApplePrimaryButton {{
        background-color: {p.accent};
        border: 1px solid {p.accent};
        border-radius: 8px;
        color: #FFFFFF;
        font-family: {FONT_SANS};
        font-size: 13px;
        font-weight: 600;
        padding: 6px 16px;
    }}
    QPushButton#ApplePrimaryButton:hover {{
        background-color: {p.accent_hover};
        border-color: {p.accent_hover};
    }}
    QPushButton#ApplePrimaryButton:pressed {{
        background-color: {p.accent_pressed};
        border-color: {p.accent_pressed};
    }}
    QPushButton#ApplePrimaryButton:disabled {{
        background-color: {p.chip_bg};
        border-color: {p.chip_border};
        color: {p.text_tertiary};
    }}

    /* Danger / Stop Button (soft Apple red + pure white text!) */
    QPushButton#DangerButton {{
        background-color: {p.danger};
        border: 1px solid {p.danger};
        border-radius: 8px;
        color: #FFFFFF;
        font-family: {FONT_SANS};
        font-size: 13px;
        font-weight: 600;
        padding: 6px 16px;
    }}
    QPushButton#DangerButton:hover {{
        background-color: {p.danger_hover};
        border-color: {p.danger_hover};
    }}
    QPushButton#DangerButton:disabled {{
        background-color: {p.chip_bg};
        border-color: {p.chip_border};
        color: {p.text_tertiary};
    }}

    /* Subtle glass icon/secondary buttons */
    QPushButton#GlassActionBtn {{
        background-color: {p.chip_bg};
        border: 1px solid {p.chip_border};
        border-radius: 7px;
        color: {p.text_primary};
        font-family: {FONT_SANS};
        font-size: 12px;
        font-weight: 600;
        padding: 4px 10px;
    }}
    QPushButton#GlassActionBtn:hover {{
        background-color: {p.chip_hover};
    }}
    QPushButton#GlassActionBtn:disabled {{
        color: {p.text_tertiary};
    }}

    /* Compact inline micro reset button (e.g. next to Remember Window Geometry switch) */
    PushButton#MicroResetBtn,
    QPushButton#MicroResetBtn {{
        background-color: {p.chip_bg};
        border: 1px solid {p.chip_border};
        border-radius: 6px;
        color: {p.text_secondary};
        font-family: {FONT_SANS};
        font-size: 11px;
        font-weight: 600;
        padding: 0px 6px;
        min-height: 20px;
        min-width: 0px;
        outline: none;
    }}
    PushButton#MicroResetBtn:hover,
    QPushButton#MicroResetBtn:hover {{
        background-color: {p.chip_hover};
        color: {p.text_primary};
    }}
    PushButton#MicroResetBtn:disabled,
    QPushButton#MicroResetBtn:disabled {{
        background-color: transparent;
        border-color: {p.divider};
        color: {p.text_tertiary};
    }}

    /* Monospace frosted log console */
    QPlainTextEdit#LogConsole {{
        background-color: {p.console_bg};
        border: 1px solid {p.console_border};
        border-radius: 10px;
        color: {p.console_text};
        font-family: {FONT_MONO};
        font-size: 12px;
        padding: 10px 6px 10px 10px;
        selection-background-color: {p.accent};
        selection-color: #FFFFFF;
    }}

    /* Modern minimal 6px pill scrollbars across LogConsole and all scroll areas */
    QAbstractScrollArea::corner {{
        background: transparent;
        border: none;
    }}
    QScrollBar:vertical {{
        background: transparent;
        border: none;
        width: 8px;
        margin: 4px 1px 4px 1px;
    }}
    QScrollBar::handle:vertical {{
        background: {"rgba(255, 255, 255, 0.18)" if p.is_dark else "rgba(15, 23, 42, 0.18)"};
        border: none;
        border-radius: 3px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {"rgba(255, 255, 255, 0.34)" if p.is_dark else "rgba(15, 23, 42, 0.34)"};
    }}
    QScrollBar::handle:vertical:pressed {{
        background: {"rgba(255, 255, 255, 0.46)" if p.is_dark else "rgba(15, 23, 42, 0.46)"};
    }}
    QScrollBar::add-line:vertical,
    QScrollBar::sub-line:vertical {{
        height: 0px;
        width: 0px;
        background: transparent;
        border: none;
    }}
    QScrollBar::up-arrow:vertical,
    QScrollBar::down-arrow:vertical,
    QScrollBar::add-page:vertical,
    QScrollBar::sub-page:vertical {{
        background: transparent;
        border: none;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        border: none;
        height: 8px;
        margin: 1px 4px 1px 4px;
    }}
    QScrollBar::handle:horizontal {{
        background: {"rgba(255, 255, 255, 0.18)" if p.is_dark else "rgba(15, 23, 42, 0.18)"};
        border: none;
        border-radius: 3px;
        min-width: 28px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {"rgba(255, 255, 255, 0.34)" if p.is_dark else "rgba(15, 23, 42, 0.34)"};
    }}
    QScrollBar::handle:horizontal:pressed {{
        background: {"rgba(255, 255, 255, 0.46)" if p.is_dark else "rgba(15, 23, 42, 0.46)"};
    }}
    QScrollBar::add-line:horizontal,
    QScrollBar::sub-line:horizontal {{
        width: 0px;
        height: 0px;
        background: transparent;
        border: none;
    }}
    QScrollBar::left-arrow:horizontal,
    QScrollBar::right-arrow:horizontal,
    QScrollBar::add-page:horizontal,
    QScrollBar::sub-page:horizontal {{
        background: transparent;
        border: none;
    }}
    """
