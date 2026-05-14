"""Interactive utility to find each stepper's end positions.

Per motor: jog left/right with arrow keys, mark MIN/MAX positions, move on.
Saves a JSON file mapping stepper index -> {min, max}.
"""

import argparse
import json
import sys
import termios
import tty
from pathlib import Path

from forte import Forte, NUM_STEPPERS


HELP = """
Keys:
  Left  / Right    jog small (-/+)
  Up    / Down     jog big   (+/-)
  l                set MIN at current position
  r                set MAX at current position
  z                zero position counter here
  n / p            next / previous motor
  s                save and quit
  q                quit without saving
  ?                show this help
"""


def getch():
    """Blocking read of a single keystroke. Returns multi-byte for arrow keys."""
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == "\x1b":
            ch += sys.stdin.read(2)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    return ch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="serial port (auto-detect if omitted)")
    ap.add_argument("--speed", type=int, default=400, help="steps/sec")
    ap.add_argument("--small", type=int, default=10, help="small jog step count")
    ap.add_argument("--big", type=int, default=200, help="big jog step count")
    ap.add_argument("--out", default="endpoints.json", help="output JSON file")
    args = ap.parse_args()

    f = Forte(args.port) if args.port else Forte.autoconnect()
    with f:
        print("status:", f.status())
        f.reset(None)
        f.set_speed(None, args.speed)
        print(HELP)

        limits: dict[int, dict[str, int]] = {}
        i = 0
        f.reset(i)
        f.steppers[i].set_enabled(True)
        target = 0
        print(f"\n=== stepper {i} ===")

        try:
            while True:
                cur = f.steppers[i].position
                lim = limits.get(i, {})
                sys.stdout.write(
                    f"\rstepper {i}: pos={cur:+7d} target={target:+7d}"
                    f"  min={lim.get('min', '?'):>7}  max={lim.get('max', '?'):>7}    "
                )
                sys.stdout.flush()

                ch = getch()
                print()  # advance past status line for any printed message

                if ch == "q":
                    print("quit (no save)")
                    return
                if ch == "s":
                    Path(args.out).write_text(json.dumps(
                        {str(k): v for k, v in limits.items()}, indent=2,
                    ))
                    print(f"saved -> {args.out}")
                    return
                if ch == "?":
                    print(HELP)
                    continue
                if ch == "l":
                    limits.setdefault(i, {})["min"] = cur
                    print(f"  MIN[{i}] = {cur}")
                    continue
                if ch == "r":
                    limits.setdefault(i, {})["max"] = cur
                    print(f"  MAX[{i}] = {cur}")
                    continue
                if ch == "z":
                    f.steppers[i].set_enabled(False)
                    f.reset(i)
                    f.steppers[i].set_enabled(True)
                    target = 0
                    print(f"  zeroed stepper {i}")
                    continue
                if ch in ("n", "p"):
                    f.steppers[i].set_enabled(False)
                    i = (i + (1 if ch == "n" else -1)) % NUM_STEPPERS
                    f.reset(i)
                    f.steppers[i].set_enabled(True)
                    target = 0
                    print(f"=== stepper {i} ===")
                    continue

                delta = {
                    "\x1b[D": -args.small,  # Left
                    "\x1b[C":  args.small,  # Right
                    "\x1b[A":  args.big,    # Up
                    "\x1b[B": -args.big,    # Down
                }.get(ch, 0)
                if delta:
                    target += delta
                    f.steppers[i].position = target
        finally:
            for s in f.steppers:
                s.set_enabled(False)


if __name__ == "__main__":
    main()
