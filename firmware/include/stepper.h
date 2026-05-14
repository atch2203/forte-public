#ifndef STEPPER_H
#define STEPPER_H

#include "pico/stdlib.h"
#include <stdbool.h>

typedef struct {
    uint en_pin;
    uint step_pin;
    uint dir_pin;
    int reset_pin; // Optional, -1 if not used
} stepper_pins_t;

typedef struct {
    stepper_pins_t pins;
    
    // Position tracking
    int target_position;
    int current_position;

    // Timing control
    uint us_per_edge;
    uint64_t last_edge_time;

    // Pin shadow states (for fast updates without reading from GPIO)
    bool enabled;
    bool dir;
    bool step;
} stepper_t;


void stepper_init(stepper_t* stepper, stepper_pins_t pins);

void stepper_reset(stepper_t* stepper, bool reset_en);

void stepper_set_enabled(stepper_t* stepper, bool enabled);

void stepper_update(stepper_t* stepper);

inline uint stepper_steps_per_second_to_us_per_edge(uint steps_per_second) {
    return 1000000 / (steps_per_second * 2); // Multiply by 2 for full step pulse (rising + falling edge)
};

#endif // STEPPER_H