import os
import glob
import csv
from pyproj import Transformer
import sqlite3

# Data directories
DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))
DB_PATH = os.path.join(DATA_DIR, 'grid_monitor.db')

# TWD97 (EPSG:3826) to WGS84 (EPSG:4326)
transformer = Transformer.from_crs("EPSG:3826", "EPSG:4326", always_xy=True)

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Create poles table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS electric_poles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pole_id TEXT,
            city TEXT,
            lng REAL,
            lat REAL
        )
    ''')
    # BBox index (pseudo GIST)
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_poles_lng_lat ON electric_poles(lng, lat)')
    
    # Create regional load table (for Dataset 162596)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS regional_load (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT,
            load_mw REAL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    return conn

def process_pole_data(conn):
    print("Processing Taipower pole data...")
    cursor = conn.cursor()
    # Find all downloaded pole csvs
    pole_files = glob.glob(os.path.join(DATA_DIR, "poles_*.csv"))
    
    total_inserted = 0
    for file in pole_files:
        print(f"Processing {file}...")
        with open(file, 'r', encoding='utf-8-sig', errors='ignore') as f:
            reader = csv.DictReader(f)
            # Find field names dynamically (X, Y or TWD97_X, etc)
            fields = reader.fieldnames
            if not fields: continue
            
            x_field = next((f for f in fields if 'X' in f.upper()), None)
            y_field = next((f for f in fields if 'Y' in f.upper()), None)
            id_field = next((f for f in fields if 'ID' in f.upper() or '編號' in f), None)
            
            if not x_field or not y_field:
                print(f"Skipping {file}, no coordinate columns found")
                continue
                
            city_name = os.path.basename(file).split('.')[0].replace('poles_', '')
            
            records = []
            for row in reader:
                try:
                    x = float(row[x_field])
                    y = float(row[y_field])
                    pole_id = row[id_field] if id_field else 'UNKNOWN'
                    
                    # Convert TWD97 to WGS84
                    # Assuming X is around 100k-300k and Y is 2M+
                    if x > 1000 and y > 1000:
                        lng, lat = transformer.transform(x, y)
                    else:
                        # Already WGS84?
                        lng, lat = x, y
                        
                    records.append((pole_id, city_name, lng, lat))
                except Exception as e:
                    pass
            
            # Insert bulk
            if records:
                cursor.executemany('''
                    INSERT INTO electric_poles (pole_id, city, lng, lat)
                    VALUES (?, ?, ?, ?)
                ''', records)
                conn.commit()
                total_inserted += len(records)
                
    print(f"Inserted {total_inserted} electric poles.")

def main():
    print("Starting data pipeline...")
    conn = init_db()
    
    # Process pole files
    process_pole_data(conn)
    
    conn.close()
    print("Data pipeline finished successfully.")

if __name__ == '__main__':
    main()
