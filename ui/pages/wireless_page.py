"""Wireless connection page: USB->TCP/IP wizard, manual IP:Port, active & saved history."""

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
    LineEdit,
    PrimaryPushButton,
    PushButton,
    SmoothScrollArea,
    TransparentToolButton,
)

from core.adb_manager import DeviceInfo
from core.i18n import I18n
from ui.components.cards import AppleCard, PageHeader, StatusDot


class WirelessPage(QWidget):
    """Card-based wireless ADB pairing, manual connect, and history management."""

    refresh_requested = Signal()
    wizard_requested = Signal(str)  # usb_serial
    manual_connect_requested = Signal(str)  # ip or ip:port
    disconnect_requested = Signal(str)  # serial
    disconnect_all_requested = Signal()
    delete_history_requested = Signal(str)  # address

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

        # Page header
        self._header = PageHeader("", "", content)
        self._refresh_btn = PushButton(FluentIcon.SYNC, "", content)
        self._refresh_btn.setFixedHeight(34)
        self._refresh_btn.clicked.connect(self.refresh_requested.emit)
        self._header.action_layout.addWidget(self._refresh_btn)
        layout.addWidget(self._header)

        # Card 1: One-click USB -> Wi-Fi wizard
        self._wizard_card = AppleCard("", FluentIcon.WIFI, content)

        steps_row = QHBoxLayout()
        steps_row.setSpacing(10)
        self._step_pills: list[tuple[QFrame, QLabel]] = []
        for _ in range(3):
            pill = QFrame(self._wizard_card)
            pill.setObjectName("StepPill")
            pill.setAttribute(Qt.WA_StyledBackground, True)
            pill.setProperty("stepState", "idle")
            pl = QHBoxLayout(pill)
            pl.setContentsMargins(12, 8, 12, 8)
            lbl = QLabel("", pill)
            lbl.setAlignment(Qt.AlignCenter)
            pl.addWidget(lbl)
            steps_row.addWidget(pill, 1)
            self._step_pills.append((pill, lbl))
        self._wizard_card.body_layout.addLayout(steps_row)

        usb_well = QFrame(self._wizard_card)
        usb_well.setObjectName("InnerWell")
        usb_well.setAttribute(Qt.WA_StyledBackground, True)
        usb_row = QHBoxLayout(usb_well)
        usb_row.setContentsMargins(14, 12, 14, 12)
        usb_row.setSpacing(12)

        self._usb_dot = StatusDot("neutral", size=8, parent=usb_well)
        usb_row.addWidget(self._usb_dot, 0, Qt.AlignVCenter)

        self._usb_status_label = QLabel("", usb_well)
        self._usb_status_label.setObjectName("RowDesc")
        self._usb_status_label.setWordWrap(True)
        usb_row.addWidget(self._usb_status_label, 1)

        self._wizard_btn = PrimaryPushButton(FluentIcon.CONNECT, "", usb_well)
        self._wizard_btn.setFixedHeight(36)
        self._wizard_btn.setEnabled(False)
        self._wizard_btn.clicked.connect(self._on_wizard_clicked)
        usb_row.addWidget(self._wizard_btn, 0, Qt.AlignVCenter)

        self._wizard_card.body_layout.addWidget(usb_well)
        layout.addWidget(self._wizard_card)

        # Card 2: Manual IP:Port quick connect
        self._manual_card = AppleCard("", FluentIcon.GLOBE, content)

        input_row = QHBoxLayout()
        input_row.setSpacing(10)
        self._ip_edit = LineEdit(self._manual_card)
        self._ip_edit.setText(initial_ip)
        self._ip_edit.setClearButtonEnabled(True)
        self._ip_edit.setMinimumHeight(36)
        self._ip_edit.returnPressed.connect(self._on_manual_connect_clicked)
        input_row.addWidget(self._ip_edit, 1)

        self._connect_btn = PrimaryPushButton(FluentIcon.CONNECT, "", self._manual_card)
        self._connect_btn.setFixedSize(118, 36)
        self._connect_btn.clicked.connect(self._on_manual_connect_clicked)
        input_row.addWidget(self._connect_btn)
        self._manual_card.body_layout.addLayout(input_row)

        self._manual_tip_label = QLabel("", self._manual_card)
        self._manual_tip_label.setObjectName("MutedCaption")
        self._manual_tip_label.setWordWrap(True)
        self._manual_card.body_layout.addWidget(self._manual_tip_label)
        layout.addWidget(self._manual_card)

        # Card 3: Active wireless devices
        self._connected_card = AppleCard("", FluentIcon.PHONE, content)
        self._disconnect_all_btn = PushButton(FluentIcon.CLOSE, "", self._connected_card)
        self._disconnect_all_btn.setFixedHeight(30)
        self._disconnect_all_btn.setVisible(False)
        self._disconnect_all_btn.clicked.connect(self.disconnect_all_requested.emit)
        self._connected_card.header_layout.addWidget(self._disconnect_all_btn)

        self._connected_list_layout = QVBoxLayout()
        self._connected_list_layout.setContentsMargins(0, 0, 0, 0)
        self._connected_list_layout.setSpacing(8)
        self._connected_card.body_layout.addLayout(self._connected_list_layout)
        layout.addWidget(self._connected_card)

        # Card 4: Saved wireless history
        self._history_card = AppleCard("", FluentIcon.DOCUMENT, content)
        self._history_list_layout = QVBoxLayout()
        self._history_list_layout.setContentsMargins(0, 0, 0, 0)
        self._history_list_layout.setSpacing(8)
        self._history_card.body_layout.addLayout(self._history_list_layout)
        layout.addWidget(self._history_card)

        layout.addStretch(1)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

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

        for idx, (pill, _lbl) in enumerate(self._step_pills, start=1):
            if succeeded:
                state = "done"
            elif running:
                if idx < current_step:
                    state = "done"
                elif idx == current_step:
                    state = "active"
                else:
                    state = "idle"
            else:
                state = "idle"
            pill.setProperty("stepState", state)
            pill.style().unpolish(pill)
            pill.style().polish(pill)

    def set_connecting_state(self, connecting: bool) -> None:
        self._connecting = connecting
        self._connect_btn.setEnabled(not connecting)

    def set_ip_text(self, ip_text: str) -> None:
        self._ip_edit.setText(ip_text)

    def retranslate_ui(self) -> None:
        t = self._i18n.t
        self._header.set_texts(t("wireless_title"), t("wireless_subtitle"))
        self._refresh_btn.setText(t("btn_refresh"))

        self._wizard_card.set_title(t("wizard_card_title"))
        step_keys = ("wizard_step_1", "wizard_step_2", "wizard_step_3")
        for (_, lbl), key in zip(self._step_pills, step_keys):
            lbl.setText(t(key))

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
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _render_connected_list(self) -> None:
        t = self._i18n.t
        self._clear_layout(self._connected_list_layout)
        self._disconnect_all_btn.setVisible(len(self._wireless_devices) > 0)

        if not self._wireless_devices:
            empty = QLabel(t("connected_wifi_empty"), self._connected_card)
            empty.setObjectName("MutedCaption")
            empty.setContentsMargins(4, 4, 4, 4)
            self._connected_list_layout.addWidget(empty)
            return

        for dev in self._wireless_devices:
            row = QFrame(self._connected_card)
            row.setObjectName("DeviceRow")
            row.setAttribute(Qt.WA_StyledBackground, True)
            rl = QHBoxLayout(row)
            rl.setContentsMargins(14, 10, 14, 10)
            rl.setSpacing(12)

            rl.addWidget(StatusDot("emerald", size=8, parent=row), 0, Qt.AlignVCenter)

            info_col = QVBoxLayout()
            info_col.setSpacing(2)
            name_lbl = QLabel(dev.friendly_model, row)
            name_lbl.setObjectName("RowTitle")
            info_col.addWidget(name_lbl)

            serial_lbl = QLabel(dev.serial, row)
            serial_lbl.setObjectName("MonoPath")
            info_col.addWidget(serial_lbl)
            rl.addLayout(info_col, 1)

            disc_btn = PushButton(FluentIcon.CLOSE, t("btn_disconnect"), row)
            disc_btn.setFixedHeight(32)
            disc_btn.clicked.connect(lambda _=False, s=dev.serial: self.disconnect_requested.emit(s))
            rl.addWidget(disc_btn, 0, Qt.AlignVCenter)

            self._connected_list_layout.addWidget(row)

    def _render_history_list(self) -> None:
        t = self._i18n.t
        self._clear_layout(self._history_list_layout)

        if not self._history:
            empty = QLabel(t("history_empty"), self._history_card)
            empty.setObjectName("MutedCaption")
            empty.setWordWrap(True)
            empty.setContentsMargins(4, 4, 4, 4)
            self._history_list_layout.addWidget(empty)
            return

        active_serials = {d.serial for d in self._wireless_devices}

        for entry in self._history:
            address = entry.get("address", "")
            name = entry.get("name", "")
            last_time = entry.get("last_connected", "")
            is_online = address in active_serials

            row = QFrame(self._history_card)
            row.setObjectName("DeviceRow")
            row.setAttribute(Qt.WA_StyledBackground, True)
            rl = QHBoxLayout(row)
            rl.setContentsMargins(14, 10, 14, 10)
            rl.setSpacing(12)

            rl.addWidget(StatusDot("emerald" if is_online else "neutral", size=8, parent=row), 0, Qt.AlignVCenter)

            info_col = QVBoxLayout()
            info_col.setSpacing(2)
            title_text = f"{name}  ·  {address}" if name else address
            title_lbl = QLabel(title_text, row)
            title_lbl.setObjectName("RowTitle")
            info_col.addWidget(title_lbl)

            if last_time:
                time_lbl = QLabel(t("history_last_seen", time=last_time), row)
                time_lbl.setObjectName("MutedCaption")
                info_col.addWidget(time_lbl)
            rl.addLayout(info_col, 1)

            reconn_btn = PushButton(FluentIcon.CONNECT, t("btn_reconnect"), row)
            reconn_btn.setFixedHeight(32)
            reconn_btn.clicked.connect(lambda _=False, addr=address: self.manual_connect_requested.emit(addr))
            rl.addWidget(reconn_btn, 0, Qt.AlignVCenter)

            del_btn = TransparentToolButton(FluentIcon.DELETE, row)
            del_btn.setFixedSize(32, 32)
            del_btn.setToolTip(t("btn_delete"))
            del_btn.clicked.connect(lambda _=False, addr=address: self.delete_history_requested.emit(addr))
            rl.addWidget(del_btn, 0, Qt.AlignVCenter)

            self._history_list_layout.addWidget(row)

    def _on_wizard_clicked(self) -> None:
        if self._usb_device is not None and not self._wizard_running:
            self.wizard_requested.emit(self._usb_device.serial)

    def _on_manual_connect_clicked(self) -> None:
        if not self._connecting:
            self.manual_connect_requested.emit(self._ip_edit.text().strip())
