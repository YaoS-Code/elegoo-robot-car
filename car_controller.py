import serial
import time
import sys
import tty
import termios

# Adjust this port if necessary based on your Bluetooth connection
BLUETOOTH_PORT = '/dev/cu.Bluetooth-Incoming-Port'
BAUD_RATE = 9600

def get_char():
    """Reads a single character from standard input."""
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setraw(sys.stdin.fileno())
        ch = sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    return ch

def main():
    print(f"Connecting to {BLUETOOTH_PORT}...")
    try:
        ser = serial.Serial(BLUETOOTH_PORT, BAUD_RATE, timeout=1)
        # Wait a bit for Arduino to reset/initialize
        time.sleep(2)
        print("Connected successfully!")
    except serial.SerialException as e:
        print(f"Failed to connect: {e}")
        print("Make sure the car is paired and the port is correct.")
        return

    print("--- Controls ---")
    print("w: Forward")
    print("s: Backward")
    print("a: Turn Left")
    print("d: Turn Right")
    print("space: Stop")
    print("q: Quit")
    print("----------------")

    try:
        while True:
            char = get_char()

            if char == 'w':
                print("\rForward")
                ser.write(b'F')
            elif char == 's':
                print("\rBackward")
                ser.write(b'B')
            elif char == 'a':
                print("\rLeft")
                ser.write(b'L')
            elif char == 'd':
                print("\rRight")
                ser.write(b'R')
            elif char == ' ':
                print("\rStop")
                ser.write(b'S')
            elif char == 'q':
                print("\rQuitting...")
                ser.write(b'S')  # Stop before quitting
                break

    except KeyboardInterrupt:
        print("\rInterrupted, stopping car...")
        ser.write(b'S')
    finally:
        ser.close()
        print("\nDisconnected.")

if __name__ == "__main__":
    main()
