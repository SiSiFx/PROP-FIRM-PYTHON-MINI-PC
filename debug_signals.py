"""
Debug: Print EXACT signals from backtest vs what live should have seen
Compare bar-by-bar for Dec 23 - Jan 5
"""
import pandas as pd
from backtest_engine import load_and_resample_data, calculate_indicators

# Load data
df = load_and_resample_data('data/QT_USTEC_M15_20260105.csv', 'M15')

# Filter for Dec 23 - Jan 5
df['dt'] = pd.to_datetime(df['time'], unit='s')
start = pd.Timestamp('2025-12-23')
end = pd.Timestamp('2026-01-06')  # Include all of Jan 5

df_period = df[(df['dt'] >= start) & (df['dt'] < end)].copy()

print(f"Period data: {len(df_period)} candles")
print(f"From: {df_period['dt'].min()}")
print(f"To: {df_period['dt'].max()}")

# Calculate indicators
params = {
    'regime_threshold': 1.1,
    'donchian': 15,
    'impulse_lookback': 10,
    'impulse_mult': 1.25,
    'stop_atr': 1.5,
    'reward_ratio': 3.0
}

df_ind = calculate_indicators(df_period, params)

print(f"\nAfter dropna: {len(df_ind)} candles")

# Check signals
long_signals = df_ind['regime'] & (df_ind['close'] > df_ind['hh']) & df_ind['impulse']
short_signals = df_ind['regime'] & (df_ind['close'] < df_ind['ll']) & df_ind['impulse']

print("\n" + "="*80)
print("ALL SIGNALS IN PERIOD")
print("="*80)

signal_count = 0
for i in range(len(df_ind)):
    bar = df_ind.iloc[i]
    long_sig = long_signals.iloc[i]
    short_sig = short_signals.iloc[i]
    
    if long_sig or short_sig:
        signal_count += 1
        dt = pd.to_datetime(bar['time'], unit='s')
        sig_type = "LONG" if long_sig else "SHORT"
        
        print(f"\n{signal_count:2d}. {dt.strftime('%Y-%m-%d %H:%M')} - {sig_type}")
        print(f"    Close: {bar['close']:.2f} | HH: {bar['hh']:.2f} | LL: {bar['ll']:.2f}")
        print(f"    Regime: {bar['regime']} | Impulse: {bar['impulse']}")
        print(f"    Candle range: {(bar['high'] - bar['low']):.2f} | ATR avg: {(bar['atr'] * params['impulse_mult']):.2f}")

print(f"\n" + "="*80)
print(f"TOTAL SIGNALS: {signal_count}")
print("="*80)

# Now check what backtest would trade (i-1 signal, enter at i)
print("\n" + "="*80)
print("BACKTEST TRADES (using i-1 signal logic)")
print("="*80)

trade_count = 0
for i in range(1, len(df_ind)):
    prev_bar = df_ind.iloc[i-1]
    current_bar = df_ind.iloc[i]
    
    # Check if signal on previous bar
    long_sig = long_signals.iloc[i-1]
    short_sig = short_signals.iloc[i-1]
    
    if long_sig or short_sig:
        trade_count += 1
        dt = pd.to_datetime(current_bar['time'], unit='s')
        sig_type = "LONG" if long_sig else "SHORT"
        
        print(f"\n{trade_count:2d}. ENTRY at {dt.strftime('%Y-%m-%d %H:%M')} - {sig_type}")
        print(f"    (Signal was on previous bar at {pd.to_datetime(prev_bar['time'], unit='s').strftime('%H:%M')})")
        print(f"    Entry price: {current_bar['open']:.2f}")

print(f"\n" + "="*80)
print(f"TOTAL BACKTEST TRADES: {trade_count}")
print("="*80)

# Compare to MT5 actual
print("\n" + "="*80)
print("COMPARISON")
print("="*80)
print(f"Signals found (any bar):     {signal_count}")
print(f"Backtest trades (i-1 logic): {trade_count}")
print(f"MT5 actual trades:           13-14")
print(f"\nMissing trades:              {13 - trade_count}")

if trade_count < 13:
    print("\n⚠️ Backtest is missing trades!")
    print("This means LIVE is seeing signals that BACKTEST is not.")
    print("\nPossible reasons:")
    print("1. Live gets MORE data (more frequent updates)")
    print("2. Live candles slightly different from CSV export")
    print("3. Indicator lag differences")
