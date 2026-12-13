import asyncio
import sqlite3  # 追加
import os
import numpy as np
from datetime import datetime
from bleak import BleakScanner

# --- 設定エリア ---
# 公開用にMACアドレスを伏せています。自分の温湿度計のMACアドレスに書き換えてください。
DEVICES = {
    "XX:XX:XX:XX:XX:XX": {"name": "Indoor", "type": "meter"},
    "YY:YY:YY:YY:YY:YY": {"name": "Outdoor", "type": "outdoor"}
}

DB_FILE = "cultivation_log.db"  # 追加

LOG_INTERVAL = 300  # 5分

# データを蓄積するためのバッファ（リストで保持）
# data_buffer = {mac: {"temp": [], "hum": []} for mac in DEVICES}

from collections import defaultdict
data_buffer = {mac: defaultdict(list) for mac in DEVICES}

def decode_meter(data):
    is_positive = data[4] & 0x80
    temp = (data[4] & 0x7F) + (data[3] & 0x0F) / 10.0
    hum = data[5] & 0x7F
    return round(temp if is_positive else -temp, 1), hum

def decode_outdoor(data):
    is_positive = data[9] & 0x80
    temp = (data[9] & 0x7F) + (data[8] & 0x0F) / 10.0
    hum = data[10] & 0x7F
    return round(temp if is_positive else -temp, 1), hum

def calculate_average(values):
    """リストの平均値を計算。空の場合は None を返す"""
    if not values:
        return None
    return round(float(np.mean(values)), 1)

def init_db():
    """データベースの初期化とWALモードの設定"""
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sensor_logs (
                timestamp DATETIME,
                device_name TEXT,
                sensor_type TEXT,
                value REAL
            )
        """)
        # 検索性能向上のためのインデックス
        conn.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON sensor_logs(timestamp)")

async def main():

    init_db()# ここでテーブルを作成・確認する
    print(f"{datetime.now()}:ログ記録を開始しました（SQLite保存モード）")

    def callback(device, ad):
        mac = device.address.upper()
        if mac in DEVICES:
            info = DEVICES[mac]
            temp, hum = None, None

            if info["type"] == "meter":
                uuid = "0000fd3d-0000-1000-8000-00805f9b34fb"
                if uuid in ad.service_data:
                    temp, hum = decode_meter(ad.service_data[uuid])

            elif info["type"] == "outdoor":
                if 2409 in ad.manufacturer_data:
                    temp, hum = decode_outdoor(ad.manufacturer_data[2409])

            if temp is not None:
                # バッファにデータを追加
                data_buffer[mac]["temp"].append(temp)
                data_buffer[mac]["hum"].append(hum)

    async with BleakScanner(callback):
        while True:
            # 次の定時までの待ち時間を計算
            now_ts = datetime.now().timestamp()
            wait_time = LOG_INTERVAL - (now_ts % LOG_INTERVAL)
            await asyncio.sleep(wait_time)

            now_dt = datetime.now()
            now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")

            records = []
            display_info = []

            for mac, info in DEVICES.items():
                avg_t = calculate_average(data_buffer[mac]["temp"])
                avg_h = calculate_average(data_buffer[mac]["hum"])

                name = info["name"]
                if avg_t is not None:
                    records.append((now_str, name, "temp", avg_t))
                if avg_h is not None:
                    records.append((now_str, name, "hum", avg_h))

                display_info.append(f"{name}({avg_t}C/{avg_h}%)")

                data_buffer[mac]["temp"].clear()
                data_buffer[mac]["hum"].clear()

            # データベースへの一括挿入（トランザクション処理）
            if records:
                try:
                    with sqlite3.connect(DB_FILE) as conn:
                        conn.executemany(
                            "INSERT INTO sensor_logs (timestamp, device_name, sensor_type, value) VALUES (?, ?, ?, ?)",
                            records
                        )
                except sqlite3.Error as e:
                    print(f"Database error: {e}")

            print(f"Logged to DB at {now_str}: {' '.join(display_info)}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n記録を停止しました。")
