"""Apple minimalist card aesthetic × Windows 11 Fluent QSS theme system.

Designed to look equally refined in Light and Dark themes AND on non-Mica
environments (such as Windows 10) via layered surface tones and 1px hairline borders.
"""

from __future__ import annotations

from dataclasses import dataclass

from qfluentwidgets import isDarkTheme

FONT_SANS = '"Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI", "PingFang SC", sans-serif'
FONT_DISPLAY = '"Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI", sans-serif'
FONT_MONO = '"Cascadia Mono", "Consolas", "JetBrains Mono", monospace'


@dataclass(frozen=True)
class ThemePalette:
    """Semantic color tokens for one theme polarity."""

    is_dark: bool
    accent: str
    accent_hover: str
    canvas_bg: str
    card_bg: str
    card_border: str
    well_bg: str
    well_border: str
    divider: str
    footer_bg: str
    footer_border: str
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
    canvas_bg="#F3F4F6",
    card_bg="#FFFFFF",
    card_border="rgba(15, 23, 42, 0.08)",
    well_bg="#F8FAFC",
    well_border="rgba(15, 23, 42, 0.065)",
    divider="rgba(15, 23, 42, 0.065)",
    footer_bg="#FFFFFF",
    footer_border="rgba(15, 23, 42, 0.09)",
    text_primary="#111827",
    text_secondary="#525E70",
    text_tertiary="#8A94A6",
    chip_bg="#F1F5F9",
    chip_hover="#E2E8F0",
    chip_border="rgba(15, 23, 42, 0.06)",
    chip_text="#334155",
    chip_checked_bg="rgba(0, 122, 255, 0.11)",
    chip_checked_border="rgba(0, 122, 255, 0.45)",
    chip_checked_text="#0062CC",
    banner_info_bg="rgba(0, 122, 255, 0.07)",
    banner_info_border="rgba(0, 122, 255, 0.22)",
    banner_info_text="#075985",
    banner_warn_bg="rgba(245, 158, 11, 0.10)",
    banner_warn_border="rgba(245, 158, 11, 0.30)",
    banner_warn_text="#92400E",
    banner_ok_bg="rgba(16, 185, 129, 0.09)",
    banner_ok_border="rgba(16, 185, 129, 0.28)",
    banner_ok_text="#065F46",
    danger="#DC2626",
    danger_hover="#B91C1C",
    emerald="#10B981",
    amber="#F59E0B",
    console_bg="#F8FAFC",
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
    accent_hover="#3898FF",
    canvas_bg="#141519",
    card_bg="#1D1F25",
    card_border="rgba(255, 255, 255, 0.08)",
    well_bg="#16181D",
    well_border="rgba(255, 255, 255, 0.065)",
    divider="rgba(255, 255, 255, 0.07)",
    footer_bg="#191B21",
    footer_border="rgba(255, 255, 255, 0.085)",
    text_primary="#F3F4F6",
    text_secondary="#9CA3AF",
    text_tertiary="#6B7280",
    chip_bg="#252830",
    chip_hover="#2E323C",
    chip_border="rgba(255, 255, 255, 0.075)",
    chip_text="#D1D5DB",
    chip_checked_bg="rgba(10, 132, 255, 0.20)",
    chip_checked_border="rgba(10, 132, 255, 0.55)",
    chip_checked_text="#60A5FA",
    banner_info_bg="rgba(56, 189, 248, 0.10)",
    banner_info_border="rgba(56, 189, 248, 0.26)",
    banner_info_text="#7DD3FC",
    banner_warn_bg="rgba(245, 158, 11, 0.12)",
    banner_warn_border="rgba(245, 158, 11, 0.30)",
    banner_warn_text="#FCD34D",
    banner_ok_bg="rgba(16, 185, 129, 0.12)",
    banner_ok_border="rgba(16, 185, 129, 0.30)",
    banner_ok_text="#6EE7B7",
    danger="#EF4444",
    danger_hover="#DC2626",
    emerald="#34D399",
    amber="#FBBF24",
    console_bg="#0D0F14",
    console_border="rgba(255, 255, 255, 0.08)",
    console_text="#E2E8F0",
    log_info="#38BDF8",
    log_warn="#FBBF24",
    log_error="#F87171",
    log_success="#34D399",
    log_adb="#A5B4FC",
    log_scrcpy="#CBD5E1",
    log_muted="#94A3B8",
)


def current_palette(dark: bool | None = None) -> ThemePalette:
    """Return the active ThemePalette."""
    use_dark = isDarkTheme() if dark is None else dark
    return DARK_PALETTE if use_dark else LIGHT_PALETTE


def build_app_qss(dark: bool | None = None) -> str:
    """Generate the complete QSS stylesheet for custom surfaces, cards, pills, and typography."""
    p = current_palette(dark)
    return f"""
    /* Base page canvas — guarantees refined Apple look even on Windows 10 non-Mica */
    QWidget#PageRoot,
    QWidget#ScrollContent {{
        background-color: {p.canvas_bg};
        font-family: {FONT_SANS};
    }}

    QScrollArea#PageScrollArea {{
        background-color: {p.canvas_bg};
        border: none;
    }}

    /* Apple-style elevated card */
    QFrame#AppleCard {{
        background-color: {p.card_bg};
        border: 1px solid {p.card_border};
        border-radius: 12px;
    }}

    /* Recessed inner well (empty states, device rows, metric tiles) */
    QFrame#InnerWell,
    QFrame#MetricTile,
    QFrame#DeviceRow {{
        background-color: {p.well_bg};
        border: 1px solid {p.well_border};
        border-radius: 10px;
    }}

    /* Hairline horizontal divider */
    QFrame#HairlineDivider {{
        background-color: {p.divider};
        border: none;
        min-height: 1px;
        max-height: 1px;
    }}

    /* Typography hierarchy */
    QLabel#PageTitle {{
        font-family: {FONT_DISPLAY};
        font-size: 24px;
        font-weight: 700;
        color: {p.text_primary};
        background: transparent;
    }}

    QLabel#PageSubtitle {{
        font-family: {FONT_SANS};
        font-size: 13px;
        color: {p.text_secondary};
        background: transparent;
    }}

    QLabel#CardTitle {{
        font-family: {FONT_DISPLAY};
        font-size: 15px;
        font-weight: 600;
        color: {p.text_primary};
        background: transparent;
    }}

    QLabel#RowTitle {{
        font-family: {FONT_SANS};
        font-size: 13.5px;
        font-weight: 600;
        color: {p.text_primary};
        background: transparent;
    }}

    QLabel#RowDesc {{
        font-family: {FONT_SANS};
        font-size: 12px;
        color: {p.text_secondary};
        background: transparent;
    }}

    QLabel#MutedCaption {{
        font-family: {FONT_SANS};
        font-size: 12px;
        color: {p.text_tertiary};
        background: transparent;
    }}

    QLabel#MetricValue {{
        font-family: {FONT_DISPLAY};
        font-size: 20px;
        font-weight: 700;
        color: {p.text_primary};
        background: transparent;
    }}

    QLabel#AccentValue {{
        font-family: {FONT_DISPLAY};
        font-size: 14px;
        font-weight: 700;
        color: {p.accent};
        background: transparent;
    }}

    QLabel#MonoPath {{
        font-family: {FONT_MONO};
        font-size: 12px;
        color: {p.text_secondary};
        background: transparent;
    }}

    /* Sticky bottom action bar */
    QFrame#StickyActionBar {{
        background-color: {p.footer_bg};
        border-top: 1px solid {p.footer_border};
    }}

    /* Status pills */
    QFrame#StatusPill[tone="neutral"] {{
        background-color: {p.chip_bg};
        border: 1px solid {p.chip_border};
        border-radius: 10px;
    }}
    QFrame#StatusPill[tone="neutral"] QLabel {{
        color: {p.text_secondary};
        font-size: 12px;
        font-weight: 600;
        background: transparent;
    }}

    QFrame#StatusPill[tone="blue"] {{
        background-color: {p.chip_checked_bg};
        border: 1px solid {p.chip_checked_border};
        border-radius: 10px;
    }}
    QFrame#StatusPill[tone="blue"] QLabel {{
        color: {p.chip_checked_text};
        font-size: 12px;
        font-weight: 600;
        background: transparent;
    }}

    QFrame#StatusPill[tone="emerald"] {{
        background-color: {p.banner_ok_bg};
        border: 1px solid {p.banner_ok_border};
        border-radius: 10px;
    }}
    QFrame#StatusPill[tone="emerald"] QLabel {{
        color: {p.banner_ok_text};
        font-size: 12px;
        font-weight: 600;
        background: transparent;
    }}

    QFrame#StatusPill[tone="amber"] {{
        background-color: {p.banner_warn_bg};
        border: 1px solid {p.banner_warn_border};
        border-radius: 10px;
    }}
    QFrame#StatusPill[tone="amber"] QLabel {{
        color: {p.banner_warn_text};
        font-size: 12px;
        font-weight: 600;
        background: transparent;
    }}

    QFrame#StatusPill[tone="rose"] {{
        background-color: rgba(239, 68, 68, 0.13);
        border: 1px solid rgba(239, 68, 68, 0.32);
        border-radius: 10px;
    }}
    QFrame#StatusPill[tone="rose"] QLabel {{
        color: {p.danger};
        font-size: 12px;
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
        font-size: 12px;
        background: transparent;
    }}

    QFrame#InlineBanner[variant="warning"] {{
        background-color: {p.banner_warn_bg};
        border: 1px solid {p.banner_warn_border};
        border-radius: 8px;
    }}
    QFrame#InlineBanner[variant="warning"] QLabel {{
        color: {p.banner_warn_text};
        font-size: 12px;
        background: transparent;
    }}

    QFrame#InlineBanner[variant="success"] {{
        background-color: {p.banner_ok_bg};
        border: 1px solid {p.banner_ok_border};
        border-radius: 8px;
    }}
    QFrame#InlineBanner[variant="success"] QLabel {{
        color: {p.banner_ok_text};
        font-size: 12px;
        background: transparent;
    }}

    /* Selectable pill chips (FPS, Presets, Position, Theme, Language) */
    QPushButton[chipStyle="pill"] {{
        background-color: {p.chip_bg};
        border: 1px solid {p.chip_border};
        border-radius: 8px;
        color: {p.chip_text};
        font-family: {FONT_SANS};
        font-size: 12.5px;
        font-weight: 600;
        padding: 6px 14px;
    }}
    QPushButton[chipStyle="pill"]:hover {{
        background-color: {p.chip_hover};
    }}
    QPushButton[chipStyle="pill"]:checked {{
        background-color: {p.chip_checked_bg};
        border: 1px solid {p.chip_checked_border};
        color: {p.chip_checked_text};
    }}

    /* Rich selectable option cards (Video Codec selector) */
    QPushButton[chipStyle="card"] {{
        background-color: {p.well_bg};
        border: 1px solid {p.well_border};
        border-radius: 10px;
        color: {p.text_primary};
        font-family: {FONT_SANS};
        font-size: 13px;
        font-weight: 600;
        padding: 10px 12px;
        text-align: center;
    }}
    QPushButton[chipStyle="card"]:hover {{
        background-color: {p.chip_hover};
    }}
    QPushButton[chipStyle="card"]:checked {{
        background-color: {p.chip_checked_bg};
        border: 1.5px solid {p.chip_checked_border};
        color: {p.chip_checked_text};
    }}

    /* Danger action button (Stop Mirroring / Disconnect) */
    QPushButton#DangerButton {{
        background-color: {p.danger};
        border: 1px solid {p.danger};
        border-radius: 8px;
        color: #FFFFFF;
        font-family: {FONT_SANS};
        font-size: 13.5px;
        font-weight: 600;
        padding: 6px 18px;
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

    /* Monospace Log Console */
    QPlainTextEdit#LogConsole {{
        background-color: {p.console_bg};
        border: 1px solid {p.console_border};
        border-radius: 10px;
        color: {p.console_text};
        font-family: {FONT_MONO};
        font-size: 12.5px;
        padding: 10px;
        selection-background-color: {p.accent};
        selection-color: #FFFFFF;
    }}

    /* Wizard step badge */
    QFrame#StepPill[stepState="idle"] {{
        background-color: {p.well_bg};
        border: 1px solid {p.well_border};
        border-radius: 8px;
    }}
    QFrame#StepPill[stepState="idle"] QLabel {{
        color: {p.text_secondary};
        font-size: 12px;
        font-weight: 600;
        background: transparent;
    }}
    QFrame#StepPill[stepState="active"] {{
        background-color: {p.chip_checked_bg};
        border: 1px solid {p.chip_checked_border};
        border-radius: 8px;
    }}
    QFrame#StepPill[stepState="active"] QLabel {{
        color: {p.chip_checked_text};
        font-size: 12px;
        font-weight: 700;
        background: transparent;
    }}
    QFrame#StepPill[stepState="done"] {{
        background-color: {p.banner_ok_bg};
        border: 1px solid {p.banner_ok_border};
        border-radius: 8px;
    }}
    QFrame#StepPill[stepState="done"] QLabel {{
        color: {p.banner_ok_text};
        font-size: 12px;
        font-weight: 700;
        background: transparent;
    }}
    """
