import asyncio
import sys
import tty
import termios
import math
import threading
import matplotlib
matplotlib.use('Agg') # Use non-interactive backend for safety
import matplotlib.pyplot as plt
from bleak import BleakClient

HC08_ADDRESS = "6BF24F65-16C0-A3FD-C111-2E289509DD5A"
CHARACTERISTIC_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"

# State Variables
MODE = "MANUAL" 
map_data = [] 
current_car_heading = 0 
is_blocked = False
status_msg = "Awaiting data..."

# Thread-safe queue for keyboard input
input_char = None
keep_running = True

def keyboard_listener_thread():
    """Run keyboard listening in a dedicated background thread to prevent GUI blocking."""
    global input_char, keep_running
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setraw(sys.stdin.fileno())
        while keep_running:
            ch = sys.stdin.read(1)
            input_char = ch
            if ch == 'q':
                break
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

import os
import glob

def render_map_to_file():
    """Render the map data to a sequentially named PNG file."""
    global map_data, current_car_heading
    plt.figure(figsize=(6,6))
    plt.xlim(-200, 200)
    plt.ylim(-200, 200)
    plt.title(f"SLAM Radar Map - Heading: {current_car_heading}°")
    plt.xlabel("X (cm)")
    plt.ylabel("Y (cm)")
    plt.grid(True)
    
    # Draw car
    plt.plot(0, 0, 'r^', markersize=10) 
    
    # Draw map points
    if map_data:
        xs, ys = zip(*map_data)
        plt.plot(xs, ys, 'bo', markersize=4)
        
    # Find next available filename
    counter = 1
    while os.path.exists(f'radar_map_{counter}.png'):
        counter += 1
        
    filename = f'radar_map_{counter}.png'
    plt.savefig(filename)
    plt.close()
    return filename

import time
last_draw_time = 0

def draw_ui():
    global last_draw_time
    now = time.time()
    # Only redraw UI if 0.5 sec passed to prevent terminal flashing
    if now - last_draw_time > 0.5 or "Map saved" in status_msg or "STOP" in status_msg:
        sys.stdout.write(f"\r\033[K[ Mode: {MODE} | Status: {status_msg} ] (w/a/s/d/spc/x/q): ")
        sys.stdout.flush()
        last_draw_time = now

scan_response = None

def notification_handler(sender, data):
    global is_blocked, status_msg, scan_response
    try:
        message = data.decode('utf-8').strip()
        if "BLOCKED:" in message:
            dist = message.split(":")[1]
            is_blocked = True
            status_msg = f"🔥 STOP: {dist}cm!"
            draw_ui()
            
        elif message.startswith("D:"):
            # Ignore background telemetry in the UI to prevent any flashing
            pass
                    
        elif message.startswith("SCAN:"):
            parts = message.split(",")
            dist = int(parts[0].split(":")[1])
            angle = int(parts[1].split(":")[1])
            scan_response = (dist, angle)
    except:
        pass

async def do_sweep_scan(client):
    global status_msg, map_data
    
    status_msg = "Sweeping Front Sector..."
    draw_ui()
    
    angles_to_sweep = list(range(30, 160, 10))
    for ang in angles_to_sweep:
        global scan_response
        scan_response = None
        cmd = f"P{ang:03d}".encode('utf-8')
        await client.write_gatt_char(CHARACTERISTIC_UUID, cmd)
        
        timeout = 10
        while scan_response is None and timeout > 0:
            await asyncio.sleep(0.1)
            timeout -= 1
            
        if scan_response:
            dist, true_ang = scan_response
            if dist > 0 and dist < 400:
                absolute_angle = (true_ang - 90 + current_car_heading) % 360  # adjusted math
                rad = math.radians(absolute_angle)
                # Map standard polar (90 is straight ahead)
                # Since we want car facing UP (Y axis positive)
                x = dist * math.sin(rad)
                y = dist * math.cos(rad)
                map_data.append((x, y))

async def explore_map_mode(client):
    global current_car_heading, status_msg, MODE
    
    # How many seconds it takes for your car to turn EXACTLY 90 degrees
    # If it was turning less than 10 degrees in 0.3s, let's try 1.5s
    TURN_90_TIME_SEC = 1.05
    
    for step in range(4): # 4 sectors * 90 degrees = 360 map!
        status_msg = f"Scanning Sector {step+1}/4..."
        draw_ui()
        await do_sweep_scan(client)
        
        if step < 3: # Don't turn after the last scan
            status_msg = f"Turning Body Right ({step+1}/3)..."
            draw_ui()
            await client.write_gatt_char(CHARACTERISTIC_UUID, b'R')
            await asyncio.sleep(TURN_90_TIME_SEC) 
            await client.write_gatt_char(CHARACTERISTIC_UUID, b'S')
            
            # Assuming it turned 90 degrees
            current_car_heading = (current_car_heading + 90) % 360
            await asyncio.sleep(0.5) # stabilize before next scan
    
    # Return servo to center
    cmd = "P090".encode('utf-8')
    await client.write_gatt_char(CHARACTERISTIC_UUID, cmd)
    
    status_msg = "Mapping Complete! Saving image..."
    draw_ui()
    
    # Render and save the map silently
    loop = asyncio.get_running_loop()
    saved_filename = await loop.run_in_executor(None, render_map_to_file)
    
    status_msg = f"Saved: {saved_filename}"
    MODE = "MANUAL"
    draw_ui()

async def main():
    global MODE, status_msg, input_char, keep_running
    print(f"Connecting to HC-08 at {HC08_ADDRESS}...")
    
    # Start keyboard thread
    kb_thread = threading.Thread(target=keyboard_listener_thread, daemon=True)
    kb_thread.start()
    
    try:
        async with BleakClient(HC08_ADDRESS) as client:
            print("\nConnected! SLAM Mapper Online.")
            await client.start_notify(CHARACTERISTIC_UUID, notification_handler)
            
            await client.write_gatt_char(CHARACTERISTIC_UUID, b"P090")
            
            print("--- Ultimate Driving Modes ---")
            print("'w/a/s/d': Drive Manually")
            print("'x': Execute Stationary Map Scan (Saves to radar_map_N.png)")
            print("'q': Quit")
            print("------------------------------\n")
            
            draw_ui()

            while True:
                await asyncio.sleep(0.05)
                
                if input_char:
                    char = input_char
                    input_char = None # Consume it
                    
                    if char == 'x' and MODE == "MANUAL":
                        MODE = "MAP"
                        asyncio.create_task(explore_map_mode(client))
                    elif char == 'q':
                        await client.write_gatt_char(CHARACTERISTIC_UUID, b'S')
                        keep_running = False
                        break
                    elif MODE == "MANUAL":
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
        keep_running = False

if __name__ == "__main__":
    asyncio.run(main())
