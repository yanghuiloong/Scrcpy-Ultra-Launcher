"""Reusable Bento Control Center components: glass cards, pills, primary button, stepper, switches."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QMouseEvent, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import FluentIcon, IconWidget, Slider, SwitchButton, Theme

from ui.styles.theme_qss import current_palette


class HairlineDivider(QFrame):
    """Crisp 1px horizontal divider."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("HairlineDivider")
        self.setFixedHeight(1)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)


class StatusDot(QWidget):
    """Anti-aliased circular status indicator dot."""

    TONE_COLORS = {
        "emerald": "#10B981",
        "blue": "#0A84FF",
        "amber": "#F59E0B",
        "rose": "#FF453A",
        "neutral": "#94A3B8",
    }

    def __init__(self, tone: str = "neutral", size: int = 8, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(self.TONE_COLORS.get(tone, "#94A3B8"))
        self.setFixedSize(size, size)

    def set_tone(self, tone: str) -> None:
        self._color = QColor(self.TONE_COLORS.get(tone, "#94A3B8"))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(self._color)
        painter.drawEllipse(self.rect().adjusted(0, 0, -1, -1))


class StatusPill(QFrame):
    """Compact rounded status capsule with optional live status dot."""

    def __init__(
        self,
        text: str = "",
        tone: str = "neutral",
        show_dot: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StatusPill")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setProperty("tone", tone)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 3, 8, 3)
        layout.setSpacing(5)

        self._dot = StatusDot(tone=tone, size=6, parent=self)
        self._dot.setVisible(show_dot)
        layout.addWidget(self._dot, 0, Qt.AlignVCenter)

        self._label = QLabel(text, self)
        layout.addWidget(self._label, 0, Qt.AlignVCenter)

    def set_state(self, text: str, tone: str | None = None, show_dot: bool | None = None) -> None:
        self._label.setText(text)
        if tone is not None:
            self.setProperty("tone", tone)
            self._dot.set_tone(tone)
            self.style().unpolish(self)
            self.style().polish(self)
        if show_dot is not None:
            self._dot.setVisible(show_dot)


def make_thin_help_icon(color: str = "#F1F5F9") -> QIcon:
    """Create a crisp HiDPI hairline circular '?' icon matching ThinHelpTitleButton stroke weight."""
    pix = QPixmap(32, 32)
    pix.setDevicePixelRatio(2.0)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)

    cx, cy = 8.0, 8.0
    pen = QPen(QColor(color), 1.15)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    r = 6.0
    painter.drawEllipse(QRectF(cx - r, cy - r, r * 2.0, r * 2.0))

    path = QPainterPath()
    path.moveTo(cx - 1.85, cy - 1.85)
    path.cubicTo(cx - 1.85, cy - 3.5, cx + 1.95, cy - 3.5, cx + 1.95, cy - 1.55)
    path.cubicTo(cx + 1.95, cy - 0.3, cx, cy - 0.1, cx, cy + 1.1)
    painter.drawPath(path)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(color))
    painter.drawEllipse(QRectF(cx - 0.72, cy + 2.5, 1.44, 1.44))
    painter.end()
    return QIcon(pix)


def make_stop_square_icon(color: str = "#FFFFFF") -> QIcon:
    """Create a crisp HiDPI rounded-square stop glyph (■) for Danger/Stop buttons."""
    pix = QPixmap(28, 28)
    pix.setDevicePixelRatio(2.0)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(color))
    painter.drawRoundedRect(QRectF(2.5, 2.5, 9.0, 9.0), 2.2, 2.2)
    painter.end()
    return QIcon(pix)


class ApplePrimaryButton(QPushButton):
    """High-contrast Apple Blue (or Danger Red) button with guaranteed pure white text & vector icon."""

    def __init__(
        self,
        icon: FluentIcon | None = None,
        text: str = "",
        danger: bool = False,
        stop_icon: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__("", parent)
        self.setObjectName("DangerButton" if danger else "ApplePrimaryButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self._fluent_icon = icon
        self._stop_icon = stop_icon
        self.setIconSize(QSize(13, 13))
        self._sync_icon()
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802
        clean = text.lstrip()
        has_icon = self._fluent_icon is not None or self._stop_icon
        super().setText(f" {clean}" if (has_icon and clean) else clean)

    def set_fluent_icon(self, icon: FluentIcon | None) -> None:
        self._fluent_icon = icon
        self._stop_icon = False
        self._sync_icon()
        self.setText(self.text())

    def _sync_icon(self) -> None:
        if self._stop_icon:
            self.setIcon(make_stop_square_icon("#FFFFFF"))
        elif self._fluent_icon is not None:
            # Theme.DARK forces pure white SVG stroke regardless of active Light/Dark app theme
            self.setIcon(self._fluent_icon.icon(Theme.DARK))


class InlineBanner(QFrame):
    """Compact non-blocking contextual callout bar."""

    def __init__(
        self,
        text: str = "",
        variant: str = "info",
        icon: FluentIcon = FluentIcon.INFO,
        title: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("InlineBanner")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setProperty("variant", variant)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 7, 10, 7)
        layout.setSpacing(8)

        self._icon = IconWidget(icon, self)
        self._icon.setFixedSize(14, 14)
        layout.addWidget(self._icon, 0, Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)

        self._title_label = QLabel(title, self)
        self._title_label.setWordWrap(True)
        self._title_label.setStyleSheet("font-weight: 700;")
        self._title_label.setVisible(bool(title))
        text_col.addWidget(self._title_label)

        self._body_label = QLabel(text, self)
        self._body_label.setWordWrap(True)
        text_col.addWidget(self._body_label)

        layout.addLayout(text_col, 1)

    def set_content(self, text: str, title: str = "") -> None:
        self._title_label.setText(title)
        self._title_label.setVisible(bool(title))
        self._body_label.setText(text)

    def set_variant(self, variant: str) -> None:
        self.setProperty("variant", variant)
        self.style().unpolish(self)
        self.style().polish(self)


class AppleCard(QFrame):
    """Compact frosted Bento glass card with optional header and crisp 1px border."""

    def __init__(
        self,
        title: str = "",
        icon: FluentIcon | None = None,
        compact: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("AppleCard")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._outer = QVBoxLayout(self)
        if compact:
            self._outer.setContentsMargins(14, 12, 14, 12)
            self._outer.setSpacing(9)
        else:
            self._outer.setContentsMargins(16, 14, 16, 14)
            self._outer.setSpacing(11)

        self.header_widget = QWidget(self)
        self.header_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.header_layout = QHBoxLayout(self.header_widget)
        self.header_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout.setSpacing(7)

        self._icon_widget: IconWidget | None = None
        if icon is not None:
            self._icon_widget = IconWidget(icon, self.header_widget)
            self._icon_widget.setFixedSize(14, 14)
            self.header_layout.addWidget(self._icon_widget, 0, Qt.AlignVCenter)

        self.title_label = QLabel(title, self.header_widget)
        self.title_label.setObjectName("CardTitle")
        self.header_layout.addWidget(self.title_label, 0, Qt.AlignVCenter)
        self.header_layout.addStretch(1)

        self.header_widget.setVisible(bool(title or icon))
        self._outer.addWidget(self.header_widget)

        self.body_layout = QVBoxLayout()
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(8 if compact else 10)
        self._outer.addLayout(self.body_layout)

    def set_title(self, title: str) -> None:
        self.title_label.setText(title)
        self.header_widget.setVisible(bool(title or self._icon_widget))


class SwitchSettingRow(QWidget):
    """Compact Control Center toggle row with crisp title, muted caption, and SwitchButton."""

    toggled = Signal(bool)

    def __init__(
        self,
        title: str = "",
        description: str = "",
        checked: bool = False,
        parent: QWidget | None = None,
        *,
        word_wrap: bool = False,
    ) -> None:
        super().__init__(parent)
        self._top_layout = QHBoxLayout(self)
        self._top_layout.setContentsMargins(0, 0, 0, 0)
        self._top_layout.setSpacing(10)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(0)

        self.title_label = QLabel(title, self)
        self.title_label.setObjectName("RowTitle")
        text_col.addWidget(self.title_label)

        self.desc_label = QLabel(description, self)
        self.desc_label.setObjectName("RowDesc")
        self.desc_label.setWordWrap(word_wrap)
        text_col.addWidget(self.desc_label)

        self._top_layout.addLayout(text_col, 1)

        self.switch = SwitchButton(self)
        self.switch.setOnText("")
        self.switch.setOffText("")
        self.switch.setChecked(checked)
        self.switch.checkedChanged.connect(self.toggled.emit)
        self._top_layout.addWidget(self.switch, 0, Qt.AlignVCenter)

    def insert_before_switch(self, widget: QWidget) -> None:
        """Insert a compact inline action control immediately to the left of the SwitchButton."""
        idx = self._top_layout.indexOf(self.switch)
        self._top_layout.insertWidget(max(0, idx), widget, 0, Qt.AlignVCenter)

    def set_texts(self, title: str, description: str) -> None:
        self.title_label.setText(title)
        self.desc_label.setText(description)
        self.desc_label.setVisible(bool(description))

    def is_checked(self) -> bool:
        return self.switch.isChecked()

    def set_checked(self, value: bool, block_signals: bool = False) -> None:
        if block_signals:
            self.switch.blockSignals(True)
        self.switch.setChecked(value)
        if block_signals:
            self.switch.blockSignals(False)


class ChoiceChipGroup(QWidget):
    """Mutually-exclusive horizontal row of sleek glass pills or option cards."""

    selection_changed = Signal(str)

    def __init__(
        self,
        chip_style: str = "pill",
        allow_none: bool = False,
        equal_stretch: bool = False,
        spacing: int = 6,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._chip_style = chip_style
        self._allow_none = allow_none
        self._equal_stretch = equal_stretch
        self._buttons: dict[str, QPushButton] = {}
        self._current_key: str = ""

        self._group = QButtonGroup(self)
        self._group.setExclusive(not allow_none)

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(spacing)
        if not equal_stretch:
            self._layout.addStretch(1)

    def add_option(self, key: str, text: str, min_height: int = 30) -> QPushButton:
        btn = QPushButton(text, self)
        btn.setCheckable(True)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFocusPolicy(Qt.NoFocus)
        btn.setMinimumHeight(min_height)
        btn.setProperty("chipStyle", self._chip_style)
        if self._equal_stretch:
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._buttons[key] = btn
        self._group.addButton(btn)
        if self._equal_stretch:
            self._layout.addWidget(btn, 1)
        else:
            self._layout.insertWidget(self._layout.count() - 1, btn)

        btn.clicked.connect(lambda _checked=False, k=key: self._on_button_clicked(k))
        return btn

    def _on_button_clicked(self, key: str) -> None:
        if self._allow_none:
            for k, btn in self._buttons.items():
                btn.setChecked(k == key)
        self._current_key = key
        self.selection_changed.emit(key)

    def set_selected(self, key: str | None) -> None:
        self._current_key = key or ""
        if self._allow_none:
            for k, btn in self._buttons.items():
                btn.setChecked(k == self._current_key)
        else:
            btn = self._buttons.get(self._current_key)
            if btn is not None:
                btn.setChecked(True)

    def current_key(self) -> str:
        return self._current_key

    def set_option_text(self, key: str, text: str) -> None:
        btn = self._buttons.get(key)
        if btn is not None:
            btn.setText(text)

    def button(self, key: str) -> QPushButton | None:
        return self._buttons.get(key)


class MetricTile(QFrame):
    """Compact glass metric tile for Monitor & Logs header strip."""

    def __init__(
        self,
        title: str = "",
        value: str = "--",
        caption: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("MetricTile")
        self.setAttribute(Qt.WA_StyledBackground, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(2)

        self.title_label = QLabel(title, self)
        self.title_label.setObjectName("RowDesc")
        layout.addWidget(self.title_label)

        self.value_label = QLabel(value, self)
        self.value_label.setObjectName("MetricValue")
        layout.addWidget(self.value_label)

        self.caption_label = QLabel(caption, self)
        self.caption_label.setObjectName("MutedCaption")
        self.caption_label.setWordWrap(True)
        layout.addWidget(self.caption_label)

    def set_data(self, title: str | None = None, value: str | None = None, caption: str | None = None) -> None:
        if title is not None:
            self.title_label.setText(title)
        if value is not None:
            self.value_label.setText(value)
        if caption is not None:
            self.caption_label.setText(caption)


class StepProgressBar(QWidget):
    """Crisp horizontal 3-step progress indicator (circular badges + connector lines)."""

    def __init__(self, labels: list[str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._labels: list[str] = list(labels or ["Step 1", "Step 2", "Step 3"])
        self._current_step: int = 0  # 0 = idle, 1..N = active step
        self._all_done: bool = False
        self.setFixedHeight(46)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_labels(self, labels: list[str]) -> None:
        self._labels = list(labels)
        self.update()

    def set_progress(self, current_step: int = 0, all_done: bool = False) -> None:
        self._current_step = current_step
        self._all_done = all_done
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = current_palette()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        n = max(1, len(self._labels))
        w = float(self.width())
        margin_x = 34.0
        span = max(1.0, w - margin_x * 2.0)
        xs = [margin_x + (span * i / max(1, n - 1)) for i in range(n)]
        cy = 13.0
        radius = 10.5

        # 1. Draw horizontal connector lines between step badges
        for i in range(n - 1):
            step_num = i + 1
            done_line = self._all_done or (self._current_step > step_num)
            line_color = QColor(p.emerald if done_line else p.divider)
            if not done_line:
                line_color = QColor(p.text_tertiary)
                line_color.setAlpha(75)
            painter.setPen(QPen(line_color, 1.8))
            painter.drawLine(int(xs[i] + radius + 5), int(cy), int(xs[i + 1] - radius - 5), int(cy))

        # 2. Draw circular badges and captions
        num_font = QFont("Segoe UI Variable Text", 8)
        num_font.setPixelSize(11)
        num_font.setBold(True)

        lbl_font = QFont("Segoe UI Variable Text", 8)
        lbl_font.setPixelSize(11)

        for idx, text in enumerate(self._labels):
            step_num = idx + 1
            cx = xs[idx]
            is_done = self._all_done or (self._current_step > step_num)
            is_active = (not self._all_done) and (self._current_step == step_num)

            circle_rect = QRectF(cx - radius, cy - radius, radius * 2.0, radius * 2.0)
            if is_done:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(p.emerald))
                painter.drawEllipse(circle_rect)
                painter.setPen(QColor("#FFFFFF"))
                badge_text = "✓"
            elif is_active:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(p.accent))
                painter.drawEllipse(circle_rect)
                painter.setPen(QColor("#FFFFFF"))
                badge_text = str(step_num)
            else:
                border_col = QColor(p.text_tertiary)
                border_col.setAlpha(135)
                fill_col = QColor(255, 255, 255, 14) if p.is_dark else QColor(15, 23, 42, 10)
                painter.setPen(QPen(border_col, 1.2))
                painter.setBrush(fill_col)
                painter.drawEllipse(circle_rect)
                painter.setPen(QColor(p.text_secondary))
                badge_text = str(step_num)

            painter.setFont(num_font)
            painter.drawText(circle_rect, Qt.AlignCenter, badge_text)

            # Label underneath badge
            draw_lbl_font = QFont(lbl_font)
            if is_active or is_done:
                draw_lbl_font.setBold(True)
            painter.setFont(draw_lbl_font)
            if is_done:
                painter.setPen(QColor(p.emerald))
            elif is_active:
                painter.setPen(QColor(p.accent))
            else:
                painter.setPen(QColor(p.text_secondary))

            tw = max(72.0, float(QFontMetrics(draw_lbl_font).horizontalAdvance(text)) + 10.0)
            tx = max(0.0, min(w - tw, cx - tw / 2.0))
            painter.drawText(QRectF(tx, 27.0, tw, 18.0), Qt.AlignCenter, text)


class SliderScaleBar(QWidget):
    """Pixel-accurate clickable scale bar aligned to a qfluentwidgets Slider groove."""

    tick_clicked = Signal(int)

    def __init__(
        self,
        slider: Slider,
        ticks: list[int],
        unit: str = "Mbps",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._slider = slider
        self._ticks = list(ticks)
        self._unit = unit
        self._current_value = slider.value()
        self._hovered_tick: int | None = None
        self._hit_rects: list[tuple[int, QRectF]] = []

        self.setFixedHeight(20)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_current_value(self, value: int) -> None:
        self._current_value = value
        self.update()

    def _tick_center_x(self, value: int) -> float:
        w = float(self.width())
        min_v = self._slider.minimum()
        max_v = self._slider.maximum()
        span = max(max_v - min_v, 1)
        handle_w = float(self._slider.handle.width()) if hasattr(self._slider, "handle") else 22.0
        pad = handle_w / 2.0
        groove = max(w - handle_w, 1.0)
        ratio = (value - min_v) / span
        return pad + ratio * groove

    def paintEvent(self, event) -> None:  # noqa: N802
        p = current_palette()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        font = QFont("Segoe UI Variable Text", 8)
        font.setPixelSize(11)
        w = float(self.width())
        self._hit_rects.clear()

        tick_line_color = QColor(p.text_tertiary)
        tick_line_color.setAlpha(120)

        for val in self._ticks:
            cx = self._tick_center_x(val)
            label = f"{val}{self._unit}" if self._unit else str(val)

            is_exact = self._current_value == val
            is_hover = self._hovered_tick == val

            painter.setPen(QPen(QColor(p.accent) if (is_exact or is_hover) else tick_line_color, 1.1))
            painter.drawLine(int(round(cx)), 0, int(round(cx)), 3)

            draw_font = QFont(font)
            if is_exact:
                draw_font.setBold(True)
            painter.setFont(draw_font)
            painter.setPen(QColor(p.accent) if (is_exact or is_hover) else QColor(p.text_tertiary))

            tw = float(QFontMetrics(draw_font).horizontalAdvance(label)) + 4.0
            tx = max(0.0, min(w - tw, cx - tw / 2.0))

            text_rect = QRectF(tx, 4.0, tw, 16.0)
            painter.drawText(text_rect, Qt.AlignCenter, label)
            self._hit_rects.append((val, text_rect.adjusted(-6.0, -4.0, 6.0, 2.0)))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        pos = event.position()
        hovered = None
        for val, rect in self._hit_rects:
            if rect.contains(pos):
                hovered = val
                break
        if hovered != self._hovered_tick:
            self._hovered_tick = hovered
            self.setCursor(Qt.PointingHandCursor if hovered is not None else Qt.ArrowCursor)
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self._hovered_tick is not None:
            self._hovered_tick = None
            self.setCursor(Qt.ArrowCursor)
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            pos = event.position()
            for val, rect in self._hit_rects:
                if rect.contains(pos):
                    self.tick_clicked.emit(val)
                    return
        super().mousePressEvent(event)
