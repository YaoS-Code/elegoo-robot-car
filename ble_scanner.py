import asyncio
from bleak import BleakScanner

async def run():
    print("Scanning for Bluetooth LE devices... (Make sure car is on and USB is unplugged)")
    try:
        # Get raw scan data which includes RSSI
        devices = await BleakScanner.discover(timeout=5.0, return_adv=True)
        for address, (device, adv_data) in devices.items():
            print(f"- Name: {device.name}, Address: {device.address}, RSSI: {adv_data.rssi}")
    except Exception as e:
        print(f"Error scanning: {e}")
        
    print("\nScan complete.")

if __name__ == "__main__":
    asyncio.run(run())
