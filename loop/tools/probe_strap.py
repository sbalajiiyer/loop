"""Quick look at what the WHOOP strap offers over Bluetooth, without starting a session.

Connects, lists services and characteristics, then tries to subscribe to the standard
heart-rate measurement (0x2A37) with no CLIENT_HELLO and no pairing, and prints the
first few notifications. Read-only: it never writes to the strap.

    python -m loop.tools.probe_strap [--address XX:..] [--seconds 25]
"""
from __future__ import annotations

import argparse
import asyncio
import logging

from bleak import BleakClient

from .. import config
from ..ble import protocol as P
from ..ble.frames import parse_standard_hr


async def probe(address: str, seconds: float) -> None:
    async with BleakClient(address, timeout=30) as c:
        print("connected", flush=True)
        for s in c.services:
            chars = [f"{ch.uuid[4:8]}({','.join(ch.properties)})" for ch in s.characteristics]
            print("service", s.uuid, " ".join(chars), flush=True)
        got = {"n": 0, "rr": 0}

        def on_hr(_, data: bytearray) -> None:
            got["n"] += 1
            try:
                bpm, rr = parse_standard_hr(bytes(data))
            except Exception:  # noqa: BLE001
                bpm, rr = None, []
            got["rr"] += bool(rr)
            if got["n"] <= 10:
                print(f"HR raw={bytes(data).hex()} bpm={bpm} rr={rr}", flush=True)

        try:
            await asyncio.wait_for(c.start_notify(P.HR_MEASUREMENT, on_hr), 20)
            print("subscribed to standard heart rate (2A37)", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"could not subscribe to 2A37: {type(e).__name__}: {e}", flush=True)
            return
        await asyncio.sleep(seconds)
        print(f"RESULT notifications={got['n']} with_beat_intervals={got['rr']}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--address", default=config.get("WHOOP_ADDRESS"))
    ap.add_argument("--seconds", type=float, default=25)
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)
    if not args.address:
        raise SystemExit("Set WHOOP_ADDRESS in .env or pass --address")
    asyncio.run(probe(args.address, args.seconds))


if __name__ == "__main__":
    main()
