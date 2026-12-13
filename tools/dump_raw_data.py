import asyncio
from bleak import BleakScanner

# アプリで確認したMACアドレス
TARGET_MAC = "XX:XX:XX:XX:XX:XX"

async def main():
    print(f"デバイス {TARGET_MAC} の受信データを解析せず全て表示します。")
    print("データが表示されるまでお待ちください（最大60秒）...")
    
    def callback(device, advertisement_data):
        if device.address.upper() == TARGET_MAC.upper():
            print(f"\n--- パケット受信! (RSSI: {advertisement_data.rssi} dBm) ---")
            print(f"1. Service Data: {advertisement_data.service_data}")
            print(f"2. Manufacturer Data: {advertisement_data.manufacturer_data}")
            print(f"3. Local Name: {advertisement_data.local_name}")
            print(f"4. Service UUIDs: {advertisement_data.service_uuids}")

    async with BleakScanner(callback):
        # 60秒間、スキャンを継続
        await asyncio.sleep(60.0)

if __name__ == "__main__":
    asyncio.run(main())
