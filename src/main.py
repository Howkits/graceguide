from __future__ import annotations

import sys

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QApplication

from src.config import load_config, save_window_position
from src.input.hotkey import GlobalHotkey
from src.ui.grace_widget import COMPACT_HEIGHT, COMPACT_WIDTH, GraceWidget
from src.ui.window_utils import apply_overlay_window, configure_overlay_app, finalize_overlay


def _default_position(app: QGuiApplication) -> tuple[int, int]:
    screen = app.primaryScreen()
    if screen is None:
        return 100, 100
    geometry = screen.availableGeometry()
    margin = 40
    x = geometry.right() - COMPACT_WIDTH - margin
    y = geometry.bottom() - COMPACT_HEIGHT - margin
    return x, y


class HotkeyBridge(QObject):
    activated = pyqtSignal()


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("GraceGuide")
    configure_overlay_app(app)

    config = load_config()
    fade_seconds = int(config.get("whisper", {}).get("fade_seconds", 12))

    window = GraceWidget(fade_seconds=fade_seconds, on_request_quit=app.quit)
    apply_overlay_window(window)

    wx = config.get("window", {}).get("x")
    wy = config.get("window", {}).get("y")
    if wx is None or wy is None:
        wx, wy = _default_position(app)
    window.move(int(wx), int(wy))
    window.show()
    finalize_overlay(window)

    def persist_position(x: int, y: int) -> None:
        save_window_position(x, y)

    window.moved.connect(persist_position)

    bridge = HotkeyBridge()
    hotkey = GlobalHotkey(on_activate=bridge.activated.emit)
    hotkey.start()
    bridge.activated.connect(window.open_menu_from_hotkey)
    app.aboutToQuit.connect(hotkey.stop)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run())
