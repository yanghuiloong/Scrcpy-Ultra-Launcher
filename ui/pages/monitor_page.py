"""Monitor & Logs page: compact glass telemetry strip + frosted monospace console."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import CheckBox, FluentIcon, PushButton

from core.i18n import I18n
from ui.components.cards import AppleCard, ApplePrimaryButton, MetricTile
from ui.styles.theme_qss import current_palette

MAX_LOG_BUFFER = 2500


class MonitorPage(QWidget):
    """Compact live mirroring telemetry and frosted color-coded log terminal."""

    back_to_home_requested = Signal()
    start_mirror_requested = Signal()
    stop_mirror_requested = Signal()
    logs_copied = Signal()
    logs_cleared = Signal()
    auto_scroll_changed = Signal(bool)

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
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)

        # Top row: 3 glass metric tiles + compact right action buttons
        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        self._status_tile = MetricTile("", "--", "", self)
        self._fps_tile = MetricTile("", "--", "", self)
        self._profile_tile = MetricTile("", "--", "", self)
        self._profile_tile.value_label.setStyleSheet("font-size: 13px; font-weight: 600;")

        top_row.addWidget(self._status_tile, 2)
        top_row.addWidget(self._fps_tile, 2)
        top_row.addWidget(self._profile_tile, 3)

        actions_col = QVBoxLayout()
        actions_col.setContentsMargins(0, 0, 0, 0)
        actions_col.setSpacing(6)

        self._back_btn = PushButton(FluentIcon.HOME, "", self)
        self._back_btn.setFixedSize(124, 32)
        self._back_btn.clicked.connect(self.back_to_home_requested.emit)
        actions_col.addWidget(self._back_btn)

        self._start_btn = ApplePrimaryButton(FluentIcon.PLAY_SOLID, "", danger=False, parent=self)
        self._start_btn.setFixedSize(124, 32)
        self._start_btn.clicked.connect(self.start_mirror_requested.emit)
        actions_col.addWidget(self._start_btn)

        self._stop_btn = ApplePrimaryButton(None, "", danger=True, stop_icon=True, parent=self)
        self._stop_btn.setFixedSize(124, 32)
        self._stop_btn.setVisible(False)
        self._stop_btn.clicked.connect(self.stop_mirror_requested.emit)
        actions_col.addWidget(self._stop_btn)

        top_row.addLayout(actions_col)
        root.addLayout(top_row)

        # Frosted monospace console card
        self._console_card = AppleCard("", FluentIcon.COMMAND_PROMPT, compact=True, parent=self)

        self._auto_scroll_cb = CheckBox("", self._console_card)
        self._auto_scroll_cb.setChecked(True)
        self._auto_scroll_cb.stateChanged.connect(
            lambda _state: self.auto_scroll_changed.emit(self._auto_scroll_cb.isChecked())
        )
        self._console_card.header_layout.addWidget(self._auto_scroll_cb)

        self._copy_btn = PushButton(FluentIcon.COPY, "", self._console_card)
        self._copy_btn.setFixedHeight(28)
        self._copy_btn.clicked.connect(self._on_copy_logs)
        self._console_card.header_layout.addWidget(self._copy_btn)

        self._clear_btn = PushButton(FluentIcon.DELETE, "", self._console_card)
        self._clear_btn.setFixedHeight(28)
        self._clear_btn.clicked.connect(self._on_clear_logs)
        self._console_card.header_layout.addWidget(self._clear_btn)

        self._console = QPlainTextEdit(self._console_card)
        self._console.setObjectName("LogConsole")
        self._console.setReadOnly(True)
        self._console.setMaximumBlockCount(MAX_LOG_BUFFER)
        self._console.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self._console.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._console_card.body_layout.addWidget(self._console, 1)

        root.addWidget(self._console_card, 1)

    def set_auto_scroll(self, enabled: bool) -> None:
        self._auto_scroll_cb.blockSignals(True)
        self._auto_scroll_cb.setChecked(bool(enabled))
        self._auto_scroll_cb.blockSignals(False)

    # ------------------------------------------------------------ Public API
    def append_log(self, text: str) -> None:
        for line in text.splitlines():
            self._log_buffer.append(line)
            if len(self._log_buffer) > MAX_LOG_BUFFER:
                self._log_buffer = self._log_buffer[-MAX_LOG_BUFFER:]
            self._insert_formatted_line(line)

        if self._auto_scroll_cb.isChecked():
            sb = self._console.verticalScrollBar()
            sb.setValue(sb.maximum())

    def recolor_logs(self) -> None:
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

    def set_print_fps_enabled(self, enabled: bool) -> None:
        self._print_fps_enabled = bool(enabled)
        self._refresh_metrics()

    def set_session_state(
        self,
        running: bool,
        device_name: str = "",
        profile_summary: str = "",
        print_fps_enabled: bool | None = None,
    ) -> None:
        self._is_running = running
        if print_fps_enabled is not None:
            self._print_fps_enabled = bool(print_fps_enabled)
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
        self._back_btn.setText(t("btn_back_home"))
        self._start_btn.setText(t("btn_start_mirror"))
        self._stop_btn.setText(t("btn_stop_mirror"))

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
            self._status_tile.set_data(t("metric_status"), t("status_running"), f"{h:02d}:{m:02d}:{s:02d}")
        else:
            self._status_tile.set_data(t("metric_status"), t("status_idle"), self._active_device or "--")

        if self._is_running and self._print_fps_enabled and self._last_fps is not None:
            if self._last_fps <= 0.05:
                self._fps_tile.set_data(t("metric_fps"), "0.0 fps", t("fps_static_hint"))
            else:
                self._fps_tile.set_data(t("metric_fps"), f"{self._last_fps:.1f} fps", t("fps_monitoring_hint"))
        elif self._is_running and self._print_fps_enabled:
            self._fps_tile.set_data(t("metric_fps"), "--", t("fps_waiting_hint"))
        elif self._print_fps_enabled:
            self._fps_tile.set_data(t("metric_fps"), "--", t("fps_ready_idle_hint"))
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
