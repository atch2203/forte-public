import mujoco
import mujoco.viewer
import sys
import os
import time

class ControlRobot:
    """
    Abstracts MuJoCo control signals.
    Allows setting actuator values by name.
    """
    def __init__(self, model, data):
        self.model = model
        self.data = data
        self.actuator_map = {}
        
        # Cache actuator names to IDs for fast lookup
        for i in range(model.nu):
            name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_ACTUATOR, i)
            # If unnamed, default to index-based name, though usually they are named in XML
            key = name if name else f"actuator_{i}"
            self.actuator_map[key] = i
            
        print(f"Initialized ControlRobot with {model.nu} actuators: {list(self.actuator_map.keys())}")

    def set_command(self, actuator_name: str, value: float):
        """Sets the control input for a specific actuator."""
        if actuator_name in self.actuator_map:
            idx = self.actuator_map[actuator_name]
            self.data.ctrl[idx] = value
        else:
            print(f"Warning: Actuator '{actuator_name}' not found.")

    def set_all_commands(self, values: list):
        """Sets all control inputs by index."""
        if len(values) != self.model.nu:
            print(f"Error: Expected {self.model.nu} control values, got {len(values)}")
            return
        self.data.ctrl[:] = values

    def reset(self):
        """Resets all control signals to zero."""
        self.data.ctrl[:] = 0

def main():
    """
    Loads a MuJoCo XML model and opens it in a passive viewer loop.
    """
    
    # Check for scene.xml (Environment file)
    scene_filename = "scene.xml"
    has_scene = os.path.exists(scene_filename)

    model = None
    print(f"Loading '{scene_filename}'...")
    try:
        model = mujoco.MjModel.from_xml_path(scene_filename)
    except ValueError as e:
        print(f"Error loading '{scene_filename}': {e}")
        sys.exit(1)


    # Create the data structure
    data = mujoco.MjData(model)
    
    # Initialize the controller
    controller = ControlRobot(model, data)

    # Launch passive viewer to allow custom control loop
    print("Launching viewer... (Press ESC to quit)")
    with mujoco.viewer.launch_passive(model, data) as viewer:
        start_time = time.time()
        
        while viewer.is_running():
            step_start = time.time()

            # --- CONTROL LOGIC HERE ---
            # Example: Send a sine wave signal to the first actuator if it exists
            #if model.nu > 0:
            #    controller.set_all_commands([step_start % 1] * model.nu)
            # --------------------------

            # Step the physics
            mujoco.mj_step(model, data)

            # Sync the viewer with the physics state
            viewer.sync()

            # Time keeping to match simulation timestep (rudimentary)
            time_until_next_step = model.opt.timestep - (time.time() - step_start)
            if time_until_next_step > 0:
                time.sleep(time_until_next_step)

if __name__ == "__main__":
    main()
