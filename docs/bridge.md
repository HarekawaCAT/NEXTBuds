# 界面桥接协议 / UI bridge contract

界面（`design/mockup.html`）与宿主（PySide6 + QWebEngine）之间只通过一个对象通信：
`pyBridge`，由宿主用 `QWebChannel` 注入到页面里的 `channel.objects.pyBridge`。

没有宿主时（浏览器直接打开），`NB.host` 为 `null`，所有调用静默失败，
界面自动回落到演示数据，行为与之前完全一致。

---

## 一、宿主 → 界面（界面调用宿主的方法）

所有方法都是同步调用，返回 `bool` 表示是否被宿主接受（仅作为提示，界面不强依赖）。

| 方法 | 参数 | 说明 |
|---|---|---|
| `getSnapshot()` | — | 返回 JSON 字符串，见「三、快照结构」。页面加载后立即调用一次 |
| `setAncMode(mode)` | `"off" \| "anc" \| "awareness"` | 切换降噪模式 |
| `setAncLevel(level)` | `0 \| 1 \| 2 \| 3` | 华为档位：智能 3 / 轻度 1 / 均衡 0 / 深度 2 |
| `setProperty(key, value)` | 字符串 | 通用属性写入，`value` 为字符串 `"true"`/`"false"` 或数值；键名见「四、属性键」 |
| `setConnected(value)` | `"true"` \| `"false"` | 连接 / 断开当前设备 |
| `setHotkey(id, combo)` | `id`：`panel`/`connect`/`cycle`/`anc`/`off`/`awareness`；`combo`：`"Ctrl+Alt+H"` | 注册/更新全局热键 |
| `setTheme(mode)` | `"light"` \| `"dark"` \| `"auto"` | 主题偏好 |

## 二、界面 → 宿主（宿主推送的信号与回调）

宿主侧通过 `QWebChannel` 暴露一个信号：

```python
class Bridge(QObject):
    stateChanged = Signal(str)   # JSON 字符串
```

- 设备状态变化（连接/断开、电量更新、降噪模式被耳机按键改变等）时发出
- 界面收到后调用 `NB.applySnapshot(json)`：
  - `stateKey` 命中演示状态时切换整页展示
  - `ancMode` 命中时更新降噪控件

> 真实设备数据接入后，`applySnapshot` 会扩展为按字段增量渲染；
> 目前保留这条通路，保证宿主一接上就能看到效果。

## 三、快照结构

```json
{
  "stateKey": "connected",
  "ancMode": "anc",
  "device": {
    "key": "connected",
    "name": "HUAWEI FreeBuds Pro 2",
    "connected": true,
    "battery": [
      { "label": "左耳", "value": 100 },
      { "label": "右耳", "value": 98 },
      { "label": "充电盒", "value": 64 }
    ],
    "capabilities": {
      "anc": true,
      "awareness": true,
      "levels": true,
      "voice": true,
      "ear": true
    }
  }
}
```

字段说明：

| 字段 | 类型 | 说明 |
|---|---|---|
| `stateKey` | string | 演示状态键：`connected` / `charging` / `disconnected` / `noanc` / `beatspro` / `solo3` / `ancbasic` |
| `ancMode` | string | 当前降噪模式 |
| `device.battery` | array | `label` 可省略（单电池设备只给一项） |
| `device.capabilities` | object | 决定界面显示哪些控件：`anc` 无则降噪禁用、`levels` 无则隐藏档位、`voice` 无则隐藏透传人声、`ear` 无则隐藏入耳检测 |

> 过渡期 `stateKey` 仍然驱动整页演示状态；正式接入时用 `device` 字段覆盖渲染，
> 两者可以共存（先认 `device`，缺字段再退回 `stateKey`）。

## 四、属性键

`setProperty` 收到的键名有两种形式：

**全局设置**

| 键 | 值 | 对应界面 |
|---|---|---|
| `trayHidden` | `"true"` / `"false"` | 隐藏托盘图标 |
| `showBattery` | 同上 | 显示剩余电量 |
| `speakNotify` | 同上 | 朗读通知 |
| `audioChange` | 同上 | 显示声音输出的变化 |
| `showPopup` | 同上 | 显示弹窗 |
| `autostart` | 同上 | 开机自动启动 |
| `debugLog` | 同上 | 调试日志 |

**单设备属性**：`<设备键>.<属性>`

| 键 | 说明 |
|---|---|
| `connected.notify` | 电量通知 |
| `connected.ear` | 入耳检测 |
| `connected.autopause` | 自动暂停 |
| `connected.voice` | 透传人声 |
| `beatspro.ear` | 同上（Beats 卡片的字段结构一致） |

设备键：`connected`（FreeBuds Pro 2）/ `beatspro`（Beats Solo Pro）/ `solo3`（Solo³）/ `noanc`（FreeClip 2）。

## 五、错误处理约定

- 宿主任何方法抛异常，界面只记录到控制台，不改动 UI 状态
- 宿主返回 `false` 时界面仍按本地逻辑继续（保证演示可用）
- 宿主没实现某个方法时，`NB.call()` 返回 `false`，界面走演示分支

## 六、调试

浏览器控制台里可直接访问：

```js
window.NEXTBuds.available      // 是否有宿主
window.NEXTBuds.host           // 宿主对象（QWebChannel）
window.NEXTBuds.applySnapshot({ stateKey: 'charging', ancMode: 'off' })  // 手动灌数据
```

在真实宿主里，可用 Python 侧 `bridge.stateChanged.emit(json.dumps(payload))` 主动推送。
