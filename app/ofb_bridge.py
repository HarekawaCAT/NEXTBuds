"""OpenFreebuds 引擎桥接（qasync 主线程事件循环）。"""

from __future__ import annotations

import asyncio
import json
import logging
import queue

from PySide6.QtCore import QObject, Signal

log = logging.getLogger("nextbuds.ofb")

MODE_TO_UI = {"normal": "off", "cancellation": "anc", "awareness": "awareness"}
LEVEL_TO_UI = {"comfort": 1, "normal": 0, "ultra": 2, "dynamic": 3, "voice_boost": 1}
LEVEL_LABEL = {
    "comfort": "轻度",
    "normal": "均衡",
    "ultra": "深度",
    "dynamic": "智能",
    "voice_boost": "人声增强",
}
UI_TO_MODE = {v: k for k, v in MODE_TO_UI.items()}
UI_TO_LEVEL = {1: "comfort", 0: "normal", 2: "ultra", 3: "dynamic"}

STATE_CONNECTED = 3


class OfbSignals(QObject):
    snapshot = Signal(str)
    toast = Signal(str)


def _split(value) -> list[str]:
    if not isinstance(value, str) or not value:
        return []
    return [item for item in value.split(",") if item]


def _parse_bool(value, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        try:
            return bool(json.loads(value))
        except ValueError:
            return value.lower() == "true"
    return default


def build_snapshot(props: dict, state: int) -> dict:
    battery_props = props.get("battery") or {}
    battery = []
    for key, label in (("left", "左耳"), ("right", "右耳"), ("case", "充电盒")):
        value = battery_props.get(key)
        if isinstance(value, int):
            battery.append({"label": label, "value": value})

    anc = props.get("anc") or {}
    info = props.get("info") or {}
    raw_state = props.get("state") or {}

    modes = [MODE_TO_UI[m] for m in _split(anc.get("mode_options")) if m in MODE_TO_UI]
    level_keys = _split(anc.get("level_options"))
    levels = [
        {"value": LEVEL_TO_UI[key], "label": LEVEL_LABEL[key]}
        for key in level_keys
        if key in LEVEL_TO_UI
    ]

    return {
        "connected": state == STATE_CONNECTED,
        "charging": _parse_bool(battery_props.get("is_charging")),
        "battery": battery,
        "ancMode": MODE_TO_UI.get(anc.get("mode"), "off"),
        "level": LEVEL_TO_UI.get(anc.get("level"), 0),
        "modes": modes,
        "levels": levels,
        "voice": "voice_boost" in level_keys,
        "inEar": _parse_bool(raw_state.get("in_ear")),
        "name": info.get("device_model") or info.get("device_submodel") or "",
        "firmware": info.get("software_ver") or "",
        "info": {k: str(v) for k, v in info.items() if str(v).strip()},
    }


class OfbBridge:
    def __init__(self, device_name: str = "", device_address: str = "", loop=None):
        self.device_name = device_name
        self.device_address = device_address
        self.signals = OfbSignals()
        self._commands: queue.Queue = queue.Queue()
        self._props: dict = {}
        self._state = 0
        self._manager = None
        self._last_snapshot = ""
        self._polls = 0
        self._warned = False
        self.on_open_settings = None
        self.on_quit = None
        self.on_tray_battery = None
        self._switching = False

        self._loop = loop or asyncio.get_event_loop()
        self._task = self._loop.create_task(self._run())

    def handle(self, method: str, args: list[str]) -> None:
        self._commands.put((method, list(args or [])))

    def notify(self, text: str) -> None:
        self.signals.toast.emit(text)

    async def _run(self) -> None:
        import openfreebuds

        self._manager = await openfreebuds.create()
        if self.device_name and self.device_address:
            try:
                await self._manager.start(self.device_name, self.device_address)
                log.info("已启动设备驱动：%s role=%s", self.device_name, self._manager.role)
            except Exception:
                log.exception("启动设备失败")
                self.notify("启动耳机失败，请检查系统蓝牙连接")
        else:
            self.notify("未指定耳机，界面为演示状态")

        while True:
            await self._drain()
            await self._poll()
            await asyncio.sleep(1)

    async def _poll(self) -> None:
        try:
            state = await self._manager.get_state()
            props = await self._manager.get_property(None, None)
        except Exception:
            log.exception("读取设备状态失败")
            return
        if not isinstance(props, dict):
            props = {}
        self._polls += 1
        if self._polls <= 8:
            log.info("poll#%s state=%s groups=%s", self._polls, state, sorted(props.keys()))
        if state != STATE_CONNECTED and self._polls >= 10 and not self._warned:
            self._warned = True
            self.notify("耳机未连接：请在系统蓝牙里连接，并关闭其它耳机管理软件")
        if state == self._state and props == self._props:
            return
        self._state = state
        self._props = props
        self._emit()

    async def _drain(self) -> None:
        while not self._commands.empty():
            method, args = self._commands.get_nowait()
            log.info("apply %s %s", method, args)
            try:
                await self._apply(method, args)
            except Exception:
                log.exception("执行界面指令失败：%s", method)

    async def _apply(self, method: str, args: list[str]) -> None:
        if method == "getSnapshot":
            self._emit(force=True)
            return

        if method == "setAncMode":
            mode = UI_TO_MODE.get(args[0] if args else "off", "normal")
            await self._manager.set_property("anc", "mode", mode)
            await asyncio.sleep(1)
            await self._refresh_anc()
            return

        if method == "setAncLevel":
            try:
                level = UI_TO_LEVEL[int(args[0])]
            except (ValueError, IndexError, KeyError):
                return
            await self._manager.set_property("anc", "level", level)
            await asyncio.sleep(1)
            await self._refresh_anc()
            return

        if method == "useDevice":
            if len(args) >= 2:
                await self._switch_device(args[0], args[1])
            return

        if method == "setTrayBattery":
            if self.on_tray_battery:
                self.on_tray_battery(str(args[0] if args else "true").lower() in ("1", "true", "on"))
            return

        if method == "openSettings":
            if self.on_open_settings:
                self.on_open_settings()
            return

        if method == "quit":
            if self.on_quit:
                self.on_quit()
            return

        if method == "setConnected":
            self.notify("请在系统蓝牙设置里连接或断开耳机")
            return

        if method in ("setProperty", "setTheme", "setHotkey"):
            log.info("%s %s", method, args)

    async def _refresh_anc(self) -> None:
        try:
            anc = await self._manager.get_property("anc", None)
        except Exception:
            log.exception("读取降噪状态失败")
            return
        if isinstance(anc, dict) and anc:
            self._props = {**self._props, "anc": anc}
            self._emit()

    def _snapshot(self) -> dict:
        data = build_snapshot(self._props, self._state)
        if self.device_name:
            data["name"] = self.device_name
        data["deviceAddress"] = self.device_address
        data["devices"] = self._paired_devices()
        return data

    @staticmethod
    def _paired_devices() -> list[dict]:
        try:
            from bt_win32 import list_paired
        except Exception:
            return []
        try:
            return [
                {"name": item["name"], "address": item["address"], "connected": item["connected"]}
                for item in list_paired()
            ]
        except Exception:
            return []

    async def _switch_device(self, name: str, address: str) -> None:
        if self._switching:
            return
        self._switching = True
        try:
            await self._manager.stop()
        except Exception:
            log.debug("停止旧设备失败", exc_info=True)
        self.device_name = name
        self.device_address = address
        self._props = {}
        self._state = 0
        self._polls = 0
        self._warned = False
        try:
            await self._manager.start(name, address)
            log.info("切换设备：%s (%s)", name, address)
        except Exception:
            log.exception("切换设备失败")
            self.notify(f"连接 {name} 失败")
        finally:
            self._switching = False

    def _emit(self, force: bool = False) -> None:
        payload = json.dumps(self._snapshot(), ensure_ascii=False)
        if force or payload != self._last_snapshot:
            self._last_snapshot = payload
            self.signals.snapshot.emit(payload)
