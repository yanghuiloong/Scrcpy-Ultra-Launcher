"""Fluent-styled bilingual quick-start tutorial dialog."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import CheckBox, FluentIcon, IconWidget, PrimaryPushButton, PushButton

from core.i18n import I18n
from ui.styles.theme_qss import build_app_qss


class TutorialDialog(QDialog):
    """Multi-page onboarding guide supporting Chinese & English and Light/Dark themes."""

    def __init__(self, i18n: I18n, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._i18n = i18n
        self._pages = i18n.tutorial_pages()
        self._current_index = 0

        self.setObjectName("PageRoot")
        self.setWindowTitle(i18n.t("tutorial_window_title"))
        self.setFixedSize(560, 440)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setStyleSheet(build_app_qss())

        self._build_ui()
        self._refresh_page()

    @property
    def dont_show_again(self) -> bool:
        return self._dont_show_cb.isChecked()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(14)

        # Header row
        header = QHBoxLayout()
        header.setSpacing(10)
        icon = IconWidget(FluentIcon.HELP, self)
        icon.setFixedSize(22, 22)
        header.addWidget(icon, 0, Qt.AlignVCenter)

        self._header_label = QLabel(self._i18n.t("tutorial_header"), self)
        self._header_label.setObjectName("PageTitle")
        self._header_label.setStyleSheet("font-size: 20px;")
        header.addWidget(self._header_label, 1)

        self._indicator_label = QLabel("", self)
        self._indicator_label.setObjectName("MutedCaption")
        header.addWidget(self._indicator_label, 0, Qt.AlignVCenter)
        root.addLayout(header)

        # Content card
        card = QFrame(self)
        card.setObjectName("AppleCard")
        card.setAttribute(Qt.WA_StyledBackground, True)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(22, 20, 22, 20)
        card_layout.setSpacing(12)

        self._page_title = QLabel("", card)
        self._page_title.setObjectName("AccentValue")
        self._page_title.setStyleSheet("font-size: 16px;")
        card_layout.addWidget(self._page_title)

        self._content_label = QLabel("", card)
        self._content_label.setObjectName("RowTitle")
        self._content_label.setStyleSheet("font-weight: 400; font-size: 13.5px; line-height: 1.5;")
        self._content_label.setWordWrap(True)
        self._content_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        card_layout.addWidget(self._content_label, 1)

        root.addWidget(card, 1)

        # Footer controls
        footer = QHBoxLayout()
        footer.setSpacing(10)

        self._dont_show_cb = CheckBox(self._i18n.t("tutorial_dont_show"), self)
        footer.addWidget(self._dont_show_cb)
        footer.addStretch(1)

        self._prev_btn = PushButton(self._i18n.t("tutorial_prev"), self)
        self._prev_btn.clicked.connect(self._on_prev)
        footer.addWidget(self._prev_btn)

        self._next_btn = PrimaryPushButton(self._i18n.t("tutorial_next"), self)
        self._next_btn.clicked.connect(self._on_next)
        footer.addWidget(self._next_btn)

        root.addLayout(footer)

    def _refresh_page(self) -> None:
        page = self._pages[self._current_index]
        total = len(self._pages)
        self._page_title.setText(page["title"])
        self._content_label.setText(page["content"])
        self._indicator_label.setText(
            self._i18n.t("tutorial_page_indicator", current=self._current_index + 1, total=total)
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
