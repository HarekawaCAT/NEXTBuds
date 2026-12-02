"""验证面板与设置窗口的降噪状态双向同步。"""

import asyncio
import json
import logging
import sys

sys.path.insert(0, r"E:\GitHub\NEXTBuds\app")

import qasync
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from main import PanelWindow, SettingsWindow
from ofb_bridge import OfbBridge

DEVICE = "HUAWEI FreeBuds Pro 2"
ADDRESS = "30:66:D0:77:9C:37"

PANEL_PROBE = (
    "JSON.stringify({"
    'mode: document.querySelector("#ancSeg button[aria-pressed=\\"true\\"]")?.dataset.mode,'
    'label: document.getElementById("ancLabel")?.textContent'
    "})"
)
SETTINGS_PROBE = (
    "JSON.stringify({"
    'mode: document.querySelector(\'#devCards .anc-slot[aria-pressed="true"]\')?.dataset.mode,'
    'battery: document.querySelector(\'#devCards [data-dev="connected"] .dev-sub\')?.textContent,'
    'name: document.querySelector(\'#devCards [data-dev="connected"] .dev-name\')?.textContent,'
    'cards: document.querySelectorAll("#devCards [data-dev]").length'
    "})"
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
app = QApplication(sys.argv)
loop = qasync.QEventLoop(app)
asyncio.set_event_loop(loop)

bridge = OfbBridge(DEVICE, ADDRESS, loop=loop)
panel = PanelWindow(bridge)
panel.show()
settings = SettingsWindow(bridge)
settings.show()


def probe(label: str, done) -> None:
    results = {}

    def maybe_finish() -> None:
        if len(results) == 2:
            print(f"[{label}] {json.dumps(results, ensure_ascii=False)}", flush=True)
            done()

    panel.view.page().runJavaScript(PANEL_PROBE, 0, lambda v: (results.__setitem__("panel", json.loads(v or "{}")), maybe_finish()))
    settings.view.page().runJavaScript(SETTINGS_PROBE, 0, lambda v: (results.__setitem__("settings", json.loads(v or "{}")), maybe_finish()))


def click_settings(mode: str, done) -> None:
    js = (
        "(() => { const b = [...document.querySelectorAll('#devCards .anc-slot')]"
        f".find(x => x.dataset.mode === '{mode}'); if (b) b.click(); return !!b; }})()"
    )
    settings.view.page().runJavaScript(js, 0, lambda v: print(f"click {mode}: {v}", flush=True))


def step_initial() -> None:
    probe("initial", lambda: click_settings("awareness", None) or QTimer.singleShot(5000, step_after))


def step_after() -> None:
    probe("after-settings-click", lambda: loop.stop())


QTimer.singleShot(9000, step_initial)

with loop:
    loop.run_forever()
