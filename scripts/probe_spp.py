"""直接测试 SPP 通道是否可连接。"""

import socket
import sys

ADDRESS = "30:66:D0:77:9C:37"

for channel in (1, 16):
    sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
    sock.settimeout(6)
    try:
        sock.connect((ADDRESS, channel))
        print(f"channel {channel}: CONNECTED", flush=True)
        sock.close()
    except Exception as exc:
        print(f"channel {channel}: {type(exc).__name__}: {exc}", flush=True)

sys.exit(0)
