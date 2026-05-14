#include "stepper.h"

void stepper_init(stepper_t* stepper, stepper_pins_t pins) {
    stepper->pins = pins;
    stepper->us_per_edge = 50;

    // Initialize GPIO pins
    gpio_init(pins.en_pin);
    gpio_set_dir(pins.en_pin, GPIO_OUT);

    gpio_init(pins.step_pin);
    gpio_set_dir(pins.step_pin, GPIO_OUT);

    gpio_init(pins.dir_pin);
    gpio_set_dir(pins.dir_pin, GPIO_OUT);

    if (pins.reset_pin >= 0) {
        gpio_init(pins.reset_pin);
        gpio_set_dir(pins.reset_pin, GPIO_OUT);
    }

    // Put the stepper in a known state
    stepper_reset(stepper, true);
}

/**
 * Resets the internal state of the stepper and resets the stepper driver if possible.
 * @note This resets the target and current position to 0, but does not move the motor. It is the caller's responsibility to move the motor to a known position after this if needed.
 * @param stepper The stepper to reset
 * @param reset_en If true, it will also disable the stepper putting it into a completely known state (else the stepper could be enabled or disabled).
 */
void stepper_reset(stepper_t* stepper, bool reset_en) {
    // Put all the pins in a known state
    gpio_put(stepper->pins.step_pin, 0);
    gpio_put(stepper->pins.dir_pin, 0);
    stepper->step = false;
    stepper->dir = false;
    
    if (reset_en) {
        stepper_set_enabled(stepper, false);
    }

    if (stepper->pins.reset_pin >= 0) {
        gpio_put(stepper->pins.reset_pin, 0);
        sleep_us(100);
        gpio_put(stepper->pins.reset_pin, 1);
    }

    // Reset all variables
    stepper->target_position = 0;
    stepper->current_position = 0;
    stepper->last_edge_time = 0;
}

void stepper_set_enabled(stepper_t* stepper, bool enabled) {
    gpio_put(stepper->pins.en_pin, enabled ? 0 : 1); // Assuming active low enable
    stepper->enabled = enabled;
}

void stepper_update(stepper_t* stepper) {
    // Check if the stepper is enabled and if we need to move
    if (!stepper->enabled || stepper->current_position == stepper->target_position) {
        return;
    }

    // Check if enough time has passed since the last step edge
    uint64_t now = time_us_64();
    if (now - stepper->last_edge_time < stepper->us_per_edge) {
        return;
    }

    // Update last edge time
    stepper->last_edge_time = now;

    // Update direction if needed
    bool dir = stepper->target_position > stepper->current_position;
    if (dir != stepper->dir) {
        gpio_put(stepper->pins.dir_pin, dir);
        stepper->dir = dir;
        return; // Wait for the next update to step after changing direction
    }

    // toggle the step pin edge and wait for the next update to toggle it back
    if (stepper->step) {
        // Only update position on the falling edge to ensure a full pulse is sent
        stepper->current_position += (stepper->dir * 2) - 1; 
    }
    stepper->step = !stepper->step;
    gpio_put(stepper->pins.step_pin, stepper->step);
}