"""NEXTBuds 桌面外壳。"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

import qasync

from PySide6.QtCore import QEvent, QRectF, QTimer, QUrl, Qt
from PySide6.QtGui import QAction, QColor, QCursor, QFont, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWebEngineWidgets import QWebEngineView

from icon import app_icon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QVBoxLayout, QWidget

from bridge import MockBridge
from hotkeys import HotkeyManager

if getattr(sys, "frozen", False):
    ROOT = Path(sys._MEIPASS)
else:
    ROOT = Path(__file__).resolve().parent.parent
UI_FILE = ROOT / "design" / "mockup.html"

PANEL_WIDTH = 372
PANEL_FALLBACK_HEIGHT = 520
SETTINGS_SIZE = (780, 600)
POLL_MS = 120

DEFAULT_HOTKEYS = {
    "panel": "Ctrl+Alt+H",
    "connect": "Ctrl+Alt+B",
    "cycle": "Ctrl+Alt+A",
    "anc": "Ctrl+Alt+1",
    "off": "Ctrl+Alt+2",
    "awareness": "Ctrl+Alt+3",
}

ANC_ORDER = ["anc", "off", "awareness"]

log = logging.getLogger("nextbuds")


def detect_device() -> tuple[str, str] | None:
    """在已配对设备里找一台受支持的耳机。"""
    try:
        from openfreebuds.driver import DEVICE_TO_DRIVER_MAP
    except Exception:
        return None
    try:
        from bt_win32 import list_paired
    except Exception:
        return None

    paired = [d for d in list_paired() if d["name"] in DEVICE_TO_DRIVER_MAP]
    if not paired:
        return None
    connected = [d for d in paired if d["connected"]]
    device = (connected or paired)[0]
    return device["name"], device["address"]


def is_portable() -> bool:
    if not getattr(sys, "frozen", False):
        return False
    return (Path(sys.executable).parent / "portable.marker").exists()


def setup_portable_storage(app: QApplication) -> None:
    if not is_portable():
        return
    from PySide6.QtWebEngineCore import QWebEngineProfile

    base = Path(sys.executable).parent
    data = base / "data"
    (data / "profile").mkdir(parents=True, exist_ok=True)
    (data / "cache").mkdir(parents=True, exist_ok=True)

    profile = QWebEngineProfile.defaultProfile()
    profile.setPersistentStoragePath(str(data / "profile"))
    profile.setCachePath(str(data / "cache"))
    log.info("便携模式：数据目录 %s", data)


def log_dir() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).parent
        if (base / "portable.marker").exists():
            return base / "data"
        return Path(os.environ.get("LOCALAPPDATA", str(base))) / "NEXTBuds"
    return Path(__file__).resolve().parent.parent / "logs"


def setup_logging() -> None:
    handlers = [logging.StreamHandler()]
    try:
        directory = log_dir()
        directory.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(directory / "nextbuds.log", encoding="utf-8"))
    except OSError:
        pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )


def exec_app(loop) -> int:
    with loop:
        loop.run_forever()
    return 0


def page_url(*, panel: bool) -> QUrl:
    url = QUrl.fromLocalFile(str(UI_FILE))
    params = ["static=1", "app=1", "panel=1" if panel else "settings=1"]
    url.setQuery("&".join(params))
    return url


class BridgeView(QWebEngineView):
    def __init__(self, bridge, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        if hasattr(bridge, "signals"):
            bridge.signals.snapshot.connect(self.send_to_page)
            bridge.signals.toast.connect(self._send_toast)
        elif hasattr(bridge, "add_listener"):
            bridge.add_listener(self.send_to_page)
        else:
            bridge.on_send = self.send_to_page

        self.loadFinished.connect(self._on_load)
        self._poll = QTimer(self)
        self._poll.setInterval(POLL_MS)
        self._poll.timeout.connect(self._drain)

    def send_to_page(self, text: str) -> None:
        self.page().runJavaScript(
            f"window.NEXTBuds && window.NEXTBuds.applySnapshot({json.dumps(text)})"
        )

    def _send_toast(self, text: str) -> None:
        self.send_to_page(json.dumps({"toast": text}, ensure_ascii=False))

    def _on_load(self, ok: bool) -> None:
        if not ok:
            return
        self.page().runJavaScript("window.NEXTBuds && window.NEXTBuds.init()")
        if hasattr(self.bridge, "handle"):
            self.bridge.handle("getSnapshot", [])
        else:
            self.bridge.push()
        self._poll.start()

    def _drain(self) -> None:
        self.page().runJavaScript(
            "JSON.stringify((window.__nbQueue || []).splice(0))", 0, self._dispatch
        )

    def _dispatch(self, payload) -> None:
        try:
            calls = json.loads(payload) if payload else []
        except (TypeError, ValueError):
            return
        for call in calls:
            try:
                self.bridge.handle(call.get("m", ""), call.get("a") or [])
            except Exception:
                log.exception("处理界面调用失败：%s", call)


def system_is_light() -> bool:
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        winreg.CloseKey(key)
        return bool(value)
    except Exception:
        return False


def battery_color(value: int) -> QColor:
    if value <= 10:
        return QColor("#e5484d")
    if value <= 20:
        return QColor("#f5a524")
    if value <= 40:
        return QColor("#f5d90a")
    return QColor("#30a46c")


def make_tray_icon(battery: tuple[int, int] | None = None) -> QIcon:
    """绘制托盘图标；给 (左耳, 右耳) 时叠放两个电量数字。"""
    icon = QIcon()
    light = system_is_light()
    for size in (16, 20, 24, 32, 48, 64):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)

        if battery is not None:
            left, right = battery
            font = QFont("Segoe UI")
            font.setBold(True)
            font.setPixelSize(max(6, int(size * 0.40)))
            p.setFont(font)
            half = size / 2
            p.setPen(QPen(battery_color(left)))
            p.drawText(QRectF(0, 0, size, half), Qt.AlignCenter, str(left))
            p.setPen(QPen(battery_color(right)))
            p.drawText(QRectF(0, half, size, half), Qt.AlignCenter, str(right))
            p.end()
            icon.addPixmap(pm)
            continue

        color = QColor("#1b1b1b") if light else QColor("#f2f2f2")
        pen = QPen(color)
        pen.setWidthF(max(1.4, size * 0.10))
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        margin = size * 0.16
        head = QRectF(margin, margin * 1.1, size - margin * 2, (size - margin * 2) * 0.92)
        p.drawArc(head, 0, 180 * 16)

        p.setPen(Qt.NoPen)
        p.setBrush(color)
        pad_w = size * 0.20
        pad_h = size * 0.30
        pad_y = size * 0.58
        p.drawRoundedRect(QRectF(size * 0.13, pad_y, pad_w, pad_h), pad_w / 2, pad_w / 2)
        p.drawRoundedRect(QRectF(size - size * 0.13 - pad_w, pad_y, pad_w, pad_h), pad_w / 2, pad_w / 2)
        p.end()
        icon.addPixmap(pm)
    return icon


class PanelWindow(QWidget):
    """托盘面板窗口。"""

    def __init__(self, bridge: MockBridge):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.view = BridgeView(bridge, self)
        self.view.page().setBackgroundColor(QColor(0, 0, 0, 0))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.resize(PANEL_WIDTH, PANEL_FALLBACK_HEIGHT)

        self.view.loadFinished.connect(self._on_load)
        self.view.load(page_url(panel=True))

    def _on_load(self, ok: bool) -> None:
        if not ok:
            return
        self.view.page().runJavaScript(
            "Math.ceil(document.querySelector('.flyout').getBoundingClientRect().height)",
            0,
            self._on_measured,
        )

    def _on_measured(self, height) -> None:
        try:
            h = int(height)
        except (TypeError, ValueError):
            return
        if h > 0:
            self.resize(PANEL_WIDTH, h)
            if self.isVisible():
                self._place()

    def event(self, e) -> bool:
        if e.type() == QEvent.WindowDeactivate and self.isVisible():
            self.hide()
        return super().event(e)

    def _place(self) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        size = self.size()
        x = area.right() - size.width() - 12
        y = area.bottom() - size.height() - 12
        log.info("panel geometry=%sx%s -> (%s,%s) screen=%s", size.width(), size.height(), x, y, area)
        self.move(x, y)

    def popup_near_tray(self) -> None:
        if not self.isVisible():
            self._place()
        self.show()
        self._place()
        self.raise_()
        self.activateWindow()
        QTimer.singleShot(120, self._place)


class SettingsWindow(QWidget):
    def __init__(self, bridge: MockBridge):
        super().__init__(None, Qt.Window)
        self.setWindowTitle("NEXTBuds")
        self.setWindowIcon(app_icon())
        self.view = BridgeView(bridge, self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.resize(*SETTINGS_SIZE)
        self.view.load(page_url(panel=False))


class TrayApp:
    """托盘、面板与设置窗口的协调器。"""

    def __init__(self, app: QApplication, bridge=None):
        self.app = app
        self.bridge = bridge or MockBridge()
        self._panel: PanelWindow | None = None
        self._settings: SettingsWindow | None = None

        self._panel = PanelWindow(self.bridge)

        self.show_battery = True
        self._battery: list[dict] = []

        self.tray = QSystemTrayIcon(app_icon())
        self.tray.setToolTip("NEXTBuds")
        self.tray.show()

        if hasattr(self.bridge, "signals"):
            self.bridge.signals.snapshot.connect(self.update_battery)
        elif hasattr(self.bridge, "add_listener"):
            self.bridge.add_listener(self.update_battery)

        if hasattr(self.bridge, "on_tray_battery"):
            self.bridge.on_tray_battery = self.set_tray_battery
        if hasattr(self.bridge, "on_open_settings"):
            self.bridge.on_open_settings = self.open_settings
        if hasattr(self.bridge, "on_quit"):
            self.bridge.on_quit = self.quit

        menu = QMenu()
        act_settings = QAction("设置", menu)
        act_settings.triggered.connect(self.open_settings)
        act_quit = QAction("退出 NEXTBuds", menu)
        act_quit.triggered.connect(self.quit)
        menu.addAction(act_settings)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self._menu = menu

        self.tray.activated.connect(self._on_tray_activated)

        self.hotkeys = HotkeyManager(
            app,
            {
                "panel": self.toggle_panel,
                "connect": self._hotkey_connect,
                "cycle": self._hotkey_cycle,
                "anc": lambda: self._hotkey_anc("anc"),
                "off": lambda: self._hotkey_anc("off"),
                "awareness": lambda: self._hotkey_anc("awareness"),
            },
        )
        for name, combo in DEFAULT_HOTKEYS.items():
            self.hotkeys.register(name, combo)
        self.bridge.on_hotkey = self._on_hotkey_request
        self.bridge.on_open_settings = self.open_settings
        self.bridge.on_quit = self.quit

    @property
    def panel(self) -> PanelWindow:
        if self._panel is None:
            self._panel = PanelWindow(self.bridge)
        return self._panel

    @property
    def settings(self) -> SettingsWindow:
        if self._settings is None:
            self._settings = SettingsWindow(self.bridge)
        return self._settings

    def _hotkey_connect(self) -> None:
        self.bridge._do_setConnected("false" if self.bridge._connected else "true")

    def _hotkey_cycle(self) -> None:
        current = self.bridge._snapshot.get("ancMode", "off")
        nxt = ANC_ORDER[(ANC_ORDER.index(current) + 1) % len(ANC_ORDER)] if current in ANC_ORDER else ANC_ORDER[0]
        self.bridge._do_setAncMode(nxt)

    def _hotkey_anc(self, mode: str) -> None:
        self.bridge._do_setAncMode(mode)

    def _on_hotkey_request(self, name: str, combo: str) -> None:
        if self.hotkeys.register(name, combo):
            self.bridge.notify(f"热键已更新：{combo}")
        else:
            self.bridge.notify(f"注册失败：{combo} 可能已被占用")

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.Trigger:
            if self.panel.isVisible():
                self.panel.hide()
            else:
                self.panel.popup_near_tray()
        elif reason == QSystemTrayIcon.DoubleClick:
            self.open_settings()

    def open_settings(self) -> None:
        self.settings.show()
        self.settings.raise_()
        self.settings.activateWindow()

    def toggle_panel(self) -> None:
        if self.panel.isVisible():
            self.panel.hide()
        else:
            self.panel.popup_near_tray()

    def update_battery(self, payload: str) -> None:
        try:
            data = json.loads(payload)
        except (TypeError, ValueError):
            return
        if isinstance(data, dict) and isinstance(data.get("battery"), list):
            self._battery = data["battery"]
            self._refresh_tray(data.get("name") or "")
            if isinstance(data.get("trayBattery"), bool):
                self.set_tray_battery(data["trayBattery"])

    def set_tray_battery(self, enabled: bool) -> None:
        self.show_battery = bool(enabled)
        self._refresh_tray("")

    def _refresh_tray(self, name: str) -> None:
        left = next((b["value"] for b in self._battery if b.get("label") == "左耳"), None)
        right = next((b["value"] for b in self._battery if b.get("label") == "右耳"), None)
        if left is None and right is None:
            pair = None
        elif left is None or right is None:
            pair = (left if left is not None else right, left if left is not None else right)
        else:
            pair = (left, right)
        if self.show_battery and pair is not None:
            self.tray.setIcon(make_tray_icon(pair))
        else:
            self.tray.setIcon(app_icon())

        parts = [name] if name else ["NEXTBuds"]
        for item in self._battery:
            parts.append(f"{item['label']} {item['value']}%")
        self.tray.setToolTip(" · ".join(parts))

    def quit(self) -> None:
        self.hotkeys.unregister_all()
        self.tray.hide()
        self.app.quit()


# ---------------------------------------------------------------- smoke tests


def _finish(name: str, ok: bool, detail: str) -> None:
    log.info("  %-9s %s  %s", name, "PASS" if ok else "FAIL", detail)
    log.info("冒烟测试结果：%s", "PASS" if ok else "FAIL")
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if ok else 1)


def run_smoke(app: QApplication, loop, page: str) -> int:
    """页面自检。"""
    is_panel = page == "panel"
    bridge = MockBridge()
    view = BridgeView(bridge)
    view.resize(400 if is_panel else 800, 560 if is_panel else 620)
    state = {"done": False, "calls": []}

    def finish(ok: bool, detail: str) -> None:
        if state["done"]:
            return
        state["done"] = True
        _finish(page, ok, detail)

    def after_probe(value) -> None:
        if not value:
            finish(False, "NEXTBuds 未就绪")
            return
        view.page().runJavaScript("window.NEXTBuds.call('setAncLevel','2'); true", 0, after_call)

    def after_call(_):
        def check():
            got = state["calls"]
            finish(bool(got), f"calls={got}")

        state["check"] = check
        QTimer.singleShot(500, check)

    def on_load(ok: bool) -> None:
        if not ok:
            finish(False, "load failed")
            return
        view.page().runJavaScript("!!(window.NEXTBuds && window.NEXTBuds.host)", 0, after_probe)

    original_handle = bridge.handle

    def spy(method, args):
        state["calls"].append(method)
        return original_handle(method, args)

    bridge.handle = spy
    view.loadFinished.connect(on_load)
    view.load(page_url(panel=is_panel))
    QTimer.singleShot(60000, lambda: finish(False, "timeout"))
    return exec_app(loop)


def run_smoke_tray(app: QApplication, loop) -> int:
    """托盘自检。"""
    log.info("系统托盘可用：%s", QSystemTrayIcon.isSystemTrayAvailable())
    tray = TrayApp(app)
    problems = []

    if not QSystemTrayIcon.isSystemTrayAvailable():
        problems.append("tray unavailable")

    icon = make_tray_icon()
    if icon.isNull():
        problems.append("icon is null")

    tray.panel.show()
    if not tray.panel.isVisible():
        problems.append("panel did not show")
    tray.panel.hide()
    if tray.panel.isVisible():
        problems.append("panel did not hide")

    log.info("托盘图标：%s，面板尺寸：%sx%s",
             "ok" if not icon.isNull() else "null", tray.panel.width(), tray.panel.height())

    QTimer.singleShot(1500, lambda: _finish(
        "tray", not problems, "problems=" + (",".join(problems) if problems else "none")))
    return exec_app(loop)


def run_smoke_hotkeys(app: QApplication) -> int:
    """热键解析与注册自检。"""
    from hotkeys import parse_combo

    fired = []
    manager = HotkeyManager(app, {name: (lambda n=name: fired.append(n)) for name in DEFAULT_HOTKEYS})

    problems = []
    for name, combo in DEFAULT_HOTKEYS.items():
        if parse_combo(combo) is None:
            problems.append(f"parse:{name}")
        elif not manager.register(name, combo):
            problems.append(f"register:{name}")

    if parse_combo("H") is not None:
        problems.append("parse accepted keyless combo")
    if parse_combo("Ctrl+Alt") is not None:
        problems.append("parse accepted modifier-only combo")

    log.info("已注册热键：%s", ", ".join(f"{k}={v}" for k, v in manager.combos.items()) or "（无）")
    manager.unregister_all()
    if manager.combos:
        problems.append("unregister failed")

    _finish("hotkeys", not problems, "problems=" + (",".join(problems) if problems else "none"))
    return 0


def run_smoke_hotkey_fire(app: QApplication, loop) -> int:
    """热键触发自检。"""
    from hotkeys import send_combo

    fired: list[str] = []
    manager = HotkeyManager(app, {"anc": lambda: fired.append("anc")})
    if not manager.register("anc", "Ctrl+Alt+1"):
        _finish("hotkey-fire", False, "register failed")

    QTimer.singleShot(400, lambda: send_combo("Ctrl+Alt+1") or _finish("hotkey-fire", False, "send failed"))
    QTimer.singleShot(1800, lambda: (_finish("hotkey-fire", bool(fired), f"fired={fired}"),
                                     manager.unregister_all()))
    return exec_app(loop)


def run_smoke_bt(app: QApplication) -> int:
    """蓝牙模块自检。"""
    from bt_win32 import is_connected, list_paired, parse_address

    problems = []
    devices = list_paired()
    log.info("已配对设备：%s", [(d["name"], d["connected"]) for d in devices])
    if not devices:
        problems.append("no paired devices")

    for device in devices:
        try:
            if parse_address(device["address"]) <= 0:
                problems.append(f"parse:{device['address']}")
        except ValueError:
            problems.append(f"parse:{device['address']}")
        is_connected(device["address"])

    _finish("bt", not problems, "problems=" + (",".join(problems) if problems else "none"))
    return 0


def run_smoke_ofb(app: QApplication) -> int:
    """引擎快照自检。"""
    from ofb_bridge import build_snapshot

    props = {
        "battery": {"left": 100, "right": 98, "case": 64, "is_charging": "true"},
        "anc": {"mode": "cancellation", "level": "ultra"},
    }
    props["anc"]["mode_options"] = "normal,cancellation,awareness"
    props["anc"]["level_options"] = "comfort,normal,ultra"
    props["info"] = {"device_model": "BTFT0006", "software_ver": "HarmonyOS 4.2.0.258"}
    props["state"] = {"in_ear": "true"}

    snap = build_snapshot(props, 3)
    ok = (
        snap["connected"] is True
        and snap["charging"] is True
        and snap["ancMode"] == "anc"
        and snap["level"] == 2
        and len(snap["battery"]) == 3
        and snap["modes"] == ["off", "anc", "awareness"]
        and [item["label"] for item in snap["levels"]] == ["轻度", "均衡", "深度"]
        and snap["voice"] is False
        and snap["name"] == "BTFT0006"
        and snap["info"]["software_ver"] == "HarmonyOS 4.2.0.258"
    )
    _finish("ofb", ok, json.dumps(snap, ensure_ascii=False))
    return 0


def run_smoke_engine(app: QApplication, loop, device: str = '', address: str = '') -> int:
    """引擎线程自检。"""
    from ofb_bridge import OfbBridge

    got = {"toast": None, "snap": None}

    if not (device and address):
        found = detect_device()
        if found:
            device, address = found
            log.info("自动检测到耳机：%s %s", device, address)

    bridge = OfbBridge(device, address, loop=loop)
    bridge.signals.toast.connect(lambda text: got.__setitem__("toast", text))
    bridge.signals.snapshot.connect(lambda text: got.__setitem__("snap", text))

    def finish() -> None:
        ok = got["snap"] is not None or got["toast"] is not None
        _finish("engine", ok, f"snapshot={got['snap']} toast={got['toast']}")

    QTimer.singleShot(8000, finish)
    return exec_app(loop)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel", action="store_true", help="启动即打开面板")
    parser.add_argument("--settings", action="store_true", help="启动即打开设置")
    parser.add_argument("--smoke", action="store_true", help="无界面页面自检")
    parser.add_argument("--smoke-tray", action="store_true", help="托盘自检")
    parser.add_argument("--smoke-hotkeys", action="store_true", help="热键自检")
    parser.add_argument("--smoke-hotkey-fire", action="store_true", help="热键触发自检")
    parser.add_argument("--smoke-bt", action="store_true", help="蓝牙模块自检")
    parser.add_argument("--smoke-ofb", action="store_true", help="引擎快照自检")
    parser.add_argument("--smoke-engine", action="store_true", help="引擎线程自检")
    parser.add_argument("--engine", choices=["auto", "mock", "real"], default="auto", help="数据引擎")
    parser.add_argument("--device", default="", help="设备名")
    parser.add_argument("--address", default="", help="蓝牙地址")
    parser.add_argument("--open-bt", action="store_true", help="打开系统蓝牙设置")
    parser.add_argument("--page", choices=["panel", "settings"], default="settings")
    args = parser.parse_args()

    setup_logging()

    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    app = QApplication(sys.argv)
    app.setApplicationName("NEXTBuds")
    app.setQuitOnLastWindowClosed(False)

    setup_portable_storage(app)

    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)

    if not UI_FILE.exists():
        log.error("找不到界面文件：%s", UI_FILE)
        return 2

    if args.smoke:
        return run_smoke(app, loop, args.page)
    if args.smoke_tray:
        return run_smoke_tray(app, loop)
    if args.smoke_hotkeys:
        return run_smoke_hotkeys(app)
    if args.smoke_hotkey_fire:
        return run_smoke_hotkey_fire(app, loop)
    if args.smoke_bt:
        return run_smoke_bt(app)
    if args.smoke_ofb:
        return run_smoke_ofb(app)
    if args.smoke_engine:
        return run_smoke_engine(app, loop, args.device, args.address)
    if args.open_bt:
        from bt_win32 import open_bluetooth_settings

        return 0 if open_bluetooth_settings() else 1

    bridge = None
    if args.engine in ("auto", "real"):
        from ofb_bridge import OfbBridge

        if args.device and args.address:
            bridge = OfbBridge(args.device, args.address, loop=loop)
        else:
            found = detect_device()
            if found:
                log.info("自动检测到耳机：%s %s", found[0], found[1])
                bridge = OfbBridge(found[0], found[1], loop=loop)
            else:
                log.info("未检测到受支持的已配对耳机")
        if bridge is None and args.engine == "real":
            log.warning("real 模式但未找到耳机，回落到演示数据")
    if bridge is None:
        bridge = MockBridge()

    tray = TrayApp(app, bridge)

    if args.engine == "auto" and isinstance(bridge, MockBridge):
        log.warning("未检测到受支持的耳机，使用演示数据")
        QTimer.singleShot(
            2000,
            lambda: tray.tray.showMessage("NEXTBuds", "未检测到受支持的耳机，界面为演示数据"),
        )
    if args.panel:
        tray.panel.show()
    if args.settings:
        tray.open_settings()

    return exec_app(loop)


if __name__ == "__main__":
    raise SystemExit(main())
