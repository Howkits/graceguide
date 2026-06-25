from __future__ import annotations

from typing import Any, Callable

from pynput import keyboard

from src.config import load_config

_MODIFIER_MAP = {
    "alt": keyboard.Key.alt,
    "alt_l": keyboard.Key.alt_l,
    "alt_r": keyboard.Key.alt_r,
    "ctrl": keyboard.Key.ctrl,
    "ctrl_l": keyboard.Key.ctrl_l,
    "ctrl_r": keyboard.Key.ctrl_r,
    "shift": keyboard.Key.shift,
    "shift_l": keyboard.Key.shift_l,
    "shift_r": keyboard.Key.shift_r,
    "cmd": keyboard.Key.cmd,
    "cmd_l": keyboard.Key.cmd,
    "cmd_r": keyboard.Key.cmd_r,
}


def _hotkey_config() -> dict[str, Any]:
    config = load_config()
    return config.get("hotkey", {})


def _parse_modifiers(names: list[str]) -> set:
    keys: set = set()
    for name in names:
        key = _MODIFIER_MAP.get(name.lower())
        if key is not None:
            keys.add(key)
    return keys


def _parse_key(name: str):
    lowered = name.lower()
    if len(lowered) == 1:
        return keyboard.KeyCode.from_char(lowered)
    special = getattr(keyboard.Key, lowered, None)
    if special is not None:
        return special
    return keyboard.KeyCode.from_char(lowered)


class GlobalHotkey:
    """Global hotkey listener (runs pynput in a background thread)."""

    def __init__(self, on_activate: Callable[[], None]) -> None:
        self._on_activate = on_activate
        self._listener: keyboard.Listener | None = None
        self._required_modifiers: set = set()
        self._trigger_key = None
        self._pressed_modifiers: set = set()

    def start(self) -> None:
        cfg = _hotkey_config()
        if not cfg.get("enabled", True):
            return

        modifiers = cfg.get("modifiers", ["alt"])
        key_name = cfg.get("key", "g")
        self._required_modifiers = _parse_modifiers(modifiers)
        self._trigger_key = _parse_key(key_name)

        self._listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
        )
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None

    def _on_press(self, key) -> None:
        if key in self._required_modifiers:
            self._pressed_modifiers.add(key)
            return

        if key == self._trigger_key and self._modifiers_match():
            self._on_activate()

    def _on_release(self, key) -> None:
        if key in self._pressed_modifiers:
            self._pressed_modifiers.discard(key)

    def _modifiers_match(self) -> bool:
        if not self._required_modifiers:
            return True
        return self._required_modifiers.issubset(self._pressed_modifiers)
