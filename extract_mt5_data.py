"""
Extract historical M15 data from your MT5 account
This will give you the EXACT data your bot sees
"""
import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
import sys

# Initialize MT5
if not mt5.initialize():
    print("Failed to initialize MT5")
    sys.exit(1)

# Configuration
SYMBOL = "USTEC.QTR"
TIMEFRAME = mt5.TIMEFRAME_M15
DAYS_BACK = 180  # 6 months

# Calculate date range
end_date = datetime.now()
start_date = end_date - timedelta(days=DAYS_BACK)

print(f"Extracting {SYMBOL} M15 data from MT5...")
print(f"Period: {start_date.date()} to {end_date.date()}")

# Get data
bars = mt5.copy_rates_range(SYMBOL, TIMEFRAME, start_date, end_date)

if bars is None:
    print(f"Error: Failed to get data. Error code: {mt5.last_error()}")
    mt5.shutdown()
    sys.exit(1)

# Convert to DataFrame
df = pd.DataFrame(bars)
df['time'] = pd.to_datetime(df['time'], unit='s')

print(f"\n✅ Downloaded {len(df)} candles")
print(f"From: {df['time'].min()}")
print(f"To: {df['time'].max()}")

# Create data directory if it doesn't exist
import os
os.makedirs("data", exist_ok=True)

# Save to CSV
filename = f"data/QT_USTEC_M15_{datetime.now().strftime('%Y%m%d')}.csv"

# Convert time back to epoch for compatibility with backtest engine
df['time'] = df['time'].astype(int) // 10**9  # Convert to unix timestamp

# Save
df[['time', 'open', 'high', 'low', 'close']].to_csv(filename, index=False)

print(f"\n💾 Saved to: {filename}")
print(f"\n🎯 Now run backtest on THIS file to match live trading exactly!")

mt5.shutdown()
