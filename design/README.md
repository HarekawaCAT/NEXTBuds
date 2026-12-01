# 设计稿 / Design mockup

`mockup.html` 是 NEXTBuds 的界面设计稿，单文件、无外部依赖，直接用浏览器打开即可。

## 数据来源

界面通过内置桥接层 `NB` 取数：

- **有宿主**（PySide6 + QWebEngine + QWebChannel）：走 `window.pyBridge`，方法见 [`../docs/bridge.md`](../docs/bridge.md)
- **无宿主**（浏览器直接打开）：所有桥调用静默失败，界面使用内演示数据

控制台可用 `window.NEXTBuds` 检查桥状态。

## 调试参数
## 能做什么

- 模拟任务栏托盘图标（电量 / 状态）
- 单文件里同时包含：托盘弹窗、设置主窗口、右键菜单、更多菜单
- 真实交互：主题切换、侧边栏折叠、卡片展开、热键录制、降噪模式切换
- 数据全部为演示数据（`STATES` / `DEVICES` 常量）

## 调试参数

| 参数 | 作用 |
|---|---|
| `?static=1` | 关闭所有动画（截图用） |
| `?theme=dark` | 深色模式 |
| `?state=connected\|charging\|disconnected\|beatspro\|solo3\|noanc\|ancbasic` | 切换演示状态 |
| `?anc=off\|anc\|awareness` | 初始降噪模式 |
| `?ctx=1` / `?more=1` | 打开右键菜单 / 更多菜单 |
| `?settings=1` | 打开设置主窗口 |
| `?pane=devices\|general\|app\|hotkeys\|about` | 设置窗初始分页 |
| `?dev=connected` | 展开指定耳机卡片 |
| `?nav=collapsed` | 侧边栏收起态 |
| `?scroll=400` | 设置内容滚动位置 |
| `?expand=batPanel,popupPanel` | 展开指定下拉面板 |
| `?rec=anc` | 把指定热键置于录制态 |
| `?nobatt=1` | 关闭托盘电量显示（回退为耳机图标） |
| `?app=1` | app 模式：隐藏设计舞台，只渲染真实界面（外壳加载用） |
| `?app=1&panel=1` | 只显示托盘面板 |
| `?app=1&settings=1` | 只显示设置窗口 |

## 后续

开发阶段这份 HTML 会变成真正的界面层，通过 `QWebChannel` 接收设备数据。
控件与协议的映射关系见（待补）`docs/bridge.md`。
