"""验证：菜单设置按钮、真实设备列表、托盘叠放电量。"""

import asyncio
import logging
import sys

sys.path.insert(0, r"E:\GitHub\NEXTBuds\app")

import qasync
from PySide6.QtCore import QSize, QTimer
from PySide6.QtWidgets import QApplication

from main import TrayApp, make_tray_icon
from ofb_bridge import OfbBridge

DEVICE = "HUAWEI FreeBuds Pro 2"
ADDRESS = "30:66:D0:77:9C:37"

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = QApplication(sys.argv)
loop = qasync.QEventLoop(app)
asyncio.set_event_loop(loop)

bridge = OfbBridge(DEVICE, ADDRESS, loop=loop)
tray = TrayApp(app, bridge)
tray.panel.popup_near_tray()

MENU_PROBE = (
    "JSON.stringify({"
    'devices: [...document.querySelectorAll("#menu .menu-device")].map(n => n.textContent.replace(/\\s+/g, " ").trim()),'
    'checked: document.querySelector("#menu .menu-device[aria-checked=\\"true\\"]")?.textContent.trim()'
    "})"
)


def step_devices() -> None:
    tray.panel.view.page().runJavaScript(MENU_PROBE, 0, on_devices)


def on_devices(value) -> None:
    print("MENU", value, flush=True)
    tray.panel.view.page().runJavaScript(
        "document.querySelector('#menu .menu-item[data-action=\"settings\"]').click()"
    )
    QTimer.singleShot(3500, step_check_settings)


def step_check_settings() -> None:
    settings = tray._settings
    print("settings opened:", bool(settings and settings.isVisible()), flush=True)
    icon = make_tray_icon((86, 84))
    icon.pixmap(QSize(32, 32)).save(r"E:\GitHub\NEXTBuds\dist\_tray_pair.png")
    print("saved tray preview", flush=True)
    loop.stop()


QTimer.singleShot(9000, step_devices)

with loop:
    loop.run_forever()
