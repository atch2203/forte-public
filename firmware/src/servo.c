#include "servo.h"

#include "pico/stdlib.h"
#include "hardware/pwm.h"
#include "hardware/gpio.h"

void servo_init(uint servo_pin) {
    gpio_set_function(servo_pin, GPIO_FUNC_PWM);
    uint slice = pwm_gpio_to_slice_num(servo_pin);

    pwm_config config = pwm_get_default_config();
    pwm_config_set_clkdiv(&config, 64.0f); // 150MHz / 64 = 2.34375MHz
    pwm_config_set_wrap(&config, 46875);   // 2.34375MHz / 46875 ≈ 50Hz
    pwm_init(slice, &config, true);
}

void servo_set_pulse_width(uint servo_pin, float pulse_ms) {
    uint16_t level = (pulse_ms / 20.0f) * 46875;
    pwm_set_gpio_level(servo_pin, level);
}