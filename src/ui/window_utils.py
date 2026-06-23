"""Overlay window flags and platform-specific always-on-top helpers."""

from __future__ import annotations

import sys

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QWidget


def configure_overlay_app(app: QApplication) -> None:
    """macOS: run as accessory app so overlay visibility does not steal focus."""
    if sys.platform != "darwin":
        return

    try:
        from Cocoa import NSApp, NSApplicationActivationPolicyAccessory

        NSApp.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    except Exception:
        pass

    app.setQuitOnLastWindowClosed(True)


def overlay_window_flags() -> Qt.WindowType:
    """Return window flags for a game overlay."""
    flags = (
        Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.WindowStaysOnTopHint
        | Qt.WindowType.WindowDoesNotAcceptFocus
    )
    if sys.platform != "darwin":
        flags |= Qt.WindowType.Tool
    return flags


def apply_overlay_window(widget: QWidget) -> None:
    """Apply overlay flags and transparency attributes."""
    widget.setWindowFlags(overlay_window_flags())
    widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    widget.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
    widget.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
    widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    widget.setAutoFillBackground(False)


def _macos_ns_window(widget: QWidget):
    win_id = int(widget.winId())
    if win_id == 0:
        return None

    try:
        from ctypes import c_void_p

        import objc

        view = objc.objc_object(c_void_p=c_void_p(win_id))
        return view.window()
    except Exception:
        return None


def elevate_macos_window(widget: QWidget, *, order_front: bool = False) -> None:
    """Raise native window level without making GraceGuide the key application."""
    if sys.platform != "darwin":
        return

    ns_window = _macos_ns_window(widget)
    if ns_window is None:
        return

    try:
        from Cocoa import (
            NSStatusWindowLevel,
            NSWindowCollectionBehaviorCanJoinAllSpaces,
            NSWindowCollectionBehaviorFullScreenAuxiliary,
            NSWindowCollectionBehaviorStationary,
        )

        ns_window.setLevel_(NSStatusWindowLevel)
        ns_window.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorStationary
            | NSWindowCollectionBehaviorFullScreenAuxiliary
        )
        ns_window.setHidesOnDeactivate_(False)
        if order_front:
            # orderFrontRegardless keeps z-order without activating the Python app.
            ns_window.orderFrontRegardless()
    except Exception:
        pass


def present_overlay(widget: QWidget) -> None:
    """Show overlay above other windows without stealing keyboard focus."""
    if sys.platform == "darwin":
        elevate_macos_window(widget, order_front=True)
        return

    widget.raise_()


def finalize_overlay(widget: QWidget) -> None:
    """Call after show() to apply non-activating always-on-top behavior."""
    present_overlay(widget)
