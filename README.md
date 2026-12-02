# NEXTBuds

[中文](#中文) · [English](#english)

---

## 中文

HUAWEI FreeBuds 的 Windows 桌面客户端：托盘常驻、全局热键、电量与降噪一键切换。
**基于 [OpenFreebuds](https://github.com/melianmiko/OpenFreebuds) 的协议实现，界面为全新设计。**

> 当前状态：**设计完成，开发中**。界面稿见 [`design/mockup.html`](design/mockup.html)。

### 功能（规划）

- 托盘图标显示左右耳电量，按阈值着色（`>80%`/ <20%`/ <10%`，浅色与深色各一套）
- 降噪三段（降噪 / 关闭 / 透传）+ 华为档位（智能 / 轻度 / 均衡 / 深度）
- 入耳检测、自动暂停、透传人声、电量通知
- 多设备列表、重命名、设备信息（协议原始字段）
- 手势设置、音质偏好、均衡器预设
- 全局热键：打开面板 / 连接断开 / 循环切换 / 三种模式各自独立热键，全部可自定义
- 跟随系统的浅色与深色主题

### 技术方案

| 层 | 选型 |
|---|---|
| 协议与设备控制 | Python，复用 OpenFreebuds 核心（`openfreebuds` / `openfreebuds_backend`），已接入 |
| 外壳 | PySide6：托盘、全局热键、单实例、开机自启 |
| 界面 | 自研 HTML/CSS/JS，通过 `QWebEngineView` + `队列轮询` 与外壳通信 |

### 开发

```bash
git clone https://github.com/HarekawaCAT/NEXTBuds.git
cd NextBuds
```

打包：`scripts/build.ps1`，一次产出 onedir、便携版 zip 和安装包（见 `app/README.md`）。

### 致谢

本项目**派生自 [OpenFreebuds](https://github.com/melianmiko/OpenFreebuds)**——一个由 [MelianMiko](https://github.com/melianmiko) 编写的、
面向 HUAWEI FreeBuds 的开源跨平台客户端。华为设备的控制协议、设备能力枚举与大量逆向结论均来自该项目，
没有它就没有 NEXTBuds。

- OpenFreebuds 作者：MelianMiko
- 项目地址：https://github.com/melianmiko/OpenFreebuds
- 许可：GNU General Public License v3.0

感谢所有参与 FreeBuds 协议逆向的贡献者。

### 许可证

NEXTBuds 以 **GNU General Public License v3.0** 发布，全文见 [LICENSE](LICENSE)。

由于本项目包含来自 OpenFreebuds（GPL-3.0）的代码，据 GPL 的要求：

- 本项目同样以 GPL-3.0 开源，**不提供闭源分发**
- 必须保留原作者版权声明
- 分发二进制时提供对应源代码

---

## English

A Windows desktop client for HUAWEI FreeBuds: always-on tray, global hotkeys, battery and ANC at a glance.
**Built on the protocol implementation of [OpenFreebuds](https://github.com/melianmiko/OpenFreebuds), with a brand-new interface.**

> Status: **design done, development in progress**. UI mockup: [`design/mockup.html`](design/mockup.html).

### Features (planned)

- Tray battery for L/R with threshold colors (`>80% / <20% / <10%`, separate palettes for light & dark)
- ANC modes (noise cancelling / off / transparency) plus HUAWEI levels
- In-ear detection, auto-pause, voice passthrough, battery notifications
- Device list, rename, raw protocol fields
- Gesture bindings, audio quality preference, EQ preset
- Global hotkeys: open panel, connect/disconnect, cycle modes, one per ANC mode — all rebindable
- Light / dark theme following the system

### Architecture

| Layer | Choice |
|---|---|
| Protocol & device control | Python, reusing the OpenFreebuds core (`openfreebuds` / `openfreebuds_backend`) |
| Shell | PySide6: tray, global hotkeys, single instance, autostart |
| UI | Custom HTML/CSS/JS rendered in `QWebEngineView`, bridged with `队列轮询` |

### Credits

This project is **derived from [OpenFreebuds](https://github.com/melianmiko/OpenFreebuds)**, an open-source
cross-platform client for HUAWEI FreeBuds by [MelianMiko](https://github.com/melianmiko). The device control
protocols, capability enums and a large part of the reverse-engineering work come from that project.

- Author: MelianMiko
- Repository: https://github.com/melianmiko/OpenFreebuds
- License: GNU General Public License v3.0

Thanks to everyone who contributed to FreeBuds protocol reverse engineering.

### License

NEXTBuds is released under the **GNU General Public License v3.0**, see [LICENSE](LICENSE).

Because this project contains code from OpenFreebuds (GPL-3.0), the GPL requires that:

- This project is also open source under GPL-3.0, with **no closed-source distribution**
- Original copyright notices are preserved
- Corresponding source is provided when binaries are distributed
