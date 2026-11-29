"""Settings page: theme/language controls, read-only internal/ engine status, PC hardware & about."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import FluentIcon, PushButton, SmoothScrollArea

from core.hardware_advisor import PCInfo
from core.i18n import I18n
from core.paths import AppPaths
from ui.components.cards import (
    AppleCard,
    ChoiceChipGroup,
    HairlineDivider,
    InlineBanner,
    PageHeader,
    StatusPill,
)


class SettingsPage(QWidget):
    """Preferences, read-only official engine diagnostics, and about section."""

    theme_changed = Signal(str)  # light | dark | auto
    language_changed = Signal(str)  # zh | en
    rescan_engine_requested = Signal()
    open_guide_requested = Signal()

    def __init__(
        self,
        i18n: I18n,
        paths: AppPaths,
        pc_info: PCInfo,
        current_theme: str = "auto",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PageRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._i18n = i18n
        self._paths = paths
        self._pc_info = pc_info
        self._scrcpy_ok = False
        self._scrcpy_version = ""
        self._adb_ok = False
        self._adb_detail = ""
        self._altsnap_ok = False

        self._build_ui(current_theme)
        self.retranslate_ui()

    def _build_ui(self, current_theme: str) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = SmoothScrollArea(self)
        scroll.setObjectName("PageScrollArea")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)

        content = QWidget()
        content.setObjectName("ScrollContent")
        content.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)

        self._header = PageHeader("", "", content)
        layout.addWidget(self._header)

        # Card 1: Appearance & Language
        self._appearance_card = AppleCard("", FluentIcon.BRUSH, content)

        # Theme row
        theme_row = QHBoxLayout()
        theme_row.setSpacing(16)
        theme_text = QVBoxLayout()
        theme_text.setSpacing(2)
        self._theme_title = QLabel("", self._appearance_card)
        self._theme_title.setObjectName("RowTitle")
        theme_text.addWidget(self._theme_title)
        self._theme_desc = QLabel("", self._appearance_card)
        self._theme_desc.setObjectName("RowDesc")
        self._theme_desc.setWordWrap(True)
        theme_text.addWidget(self._theme_desc)
        theme_row.addLayout(theme_text, 1)

        self._theme_chips = ChoiceChipGroup(chip_style="pill", parent=self._appearance_card)
        self._theme_chips.add_option("light", "", min_height=34)
        self._theme_chips.add_option("dark", "", min_height=34)
        self._theme_chips.add_option("auto", "", min_height=34)
        self._theme_chips.set_selected(current_theme)
        self._theme_chips.selection_changed.connect(self.theme_changed.emit)
        theme_row.addWidget(self._theme_chips, 0, Qt.AlignVCenter)
        self._appearance_card.body_layout.addLayout(theme_row)

        self._appearance_card.body_layout.addWidget(HairlineDivider(self._appearance_card))

        # Language row
        lang_row = QHBoxLayout()
        lang_row.setSpacing(16)
        lang_text = QVBoxLayout()
        lang_text.setSpacing(2)
        self._lang_title = QLabel("", self._appearance_card)
        self._lang_title.setObjectName("RowTitle")
        lang_text.addWidget(self._lang_title)
        self._lang_desc = QLabel("", self._appearance_card)
        self._lang_desc.setObjectName("RowDesc")
        self._lang_desc.setWordWrap(True)
        lang_text.addWidget(self._lang_desc)
        lang_row.addLayout(lang_text, 1)

        self._lang_chips = ChoiceChipGroup(chip_style="pill", parent=self._appearance_card)
        self._lang_chips.add_option("zh", "中文", min_height=34)
        self._lang_chips.add_option("en", "English", min_height=34)
        self._lang_chips.set_selected(self._i18n.lang)
        self._lang_chips.selection_changed.connect(self.language_changed.emit)
        lang_row.addWidget(self._lang_chips, 0, Qt.AlignVCenter)
        self._appearance_card.body_layout.addLayout(lang_row)

        layout.addWidget(self._appearance_card)

        # Card 2: Core Engine Status (Read-Only)
        self._engine_card = AppleCard("", FluentIcon.DEVELOPER_TOOLS, content)
        self._rescan_btn = PushButton(FluentIcon.SYNC, "", self._engine_card)
        self._rescan_btn.setFixedHeight(30)
        self._rescan_btn.clicked.connect(self.rescan_engine_requested.emit)
        self._engine_card.header_layout.addWidget(self._rescan_btn)

        self._internal_path_title, self._internal_path_value = self._add_kv_row(self._engine_card, is_mono=True)
        self._engine_card.body_layout.addWidget(HairlineDivider(self._engine_card))

        self._scrcpy_title, self._scrcpy_pill = self._add_pill_row(self._engine_card)
        self._engine_card.body_layout.addWidget(HairlineDivider(self._engine_card))

        self._adb_title, self._adb_pill = self._add_pill_row(self._engine_card)
        self._engine_card.body_layout.addWidget(HairlineDivider(self._engine_card))

        self._altsnap_title, self._altsnap_pill = self._add_pill_row(self._engine_card)

        self._upgrade_banner = InlineBanner("", variant="info", icon=FluentIcon.INFO, parent=self._engine_card)
        self._engine_card.body_layout.addWidget(self._upgrade_banner)

        layout.addWidget(self._engine_card)

        # Card 3: Hardware & About
        self._about_card = AppleCard("", FluentIcon.INFO, content)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(14)

        logo_label = QLabel(self._about_card)
        logo_label.setFixedSize(48, 48)
        logo_path = self._paths.locate_logo_png()
        if logo_path is not None and logo_path.is_file():
            pix = QPixmap(str(logo_path)).scaled(48, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo_label.setPixmap(pix)
        brand_row.addWidget(logo_label, 0, Qt.AlignTop)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(3)
        brand_name = QLabel("Scrcpy Ultra Launcher", self._about_card)
        brand_name.setObjectName("CardTitle")
        brand_text.addWidget(brand_name)

        self._about_desc_label = QLabel("", self._about_card)
        self._about_desc_label.setObjectName("RowDesc")
        self._about_desc_label.setWordWrap(True)
        brand_text.addWidget(self._about_desc_label)
        brand_row.addLayout(brand_text, 1)

        self._guide_btn = PushButton(FluentIcon.HELP, "", self._about_card)
        self._guide_btn.setFixedHeight(32)
        self._guide_btn.clicked.connect(self.open_guide_requested.emit)
        brand_row.addWidget(self._guide_btn, 0, Qt.AlignVCenter)
        self._about_card.body_layout.addLayout(brand_row)

        self._about_card.body_layout.addWidget(HairlineDivider(self._about_card))

        self._hw_title, self._hw_value = self._add_kv_row(self._about_card, is_mono=False)

        self._about_card.body_layout.addWidget(HairlineDivider(self._about_card))

        self._disclaimer_label = QLabel("", self._about_card)
        self._disclaimer_label.setObjectName("MutedCaption")
        self._disclaimer_label.setWordWrap(True)
        self._about_card.body_layout.addWidget(self._disclaimer_label)

        layout.addWidget(self._about_card)
        layout.addStretch(1)

        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

    @staticmethod
    def _add_kv_row(card: AppleCard, is_mono: bool = False) -> tuple[QLabel, QLabel]:
        row = QHBoxLayout()
        row.setSpacing(12)
        title = QLabel("", card)
        title.setObjectName("RowTitle")
        row.addWidget(title)
        row.addStretch(1)
        val = QLabel("", card)
        val.setObjectName("MonoPath" if is_mono else "RowDesc")
        val.setTextInteractionFlags(Qt.TextSelectableByMouse)
        row.addWidget(val)
        card.body_layout.addLayout(row)
        return title, val

    @staticmethod
    def _add_pill_row(card: AppleCard) -> tuple[QLabel, StatusPill]:
        row = QHBoxLayout()
        row.setSpacing(12)
        title = QLabel("", card)
        title.setObjectName("RowTitle")
        row.addWidget(title)
        row.addStretch(1)
        pill = StatusPill("", tone="neutral", show_dot=True, parent=card)
        row.addWidget(pill)
        card.body_layout.addLayout(row)
        return title, pill

    # ------------------------------------------------------------ Public API
    def set_engine_status(
        self,
        scrcpy_ok: bool,
        scrcpy_version: str,
        adb_ok: bool,
        adb_detail: str,
        altsnap_ok: bool,
    ) -> None:
        self._scrcpy_ok = scrcpy_ok
        self._scrcpy_version = scrcpy_version
        self._adb_ok = adb_ok
        self._adb_detail = adb_detail
        self._altsnap_ok = altsnap_ok
        self._render_engine_status()

    def set_theme_selection(self, theme_mode: str) -> None:
        self._theme_chips.set_selected(theme_mode)

    def set_language_selection(self, lang: str) -> None:
        self._lang_chips.set_selected(lang)

    def retranslate_ui(self) -> None:
        t = self._i18n.t
        self._header.set_texts(t("settings_title"), t("settings_subtitle"))

        self._appearance_card.set_title(t("appearance_card_title"))
        self._theme_title.setText(t("lbl_theme_mode"))
        self._theme_desc.setText(t("lbl_theme_desc"))
        self._theme_chips.set_option_text("light", t("theme_light"))
        self._theme_chips.set_option_text("dark", t("theme_dark"))
        self._theme_chips.set_option_text("auto", t("theme_auto"))

        self._lang_title.setText(t("lbl_language"))
        self._lang_desc.setText(t("lbl_language_desc"))

        self._engine_card.set_title(t("engine_card_title"))
        self._rescan_btn.setText(t("engine_btn_rescan"))
        self._internal_path_title.setText(t("lbl_internal_path"))
        self._internal_path_value.setText(str(self._paths.internal_dir))
        self._scrcpy_title.setText(t("lbl_scrcpy_core"))
        self._adb_title.setText(t("lbl_adb_core"))
        self._altsnap_title.setText(t("lbl_altsnap_core"))
        self._upgrade_banner.set_content(t("engine_upgrade_note"))

        self._about_card.set_title(t("about_card_title"))
        self._about_desc_label.setText(t("about_desc"))
        self._guide_btn.setText(t("btn_guide"))
        self._hw_title.setText(t("lbl_pc_hardware"))
        self._hw_value.setText(
            t(
                "pc_hardware_val",
                os=self._pc_info.os_name,
                cores=self._pc_info.cpu_cores,
                ram=self._pc_info.ram_gb,
            )
        )
        self._disclaimer_label.setText(t("about_disclaimer"))

        self._render_engine_status()

    def _render_engine_status(self) -> None:
        t = self._i18n.t
        if self._scrcpy_ok:
            self._scrcpy_pill.set_state(
                t("engine_scrcpy_ok", version=self._scrcpy_version or "scrcpy"),
                tone="emerald",
                show_dot=True,
            )
        else:
            self._scrcpy_pill.set_state(t("engine_scrcpy_missing"), tone="rose", show_dot=True)

        if self._adb_ok:
            self._adb_pill.set_state(t("engine_adb_ok"), tone="emerald", show_dot=True)
        else:
            self._adb_pill.set_state(t("engine_adb_missing"), tone="rose", show_dot=True)

        if self._altsnap_ok:
            self._altsnap_pill.set_state(t("engine_altsnap_ok"), tone="emerald", show_dot=True)
        else:
            self._altsnap_pill.set_state(t("engine_altsnap_missing"), tone="neutral", show_dot=True)
