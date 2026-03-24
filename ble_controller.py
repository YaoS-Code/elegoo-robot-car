import asyncio
import sys
import tty
import termios
from bleak import BleakClient

HC08_ADDRESS = "6BF24F65-16C0-A3FD-C111-2E289509DD5A"
CHARACTERISTIC_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"

# State Variables
autopilot_mode = False
radar_data = {}  # angle: distance mappings
is_blocked = False

# Quick UI status string
status_msg = "Awaiting data..."

def get_char():
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setraw(sys.stdin.fileno())
        ch = sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    return ch

def draw_ui():
    """Redraws the single-line terminal UI based on current state."""
    mode_str = "AUTO" if autopilot_mode else "MANUAL"
    sys.stdout.write(f"\r\033[K[ Mode: {mode_str} | Status: {status_msg} ] (w/a/s/d/spc/m/q): ")
    sys.stdout.flush()

def notification_handler(sender, data):
    global is_blocked, radar_data, status_msg
    try:
        message = data.decode('utf-8').strip()
        if "BLOCKED:" in message:
            dist = message.split(":")[1]
            is_blocked = True
            status_msg = f"🔥 SAFETY STOP at {dist}cm!"
            draw_ui()
            
        elif message.startswith("D:"):
            # Format: D:45,A:90
            parts = message.split(",")
            if len(parts) == 2:
                dist = int(parts[0].split(":")[1])
                angle = int(parts[1].split(":")[1])
                
                # Update our mental map
                radar_data[angle] = dist
                is_blocked = False
                
                if not autopilot_mode:
                    # Just show the radar sweep in manual mode
                    status_msg = f"Sweep: {dist}cm @ {angle}°"
                    draw_ui()
    except:
        pass

async def ai_thinking_loop(client):
    """The brain of the car when in Autopilot Mode."""
    global status_msg
    
    while True:
        await asyncio.sleep(0.4) # Think twice a second
        
        if autopilot_mode and not is_blocked:
            # Analyze radar map
            if len(radar_data) == 0:
                continue
                
            # Define sectors
            front_angles = [a for a in radar_data.keys() if 75 <= a <= 105]
            left_angles = [a for a in radar_data.keys() if a < 75]
            right_angles = [a for a in radar_data.keys() if a > 105]
            
            # Helper to get average or min distance in a sector
            def get_avg_dist(angles):
                if not angles: return 999
                return sum([radar_data[a] for a in angles]) / len(angles)
            
            front_dist = get_avg_dist(front_angles)
            left_dist = get_avg_dist(left_angles)
            right_dist = get_avg_dist(right_angles)
            
            # AI Decision Logic
            if front_dist < 25:
                # Path Blocked! Decide which way to turn
                if left_dist > right_dist:
                    status_msg = f"Blocked ({int(front_dist)}cm). Turning LEFT "
                    draw_ui()
                    await client.write_gatt_char(CHARACTERISTIC_UUID, b'L')
                    await asyncio.sleep(0.3) # Turn for 0.3s
                    await client.write_gatt_char(CHARACTERISTIC_UUID, b'S')
                else:
                    status_msg = f"Blocked ({int(front_dist)}cm). Turning RIGHT"
                    draw_ui()
                    await client.write_gatt_char(CHARACTERISTIC_UUID, b'R')
                    await asyncio.sleep(0.3)
                    await client.write_gatt_char(CHARACTERISTIC_UUID, b'S')
                
                # Clear map to rescan after turning
                radar_data.clear()
            else:
                # Road is clear
                status_msg = f"Clear ({int(front_dist)}cm). Moving FWD  "
                draw_ui()
                await client.write_gatt_char(CHARACTERISTIC_UUID, b'F')
                

async def main():
    global autopilot_mode, status_msg
    print(f"Connecting to HC-08 at {HC08_ADDRESS}...")
    
    try:
        async with BleakClient(HC08_ADDRESS) as client:
            print("\nConnected! Dual-Mode Architecture Online.")
            await client.start_notify(CHARACTERISTIC_UUID, notification_handler)
            
            print("--- Dual-Mode Driving ---")
            print("'w/a/s/d': Drive Manually")
            print("'space': Stop")
            print("'m': Toggle Auto-Pilot Mode")
            print("'q': Quit")
            print("-------------------------\n")
            
            draw_ui()
            
            # Start the AI brain loop in the background
            asyncio.create_task(ai_thinking_loop(client))

            while True:
                loop = asyncio.get_running_loop()
                char = await loop.run_in_executor(None, get_char)

                # Ignore manual drive commands if AI is driving
                if char == 'm':
                    autopilot_mode = not autopilot_mode
                    if not autopilot_mode:
                        await client.write_gatt_char(CHARACTERISTIC_UUID, b'S') # Stop when switching to manual
                        status_msg = "Switched to Manual"
                    else:
                        status_msg = "AI Took Control"
                        radar_data.clear() # Reset map
                    draw_ui()
                elif char == 'q':
                    autopilot_mode = False
                    await client.write_gatt_char(CHARACTERISTIC_UUID, b'S')
                    break
                elif not autopilot_mode:
                    # Manual driving only works if Autopilot is OFF
                    if char == 'w' and not is_blocked:
                        await client.write_gatt_char(CHARACTERISTIC_UUID, b'F')
                    elif char == 's':
                        await client.write_gatt_char(CHARACTERISTIC_UUID, b'B')
                    elif char == 'a':
                        await client.write_gatt_char(CHARACTERISTIC_UUID, b'L')
                    elif char == 'd':
                        await client.write_gatt_char(CHARACTERISTIC_UUID, b'R')
                    elif char == ' ':
                        await client.write_gatt_char(CHARACTERISTIC_UUID, b'S')

            await client.stop_notify(CHARACTERISTIC_UUID)
            print("\nDisconnected.")

    except Exception as e:
        print(f"\nConnection Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
