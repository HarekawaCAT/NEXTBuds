"""Windows 全局热键（RegisterHotKey + nativeEventFilter）。

不依赖第三方库，只用 ctypes 调 user32。
"""

from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes
from typing import Callable

from PySide6.QtCore import QAbstractNativeEventFilter

log = logging.getLogger("nextbuds.hotkeys")

WM_HOTKEY = 0x0312

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_MODIFIERS = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "meta": MOD_WIN,
}

_VK_NAMES = {
    "esc": 0x1B, "escape": 0x1B, "space": 0x20, "tab": 0x09, "enter": 0x0D,
    "backspace": 0x08, "delete": 0x2E, "del": 0x2E, "insert": 0x2D,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "minus": 0xBD, "equal": 0xBB, "comma": 0xBC, "period": 0xBE,
    "slash": 0xBF, "semicolon": 0xBA, "quote": 0xDE,
    "bracketleft": 0xDB, "bracketright": 0xDD, "backslash": 0xDC, "grave": 0xC0,
}

_user32 = ctypes.WinDLL("user32", use_last_error=True)


def parse_combo(combo: str) -> tuple[int, int] | None:
    """'Ctrl+Alt+H' → (modifiers, virtual-key)；无法解析返回 None。"""
    if not combo:
        return None
    parts = [p.strip() for p in combo.split("+") if p.strip()]
    if not parts:
        return None

    mods = 0
    key = None
    for part in parts:
        low = part.lower()
        if low in _MODIFIERS:
            mods |= _MODIFIERS[low]
            continue
        if key is not None:
            return None  # 两个主键，不合法
        key = part

    if key is None or not mods:
        return None

    key_low = key.lower()
    if len(key) == 1 and key.isalnum():
        vk = ord(key.upper())
    elif key_low in _VK_NAMES:
        vk = _VK_NAMES[key_low]
    elif key_low.startswith("f") and key_low[1:].isdigit() and 1 <= int(key_low[1:]) <= 24:
        vk = 0x70 + int(key_low[1:]) - 1
    else:
        return None
    return mods, vk


class HotkeyManager(QAbstractNativeEventFilter):
    """注册若干全局热键，按下时回调 callbacks[name]。"""

    def __init__(self, app, callbacks: dict[str, Callable[[], None]]):
        super().__init__()
        self._app = app
        self._callbacks = callbacks
        self._combos: dict[str, str] = {}
        self._ids: dict[str, int] = {}
        self._registered: set[int] = set()
        app.installNativeEventFilter(self)

    # ---- 注册

    def register(self, name: str, combo: str) -> bool:
        parsed = parse_combo(combo)
        if parsed is None:
            log.warning("热键格式无效：%s = %s", name, combo)
            return False

        self.unregister(name)

        mods, vk = parsed
        hotkey_id = 0xB400 + (abs(hash(name)) % 0x1000)
        while hotkey_id in self._registered:
            hotkey_id += 1

        if not _user32.RegisterHotKey(None, hotkey_id, mods | MOD_NOREPEAT, vk):
            err = ctypes.get_last_error()
            log.warning("热键注册失败：%s = %s（WinError %s）", name, combo, err)
            return False

        self._registered.add(hotkey_id)
        self._ids[name] = hotkey_id
        self._combos[name] = combo
        log.info("热键已注册：%s = %s (id=%#x)", name, combo, hotkey_id)
        return True

    def unregister(self, name: str) -> None:
        hotkey_id = self._ids.pop(name, None)
        if hotkey_id is None:
            return
        _user32.UnregisterHotKey(None, hotkey_id)
        self._registered.discard(hotkey_id)
        self._combos.pop(name, None)

    def unregister_all(self) -> None:
        for name in list(self._ids):
            self.unregister(name)

    @property
    def combos(self) -> dict[str, str]:
        return dict(self._combos)

    # ---- 事件

    def nativeEventFilter(self, event_type, message):
        if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            try:
                msg = wintypes.MSG.from_address(int(message))
            except Exception:
                return False, 0
            if msg.message == WM_HOTKEY:
                self._dispatch(int(msg.wParam))
        return False, 0

    def _dispatch(self, hotkey_id: int) -> None:
        for name, hid in self._ids.items():
            if hid == hotkey_id:
                callback = self._callbacks.get(name)
                if callback:
                    try:
                        callback()
                    except Exception:
                        log.exception("热键回调出错：%s", name)
                return

# ---- 测试辅助：模拟发送按键（仅用于自检）

_VK_MODS = {"Ctrl": 0x11, "Alt": 0x12, "Shift": 0x10, "Win": 0x5B}
_KEYEVENTF_KEYUP = 0x0002


def send_combo(combo: str) -> bool:
    """按下并松开一个组合键，用于端到端自检。"""
    parsed = parse_combo(combo)
    if parsed is None:
        return False
    mods, vk = parsed

    mods_order = [(MOD_CONTROL, "Ctrl"), (MOD_ALT, "Alt"), (MOD_SHIFT, "Shift"), (MOD_WIN, "Win")]
    pressed = [name for flag, name in mods_order if mods & flag]

    for name in pressed:
        _user32.keybd_event(_VK_MODS[name], 0, 0, 0)
    _user32.keybd_event(vk, 0, 0, 0)
    _user32.keybd_event(vk, 0, _KEYEVENTF_KEYUP, 0)
    for name in reversed(pressed):
        _user32.keybd_event(_VK_MODS[name], 0, _KEYEVENTF_KEYUP, 0)
    return True