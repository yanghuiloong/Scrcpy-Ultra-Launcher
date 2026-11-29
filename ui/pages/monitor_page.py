"""Monitor & Logs page: live session telemetry, colored monospace console, copy/clear/stop."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import CheckBox, FluentIcon, PrimaryPushButton, PushButton

from core.i18n import I18n
from ui.components.cards import AppleCard, MetricTile, PageHeader
from ui.styles.theme_qss import current_palette

MAX_LOG_BUFFER = 2500


class MonitorPage(QWidget):
    """Real-time mirroring telemetry and color-coded console log viewer."""

    back_to_home_requested = Signal()
    start_mirror_requested = Signal()
    stop_mirror_requested = Signal()
    logs_copied = Signal()
    logs_cleared = Signal()

    def __init__(self, i18n: I18n, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PageRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._i18n = i18n
        self._is_running = False
        self._print_fps_enabled = False
        self._start_ts: float = 0.0
        self._last_fps: float | None = None
        self._active_profile: str = "--"
        self._active_device: str = ""
        self._log_buffer: list[str] = []

        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(1000)
        self._elapsed_timer.timeout.connect(self._update_elapsed_display)

        self._build_ui()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)

        # Page header with quick return & Start/Stop button
        self._header = PageHeader("", "", self)
        self._back_btn = PushButton(FluentIcon.HOME, "", self)
        self._back_btn.setFixedHeight(34)
        self._back_btn.clicked.connect(self.back_to_home_requested.emit)
        self._header.action_layout.addWidget(self._back_btn)

        self._start_btn = PrimaryPushButton(FluentIcon.PLAY, "", self)
        self._start_btn.setFixedHeight(34)
        self._start_btn.clicked.connect(self.start_mirror_requested.emit)
        self._header.action_layout.addWidget(self._start_btn)

        self._stop_btn = QPushButton("", self)
        self._stop_btn.setObjectName("DangerButton")
        self._stop_btn.setCursor(Qt.PointingHandCursor)
        self._stop_btn.setFixedHeight(34)
        self._stop_btn.setVisible(False)
        self._stop_btn.clicked.connect(self.stop_mirror_requested.emit)
        self._header.action_layout.addWidget(self._stop_btn)
        root.addWidget(self._header)

        # Compact status overview metrics row
        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(12)

        self._status_tile = MetricTile("", "--", "", self)
        self._fps_tile = MetricTile("", "--", "", self)
        self._profile_tile = MetricTile("", "--", "", self)
        self._profile_tile.value_label.setStyleSheet("font-size: 14px; font-weight: 600;")

        metrics_row.addWidget(self._status_tile, 1)
        metrics_row.addWidget(self._fps_tile, 1)
        metrics_row.addWidget(self._profile_tile, 2)
        root.addLayout(metrics_row)

        # Console card (fills remaining vertical space)
        self._console_card = AppleCard("", FluentIcon.COMMAND_PROMPT, self)

        self._auto_scroll_cb = CheckBox("", self._console_card)
        self._auto_scroll_cb.setChecked(True)
        self._console_card.header_layout.addWidget(self._auto_scroll_cb)

        self._copy_btn = PushButton(FluentIcon.COPY, "", self._console_card)
        self._copy_btn.setFixedHeight(30)
        self._copy_btn.clicked.connect(self._on_copy_logs)
        self._console_card.header_layout.addWidget(self._copy_btn)

        self._clear_btn = PushButton(FluentIcon.DELETE, "", self._console_card)
        self._clear_btn.setFixedHeight(30)
        self._clear_btn.clicked.connect(self._on_clear_logs)
        self._console_card.header_layout.addWidget(self._clear_btn)

        self._console = QPlainTextEdit(self._console_card)
        self._console.setObjectName("LogConsole")
        self._console.setReadOnly(True)
        self._console.setMaximumBlockCount(MAX_LOG_BUFFER)
        self._console.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self._console_card.body_layout.addWidget(self._console, 1)

        root.addWidget(self._console_card, 1)

    # ------------------------------------------------------------ Public API
    def append_log(self, text: str) -> None:
        """Append one or multiple log lines with semantic level coloring."""
        for line in text.splitlines():
            self._log_buffer.append(line)
            if len(self._log_buffer) > MAX_LOG_BUFFER:
                self._log_buffer = self._log_buffer[-MAX_LOG_BUFFER:]
            self._insert_formatted_line(line)

        if self._auto_scroll_cb.isChecked():
            sb = self._console.verticalScrollBar()
            sb.setValue(sb.maximum())

    def recolor_logs(self) -> None:
        """Re-render buffered logs when switching Light <-> Dark theme."""
        saved_scroll = self._console.verticalScrollBar().value()
        at_bottom = saved_scroll >= self._console.verticalScrollBar().maximum() - 4

        self._console.clear()
        for line in self._log_buffer:
            self._insert_formatted_line(line)

        sb = self._console.verticalScrollBar()
        if self._auto_scroll_cb.isChecked() or at_bottom:
            sb.setValue(sb.maximum())
        else:
            sb.setValue(saved_scroll)

    def set_session_state(
        self,
        running: bool,
        device_name: str = "",
        profile_summary: str = "",
        print_fps_enabled: bool = False,
    ) -> None:
        self._is_running = running
        self._print_fps_enabled = print_fps_enabled
        if device_name:
            self._active_device = device_name
        if profile_summary:
            self._active_profile = profile_summary

        self._start_btn.setVisible(not running)
        self._stop_btn.setVisible(running)

        if running:
            self._start_ts = time.monotonic()
            self._last_fps = None
            self._elapsed_timer.start()
        else:
            self._elapsed_timer.stop()
            self._last_fps = None

        self._refresh_metrics()

    def set_has_device(self, has_device: bool) -> None:
        self._start_btn.setEnabled(has_device)

    def update_fps(self, fps: float) -> None:
        self._last_fps = fps
        self._refresh_metrics()

    def retranslate_ui(self) -> None:
        t = self._i18n.t
        self._header.set_texts(t("monitor_title"), t("monitor_subtitle"))
        self._back_btn.setText(t("btn_back_home"))
        self._start_btn.setText(t("btn_start_mirror"))
        self._stop_btn.setText(f"■  {t('btn_stop_mirror')}")

        self._console_card.set_title(t("log_console_title"))
        self._auto_scroll_cb.setText(t("log_auto_scroll"))
        self._copy_btn.setText(t("btn_copy"))
        self._clear_btn.setText(t("btn_clear"))
        self._refresh_metrics()

    # -------------------------------------------------------------- Internals
    def _refresh_metrics(self) -> None:
        t = self._i18n.t
        if self._is_running:
            elapsed = max(0, int(time.monotonic() - self._start_ts))
            h, rem = divmod(elapsed, 3600)
            m, s = divmod(rem, 60)
            elapsed_str = f"{h:02d}:{m:02d}:{s:02d}"
            self._status_tile.set_data(t("metric_status"), t("status_running"), elapsed_str)
        else:
            self._status_tile.set_data(t("metric_status"), t("status_idle"), self._active_device or "--")

        if self._last_fps is not None:
            self._fps_tile.set_data(t("metric_fps"), f"{self._last_fps:.1f} fps", "Scrcpy --print-fps")
        elif self._is_running and self._print_fps_enabled:
            self._fps_tile.set_data(t("metric_fps"), "--", t("fps_waiting_hint"))
        else:
            self._fps_tile.set_data(t("metric_fps"), "--", t("fps_disabled_hint"))

        self._profile_tile.set_data(
            t("metric_profile"),
            self._active_profile or "--",
            self._active_device or "--",
        )

    def _update_elapsed_display(self) -> None:
        if self._is_running:
            self._refresh_metrics()

    def _insert_formatted_line(self, line: str) -> None:
        p = current_palette()
        upper = line.upper()

        if "[ERROR]" in upper or "[!]" in line or "ERROR:" in upper:
            color = p.log_error
        elif "[WARN]" in upper or "WARN:" in upper:
            color = p.log_warn
        elif "[AUTOCONFIG]" in upper:
            color = p.log_success
        elif "[ADB]" in upper:
            color = p.log_adb
        elif "[INFO]" in upper:
            color = p.log_info
        elif "[SCRCPY]" in upper:
            color = p.log_scrcpy
        elif line.startswith("==="):
            color = p.log_muted
        else:
            color = p.console_text

        cursor = self._console.textCursor()
        cursor.movePosition(QTextCursor.End)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        cursor.setCharFormat(fmt)
        if self._console.document().characterCount() > 1:
            cursor.insertText("\n" + line)
        else:
            cursor.insertText(line)

    def _on_copy_logs(self) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText("\n".join(self._log_buffer))
        self.logs_copied.emit()

    def _on_clear_logs(self) -> None:
        self._log_buffer.clear()
        self._console.clear()
        self.logs_cleared.emit()
