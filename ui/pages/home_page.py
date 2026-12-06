"""Bento Control Center Home page: zero-scroll dual-column layout + frosted bottom dock."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    ComboBox,
    FluentIcon,
    PushButton,
    Slider,
    SwitchButton,
    TransparentToolButton,
)

from core.adb_manager import DeviceInfo, UsbPnpHint
from core.config import (
    AppConfig,
    BITRATE_MAX,
    BITRATE_MIN,
    CODEC_AV1,
    CODEC_H264,
    CODEC_H265,
    CORNER_RADIUS_MAX,
    CORNER_RADIUS_MIN,
    FPS_OPTIONS,
    POSITION_OPTIONS,
    RESOLUTION_OPTIONS,
    codec_to_cli,
    normalize_codec,
)
from core.hardware_advisor import SCENE_PRESETS, SmartRecommendation
from core.i18n import I18n
from core.window_rounder import is_win11_or_newer
from ui.components.cards import (
    AppleCard,
    ApplePrimaryButton,
    ChoiceChipGroup,
    HairlineDivider,
    InlineBanner,
    StatusDot,
    StatusPill,
    SwitchSettingRow,
)


class HomePage(QWidget):
    """Zero-scroll Bento mirroring control center with frosted bottom action dock."""

    refresh_requested = Signal()
    reset_adb_requested = Signal()
    open_wireless_requested = Signal()
    device_selected = Signal(str)
    preset_selected = Signal(str)
    params_changed = Signal()
    av1_selected_notice = Signal()
    screen_off_enabled_notice = Signal()
    reset_window_geometry_requested = Signal()
    rounded_corners_changed = Signal(bool, int, str, bool, bool)  # enabled, radius, style, smooth_bezel, window_glow
    altsnap_toggled = Signal(bool)
    start_mirror_requested = Signal()
    stop_mirror_requested = Signal()

    def __init__(self, i18n: I18n, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PageRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._i18n = i18n
        self._config = config
        self._devices: list[DeviceInfo] = []
        self._selected_serial: str = ""
        self._is_scanning: bool = True
        self._is_mirroring: bool = False
        self._session_print_fps: bool = False
        self._last_live_fps: float | None = None
        self._altsnap_available: bool = True
        self._smart_rec: SmartRecommendation | None = None
        self._offline_count: int = 0
        self._unauth_count: int = 0
        self._usb_hint: UsbPnpHint = UsbPnpHint()
        self._syncing_ui: bool = False
        self._corners_opacity_anim: QPropertyAnimation | None = None

        self._build_ui()
        self.apply_config_to_ui(config)
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Bento canvas (zero scroll at default 780x532!)
        canvas = QWidget(self)
        canvas.setObjectName("ScrollContent")
        canvas_layout = QVBoxLayout(canvas)
        canvas_layout.setContentsMargins(16, 7, 16, 7)
        canvas_layout.setSpacing(7)

        # 1. Single-line unified Device Capsule Bar (no nested boxes!)
        self._build_device_capsule(canvas, canvas_layout)

        # Optional slim attention banner (only shown on USB/unauth/offline issue)
        self._device_issue_banner = InlineBanner("", variant="warning", icon=FluentIcon.INFO, parent=canvas)
        self._device_issue_banner.setVisible(False)
        canvas_layout.addWidget(self._device_issue_banner)

        # 2. Dual-column Bento Grid (58% Left Video & Presets : 42% Right Controls & Corners)
        bento_row = QHBoxLayout()
        bento_row.setContentsMargins(0, 0, 0, 0)
        bento_row.setSpacing(12)

        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(7)
        self._build_preset_card(canvas, left_col)
        self._build_video_card(canvas, left_col)
        bento_row.addLayout(left_col, 58)

        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(7)
        self._build_controls_card(canvas, right_col)
        self._build_corners_card(canvas, right_col)
        bento_row.addLayout(right_col, 42)

        canvas_layout.addLayout(bento_row, 1)
        root.addWidget(canvas, 1)

        # 3. Frosted sticky bottom Dock
        self._build_bottom_dock(root)

    # ------------------------------------------------------------ Components
    def _build_device_capsule(self, parent: QWidget, target_layout: QVBoxLayout) -> None:
        bar = QFrame(parent)
        bar.setObjectName("DeviceCapsuleBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bar.setFixedHeight(40)

        row = QHBoxLayout(bar)
        row.setContentsMargins(12, 4, 10, 4)
        row.setSpacing(8)

        self._dev_dot = StatusDot("blue", size=8, parent=bar)
        row.addWidget(self._dev_dot, 0, Qt.AlignVCenter)

        self._device_combo = ComboBox(bar)
        self._device_combo.setFixedHeight(28)
        self._device_combo.setMinimumWidth(195)
        self._device_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._device_combo.currentIndexChanged.connect(self._on_device_combo_changed)
        row.addWidget(self._device_combo, 1)

        self._conn_type_pill = StatusPill("", tone="blue", show_dot=False, parent=bar)
        self._conn_type_pill.setVisible(False)
        row.addWidget(self._conn_type_pill, 0, Qt.AlignVCenter)

        self._screen_res_pill = StatusPill("", tone="neutral", show_dot=False, parent=bar)
        self._screen_res_pill.setVisible(False)
        row.addWidget(self._screen_res_pill, 0, Qt.AlignVCenter)

        self._refresh_btn = TransparentToolButton(FluentIcon.SYNC, bar)
        self._refresh_btn.setFixedSize(28, 28)
        self._refresh_btn.setFocusPolicy(Qt.NoFocus)
        self._refresh_btn.clicked.connect(self.refresh_requested.emit)
        row.addWidget(self._refresh_btn, 0, Qt.AlignVCenter)

        self._reset_adb_btn = TransparentToolButton(FluentIcon.POWER_BUTTON, bar)
        self._reset_adb_btn.setFixedSize(28, 28)
        self._reset_adb_btn.setFocusPolicy(Qt.NoFocus)
        self._reset_adb_btn.clicked.connect(self.reset_adb_requested.emit)
        row.addWidget(self._reset_adb_btn, 0, Qt.AlignVCenter)

        self._wireless_btn = PushButton(FluentIcon.WIFI, "", bar)
        self._wireless_btn.setFixedHeight(28)
        self._wireless_btn.setFocusPolicy(Qt.NoFocus)
        self._wireless_btn.clicked.connect(self.open_wireless_requested.emit)
        row.addWidget(self._wireless_btn, 0, Qt.AlignVCenter)

        target_layout.addWidget(bar)

    def _build_preset_card(self, parent: QWidget, target_layout: QVBoxLayout) -> None:
        card = QFrame(parent)
        card.setObjectName("AppleCard")
        card.setAttribute(Qt.WA_StyledBackground, True)

        layout = QHBoxLayout(card)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(8)

        self._preset_title = QLabel("", card)
        self._preset_title.setObjectName("RowTitle")
        layout.addWidget(self._preset_title, 0, Qt.AlignVCenter)

        self._preset_chips = ChoiceChipGroup(
            chip_style="pill",
            allow_none=True,
            equal_stretch=False,
            spacing=5,
            parent=card,
        )
        self._preset_chips.add_option("smart", "", min_height=26)
        self._preset_chips.add_option("ultra_quality", "", min_height=26)
        self._preset_chips.add_option("gaming", "", min_height=26)
        self._preset_chips.add_option("low_latency", "", min_height=26)
        self._preset_chips.selection_changed.connect(self.preset_selected.emit)
        layout.addWidget(self._preset_chips, 1)

        target_layout.addWidget(card)

    def _build_video_card(self, parent: QWidget, target_layout: QVBoxLayout) -> None:
        self._video_card = AppleCard("", FluentIcon.VIDEO, compact=True, parent=parent)
        self._video_card._outer.setContentsMargins(14, 7, 14, 7)
        self._video_card._outer.setSpacing(4)
        self._video_card.body_layout.setSpacing(4)

        self._preset_badge = StatusPill("", tone="neutral", show_dot=False, parent=self._video_card)
        self._video_card.header_layout.addWidget(self._preset_badge)

        # Row 1: Max Resolution + Window Position
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        res_col = QVBoxLayout()
        res_col.setSpacing(2)
        self._res_label = QLabel("", self._video_card)
        self._res_label.setObjectName("RowDesc")
        res_col.addWidget(self._res_label)

        self._res_combo = ComboBox(self._video_card)
        self._res_combo.addItems(RESOLUTION_OPTIONS)
        self._res_combo.setFixedHeight(28)
        self._res_combo.currentTextChanged.connect(self._on_manual_param_changed)
        res_col.addWidget(self._res_combo)
        row1.addLayout(res_col, 1)

        pos_col = QVBoxLayout()
        pos_col.setSpacing(2)
        self._pos_label = QLabel("", self._video_card)
        self._pos_label.setObjectName("RowDesc")
        pos_col.addWidget(self._pos_label)

        self._pos_chips = ChoiceChipGroup(chip_style="pill", equal_stretch=True, spacing=4, parent=self._video_card)
        for pos_key in POSITION_OPTIONS:
            self._pos_chips.add_option(pos_key, pos_key, min_height=28)
        self._pos_chips.selection_changed.connect(self._on_position_changed)
        pos_col.addWidget(self._pos_chips)
        row1.addLayout(pos_col, 1)

        self._video_card.body_layout.addLayout(row1)

        # Row 2: Max FPS (6 compact pills)
        fps_col = QVBoxLayout()
        fps_col.setSpacing(2)
        self._fps_label = QLabel("", self._video_card)
        self._fps_label.setObjectName("RowDesc")
        fps_col.addWidget(self._fps_label)

        self._fps_chips = ChoiceChipGroup(chip_style="pill", equal_stretch=True, spacing=4, parent=self._video_card)
        for fps_opt in reversed(FPS_OPTIONS):
            short = fps_opt.replace(" fps", "")
            self._fps_chips.add_option(fps_opt, short, min_height=26)
        self._fps_chips.selection_changed.connect(self._on_manual_param_changed)
        fps_col.addWidget(self._fps_chips)
        self._video_card.body_layout.addLayout(fps_col)

        # Row 3: Video Codec (3 compact two-line cards)
        codec_col = QVBoxLayout()
        codec_col.setSpacing(2)
        self._codec_label = QLabel("", self._video_card)
        self._codec_label.setObjectName("RowDesc")
        codec_col.addWidget(self._codec_label)

        self._codec_chips = ChoiceChipGroup(chip_style="card", equal_stretch=True, spacing=6, parent=self._video_card)
        self._codec_chips.add_option(CODEC_H265, "", min_height=38)
        self._codec_chips.add_option(CODEC_H264, "", min_height=38)
        self._codec_chips.add_option(CODEC_AV1, "", min_height=38)
        self._codec_chips.selection_changed.connect(self._on_codec_changed)
        codec_col.addWidget(self._codec_chips)
        self._video_card.body_layout.addLayout(codec_col)

        # Row 4: Bitrate slider + monospace pill + clean 4M / 100M endpoints
        bit_col = QVBoxLayout()
        bit_col.setSpacing(2)

        bit_hdr = QHBoxLayout()
        bit_hdr.setContentsMargins(0, 0, 0, 0)
        self._bitrate_label = QLabel("", self._video_card)
        self._bitrate_label.setObjectName("RowDesc")
        bit_hdr.addWidget(self._bitrate_label)
        bit_hdr.addStretch(1)
        self._bitrate_pill = StatusPill("16 Mbps", tone="blue", show_dot=False, parent=self._video_card)
        bit_hdr.addWidget(self._bitrate_pill)
        bit_col.addLayout(bit_hdr)

        self._bitrate_slider = Slider(Qt.Horizontal, self._video_card)
        self._bitrate_slider.setRange(BITRATE_MIN, BITRATE_MAX)
        self._bitrate_slider.setSingleStep(1)
        self._bitrate_slider.setPageStep(4)
        self._bitrate_slider.valueChanged.connect(self._on_bitrate_changed)
        bit_col.addWidget(self._bitrate_slider)

        ends_row = QHBoxLayout()
        ends_row.setContentsMargins(2, 0, 2, 0)
        lbl_min = QLabel("4M", self._video_card)
        lbl_min.setObjectName("MutedCaption")
        lbl_max = QLabel("100M", self._video_card)
        lbl_max.setObjectName("MutedCaption")
        ends_row.addWidget(lbl_min)
        ends_row.addStretch(1)
        ends_row.addWidget(lbl_max)
        bit_col.addLayout(ends_row)

        self._video_card.body_layout.addLayout(bit_col)
        self._video_card.body_layout.addWidget(HairlineDivider(self._video_card))

        # Row 5: Smooth Video Pacing (--video-buffer=40 + SDL_RENDER_VSYNC=1)
        self._sw_smooth_pacing = SwitchSettingRow(checked=False, parent=self._video_card)
        self._sw_smooth_pacing.toggled.connect(self._on_behavior_changed)
        self._video_card.body_layout.addWidget(self._sw_smooth_pacing)
        self._video_card.body_layout.addStretch(1)

        target_layout.addWidget(self._video_card, 1)

    def _build_controls_card(self, parent: QWidget, target_layout: QVBoxLayout) -> None:
        self._controls_card = AppleCard("", FluentIcon.SETTING, compact=True, parent=parent)
        self._controls_card._outer.setContentsMargins(14, 6, 14, 6)
        self._controls_card._outer.setSpacing(3)
        self._controls_card.body_layout.setSpacing(2)

        self._sw_borderless = SwitchSettingRow(checked=True, parent=self._controls_card)
        self._sw_borderless.toggled.connect(self._on_behavior_changed)
        self._controls_card.body_layout.addWidget(self._sw_borderless)
        self._controls_card.body_layout.addWidget(HairlineDivider(self._controls_card))

        self._sw_screen_off = SwitchSettingRow(checked=False, parent=self._controls_card)
        self._sw_screen_off.toggled.connect(self._on_behavior_changed)
        self._controls_card.body_layout.addWidget(self._sw_screen_off)
        self._controls_card.body_layout.addWidget(HairlineDivider(self._controls_card))

        self._sw_stay_awake = SwitchSettingRow(checked=True, parent=self._controls_card)
        self._sw_stay_awake.toggled.connect(self._on_behavior_changed)
        self._controls_card.body_layout.addWidget(self._sw_stay_awake)
        self._controls_card.body_layout.addWidget(HairlineDivider(self._controls_card))

        self._sw_altsnap = SwitchSettingRow(checked=True, parent=self._controls_card)
        self._sw_altsnap.toggled.connect(self._on_altsnap_switch_toggled)
        self._controls_card.body_layout.addWidget(self._sw_altsnap)
        self._controls_card.body_layout.addWidget(HairlineDivider(self._controls_card))

        # Row 5: Remember Mirror Window Geometry + inline compact Reset button (works in BOTH bordered & borderless)
        self._sw_remember_geo = SwitchSettingRow(checked=True, parent=self._controls_card)
        self._sw_remember_geo._top_layout.setSpacing(6)
        self._sw_remember_geo.toggled.connect(self._on_behavior_changed)

        self._reset_geo_btn = PushButton(FluentIcon.ROTATE, "", self._sw_remember_geo)
        self._reset_geo_btn.setObjectName("MicroResetBtn")
        self._reset_geo_btn.setFixedHeight(22)
        self._reset_geo_btn.setIconSize(QSize(10, 10))
        self._reset_geo_btn.setFocusPolicy(Qt.NoFocus)
        self._reset_geo_btn.setCursor(Qt.PointingHandCursor)
        self._reset_geo_btn.clicked.connect(self.reset_window_geometry_requested.emit)
        self._sw_remember_geo.insert_before_switch(self._reset_geo_btn)
        self._controls_card.body_layout.addWidget(self._sw_remember_geo)

        target_layout.addWidget(self._controls_card)

    def _build_corners_card(self, parent: QWidget, target_layout: QVBoxLayout) -> None:
        self._corners_card = AppleCard("", FluentIcon.TILES, compact=True, parent=parent)
        self._corners_card._outer.setContentsMargins(14, 6, 14, 6)
        self._corners_card._outer.setSpacing(3)
        self._corners_card.body_layout.setSpacing(2)

        self._corner_radius_pill = StatusPill("24 px", tone="blue", show_dot=False, parent=self._corners_card)
        self._corners_card.header_layout.addWidget(self._corner_radius_pill)

        self._sw_rounded = SwitchButton(self._corners_card)
        self._sw_rounded.setOnText("")
        self._sw_rounded.setOffText("")
        self._sw_rounded.setChecked(True)
        self._sw_rounded.checkedChanged.connect(self._on_rounded_changed)
        self._corners_card.header_layout.addWidget(self._sw_rounded)

        # Compact body stays in-place (enabled/disabled) so card never jumps height!
        self._corner_controls = QWidget(self._corners_card)
        cc_layout = QVBoxLayout(self._corner_controls)
        cc_layout.setContentsMargins(0, 0, 0, 0)
        cc_layout.setSpacing(3)

        # Optional Win11 native style selector (hidden on Win10)
        self._corner_style_chips = ChoiceChipGroup(
            chip_style="pill", equal_stretch=True, spacing=5, parent=self._corner_controls
        )
        self._corner_style_chips.add_option("custom", "", min_height=24)
        self._corner_style_chips.add_option("native", "", min_height=24)
        self._corner_style_chips.selection_changed.connect(self._on_corner_style_changed)
        self._corner_style_chips.setVisible(is_win11_or_newer())
        cc_layout.addWidget(self._corner_style_chips)

        self._corner_slider = Slider(Qt.Horizontal, self._corner_controls)
        self._corner_slider.setRange(CORNER_RADIUS_MIN, CORNER_RADIUS_MAX)
        self._corner_slider.setSingleStep(1)
        self._corner_slider.setPageStep(4)
        self._corner_slider.valueChanged.connect(self._on_corner_radius_changed)
        cc_layout.addWidget(self._corner_slider)

        self._sw_smooth_bezel = SwitchSettingRow(checked=True, parent=self._corner_controls)
        self._sw_smooth_bezel.toggled.connect(self._on_smooth_bezel_changed)
        cc_layout.addWidget(self._sw_smooth_bezel)

        self._corners_card.body_layout.addWidget(self._corner_controls)
        self._corners_card.body_layout.addWidget(HairlineDivider(self._corners_card))

        # Borderless-only Floating Ambient Glow (stays usable even if G2 rounded corners are toggled off)
        self._sw_window_glow = SwitchSettingRow(checked=False, parent=self._corners_card)
        self._sw_window_glow.toggled.connect(self._on_window_glow_changed)
        self._corners_card.body_layout.addWidget(self._sw_window_glow)

        self._corners_card.body_layout.addStretch(1)
        target_layout.addWidget(self._corners_card, 1)

    def _build_bottom_dock(self, root_layout: QVBoxLayout) -> None:
        self._footer = QFrame(self)
        self._footer.setObjectName("StickyActionBar")
        self._footer.setAttribute(Qt.WA_StyledBackground, True)
        self._footer.setFixedHeight(50)

        row = QHBoxLayout(self._footer)
        row.setContentsMargins(16, 6, 16, 6)
        row.setSpacing(12)

        self._dock_dot = StatusDot("neutral", size=8, parent=self._footer)
        row.addWidget(self._dock_dot, 0, Qt.AlignVCenter)

        info_col = QVBoxLayout()
        info_col.setContentsMargins(0, 0, 0, 0)
        info_col.setSpacing(2)

        self._footer_summary_label = QLabel("", self._footer)
        self._footer_summary_label.setObjectName("RowTitle")
        info_col.addWidget(self._footer_summary_label)

        self._shortcut_hint_label = QLabel("", self._footer)
        self._shortcut_hint_label.setObjectName("MutedCaption")
        info_col.addWidget(self._shortcut_hint_label)
        row.addLayout(info_col, 1)

        self._start_btn = ApplePrimaryButton(FluentIcon.PLAY_SOLID, "", danger=False, parent=self._footer)
        self._start_btn.setFixedSize(152, 34)
        self._start_btn.clicked.connect(self.start_mirror_requested.emit)
        row.addWidget(self._start_btn, 0, Qt.AlignVCenter)

        self._stop_btn = ApplePrimaryButton(None, "", danger=True, stop_icon=True, parent=self._footer)
        self._stop_btn.setFixedSize(152, 34)
        self._stop_btn.setVisible(False)
        self._stop_btn.clicked.connect(self.stop_mirror_requested.emit)
        row.addWidget(self._stop_btn, 0, Qt.AlignVCenter)

        root_layout.addWidget(self._footer, 0)

    # ------------------------------------------------------------ Public API
    def apply_config_to_ui(self, config: AppConfig) -> None:
        self._syncing_ui = True
        try:
            self._config = config
            idx = self._res_combo.findText(config.resolution)
            if idx >= 0:
                self._res_combo.setCurrentIndex(idx)
            self._fps_chips.set_selected(config.fps)
            norm_codec = normalize_codec(config.codec)
            self._codec_chips.set_selected(norm_codec)
            self._bitrate_slider.setValue(int(config.bitrate))
            self._bitrate_pill.set_state(f"{int(config.bitrate)} Mbps")
            self._pos_chips.set_selected(config.window_position)

            self._sw_borderless.set_checked(config.borderless, block_signals=True)
            self._sw_screen_off.set_checked(config.screen_off, block_signals=True)
            self._sw_stay_awake.set_checked(config.stay_awake, block_signals=True)
            self._sw_altsnap.set_checked(
                config.altsnap_enabled and self._altsnap_available,
                block_signals=True,
            )
            self._sw_remember_geo.set_checked(config.remember_window_geometry, block_signals=True)
            self._sw_smooth_pacing.set_checked(config.smooth_video_pacing, block_signals=True)

            self._sw_rounded.blockSignals(True)
            self._sw_rounded.setChecked(config.rounded_corners)
            self._sw_rounded.blockSignals(False)

            effective_style = config.corner_style if is_win11_or_newer() else "custom"
            self._corner_style_chips.set_selected(effective_style)
            self._corner_slider.setValue(int(config.corner_radius))
            self._corner_radius_pill.set_state(f"{int(config.corner_radius)} px")
            self._sw_smooth_bezel.set_checked(config.smooth_bezel, block_signals=True)
            self._sw_window_glow.set_checked(config.window_glow, block_signals=True)
            self._sync_corner_enabled_state(animate=False)
        finally:
            self._syncing_ui = False

        self.sync_window_geometry_indicator()
        self._refresh_preset_highlight()
        self._update_footer_summary()

    def sync_window_geometry_indicator(self) -> None:
        t = self._i18n.t
        cfg = self._config
        has_saved = cfg.has_saved_mirror_geometry()
        has_size = cfg.mirror_window_width is not None and cfg.mirror_window_height is not None
        has_pos = cfg.mirror_window_x is not None and cfg.mirror_window_y is not None

        if has_size:
            compact_desc = t("window_geo_saved_compact", w=cfg.mirror_window_width, h=cfg.mirror_window_height)
        else:
            compact_desc = t("sw_remember_geo_desc")

        if has_size and has_pos:
            full_status = t(
                "window_geo_saved_status",
                w=cfg.mirror_window_width,
                h=cfg.mirror_window_height,
                x=cfg.mirror_window_x,
                y=cfg.mirror_window_y,
            )
        elif has_size:
            full_status = t(
                "window_geo_saved_size_only",
                w=cfg.mirror_window_width,
                h=cfg.mirror_window_height,
            )
        else:
            full_status = t("window_geo_default_status")

        self._sw_remember_geo.set_texts(t("sw_remember_geo"), compact_desc)
        tip = t("home_reset_geo_tooltip", status=full_status)
        self._sw_remember_geo.setToolTip(tip)
        self._reset_geo_btn.setText(t("btn_reset_window_geo"))
        self._reset_geo_btn.setToolTip(tip)
        can_reset = has_saved or cfg.window_position != "center"
        self._reset_geo_btn.setEnabled(can_reset)

    def set_altsnap_available(self, available: bool) -> None:
        self._altsnap_available = available
        self._sw_altsnap.switch.setEnabled(available)
        if not available:
            self._sw_altsnap.set_checked(False, block_signals=True)
        else:
            self._sw_altsnap.set_checked(self._config.altsnap_enabled, block_signals=True)
        self._update_altsnap_copy()

    def set_scanning(self, scanning: bool) -> None:
        self._is_scanning = scanning
        self._refresh_btn.setEnabled(not scanning)
        self._reset_adb_btn.setEnabled(not scanning)
        if scanning:
            self._dev_dot.set_tone("blue")

    def set_devices(
        self,
        devices: list[DeviceInfo],
        selected_serial: str,
        offline_count: int = 0,
        unauth_count: int = 0,
        usb_hint: UsbPnpHint | None = None,
    ) -> None:
        self._is_scanning = False
        self._refresh_btn.setEnabled(True)
        self._reset_adb_btn.setEnabled(True)
        self._devices = list(devices)
        self._selected_serial = selected_serial
        self._offline_count = offline_count
        self._unauth_count = unauth_count
        self._usb_hint = usb_hint if usb_hint is not None else UsbPnpHint()
        self._render_devices()

    def set_smart_recommendation(self, rec: SmartRecommendation | None, active: bool = False) -> None:
        self._smart_rec = rec
        if rec is not None and active:
            self._preset_chips.set_selected("smart")
            self._preset_badge.set_state(
                f"{rec.device_model} · {rec.pc_ram}GB",
                tone="emerald",
                show_dot=True,
            )
        else:
            self._refresh_preset_highlight()

    def set_mirroring_state(
        self,
        running: bool,
        live_fps: float | None = None,
        *,
        print_fps_enabled: bool | None = None,
    ) -> None:
        self._is_mirroring = running
        if not running:
            self._last_live_fps = None
            self._session_print_fps = bool(self._config.print_fps)
        else:
            if print_fps_enabled is not None:
                self._session_print_fps = bool(print_fps_enabled)
            if live_fps is not None:
                self._last_live_fps = float(live_fps)
        self._start_btn.setVisible(not running)
        self._stop_btn.setVisible(running)
        self._update_footer_summary(live_fps=self._last_live_fps)

    def sync_print_fps_state(self, enabled: bool) -> None:
        if not self._is_mirroring:
            self._session_print_fps = bool(enabled)
        self._update_footer_summary(live_fps=self._last_live_fps)

    def current_device(self) -> DeviceInfo | None:
        for dev in self._devices:
            if dev.serial == self._selected_serial:
                return dev
        return self._devices[0] if self._devices else None

    def retranslate_ui(self) -> None:
        t = self._i18n.t
        self._refresh_btn.setToolTip(t("btn_refresh"))
        self._reset_adb_btn.setToolTip(t("btn_reset_adb"))
        self._wireless_btn.setText(t("nav_wireless"))

        self._preset_title.setText(t("preset_card_title"))
        self._preset_chips.set_option_text("smart", t("preset_smart"))
        self._preset_chips.set_option_text("ultra_quality", t("preset_ultra"))
        self._preset_chips.set_option_text("gaming", t("preset_gaming"))
        self._preset_chips.set_option_text("low_latency", t("preset_low_latency"))

        self._video_card.set_title(t("video_card_title"))
        self._res_label.setText(t("lbl_resolution"))
        res_tip = t("lbl_resolution_tooltip")
        self._res_label.setToolTip(res_tip)
        self._res_combo.setToolTip(res_tip)
        self._pos_label.setText(t("lbl_position"))
        self._pos_chips.set_option_text("center", t("pos_center"))
        self._pos_chips.set_option_text("top-left", t("pos_top_left"))
        self._pos_chips.set_option_text("top-right", t("pos_top_right"))
        self._fps_label.setText(f"{t('lbl_fps')} (FPS)")
        self._codec_label.setText(t("lbl_codec"))
        self._codec_chips.set_option_text(CODEC_H265, f"{t('codec_h265_title')}\n{t('codec_h265_sub')}")
        self._codec_chips.set_option_text(CODEC_H264, f"{t('codec_h264_title')}\n{t('codec_h264_sub')}")
        self._codec_chips.set_option_text(CODEC_AV1, f"{t('codec_av1_title')}\n{t('codec_av1_sub')}")
        av1_btn = self._codec_chips.button(CODEC_AV1)
        if av1_btn is not None:
            av1_btn.setToolTip(t("av1_warning_text"))
        self._bitrate_label.setText(t("lbl_bitrate"))
        self._sw_smooth_pacing.set_texts(t("sw_smooth_pacing"), t("sw_smooth_pacing_desc"))
        pacing_tip = t("sw_smooth_pacing_tooltip")
        self._sw_smooth_pacing.setToolTip(pacing_tip)
        self._sw_smooth_pacing.switch.setToolTip(pacing_tip)

        self._controls_card.set_title(t("behavior_card_title"))
        self._sw_borderless.set_texts(t("sw_borderless"), t("sw_borderless_desc"))
        self._sw_screen_off.set_texts(t("sw_screen_off"), t("sw_screen_off_desc"))
        screen_off_tip = t("sw_screen_off_tooltip")
        self._sw_screen_off.setToolTip(screen_off_tip)
        self._sw_screen_off.switch.setToolTip(screen_off_tip)
        self._sw_stay_awake.set_texts(t("sw_stay_awake"), t("sw_stay_awake_desc"))
        self._update_altsnap_copy()
        self.sync_window_geometry_indicator()

        self._corners_card.set_title(t("sw_rounded_corners"))
        self._corner_style_chips.set_option_text("custom", t("corner_style_custom"))
        self._corner_style_chips.set_option_text("native", t("corner_style_native"))
        self._sw_smooth_bezel.set_texts(t("sw_smooth_bezel"), t("sw_smooth_bezel_desc"))
        self._sw_window_glow.set_texts(t("sw_window_glow"), t("sw_window_glow_desc"))
        self._sync_corner_enabled_state(animate=False)

        self._start_btn.setText(t("btn_start_mirror"))
        self._stop_btn.setText(t("btn_stop_mirror"))
        self._shortcut_hint_label.setText(t("shortcut_hint_short"))

        self._render_devices()
        self._refresh_preset_highlight()
        self._update_footer_summary()

    # -------------------------------------------------------------- Internals
    def _update_altsnap_copy(self) -> None:
        t = self._i18n.t
        desc = t("sw_altsnap_desc") if self._altsnap_available else t("sw_altsnap_missing")
        self._sw_altsnap.set_texts(t("sw_altsnap"), desc)

    def _set_corners_card_opacity(self, target_opacity: float, animate: bool) -> None:
        if self._corners_opacity_anim is not None:
            self._corners_opacity_anim.stop()
            self._corners_opacity_anim.deleteLater()
            self._corners_opacity_anim = None

        existing = self._corners_card.graphicsEffect()
        if not animate:
            if target_opacity >= 0.999:
                self._corners_card.setGraphicsEffect(None)
            else:
                effect = existing if isinstance(existing, QGraphicsOpacityEffect) else QGraphicsOpacityEffect(self._corners_card)
                effect.setOpacity(target_opacity)
                if effect is not existing:
                    self._corners_card.setGraphicsEffect(effect)
            return

        if isinstance(existing, QGraphicsOpacityEffect):
            effect = existing
            start_opacity = float(effect.opacity())
        else:
            start_opacity = 1.0
            if abs(target_opacity - start_opacity) < 0.01:
                return
            effect = QGraphicsOpacityEffect(self._corners_card)
            effect.setOpacity(start_opacity)
            self._corners_card.setGraphicsEffect(effect)

        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(150)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.setStartValue(start_opacity)
        anim.setEndValue(target_opacity)
        if target_opacity >= 0.999:
            def _clear_when_full() -> None:
                self._corners_opacity_anim = None
                if self._sw_borderless.is_checked():
                    self._corners_card.setGraphicsEffect(None)
            anim.finished.connect(_clear_when_full)
        else:
            def _clear_ref() -> None:
                self._corners_opacity_anim = None
            anim.finished.connect(_clear_ref)
        self._corners_opacity_anim = anim
        anim.start()

    def _sync_corner_enabled_state(self, animate: bool = False) -> None:
        borderless = self._sw_borderless.is_checked()
        enabled = self._sw_rounded.isChecked()
        native = is_win11_or_newer() and self._config.corner_style == "native"

        if not borderless:
            self._sw_rounded.setEnabled(False)
            self._corner_controls.setEnabled(False)
            self._corner_slider.setEnabled(False)
            self._sw_smooth_bezel.setEnabled(False)
            self._sw_window_glow.setEnabled(False)
            self._corner_radius_pill.set_state(
                self._i18n.t("corner_borderless_only"),
                tone="neutral",
                show_dot=False,
            )
            self._corner_radius_pill.setVisible(True)
            self._set_corners_card_opacity(0.52, animate=animate)
            return

        self._sw_rounded.setEnabled(True)
        self._corner_controls.setEnabled(enabled)
        self._corner_slider.setEnabled(enabled and not native)
        self._sw_smooth_bezel.setEnabled(enabled and not native)
        self._sw_window_glow.setEnabled(True)
        self._corner_radius_pill.set_state(
            f"{int(self._corner_slider.value())} px",
            tone="blue",
            show_dot=False,
        )
        self._corner_radius_pill.setVisible(enabled and not native)
        self._set_corners_card_opacity(1.0, animate=animate)

    def _render_devices(self) -> None:
        t = self._i18n.t
        has_devices = len(self._devices) > 0
        self._start_btn.setEnabled(has_devices)

        self._device_combo.blockSignals(True)
        self._device_combo.clear()
        if has_devices:
            self._dev_dot.set_tone("emerald")
            self._device_combo.setEnabled(True)
            selected_idx = 0
            for idx, dev in enumerate(self._devices):
                self._device_combo.addItem(dev.friendly_model)
                if dev.serial == self._selected_serial:
                    selected_idx = idx
            self._device_combo.setCurrentIndex(selected_idx)
            self._selected_serial = self._devices[selected_idx].serial
            self._render_selected_device_badges(self._devices[selected_idx])
        else:
            placeholder = t("device_scanning") if self._is_scanning else t("device_none_title")
            self._device_combo.addItem(placeholder)
            self._device_combo.setEnabled(False)
            self._conn_type_pill.setVisible(False)
            self._screen_res_pill.setVisible(False)
            if self._is_scanning:
                self._dev_dot.set_tone("blue")
            elif self._unauth_count > 0 or self._offline_count > 0 or self._usb_hint.has_mobile_usb:
                self._dev_dot.set_tone("amber")
            else:
                self._dev_dot.set_tone("neutral")
        self._device_combo.blockSignals(False)

        # Contextual banner only when action is needed
        if self._unauth_count > 0:
            self._device_issue_banner.set_content(t("device_unauth_banner", count=self._unauth_count))
            self._device_issue_banner.setVisible(True)
        elif self._offline_count > 0:
            self._device_issue_banner.set_content(t("device_offline_banner", count=self._offline_count))
            self._device_issue_banner.setVisible(True)
        elif not has_devices and self._usb_hint.has_mobile_usb:
            names = ", ".join(self._usb_hint.device_names) or t("device_usb_generic_name")
            key = "device_usb_adb_hung_banner" if self._usb_hint.has_adb_interface else "device_usb_no_adb_banner"
            self._device_issue_banner.set_content(t(key, names=names))
            self._device_issue_banner.setVisible(True)
        else:
            self._device_issue_banner.setVisible(False)

        self._update_footer_summary()

    def _render_selected_device_badges(self, dev: DeviceInfo) -> None:
        if dev.is_wireless:
            self._conn_type_pill.set_state("Wi-Fi", tone="emerald", show_dot=False)
        else:
            self._conn_type_pill.set_state("USB", tone="blue", show_dot=False)
        self._conn_type_pill.setVisible(True)

        if dev.screen_size_text:
            self._screen_res_pill.set_state(dev.screen_size_text, tone="neutral", show_dot=False)
            self._screen_res_pill.setVisible(True)
        else:
            self._screen_res_pill.setVisible(False)

    def _refresh_preset_highlight(self) -> None:
        t = self._i18n.t
        active_key = "custom"
        norm_codec = normalize_codec(self._config.codec)

        if self._smart_rec is not None and (
            self._config.resolution == self._smart_rec.resolution
            and self._config.fps == self._smart_rec.fps
            and int(self._config.bitrate) == int(self._smart_rec.bitrate)
            and norm_codec == normalize_codec(self._smart_rec.codec)
        ):
            active_key = "smart"
        else:
            for key, profile in SCENE_PRESETS.items():
                if (
                    self._config.resolution == profile.resolution
                    and self._config.fps == profile.fps
                    and int(self._config.bitrate) == profile.bitrate
                    and norm_codec == normalize_codec(profile.codec)
                ):
                    active_key = key
                    break

        if active_key == "smart" and self._smart_rec is not None:
            self._preset_chips.set_selected("smart")
            self._preset_badge.set_state(
                f"{self._smart_rec.device_model} · {self._smart_rec.pc_ram}GB",
                tone="emerald",
                show_dot=True,
            )
        elif active_key in SCENE_PRESETS:
            self._preset_chips.set_selected(active_key)
            name_map = {
                "ultra_quality": t("preset_ultra"),
                "gaming": t("preset_gaming"),
                "low_latency": t("preset_low_latency"),
            }
            self._preset_badge.set_state(name_map[active_key], tone="blue", show_dot=False)
        else:
            self._preset_chips.set_selected(None)
            self._preset_badge.set_state(t("preset_custom_badge"), tone="neutral", show_dot=False)

    def _update_footer_summary(self, live_fps: float | None = None) -> None:
        dev = self.current_device()
        codec_short = codec_to_cli(self._config.codec).upper()
        res_short = self._config.resolution.split(" ", 1)[0]
        fps_short = self._config.fps.replace(" ", "")
        profile = f"{res_short} · {fps_short} · {codec_short} · {self._config.bitrate}M"

        if self._is_mirroring:
            self._dock_dot.set_tone("emerald")
            eff_fps = live_fps if live_fps is not None else self._last_live_fps
            fps_tag = ""
            if self._session_print_fps and eff_fps is not None:
                if eff_fps <= 0.05:
                    fps_tag = f" · {self._i18n.t('fps_static_footer')}"
                else:
                    fps_tag = f" · {eff_fps:.0f} FPS"
            dev_name = dev.friendly_model if dev else self._i18n.t("status_mirroring_badge")
            self._footer_summary_label.setText(f"{dev_name} · {profile}{fps_tag}")
        elif dev is not None:
            self._dock_dot.set_tone("blue")
            self._footer_summary_label.setText(f"{dev.friendly_model} · {profile}")
        else:
            self._dock_dot.set_tone("neutral")
            self._footer_summary_label.setText(f"{self._i18n.t('status_no_device_badge')} · {profile}")

    # --------------------------------------------------------------- Handlers
    def _on_device_combo_changed(self, index: int) -> None:
        if 0 <= index < len(self._devices):
            dev = self._devices[index]
            self._selected_serial = dev.serial
            self._render_selected_device_badges(dev)
            self._update_footer_summary()
            self.device_selected.emit(dev.serial)

    def _on_manual_param_changed(self, *_args) -> None:
        if self._syncing_ui:
            return
        self._config.resolution = self._res_combo.currentText()
        fps_key = self._fps_chips.current_key()
        if fps_key:
            self._config.fps = fps_key
        self._config.user_has_custom_settings = True
        self._refresh_preset_highlight()
        self._update_footer_summary()
        self.params_changed.emit()

    def _on_codec_changed(self, codec_key: str) -> None:
        if self._syncing_ui:
            return
        self._config.codec = codec_key
        self._config.user_has_custom_settings = True
        self._refresh_preset_highlight()
        self._update_footer_summary()
        if "AV1" in codec_key.upper():
            self.av1_selected_notice.emit()
        self.params_changed.emit()

    def _on_bitrate_changed(self, value: int) -> None:
        self._bitrate_pill.set_state(f"{value} Mbps")
        if self._syncing_ui:
            return
        self._config.bitrate = int(value)
        self._config.user_has_custom_settings = True
        self._refresh_preset_highlight()
        self._update_footer_summary()
        self.params_changed.emit()

    def _on_position_changed(self, pos_key: str) -> None:
        if self._syncing_ui:
            return
        self._config.window_position = pos_key
        # User explicitly selected a preset position: reset remembered (x, y) while keeping remembered size
        self._config.mirror_window_x = None
        self._config.mirror_window_y = None
        self._config.user_has_custom_settings = True
        self.sync_window_geometry_indicator()
        self.params_changed.emit()

    def _on_behavior_changed(self, _checked: bool) -> None:
        if self._syncing_ui:
            return
        was_screen_off = bool(self._config.screen_off)
        self._config.borderless = self._sw_borderless.is_checked()
        self._config.screen_off = self._sw_screen_off.is_checked()
        self._config.stay_awake = self._sw_stay_awake.is_checked()
        self._config.remember_window_geometry = self._sw_remember_geo.is_checked()
        self._config.smooth_video_pacing = self._sw_smooth_pacing.is_checked()
        self._config.user_has_custom_settings = True
        self._sync_corner_enabled_state(animate=True)
        self.sync_window_geometry_indicator()
        if not was_screen_off and self._config.screen_off:
            self.screen_off_enabled_notice.emit()
        self.params_changed.emit()

    def _on_altsnap_switch_toggled(self, checked: bool) -> None:
        if self._syncing_ui:
            return
        self._config.altsnap_enabled = checked
        self._config.user_has_custom_settings = True
        self.altsnap_toggled.emit(checked)
        self.params_changed.emit()

    def _on_rounded_changed(self, checked: bool) -> None:
        self._sync_corner_enabled_state()
        if self._syncing_ui:
            return
        self._config.rounded_corners = checked
        self._config.user_has_custom_settings = True
        self._emit_rounded_changed()
        self.params_changed.emit()

    def _on_corner_style_changed(self, style: str) -> None:
        if not self._syncing_ui:
            self._config.corner_style = style
            self._config.user_has_custom_settings = True
        self._sync_corner_enabled_state()
        if self._syncing_ui:
            return
        self._emit_rounded_changed()
        self.params_changed.emit()

    def _on_corner_radius_changed(self, value: int) -> None:
        if self._sw_borderless.is_checked():
            self._corner_radius_pill.set_state(f"{value} px", tone="blue", show_dot=False)
        if self._syncing_ui:
            return
        self._config.corner_radius = int(value)
        self._config.user_has_custom_settings = True
        self._emit_rounded_changed()
        self.params_changed.emit()

    def _on_smooth_bezel_changed(self, checked: bool) -> None:
        if self._syncing_ui:
            return
        self._config.smooth_bezel = checked
        self._config.user_has_custom_settings = True
        self._emit_rounded_changed()
        self.params_changed.emit()

    def _on_window_glow_changed(self, checked: bool) -> None:
        if self._syncing_ui:
            return
        self._config.window_glow = checked
        self._config.user_has_custom_settings = True
        self._emit_rounded_changed()
        self.params_changed.emit()

    def _emit_rounded_changed(self) -> None:
        style = self._config.corner_style if is_win11_or_newer() else "custom"
        self.rounded_corners_changed.emit(
            self._config.rounded_corners,
            int(self._config.corner_radius),
            style,
            self._config.smooth_bezel,
            self._config.window_glow,
        )
