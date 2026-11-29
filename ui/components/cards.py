"""Reusable refined cards, status pills, inline callouts, and chip selectors."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QMouseEvent, QPainter, QPen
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
from qfluentwidgets import FluentIcon, IconWidget, Slider, SwitchButton

from ui.styles.theme_qss import current_palette


class HairlineDivider(QFrame):
    """Crisp 1px horizontal divider."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("HairlineDivider")
        self.setFixedHeight(1)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)


class StatusDot(QWidget):
    """Anti-aliased circular status dot (7px–8px)."""

    TONE_COLORS = {
        "emerald": "#10B981",
        "blue": "#0A84FF",
        "amber": "#F59E0B",
        "rose": "#EF4444",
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
    """Rounded status capsule with optional colored live indicator dot."""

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

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(6)

        self._dot = StatusDot(tone=tone, size=7, parent=self)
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


class InlineBanner(QFrame):
    """Non-blocking contextual callout bar with icon and clean typography."""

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
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        self._icon = IconWidget(icon, self)
        self._icon.setFixedSize(16, 16)
        layout.addWidget(self._icon, 0, Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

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


class PageHeader(QWidget):
    """Standardized top page title + subtitle + optional right action slot."""

    def __init__(self, title: str = "", subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 4)
        root.setSpacing(16)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(4)

        self.title_label = QLabel(title, self)
        self.title_label.setObjectName("PageTitle")
        text_col.addWidget(self.title_label)

        self.subtitle_label = QLabel(subtitle, self)
        self.subtitle_label.setObjectName("PageSubtitle")
        self.subtitle_label.setWordWrap(True)
        text_col.addWidget(self.subtitle_label)

        root.addLayout(text_col, 1)

        self.action_layout = QHBoxLayout()
        self.action_layout.setContentsMargins(0, 0, 0, 0)
        self.action_layout.setSpacing(8)
        root.addLayout(self.action_layout, 0)

    def set_texts(self, title: str, subtitle: str) -> None:
        self.title_label.setText(title)
        self.subtitle_label.setText(subtitle)


class AppleCard(QFrame):
    """Elevated 12px rounded card with optional icon header and clean 20px padding."""

    def __init__(
        self,
        title: str = "",
        icon: FluentIcon | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("AppleCard")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(20, 18, 20, 18)
        self._outer.setSpacing(14)

        self.header_widget = QWidget(self)
        self.header_layout = QHBoxLayout(self.header_widget)
        self.header_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout.setSpacing(8)

        self._icon_widget: IconWidget | None = None
        if icon is not None:
            self._icon_widget = IconWidget(icon, self.header_widget)
            self._icon_widget.setFixedSize(16, 16)
            self.header_layout.addWidget(self._icon_widget, 0, Qt.AlignVCenter)

        self.title_label = QLabel(title, self.header_widget)
        self.title_label.setObjectName("CardTitle")
        self.header_layout.addWidget(self.title_label, 0, Qt.AlignVCenter)
        self.header_layout.addStretch(1)

        self.header_widget.setVisible(bool(title or icon))
        self._outer.addWidget(self.header_widget)

        self.body_layout = QVBoxLayout()
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(12)
        self._outer.addLayout(self.body_layout)

    def set_title(self, title: str) -> None:
        self.title_label.setText(title)
        self.header_widget.setVisible(bool(title or self._icon_widget))


class SwitchSettingRow(QWidget):
    """Minimalist setting row with title, caption, sleek SwitchButton, and optional banner."""

    toggled = Signal(bool)

    def __init__(
        self,
        title: str = "",
        description: str = "",
        checked: bool = False,
        banner_variant: str | None = None,
        banner_icon: FluentIcon = FluentIcon.INFO,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 2, 0, 2)
        outer.setSpacing(8)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(16)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

        self.title_label = QLabel(title, self)
        self.title_label.setObjectName("RowTitle")
        text_col.addWidget(self.title_label)

        self.desc_label = QLabel(description, self)
        self.desc_label.setObjectName("RowDesc")
        self.desc_label.setWordWrap(True)
        text_col.addWidget(self.desc_label)

        top.addLayout(text_col, 1)

        self.switch = SwitchButton(self)
        self.switch.setOnText("")
        self.switch.setOffText("")
        self.switch.setChecked(checked)
        self.switch.checkedChanged.connect(self.toggled.emit)
        top.addWidget(self.switch, 0, Qt.AlignVCenter)

        outer.addLayout(top)

        self.banner: InlineBanner | None = None
        if banner_variant is not None:
            self.banner = InlineBanner("", variant=banner_variant, icon=banner_icon, parent=self)
            self.banner.setVisible(False)
            outer.addWidget(self.banner)

    def set_texts(self, title: str, description: str, banner_text: str | None = None) -> None:
        self.title_label.setText(title)
        self.desc_label.setText(description)
        if self.banner is not None and banner_text is not None:
            self.banner.set_content(banner_text)

    def is_checked(self) -> bool:
        return self.switch.isChecked()

    def set_checked(self, value: bool, block_signals: bool = False) -> None:
        if block_signals:
            self.switch.blockSignals(True)
        self.switch.setChecked(value)
        if block_signals:
            self.switch.blockSignals(False)

    def set_banner_visible(self, visible: bool) -> None:
        if self.banner is not None:
            self.banner.setVisible(visible)


class ChoiceChipGroup(QWidget):
    """Mutually-exclusive row of sleek pill or card chips."""

    selection_changed = Signal(str)

    def __init__(
        self,
        chip_style: str = "pill",
        allow_none: bool = False,
        equal_stretch: bool = False,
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
        self._layout.setSpacing(8)
        if not equal_stretch:
            self._layout.addStretch(1)

    def add_option(self, key: str, text: str, min_height: int = 34) -> QPushButton:
        btn = QPushButton(text, self)
        btn.setCheckable(True)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setMinimumHeight(min_height)
        btn.setProperty("chipStyle", self._chip_style)
        if self._equal_stretch:
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._buttons[key] = btn
        self._group.addButton(btn)
        if self._equal_stretch:
            self._layout.addWidget(btn, 1)
        else:
            # Insert before trailing stretch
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


class MetricTile(QFrame):
    """Compact metric readout card for Monitor & Logs overview."""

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
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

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

        self.setFixedHeight(24)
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

        font = QFont("Segoe UI Variable Text", 9)
        font.setPixelSize(12)

        w = float(self.width())
        self._hit_rects.clear()

        tick_line_color = QColor(p.text_tertiary)
        tick_line_color.setAlpha(130)

        for val in self._ticks:
            cx = self._tick_center_x(val)
            label = f"{val} {self._unit}" if self._unit else str(val)

            is_exact = self._current_value == val
            is_hover = self._hovered_tick == val

            # Subtle 4px vertical hairline tick at the exact thumb center x
            painter.setPen(QPen(QColor(p.accent) if (is_exact or is_hover) else tick_line_color, 1.2))
            painter.drawLine(int(round(cx)), 0, int(round(cx)), 4)

            # Measure with the exact font used to draw so bold text is never clipped
            draw_font = QFont(font)
            if is_exact:
                draw_font.setBold(True)
            painter.setFont(draw_font)
            painter.setPen(QColor(p.accent) if (is_exact or is_hover) else QColor(p.text_tertiary))

            tw = float(QFontMetrics(draw_font).horizontalAdvance(label)) + 4.0
            tx = max(0.0, min(w - tw, cx - tw / 2.0))

            text_rect = QRectF(tx, 6.0, tw, 18.0)
            painter.drawText(text_rect, Qt.AlignCenter, label)
            self._hit_rects.append((val, text_rect.adjusted(-6.0, -6.0, 6.0, 2.0)))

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
