# 界面桥接协议 / UI bridge contract

界面（`design/mockup.html`）与宿主（PySide6 + QWebEngine）之间不使用 `QWebChannel`
（本机 Qt 6.12 的 `Qt6WebChannel.dll` 在 JS 调 Python 时必崩），改为：

| 方向 | 机制 |
|---|---|
| 界面 → 宿主 | JS 把调用压进 `window.__nbQueue`，宿主每 **120ms** 用 `runJavaScript` 取走 |
| 宿主 → 界面 | 宿主用 `runJavaScript("NEXTBuds.applySnapshot(<json>)")` 主动推送 |

浏览器直接打开时 `NEXTBuds.host` 为 `false`，`call()` 直接返回 `false`，界面走演示数据。

## 一、界面侧 API

```js
window.NEXTBuds.host                // 是否已连接宿主
window.NEXTBuds.init()              // 宿主加载完成后调用，置 host = true
window.NEXTBuds.call(method, ...args)   // 入队，返回 true 表示已提交
window.NEXTBuds.applySnapshot(json)     // 宿主推送状态
```

队列项格式：`{ "m": "方法名", "a": ["参数1", "参数2"] }`，参数统一为字符串。

## 二、宿主方法

| 方法 | 参数 | 说明 |
|---|---|---|
| `getSnapshot` | — | 请求全量快照，宿主立即 `push()` |
| `setAncMode` | `off` / `anc` / `awareness` | 切换降噪模式 |
| `setAncLevel` | `0` / `1` / `2` / `3` | 华为档位：智能 3、轻度 1、均衡 0、深度 2 |
| `setProperty` | `key`, `value` | 通用属性写入 |
| `setConnected` | `"true"` / `"false"` | 连接 / 断开 |
| `setHotkey` | `id`, `"Ctrl+Alt+H"` | 注册全局热键 |
| `setTheme` | `light` / `dark` / `auto` | 主题偏好 |

属性键：全局 `trayHidden`、`showBattery`、`speakNotify`、`audioChange`、`showPopup`、
`autostart`、`debugLog`；单设备用 `<设备键>.<属性>`，如 `connected.ear`、`beatspro.ear`。

## 三、快照结构

```json
{
  "stateKey": "connected",
  "ancMode": "anc",
  "device": {
    "name": "HUAWEI FreeBuds Pro 2",
    "connected": true,
    "battery": [
      { "label": "左耳", "value": 100 },
      { "label": "右耳", "value": 98 },
      { "label": "充电盒", "value": 64 }
    ],
    "capabilities": { "anc": true, "awareness": true, "levels": true, "voice": true, "ear": true }
  }
}
```

- `stateKey` 命中演示状态时切换整页展示
- `ancMode` 命中时更新降噪控件
- `toast` 字段（单独下发）让界面弹提示，不改变其他状态
- `capabilities` 决定控件显隐：无 `anc` 则降噪禁用、无 `levels` 隐藏档位、
  无 `voice` 隐藏透传人声、无 `ear` 隐藏入耳检测

## 四、错误处理

- 宿主方法抛异常只记录日志，不影响界面
- 未知方法记录 warning 后丢弃
- 队列取空返回 `[]`，轮询不产生副作用

## 五、调试

```js
window.NEXTBuds.host                      // 是否已连宿主
window.NEXTBuds.call('setAncMode', 'off') // 手动触发
window.__nbQueue                          // 待发送队列
```
