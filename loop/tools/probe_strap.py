"""Quick look at what the WHOOP strap offers over Bluetooth, without starting a session.

Connects, lists services and characteristics, then tries to subscribe to the standard
heart-rate measurement (0x2A37) with no CLIENT_HELLO and no pairing, and prints the
first few notifications. Without --hello it never writes to the strap; with --hello it sends only the
session-start frame and commands 14 and 3 (all on the safety allow-list).

    python -m loop.tools.probe_strap [--address XX:..] [--seconds 25]
"""
from __future__ import annotations

import argparse
import asyncio
import logging

from bleak import BleakClient

from .. import config
from ..ble import protocol as P
from ..ble.frames import FrameAssembler, build_frame, parse_standard_hr


async def probe(address: str, seconds: float, hello: bool) -> None:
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
        if hello:
            # Session start + "turn on heart-rate broadcast" (command 14), both on the
            # safety allow-list. Also listen on the strap's own channels.
            frames = {"n": 0}
            types: dict[int, int] = {}
            asm = {name: FrameAssembler() for name in P.NOTIFY_CHARS}

            def make(name):
                def cb(_, data: bytearray) -> None:
                    frames["n"] += 1
                    pts = [f.packet_type for f in asm[name].feed(bytes(data))]
                    for t in pts:
                        types[t] = types.get(t, 0) + 1
                    if frames["n"] <= 12:
                        print(f"{name}: {bytes(data).hex()[:60]} types={pts}", flush=True)
                return cb

            for name, uuid in P.NOTIFY_CHARS.items():
                try:
                    await asyncio.wait_for(c.start_notify(uuid, make(name)), 10)
                except Exception as e:  # noqa: BLE001
                    print(f"no {name} channel: {type(e).__name__}", flush=True)
            for label, payload, resp in (("hello (no response)", P.CLIENT_HELLO, False),
                                         ("cmd 14 on", build_frame(bytes([P.PT_COMMAND, 2, P.CMD_TOGGLE_GENERIC_HR_PROFILE, 1])), False),
                                         ("cmd 3 on", build_frame(bytes([P.PT_COMMAND, 3, P.CMD_TOGGLE_REALTIME_HR, 1])), False)):
                try:
                    await asyncio.wait_for(c.write_gatt_char(P.CHAR_CMD_TO_STRAP, payload, response=resp), 10)
                    print(f"sent {label}", flush=True)
                except Exception as e:  # noqa: BLE001
                    print(f"could not send {label}: {type(e).__name__}: {e}", flush=True)
                await asyncio.sleep(2)
        await asyncio.sleep(seconds)
        print(f"RESULT notifications={got['n']} with_beat_intervals={got['rr']}"
              + (f" strap_frames={frames['n']} packet_types={types}" if hello else ""), flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--address", default=config.get("WHOOP_ADDRESS"))
    ap.add_argument("--seconds", type=float, default=25)
    ap.add_argument("--hello", action="store_true", help="send session start and command 14 first")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)
    if not args.address:
        raise SystemExit("Set WHOOP_ADDRESS in .env or pass --address")
    asyncio.run(probe(args.address, args.seconds, args.hello))


if __name__ == "__main__":
    main()
