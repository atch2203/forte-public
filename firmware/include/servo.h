#ifndef SERVO_H
#define SERVO_H

#include "pico/stdlib.h"

void servo_init(uint servo_pin);

void servo_set_pulse_width(uint servo_pin, float pulse_ms);

inline float servo_angle_to_pulse(float angle) {
    return 1.0f + (angle / 180.0f); // Convert angle to pulse width (1ms to 2ms)
}

#endif // SERVO_H