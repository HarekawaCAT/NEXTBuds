"""真机读写验证（qasync 主线程循环）。"""

import asyncio
import json
import logging
import sys

sys.path.insert(0, r"E:\GitHub\NEXTBuds\app")

import qasync
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from ofb_bridge import OfbBridge

DEVICE = "HUAWEI FreeBuds Pro 2"
ADDRESS = "30:66:D0:77:9C:37"

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("openfreebuds").setLevel(logging.DEBUG)
app = QApplication(sys.argv)
loop = qasync.QEventLoop(app)
asyncio.set_event_loop(loop)

bridge = OfbBridge(DEVICE, ADDRESS, loop=loop)
snapshots: list[dict] = []


def on_snapshot(text: str) -> None:
    data = json.loads(text)
    snapshots.append(data)
    print(
        "SNAP mode=%s level=%s battery=%s levels=%s"
        % (
            data.get("ancMode"),
            data.get("level"),
            [(b["label"], b["value"]) for b in data.get("battery", [])],
            [lvl["label"] for lvl in data.get("levels", [])],
        ),
        flush=True,
    )


bridge.signals.snapshot.connect(on_snapshot)
bridge.signals.toast.connect(lambda t: print("TOAST", t, flush=True))

QTimer.singleShot(6000, lambda: (print("SEND anc", flush=True), bridge.handle("setAncMode", ["anc"])))
QTimer.singleShot(12000, lambda: (print("SEND awareness", flush=True), bridge.handle("setAncMode", ["awareness"])))
QTimer.singleShot(18000, lambda: (print("SEND off", flush=True), bridge.handle("setAncMode", ["off"])))
QTimer.singleShot(24000, lambda: loop.stop())

with loop:
    loop.run_forever()
