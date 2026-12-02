"""真机验证：启动引擎，等待快照，打印结果。"""

import json
import logging
import sys

sys.path.insert(0, r"E:\GitHub\NEXTBuds\app")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from ofb_bridge import OfbBridge

DEVICE = "HUAWEI FreeBuds Pro 2"
ADDRESS = "30:66:D0:77:9C:37"

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("openfreebuds").setLevel(logging.DEBUG)
app = QApplication(sys.argv)
bridge = OfbBridge(DEVICE, ADDRESS)
snapshots: list[str] = []

bridge.signals.snapshot.connect(lambda text: (snapshots.append(text), print("SNAP", text, flush=True)))
bridge.signals.toast.connect(lambda text: print("TOAST", text, flush=True))


def finish() -> None:
    if snapshots:
        latest = json.loads(snapshots[-1])
        print("SUMMARY", json.dumps({
            "connected": latest.get("connected"),
            "battery": latest.get("battery"),
            "ancMode": latest.get("ancMode"),
            "level": latest.get("level"),
            "modes": latest.get("modes"),
            "levels": latest.get("levels"),
            "voice": latest.get("voice"),
            "name": latest.get("name"),
            "infoKeys": sorted((latest.get("info") or {}).keys()),
        }, ensure_ascii=False), flush=True)
    print("COUNT", len(snapshots), flush=True)
    app.exit(0 if snapshots else 1)


QTimer.singleShot(25000, finish)
app.exec()
