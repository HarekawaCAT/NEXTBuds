"""监控耳机蓝牙连接与音频端点状态，用于定位掉线时刻。"""

import sys
import time
import winreg
from datetime import datetime

sys.path.insert(0, r"E:\GitHub\NEXTBuds\app")

from bt_win32 import is_connected

ADDRESS = "30:66:D0:77:9C:37"
RENDER = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render"
LOG = r"E:\GitHub\NEXTBuds\_audio_monitor.log"

STATE = {1: "active", 2: "disabled", 4: "notpresent", 8: "unplugged"}


def endpoint_states() -> list[str]:
    result = []
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, RENDER)
    except OSError:
        return result
    index = 0
    while True:
        try:
            guid = winreg.EnumKey(root, index)
        except OSError:
            break
        index += 1
        try:
            with winreg.OpenKey(root, guid) as dev:
                state, _ = winreg.QueryValueEx(dev, "DeviceState")
            with winreg.OpenKey(root, rf"{guid}\Properties") as props:
                name, _ = winreg.QueryValueEx(props, "{b3f8fa53-0004-438e-9003-51a46e139bfc},6")
            if "FreeBuds" in name:
                result.append(f"{name}={STATE.get(state, state)}")
        except OSError:
            continue
    winreg.CloseKey(root)
    return result


with open(LOG, "w", encoding="utf-8") as handle:
    handle.write(f"# monitor start {datetime.now():%H:%M:%S}\n")
    while True:
        line = (
            f"{datetime.now():%H:%M:%S} bt={is_connected(ADDRESS)} "
            f"endpoints={';'.join(endpoint_states()) or 'none'}"
        )
        print(line, flush=True)
        handle.write(line + "\n")
        handle.flush()
        time.sleep(2)
