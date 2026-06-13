import os
import sqlite3
import threading
import time
import requests
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.background import BackgroundScheduler
from contextlib import asynccontextmanager

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))
DB_PATH = os.path.join(DATA_DIR, 'grid_monitor.db')

def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

# Background task to poll Dataset 162596 (regional load)
def poll_regional_load():
    print("Polling regional load (Dataset 162596)...")
    url = "https://data.gov.tw/dataset/162596"
    # In a real scenario, this would parse the CSV or JSON
    # For now, we mock insertion of real-time data
    try:
        conn = get_db()
        cursor = conn.cursor()
        import random
        regions = ['North', 'Central', 'South', 'East']
        records = [(r, random.uniform(1000, 5000)) for r in regions]
        cursor.executemany("INSERT INTO regional_load (region, load_mw) VALUES (?, ?)", records)
        conn.commit()
        conn.close()
        print("Updated regional load data.")
    except Exception as e:
        print(f"Failed to poll regional load: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Setup background scheduler
    scheduler = BackgroundScheduler()
    scheduler.add_job(poll_regional_load, 'interval', minutes=5)
    scheduler.start()
    yield
    scheduler.shutdown()

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/poles")
def get_poles(
    min_lng: float = Query(...),
    min_lat: float = Query(...),
    max_lng: float = Query(...),
    max_lat: float = Query(...)
):
    """
    BBox query for electric poles
    """
    conn = get_db()
    cursor = conn.cursor()
    # Simple SQLite bounding box query
    cursor.execute('''
        SELECT pole_id, city, lng, lat, status
        FROM electric_poles
        WHERE lng >= ? AND lng <= ? AND lat >= ? AND lat <= ?
        LIMIT 1000
    ''', (min_lng, max_lng, min_lat, max_lat))
    rows = cursor.fetchall()
    
    # Convert to GeoJSON FeatureCollection
    features = []
    for row in rows:
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [row['lng'], row['lat']]
            },
            "properties": {
                "id": row['pole_id'],
                "city": row['city'],
                "status": row['status']
            }
        })
        
    return {
        "type": "FeatureCollection",
        "features": features
    }

@app.get("/api/load")
def get_regional_load():
    """
    Get latest regional load data for BI dashboard
    """
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT region, load_mw, timestamp 
        FROM regional_load 
        WHERE timestamp >= datetime('now', '-5 minutes')
        ORDER BY timestamp DESC
    ''')
    rows = cursor.fetchall()
    if not rows:
        return [
            {"region": "North", "load_mw": 1150.5, "timestamp": "Mock Fallback"},
            {"region": "Central", "load_mw": 850.2, "timestamp": "Mock Fallback"},
            {"region": "South", "load_mw": 1120.3, "timestamp": "Mock Fallback"},
            {"region": "East", "load_mw": 15.4, "timestamp": "Mock Fallback"}
        ]
    return [dict(row) for row in rows]

@app.get("/api/workforce/age")
def get_workforce_age():
    """
    Get age distribution of Taipower's engineering staff from Dataset 162179
    """
    file_path = os.path.join(DATA_DIR, "gov_162179.csv")
    data = {"labels": [], "派用": [], "僱用": []}
    if not os.path.exists(file_path):
        return data
        
    import csv
    with open(file_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if '年齡區間' in row.get('類別', ''):
                label = row['類別'].replace('年齡區間_', '')
                data["labels"].append(label)
                data["派用"].append(int(row.get('派用', 0)))
                data["僱用"].append(int(row.get('僱用', 0)))
    
    data["labels"].reverse()
    data["派用"].reverse()
    data["僱用"].reverse()
    return data
