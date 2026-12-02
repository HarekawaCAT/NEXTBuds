"""真机端到端：面板单独展示，逐状态截图并校验 DOM。"""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\GitHub\NEXTBuds\app")

import qasync
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from main import PanelWindow, SettingsWindow
from ofb_bridge import OfbBridge

DEVICE = "HUAWEI FreeBuds Pro 2"
ADDRESS = "30:66:D0:77:9C:37"
OUT = Path(r"E:\GitHub\NEXTBuds\dist\e2e")
OUT.mkdir(parents=True, exist_ok=True)

PROBE = (
    "JSON.stringify({"
    'mode: document.querySelector("#ancSeg button[aria-pressed=\\"true\\"]")?.dataset.mode,'
    'label: document.getElementById("ancLabel")?.textContent,'
    'chips: [...document.querySelectorAll("#levels .chip")].map(c => c.textContent),'
    'levelsShown: getComputedStyle(document.getElementById("levels")).display,'
    'tray: document.getElementById("trayBats")?.textContent'
    "})"
)

app = QApplication(sys.argv)
loop = qasync.QEventLoop(app)
asyncio.set_event_loop(loop)

bridge = OfbBridge(DEVICE, ADDRESS, loop=loop)
state = {"snap": None}
bridge.signals.snapshot.connect(lambda t: state.__setitem__("snap", json.loads(t)))
bridge.signals.toast.connect(lambda t: print("TOAST", t, flush=True))

panel = PanelWindow(bridge)
panel.move(120, 120)
panel.show()
panel.raise_()
panel.activateWindow()

steps = [
    ("01-panel-initial", None),
    ("02-panel-awareness", "awareness"),
    ("03-panel-off", "off"),
    ("04-panel-anc", "anc"),
]


def run_step(index: int) -> None:
    if index >= len(steps):
        settings = SettingsWindow(bridge)
        settings.move(600, 120)
        settings.show()
        settings.raise_()

        def grab_settings() -> None:
            settings.grab().save(str(OUT / "05-settings.png"))
            print("saved 05-settings.png", flush=True)
            loop.stop()

        QTimer.singleShot(6000, grab_settings)
        return

    name, mode = steps[index]
    if mode:
        bridge.handle("setAncMode", [mode])

    def do_probe() -> None:
        probe_and_grab(index, name)

    QTimer.singleShot(0 if not mode else 4000, do_probe)


def probe_and_grab(index: int, name: str) -> None:
    def on_probe(value) -> None:
        print(f"[{name}] {value}", flush=True)
        panel.show()
        panel.raise_()
        panel.activateWindow()
        QTimer.singleShot(500, lambda: (panel.grab().save(str(OUT / f"{name}.png")),
                                        print("saved", name, flush=True),
                                        QTimer.singleShot(500, lambda: run_step(index + 1))))

    panel.view.page().runJavaScript(PROBE, 0, on_probe)


QTimer.singleShot(10000, lambda: run_step(0))

with loop:
    loop.run_forever()
