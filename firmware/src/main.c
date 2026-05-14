#include <stdio.h>

#include "pico/stdlib.h"
#include "pico/stdio_usb.h"
#include "pico/multicore.h"

#include "config.h"
#include "stepper.h"
#include "servo.h"

#define BROADCAST_ADDRESS 0xF

typedef enum {
    CMD_OK = 0x00,
    CMD_CMD_NOT_FOUND = 0x01,
    CMD_INVALID_ADDRESS = 0x02,
} command_response_t;

stepper_t steppers[NUM_STEPPERS];

void core1_entry(){
    // This is where all the steppers will be updated
    while (true) {
        for (size_t i = 0; i < NUM_STEPPERS; i++) {
            stepper_update(steppers + i);
        }
    }
}

void handle_input(){
    int input = getc(stdin); // Wait for any input to move the steppers
    uint8_t command = input & 0xF; // Mask to get the lower 4 bits for the command
    uint8_t address = (input >> 4) & 0xF; // Get the upper 4 bits for the address

    switch (command) {
        case 0x00:
            // Get board status (just return magic for now)
            putc(0x00, stdout);
            fwrite("FORTE", 1, 5, stdout);
            return;
        
        case 0x01:
            // Reset steppers
            if (address < NUM_STEPPERS) {
                stepper_reset(steppers + address, false);
                putc(CMD_OK, stdout);
                return;
            }
            
            if (address == BROADCAST_ADDRESS) { // Broadcast reset to all steppers
                for (size_t i = 0; i < NUM_STEPPERS; i++) {
                    stepper_reset(steppers + i, false);
                }
                putc(CMD_OK, stdout);
                return;
            } 

            putc(CMD_INVALID_ADDRESS, stdout);
            return;
        
        case 0x02:
            // Configure steppers (set target speed)
            uint steps_per_second;
            fread(&steps_per_second, sizeof(steps_per_second), 1, stdin);
            if (address < NUM_STEPPERS) {
                steppers[address].us_per_edge = stepper_steps_per_second_to_us_per_edge(steps_per_second);
                putc(CMD_OK, stdout);
                return;
            }

            if (address == BROADCAST_ADDRESS) { // Broadcast speed to all steppers
                uint us_per_edge = stepper_steps_per_second_to_us_per_edge(steps_per_second);
                for (size_t i = 0; i < NUM_STEPPERS; i++) {
                    steppers[i].us_per_edge = us_per_edge;
                }
                putc(CMD_OK, stdout);
                return;
            }

            putc(CMD_INVALID_ADDRESS, stdout);
            return;
        
        case 0x03:
            // Set stepper enabled/disabled
            uint8_t enabled = fgetc(stdin);
            if (address < NUM_STEPPERS) {
                stepper_set_enabled(steppers + address, enabled);
                putc(CMD_OK, stdout);
                return;
            }

            if (address == BROADCAST_ADDRESS) { // Broadcast enabled state to all steppers
                for (size_t i = 0; i < NUM_STEPPERS; i++) {
                    stepper_set_enabled(steppers + i, enabled);
                }
                putc(CMD_OK, stdout);
                return;
            }

            putc(CMD_INVALID_ADDRESS, stdout);
            return;
        
        case 0x04:
            // Set stepper position
            int target_position;
            fread(&target_position, sizeof(target_position), 1, stdin);
            if (address < NUM_STEPPERS) {
                steppers[address].target_position = target_position;
                putc(CMD_OK, stdout);
                return;
            } 

            if (address == BROADCAST_ADDRESS) { // Broadcast target position to all steppers
                for (size_t i = 0; i < NUM_STEPPERS; i++) {
                    steppers[i].target_position = target_position;
                }
                putc(CMD_OK, stdout);
                return;
            }

            putc(CMD_INVALID_ADDRESS, stdout);
            return;
        
        case 0x05:
            // Set servo position
            float pulse_width_ms;
            fread(&pulse_width_ms, sizeof(pulse_width_ms), 1, stdin);
            if (address < NUM_SERVOS) {
                servo_set_pulse_width(servo_pins[address], pulse_width_ms);
                putc(CMD_OK, stdout);
                return;
            }

            if (address == BROADCAST_ADDRESS) { // Broadcast pulse width to all servos
                for (size_t i = 0; i < NUM_SERVOS; i++) {
                    servo_set_pulse_width(servo_pins[i], pulse_width_ms);
                }
                putc(CMD_OK, stdout);
                return;
            }

            putc(CMD_INVALID_ADDRESS, stdout);
            return;
        
        case 0x06:
            // Get stepper position
            if (address < NUM_STEPPERS) {
                int current_position = steppers[address].current_position;
                putc(CMD_OK, stdout);
                fwrite(&current_position, sizeof(current_position), 1, stdout);
                return;
            }

            if (address == BROADCAST_ADDRESS) { // Broadcast get position to all steppers (returns positions in sequence)
                putc(CMD_OK, stdout);
                for (size_t i = 0; i < NUM_STEPPERS; i++) {
                    int current_position = steppers[i].current_position;
                    fwrite(&current_position, sizeof(current_position), 1, stdout);
                }
                return;
            }

            putc(CMD_INVALID_ADDRESS, stdout);
            return;

        default:
            putc(CMD_CMD_NOT_FOUND, stdout);
            return;
    }
}

int main()
{
    stdio_init_all();
    // Disable CRLF translation so binary protocol bytes (0x0A) aren't expanded to 0x0D 0x0A.
    stdio_set_translate_crlf(&stdio_usb, false);

    // Make all the steppers
    for (size_t i = 0; i < NUM_STEPPERS; i++) {
        printf("Initializing stepper %zu...\n", i + 1);
        stepper_init(steppers + i, stepper_pins[i]);
    }

    // Initialize all the servos
    for (size_t i = 0; i < NUM_SERVOS; i++) {
        printf("Initializing servo %zu...\n", i + 1);
        servo_init(servo_pins[i]);
    }

    // Start the stepper update loop on the second core
    multicore_launch_core1(core1_entry);

    // Wait for USB connection before starting main loop
    while (!stdio_usb_connected()) {
        sleep_ms(10);
    }

    printf("FORTE ready!\n");
    // Main loop for handling input
    while (true) {
        handle_input();
        fflush(stdout);
    }
}
