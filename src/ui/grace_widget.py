from __future__ import annotations

import math
from dataclasses import replace
from typing import Callable

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QThread,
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

from src.config import load_config
from src.input.screenshot import capture_primary_monitor
from src.knowledge.rag import KnowledgeBase
from src.llm.types import WhisperRequest
from src.ui.menu import GraceMenu
from src.ui.window_utils import apply_overlay_window, present_overlay
from src.ui.worker import TtsWorker, WhisperWorker

ORB_RADIUS = 14
ORB_GLOW_RADIUS = 34
ORB_EDGE_INSET = ORB_GLOW_RADIUS + 6
COMPACT_WIDTH = ORB_EDGE_INSET + ORB_GLOW_RADIUS + 4
COMPACT_HEIGHT = COMPACT_WIDTH
BUBBLE_MAX_WIDTH = 260
TEXT_PADDING = 4
ORB_GAP = 14
MENU_GAP = 10
CLICK_THRESHOLD_PX = 6
FADE_IN_MS = 380
FADE_OUT_MS = 420
LOADING_TEXT = "赐福凝望中……"
IDLE_NUDGE = "还在吗兄弟，赐福还亮着。别在这发呆太久。"
DEATH_NUDGE = "寄了是吧。起来，这把看清再上。"


def _draw_grace_orb(painter: QPainter, center: QPointF, radius: float, glow: float) -> None:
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
        self._dragging = False
        self._drag_offset = QPoint()
        self._press_pos = QPoint()
        self._worker: WhisperWorker | None = None
        self._tts_worker: TtsWorker | None = None
        self._knowledge = KnowledgeBase()
        self._speaking = False
        self._speak_glow = 1.0
        self._last_request: WhisperRequest | None = None
        self._combat_counts: dict[str, int] = {}
        self._nudge_cooldown = False
        self._pending_nudge: str | None = None

        self.setFixedSize(COMPACT_WIDTH, COMPACT_HEIGHT)
        apply_overlay_window(self)
        self.setMouseTracking(True)

        self._bubble = WhisperBubble(fade_seconds, position_fn=self._position_bubble)
        self._menu = GraceMenu(self._knowledge, position_fn=self._position_menu)
        self._menu.submitted.connect(self._on_whisper_requested)

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick_animation)
        self._anim_timer.start(33)

        nudge_cfg = load_config().get("soft_nudge", {})
        idle_ms = max(30, int(nudge_cfg.get("idle_seconds", 240))) * 1000
        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.timeout.connect(self._on_idle_nudge)
        self._idle_timer.start(idle_ms)

        self._nudge_cooldown_timer = QTimer(self)
        self._nudge_cooldown_timer.setSingleShot(True)
        self._nudge_cooldown_timer.timeout.connect(self._clear_nudge_cooldown)

    def _tick_animation(self) -> None:
        self._phase += 0.04
        if self._speaking:
            self._speak_glow = min(1.85, self._speak_glow + 0.06)
        else:
            self._speak_glow = max(1.0, self._speak_glow - 0.04)
        self.update()

    def _orb_center(self) -> QPointF:
        return QPointF(self.width() - ORB_EDGE_INSET, self.height() - ORB_EDGE_INSET)

    def _orb_global_point(self) -> QPoint:
        center = self._orb_center()
        return self.mapToGlobal(QPoint(int(center.x()), int(center.y())))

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

    def _clamp_to_screen(self, x: int, y: int, width: int, height: int) -> tuple[int, int]:
        screen = QApplication.primaryScreen()
        if screen is None:
            return x, y
        bounds = screen.availableGeometry()
        x = max(bounds.left() + 8, min(x, bounds.right() - width - 8))
        y = max(bounds.top() + 8, min(y, bounds.bottom() - height - 8))
        return x, y

    def _position_bubble(self) -> None:
        orb_global = self._orb_global_point()
        width, height = self._bubble.content_size()
        x = orb_global.x() - width + 4
        y = orb_global.y() - height - ORB_GAP - ORB_RADIUS
        x, y = self._clamp_to_screen(x, y, width, height)
        self._bubble.move(x, y)

    def _position_menu(self) -> None:
        orb_global = self._orb_global_point()
        width = self._menu.width()
        height = self._menu.height()
        x = orb_global.x() - width + 4
        y = orb_global.y() - height - MENU_GAP - ORB_RADIUS
        x, y = self._clamp_to_screen(x, y, width, height)
        self._menu.move(x, y)

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        if self._bubble.isVisible():
            self._position_bubble()
        if self._menu.isVisible():
            self._position_menu()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        center, radius = self._orb_rect()
        glow = (1.0 + math.sin(self._phase * 1.1) * 0.12) * self._speak_glow
        _draw_grace_orb(painter, center, radius, glow)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._note_interaction()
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
                self._open_menu()
        self._dragging = False

    def _open_menu(self) -> None:
        if self._menu.isVisible():
            self._menu.hide()
            return
        self._menu.open_near_grace()

    def open_menu_from_hotkey(self) -> None:
        self._note_interaction()
        self._open_menu()

    def _prefs(self) -> dict:
        return load_config().get("preferences", {})

    def _soft_nudge_on(self) -> bool:
        prefs = self._prefs()
        if not prefs.get("soft_nudge_enabled", True):
            return False
        cfg = load_config().get("soft_nudge", {})
        return bool(cfg.get("enabled", True))

    def _note_interaction(self) -> None:
        cfg = load_config().get("soft_nudge", {})
        idle_ms = max(30, int(cfg.get("idle_seconds", 240))) * 1000
        self._idle_timer.start(idle_ms)

    def _clear_nudge_cooldown(self) -> None:
        self._nudge_cooldown = False

    def _start_cooldown(self) -> None:
        self._nudge_cooldown = True
        cfg = load_config().get("soft_nudge", {})
        cooldown_ms = max(30, int(cfg.get("cooldown_seconds", 120))) * 1000
        self._nudge_cooldown_timer.start(cooldown_ms)

    def _speak_text(self, text: str) -> None:
        if not self._prefs().get("tts_enabled", True):
            return
        if not load_config().get("tts", {}).get("enabled", True):
            return
        if not text or text == LOADING_TEXT:
            return
        if self._tts_worker and self._tts_worker.isRunning():
            return
        self._speaking = True
        self._tts_worker = TtsWorker(text, self)
        self._tts_worker.finished.connect(self._on_tts_finished)
        self._tts_worker.start()

    def _on_tts_finished(self) -> None:
        self._speaking = False
        pending = self._pending_nudge
        self._pending_nudge = None
        if pending:
            QTimer.singleShot(400, lambda: self._deliver_nudge(pending))

    def _deliver_nudge(self, text: str) -> None:
        if not self._soft_nudge_on() or self._nudge_cooldown:
            return
        self._bubble.show_whisper(text)
        self._speak_text(text)
        self._start_cooldown()
        self._note_interaction()

    def _on_idle_nudge(self) -> None:
        if self._prefs().get("in_combat", False):
            self._note_interaction()
            return
        if self._menu.isVisible() or (self._worker and self._worker.isRunning()):
            self._note_interaction()
            return
        self._deliver_nudge(IDLE_NUDGE)

    def _on_whisper_ready(self, text: str) -> None:
        self._bubble.show_whisper(text)
        self._note_interaction()
        self._maybe_queue_death_nudge()
        tts_on = self._prefs().get("tts_enabled", True) and load_config().get("tts", {}).get("enabled", True)
        if tts_on:
            self._speak_text(text)
            return
        pending = self._pending_nudge
        self._pending_nudge = None
        if pending:
            QTimer.singleShot(800, lambda: self._deliver_nudge(pending))

    def _maybe_queue_death_nudge(self) -> None:
        request = self._last_request
        if request is None or not request.in_combat:
            return
        if not self._soft_nudge_on() or self._nudge_cooldown:
            return
        count = self._combat_counts.get(request.topic_id, 0) + 1
        self._combat_counts[request.topic_id] = count
        threshold = int(load_config().get("soft_nudge", {}).get("death_whisper_threshold", 3))
        if count > 0 and count % threshold == 0:
            self._pending_nudge = DEATH_NUDGE

    def _attach_screenshot(self, request: WhisperRequest) -> WhisperRequest:
        if not request.include_screenshot:
            return request

        self.hide()
        self._bubble.hide()
        QApplication.processEvents()
        QThread.msleep(120)

        try:
            png = capture_primary_monitor()
        except Exception:
            png = None
        finally:
            self.show()
            present_overlay(self)

        if png is None:
            return replace(request, include_screenshot=False)
        return replace(request, screenshot_png=png)

    def _on_whisper_requested(self, request: WhisperRequest) -> None:
        if self._worker and self._worker.isRunning():
            return

        self._note_interaction()
        self._last_request = request
        self._bubble.show_whisper(LOADING_TEXT)
        request = self._attach_screenshot(request)
        self._last_request = request

        self._worker = WhisperWorker(request, self)
        self._worker.finished.connect(self._on_whisper_ready)
        self._worker.failed.connect(lambda msg: self._on_whisper_ready(f"赐福暂无法回应：{msg}"))
        self._worker.start()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._idle_timer.stop()
        self._nudge_cooldown_timer.stop()
        if self._worker and self._worker.isRunning():
            self._worker.wait(1000)
        if self._tts_worker and self._tts_worker.isRunning():
            self._tts_worker.wait(500)
        self._bubble.close()
        self._menu.close()
        super().closeEvent(event)
