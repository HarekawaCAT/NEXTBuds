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
| 接入 OpenFreebuds 核心 | ✅ `--engine real`（需系统蓝牙已连接） |

## 文件

| 文件 | 说明 |
|---|---|
| `main.py` | 入口：窗口、托盘、轮询、热键接线 |
| `bridge.py` | `MockBridge`：演示数据与界面调用处理 |
| `ofb_bridge.py` | `OfbBridge`：OpenFreebuds 引擎（真数据） |
| `bt_win32.py` | 蓝牙设备查询、打开系统蓝牙设置 |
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

## 蓝牙设备查询

连接 / 断开交给用户手动完成：界面按钮直接打开系统蓝牙设置。
代码只做状态查询（`bthprops.cpl`），不尝试改连接状态。

```powershell
.\.venv\Scripts\python.exe app\main.py --smoke-bt
.\.venv\Scripts\python.exe app\main.py --open-bt
```

## 真机数据

先装 OpenFreebuds（版本闸门是 3.14~3.15，本机 3.15 需要 `--ignore-requires-python`）：

```powershell
.\.venv\Scripts\python.exe -m pip install --ignore-requires-python -e ..\OpenFreebuds
```

启动真机引擎：

```powershell
.\.venv\Scripts\python.exe app\main.py --engine real `
  --device "HUAWEI FreeBuds Pro 2" --address 30:66:D0:77:9C:37
```

注意事项：

- 耳机要先在系统蓝牙里连上，程序不做连接
- **同一时间只能有一个程序占用 SPP 通道**：先退出 OpenFreebuds 桌面版、MagicPods、华为电脑管家，否则会 `Driver startup failed`
- 华为电脑管家运行时会占住 SPP 通道，此时引擎拿不到数据，快照为 `connected: false`
- 未指定 `--engine real` 时仍用 `MockBridge`，没有耳机也能演示界面

用合成快照验证界面渲染（电量环、档位芯片、托盘、卡片、信息表）：

```powershell
$env:QT_QPA_PLATFORM="offscreen"
.\venv\Scripts\python.exe scripts\verify_snapshot_ui.py
```

引擎快照自检：

```powershell
.\.venv\Scripts\python.exe app\main.py --smoke-ofb      # 属性 → 快照转换
.\.venv\Scripts\python.exe app\main.py --smoke-engine   # 后台线程 + 信号
```


## 打包

```powershell
.\venv\Scripts\python.exe -m pip install pyinstaller
.\venv\Scripts\powershell.exe -File scripts\build.ps1   # 或直接执行下面的命令
```

实际构建：

```powershell
.\venv\Scripts\python.exe scripts\make_icon.py
.\venv\Scripts\python.exe -m PyInstaller app\nextbuds.spec --noconfirm --clean --distpath dist --workpath build
```

产物：

| 文件 | 说明 | 体积 |
|---|---|---|
| `dist/NEXTBuds/NEXTBuds.exe` | onedir 主程序 | — |
| `dist/NEXTBuds-0.1.3-portable-win64.zip` | **便携版**，解压即用 | ~193 MB |
| `dist/installer/NEXTBuds-0.1.3-setup.exe` | **安装版**（Inno Setup） | ~128 MB |

一键全部构建：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

便携版特性：

- 压缩包内含 `portable.marker`，程序启动时识别为便携模式
- WebEngine 配置与缓存写入 **exe 同级的 `data/`**，删文件夹即完全卸载
- 无需管理员权限

安装版特性：

- 安装到 `Program Files\NEXTBuds`，开始菜单含「NEXTBuds」和「卸载」
- 可选桌面快捷方式，安装向导中文（首次构建需把 `ChineseSimplified.isl` 放到
  Inno Setup 的 `Languages` 目录）
- 卸载时清理 `data/` 目录

两者共用同一份 onedir 构建产物，已验证：

```powershell
# 便携版
dist\NEXTBuds.exe --smoke --page panel      # exit 0，生成 data/profile、data/cache

# 安装版（静默安装 → 运行 → 卸载）
NEXTBuds-0.1.3-setup.exe /VERYSILENT /DIR=...
unins000.exe /VERYSILENT                     # exit 0，目录被清理
```

已验证（打包后的 exe）：

```powershell
dist\NEXTBuds\NEXTBuds.exe --smoke --page panel   # exit 0
dist\NEXTBuds\NEXTBuds.exe --smoke-tray           # exit 0
dist\NEXTBuds\NEXTBuds.exe --smoke-hotkey-fire    # exit 0
```

说明：

- 用的是 `--onedir`，启动快、WebEngine 资源稳定；想单文件可改 `EXE(..., onefile)`，但首次启动会解压
- `design/mockup.html` 通过 `sys._MEIPASS` 打包进 `design/`
- 图标由 `scripts/make_icon.py` 生成 `assets/nextbuds.ico`
- 已在 spec 里剔除 WebEngine 调试资源和多余翻译（省约 130 MB）
