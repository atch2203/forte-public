#ifndef CONFIG_H
#define CONFIG_H

#include "stepper.h"

#define NUM_STEPPERS 6
const stepper_pins_t stepper_pins[NUM_STEPPERS] = {
    {2,  4,  5,  3},    // Stepper 1
    {6,  8,  9,  7},    // Stepper 2
    {10, 12, 13, 11},   // Stepper 3
    {21, 19, 18, 20},   // Stepper 4
    {16, 22, 17, -1},   // External Stepper 1 - out to in - step, ground, dir, enable
    {15, 26, 14, -1},   // External Stepper 2
};

#define NUM_SERVOS 2
const uint servo_pins[NUM_SERVOS] = {27, 28}; // Servo 1, Servo 2

#endif // CONFIG_H