from forte import Forte
import time
with Forte('/dev/ttyACM0') as f:
# NO broadcast — per-stepper config
    f.steppers[5].set_speed(400)
    f.steppers[5].set_enabled(True)
    time.sleep(0.1)
    f.steppers[5].position = 0x200
    for _ in range(30):
        print(f.steppers[5].position)
        time.sleep(0.1)
    f.steppers[5].position = 0
    for _ in range(30):
        print(f.steppers[5].position)
        time.sleep(0.1)
    f.steppers[5].set_enabled(False)
