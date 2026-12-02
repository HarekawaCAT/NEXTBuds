"""界面调用处理器。"""

from __future__ import annotations

import copy
import json
import logging

log = logging.getLogger("nextbuds.bridge")

SNAPSHOT = {
    "stateKey": "connected",
    "ancMode": "anc",
    "device": {
        "key": "connected",
        "name": "HUAWEI FreeBuds Pro 2",
        "connected": True,
        "battery": [
            {"label": "左耳", "value": 100},
            {"label": "右耳", "value": 98},
            {"label": "充电盒", "value": 64},
        ],
        "capabilities": {
            "anc": True,
            "awareness": True,
            "levels": True,
            "voice": True,
            "ear": True,
        },
    },
}


class MockBridge:
    def __init__(self):
        self._snapshot = copy.deepcopy(SNAPSHOT)
        self._connected = True
        self.on_send = None
        self.on_hotkey = None
        self.on_open_settings = None
        self.on_quit = None

    def handle(self, method: str, args: list[str]) -> None:
        handler = getattr(self, f"_do_{method}", None)
        if handler is None:
            log.warning("未知方法：%s", method)
            return
        handler(*args)

    def _do_openSettings(self, *_):
        if self.on_open_settings:
            self.on_open_settings()

    def _do_quit(self, *_):
        if self.on_quit:
            self.on_quit()

    def _do_getSnapshot(self, *_):
        self.push()

    def _do_setAncMode(self, mode):
        log.info("setAncMode %s", mode)
        self._snapshot["ancMode"] = mode
        self.push()

    def _do_setAncLevel(self, level):
        log.info("setAncLevel %s", level)

    def _do_setProperty(self, key, value):
        log.info("setProperty %s=%s", key, value)

    def _do_setConnected(self, value):
        log.info("setConnected %s", value)
        want = value == "true"
        if want == self._connected:
            return
        self._connected = want
        self._snapshot["stateKey"] = "connected" if want else "disconnected"
        self.push()

    def _do_setHotkey(self, key_id, combo):
        log.info("setHotkey %s=%s", key_id, combo)
        if self.on_hotkey:
            self.on_hotkey(key_id, combo)

    def _do_setTheme(self, mode):
        log.info("setTheme %s", mode)

    def push(self) -> None:
        if self.on_send:
            self.on_send(json.dumps(self._snapshot, ensure_ascii=False))

    def notify(self, text: str) -> None:
        if self.on_send:
            self.on_send(json.dumps({"toast": text}, ensure_ascii=False))
