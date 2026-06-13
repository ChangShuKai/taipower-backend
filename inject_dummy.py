import sqlite3
import random
import os

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))
DB_PATH = os.path.join(DATA_DIR, 'grid_monitor.db')

def inject():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Insert 1000 random poles around Taipei (lng: 121.5 - 121.6, lat: 25.0 - 25.1)
    records = []
    for i in range(1000):
        lng = random.uniform(121.5, 121.6)
        lat = random.uniform(25.0, 25.1)
        records.append((f"POLE_{i}", "Taipei", lng, lat))
    
    cursor.executemany("INSERT INTO electric_poles (pole_id, city, lng, lat) VALUES (?, ?, ?, ?)", records)
    conn.commit()
    conn.close()
    print("Mock data injected successfully.")

if __name__ == '__main__':
    inject()
