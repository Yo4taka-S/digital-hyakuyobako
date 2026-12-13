from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import sqlite3
from datetime import datetime, timedelta, timezone

app = FastAPI()

DB_FILE = "cultivation_log.db"  # logger.py と同じパスにすること


# -------------------------------------------------------
# /api/sensor
#   ?device=Indoor&sensor_type=temp&days=7
#   sensor_type は temp / hum / co2 / light / wtemp / gtemp など
#   DBのsensor_typeカラムの値をそのまま渡せばOK
# -------------------------------------------------------
INTERVAL_MIN = 5  # logger.py の LOG_INTERVAL と合わせること

@app.get("/api/sensor")
def api_sensor(device: str = "Indoor", sensor_type: str = "temp", days: int = 7):
    now   = datetime.now()
    since = now - timedelta(days=days)

    # --- DB から実データを取得 ---
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT timestamp, value FROM sensor_logs "
            "WHERE device_name=? AND sensor_type=? AND timestamp>=? ORDER BY timestamp ASC",
            (device, sensor_type, since.strftime("%Y-%m-%d %H:%M:%S")),
        ).fetchall()

    # 実データを {丸めたtimestamp: value} の辞書に変換
    db_map = {}
    for r in rows:
        db_map[r["timestamp"][:16]] = r["value"]  # "YYYY-MM-DD HH:MM" で照合

    # --- 5分刻みの固定タイムスタンプ列を生成 ---
    # since を 5分単位に切り上げて開始点を決める
    start_min  = since.minute - (since.minute % INTERVAL_MIN) + INTERVAL_MIN
    slot_start = since.replace(minute=0, second=0, microsecond=0) + timedelta(minutes=start_min)

    labels, values = [], []
    slot = slot_start
    while slot <= now:
        label = slot.strftime("%Y-%m-%d %H:%M")
        labels.append(label + ":00")          # フロントへは秒付きで返す
        values.append(db_map.get(label))      # 欠損スロットは None
        slot += timedelta(minutes=INTERVAL_MIN)

    return {"labels": labels, "values": values}


# -------------------------------------------------------
# /api/daily-stats
#   ?device=Indoor&sensor_type=temp&days=7
#   sensor_type を受け取れるように汎用化
# -------------------------------------------------------
@app.get("/api/daily-stats")
def api_daily_stats(device: str = "Indoor", sensor_type: str = "temp", days: int = 7):
    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT
                DATE(timestamp)      AS day,
                MAX(value)           AS max_val,
                MIN(value)           AS min_val,
                ROUND(AVG(value), 1) AS avg_val
            FROM sensor_logs
            WHERE device_name = ?
              AND sensor_type  = ?
              AND timestamp   >= ?
            GROUP BY DATE(timestamp)
            ORDER BY day ASC
            """,
            (device, sensor_type, since),
        ).fetchall()
    return {
        "labels":  [r["day"]     for r in rows],
        "max_val": [r["max_val"] for r in rows],
        "min_val": [r["min_val"] for r in rows],
        "avg_val": [r["avg_val"] for r in rows],
    }


# -------------------------------------------------------
# / → index.html を返す
# -------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
def index():
    with open("templates/index.html", "r", encoding="utf-8") as f:
        return f.read()
