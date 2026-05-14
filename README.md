# FORTE

An open-source, low-cost, 6-DOF cable-driven robot arm with a gripper.

**[Paper](https://arxiv.org/abs/2507.15693)** | **[Bill of Materials](https://docs.google.com/spreadsheets/d/1UgINEvGWDMy9Xh-1QF-_SorpOUm0m2X1XwdEwk8JHR0/edit?usp=sharing)** | **[CAD Model](https://cad.onshape.com/documents/34cbb8518355bae3fa516040/w/d2609f2f77171f4f9a09a84e/e/b31618753af733284a83dd02?renderMode=0&uiState=6a0642c24c385b37bb9a7abb)**

## Construction and Electronics

### Mechanical Assembly

All the parts can be 3D printed. STL files for the robot arm are included in `cad-files/`. The full parametric CAD model is available on [Onshape](https://cad.onshape.com/documents/34cbb8518355bae3fa516040/w/d2609f2f77171f4f9a09a84e/e/b31618753af733284a83dd02?renderMode=0&uiState=6a0642c24c385b37bb9a7abb). Refer to the [Bill of Materials](https://docs.google.com/spreadsheets/d/1UgINEvGWDMy9Xh-1QF-_SorpOUm0m2X1XwdEwk8JHR0/edit?usp=sharing) for a complete list of required parts including motors, bearings, fasteners, and cable.

### Electronics

The arm is controlled by a Raspberry Pi Pico 2 (RP2040). The wiring is as follows:

| Channel | Step | Dir | Enable | Reset |
|---------|------|-----|--------|-------|
| Stepper 1 | GP4 | GP5 | GP2 | GP3 |
| Stepper 2 | GP8 | GP9 | GP6 | GP7 |
| Stepper 3 | GP12 | GP13 | GP10 | GP11 |
| Stepper 4 | GP19 | GP18 | GP21 | GP20 |
| Stepper 5 (external) | GP22 | GP17 | GP16 | — |
| Stepper 6 (external) | GP26 | GP14 | GP15 | — |

| Channel | Signal |
|---------|--------|
| Servo 1 | GP27 |
| Servo 2 | GP28 |

Steppers 1–4 use onboard DRV8825 drivers with enable and reset pins. Steppers 5–6 connect to external drivers (step/dir/enable only). Servos are driven via hardware PWM. For further details on the electronics, see the [paper](https://arxiv.org/abs/2507.15693).


## Software

### `firmware/` — Motor Control Firmware (RP2040)

C firmware for the Pi Pico 2 that drives 6 stepper motors and 2 servos over USB serial.

### `firmware/python/` — Python Client Library

Python package for communicating with the firmware over serial.

**Install:**

```sh
cd firmware/python
pip install -e .
```

**Usage:**

```python
from forte import Forte

with Forte("/dev/ttyACM0") as f:
    print(f.status())              # "FORTE"
    f.steppers[0].set_speed(800)
    f.steppers[0].enable()
    f.steppers[0].position = 1600
    print(f.get_all_positions())

    f.servos[0].set_pulse_width(1.5)
```

See `firmware/python/examples/` for more usage examples.

### `simulation/` — MuJoCo Simulation

MuJoCo model and viewer for the FORTE arm.

**Install dependencies:**

```sh
cd simulation
pip install mujoco numpy glfw
```

**Run:**

```sh
cd simulation
python control.py
```

This launches an interactive MuJoCo viewer with the full robot model. The control loop in `control.py` can be modified to test custom controllers.
