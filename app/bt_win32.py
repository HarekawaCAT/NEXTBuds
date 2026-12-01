"""Windows 蓝牙设备查询。"""

from __future__ import annotations

import ctypes
import logging
import os
from ctypes import wintypes

log = logging.getLogger("nextbuds.bt")

_bthprops = ctypes.WinDLL("bthprops.cpl", use_last_error=True)


class SYSTEMTIME(ctypes.Structure):
    _fields_ = [
        ("wYear", wintypes.WORD),
        ("wMonth", wintypes.WORD),
        ("wDayOfWeek", wintypes.WORD),
        ("wDay", wintypes.WORD),
        ("wHour", wintypes.WORD),
        ("wMinute", wintypes.WORD),
        ("wSecond", wintypes.WORD),
        ("wMilliseconds", wintypes.WORD),
    ]


class BLUETOOTH_ADDRESS(ctypes.Union):
    _fields_ = [("ullLong", ctypes.c_ulonglong), ("rgBytes", ctypes.c_ubyte * 6)]


class BLUETOOTH_DEVICE_INFO(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("Address", BLUETOOTH_ADDRESS),
        ("ulClassofDevice", wintypes.ULONG),
        ("fConnected", wintypes.BOOL),
        ("fRemembered", wintypes.BOOL),
        ("fAuthenticated", wintypes.BOOL),
        ("stLastSeen", SYSTEMTIME),
        ("stLastUsed", SYSTEMTIME),
        ("szName", wintypes.WCHAR * 248),
    ]


class BLUETOOTH_DEVICE_SEARCH_PARAMS(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("fReturnAuthenticated", wintypes.BOOL),
        ("fReturnRemembered", wintypes.BOOL),
        ("fReturnUnknown", wintypes.BOOL),
        ("fReturnConnected", wintypes.BOOL),
        ("fIssueInquiry", wintypes.BOOL),
        ("cTimeoutMultiplier", ctypes.c_ubyte),
        ("hRadio", ctypes.c_void_p),
    ]


_bthprops.BluetoothFindFirstDevice.argtypes = [
    ctypes.POINTER(BLUETOOTH_DEVICE_SEARCH_PARAMS),
    ctypes.POINTER(BLUETOOTH_DEVICE_INFO),
]
_bthprops.BluetoothFindFirstDevice.restype = ctypes.c_void_p
_bthprops.BluetoothFindNextDevice.argtypes = [ctypes.c_void_p, ctypes.POINTER(BLUETOOTH_DEVICE_INFO)]
_bthprops.BluetoothFindNextDevice.restype = wintypes.BOOL
_bthprops.BluetoothFindDeviceClose.argtypes = [ctypes.c_void_p]
_bthprops.BluetoothFindDeviceClose.restype = wintypes.BOOL


def parse_address(address: str) -> int:
    parts = address.replace("-", ":").split(":")
    if len(parts) != 6:
        raise ValueError(f"无效蓝牙地址：{address}")
    value = 0
    for part in parts:
        value = (value << 8) | int(part, 16)
    return value


def format_address(info: BLUETOOTH_DEVICE_INFO) -> str:
    return ":".join(f"{b:02X}" for b in reversed(bytes(info.Address.rgBytes)))


def _search_params() -> BLUETOOTH_DEVICE_SEARCH_PARAMS:
    params = BLUETOOTH_DEVICE_SEARCH_PARAMS()
    params.dwSize = ctypes.sizeof(params)
    params.fReturnAuthenticated = True
    params.fReturnRemembered = True
    params.fReturnUnknown = False
    params.fReturnConnected = True
    params.fIssueInquiry = False
    params.cTimeoutMultiplier = 1
    return params


def _new_info() -> BLUETOOTH_DEVICE_INFO:
    info = BLUETOOTH_DEVICE_INFO()
    info.dwSize = ctypes.sizeof(info)
    return info


def _device_info(address: str) -> BLUETOOTH_DEVICE_INFO | None:
    target = parse_address(address)
    info = _new_info()
    handle = _bthprops.BluetoothFindFirstDevice(ctypes.byref(_search_params()), ctypes.byref(info))
    if not handle:
        return None

    found = None
    try:
        while True:
            if info.Address.ullLong == target:
                found = BLUETOOTH_DEVICE_INFO.from_buffer_copy(info)
                break
            info.dwSize = ctypes.sizeof(info)
            if not _bthprops.BluetoothFindNextDevice(handle, ctypes.byref(info)):
                break
    finally:
        _bthprops.BluetoothFindDeviceClose(handle)
    return found


def is_connected(address: str) -> bool:
    info = _device_info(address)
    return bool(info and info.fConnected)


def list_paired() -> list[dict]:
    info = _new_info()
    out: list[dict] = []
    handle = _bthprops.BluetoothFindFirstDevice(ctypes.byref(_search_params()), ctypes.byref(info))
    if not handle:
        return out
    try:
        while True:
            out.append({
                "name": info.szName,
                "address": format_address(info),
                "connected": bool(info.fConnected),
                "remembered": bool(info.fRemembered),
            })
            info.dwSize = ctypes.sizeof(info)
            if not _bthprops.BluetoothFindNextDevice(handle, ctypes.byref(info)):
                break
    finally:
        _bthprops.BluetoothFindDeviceClose(handle)
    return out


def open_bluetooth_settings() -> bool:
    try:
        os.startfile("ms-settings:bluetooth")
        return True
    except OSError:
        log.warning("无法打开系统蓝牙设置")
        return False
