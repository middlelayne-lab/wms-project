from fastapi import FastAPI
from pydantic import BaseModel
import sqlite3, time

app = FastAPI()
DB = "wms.db"

# --- database setup ---
def init_db():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS items(
        unit_barcode TEXT PRIMARY KEY,
        expected_location TEXT
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS scans(
        id INTEGER PRIMARY KEY,
        ts TEXT, unit_barcode TEXT, detected_location TEXT, status TEXT
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS exceptions(
        id INTEGER PRIMARY KEY,
        ts TEXT, unit_barcode TEXT, expected_location TEXT,
        reported_by TEXT, reason TEXT, resolved INT DEFAULT 0
    )""")
    con.commit(); con.close()

init_db()

class Scan(BaseModel):
    unit_barcode: str
    location: str
    reported_by: str = "scanner"

@app.post("/scan")
def scan_item(scan: Scan):
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("SELECT expected_location FROM items WHERE unit_barcode=?", (scan.unit_barcode,))
    row = cur.fetchone()
    ts = time.strftime("%Y-%m-%d %H:%M:%S")

    if row is None:
        status = "UNKNOWN_UNIT"
    else:
        expected = row[0]
        if expected == scan.location:
            status = "OK"
        else:
            status = "WRONG_LOCATION"
            cur.execute("INSERT INTO exceptions(ts, unit_barcode, expected_location, reported_by, reason) VALUES(?,?,?,?,?)",
                        (ts, scan.unit_barcode, expected, scan.reported_by, "NOT_IN_LOCATION"))

    cur.execute("INSERT INTO scans(ts, unit_barcode, detected_location, status) VALUES(?,?,?,?)",
                (ts, scan.unit_barcode, scan.location, status))
    con.commit(); con.close()
    return {"status": status}

@app.get("/alerts")
def get_alerts():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("SELECT id, ts, unit_barcode, expected_location, reported_by, reason FROM exceptions WHERE resolved=0")
    rows = cur.fetchall()
    con.close()
    return [{"id":r[0],"ts":r[1],"unit":r[2],"expected":r[3],"reported_by":r[4],"reason":r[5]} for r in rows]

@app.post("/alerts/resolve/{alert_id}")
def resolve_alert(alert_id: int):
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("UPDATE exceptions SET resolved=1 WHERE id=?", (alert_id,))
    con.commit(); con.close()
    return {"status":"resolved"}
