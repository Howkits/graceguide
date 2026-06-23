from __future__ import annotations

import math
from typing import Callable

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QTimer,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QMouseEvent,
    QPainter,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import QApplication, QWidget

from src.ui.window_utils import apply_overlay_window, present_overlay

# P0 占位低语 — 来自 PERSONA.md 示例
SAMPLE_WHISPERS = [
    "一阶段的威胁主要在节奏，不在输出。先看清水鸟前的小跳，再决定什么时候出刀。",
    "若仍被压制，就拉开距离，别急着结束这场试炼。",
    "这区域还有未探明的支路，值得在离开前再转一圈。",
    "以你现在的火力，硬拼不划算。先向南探索，提升等级和装备后再来。",
    "半神是玛丽卡之子，持有大卢恩的存在。你如今所见的诸地，大多与他们的战争有关。",
]

ORB_RADIUS = 14
ORB_GLOW_RADIUS = 34  # 光晕半径，须完全落在窗口内以避免裁切黑边
ORB_EDGE_INSET = ORB_GLOW_RADIUS + 6  # 光心距窗口右/下边缘
COMPACT_WIDTH = ORB_EDGE_INSET + ORB_GLOW_RADIUS + 4
COMPACT_HEIGHT = COMPACT_WIDTH
BUBBLE_MAX_WIDTH = 260
TEXT_PADDING = 4
ORB_GAP = 14
CLICK_THRESHOLD_PX = 6
FADE_IN_MS = 380
FADE_OUT_MS = 420


def _draw_grace_orb(painter: QPainter, center: QPointF, radius: float, glow: float) -> None:
    """自绘赐福光点，避免多层半透明圆叠加产生矩形裁切边。"""
    outer = QRadialGradient(center, ORB_GLOW_RADIUS)
    outer.setColorAt(0.0, QColor(255, 230, 140, int(55 * glow)))
    outer.setColorAt(0.45, QColor(232, 197, 71, int(28 * glow)))
    outer.setColorAt(1.0, QColor(232, 197, 71, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(outer))
    painter.drawEllipse(center, ORB_GLOW_RADIUS, ORB_GLOW_RADIUS)

    core = QRadialGradient(center, radius)
    core.setColorAt(0.0, QColor(255, 248, 210, int(230 * glow)))
    core.setColorAt(0.55, QColor(232, 197, 71, int(190 * glow)))
    core.setColorAt(1.0, QColor(200, 150, 40, 0))
    painter.setBrush(QBrush(core))
    painter.drawEllipse(center, radius, radius)


class WhisperBubble(QWidget):
    """独立浮窗：自绘低语文字，无 QGraphicsEffect 以避免透明窗口黑边。"""

    fade_out_finished = pyqtSignal()

    def __init__(
        self,
        fade_seconds: int,
        position_fn: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._position_fn = position_fn
        self._fade_seconds = fade_seconds
        self._text = ""
        self._font = QFont(".AppleSystemUIFont", 12)

        self._display_timer = QTimer(self)
        self._display_timer.setSingleShot(True)
        self._display_timer.timeout.connect(self.begin_fade_out)

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

        apply_overlay_window(self)
        self.setWindowOpacity(0.0)
        self.hide()

    def content_size(self) -> tuple[int, int]:
        width, height = self._measure_text(self._text)
        return width + TEXT_PADDING * 2, height + TEXT_PADDING * 2

    def set_text(self, text: str) -> None:
        self._text = text
        self.update()

    def _measure_text(self, text: str) -> tuple[int, int]:
        metrics = QFontMetrics(self._font)
        bounds = metrics.boundingRect(
            QRect(0, 0, BUBBLE_MAX_WIDTH, 2000),
            Qt.TextFlag.TextWordWrap.value,
            text,
        )
        return bounds.width(), bounds.height()

    def _run_fade(self, start: float, end: float, duration: int, on_finished) -> None:
        if self._fade_anim.state() == QPropertyAnimation.State.Running:
            self._fade_anim.stop()

        self._fade_anim.setDuration(duration)
        self._fade_anim.setStartValue(start)
        self._fade_anim.setEndValue(end)
        self._fade_anim.finished.connect(on_finished, Qt.ConnectionType.SingleShotConnection)
        self._fade_anim.start()

    def show_whisper(self, text: str) -> None:
        self._display_timer.stop()
        if self._fade_anim.state() == QPropertyAnimation.State.Running:
            self._fade_anim.stop()

        def reveal() -> None:
            self.set_text(text)
            width, height = self.content_size()
            self.setFixedSize(width, height)
            if self._position_fn:
                self._position_fn()
            self.show()
            present_overlay(self)
            self._run_fade(0.0, 1.0, FADE_IN_MS, self._on_fade_in_done)

        current_opacity = self.windowOpacity()
        if self.isVisible() and current_opacity > 0.05:
            self._run_fade(current_opacity, 0.0, FADE_OUT_MS // 2, reveal)
        else:
            self.setWindowOpacity(0.0)
            reveal()

    def _on_fade_in_done(self) -> None:
        self._display_timer.start(self._fade_seconds * 1000)

    def begin_fade_out(self) -> None:
        self._display_timer.stop()
        if not self.isVisible():
            self.fade_out_finished.emit()
            return
        self._run_fade(self.windowOpacity(), 0.0, FADE_OUT_MS, self._on_fade_out_done)

    def _on_fade_out_done(self) -> None:
        self.hide()
        self.setWindowOpacity(0.0)
        self.fade_out_finished.emit()

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._text:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setFont(self._font)
        painter.setPen(QColor(248, 242, 220))

        text_rect = QRect(
            TEXT_PADDING,
            TEXT_PADDING,
            self.width() - TEXT_PADDING * 2,
            self.height() - TEXT_PADDING * 2,
        )
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignTop
            | Qt.TextFlag.TextWordWrap,
            self._text,
        )

    def enterEvent(self, event) -> None:  # noqa: N802
        self._display_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self.isVisible() and self.windowOpacity() > 0.5:
            self._display_timer.start(3000)
        super().leaveEvent(event)


class GraceWidget(QWidget):
    """置顶透明窗：绘制摇曳赐福光点，点击显示低语。"""

    moved = pyqtSignal(int, int)

    def __init__(
        self,
        fade_seconds: int = 12,
        on_request_quit: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_request_quit = on_request_quit
        self._phase = 0.0
        self._whisper_index = 0
        self._dragging = False
        self._drag_offset = QPoint()
        self._press_pos = QPoint()

        self.setFixedSize(COMPACT_WIDTH, COMPACT_HEIGHT)
        apply_overlay_window(self)
        self.setMouseTracking(True)

        self._bubble = WhisperBubble(fade_seconds, position_fn=self._position_bubble)

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick_animation)
        self._anim_timer.start(33)

    def _tick_animation(self) -> None:
        self._phase += 0.04
        self.update()

    def _orb_center(self) -> QPointF:
        return QPointF(self.width() - ORB_EDGE_INSET, self.height() - ORB_EDGE_INSET)

    def _orb_rect(self) -> tuple[QPointF, float]:
        sway_x = math.sin(self._phase * 1.3) * 2.5
        sway_y = math.cos(self._phase * 0.9) * 2.0
        breath = 1.0 + math.sin(self._phase * 1.1) * 0.08
        base = self._orb_center()
        center = QPointF(base.x() + sway_x, base.y() + sway_y)
        return center, ORB_RADIUS * breath

    def _point_in_orb(self, pos: QPoint) -> bool:
        center, radius = self._orb_rect()
        dx = pos.x() - center.x()
        dy = pos.y() - center.y()
        return (dx * dx + dy * dy) <= (radius + 8) ** 2

    def _position_bubble(self) -> None:
        orb_global = self.mapToGlobal(
            QPoint(int(self.width() - ORB_EDGE_INSET), int(self.height() - ORB_EDGE_INSET))
        )
        width, height = self._bubble.content_size()
        x = orb_global.x() - width + 4
        y = orb_global.y() - height - ORB_GAP - ORB_RADIUS

        screen = QApplication.primaryScreen()
        if screen is not None:
            bounds = screen.availableGeometry()
            x = max(bounds.left() + 8, min(x, bounds.right() - width - 8))
            y = max(bounds.top() + 8, min(y, bounds.bottom() - height - 8))

        self._bubble.move(x, y)

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        if self._bubble.isVisible():
            self._position_bubble()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        center, radius = self._orb_rect()
        glow = 1.0 + math.sin(self._phase * 1.1) * 0.12
        _draw_grace_orb(painter, center, radius, glow)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.RightButton:
            if self._on_request_quit:
                self._on_request_quit()
            return

        if event.button() != Qt.MouseButton.LeftButton:
            return

        self._press_pos = event.globalPosition().toPoint()
        if self._point_in_orb(event.position().toPoint()):
            self._dragging = True
            self._drag_offset = self._press_pos - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if not self._dragging:
            return
        new_top_left = event.globalPosition().toPoint() - self._drag_offset
        self.move(new_top_left)
        self.moved.emit(new_top_left.x(), new_top_left.y())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return

        if self._dragging:
            moved = (
                event.globalPosition().toPoint() - self._press_pos
            ).manhattanLength()
            if moved <= CLICK_THRESHOLD_PX and self._point_in_orb(event.position().toPoint()):
                self._show_next_whisper()
        self._dragging = False

    def _show_next_whisper(self) -> None:
        text = SAMPLE_WHISPERS[self._whisper_index % len(SAMPLE_WHISPERS)]
        self._whisper_index += 1
        self._bubble.show_whisper(text)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._bubble.close()
        super().closeEvent(event)
