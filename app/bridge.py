"""QWebChannel 桥对象：界面 ↔ 宿主。

界面侧调用约定见 docs/bridge.md。
当前实现是 MockBridge：不连接真实设备，只回放演示数据，
用于验证「界面能通过桥拿到数据并驱动渲染」。

接 OpenFreebuds 时新增 OfbBridge（同样的槽/信号），main.py 里换一行即可。
"""

from __future__ import annotations

import json
import logging

from PySide6.QtCore import QObject, Signal, Slot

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


class MockBridge(QObject):
    """演示用桥：记录界面调用，并在状态变化时回推快照。"""

    stateChanged = Signal(str)
    hotkeyRequested = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._snapshot = json.loads(json.dumps(SNAPSHOT))
        self._connected = True

    # ---- 宿主 → 界面

    @Slot(result=str)
    def getSnapshot(self) -> str:
        log.info("getSnapshot")
        return json.dumps(self._snapshot, ensure_ascii=False)

    @Slot(str, result=bool)
    def setAncMode(self, mode: str) -> bool:
        log.info("setAncMode %s", mode)
        self._snapshot["ancMode"] = mode
        self.push()
        return True

    @Slot(int, result=bool)
    def setAncLevel(self, level: int) -> bool:
        log.info("setAncLevel %s", level)
        return True

    @Slot(str, str, result=bool)
    def setProperty(self, key: str, value: str) -> bool:
        log.info("setProperty %s=%s", key, value)
        return True

    @Slot(str, result=bool)
    def setConnected(self, value: str) -> bool:
        log.info("setConnected %s", value)
        want = value == "true"
        if want == self._connected:
            return True
        self._connected = want
        self._snapshot["stateKey"] = "connected" if want else "disconnected"
        self.push()
        return True

    @Slot(str, str, result=bool)
    def setHotkey(self, key_id: str, combo: str) -> bool:
        log.info("setHotkey %s=%s", key_id, combo)
        self.hotkeyRequested.emit(key_id, combo)
        return True

    @Slot(str, result=bool)
    def setTheme(self, mode: str) -> bool:
        log.info("setTheme %s", mode)
        return True

    # ---- 界面 → 宿主

    def push(self) -> None:
        """把当前快照推给界面（真实实现里由设备事件触发）。"""
        self.stateChanged.emit(json.dumps(self._snapshot, ensure_ascii=False))

    def notify(self, text: str) -> None:
        """让界面弹一条 toast。"""
        self.stateChanged.emit(json.dumps({"toast": text}, ensure_ascii=False))
