"""NEXTBuds 桌面外壳。

- 托盘：左键开/关面板，右键菜单（设置、退出）
- 面板：无边框置顶窗口，失焦自动收起，位置贴任务栏右下角
- 设置窗口：普通窗口
- 界面侧通过 QWebChannel 连到 bridge.py 的对象

用法：
    python app/main.py                 # 常驻托盘
    python app/main.py --settings      # 启动即打开设置
    python app/main.py --panel         # 启动即打开面板
    python app/main.py --smoke --page panel|settings   # 无界面自检
    python app/main.py --smoke-tray    # 托盘自检（会短暂出现图标）
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QFile, QIODevice, QRectF, QTimer, QUrl, Qt
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QGuiApplication,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QVBoxLayout, QWidget

from bridge import MockBridge
from hotkeys import HotkeyManager

ROOT = Path(__file__).resolve().parent.parent
UI_FILE = ROOT / "design" / "mockup.html"

PANEL_WIDTH = 372
PANEL_FALLBACK_HEIGHT = 520
SETTINGS_SIZE = (780, 600)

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

_qwebchannel_source: str | None = None


def qwebchannel_source() -> str:
    """读取 Qt 内置的 qwebchannel.js（编译在 qrc 里）。"""
    global _qwebchannel_source
    if _qwebchannel_source is None:
        _qwebchannel_source = ""
        res = QFile(":/qtwebchannel/qwebchannel.js")
        if res.open(QIODevice.ReadOnly):
            _qwebchannel_source = bytes(res.readAll()).decode("utf-8")
            res.close()
    return _qwebchannel_source


def make_view(bridge: MockBridge) -> QWebEngineView:
    view = QWebEngineView()
    channel = QWebChannel()
    channel.registerObject("pyBridge", bridge)
    view.page().setWebChannel(channel)
    view._channel = channel  # 防止被 GC

    script = QWebEngineScript()
    script.setName("qwebchannel.js")
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(False)
    source = qwebchannel_source()
    if source:
        script.setSourceCode(source)
    else:
        script.setSourceUrl(QUrl("qrc:///qtwebchannel/qwebchannel.js"))
    view.page().scripts().insert(script)
    return view


def page_url(*, panel: bool) -> QUrl:
    url = QUrl.fromLocalFile(str(UI_FILE))
    params = ["static=1", "app=1", "panel=1" if panel else "settings=1"]
    url.setQuery("&".join(params))
    return url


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


def make_tray_icon() -> QIcon:
    """程序化绘制耳机图标（任务栏大小），随系统明暗取黑/白。"""
    icon = QIcon()
    for size in (16, 20, 24, 32, 48, 64):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)

        color = QColor("#1b1b1b") if system_is_light() else QColor("#f2f2f2")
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
    """托盘面板：无边框、置顶、透明背景、失焦收起。"""

    def __init__(self, bridge: MockBridge):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.view = make_view(bridge)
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

    # 点击别处自动收起
    def event(self, e) -> bool:
        if e.type() == QEvent.WindowDeactivate and self.isVisible():
            self.hide()
        return super().event(e)

    def popup_near_tray(self) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        size = self.size()
        x = area.right() - size.width() - 12
        y = area.bottom() - size.height() - 12
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()


class SettingsWindow(QWidget):
    def __init__(self, bridge: MockBridge):
        super().__init__(None, Qt.Window)
        self.setWindowTitle("NEXTBuds")
        self.setWindowIcon(make_tray_icon())
        self.view = make_view(bridge)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.resize(*SETTINGS_SIZE)
        self.view.load(page_url(panel=False))


class TrayApp:
    """把托盘、面板、设置窗串起来。"""

    def __init__(self, app: QApplication, bridge: MockBridge):
        self.app = app
        self.bridge = bridge
        self._panel: PanelWindow | None = None
        self._settings: SettingsWindow | None = None

        self.tray = QSystemTrayIcon(make_tray_icon())
        self.tray.setToolTip("NEXTBuds")
        self.tray.show()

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
        self.bridge.hotkeyRequested.connect(self._on_hotkey_request)

    # ---- 热键动作

    def _hotkey_connect(self) -> None:
        self.bridge.setConnected("false" if self.bridge._connected else "true")

    def _hotkey_cycle(self) -> None:
        current = self.bridge._snapshot.get("ancMode", "off")
        try:
            nxt = ANC_ORDER[(ANC_ORDER.index(current) + 1) % len(ANC_ORDER)]
        except ValueError:
            nxt = ANC_ORDER[0]
        self.bridge.setAncMode(nxt)

    def _hotkey_anc(self, mode: str) -> None:
        self.bridge.setAncMode(mode)

    def _on_hotkey_request(self, name: str, combo: str) -> None:
        if self.hotkeys.register(name, combo):
            self.bridge.notify(f"热键已更新：{combo}")
        else:
            self.bridge.notify(f"注册失败：{combo} 可能已被占用")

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

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.Trigger:  # 左键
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

    def quit(self) -> None:
        self.hotkeys.unregister_all()
        self.tray.hide()
        self.app.quit()


# ---------------------------------------------------------------- smoke tests


def _finish(page: str, ok: bool, detail: str) -> None:
    log.info("  %-9s %s  %s", page, "PASS" if ok else "FAIL", detail)
    log.info("冒烟测试结果：%s", "PASS" if ok else "FAIL")
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if ok else 1)


def run_smoke(app: QApplication, page: str) -> int:
    """无界面：加载页面并检查 app-mode DOM + 桥。"""
    is_panel = page == "panel"
    probe = (
        "JSON.stringify({mode: document.body.className,"
        " flyout: !!document.querySelector('.flyout'),"
        " win: !!document.querySelector('.window'),"
        " bridge: !!(window.NEXTBuds && window.NEXTBuds.available)})"
    )
    view = make_view(MockBridge())
    view.resize(400 if is_panel else 800, 560 if is_panel else 620)
    done = {"v": False}

    def finish(ok: bool, detail: str) -> None:
        if done["v"]:
            return
        done["v"] = True
        _finish(page, ok, detail)

    def on_loaded(ok: bool) -> None:
        if not ok:
            finish(False, "load failed")
            return

        def on_result(value) -> None:
            try:
                info = json.loads(value) if value else {}
            except Exception:
                info = {}
            good = bool(info.get("bridge")) and bool(info.get("flyout") or info.get("win"))
            finish(good, f"mode={info.get('mode', '?')} bridge={info.get('bridge')}")

        view.page().runJavaScript(probe, 0, on_result)

    view.loadFinished.connect(on_loaded)
    view.load(page_url(panel=is_panel))
    QTimer.singleShot(60000, lambda: finish(False, "timeout"))
    return app.exec()


def run_smoke_tray(app: QApplication) -> int:
    """托盘自检：构造托盘与面板，确认能创建、能弹出、能收起。"""
    log.info("系统托盘可用：%s", QSystemTrayIcon.isSystemTrayAvailable())

    tray = TrayApp(app, MockBridge())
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

    log.info("托盘图标：%s，面板尺寸：%sx%s", "ok" if not icon.isNull() else "null",
             tray.panel.width(), tray.panel.height())

    def done() -> None:
        _finish("tray", not problems, "problems=" + (",".join(problems) if problems else "none"))

    QTimer.singleShot(1500, done)
    return app.exec()


def run_smoke_hotkeys(app: QApplication) -> int:
    """热键自检：解析、注册、冲突时的返回值。"""
    from hotkeys import parse_combo

    fired = []
    manager = HotkeyManager(app, {name: (lambda n=name: fired.append(n)) for name in DEFAULT_HOTKEYS})

    problems = []
    for name, combo in DEFAULT_HOTKEYS.items():
        if parse_combo(combo) is None:
            problems.append(f"parse:{name}")
        elif not manager.register(name, combo):
            problems.append(f"register:{name}")

    # 无效组合应被拒绝
    if parse_combo("H") is not None:
        problems.append("parse accepted keyless combo")
    if parse_combo("Ctrl+Alt") is not None:
        problems.append("parse accepted modifier-only combo")

    registered = manager.combos
    log.info("已注册热键：%s", ", ".join(f"{k}={v}" for k, v in registered.items()) or "（无）")

    manager.unregister_all()
    if manager.combos:
        problems.append("unregister failed")

    _finish("hotkeys", not problems, "problems=" + (",".join(problems) if problems else "none"))
    return 0



def run_smoke_hotkey_fire(app: QApplication) -> int:
    """端到端：注册热键 → 用 keybd_event 真实按下 → 检查回调是否触发。"""
    from hotkeys import send_combo

    fired: list[str] = []
    manager = HotkeyManager(app, {"anc": lambda: fired.append("anc")})
    if not manager.register("anc", "Ctrl+Alt+1"):
        _finish("hotkey-fire", False, "register failed")

    def press() -> None:
        if not send_combo("Ctrl+Alt+1"):
            _finish("hotkey-fire", False, "send failed")

    def check() -> None:
        manager.unregister_all()
        _finish("hotkey-fire", bool(fired), f"fired={fired}")

    QTimer.singleShot(400, press)
    QTimer.singleShot(1800, check)
    return app.exec()

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel", action="store_true", help="启动即打开面板")
    parser.add_argument("--settings", action="store_true", help="启动即打开设置")
    parser.add_argument("--smoke", action="store_true", help="无界面页面自检")
    parser.add_argument("--smoke-tray", action="store_true", help="托盘自检")
    parser.add_argument("--smoke-hotkeys", action="store_true", help="热键自检")
    parser.add_argument("--smoke-hotkey-fire", action="store_true", help="热键触发自检")
    parser.add_argument("--page", choices=["panel", "settings"], default="settings")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    app = QApplication(sys.argv)
    app.setApplicationName("NEXTBuds")
    app.setQuitOnLastWindowClosed(False)

    if not UI_FILE.exists():
        log.error("找不到界面文件：%s", UI_FILE)
        return 2

    if args.smoke:
        return run_smoke(app, args.page)
    if args.smoke_tray:
        return run_smoke_tray(app)
    if args.smoke_hotkeys:
        return run_smoke_hotkeys(app)
    if args.smoke_hotkey_fire:
        return run_smoke_hotkey_fire(app)

    tray = TrayApp(app, MockBridge())
    if args.panel:
        tray.panel.show()
    if args.settings:
        tray.open_settings()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
