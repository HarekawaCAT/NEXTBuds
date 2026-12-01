# 桌面外壳 / Desktop shell

把 `design/mockup.html` 装进 **PySide6 + QWebEngineView**，通过 `QWebChannel` 注入桥对象
`pyBridge`，界面侧见 [`docs/bridge.md`](../docs/bridge.md)。

## 运行

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r app\requirements.txt
.\.venv\Scripts\python.exe app\main.py
```

打开面板（无边框、透明背景，高度按内容自适应）：

```powershell
.\.venv\Scripts\python.exe app\main.py --panel
```

两个一起打开：

```powershell
.\.venv\Scripts\python.exe app\main.py --both
```

打开设置窗口：

```powershell
.\.venv\Scripts\python.exe app\main.py --settings
```

托盘自检（会短暂出现托盘图标）：

```powershell
.\.venv\Scripts\python.exe app\main.py --smoke-tray
```

无界面冒烟测试（CI 可跑，建议重定向到文件，直接管道可能触发 Qt 退出竞态）：

```powershell
$env:QT_QPA_PLATFORM="offscreen"
.\.venv\Scripts\python.exe app\main.py --smoke --page panel
.\.venv\Scripts\python.exe app\main.py --smoke --page settings
```

输出 `冒烟测试结果：PASS` 表示：页面加载成功 → `qwebchannel.js` 注入成功 →
界面调用了 `pyBridge.getSnapshot()`，桥已连通。

## 目前的状态

| 部分 | 状态 |
|---|---|
| WebEngine 渲染设计稿 | ✅ |
| QWebChannel 桥（MockBridge） | ✅ 已验证 |
| 桥的界面侧回退（无宿主仍可演示） | ✅ |
| 独立面板窗口 / 设置窗口 | ✅ app-mode 已拆分 |
| 托盘图标 + 菜单 | ✅ 左键开关面板，右键菜单（设置/退出） |
| 面板失焦收起 / 贴任务栏定位 | ✅ |`n| 全局热键（RegisterHotKey） | ✅ 6 个动作、可改键、占用提示 |
| 接入 OpenFreebuds 核心 | ⬜ |

## 文件

| 文件 | 说明 |
|---|---|
| `main.py` | 入口：QApplication、WebEngine 视图、QWebChannel、注入 qwebchannel.js |
| `bridge.py` | `MockBridge`：演示数据 + 记录界面调用；接真机时换 `OfbBridge` |
| `requirements.txt` | PySide6 |
| `hotkeys.py` | Win32 全局热键（RegisterHotKey + nativeEventFilter） |

## 接 OpenFreebuds 的计划

1. 拉取 OpenFreebuds 源码，`pip install -e` 或直接把 `openfreebuds` 包放进 `vendor/`
2. 新增 `app/ofb_bridge.py`，实现与 `MockBridge` 相同的槽/信号
3. `main.py` 里换一行：`bridge = OfbBridge()`
4. 设备事件 → `stateChanged.emit(json)` 推送快照

> GPL-3.0：整合后的项目仍以 GPL-3.0 发布，保留上游版权声明（见根目录 `LICENSE` / `CREDITS.md`）。

## 自检一览

```powershell
# 页面（需要 offscreen，输出重定向到文件更稳）
$env:QT_QPA_PLATFORM="offscreen"
.\venv\Scripts\python.exe app\main.py --smoke --page panel  *> panel.log
.\venv\Scripts\python.exe app\main.py --smoke --page settings *> settings.log

# 托盘（会短暂出现图标）
.\.venv\Scripts\python.exe app\main.py --smoke-tray

# 热键：解析 + 注册 + 冲突判断
.\.venv\Scripts\python.exe app\main.py --smoke-hotkeys

# 热键端到端：真实按下 Ctrl+Alt+1，验证回调被触发
.\.venv\Scripts\python.exe app\main.py --smoke-hotkey-fire
```