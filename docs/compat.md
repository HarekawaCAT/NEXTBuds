# 兼容性验证记录 / Compatibility report

验证目标：确认 **OpenFreebuds 0.18.1** 能否在**本机 Python 3.15.1** 上运行，
作为 NEXTBuds 的协议层。

- 验证时间：2026-12-02
- 本机：Windows 11，Python **3.15.1**（`C:\Users\CAT\AppData\Local\Python\pythoncore-3.15-64`）
- 上游约束：`requires-python = "<3.15,>=3.14"` → 3.15 **超出官方支持范围**

## 结论速览

| 项目 | 结果 |
|---|---|
| 安装（`--ignore-requires-python`） | ✅ 成功，`winsdk` 能编译出 cp315 wheel |
| 核心导入 / 驱动注册表（24 型号） | ✅ |
| Windows 后端导入 | ✅ |
| 蓝牙枚举 `bt_list_devices()` | ✅ 读到 5 台已配对设备 |
| Manager 生命周期（create/get_state/get_property/destroy） | ✅ |
| qasync + PySide6 6.12 + pynput | ✅ |
| **真机 SPP 连接** | ❌ WinError 10048 / 10064（**环境占用**，非版本问题） |

**版本兼容性结论：Python 3.15 可以跑**，但官方不支持，安装时需要绕过版本闸门。

## 详细结果

```
Python 3.15.1
[OK] import openfreebuds
[OK] driver 注册表: 24 个型号；Pro2=True 5i=True FreeClip=True
[OK] import openfreebuds_backend
[OK] 后端 bt_list_devices(): 5 个蓝牙设备：
     ['iPhone', 'HUAWEI FreeBuds Pro 2', 'Huawei Freebuds Pro X',
      'CAT の Solo Pro', 'CAT の Beats Solo³ Disney']
[OK] manager 生命周期: role=standalone state=0 battery=None
[OK] qasync + PySide6 + pynput
[OK] 事件常量（5 种）
```

## 发现的两个真实阻碍

### 1. 华为电脑管家占用 SPP 通道

直接用 RFCOMM 连 FreeBuds Pro 2 的控制通道（channel 1）：

```
ch1  → OSError [WinError 10048] 每个套接字地址只允许使用一次   ← 通道被占用
ch16 → OSError [WinError 10064] 目标主机坏了
```

本机正在运行：

```
HiConnectivityService / HwDistributedMainService / HwPCCoreService / MBAMainService
HwMdcCenter、HwDistributedMainService 进程
已安装：华为电脑管家（多屏协同和官方驱动）
```

推断：华为电脑管家接管了 FreeBuds 的 SPP 控制通道，导致第三方程序无法打开。
**验证方式**：退出华为电脑管家后重跑 `probe_device2.py`。

### 2. con/disconnect 依赖第三方命令行工具

`bt_connect()` / `bt_disconnect()` 需要：

```
C:\Program Files (x86)\Bluetooth Command Line Tools\bin\btcom.exe
下载：https://bluetoothinstaller.com/bluetooth-command-line-tools/BluetoothCLTools-1.2.0.56.exe
```

否则抛 `OfbBackendDependencyMissingError`。

> NEXTBuds 可以自己用 `winsdk` 实现连接/断开，绕开这个依赖。

## 环境备注

- Python 3.15 的 Windows `socket` **有** `AF_BLUETOOTH`（值 32）和 `BTPROTO_RFCOMM`，
  所以 OpenFreebuds 的 `_BluetoothSocketTransport` 在 API 层面可用（它没有平台分支）。
- 本机已安装 OpenFreebuds 桌面版（可能是旧版），注意别和开发调试实例互相抢通道。

## 复现命令

```powershell
git clone --depth 1 https://github.com/melianmiko/OpenFreebuds.git ofb-probe
cd ofb-probe
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --ignore-requires-python -e .
.\.venv\Scripts\python.exe probe.py           # 通用兼容性
.\.venv\Scripts\python.exe probe_device2.py   # 真机（需先释放 SPP 通道）
```

## 待办

1. 关闭华为电脑管家后重跑真机验证
2. ~~决定是否安装 BluetoothCLTools~~ → 已用 ctypes 自实现（`app/bt_win32.py`）
3. 若长期跟进上游，建议用 Python **3.14** 虚拟环境，避免每次 `--ignore-requires-python`
