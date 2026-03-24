import asyncio
import sys
import argparse
import math
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from bleak import BleakClient

HC08_ADDRESS = "6BF24F65-16C0-A3FD-C111-2E289509DD5A"
CHARACTERISTIC_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"

# State for scanning
map_data = [] 
current_car_heading = 0 
scan_response = None

def render_map_to_file():
    global map_data, current_car_heading
    plt.figure(figsize=(6,6))
    plt.xlim(-200, 200)
    plt.ylim(-200, 200)
    plt.title(f"SLAM Radar Map - Heading: {current_car_heading}°")
    plt.xlabel("X (cm)")
    plt.ylabel("Y (cm)")
    plt.grid(True)
    
    plt.plot(0, 0, 'r^', markersize=10) 
    
    if map_data:
        xs, ys = zip(*map_data)
        plt.plot(xs, ys, 'bo', markersize=4)
        
    counter = 1
    # Save absolute path to where the script is
    base_dir = os.path.dirname(os.path.abspath(__file__))
    while os.path.exists(os.path.join(base_dir, f'radar_map_{counter}.png')):
        counter += 1
        
    filename = os.path.join(base_dir, f'radar_map_{counter}.png')
    plt.savefig(filename)
    plt.close()
    return filename

def notification_handler(sender, data):
    global scan_response
    try:
        message = data.decode('utf-8').strip()
        if message.startswith("SCAN:"):
            parts = message.split(",")
            dist = int(parts[0].split(":")[1])
            angle = int(parts[1].split(":")[1])
            scan_response = (dist, angle)
    except:
        pass

async def do_sweep_scan(client):
    global map_data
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
                absolute_angle = (true_ang - 90 + current_car_heading) % 360 
                rad = math.radians(absolute_angle)
                x = dist * math.sin(rad)
                y = dist * math.cos(rad)
                map_data.append((x, y))

async def execute_command(args):
    try:
        async with BleakClient(HC08_ADDRESS, timeout=5.0) as client:
            
            if args.action == "scan":
                await client.start_notify(CHARACTERISTIC_UUID, notification_handler)
                await client.write_gatt_char(CHARACTERISTIC_UUID, b"P090")
                
                global current_car_heading
                TURN_90_TIME_SEC = 1.05 
                
                for step in range(4):
                    await do_sweep_scan(client)
                    if step < 3: 
                        await client.write_gatt_char(CHARACTERISTIC_UUID, b'R')
                        await asyncio.sleep(TURN_90_TIME_SEC) 
                        await client.write_gatt_char(CHARACTERISTIC_UUID, b'S')
                        current_car_heading = (current_car_heading + 90) % 360
                        await asyncio.sleep(0.5)
                
                await client.write_gatt_char(CHARACTERISTIC_UUID, b"P090")
                
                loop = asyncio.get_running_loop()
                saved_filename = await loop.run_in_executor(None, render_map_to_file)
                await client.stop_notify(CHARACTERISTIC_UUID)
                print(f"SUCCESS: MAP_SAVED {saved_filename}")
                return

            # Basic Movement Commands
            cmd_map = {
                "forward": b'F',
                "backward": b'B',
                "left": b'L',
                "right": b'R'
            }
            
            if args.action in cmd_map:
                duration = args.duration
                if duration <= 0:
                    print("ERROR: Duration must be > 0")
                    return
                
                await client.write_gatt_char(CHARACTERISTIC_UUID, cmd_map[args.action])
                await asyncio.sleep(duration)
                await client.write_gatt_char(CHARACTERISTIC_UUID, b'S')
                print(f"SUCCESS: MOVED {args.action} for {duration}s")
            
    except Exception as e:
        print(f"ERROR: CONNECTION_FAILED {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Elegoo Smart Car CLI for OpenClaw Agent")
    parser.add_argument("action", choices=["forward", "backward", "left", "right", "scan"], help="Action to perform")
    parser.add_argument("--duration", type=float, default=1.0, help="Duration in seconds (for movement cmds)")
    args = parser.parse_args()
    
    asyncio.run(execute_command(args))
