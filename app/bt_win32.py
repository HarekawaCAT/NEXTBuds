"""Windows 蓝牙连接与断开（BluetoothSetServiceState）。"""

from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes
from uuid import UUID

log = logging.getLogger("nextbuds.bt")

BLUETOOTH_SERVICE_DISABLE = 0x00
BLUETOOTH_SERVICE_ENABLE = 0x01

A2DP_SINK = UUID("0000110b-0000-1000-8000-00805f9b34fb")
HFP = UUID("0000111e-0000-1000-8000-00805f9b34fb")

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


class BLUETOOTH_FIND_RADIO_PARAMS(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("hRadio", ctypes.c_void_p)]


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


_bthprops.BluetoothFindFirstRadio.argtypes = [
    ctypes.POINTER(BLUETOOTH_FIND_RADIO_PARAMS),
    ctypes.POINTER(ctypes.c_void_p),
]
_bthprops.BluetoothFindFirstRadio.restype = ctypes.c_void_p
_bthprops.BluetoothFindRadioClose.argtypes = [ctypes.c_void_p]
_bthprops.BluetoothFindRadioClose.restype = wintypes.BOOL

_bthprops.BluetoothFindFirstDevice.argtypes = [
    ctypes.POINTER(BLUETOOTH_DEVICE_SEARCH_PARAMS),
    ctypes.POINTER(BLUETOOTH_DEVICE_INFO),
]
_bthprops.BluetoothFindFirstDevice.restype = ctypes.c_void_p
_bthprops.BluetoothFindNextDevice.argtypes = [ctypes.c_void_p, ctypes.POINTER(BLUETOOTH_DEVICE_INFO)]
_bthprops.BluetoothFindNextDevice.restype = wintypes.BOOL
_bthprops.BluetoothFindDeviceClose.argtypes = [ctypes.c_void_p]
_bthprops.BluetoothFindDeviceClose.restype = wintypes.BOOL

_bthprops.BluetoothSetServiceState.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(BLUETOOTH_DEVICE_INFO),
    ctypes.POINTER(GUID),
    wintypes.DWORD,
]
_bthprops.BluetoothSetServiceState.restype = wintypes.DWORD


def _guid(u: UUID) -> GUID:
    return GUID.from_buffer_copy(u.bytes_le)


def parse_address(address: str) -> int:
    parts = address.replace("-", ":").split(":")
    if len(parts) != 6:
        raise ValueError(f"无效蓝牙地址：{address}")
    value = 0
    for i, part in enumerate(parts):
        value |= int(part, 16) << (8 * i)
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


def _first_radio() -> int | None:
    params = BLUETOOTH_FIND_RADIO_PARAMS()
    params.dwSize = ctypes.sizeof(params)
    radio = ctypes.c_void_p()
    handle = _bthprops.BluetoothFindFirstRadio(ctypes.byref(params), ctypes.byref(radio))
    if not handle:
        return None
    _bthprops.BluetoothFindRadioClose(handle)
    return radio.value


def _set_service(address: str, service: UUID, enabled: bool) -> bool:
    info = _device_info(address)
    if info is None:
        log.warning("未找到已配对设备：%s", address)
        return False

    radio = _first_radio()
    guid = _guid(service)
    flags = BLUETOOTH_SERVICE_ENABLE if enabled else BLUETOOTH_SERVICE_DISABLE
    rc = _bthprops.BluetoothSetServiceState(radio, ctypes.byref(info), ctypes.byref(guid), flags)
    if rc != 0:
        log.warning("BluetoothSetServiceState 失败：%s rc=%s", address, rc)
        return False
    return True


def connect(address: str) -> bool:
    ok = False
    for service in (HFP, A2DP_SINK):
        ok = _set_service(address, service, True) or ok
    log.info("连接 %s：%s", address, "ok" if ok else "失败")
    return ok


def disconnect(address: str) -> bool:
    ok = False
    for service in (A2DP_SINK, HFP):
        ok = _set_service(address, service, False) or ok
    log.info("断开 %s：%s", address, "ok" if ok else "失败")
    return ok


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
