# forte

Python client for the FORTE motor control firmware (RP2040 / Pico).

## Install

```sh
pip install -e .
```

## Quick start

```python
from forte import Forte

with Forte("/dev/ttyACM0") as f:
    print(f.status())              # "FORTE"

    # Per-stepper API
    f.steppers[0].set_speed(800)   # 800 steps/sec
    f.steppers[0].enable()
    f.steppers[0].position = 1600  # set target
    print(f.steppers[0].position)  # read current

    # Broadcast (index=None) hits all steppers
    f.set_speed(None, 400)
    f.set_position(None, 0)

    # Read all positions in one round-trip
    print(f.get_all_positions())   # (p0, p1, p2, p3, p4, p5)

    # Servos: pulse width in ms
    f.servos[0].set_pulse_width(1.5)
```

Auto-detect a connected Pico:

```python
f = Forte.autoconnect()
```

## Protocol

Single-byte command = `(address << 4) | command`. `address = 0xF` broadcasts.

| cmd | name | payload (LE) | reply |
|-----|------|--------------|-------|
| `0x00` | status | — | `0x00` + `"FORTE"` |
| `0x01` | reset stepper | — | `0x00` |
| `0x02` | set speed | `u32` steps/s | `0x00` |
| `0x03` | set enabled | `u8` | `0x00` |
| `0x04` | set target pos | `i32` | `0x00` |
| `0x05` | set servo pulse | `f32` ms | `0x00` |
| `0x06` | get position | — | `0x00` + `i32` (or 6×`i32` broadcast) |

Errors: `0x01` cmd not found, `0x02` invalid address.
