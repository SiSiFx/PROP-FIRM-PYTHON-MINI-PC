"""
Quick backtest on REAL M15 data with optimized parameters
"""
import pandas as pd
import numpy as np

# Load M15 data
df = pd.read_csv('data/VANTAGE_NAS100, 15_38a9f.csv')
df['time'] = pd.to_datetime(df['time'], unit='s')

print(f"Data: {len(df)} M15 candles")
print(f"From: {df['time'].min()}")
print(f"To: {df['time'].max()}")
print(f"Days: {(df['time'].max() - df['time'].min()).days}")

# Calculate indicators
h, l, c = df['high'], df['low'], df['close']
tr = pd.concat([abs(h - l), abs(h - c.shift()), abs(l - c.shift())], axis=1).max(axis=1)
atr = tr.rolling(14).mean()
atr_slow = tr.rolling(100).mean()

# Optimized parameters
params = {
    'regime_threshold': 1.0,
    'donchian': 25,
    'impulse_lookback': 8,
    'impulse_mult': 1.25,
    'stop_atr': 2.0,
    'reward_ratio': 3.0
}

# Indicators
regime = (atr / atr_slow) > params['regime_threshold']
hh = h.shift(1).rolling(params['donchian']).max()
ll = l.shift(1).rolling(params['donchian']).min()
atr_avg = atr.rolling(params['impulse_lookback']).mean()
candle_range = h - l
impulse = candle_range > (params['impulse_mult'] * atr_avg)

# Signals
long_signals = regime & (c > hh) & impulse
short_signals = regime & (c < ll) & impulse

# Simple backtest
balance = 10000
trades = []

for i in range(100, len(df)):
    if long_signals.iloc[i-1]:
        entry = df.iloc[i]['open']
        stop_dist = atr.iloc[i-1] * params['stop_atr']
        sl = entry - stop_dist
        tp = entry + (stop_dist * params['reward_ratio'])
        
        # Check next 20 candles for SL/TP
        for j in range(i, min(i+20, len(df))):
            if df.iloc[j]['low'] <= sl:
                trades.append(-50)  # $50 loss
                break
            elif df.iloc[j]['high'] >= tp:
                trades.append(150)  # $150 win
                break
    
    elif short_signals.iloc[i-1]:
        entry = df.iloc[i]['open']
        stop_dist = atr.iloc[i-1] * params['stop_atr']
        sl = entry + stop_dist
        tp = entry - (stop_dist * params['reward_ratio'])
        
        for j in range(i, min(i+20, len(df))):
            if df.iloc[j]['high'] >= sl:
                trades.append(-50)
                break
            elif df.iloc[j]['low'] <= tp:
                trades.append(150)
                break

print(f"\nTrades: {len(trades)}")
print(f"Total PnL: ${sum(trades):.2f}")
print(f"Win rate: {len([t for t in trades if t > 0]) / len(trades) * 100:.1f}%")
print(f"Avg trade: ${np.mean(trades):.2f}")
