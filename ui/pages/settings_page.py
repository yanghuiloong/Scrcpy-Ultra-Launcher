"""Compact dual-column Bento Settings page: theme/material/lang, runtime toggles, engine & about."""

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
from qfluentwidgets import FluentIcon, PushButton, SmoothScrollArea, TransparentToolButton

from core.config import AppConfig
from core.hardware_advisor import PCInfo
from core.i18n import I18n
from core.paths import AppPaths
from core.window_rounder import is_win11_or_newer
from ui.components.cards import (
    AppleCard,
    ChoiceChipGroup,
    HairlineDivider,
    InlineBanner,
    StatusPill,
    SwitchSettingRow,
)


class SettingsPage(QWidget):
    """Compact Bento preferences: appearance/material, runtime switches, read-only engine & about."""

    theme_changed = Signal(str)  # auto | light | dark
    material_changed = Signal(str)  # acrylic | mica | solid
    language_changed = Signal(str)  # zh | en
    runtime_pref_changed = Signal()
    reset_window_geometry_requested = Signal()
    rescan_engine_requested = Signal()

    def __init__(
        self,
        i18n: I18n,
        paths: AppPaths,
        pc_info: PCInfo,
        config: AppConfig,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PageRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._i18n = i18n
        self._paths = paths
        self._pc_info = pc_info
        self._config = config
        self._syncing_ui = False

        self._scrcpy_ok = False
        self._scrcpy_version = ""
        self._adb_ok = False
        self._adb_detail = ""
        self._altsnap_ok = False

        self._build_ui()
        self.apply_config_to_ui(config)
        self.retranslate_ui()

    def _build_ui(self) -> None:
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
        content.setAutoFillBackground(False)
        grid = QHBoxLayout(content)
        grid.setContentsMargins(16, 10, 16, 10)
        grid.setSpacing(12)

        # Left column (52%): Appearance & Material + Runtime Behavior
        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(8)

        self._appearance_card = AppleCard("", FluentIcon.BRUSH, compact=True, parent=content)
        self._appearance_card._outer.setContentsMargins(14, 9, 14, 9)
        self._appearance_card._outer.setSpacing(5)
        self._appearance_card.body_layout.setSpacing(5)

        # Theme mode
        self._theme_title = QLabel("", self._appearance_card)
        self._theme_title.setObjectName("RowTitle")
        self._appearance_card.body_layout.addWidget(self._theme_title)

        self._theme_chips = ChoiceChipGroup(
            chip_style="pill", equal_stretch=True, spacing=5, parent=self._appearance_card
        )
        self._theme_chips.add_option("auto", "", min_height=28)
        self._theme_chips.add_option("light", "", min_height=28)
        self._theme_chips.add_option("dark", "", min_height=28)
        self._theme_chips.selection_changed.connect(self.theme_changed.emit)
        self._appearance_card.body_layout.addWidget(self._theme_chips)

        self._appearance_card.body_layout.addWidget(HairlineDivider(self._appearance_card))

        # Window material (Acrylic / Mica / Solid)
        self._material_title = QLabel("", self._appearance_card)
        self._material_title.setObjectName("RowTitle")
        self._appearance_card.body_layout.addWidget(self._material_title)

        self._material_chips = ChoiceChipGroup(
            chip_style="pill", equal_stretch=True, spacing=5, parent=self._appearance_card
        )
        self._material_chips.add_option("acrylic", "", min_height=28)
        self._material_chips.add_option("mica", "", min_height=28)
        self._material_chips.add_option("solid", "", min_height=28)
        self._material_chips.selection_changed.connect(self.material_changed.emit)
        self._appearance_card.body_layout.addWidget(self._material_chips)

        self._appearance_card.body_layout.addWidget(HairlineDivider(self._appearance_card))

        # Language
        lang_row = QHBoxLayout()
        lang_row.setSpacing(8)
        self._lang_title = QLabel("", self._appearance_card)
        self._lang_title.setObjectName("RowTitle")
        lang_row.addWidget(self._lang_title)
        lang_row.addStretch(1)

        self._lang_chips = ChoiceChipGroup(chip_style="pill", spacing=5, parent=self._appearance_card)
        self._lang_chips.add_option("zh", "中文", min_height=28)
        self._lang_chips.add_option("en", "English", min_height=28)
        self._lang_chips.selection_changed.connect(self.language_changed.emit)
        lang_row.addWidget(self._lang_chips)
        self._appearance_card.body_layout.addLayout(lang_row)

        left_col.addWidget(self._appearance_card)

        # Runtime & Monitoring behavior (relocated from Home for zero-scroll Home!)
        self._runtime_card = AppleCard("", FluentIcon.SETTING, compact=True, parent=content)
        self._runtime_card._outer.setContentsMargins(14, 9, 14, 9)
        self._runtime_card._outer.setSpacing(5)
        self._runtime_card.body_layout.setSpacing(4)

        self._sw_show_log = SwitchSettingRow(checked=True, parent=self._runtime_card)
        self._sw_show_log.toggled.connect(self._on_runtime_toggled)
        self._runtime_card.body_layout.addWidget(self._sw_show_log)
        self._runtime_card.body_layout.addWidget(HairlineDivider(self._runtime_card))

        self._sw_print_fps = SwitchSettingRow(checked=False, parent=self._runtime_card)
        self._sw_print_fps.toggled.connect(self._on_runtime_toggled)
        self._runtime_card.body_layout.addWidget(self._sw_print_fps)
        self._runtime_card.body_layout.addWidget(HairlineDivider(self._runtime_card))

        self._sw_auto_exit = SwitchSettingRow(checked=False, parent=self._runtime_card)
        self._sw_auto_exit.toggled.connect(self._on_runtime_toggled)
        self._runtime_card.body_layout.addWidget(self._sw_auto_exit)
        self._runtime_card.body_layout.addWidget(HairlineDivider(self._runtime_card))

        self._sw_remember_geo = SwitchSettingRow(checked=True, parent=self._runtime_card)
        self._sw_remember_geo.toggled.connect(self._on_runtime_toggled)
        self._runtime_card.body_layout.addWidget(self._sw_remember_geo)

        geo_action_row = QHBoxLayout()
        geo_action_row.setContentsMargins(0, 0, 0, 0)
        geo_action_row.setSpacing(8)

        self._geo_status_label = QLabel("", self._runtime_card)
        self._geo_status_label.setObjectName("MutedCaption")
        self._geo_status_label.setWordWrap(True)
        geo_action_row.addWidget(self._geo_status_label, 1, Qt.AlignVCenter)

        self._reset_geo_btn = PushButton(FluentIcon.ROTATE, "", self._runtime_card)
        self._reset_geo_btn.setFixedHeight(26)
        self._reset_geo_btn.setFocusPolicy(Qt.NoFocus)
        self._reset_geo_btn.clicked.connect(self.reset_window_geometry_requested.emit)
        geo_action_row.addWidget(self._reset_geo_btn, 0, Qt.AlignVCenter)
        self._runtime_card.body_layout.addLayout(geo_action_row)

        left_col.addWidget(self._runtime_card)
        left_col.addStretch(1)
        grid.addLayout(left_col, 52)

        # Right column (48%): Core Engine Read-Only Status + Hardware & About
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(8)

        self._engine_card = AppleCard("", FluentIcon.DEVELOPER_TOOLS, compact=True, parent=content)
        self._rescan_btn = TransparentToolButton(FluentIcon.SYNC, self._engine_card)
        self._rescan_btn.setFixedSize(28, 28)
        self._rescan_btn.setFocusPolicy(Qt.NoFocus)
        self._rescan_btn.clicked.connect(self.rescan_engine_requested.emit)
        self._engine_card.header_layout.addWidget(self._rescan_btn)

        self._scrcpy_title, self._scrcpy_pill = self._add_pill_row(self._engine_card)
        self._engine_card.body_layout.addWidget(HairlineDivider(self._engine_card))

        self._adb_title, self._adb_pill = self._add_pill_row(self._engine_card)
        self._engine_card.body_layout.addWidget(HairlineDivider(self._engine_card))

        self._altsnap_title, self._altsnap_pill = self._add_pill_row(self._engine_card)
        self._engine_card.body_layout.addWidget(HairlineDivider(self._engine_card))

        full_internal = str(self._paths.internal_dir)
        short_internal = (
            f"…\\{self._paths.internal_dir.parent.name}\\{self._paths.internal_dir.name}"
            if len(full_internal) > 42
            else full_internal
        )
        self._internal_path_value = QLabel(short_internal, self._engine_card)
        self._internal_path_value.setObjectName("MonoPath")
        self._internal_path_value.setToolTip(full_internal)
        self._internal_path_value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._engine_card.body_layout.addWidget(self._internal_path_value)

        self._upgrade_banner = InlineBanner("", variant="info", icon=FluentIcon.INFO, parent=self._engine_card)
        self._engine_card.body_layout.addWidget(self._upgrade_banner)

        right_col.addWidget(self._engine_card)

        # About & Hardware card
        self._about_card = AppleCard("", FluentIcon.INFO, compact=True, parent=content)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo_lbl = QLabel(self._about_card)
        logo_lbl.setFixedSize(34, 34)
        logo_path = self._paths.locate_logo_png()
        if logo_path is not None and logo_path.is_file():
            pix = QPixmap(str(logo_path)).scaled(34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo_lbl.setPixmap(pix)
        brand_row.addWidget(logo_lbl, 0, Qt.AlignVCenter)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(3)
        brand_name = QLabel("Scrcpy Ultra Launcher", self._about_card)
        brand_name.setObjectName("RowTitle")
        brand_col.addWidget(brand_name)

        self._hw_value = QLabel("", self._about_card)
        self._hw_value.setObjectName("MutedCaption")
        self._hw_value.setWordWrap(True)
        brand_col.addWidget(self._hw_value)
        brand_row.addLayout(brand_col, 1)
        self._about_card.body_layout.addLayout(brand_row)

        self._about_card.body_layout.addWidget(HairlineDivider(self._about_card))

        self._disclaimer_label = QLabel("", self._about_card)
        self._disclaimer_label.setObjectName("MutedCaption")
        self._disclaimer_label.setWordWrap(True)
        self._about_card.body_layout.addWidget(self._disclaimer_label)

        right_col.addWidget(self._about_card)
        right_col.addStretch(1)
        grid.addLayout(right_col, 48)

        scroll.setWidget(content)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        scroll.viewport().setAutoFillBackground(False)
        scroll.viewport().setStyleSheet("background: transparent;")
        outer.addWidget(scroll, 1)

    @staticmethod
    def _add_pill_row(card: AppleCard) -> tuple[QLabel, StatusPill]:
        row = QHBoxLayout()
        row.setSpacing(8)
        title = QLabel("", card)
        title.setObjectName("RowTitle")
        row.addWidget(title)
        row.addStretch(1)
        pill = StatusPill("", tone="neutral", show_dot=True, parent=card)
        row.addWidget(pill)
        card.body_layout.addLayout(row)
        return title, pill

    # ------------------------------------------------------------ Public API
    def apply_config_to_ui(self, config: AppConfig) -> None:
        self._syncing_ui = True
        try:
            self._config = config
            self._theme_chips.set_selected(config.theme_mode)
            self._material_chips.set_selected(config.window_material)
            self._lang_chips.set_selected(config.language)
            self._sw_show_log.set_checked(config.show_log_on_start, block_signals=True)
            self._sw_print_fps.set_checked(config.print_fps, block_signals=True)
            self._sw_auto_exit.set_checked(config.auto_exit_on_close, block_signals=True)
            self._sw_remember_geo.set_checked(config.remember_window_geometry, block_signals=True)
        finally:
            self._syncing_ui = False
        self.refresh_window_geometry_status()

    def refresh_window_geometry_status(self) -> None:
        t = self._i18n.t
        cfg = self._config
        has_saved = cfg.has_saved_mirror_geometry()
        has_size = cfg.mirror_window_width is not None and cfg.mirror_window_height is not None
        has_pos = cfg.mirror_window_x is not None and cfg.mirror_window_y is not None

        if has_size and has_pos:
            status_text = t(
                "window_geo_saved_status",
                w=cfg.mirror_window_width,
                h=cfg.mirror_window_height,
                x=cfg.mirror_window_x,
                y=cfg.mirror_window_y,
            )
        elif has_size:
            status_text = t(
                "window_geo_saved_size_only",
                w=cfg.mirror_window_width,
                h=cfg.mirror_window_height,
            )
        else:
            status_text = t("window_geo_default_status")

        self._geo_status_label.setText(status_text)
        can_reset = has_saved or cfg.window_position != "center"
        self._reset_geo_btn.setEnabled(can_reset)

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

    def set_material_selection(self, material: str) -> None:
        self._material_chips.set_selected(material)

    def retranslate_ui(self) -> None:
        t = self._i18n.t
        self._appearance_card.set_title(t("appearance_card_title"))
        self._theme_title.setText(t("lbl_theme_mode"))
        self._theme_chips.set_option_text("auto", t("theme_auto"))
        self._theme_chips.set_option_text("light", t("theme_light"))
        self._theme_chips.set_option_text("dark", t("theme_dark"))

        self._material_title.setText(t("lbl_window_material"))
        self._material_chips.set_option_text("acrylic", t("material_acrylic"))
        mica_key = "material_mica_win11" if is_win11_or_newer() else "material_mica"
        self._material_chips.set_option_text("mica", t(mica_key))
        self._material_chips.set_option_text("solid", t("material_solid"))
        mica_btn = self._material_chips.button("mica")
        if mica_btn is not None and not is_win11_or_newer():
            mica_btn.setToolTip(
                "Windows 10 下使用零延迟柔和磨砂效果（Win11 自动切换原生云母 Mica）"
                if self._i18n.lang == "zh"
                else "Zero-lag calm soft frost on Windows 10 (native Mica on Windows 11)"
            )
        self._lang_title.setText(t("lbl_language"))

        self._runtime_card.set_title(t("runtime_card_title"))
        self._sw_show_log.set_texts(t("sw_show_log"), t("sw_show_log_desc"))
        self._sw_print_fps.set_texts(t("sw_print_fps"), t("sw_print_fps_desc"))
        self._sw_auto_exit.set_texts(t("sw_auto_exit"), t("sw_auto_exit_desc"))
        self._sw_remember_geo.set_texts(t("sw_remember_geo"), t("sw_remember_geo_desc"))
        self._reset_geo_btn.setText(t("btn_reset_window_geo"))
        self.refresh_window_geometry_status()

        self._engine_card.set_title(t("engine_card_title"))
        self._rescan_btn.setToolTip(t("engine_btn_rescan"))
        self._scrcpy_title.setText(t("lbl_scrcpy_core"))
        self._adb_title.setText(t("lbl_adb_core"))
        self._altsnap_title.setText(t("lbl_altsnap_core"))
        self._upgrade_banner.set_content(t("engine_upgrade_note"))

        self._about_card.set_title(t("about_card_title"))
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

        self._adb_pill.set_state(
            t("engine_adb_ok") if self._adb_ok else t("engine_adb_missing"),
            tone="emerald" if self._adb_ok else "rose",
            show_dot=True,
        )
        self._altsnap_pill.set_state(
            t("engine_altsnap_ok") if self._altsnap_ok else t("engine_altsnap_missing"),
            tone="emerald" if self._altsnap_ok else "neutral",
            show_dot=True,
        )

    def _on_runtime_toggled(self, _checked: bool) -> None:
        if self._syncing_ui:
            return
        self._config.show_log_on_start = self._sw_show_log.is_checked()
        self._config.print_fps = self._sw_print_fps.is_checked()
        self._config.auto_exit_on_close = self._sw_auto_exit.is_checked()
        self._config.remember_window_geometry = self._sw_remember_geo.is_checked()
        self.refresh_window_geometry_status()
        self.runtime_pref_changed.emit()
