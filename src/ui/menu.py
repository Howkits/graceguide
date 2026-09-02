from __future__ import annotations

from typing import Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QKeyEvent
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.config import load_config, save_preferences
from src.knowledge.rag import KnowledgeBase, KnowledgeEntry
from src.llm.types import MODE_LABELS, WhisperMode, WhisperRequest
from src.ui.window_utils import apply_overlay_window, present_overlay

MENU_WIDTH = 240
MENU_STYLE = """
QWidget#GraceMenu {
    background-color: rgba(12, 10, 8, 210);
    border: 1px solid rgba(200, 170, 90, 80);
    border-radius: 8px;
}
QLabel {
    color: rgba(235, 225, 200, 230);
    background: transparent;
}
QPushButton {
    color: rgba(235, 225, 200, 230);
    background-color: rgba(40, 35, 28, 180);
    border: 1px solid rgba(200, 170, 90, 60);
    border-radius: 4px;
    padding: 4px 8px;
}
QPushButton:checked {
    background-color: rgba(120, 90, 40, 200);
    border-color: rgba(232, 197, 71, 120);
}
QPushButton:hover {
    background-color: rgba(60, 50, 35, 200);
}
QComboBox, QLineEdit {
    color: rgba(235, 225, 200, 230);
    background-color: rgba(30, 26, 20, 200);
    border: 1px solid rgba(200, 170, 90, 50);
    border-radius: 4px;
    padding: 4px 6px;
}
QComboBox::drop-down {
    border: none;
}
QCheckBox {
    color: rgba(210, 200, 175, 220);
    background: transparent;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 14px;
    height: 14px;
    border: 1px solid rgba(200, 170, 90, 60);
    border-radius: 3px;
    background: rgba(30, 26, 20, 200);
}
QCheckBox::indicator:checked {
    background: rgba(120, 90, 40, 200);
    border-color: rgba(232, 197, 71, 120);
}
"""


class GraceMenu(QWidget):
    """赐福三档菜单：点拨 / 解释 / 救急 + 对象选择。"""

    submitted = pyqtSignal(object)
    cancelled = pyqtSignal()

    def __init__(
        self,
        knowledge: KnowledgeBase,
        position_fn: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._knowledge = knowledge
        self._position_fn = position_fn
        self._mode = WhisperMode.HINT
        self._mode_buttons: dict[WhisperMode, QPushButton] = {}
        self._prefs = load_config().get("preferences", {})

        self.setObjectName("GraceMenu")
        self.setFixedWidth(MENU_WIDTH)
        apply_overlay_window(self)
        self.setStyleSheet(MENU_STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        title = QLabel("赐福开口")
        title.setFont(QFont(".AppleSystemUIFont", 11))
        layout.addWidget(title)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        for mode in WhisperMode:
            button = QPushButton(MODE_LABELS[mode])
            button.setCheckable(True)
            button.clicked.connect(lambda checked, m=mode: self._select_mode(m))
            self._mode_buttons[mode] = button
            mode_row.addWidget(button)
        layout.addLayout(mode_row)
        self._mode_buttons[WhisperMode.HINT].setChecked(True)

        self._topic_combo = QComboBox()
        self._populate_topics()
        layout.addWidget(self._topic_combo)

        self._question_input = QLineEdit()
        self._question_input.setPlaceholderText("可选：一句话问题")
        layout.addWidget(self._question_input)

        options_row = QHBoxLayout()
        options_row.setSpacing(12)
        self._screenshot_check = QCheckBox("附带截图")
        self._screenshot_check.setChecked(bool(self._prefs.get("include_screenshot", True)))
        self._combat_check = QCheckBox("战斗中")
        self._combat_check.setChecked(bool(self._prefs.get("in_combat", False)))
        options_row.addWidget(self._screenshot_check)
        options_row.addWidget(self._combat_check)
        layout.addLayout(options_row)

        voice_row = QHBoxLayout()
        voice_row.setSpacing(12)
        self._tts_check = QCheckBox("朗读")
        self._tts_check.setChecked(bool(self._prefs.get("tts_enabled", True)))
        self._nudge_check = QCheckBox("轻提醒")
        self._nudge_check.setChecked(bool(self._prefs.get("soft_nudge_enabled", True)))
        voice_row.addWidget(self._tts_check)
        voice_row.addWidget(self._nudge_check)
        layout.addLayout(voice_row)

        submit = QPushButton("寻求低语")
        submit.clicked.connect(self._on_submit)
        layout.addWidget(submit)

        hint = QLabel("Esc 取消 · Alt+G 唤起")
        hint.setFont(QFont(".AppleSystemUIFont", 9))
        hint.setStyleSheet("color: rgba(180, 170, 150, 180);")
        layout.addWidget(hint)

        self.adjustSize()

    def _populate_topics(self) -> None:
        self._topic_combo.clear()
        type_labels = {"boss": "Boss", "region": "区域", "term": "术语"}
        for entry in self._knowledge.list_topics():
            label = type_labels.get(entry.type, entry.type)
            self._topic_combo.addItem(f"{label} · {entry.name}", entry.id)

        last_id = self._prefs.get("last_topic_id")
        if last_id:
            index = self._topic_combo.findData(last_id)
            if index >= 0:
                self._topic_combo.setCurrentIndex(index)

    def _select_mode(self, mode: WhisperMode) -> None:
        self._mode = mode
        for item_mode, button in self._mode_buttons.items():
            button.setChecked(item_mode == mode)
        if mode == WhisperMode.EXPLAIN and not self._combat_check.isChecked():
            self._screenshot_check.setChecked(False)
        elif mode in (WhisperMode.HINT, WhisperMode.RESCUE):
            if self._prefs.get("include_screenshot", True):
                self._screenshot_check.setChecked(True)

    def _current_entry(self) -> KnowledgeEntry | None:
        entry_id = self._topic_combo.currentData()
        if not entry_id:
            return None
        return self._knowledge.get_entry(str(entry_id))

    def _on_submit(self) -> None:
        entry = self._current_entry()
        if entry is None:
            return

        include_screenshot = self._screenshot_check.isChecked()
        in_combat = self._combat_check.isChecked()
        tts_enabled = self._tts_check.isChecked()
        soft_nudge_enabled = self._nudge_check.isChecked()

        save_preferences(
            last_topic_id=entry.id,
            include_screenshot=include_screenshot,
            in_combat=in_combat,
            tts_enabled=tts_enabled,
            soft_nudge_enabled=soft_nudge_enabled,
        )

        request = WhisperRequest(
            mode=self._mode,
            topic_id=entry.id,
            topic_name=entry.name,
            topic_type=entry.type,
            question=self._question_input.text().strip(),
            include_screenshot=include_screenshot,
            in_combat=in_combat,
        )
        self.hide()
        self.submitted.emit(request)

    def open_near_grace(self) -> None:
        self._prefs = load_config().get("preferences", {})
        if self._position_fn:
            self._position_fn()
        self._question_input.clear()

        last_id = self._prefs.get("last_topic_id")
        if last_id:
            index = self._topic_combo.findData(last_id)
            if index >= 0:
                self._topic_combo.setCurrentIndex(index)

        self._screenshot_check.setChecked(bool(self._prefs.get("include_screenshot", True)))
        self._combat_check.setChecked(bool(self._prefs.get("in_combat", False)))
        self._tts_check.setChecked(bool(self._prefs.get("tts_enabled", True)))
        self._nudge_check.setChecked(bool(self._prefs.get("soft_nudge_enabled", True)))
        self.show()
        present_overlay(self)
        self.raise_()
        self._question_input.setFocus()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.cancelled.emit()
            return
        super().keyPressEvent(event)
