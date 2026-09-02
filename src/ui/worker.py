from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal

from src.input.tts import speak
from src.llm.generator import WhisperGenerator
from src.llm.types import WhisperRequest


class WhisperWorker(QThread):
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, request: WhisperRequest, parent=None) -> None:
        super().__init__(parent)
        self._request = request
        self._generator = WhisperGenerator()

    def run(self) -> None:
        try:
            result = self._generator.generate(self._request)
            self.finished.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class TtsWorker(QThread):
    finished = pyqtSignal()

    def __init__(self, text: str, parent=None) -> None:
        super().__init__(parent)
        self._text = text

    def run(self) -> None:
        try:
            speak(self._text)
        except Exception:
            pass
        self.finished.emit()
