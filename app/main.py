"""NEXTBuds 桌面外壳。

- 托盘面板：无边框窗口，加载 design/mockup.html?app=1&panel=1
- 设置窗口：普通窗口，加载 design/mockup.html?app=1&settings=1
- 两边的界面都通过 QWebChannel 连到 bridge.py 里的对象

用法：
    python app/main.py                 # 打开设置窗口
    python app/main.py --panel         # 只打开面板
    python app/main.py --both          # 面板 + 设置
    python app/main.py --smoke         # 无界面自检（两个页面都加载并检查）
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, QTimer, QUrl, Qt
from PySide6.QtGui import QColor
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from bridge import MockBridge

ROOT = Path(__file__).resolve().parent.parent
UI_FILE = ROOT / "design" / "mockup.html"

PANEL_WIDTH = 372
PANEL_FALLBACK_HEIGHT = 520
SETTINGS_SIZE = (780, 600)

log = logging.getLogger("nextbuds")

_qwebchannel_source: str | None = None


def qwebchannel_source() -> str:
    """读取 Qt 内置的 qwebchannel.js（编译在 qrc 里）。"""
    global _qwebchannel_source
    if _qwebchannel_source is None:
        res = QFile(":/qtwebchannel/qwebchannel.js")
        _qwebchannel_source = ""
        if res.open(QIODevice.ReadOnly):
            _qwebchannel_source = bytes(res.readAll()).decode("utf-8")
            res.close()
    return _qwebchannel_source


def make_view(bridge: MockBridge) -> QWebEngineView:
    """建立视图 + 通道 + 注入 qwebchannel.js。"""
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


class PanelWindow(QWidget):
    """托盘面板：无边框、置顶、透明背景。"""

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


class SettingsWindow(QWidget):
    def __init__(self, bridge: MockBridge):
        super().__init__(None, Qt.Window)
        self.setWindowTitle("NEXTBuds")
        self.view = make_view(bridge)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.resize(*SETTINGS_SIZE)
        self.view.load(page_url(panel=False))


def run_smoke(app: QApplication, page: str) -> int:
    """加载单个页面，检查 app-mode DOM 与桥。"""
    is_panel = page == "panel"
    probe = (
        "JSON.stringify({mode: document.body.className, flyout: !!document.querySelector('.flyout'),"
        " win: !!document.querySelector('.window'), bridge: !!(window.NEXTBuds && window.NEXTBuds.available)})"
    )
    url = page_url(panel=is_panel)
    view = make_view(MockBridge())
    view.resize(400 if is_panel else 800, 560 if is_panel else 620)

    state = {"done": False}

    def finish(ok: bool, detail: str) -> None:
        if state["done"]:
            return
        state["done"] = True
        log.info("  %-9s %s  %s", page, "PASS" if ok else "FAIL", detail)
        log.info("冒烟测试结果：%s", "PASS" if ok else "FAIL")
        # offscreen 平台下 WebEngine 析构会偶发访问冲突，冒烟模式直接退出进程
        sys.stdout.flush()
        sys.stderr.flush()
        import os
        os._exit(0 if ok else 1)

    def on_loaded(ok: bool) -> None:
        if not ok:
            finish(False, "load failed")
            return

        def on_result(value) -> None:
            info = {}
            try:
                import json as _json
                info = _json.loads(value) if value else {}
            except Exception:
                pass
            good = bool(info.get("bridge")) and bool(info.get("flyout") or info.get("win"))
            finish(good, f"mode={info.get('mode', '?')} bridge={info.get('bridge')}")

        view.page().runJavaScript(probe, 0, on_result)

    view.loadFinished.connect(on_loaded)
    view.load(url)
    QTimer.singleShot(60000, lambda: finish(False, "timeout"))
    return app.exec()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel", action="store_true", help="只打开面板")
    parser.add_argument("--both", action="store_true", help="面板 + 设置")
    parser.add_argument("--smoke", action="store_true", help="无界面自检")
    parser.add_argument("--page", choices=["panel", "settings"], default="settings", help="--smoke 时检查哪个页面")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    app = QApplication(sys.argv)
    app.setApplicationName("NEXTBuds")

    if not UI_FILE.exists():
        log.error("找不到界面文件：%s", UI_FILE)
        return 2

    if args.smoke:
        return run_smoke(app, args.page)

    bridge = MockBridge()
    windows: list[QWidget] = []

    if args.panel:
        windows.append(PanelWindow(bridge))
    elif args.both:
        windows.append(PanelWindow(bridge))
        windows.append(SettingsWindow(bridge))
    else:
        windows.append(SettingsWindow(bridge))

    for win in windows:
        win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
