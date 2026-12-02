"""OpenFreebuds 引擎桥接。"""

from __future__ import annotations

import asyncio
import ctypes
import json
import logging
import queue
import threading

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


def build_snapshot(props: dict, state: int) -> dict:
    battery_props = props.get("battery") or {}
    battery = []
    for key, label in (("left", "左耳"), ("right", "右耳"), ("case", "充电盒")):
        value = battery_props.get(key)
        if isinstance(value, int):
            battery.append({"label": label, "value": value})

    charging = False
    raw_charging = battery_props.get("is_charging")
    if isinstance(raw_charging, str):
        try:
            charging = bool(json.loads(raw_charging))
        except ValueError:
            charging = raw_charging.lower() == "true"
    elif isinstance(raw_charging, bool):
        charging = raw_charging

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

    in_ear = False
    raw_in_ear = raw_state.get("in_ear")
    if isinstance(raw_in_ear, str):
        try:
            in_ear = bool(json.loads(raw_in_ear))
        except ValueError:
            in_ear = raw_in_ear.lower() == "true"
    elif isinstance(raw_in_ear, bool):
        in_ear = raw_in_ear

    return {
        "connected": state == STATE_CONNECTED,
        "charging": charging,
        "battery": battery,
        "ancMode": MODE_TO_UI.get(anc.get("mode"), "off"),
        "level": LEVEL_TO_UI.get(anc.get("level"), 0),
        "modes": modes,
        "levels": levels,
        "voice": "voice_boost" in level_keys,
        "inEar": in_ear,
        "name": info.get("device_model") or info.get("device_submodel") or "",
        "firmware": info.get("software_ver") or "",
        "info": {k: str(v) for k, v in info.items() if str(v).strip()},
    }


class OfbBridge:
    def __init__(self, device_name: str = "", device_address: str = ""):
        self.device_name = device_name
        self.device_address = device_address
        self.signals = OfbSignals()
        self._commands: queue.Queue = queue.Queue()
        self._props: dict = {}
        self._state = 0
        self._manager = None
        self._last_snapshot = ""
        self._thread = threading.Thread(target=self._thread_main, name="ofb", daemon=True)
        self._thread.start()

    def handle(self, method: str, args: list[str]) -> None:
        self._commands.put((method, list(args or [])))

    def notify(self, text: str) -> None:
        self.signals.toast.emit(text)

    def _thread_main(self) -> None:
        ctypes.windll.ole32.CoInitializeEx(None, 0x2)
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._run())
        except Exception:
            log.exception("OpenFreebuds 线程退出")
        finally:
            loop.close()
            ctypes.windll.ole32.CoUninitialize()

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
            return
        if not isinstance(props, dict):
            props = {}
        polls = getattr(self, "_polls", 0) + 1
        self._polls = polls
        if polls <= 8:
            log.info("poll#%s state=%s groups=%s", polls, state, sorted(props.keys()))
        if state == self._state and props == self._props:
            return
        self._state = state
        self._props = props
        self._emit()

    async def _drain(self) -> None:
        while not self._commands.empty():
            method, args = self._commands.get_nowait()
            try:
                await self._apply(method, args)
            except Exception:
                log.exception("执行界面指令失败：%s", method)

    async def _apply(self, method: str, args: list[str]) -> None:
        if method == "getSnapshot":
            self._emit()
            return

        if method == "setAncMode":
            mode = UI_TO_MODE.get(args[0] if args else "off", "normal")
            await self._manager.set_property("anc", "mode", mode)
            await self._poll()
            return

        if method == "setAncLevel":
            try:
                level = UI_TO_LEVEL[int(args[0])]
            except (ValueError, IndexError, KeyError):
                return
            await self._manager.set_property("anc", "level", level)
            await self._poll()
            return

        if method == "setConnected":
            self.notify("请在系统蓝牙设置里连接或断开耳机")
            return

        if method in ("setProperty", "setTheme", "setHotkey"):
            log.info("%s %s", method, args)

    def _snapshot(self) -> dict:
        return build_snapshot(self._props, self._state)

    def _emit(self) -> None:
        payload = json.dumps(self._snapshot(), ensure_ascii=False)
        if payload != self._last_snapshot:
            self._last_snapshot = payload
            self.signals.snapshot.emit(payload)
