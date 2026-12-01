# 桌面外壳 / Desktop shell

把 `design/mockup.html` 装进 **PySide6 + QWebEngineView**，界面通过
**JS 队列 + 轮询** 与 Python 通信，协议见 [`docs/bridge.md`](../docs/bridge.md)。

不使用 `QWebChannel`：本机 Qt 6.12 的 `Qt6WebChannel.dll` 在 JS 调 Python 时会崩溃。

## 运行

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r app\requirements.txt
.\.venv\Scripts\python.exe app\main.py
```

| 命令 | 作用 |
|---|---|
| `--panel` | 只打开托盘面板 |
| `--settings` | 打开设置窗口 |
| `--both` | 面板 + 设置 |
| `--smoke --page panel\|settings` | 页面自检 |
| `--smoke-tray` | 托盘自检 |
| `--smoke-hotkeys` | 热键解析与注册自检 |
| `--smoke-hotkey-fire` | 热键触发自检 |

## 目前的状态

| 部分 | 状态 |
|---|---|
| WebEngine 渲染设计稿 | ✅ |
| 队列轮询桥（MockBridge） | ✅ 已验证双向通信 |
| 桥的界面侧回退（无宿主仍可演示） | ✅ |
| 独立面板窗口 / 设置窗口 | ✅ |
| 托盘图标 + 菜单 | ✅ |
| 面板失焦收起 / 贴任务栏定位 | ✅ |
| 全局热键（RegisterHotKey） | ✅ |
| 接入 OpenFreebuds 核心 | ⬜ |

## 文件

| 文件 | 说明 |
|---|---|
| `main.py` | 入口：窗口、托盘、轮询、热键接线 |
| `bridge.py` | `MockBridge`：演示数据与界面调用处理 |
| `hotkeys.py` | Win32 全局热键 |
| `requirements.txt` | PySide6 |

## 自检

```powershell
$env:QT_QPA_PLATFORM="offscreen"
.\.venv\Scripts\python.exe app\main.py --smoke --page panel    *> panel.log
.\.venv\Scripts\python.exe app\main.py --smoke --page settings *> settings.log

.\.venv\Scripts\python.exe app\main.py --smoke-tray
.\.venv\Scripts\python.exe app\main.py --smoke-hotkeys
.\.venv\Scripts\python.exe app\main.py --smoke-hotkey-fire
```

页面自检除了加载页面，还会真的在 JS 里调用 `NEXTBuds.call('setAncLevel','2')`，
确认宿主收到了调用（输出 `calls=['setAncLevel']`）。

## 接 OpenFreebuds 的计划

1. 拉取 OpenFreebuds 源码，`pip install -e` 或放进 `vendor/`
2. 新增 `app/ofb_bridge.py`，实现与 `MockBridge` 相同的 `handle()`
3. `main.py` 换一行：`bridge = OfbBridge()`
4. 设备事件回调里调用 `bridge.push()`

> GPL-3.0：整合后仍以 GPL-3.0 发布，保留上游版权声明（见根目录 `LICENSE` / `CREDITS.md`）。

## 蓝牙连接 / 断开

不依赖 Bluetooth Command Line Tools，直接用 `bthprops.cpl` 的
`BluetoothSetServiceState` 开关 HFP(0x111e) 与 A2DP Sink(0x110b)：

```powershell
.\.venv\Scripts\python.exe app\main.py --smoke-bt
.\.venv\Scripts\python.exe app\main.py --bt-connect 30:66:D0:77:9C:37
.\.venv\Scripts\python.exe app\main.py --bt-disconnect 30:66:D0:77:9C:37
```