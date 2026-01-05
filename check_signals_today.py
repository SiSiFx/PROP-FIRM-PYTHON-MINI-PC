"""
Check if the strategy had any signals on 23/12/2025
"""
import pandas as pd
import numpy as np
from datetime import datetime

# Load fresh data
df = pd.read_csv('data/VANTAGE_NAS100, 15_90271.csv')
df['time'] = pd.to_datetime(df['time'], unit='s')
df = df.set_index('time')

# Filter for 23/12/2025 only
today = df[df.index.date == pd.Timestamp('2025-12-23').date()].copy()

print(f"📅 Date: 2025-12-23")
print(f"Candles today: {len(today)}")
print(f"Time range: {today.index.min().strftime('%H:%M')} - {today.index.max().strftime('%H:%M')}")
print()

# Calculate indicators with REAL M15 optimized parameters
h, l, c = today['high'], today['low'], today['close']
tr = pd.concat([abs(h - l), abs(h - c.shift()), abs(l - c.shift())], axis=1).max(axis=1)
atr = tr.rolling(14).mean()
atr_slow = tr.rolling(100).mean()

# Use parameters from live_trader.py
params = {
    'regime_threshold': 1.1,
    'donchian': 15,
    'impulse_lookback': 10,
    'impulse_mult': 1.25,
    'stop_atr': 1.5,
    'reward_ratio': 3.0
}

# Regime filter
regime = (atr / atr_slow) > params['regime_threshold']

# Donchian
hh = h.shift(1).rolling(params['donchian']).max()
ll = l.shift(1).rolling(params['donchian']).min()

# Impulse
atr_avg = atr.rolling(params['impulse_lookback']).mean()
candle_range = h - l
impulse = candle_range > (params['impulse_mult'] * atr_avg)

# Signals
long_signals = regime & (c > hh) & impulse
short_signals = regime & (c < ll) & impulse

# Find signals
longs = today[long_signals]
shorts = today[short_signals]

print(f"🔍 TRADING SIGNALS ON 23/12/2025:")
print(f"{'='*50}")
print(f"Long signals:  {len(longs)}")
print(f"Short signals: {len(shorts)}")
print(f"Total signals: {len(longs) + len(shorts)}\n")

if len(longs) > 0:
    print("📈 LONG SIGNALS:")
    for idx, row in longs.iterrows():
        print(f"  {idx.strftime('%H:%M')} - Close: {row['close']:.2f}")
    print()

if len(shorts) > 0:
    print("📉 SHORT SIGNALS:")
    for idx, row in shorts.iterrows():
        print(f"  {idx.strftime('%H:%M')} - Close: {row['close']:.2f}")
    print()

# Also show current price
if len(today) > 0:
    last_candle = today.iloc[-1]
    print(f"💹 LAST CANDLE (19:00):")
    print(f"  Close: {last_candle['close']:.2f}")
    print(f"  High:  {last_candle['high']:.2f}")
    print(f"  Low:   {last_candle['low']:.2f}")
    
    # Check if any indicator data available
    if not pd.isna(regime.iloc[-1]):
        print(f"\n📊 Current Market State:")
        print(f"  Regime filter: {'✅ ACTIVE' if regime.iloc[-1] else '❌ INACTIVE'}")
        if not pd.isna(hh.iloc[-1]):
            print(f"  Donchian High: {hh.iloc[-1]:.2f}")
            print(f"  Donchian Low:  {ll.iloc[-1]:.2f}")
