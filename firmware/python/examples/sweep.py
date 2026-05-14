"""Move every stepper 0 -> 0x200 -> 0, one at a time."""

import argparse
import time

from forte import Forte


def wait_until(stepper, target, timeout=30.0, poll=0.02):
    deadline = time.monotonic() + timeout
    while stepper.position != target:
        if time.monotonic() > deadline:
            raise TimeoutError(f"stepper {stepper.index} stuck at {stepper.position}, want {target}")
        time.sleep(poll)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="serial port (auto-detect if omitted)")
    ap.add_argument("--speed", type=int, default=1000, help="steps/sec")
    ap.add_argument("--target", type=lambda s: int(s, 0), default=0x200,
                    help="target step count (accepts 0x... hex, default 0x200)")
    args = ap.parse_args()

    f = Forte(args.port) if args.port else Forte.autoconnect()
    with f:
        print("status:", f.status())
        f.reset(None)

        for s in f.steppers:
            s.set_speed(args.speed)
            s.set_enabled(True)

            print(f"stepper {s.index}: 0 -> {args.target}")
            s.position = args.target
            wait_until(s, args.target)
            print(f"stepper {s.index}: {args.target} -> 0")
            s.position = 0
            wait_until(s, 0)

        for s in f.steppers:
            s.set_enabled(False)

        for sv in f.servos:
            print(f"servo {sv.index}: 1.0 -> 2.0 ms")
            for ms in (1.0, 1.5, 2.0, 1.5):
                sv.set_pulse_width(ms)
                time.sleep(0.5)

        print("done.")


if __name__ == "__main__":
    main()
