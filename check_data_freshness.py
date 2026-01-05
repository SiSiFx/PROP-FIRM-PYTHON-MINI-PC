import os
import pandas as pd
import glob
from datetime import datetime

data_dir = 'data'
csv_files = glob.glob(os.path.join(data_dir, '*.csv'))

print(f"Scanning {len(csv_files)} files in {data_dir}...\n")

for f in csv_files:
    try:
        # Read first and last few rows to catch dates
        # Using chunks to avoid loading huge files
        df_start = pd.read_csv(f, nrows=5)
        
        # Read last 5 lines efficiently? 
        # For simplicity with smallish files, just read headers then seek maybe?
        # Or just read the whole thing for these <2MB files is fine.
        if os.path.getsize(f) > 10 * 1024 * 1024:
            print(f"Skipping large file {f} (>10MB)")
            continue
            
        df = pd.read_csv(f)
        
        if 'time' not in df.columns:
            print(f"❌ {os.path.basename(f)}: No 'time' column")
            continue
            
        # Try converting time
        try:
            # Check if likely unix timestamp (e.g. > 1000000000)
            first_time = df['time'].iloc[0]
            if isinstance(first_time, (int, float)) and first_time > 1000000000:
                df['dt'] = pd.to_datetime(df['time'], unit='s')
            else:
                df['dt'] = pd.to_datetime(df['time'])
        except Exception as e:
            print(f"❌ {os.path.basename(f)}: Date parse error - {e}")
            continue
            
        start_date = df['dt'].min()
        end_date = df['dt'].max()
        count = len(df)
        
        status = "✅" if end_date.year >= 2025 and end_date.month == 12 else ""
        if end_date.day == 23: status = "🔥 FRESH!"
        
        print(f"{status} {os.path.basename(f):<30} | {count:>6} rows | {start_date} -> {end_date}")
        
    except Exception as e:
        print(f"❌ {os.path.basename(f)}: Error - {e}")
