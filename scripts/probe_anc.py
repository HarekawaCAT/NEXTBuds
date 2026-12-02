"""直接验证 OpenFreebuds 的降噪写入。"""

import asyncio
import json

import openfreebuds

DEVICE = "HUAWEI FreeBuds Pro 2"
ADDRESS = "30:66:D0:77:9C:37"


async def main() -> None:
    manager = await openfreebuds.create()
    await manager.start(DEVICE, ADDRESS)

    for _ in range(8):
        await asyncio.sleep(1)
        props = await manager.get_property(None, None)
        if props and "anc" in props:
            break

    print("ANC before:", json.dumps((await manager.get_property("anc", None)), ensure_ascii=False), flush=True)

    result = await manager.set_property("anc", "mode", "cancellation")
    print("set_property ->", result, flush=True)
    await asyncio.sleep(2)
    print("ANC after anc:", json.dumps((await manager.get_property("anc", None)), ensure_ascii=False), flush=True)

    await manager.set_property("anc", "mode", "normal")
    await asyncio.sleep(2)
    print("ANC restored:", json.dumps((await manager.get_property("anc", None)), ensure_ascii=False), flush=True)

    try:
        await manager.stop()
    except Exception:
        pass
    try:
        await manager.destroy()
    except Exception:
        pass


asyncio.run(main())
