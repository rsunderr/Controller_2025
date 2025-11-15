from inputs import get_gamepad, devices
import numpy as np
import inputs, math, threading, socket, time, logging

"""
    Created by Ryan Sundermeyer 11/14/25
    Github: @rsunderr
    Discord: @.kech

"""

MAX: int = 255 # maximum for controller values

# logger setup
LEVEL = logging.INFO
logger = logging.getLogger(__name__)
logger.setLevel(LEVEL)

# create console handler if it does not exist
if not logger.handlers:
    console_handler = logging.StreamHandler()
    console_handler.setLevel(LEVEL)

    # create formatter
    formatter = logging.Formatter('%(name)s -%(levelname)s -%(message)s')
    console_handler.setFormatter(formatter)

    # add handler to logger
    logger.addHandler(console_handler)

class Controller(object):
    """
    Controller class for controlling scion motors using logitech device
    """
    logger.info(inputs.devices.all_devices) # print connected devices on startup
    
    #ip configuration, matches sub
    PORT = 6969
    ADDRESS = "192.168.194.5"
    
    #set ~10 for in air, ~30 in water---------------------------------------------------------------
    REASONABLE_MOTOR_MAX = 10
    #-------------------------------------------------------------------------------------------------

    def __init__(self):
        """
        Controller constructor - initializes motor array and attributes
        """
        # motor array
        self.motors = [
            #   fwd     yaw     up      roll
               [0,      0,      1,      1],  # motor 0 (top front left)
               [1,      -1,     0,      0],  # motor 1 (bot front left)
               [0,      0,      1,      1],  # motor 2 (top back  left)
               [1,      -1,     0,      0],  # motor 3 (bot back  left)
               [0,      0,      1,      -1], # motor 4 (top back  right)
               [1,      1,      0,      0],  # motor 5 (bot back  right)
               [0,      0,      1,      -1], # motor 6 (top front right)
               [1,      1,      0,      0],  # motor 7 (bot front right)
        ]

        # movement control values
        self.fwd:   float = 0
        self.yaw:   float = 0
        self.up:    float = 0
        self.roll:  float = 0
        self.input_list = []

        self.DEADZONE = 0.05

        # set up separate thread for reading controller inputs
        self._monitor_thread = threading.Thread(target=self._monitor_controller, args=()) # run _monitor_controller()
        self._monitor_thread.daemon = True
        self._monitor_thread.start() # start thread

    def connect_to_socket(self) -> None:
        """
        Connects to socket
        """
        try:
            self.s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.s.connect((self.ADDRESS, self.PORT))
        except:
            logger.critical("Error - unable to connect to socket")
    
    def send_command(self, command: str) -> None:
        """
        Sends CAN command
        """
        self.s.send(command.encode())

    def twosComplement(self, value: float) -> float:
        """
        Converts to 2's complement
        """
        if (value < 0):
            value = 255 - abs(value)
        return value

    def read(self) -> str:
        """
        Read inputs and send command
        """
        # read input list (these are updated live by separate thread)
        self.input_list = [self.fwd, self.yaw, self.up, self.roll]
        thrust_list = [] # list for motor thrust
        for motor in self.motors:
            thrust_list.append(int(Controller.REASONABLE_MOTOR_MAX * np.dot(motor, self.input_list))) # bp filters motor values from input_list

        # generate CAN command
        command = ""
        for motor_value in thrust_list:
            motor_value = self.twosComplement(int(motor_value))
            command += '{:02X}'.format(motor_value)
        time.sleep(.001) # wait short delay
        self.send_command(command)
        logger.debug(command)
        return command # send command to socket

    def _monitor_controller(self) -> None:
        """
        Monitor controller inputs and update attributes
        Notes: 
            - joysticks have range 0-255, so positive is >= 127, negative is < 127
            - all movement attributes (fwd, up, etc.) should be in range [-1, 1]
        """
        while True:
            events = get_gamepad()
            for event in events:
                if event.code != "SYN_REPORT": logger.info(f"{event.code} {event.state}") # print inputs
                # LJOY ---------------------------------------------------------------------------------------------------------
                if event.code == 'ABS_Y': # LJOY up/down (forward/backward)
                    f = round(2 * (MAX/2 - event.state) / MAX, 2)
                    if abs(f) >= self.DEADZONE:
                        self.fwd = f
                        logger.info(f"fwd = {self.fwd}")
                    else:
                        self.fwd = 0
                elif event.code == 'ABS_X': # LJOY left/right (yaw left/right)
                    y = round(2 * (MAX/2 - event.state) / MAX, 2)
                    if abs(y) >= self.DEADZONE: 
                        self.yaw = y
                        logger.info(f"yaw = {self.yaw}")
                    else:
                        self.yaw = 0
                # RJOY --------------------------------------------------------------------------------------------------------------
                elif event.code == 'ABS_Z': # RJOY left/right (unused)
                    pass
                elif event.code == 'ABS_RZ': # RJOY up/down (up/down)
                    u = round(2 * (MAX/2 - event.state) / MAX, 2)
                    if abs(u) >= self.DEADZONE:
                        self.up = u
                        logger.info(f"up = {self.up}")
                    else:
                        self.up = 0
                # TRIGGERS -----------------------------------------------------------------------------------------------------------
                elif event.code == "BTN_BASE2": # right trig (forwards)
                    self.fwd = event.state
                    logger.info(f"fwd = {self.fwd}")
                elif event.code == "BTN_BASE": # left trig (backwards)
                    self.fwd = -1 * event.state
                    logger.info(f"fwd = {self.fwd}")
                # BUMPERS ------------------------------------------------------------------------------------------------------------
                elif event.code == "BTN_TOP2": # left bumper (roll CW)
                    self.roll = event.state
                    logger.info(f"roll = {self.roll}")
                elif event.code == "BTN_PINKIE": # right bumper (roll CCW)
                    self.roll = -1 * event.state
                    logger.info(f"roll = {self.roll}")




if __name__ == '__main__':
    # create instance of controller if file ran directly
    joy = Controller()
    joy.connect_to_socket()

    while True: joy.read()
