"""Dual-column Bento Wireless page: clean stepper wizard + manual connect + online/history lists."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    FluentIcon,
    IconWidget,
    LineEdit,
    PushButton,
    SmoothScrollArea,
    TransparentToolButton,
)

from core.adb_manager import DeviceInfo
from core.i18n import I18n
from ui.components.cards import (
    AppleCard,
    ApplePrimaryButton,
    StatusDot,
    StepProgressBar,
)


class WirelessPage(QWidget):
    """Balanced 52:48 Bento wireless pairing & history management page."""

    refresh_requested = Signal()
    wizard_requested = Signal(str)
    manual_connect_requested = Signal(str)
    disconnect_requested = Signal(str)
    disconnect_all_requested = Signal()
    delete_history_requested = Signal(str)

    def __init__(self, i18n: I18n, initial_ip: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PageRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._i18n = i18n
        self._usb_device: DeviceInfo | None = None
        self._wireless_devices: list[DeviceInfo] = []
        self._history: list[dict[str, str]] = []
        self._wizard_running = False
        self._connecting = False

        self._build_ui(initial_ip)
        self.retranslate_ui()

    def _build_ui(self, initial_ip: str) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(12)

        # Left column (52%): One-Click Wizard + Manual IP:Port Connect
        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(12)

        self._wizard_card = AppleCard("", FluentIcon.WIFI, compact=False, parent=self)

        self._stepper = StepProgressBar(["", "", ""], parent=self._wizard_card)
        self._wizard_card.body_layout.addWidget(self._stepper)

        usb_well = QFrame(self._wizard_card)
        usb_well.setObjectName("InnerWell")
        usb_well.setAttribute(Qt.WA_StyledBackground, True)
        usb_row = QHBoxLayout(usb_well)
        usb_row.setContentsMargins(12, 10, 12, 10)
        usb_row.setSpacing(10)

        self._usb_dot = StatusDot("neutral", size=8, parent=usb_well)
        usb_row.addWidget(self._usb_dot, 0, Qt.AlignVCenter)

        self._usb_status_label = QLabel("", usb_well)
        self._usb_status_label.setObjectName("RowDesc")
        self._usb_status_label.setWordWrap(True)
        usb_row.addWidget(self._usb_status_label, 1)
        self._wizard_card.body_layout.addWidget(usb_well)

        self._wizard_btn = ApplePrimaryButton(FluentIcon.CONNECT, "", parent=self._wizard_card)
        self._wizard_btn.setFixedHeight(36)
        self._wizard_btn.setEnabled(False)
        self._wizard_btn.clicked.connect(self._on_wizard_clicked)
        self._wizard_card.body_layout.addWidget(self._wizard_btn)

        left_col.addWidget(self._wizard_card)

        self._manual_card = AppleCard("", FluentIcon.GLOBE, compact=False, parent=self)
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self._ip_edit = LineEdit(self._manual_card)
        self._ip_edit.setText(initial_ip)
        self._ip_edit.setClearButtonEnabled(True)
        self._ip_edit.setFixedHeight(34)
        self._ip_edit.returnPressed.connect(self._on_manual_connect_clicked)
        input_row.addWidget(self._ip_edit, 1)

        self._connect_btn = ApplePrimaryButton(FluentIcon.CONNECT, "", parent=self._manual_card)
        self._connect_btn.setFixedSize(96, 34)
        self._connect_btn.clicked.connect(self._on_manual_connect_clicked)
        input_row.addWidget(self._connect_btn)
        self._manual_card.body_layout.addLayout(input_row)

        self._manual_tip_label = QLabel("", self._manual_card)
        self._manual_tip_label.setObjectName("MutedCaption")
        self._manual_tip_label.setWordWrap(True)
        self._manual_card.body_layout.addWidget(self._manual_tip_label)

        left_col.addWidget(self._manual_card)
        left_col.addStretch(1)
        root.addLayout(left_col, 52)

        # Right column (48%): Active Wireless Devices + Saved History
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(12)

        self._connected_card = AppleCard("", FluentIcon.PHONE, compact=False, parent=self)
        self._refresh_btn = TransparentToolButton(FluentIcon.SYNC, self._connected_card)
        self._refresh_btn.setFixedSize(28, 28)
        self._refresh_btn.clicked.connect(self.refresh_requested.emit)
        self._connected_card.header_layout.addWidget(self._refresh_btn)

        self._disconnect_all_btn = PushButton(FluentIcon.CLOSE, "", self._connected_card)
        self._disconnect_all_btn.setFixedHeight(28)
        self._disconnect_all_btn.setVisible(False)
        self._disconnect_all_btn.clicked.connect(self.disconnect_all_requested.emit)
        self._connected_card.header_layout.addWidget(self._disconnect_all_btn)

        self._connected_list_layout = QVBoxLayout()
        self._connected_list_layout.setContentsMargins(0, 0, 0, 0)
        self._connected_list_layout.setSpacing(6)
        self._connected_card.body_layout.addLayout(self._connected_list_layout)
        right_col.addWidget(self._connected_card)

        self._history_card = AppleCard("", FluentIcon.DOCUMENT, compact=False, parent=self)
        history_scroll = SmoothScrollArea(self._history_card)
        history_scroll.setObjectName("PageScrollArea")
        history_scroll.setWidgetResizable(True)
        history_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        history_scroll.setFrameShape(QFrame.NoFrame)

        history_inner = QWidget()
        history_inner.setObjectName("ScrollContent")
        history_inner.setAutoFillBackground(False)
        self._history_list_layout = QVBoxLayout(history_inner)
        self._history_list_layout.setContentsMargins(0, 0, 2, 0)
        self._history_list_layout.setSpacing(6)
        self._history_list_layout.addStretch(1)
        history_scroll.setWidget(history_inner)
        history_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        history_scroll.viewport().setAutoFillBackground(False)
        history_scroll.viewport().setStyleSheet("background: transparent;")

        self._history_card.body_layout.addWidget(history_scroll, 1)
        right_col.addWidget(self._history_card, 1)

        root.addLayout(right_col, 48)

    # ------------------------------------------------------------ Public API
    def set_devices_and_history(
        self,
        devices: list[DeviceInfo],
        history: list[dict[str, str]],
        last_ip: str = "",
    ) -> None:
        self._usb_device = next((d for d in devices if not d.is_wireless), None)
        self._wireless_devices = [d for d in devices if d.is_wireless]
        self._history = list(history)

        if last_ip and not self._ip_edit.text().strip():
            self._ip_edit.setText(last_ip)

        self._render_usb_status()
        self._render_connected_list()
        self._render_history_list()

    def set_wizard_state(self, running: bool, current_step: int = 0, succeeded: bool = False) -> None:
        self._wizard_running = running
        self._render_usb_status()
        self._stepper.set_progress(current_step=current_step if running else 0, all_done=succeeded)

    def set_connecting_state(self, connecting: bool) -> None:
        self._connecting = connecting
        self._connect_btn.setEnabled(not connecting)

    def set_ip_text(self, ip_text: str) -> None:
        self._ip_edit.setText(ip_text)

    def retranslate_ui(self) -> None:
        t = self._i18n.t
        self._refresh_btn.setToolTip(t("btn_refresh"))
        self._wizard_card.set_title(t("wizard_card_title"))
        self._stepper.set_labels([t("wizard_step_1"), t("wizard_step_2"), t("wizard_step_3")])

        self._manual_card.set_title(t("manual_card_title"))
        self._ip_edit.setPlaceholderText(t("manual_ip_placeholder"))
        self._connect_btn.setText(t("btn_connect"))
        self._manual_tip_label.setText(t("manual_ip_tip"))

        self._connected_card.set_title(t("connected_wifi_title"))
        self._disconnect_all_btn.setText(t("btn_disconnect_all"))
        self._history_card.set_title(t("history_card_title"))

        self._render_usb_status()
        self._render_connected_list()
        self._render_history_list()

    # -------------------------------------------------------------- Internals
    def _render_usb_status(self) -> None:
        t = self._i18n.t
        if self._usb_device is not None:
            self._usb_dot.set_tone("emerald")
            self._usb_status_label.setText(
                t("wizard_usb_found", device=f"{self._usb_device.friendly_model} ({self._usb_device.serial})")
            )
            self._wizard_btn.setEnabled(not self._wizard_running)
        else:
            self._usb_dot.set_tone("neutral")
            self._usb_status_label.setText(t("wizard_usb_none"))
            self._wizard_btn.setEnabled(False)

        self._wizard_btn.setText(t("wizard_btn_running") if self._wizard_running else t("wizard_btn_start"))

    @staticmethod
    def _clear_layout(layout: QVBoxLayout, keep_trailing_stretch: bool = False) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if keep_trailing_stretch:
            layout.addStretch(1)

    def _build_empty_row(self, text: str, parent: QWidget) -> QWidget:
        box = QWidget(parent)
        row = QHBoxLayout(box)
        row.setContentsMargins(4, 6, 4, 6)
        row.setSpacing(8)
        icon = IconWidget(FluentIcon.WIFI, box)
        icon.setFixedSize(15, 15)
        row.addWidget(icon, 0, Qt.AlignVCenter)
        lbl = QLabel(text, box)
        lbl.setObjectName("MutedCaption")
        lbl.setWordWrap(True)
        row.addWidget(lbl, 1)
        return box

    def _render_connected_list(self) -> None:
        t = self._i18n.t
        self._clear_layout(self._connected_list_layout)
        self._disconnect_all_btn.setVisible(len(self._wireless_devices) > 0)

        if not self._wireless_devices:
            self._connected_list_layout.addWidget(self._build_empty_row(t("connected_wifi_empty"), self._connected_card))
            return

        for dev in self._wireless_devices:
            row = QFrame(self._connected_card)
            row.setObjectName("DeviceRow")
            row.setAttribute(Qt.WA_StyledBackground, True)
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 8, 10, 8)
            rl.setSpacing(8)

            rl.addWidget(StatusDot("emerald", size=7, parent=row), 0, Qt.AlignVCenter)

            info_col = QVBoxLayout()
            info_col.setSpacing(1)
            name_lbl = QLabel(dev.friendly_model, row)
            name_lbl.setObjectName("RowTitle")
            info_col.addWidget(name_lbl)

            serial_lbl = QLabel(dev.serial, row)
            serial_lbl.setObjectName("MonoPath")
            info_col.addWidget(serial_lbl)
            rl.addLayout(info_col, 1)

            disc_btn = PushButton(FluentIcon.CLOSE, t("btn_disconnect"), row)
            disc_btn.setFixedHeight(28)
            disc_btn.clicked.connect(lambda _=False, s=dev.serial: self.disconnect_requested.emit(s))
            rl.addWidget(disc_btn, 0, Qt.AlignVCenter)

            self._connected_list_layout.addWidget(row)

    def _render_history_list(self) -> None:
        t = self._i18n.t
        self._clear_layout(self._history_list_layout, keep_trailing_stretch=True)

        if not self._history:
            self._history_list_layout.insertWidget(0, self._build_empty_row(t("history_empty"), self._history_card))
            return

        active_serials = {d.serial for d in self._wireless_devices}

        for idx, entry in enumerate(self._history):
            address = entry.get("address", "")
            name = entry.get("name", "")
            last_time = entry.get("last_connected", "")
            is_online = address in active_serials

            row = QFrame(self._history_card)
            row.setObjectName("DeviceRow")
            row.setAttribute(Qt.WA_StyledBackground, True)
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 8, 8, 8)
            rl.setSpacing(8)

            rl.addWidget(StatusDot("emerald" if is_online else "neutral", size=7, parent=row), 0, Qt.AlignVCenter)

            info_col = QVBoxLayout()
            info_col.setSpacing(1)
            title_lbl = QLabel(name or address, row)
            title_lbl.setObjectName("RowTitle")
            info_col.addWidget(title_lbl)

            sub_text = address if name else (t("history_last_seen", time=last_time) if last_time else "")
            if sub_text:
                sub_lbl = QLabel(sub_text, row)
                sub_lbl.setObjectName("MonoPath" if name else "MutedCaption")
                info_col.addWidget(sub_lbl)
            rl.addLayout(info_col, 1)

            reconn_btn = PushButton(FluentIcon.CONNECT, t("btn_reconnect"), row)
            reconn_btn.setFixedHeight(28)
            reconn_btn.clicked.connect(lambda _=False, addr=address: self.manual_connect_requested.emit(addr))
            rl.addWidget(reconn_btn, 0, Qt.AlignVCenter)

            del_btn = TransparentToolButton(FluentIcon.DELETE, row)
            del_btn.setFixedSize(28, 28)
            del_btn.setToolTip(t("btn_delete"))
            del_btn.clicked.connect(lambda _=False, addr=address: self.delete_history_requested.emit(addr))
            rl.addWidget(del_btn, 0, Qt.AlignVCenter)

            self._history_list_layout.insertWidget(idx, row)

    def _on_wizard_clicked(self) -> None:
        if self._usb_device is not None and not self._wizard_running:
            self.wizard_requested.emit(self._usb_device.serial)

    def _on_manual_connect_clicked(self) -> None:
        if not self._connecting:
            self.manual_connect_requested.emit(self._ip_edit.text().strip())
