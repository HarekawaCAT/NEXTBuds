"""测试能否打开耳机对应的 SPP COM 端口。"""

import ctypes
from ctypes import wintypes

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateFileW.restype = wintypes.HANDLE
k32.CreateFileW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.LPVOID,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HANDLE,
]

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3

for port in ("COM5", "COM16", "COM14", "COM3"):
    handle = k32.CreateFileW(
        f"\\\\.\\{port}",
        GENERIC_READ | GENERIC_WRITE,
        0,
        None,
        OPEN_EXISTING,
        0,
        None,
    )
    if handle in (None, wintypes.HANDLE(-1).value):
        err = ctypes.get_last_error()
        print(f"{port}: OPEN FAILED (error {err})", flush=True)
        continue
    print(f"{port}: OPENED", flush=True)
    k32.CloseHandle(wintypes.HANDLE(handle))
