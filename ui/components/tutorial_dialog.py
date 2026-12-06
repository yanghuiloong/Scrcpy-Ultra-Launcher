"""Unified Bento modal Quick Guide synced with main window theme and window material."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    CheckBox,
    FluentIcon,
    MessageBoxBase,
    TransparentToolButton,
    isDarkTheme,
)

from core.i18n import I18n
from ui.components.cards import ApplePrimaryButton, HairlineDivider, StatusPill, make_thin_help_icon
from ui.styles.theme_qss import FONT_DISPLAY, FONT_SANS, current_palette


def _material_surface_tokens(dark: bool, material: str) -> dict[str, str]:
    """Return cool-toned Bento modal card, content well, and divider tokens per theme x material."""
    mat = material if material in ("acrylic", "mica", "solid") else "acrylic"
    if dark:
        if mat == "solid":
            return {
                "card_bg": "#1B1E27",
                "card_border": "rgba(255, 255, 255, 0.10)",
                "well_bg": "#14161C",
                "well_border": "rgba(255, 255, 255, 0.08)",
                "divider": "rgba(255, 255, 255, 0.08)",
            }
        if mat == "mica":
            return {
                "card_bg": "rgba(22, 26, 36, 0.92)",
                "card_border": "rgba(255, 255, 255, 0.12)",
                "well_bg": "rgba(255, 255, 255, 0.04)",
                "well_border": "rgba(255, 255, 255, 0.085)",
                "divider": "rgba(255, 255, 255, 0.09)",
            }
        return {
            "card_bg": "rgba(20, 25, 36, 0.84)",
            "card_border": "rgba(255, 255, 255, 0.14)",
            "well_bg": "rgba(255, 255, 255, 0.045)",
            "well_border": "rgba(255, 255, 255, 0.09)",
            "divider": "rgba(255, 255, 255, 0.10)",
        }

    # Light mode tokens
    if mat == "solid":
        return {
            "card_bg": "#FFFFFF",
            "card_border": "rgba(15, 23, 42, 0.09)",
            "well_bg": "#F4F6FA",
            "well_border": "rgba(15, 23, 42, 0.07)",
            "divider": "rgba(15, 23, 42, 0.07)",
        }
    if mat == "mica":
        return {
            "card_bg": "rgba(246, 248, 252, 0.94)",
            "card_border": "rgba(15, 23, 42, 0.09)",
            "well_bg": "rgba(255, 255, 255, 0.78)",
            "well_border": "rgba(15, 23, 42, 0.07)",
            "divider": "rgba(15, 23, 42, 0.075)",
        }
    return {
        "card_bg": "rgba(248, 250, 254, 0.88)",
        "card_border": "rgba(15, 23, 42, 0.10)",
        "well_bg": "rgba(255, 255, 255, 0.72)",
        "well_border": "rgba(15, 23, 42, 0.07)",
        "divider": "rgba(15, 23, 42, 0.08)",
    }


class TutorialDialog(MessageBoxBase):
    """Unified single-card Bento modal onboarding overlay synced with theme and window material."""

    def __init__(
        self,
        i18n: I18n,
        parent: QWidget,
        window_material: str = "acrylic",
    ) -> None:
        super().__init__(parent)
        self._i18n = i18n
        self._material = window_material if window_material in ("acrylic", "mica", "solid") else "acrylic"
        self._pages = i18n.tutorial_pages()
        self._current_index = 0

        self.setClosableOnMaskClicked(True)
        self.widget.setFixedWidth(548)

        # Eliminate MessageBoxBase's split two-tone bottom bar so the entire modal is ONE unified card
        self.yesButton.clearFocus()
        self.yesButton.hide()
        self.cancelButton.hide()
        self.buttonGroup.hide()
        self.buttonGroup.setFixedHeight(0)

        self.viewLayout.setContentsMargins(18, 14, 18, 14)
        self.viewLayout.setSpacing(10)

        self._apply_modal_surface()
        self._build_content()
        self._build_unified_footer()
        self._refresh_page()

    @property
    def dont_show_again(self) -> bool:
        return self._dont_show_cb.isChecked()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def _apply_modal_surface(self) -> None:
        dark = isDarkTheme()
        tokens = _material_surface_tokens(dark, self._material)

        # Restrained translucent modal mask so frosted desktop vibrancy softly glows behind the card
        mask_color = QColor(8, 10, 16, 107) if dark else QColor(15, 23, 42, 56)
        self.setMaskColor(mask_color)

        shadow_alpha = 95 if dark else 38
        self.setShadowEffect(48, (0, 12), QColor(0, 0, 0, shadow_alpha))

        self.widget.setObjectName("TutorialBentoCard")
        self.widget.setAttribute(Qt.WA_StyledBackground, True)
        self.widget.setStyleSheet(
            f"QFrame#TutorialBentoCard {{"
            f"  background-color: {tokens['card_bg']};"
            f"  border: 1px solid {tokens['card_border']};"
            f"  border-radius: 14px;"
            f"}}"
        )
        self._tokens = tokens

    def _build_content(self) -> None:
        dark = isDarkTheme()
        p = current_palette(dark)
        tokens = self._tokens

        # Header row: thin-stroke '?' + title + page pill + crisp top-right Close (×) vector button
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)

        icon_lbl = QLabel(self.widget)
        icon_lbl.setFixedSize(18, 18)
        icon_lbl.setStyleSheet("background: transparent; border: none;")
        icon_lbl.setPixmap(make_thin_help_icon(p.text_primary).pixmap(18, 18))
        header.addWidget(icon_lbl, 0, Qt.AlignVCenter)

        title = QLabel(self._i18n.t("tutorial_header"), self.widget)
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15.5px; font-weight: 700; "
            f"color: {p.text_primary}; background: transparent; border: none;"
        )
        header.addWidget(title, 1)

        self._page_pill = StatusPill("", tone="blue", show_dot=False, parent=self.widget)
        self._page_pill.setStyleSheet(
            f"QFrame#StatusPill {{ background-color: {p.chip_checked_bg}; border: 1px solid {p.chip_checked_border}; border-radius: 9px; }}"
            f"QFrame#StatusPill QLabel {{ color: {p.chip_checked_text}; font-size: 11.5px; font-weight: 600; background: transparent; border: none; }}"
        )
        header.addWidget(self._page_pill, 0, Qt.AlignVCenter)

        self._close_btn = TransparentToolButton(FluentIcon.CLOSE, self.widget)
        self._close_btn.setFixedSize(30, 30)
        self._close_btn.setFocusPolicy(Qt.NoFocus)
        self._close_btn.setStyleSheet("TransparentToolButton { outline: none; border-radius: 7px; }")
        self._close_btn.setToolTip(self._i18n.t("btn_close"))
        self._close_btn.clicked.connect(self.reject)
        header.addWidget(self._close_btn, 0, Qt.AlignVCenter)

        self.viewLayout.addLayout(header)

        # Unified recessed content well
        well = QFrame(self.widget)
        well.setObjectName("TutorialWell")
        well.setAttribute(Qt.WA_StyledBackground, True)
        well.setStyleSheet(
            f"QFrame#TutorialWell {{"
            f"  background-color: {tokens['well_bg']};"
            f"  border: 1px solid {tokens['well_border']};"
            f"  border-radius: 10px;"
            f"}}"
        )
        well_layout = QVBoxLayout(well)
        well_layout.setContentsMargins(16, 11, 16, 11)
        well_layout.setSpacing(6)

        self._page_title = QLabel("", well)
        self._page_title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 14px; font-weight: 700; "
            f"color: {p.accent}; border: none; background: transparent;"
        )
        well_layout.addWidget(self._page_title)

        self._content_label = QLabel("", well)
        self._content_label.setWordWrap(True)
        self._content_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self._content_label.setMinimumHeight(136)
        self._content_label.setStyleSheet(
            f"font-family: {FONT_SANS}; font-size: 12.5px; color: {p.text_primary}; "
            f"border: none; background: transparent;"
        )
        well_layout.addWidget(self._content_label, 1)

        self.viewLayout.addWidget(well)

        self._dont_show_cb = CheckBox(self._i18n.t("tutorial_dont_show"), self.widget)
        self._dont_show_cb.setFocusPolicy(Qt.NoFocus)
        self.viewLayout.addWidget(self._dont_show_cb)

    def _build_unified_footer(self) -> None:
        dark = isDarkTheme()
        p = current_palette(dark)
        tokens = self._tokens

        divider = HairlineDivider(self.widget)
        divider.setStyleSheet(
            f"QFrame#HairlineDivider {{ background-color: {tokens['divider']}; border: none; min-height: 1px; max-height: 1px; }}"
        )
        self.viewLayout.addWidget(divider)

        secondary_qss = (
            f"QPushButton {{"
            f"  background-color: {p.chip_bg};"
            f"  border: 1px solid {p.chip_border};"
            f"  border-radius: 8px;"
            f"  color: {p.text_primary};"
            f"  font-family: {FONT_SANS};"
            f"  font-size: 12.5px;"
            f"  font-weight: 600;"
            f"  padding: 6px 14px;"
            f"  outline: none;"
            f"}}"
            f"QPushButton:hover {{ background-color: {p.chip_hover}; }}"
            f"QPushButton:disabled {{ color: {p.text_tertiary}; background-color: transparent; border-color: {p.divider}; }}"
        )

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 2, 0, 0)
        footer.setSpacing(8)

        self._skip_btn = QPushButton(self._i18n.t("tutorial_skip"), self.widget)
        self._skip_btn.setFixedHeight(34)
        self._skip_btn.setCursor(Qt.PointingHandCursor)
        self._skip_btn.setFocusPolicy(Qt.NoFocus)
        self._skip_btn.setStyleSheet(secondary_qss)
        self._skip_btn.clicked.connect(self.reject)
        footer.addWidget(self._skip_btn)

        footer.addStretch(1)

        self._prev_btn = QPushButton(self._i18n.t("tutorial_prev"), self.widget)
        self._prev_btn.setFixedHeight(34)
        self._prev_btn.setCursor(Qt.PointingHandCursor)
        self._prev_btn.setFocusPolicy(Qt.NoFocus)
        self._prev_btn.setStyleSheet(secondary_qss)
        self._prev_btn.clicked.connect(self._on_prev)
        footer.addWidget(self._prev_btn)

        self._next_btn = ApplePrimaryButton(None, self._i18n.t("tutorial_next"), parent=self.widget)
        self._next_btn.setFixedHeight(34)
        self._next_btn.setMinimumWidth(98)
        self._next_btn.setFocusPolicy(Qt.NoFocus)
        self._next_btn.setStyleSheet(
            f"QPushButton#ApplePrimaryButton {{"
            f"  background-color: {p.accent}; border: 1px solid {p.accent};"
            f"  border-radius: 8px; color: #FFFFFF; font-family: {FONT_SANS};"
            f"  font-size: 12.5px; font-weight: 600; padding: 6px 16px; outline: none;"
            f"}}"
            f"QPushButton#ApplePrimaryButton:hover {{ background-color: {p.accent_hover}; border-color: {p.accent_hover}; }}"
            f"QPushButton#ApplePrimaryButton:pressed {{ background-color: {p.accent_pressed}; border-color: {p.accent_pressed}; }}"
        )
        self._next_btn.clicked.connect(self._on_next)
        footer.addWidget(self._next_btn)

        self.viewLayout.addLayout(footer)

    def _refresh_page(self) -> None:
        page = self._pages[self._current_index]
        total = len(self._pages)
        self._page_title.setText(page["title"])
        self._content_label.setText(page["content"])
        self._page_pill.set_state(
            self._i18n.t("tutorial_page_indicator", current=self._current_index + 1, total=total),
            tone="blue",
        )
        self._prev_btn.setEnabled(self._current_index > 0)
        is_last = self._current_index == total - 1
        self._next_btn.setText(
            self._i18n.t("tutorial_finish") if is_last else self._i18n.t("tutorial_next")
        )

    def _on_prev(self) -> None:
        if self._current_index > 0:
            self._current_index -= 1
            self._refresh_page()

    def _on_next(self) -> None:
        if self._current_index < len(self._pages) - 1:
            self._current_index += 1
            self._refresh_page()
        else:
            self.accept()
