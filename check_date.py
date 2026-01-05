from datetime import datetime

# Last timestamp from the new file
last_ts = 1766512800

# Convert
dt = datetime.fromtimestamp(last_ts)
print(f"Last candle date: {dt}")
print(f"Date: {dt.strftime('%Y-%m-%d %H:%M')}")
print(f"Is it 23/12/2025? {dt.day == 23 and dt.month == 12 and dt.year == 2025}")

# Also check first timestamp
first_ts = 1752114600  # From the old file
dt_first = datetime.fromtimestamp(first_ts)
print(f"\nFirst candle: {dt_first.strftime('%Y-%m-%d %H:%M')}")

# Count days
days = (dt - dt_first).days
print(f"Total days covered: {days}")
