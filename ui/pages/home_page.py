"""Home page: device status card, scene presets, video & encoding, behavior switches, sticky footer."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    ComboBox,
    FluentIcon,
    IconWidget,
    PrimaryPushButton,
    PushButton,
    Slider,
    SmoothScrollArea,
)

from core.adb_manager import DeviceInfo
from core.config import (
    AppConfig,
    BITRATE_MAX,
    BITRATE_MIN,
    CODEC_AV1,
    CODEC_H264,
    CODEC_H265,
    FPS_OPTIONS,
    POSITION_OPTIONS,
    RESOLUTION_OPTIONS,
    codec_to_cli,
    normalize_codec,
)
from core.hardware_advisor import SCENE_PRESETS, SmartRecommendation
from core.i18n import I18n
from ui.components.cards import (
    AppleCard,
    ChoiceChipGroup,
    HairlineDivider,
    InlineBanner,
    PageHeader,
    SliderScaleBar,
    StatusPill,
    SwitchSettingRow,
)


class HomePage(QWidget):
    """Primary mirroring configuration studio with pinned bottom launch bar."""

    refresh_requested = Signal()
    open_wireless_requested = Signal()
    open_guide_requested = Signal()
    device_selected = Signal(str)  # device serial
    preset_selected = Signal(str)  # smart | ultra_quality | gaming | low_latency
    params_changed = Signal()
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
        self._altsnap_available: bool = True
        self._smart_rec: SmartRecommendation | None = None
        self._offline_count: int = 0
        self._unauth_count: int = 0
        self._syncing_ui: bool = False

        self._build_ui()
        self.apply_config_to_ui(config)
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Smooth vertical scroll area for cards
        self._scroll = SmoothScrollArea(self)
        self._scroll.setObjectName("PageScrollArea")
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.NoFrame)

        content = QWidget()
        content.setObjectName("ScrollContent")
        content.setAttribute(Qt.WA_StyledBackground, True)
        self._content_layout = QVBoxLayout(content)
        self._content_layout.setContentsMargins(28, 24, 28, 24)
        self._content_layout.setSpacing(16)

        self._header = PageHeader("", "", content)
        self._content_layout.addWidget(self._header)

        self._build_device_card(content)
        self._build_preset_card(content)
        self._build_video_card(content)
        self._build_behavior_card(content)
        self._content_layout.addStretch(1)

        self._scroll.setWidget(content)
        root.addWidget(self._scroll, 1)

        # Pinned sticky action bar at the bottom
        self._build_sticky_footer(root)

    # ------------------------------------------------------------------ Cards
    def _build_device_card(self, parent: QWidget) -> None:
        self._device_card = AppleCard("", FluentIcon.PHONE, parent)

        self._device_status_pill = StatusPill("", tone="blue", show_dot=True, parent=self._device_card)
        self._device_card.header_layout.addWidget(self._device_status_pill)

        self._refresh_btn = PushButton(FluentIcon.SYNC, "", self._device_card)
        self._refresh_btn.setFixedHeight(32)
        self._refresh_btn.clicked.connect(self.refresh_requested.emit)
        self._device_card.header_layout.addWidget(self._refresh_btn)

        self._wireless_btn = PushButton(FluentIcon.WIFI, "", self._device_card)
        self._wireless_btn.setFixedHeight(32)
        self._wireless_btn.clicked.connect(self.open_wireless_requested.emit)
        self._device_card.header_layout.addWidget(self._wireless_btn)

        # Connected device summary well
        self._connected_box = QFrame(self._device_card)
        self._connected_box.setObjectName("InnerWell")
        self._connected_box.setAttribute(Qt.WA_StyledBackground, True)
        conn_layout = QVBoxLayout(self._connected_box)
        conn_layout.setContentsMargins(16, 14, 16, 14)
        conn_layout.setSpacing(10)

        top_info = QHBoxLayout()
        top_info.setSpacing(10)
        self._device_model_label = QLabel("", self._connected_box)
        self._device_model_label.setObjectName("CardTitle")
        top_info.addWidget(self._device_model_label)

        self._conn_type_pill = StatusPill("", tone="blue", show_dot=False, parent=self._connected_box)
        top_info.addWidget(self._conn_type_pill)

        self._screen_res_pill = StatusPill("", tone="neutral", show_dot=False, parent=self._connected_box)
        self._screen_res_pill.setVisible(False)
        top_info.addWidget(self._screen_res_pill)
        top_info.addStretch(1)

        self._device_serial_label = QLabel("", self._connected_box)
        self._device_serial_label.setObjectName("MonoPath")
        top_info.addWidget(self._device_serial_label)
        conn_layout.addLayout(top_info)

        self._device_combo = ComboBox(self._connected_box)
        self._device_combo.setMinimumHeight(34)
        self._device_combo.currentIndexChanged.connect(self._on_device_combo_changed)
        conn_layout.addWidget(self._device_combo)

        self._device_card.body_layout.addWidget(self._connected_box)

        # Minimalist empty state well (shown when 0 devices)
        self._empty_box = QFrame(self._device_card)
        self._empty_box.setObjectName("InnerWell")
        self._empty_box.setAttribute(Qt.WA_StyledBackground, True)
        empty_layout = QHBoxLayout(self._empty_box)
        empty_layout.setContentsMargins(18, 16, 18, 16)
        empty_layout.setSpacing(14)

        empty_icon = IconWidget(FluentIcon.PHONE, self._empty_box)
        empty_icon.setFixedSize(28, 28)
        empty_layout.addWidget(empty_icon, 0, Qt.AlignVCenter)

        empty_text_col = QVBoxLayout()
        empty_text_col.setSpacing(3)
        self._empty_title_label = QLabel("", self._empty_box)
        self._empty_title_label.setObjectName("RowTitle")
        empty_text_col.addWidget(self._empty_title_label)

        self._empty_desc_label = QLabel("", self._empty_box)
        self._empty_desc_label.setObjectName("RowDesc")
        self._empty_desc_label.setWordWrap(True)
        empty_text_col.addWidget(self._empty_desc_label)
        empty_layout.addLayout(empty_text_col, 1)

        self._empty_guide_btn = PushButton(FluentIcon.HELP, "", self._empty_box)
        self._empty_guide_btn.setFixedHeight(32)
        self._empty_guide_btn.clicked.connect(self.open_guide_requested.emit)
        empty_layout.addWidget(self._empty_guide_btn, 0, Qt.AlignVCenter)

        self._device_card.body_layout.addWidget(self._empty_box)

        # Attention banner for unauthorized / offline devices
        self._device_issue_banner = InlineBanner("", variant="warning", icon=FluentIcon.INFO, parent=self._device_card)
        self._device_issue_banner.setVisible(False)
        self._device_card.body_layout.addWidget(self._device_issue_banner)

        self._content_layout.addWidget(self._device_card)

    def _build_preset_card(self, parent: QWidget) -> None:
        self._preset_card = AppleCard("", FluentIcon.SPEED_HIGH, parent)

        self._preset_badge = StatusPill("", tone="neutral", show_dot=False, parent=self._preset_card)
        self._preset_card.header_layout.addWidget(self._preset_badge)

        self._preset_chips = ChoiceChipGroup(
            chip_style="pill",
            allow_none=True,
            equal_stretch=True,
            parent=self._preset_card,
        )
        self._preset_chips.add_option("smart", "", min_height=36)
        self._preset_chips.add_option("ultra_quality", "", min_height=36)
        self._preset_chips.add_option("gaming", "", min_height=36)
        self._preset_chips.add_option("low_latency", "", min_height=36)
        self._preset_chips.selection_changed.connect(self._on_preset_chip_clicked)
        self._preset_card.body_layout.addWidget(self._preset_chips)

        self._content_layout.addWidget(self._preset_card)

    def _build_video_card(self, parent: QWidget) -> None:
        self._video_card = AppleCard("", FluentIcon.VIDEO, parent)

        # Row 1: Max Resolution + Window Position
        top_row = QHBoxLayout()
        top_row.setSpacing(20)

        res_col = QVBoxLayout()
        res_col.setSpacing(6)
        self._res_label = QLabel("", self._video_card)
        self._res_label.setObjectName("RowTitle")
        res_col.addWidget(self._res_label)

        self._res_combo = ComboBox(self._video_card)
        self._res_combo.addItems(RESOLUTION_OPTIONS)
        self._res_combo.setMinimumHeight(34)
        self._res_combo.currentTextChanged.connect(self._on_manual_param_changed)
        res_col.addWidget(self._res_combo)

        self._res_desc = QLabel("", self._video_card)
        self._res_desc.setObjectName("MutedCaption")
        self._res_desc.setWordWrap(True)
        res_col.addWidget(self._res_desc)
        top_row.addLayout(res_col, 1)

        pos_col = QVBoxLayout()
        pos_col.setSpacing(6)
        self._pos_label = QLabel("", self._video_card)
        self._pos_label.setObjectName("RowTitle")
        pos_col.addWidget(self._pos_label)

        self._pos_chips = ChoiceChipGroup(chip_style="pill", equal_stretch=True, parent=self._video_card)
        for pos_key in POSITION_OPTIONS:
            self._pos_chips.add_option(pos_key, pos_key, min_height=34)
        self._pos_chips.selection_changed.connect(self._on_position_changed)
        pos_col.addWidget(self._pos_chips)
        pos_col.addStretch(1)
        top_row.addLayout(pos_col, 1)

        self._video_card.body_layout.addLayout(top_row)
        self._video_card.body_layout.addWidget(HairlineDivider(self._video_card))

        # Row 2: Max FPS pill group
        self._fps_label = QLabel("", self._video_card)
        self._fps_label.setObjectName("RowTitle")
        self._video_card.body_layout.addWidget(self._fps_label)

        self._fps_chips = ChoiceChipGroup(chip_style="pill", equal_stretch=True, parent=self._video_card)
        for fps_opt in reversed(FPS_OPTIONS):  # 30 -> 60 -> 90 -> 120 -> 144 -> 165
            self._fps_chips.add_option(fps_opt, fps_opt, min_height=34)
        self._fps_chips.selection_changed.connect(self._on_manual_param_changed)
        self._video_card.body_layout.addWidget(self._fps_chips)

        self._video_card.body_layout.addWidget(HairlineDivider(self._video_card))

        # Row 3: Video Codec cards + inline AV1 warning banner
        self._codec_label = QLabel("", self._video_card)
        self._codec_label.setObjectName("RowTitle")
        self._video_card.body_layout.addWidget(self._codec_label)

        self._codec_chips = ChoiceChipGroup(chip_style="card", equal_stretch=True, parent=self._video_card)
        self._codec_chips.add_option(CODEC_H265, "", min_height=54)
        self._codec_chips.add_option(CODEC_H264, "", min_height=54)
        self._codec_chips.add_option(CODEC_AV1, "", min_height=54)
        self._codec_chips.selection_changed.connect(self._on_codec_changed)
        self._video_card.body_layout.addWidget(self._codec_chips)

        self._av1_banner = InlineBanner("", variant="warning", icon=FluentIcon.INFO, parent=self._video_card)
        self._av1_banner.setVisible(False)
        self._video_card.body_layout.addWidget(self._av1_banner)

        self._video_card.body_layout.addWidget(HairlineDivider(self._video_card))

        # Row 4: Bitrate slider + live value pill
        bitrate_header = QHBoxLayout()
        bitrate_header.setSpacing(10)
        bitrate_titles = QVBoxLayout()
        bitrate_titles.setSpacing(2)
        self._bitrate_label = QLabel("", self._video_card)
        self._bitrate_label.setObjectName("RowTitle")
        bitrate_titles.addWidget(self._bitrate_label)
        self._bitrate_desc = QLabel("", self._video_card)
        self._bitrate_desc.setObjectName("MutedCaption")
        bitrate_titles.addWidget(self._bitrate_desc)
        bitrate_header.addLayout(bitrate_titles, 1)

        self._bitrate_pill = StatusPill("16 Mbps", tone="blue", show_dot=False, parent=self._video_card)
        bitrate_header.addWidget(self._bitrate_pill, 0, Qt.AlignVCenter)
        self._video_card.body_layout.addLayout(bitrate_header)

        self._bitrate_slider = Slider(Qt.Horizontal, self._video_card)
        self._bitrate_slider.setRange(BITRATE_MIN, BITRATE_MAX)
        self._bitrate_slider.setSingleStep(1)
        self._bitrate_slider.setPageStep(4)
        self._bitrate_slider.valueChanged.connect(self._on_bitrate_changed)
        self._video_card.body_layout.addWidget(self._bitrate_slider)

        self._bitrate_scale = SliderScaleBar(
            self._bitrate_slider,
            ticks=[4, 20, 40, 60, 80, 100],
            unit="Mbps",
            parent=self._video_card,
        )
        self._bitrate_scale.tick_clicked.connect(self._bitrate_slider.setValue)
        self._video_card.body_layout.addWidget(self._bitrate_scale)

        self._content_layout.addWidget(self._video_card)

    def _build_behavior_card(self, parent: QWidget) -> None:
        self._behavior_card = AppleCard("", FluentIcon.SETTING, parent)

        # 1. Borderless mode (Default True)
        self._sw_borderless = SwitchSettingRow(
            checked=True,
            banner_variant="info",
            banner_icon=FluentIcon.MOVE,
            parent=self._behavior_card,
        )
        self._sw_borderless.toggled.connect(self._on_behavior_changed)
        self._behavior_card.body_layout.addWidget(self._sw_borderless)
        self._behavior_card.body_layout.addWidget(HairlineDivider(self._behavior_card))

        # 2. Turn screen off on start
        self._sw_screen_off = SwitchSettingRow(
            checked=False,
            banner_variant="warning",
            banner_icon=FluentIcon.INFO,
            parent=self._behavior_card,
        )
        self._sw_screen_off.toggled.connect(self._on_behavior_changed)
        self._behavior_card.body_layout.addWidget(self._sw_screen_off)
        self._behavior_card.body_layout.addWidget(HairlineDivider(self._behavior_card))

        # 3. Stay awake
        self._sw_stay_awake = SwitchSettingRow(checked=True, parent=self._behavior_card)
        self._sw_stay_awake.toggled.connect(self._on_behavior_changed)
        self._behavior_card.body_layout.addWidget(self._sw_stay_awake)
        self._behavior_card.body_layout.addWidget(HairlineDivider(self._behavior_card))

        # 4. AltSnap drag assist
        self._sw_altsnap = SwitchSettingRow(checked=True, parent=self._behavior_card)
        self._sw_altsnap.toggled.connect(self._on_altsnap_switch_toggled)
        self._behavior_card.body_layout.addWidget(self._sw_altsnap)
        self._behavior_card.body_layout.addWidget(HairlineDivider(self._behavior_card))

        # 5. Switch to Monitor & Logs vs Pure Mirror Mode
        self._sw_show_log = SwitchSettingRow(checked=True, parent=self._behavior_card)
        self._sw_show_log.toggled.connect(self._on_behavior_changed)
        self._behavior_card.body_layout.addWidget(self._sw_show_log)
        self._behavior_card.body_layout.addWidget(HairlineDivider(self._behavior_card))

        # 6. Print live FPS
        self._sw_print_fps = SwitchSettingRow(checked=False, parent=self._behavior_card)
        self._sw_print_fps.toggled.connect(self._on_behavior_changed)
        self._behavior_card.body_layout.addWidget(self._sw_print_fps)
        self._behavior_card.body_layout.addWidget(HairlineDivider(self._behavior_card))

        # 7. Auto exit on mirror close
        self._sw_auto_exit = SwitchSettingRow(checked=False, parent=self._behavior_card)
        self._sw_auto_exit.toggled.connect(self._on_behavior_changed)
        self._behavior_card.body_layout.addWidget(self._sw_auto_exit)

        self._content_layout.addWidget(self._behavior_card)

    def _build_sticky_footer(self, root_layout: QVBoxLayout) -> None:
        self._footer = QFrame(self)
        self._footer.setObjectName("StickyActionBar")
        self._footer.setAttribute(Qt.WA_StyledBackground, True)

        footer_layout = QHBoxLayout(self._footer)
        footer_layout.setContentsMargins(28, 12, 28, 12)
        footer_layout.setSpacing(16)

        info_col = QVBoxLayout()
        info_col.setContentsMargins(0, 0, 0, 0)
        info_col.setSpacing(4)

        top_line = QHBoxLayout()
        top_line.setSpacing(10)
        self._footer_status_pill = StatusPill("", tone="neutral", show_dot=True, parent=self._footer)
        top_line.addWidget(self._footer_status_pill)

        self._footer_summary_label = QLabel("", self._footer)
        self._footer_summary_label.setObjectName("RowTitle")
        top_line.addWidget(self._footer_summary_label, 1)
        info_col.addLayout(top_line)

        self._shortcut_hint_label = QLabel("", self._footer)
        self._shortcut_hint_label.setObjectName("MutedCaption")
        info_col.addWidget(self._shortcut_hint_label)

        footer_layout.addLayout(info_col, 1)

        self._start_btn = PrimaryPushButton(FluentIcon.PLAY, "", self._footer)
        self._start_btn.setFixedSize(164, 42)
        self._start_btn.clicked.connect(self.start_mirror_requested.emit)
        footer_layout.addWidget(self._start_btn, 0, Qt.AlignVCenter)

        self._stop_btn = QPushButton("", self._footer)
        self._stop_btn.setObjectName("DangerButton")
        self._stop_btn.setCursor(Qt.PointingHandCursor)
        self._stop_btn.setFixedSize(164, 42)
        self._stop_btn.setVisible(False)
        self._stop_btn.clicked.connect(self.stop_mirror_requested.emit)
        footer_layout.addWidget(self._stop_btn, 0, Qt.AlignVCenter)

        root_layout.addWidget(self._footer, 0)

    # ------------------------------------------------------------ State & API
    def apply_config_to_ui(self, config: AppConfig) -> None:
        """Synchronize all Home page controls from AppConfig without emitting change loops."""
        self._syncing_ui = True
        try:
            self._config = config
            idx = self._res_combo.findText(config.resolution)
            if idx >= 0:
                self._res_combo.setCurrentIndex(idx)
            self._fps_chips.set_selected(config.fps)
            norm_codec = normalize_codec(config.codec)
            self._codec_chips.set_selected(norm_codec)
            self._av1_banner.setVisible("AV1" in norm_codec.upper())
            self._bitrate_slider.setValue(int(config.bitrate))
            self._bitrate_scale.set_current_value(int(config.bitrate))
            self._bitrate_pill.set_state(f"{int(config.bitrate)} Mbps")
            self._pos_chips.set_selected(config.window_position)

            self._sw_borderless.set_checked(config.borderless, block_signals=True)
            self._sw_borderless.set_banner_visible(config.borderless)

            self._sw_screen_off.set_checked(config.screen_off, block_signals=True)
            self._sw_screen_off.set_banner_visible(config.screen_off)

            self._sw_stay_awake.set_checked(config.stay_awake, block_signals=True)
            self._sw_altsnap.set_checked(
                config.altsnap_enabled and self._altsnap_available,
                block_signals=True,
            )
            self._sw_show_log.set_checked(config.show_log_on_start, block_signals=True)
            self._sw_print_fps.set_checked(config.print_fps, block_signals=True)
            self._sw_auto_exit.set_checked(config.auto_exit_on_close, block_signals=True)
        finally:
            self._syncing_ui = False

        self._refresh_preset_highlight()
        self._update_footer_summary()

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
        if scanning:
            self._device_status_pill.set_state(self._i18n.t("device_status_scanning"), tone="blue", show_dot=True)

    def set_devices(
        self,
        devices: list[DeviceInfo],
        selected_serial: str,
        offline_count: int = 0,
        unauth_count: int = 0,
    ) -> None:
        self._is_scanning = False
        self._refresh_btn.setEnabled(True)
        self._devices = list(devices)
        self._selected_serial = selected_serial
        self._offline_count = offline_count
        self._unauth_count = unauth_count
        self._render_devices()

    def set_smart_recommendation(self, rec: SmartRecommendation | None, active: bool = False) -> None:
        self._smart_rec = rec
        if rec is not None and active:
            self._preset_chips.set_selected("smart")
            self._preset_badge.set_state(
                self._i18n.t("auto_config_badge", model=rec.device_model, ram=rec.pc_ram),
                tone="emerald",
                show_dot=True,
            )
        else:
            self._refresh_preset_highlight()

    def set_mirroring_state(self, running: bool, live_fps: float | None = None) -> None:
        self._is_mirroring = running
        self._start_btn.setVisible(not running)
        self._stop_btn.setVisible(running)
        self._update_footer_summary(live_fps=live_fps)

    def current_device(self) -> DeviceInfo | None:
        for dev in self._devices:
            if dev.serial == self._selected_serial:
                return dev
        return self._devices[0] if self._devices else None

    def retranslate_ui(self) -> None:
        t = self._i18n.t
        self._header.set_texts(t("home_title"), t("home_subtitle"))

        self._device_card.set_title(t("device_card_title"))
        self._refresh_btn.setText(t("btn_refresh"))
        self._wireless_btn.setText(t("btn_wireless"))
        self._empty_title_label.setText(t("device_none_title"))
        self._empty_desc_label.setText(t("device_none_desc"))
        self._empty_guide_btn.setText(t("btn_guide"))

        self._preset_card.set_title(t("preset_card_title"))
        self._preset_chips.set_option_text("smart", t("preset_smart"))
        self._preset_chips.set_option_text("ultra_quality", t("preset_ultra"))
        self._preset_chips.set_option_text("gaming", t("preset_gaming"))
        self._preset_chips.set_option_text("low_latency", t("preset_low_latency"))

        self._video_card.set_title(t("video_card_title"))
        self._res_label.setText(t("lbl_resolution"))
        self._res_desc.setText(t("lbl_resolution_desc"))
        self._pos_label.setText(t("lbl_position"))
        self._pos_chips.set_option_text("center", t("pos_center"))
        self._pos_chips.set_option_text("top-left", t("pos_top_left"))
        self._pos_chips.set_option_text("top-right", t("pos_top_right"))
        self._fps_label.setText(t("lbl_fps"))
        self._codec_label.setText(t("lbl_codec"))
        self._codec_chips.set_option_text(CODEC_H265, f"{t('codec_h265_title')}\n{t('codec_h265_sub')}")
        self._codec_chips.set_option_text(CODEC_H264, f"{t('codec_h264_title')}\n{t('codec_h264_sub')}")
        self._codec_chips.set_option_text(CODEC_AV1, f"{t('codec_av1_title')}\n{t('codec_av1_sub')}")
        self._av1_banner.set_content(t("av1_warning_text"), title=t("av1_warning_title"))
        self._bitrate_label.setText(t("lbl_bitrate"))
        self._bitrate_desc.setText(t("lbl_bitrate_desc"))

        self._behavior_card.set_title(t("behavior_card_title"))
        self._sw_borderless.set_texts(t("sw_borderless"), t("sw_borderless_desc"), t("borderless_tip"))
        self._sw_screen_off.set_texts(t("sw_screen_off"), t("sw_screen_off_desc"), t("screen_off_warning"))
        self._sw_stay_awake.set_texts(t("sw_stay_awake"), t("sw_stay_awake_desc"))
        self._update_altsnap_copy()
        self._sw_show_log.set_texts(t("sw_show_log"), t("sw_show_log_desc"))
        self._sw_print_fps.set_texts(t("sw_print_fps"), t("sw_print_fps_desc"))
        self._sw_auto_exit.set_texts(t("sw_auto_exit"), t("sw_auto_exit_desc"))

        self._start_btn.setText(t("btn_start_mirror"))
        self._stop_btn.setText(f"■  {t('btn_stop_mirror')}")
        self._shortcut_hint_label.setText(t("shortcut_hint_short"))

        self._render_devices()
        self._refresh_preset_highlight()
        self._update_footer_summary()

    # -------------------------------------------------------------- Internals
    def _update_altsnap_copy(self) -> None:
        t = self._i18n.t
        desc = t("sw_altsnap_desc") if self._altsnap_available else t("sw_altsnap_missing")
        self._sw_altsnap.set_texts(t("sw_altsnap"), desc)

    def _render_devices(self) -> None:
        t = self._i18n.t
        has_devices = len(self._devices) > 0
        self._connected_box.setVisible(has_devices)
        self._empty_box.setVisible(not has_devices)
        self._start_btn.setEnabled(has_devices)

        if has_devices:
            self._device_status_pill.set_state(t("device_status_ready"), tone="emerald", show_dot=True)
            self._device_combo.blockSignals(True)
            self._device_combo.clear()
            wireless_suffix = t("device_wireless_suffix")
            selected_idx = 0
            for idx, dev in enumerate(self._devices):
                self._device_combo.addItem(dev.display_name(wireless_suffix))
                if dev.serial == self._selected_serial:
                    selected_idx = idx
            self._device_combo.setCurrentIndex(selected_idx)
            self._device_combo.blockSignals(False)
            self._selected_serial = self._devices[selected_idx].serial
            self._render_selected_device_badges(self._devices[selected_idx])
        else:
            if self._is_scanning:
                self._device_status_pill.set_state(t("device_status_scanning"), tone="blue", show_dot=True)
            elif self._unauth_count > 0 or self._offline_count > 0:
                self._device_status_pill.set_state(t("device_status_issue"), tone="amber", show_dot=True)
            else:
                self._device_status_pill.set_state(t("device_status_none"), tone="neutral", show_dot=True)

        # Unauthorized / offline attention banner
        if self._unauth_count > 0:
            self._device_issue_banner.set_content(t("device_unauth_banner", count=self._unauth_count))
            self._device_issue_banner.setVisible(True)
        elif self._offline_count > 0:
            self._device_issue_banner.set_content(t("device_offline_banner", count=self._offline_count))
            self._device_issue_banner.setVisible(True)
        else:
            self._device_issue_banner.setVisible(False)

        self._update_footer_summary()

    def _render_selected_device_badges(self, dev: DeviceInfo) -> None:
        t = self._i18n.t
        self._device_model_label.setText(dev.friendly_model)
        self._device_serial_label.setText(dev.serial)
        if dev.is_wireless:
            self._conn_type_pill.set_state(t("device_badge_wifi"), tone="emerald", show_dot=False)
        else:
            self._conn_type_pill.set_state(t("device_badge_usb"), tone="blue", show_dot=False)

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
                t("auto_config_badge", model=self._smart_rec.device_model, ram=self._smart_rec.pc_ram),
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
        t = self._i18n.t
        dev = self.current_device()
        codec_short = codec_to_cli(self._config.codec).upper()
        profile = f"{self._config.resolution} · {self._config.fps} · {codec_short} · {self._config.bitrate}M"

        if self._is_mirroring:
            badge_text = t("status_mirroring_badge")
            if live_fps is not None:
                badge_text = f"{badge_text} · {live_fps:.0f} fps"
            self._footer_status_pill.set_state(badge_text, tone="emerald", show_dot=True)
            dev_name = dev.friendly_model if dev else ""
            self._footer_summary_label.setText(f"{dev_name} · {profile}" if dev_name else profile)
        elif dev is not None:
            self._footer_status_pill.set_state(t("status_ready_badge"), tone="blue", show_dot=True)
            self._footer_summary_label.setText(f"{dev.friendly_model} · {profile}")
        else:
            self._footer_status_pill.set_state(t("status_no_device_badge"), tone="neutral", show_dot=True)
            self._footer_summary_label.setText(profile)

    # --------------------------------------------------------------- Handlers
    def _on_device_combo_changed(self, index: int) -> None:
        if 0 <= index < len(self._devices):
            dev = self._devices[index]
            self._selected_serial = dev.serial
            self._render_selected_device_badges(dev)
            self._update_footer_summary()
            self.device_selected.emit(dev.serial)

    def _on_preset_chip_clicked(self, key: str) -> None:
        self.preset_selected.emit(key)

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
        self._av1_banner.setVisible("AV1" in codec_key.upper())
        self._refresh_preset_highlight()
        self._update_footer_summary()
        self.params_changed.emit()

    def _on_bitrate_changed(self, value: int) -> None:
        self._bitrate_pill.set_state(f"{value} Mbps")
        self._bitrate_scale.set_current_value(int(value))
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
        self.params_changed.emit()

    def _on_behavior_changed(self, _checked: bool) -> None:
        if self._syncing_ui:
            return
        self._config.borderless = self._sw_borderless.is_checked()
        self._sw_borderless.set_banner_visible(self._config.borderless)

        self._config.screen_off = self._sw_screen_off.is_checked()
        self._sw_screen_off.set_banner_visible(self._config.screen_off)

        self._config.stay_awake = self._sw_stay_awake.is_checked()
        self._config.show_log_on_start = self._sw_show_log.is_checked()
        self._config.print_fps = self._sw_print_fps.is_checked()
        self._config.auto_exit_on_close = self._sw_auto_exit.is_checked()
        self.params_changed.emit()

    def _on_altsnap_switch_toggled(self, checked: bool) -> None:
        if self._syncing_ui:
            return
        self._config.altsnap_enabled = checked
        self.altsnap_toggled.emit(checked)
        self.params_changed.emit()
