"""
Check WHY backtest finds 17 signals but only trades 9 of them
The issue must be in the position management (in_position flag)
"""
import pandas as pd
from backtest_engine import load_and_resample_data, calculate_indicators

# Load and prepare data
df = load_and_resample_data('data/QT_USTEC_M15_20260105.csv', 'M15')
df['dt'] = pd.to_datetime(df['time'], unit='s')
start = pd.Timestamp('2025-12-23')
end = pd.Timestamp('2026-01-06')
df_period = df[(df['dt'] >= start) & (df['dt'] < end)].copy()

params = {
    'regime_threshold': 1.1,
    'donchian': 15,
    'impulse_lookback': 10,
    'impulse_mult': 1.25,
    'stop_atr': 1.5,
    'reward_ratio': 3.0
}

df_ind = calculate_indicators(df_period, params)

# Simulate backtest with detailed logging
long_signals = df_ind['regime'] & (df_ind['close'] > df_ind['hh']) & df_ind['impulse']
short_signals = df_ind['regime'] & (df_ind['close'] < df_ind['ll']) & df_ind['impulse']

in_position = False
trade_count = 0
skipped_count = 0

print("="*80)
print("DETAILED BACKTEST SIMULATION")
print("="*80)

for i in range(1, len(df_ind)):
    current_bar = df_ind.iloc[i]
    prev_bar = df_ind.iloc[i-1]
    
    # Exit check (if in position)
    if in_position:
        dt = pd.to_datetime(current_bar['time'], unit='s')
        hit_sl = (current_bar['low'] <= sl if pos_type == 'long' else current_bar['high'] >= sl)
        hit_tp = (current_bar['high'] >= tp if pos_type == 'long' else current_bar['low'] <= tp)
        
        if hit_sl or hit_tp:
            result = "TP" if hit_tp else "SL"
            print(f"   → EXIT at {dt.strftime('%m-%d %H:%M')}: {result}")
            in_position = False
            continue
    
    # Entry check (if not in position)
    if not in_position:
        long_sig = long_signals.iloc[i-1]
        short_sig = short_signals.iloc[i-1]
        
        if long_sig or short_sig:
            trade_count += 1
            in_position = True
            pos_type = 'long' if long_sig else 'short'
            
            entry_price = current_bar['open']
            atr = prev_bar['atr']
            stop_dist = atr * params['stop_atr']
            
            if pos_type == 'long':
                sl = entry_price - stop_dist
                tp = entry_price + (stop_dist * params['reward_ratio'])
            else:
                sl = entry_price + stop_dist
                tp = entry_price - (stop_dist * params['reward_ratio'])
            
            dt = pd.to_datetime(current_bar['time'], unit='s')
            print(f"\n{trade_count}. ENTER {pos_type.upper()} at {dt.strftime('%Y-%m-%d %H:%M')}")
            print(f"   Entry: {entry_price:.2f} | SL: {sl:.2f} | TP: {tp:.2f}")
    
    # If signal while in position
    else:
        if long_signals.iloc[i-1] or short_signals.iloc[i-1]:
            skipped_count += 1
            dt = pd.to_datetime(current_bar['time'], unit='s')
            sig_type = "LONG" if long_signals.iloc[i-1] else "SHORT"
            print(f"\n   ⏭️ SKIPPED {sig_type} signal at {dt.strftime('%m-%d %H:%M')} (already in {pos_type.upper()})")

print("\n" + "="*80)
print("SUMMARY")
print("="*80)
print(f"Total signals detected:     17")
print(f"Trades executed:            {trade_count}")
print(f"Signals skipped (in position): {skipped_count}")
print(f"\nTotal should be: {trade_count} + {skipped_count} = {trade_count + skipped_count}")
print(f"Expected:        17")

if (trade_count + skipped_count) == 17:
    print("\n✅ All signals accounted for!")
    print(f"\n{skipped_count} signals were skipped because bot was already in a trade.")
    print("This is normal - can only trade one position at a time.")
else:
    print("\n❌ Missing signals somewhere!")
