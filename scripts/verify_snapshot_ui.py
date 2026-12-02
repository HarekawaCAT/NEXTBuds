"""用一份合成快照验证界面渲染（需 QT_QPA_PLATFORM=offscreen）。"""

import json
import sys

sys.path.insert(0, r"app")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from bridge import MockBridge
from main import BridgeView, page_url

SNAP = {
    "connected": True,
    "charging": False,
    "battery": [
        {"label": "左耳", "value": 100},
        {"label": "右耳", "value": 18},
        {"label": "充电盒", "value": 64},
    ],
    "ancMode": "anc",
    "level": 2,
    "modes": ["off", "anc", "awareness"],
    "levels": [
        {"value": 1, "label": "轻度"},
        {"value": 0, "label": "均衡"},
        {"value": 2, "label": "深度"},
    ],
    "voice": False,
    "name": "HUAWEI FreeBuds Pro 2",
    "firmware": "HarmonyOS 4.2.0.258",
    "info": {
        "device_model": "BTFT0006",
        "software_ver": "HarmonyOS 4.2.0.258",
        "serial_number": "8UUXC22831178495",
    },
}

PROBE = (
    "JSON.stringify({"
    'header: document.getElementById("devName").textContent,'
    'tray: document.getElementById("trayBats").textContent,'
    'chips: [...document.querySelectorAll("#levels .chip")].map(c => c.textContent + ":" + c.getAttribute("aria-pressed")),'
    'cardName: document.querySelector(\'#devCards [data-dev="connected"] .dev-name\').textContent,'
    'cardSub: document.querySelector(\'#devCards [data-dev="connected"] .dev-sub\').textContent,'
    'infoRows: document.querySelectorAll("#info-connected tbody tr").length,'
    'firstInfo: document.querySelector("#info-connected tbody tr")?.textContent'
    "})"
)

app = QApplication(sys.argv)
bridge = MockBridge()
view = BridgeView(bridge)
view.resize(820, 640)


def on_load(ok: bool) -> None:
    print("loaded", ok, flush=True)
    view.page().runJavaScript("window.NEXTBuds.applySnapshot(%s)" % json.dumps(json.dumps(SNAP)))
    view.page().runJavaScript("document.querySelector('#devCards [data-dev=\"connected\"] [data-expand]').click()")
    QTimer.singleShot(900, check)


def check() -> None:
    view.page().runJavaScript(PROBE, 0, lambda result: (print("RESULT", result, flush=True), app.exit(0)))


view.loadFinished.connect(on_load)
view.load(page_url(panel=False))
QTimer.singleShot(15000, lambda: (print("TIMEOUT", flush=True), app.exit(1)))
app.exec()
