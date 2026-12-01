"""NEXTBuds 桌面外壳（骨架）。

职责：把 design/mockup.html 装进 QWebEngineView，通过 QWebChannel 注入桥对象。

用法：
    python app/main.py            # 正常启动（需要桌面环境）
    python app/main.py --smoke    # 冒烟测试：加载页面 → 检查桥是否连通 → 退出

注意：当前仍加载设计稿的「演示舞台」，下一步会把界面拆成独立的
面板 / 设置页（app-mode），再接管托盘与全局热键。
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, QTimer, QUrl, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow

from bridge import MockBridge

ROOT = Path(__file__).resolve().parent.parent
UI_FILE = ROOT / "design" / "mockup.html"

log = logging.getLogger("nextbuds")


def install_qwebchannel(page) -> None:
    """把 qwebchannel.js 注入页面。

    Qt 把它编译在 QtWebChannel 的 qrc 资源里，页面是 file:// 时用
    sourceUrl 加载 qrc 资源可能被拦，因此优先读出源码内联注入。
    """
    script = QWebEngineScript()
    script.setName("qwebchannel.js")
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(False)

    source = ""
    res = QFile(":/qtwebchannel/qwebchannel.js")
    if res.open(QIODevice.ReadOnly):
        source = bytes(res.readAll()).decode("utf-8")
        res.close()

    if source:
        script.setSourceCode(source)
    else:
        script.setSourceUrl(QUrl("qrc:///qtwebchannel/qwebchannel.js"))

    page.scripts().insert(script)
    log.info("qwebchannel.js 注入方式：%s", "inline" if source else "qrc-url")


def build_window(view: QWebEngineView) -> QMainWindow:
    win = QMainWindow()
    win.setWindowTitle("NEXTBuds")
    win.resize(980, 720)
    win.setCentralWidget(view)
    return win


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true", help="加载页面并检查桥，然后退出")
    parser.add_argument("--settings", action="store_true", help="启动即打开设置窗口")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    app = QApplication(sys.argv)
    app.setApplicationName("NEXTBuds")

    if not UI_FILE.exists():
        log.error("找不到界面文件：%s", UI_FILE)
        return 2

    view = QWebEngineView()
    bridge = MockBridge()
    channel = QWebChannel()
    channel.registerObject("pyBridge", bridge)
    view.page().setWebChannel(channel)
    install_qwebchannel(view.page())

    params = ["static=1"]
    if args.settings:
        params.append("settings=1")
    url = QUrl.fromLocalFile(str(UI_FILE))
    url.setQuery("&".join(params))

    result = {"ok": False}

    def on_load(ok: bool) -> None:
        if not ok:
            log.error("页面加载失败")
            app.quit()
            return
        log.info("页面已加载：%s", UI_FILE.name)
        view.page().runJavaScript(
            "window.NEXTBuds ? JSON.stringify({available: window.NEXTBuds.available}) : '{}'",
            0,
            on_probe,
        )

    def on_probe(value) -> None:
        log.info("桥探测：%s", value)
        result["ok"] = bool(value) and "true" in str(value)
        if args.smoke:
            QTimer.singleShot(300, app.quit)

    view.loadFinished.connect(on_load)

    win = build_window(view)
    if not args.smoke:
        win.show()
    view.load(url)

    if args.smoke:
        QTimer.singleShot(15000, app.quit)

    app.exec()

    if args.smoke:
        log.info("冒烟测试结果：%s", "PASS" if result["ok"] else "FAIL")
        return 0 if result["ok"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
