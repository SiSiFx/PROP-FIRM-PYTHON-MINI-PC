"""
Test H1 Trend Filter on REAL QT data
"""
import pandas as pd
import numpy as np
from backtest_engine import load_and_resample_data, walk_forward_test

# Load QT data
df = load_and_resample_data('data/QT_USTEC_M15_20251223.csv', 'M15')

print("Testing H1 TREND FILTER on YOUR QT data...")
print(f"Data: {len(df)} candles from QT account")
print("="*70)

# Calculate indicators WITH HTF filter
def calculate_indicators_with_htf(df, params):
    """Same as backtest_engine but with H1 trend filter added"""
    df = df.copy()
    
    # ATR components
    h, l, c = df['high'], df['low'], df['close']
    tr = pd.concat([
        abs(h - l),
        abs(h - c.shift()),
        abs(l - c.shift())
    ], axis=1).max(axis=1)
    
    # ATRs
    atr_fast = tr.rolling(14).mean()
    atr_slow = tr.rolling(100).mean()
    
    # Regime Filter
    df['regime'] = (atr_fast / atr_slow) > params['regime_threshold']
    
    # Donchian (shifted)
    df['hh'] = h.shift(1).rolling(params['donchian']).max()
    df['ll'] = l.shift(1).rolling(params['donchian']).min()
    
    # Impulse Filter
    candle_range = h - l
    atr_avg = atr_fast.rolling(params['impulse_lookback']).mean()
    df['impulse'] = candle_range > (params['impulse_mult'] * atr_avg)
    
    # For position sizing
    df['atr'] = atr_fast
    
    # NEW: H1 Trend Filter
    # Using 200-period EMA on M15 ≈ 50-period on H1
    df['ema_200'] = c.ewm(span=200, adjust=False).mean()
    df['h1_uptrend'] = c > df['ema_200']
    
    return df.dropna()

# Modified backtest function with HTF filter
def backtest_with_htf(df, params, initial_balance=10000):
    """Backtest with H1 trend filter"""
    
    # Constants
    RISK_PCT = 0.005
    MAX_LOTS = 0.75
    COMMISSION = 5.0
    SPREAD = 1.5
    
    balance = initial_balance
    trades = []
    in_position = False
    
    # Precompute signals WITH HTF FILTER
    long_signals = df['regime'] & (df['close'] > df['hh']) & df['impulse'] & df['h1_uptrend']
    short_signals = df['regime'] & (df['close'] < df['ll']) & df['impulse'] & ~df['h1_uptrend']
    
    for i in range(1, len(df)):
        # Exit logic
        if in_position:
            hit_sl = (df.iloc[i]['low'] <= sl if pos_type == 'long' 
                     else df.iloc[i]['high'] >= sl)
            hit_tp = (df.iloc[i]['high'] >= tp if pos_type == 'long' 
                     else df.iloc[i]['low'] <= tp)
            
            if hit_sl or hit_tp:
                risk_amt = initial_balance * RISK_PCT
                if hit_tp:
                    gross_pnl = risk_amt * params['reward_ratio']
                else:
                    gross_pnl = -risk_amt
                
                costs = (COMMISSION + SPREAD) * volume
                net_pnl = (gross_pnl * scale_factor) - costs
                
                balance += net_pnl
                
                trades.append({
                    'entry_time': entry_time,
                    'exit_time': df.iloc[i]['time'],
                    'type': pos_type,
                    'result': 'TP' if hit_tp else 'SL',
                    'pnl': net_pnl,
                    'balance': balance
                })
                
                in_position = False
                continue
        
        # Entry logic
        if not in_position:
            if long_signals.iloc[i-1]:
                in_position = True
                pos_type = 'long'
                entry_time = df.iloc[i]['time']
                entry_price = df.iloc[i]['open']
                atr = df.iloc[i-1]['atr']
                
                stop_dist = atr * params['stop_atr']
                sl = entry_price - stop_dist
                tp = entry_price + (stop_dist * params['reward_ratio'])
                
                risk_amt = initial_balance * RISK_PCT
                ideal_vol = risk_amt / stop_dist if stop_dist > 0 else 0
                volume = round(min(ideal_vol, MAX_LOTS), 2)
                scale_factor = volume / ideal_vol if ideal_vol > 0 else 0
                
            elif short_signals.iloc[i-1]:
                in_position = True
                pos_type = 'short'
                entry_time = df.iloc[i]['time']
                entry_price = df.iloc[i]['open']
                atr = df.iloc[i-1]['atr']
                
                stop_dist = atr * params['stop_atr']
                sl = entry_price + stop_dist
                tp = entry_price - (stop_dist * params['reward_ratio'])
                
                risk_amt = initial_balance * RISK_PCT
                ideal_vol = risk_amt / stop_dist if stop_dist > 0 else 0
                volume = round(min(ideal_vol, MAX_LOTS), 2)
                scale_factor = volume / ideal_vol if ideal_vol > 0 else 0
    
    return balance, trades

# Parameters
params = {
    'regime_threshold': 1.1,
    'donchian': 15,
    'impulse_lookback': 10,
    'impulse_mult': 1.25,
    'stop_atr': 1.5,
    'reward_ratio': 3.0
}

# Test BASELINE (no HTF filter) vs WITH HTF FILTER
print("\n1. BASELINE (Current strategy, no HTF filter):")
df_base = calculate_indicators_with_htf(df.copy(), params)
# Remove HTF filter for baseline
df_base['h1_uptrend'] = True  # Allow all signals

# Walk-forward test
fold_size = len(df_base) // 3
results_base = []

for fold in range(2):
    start = (fold + 1) * fold_size
    end = (fold + 2) * fold_size
    df_test = df_base.iloc[start:end]
    
    balance, trades = backtest_with_htf(df_test, params)
    pnl = balance - 10000
    results_base.append(pnl)
    print(f"   Fold {fold+1}: ${pnl:.2f}")

avg_base = np.mean(results_base)
print(f"   AVERAGE: ${avg_base:.2f}/fold")

print("\n2. WITH H1 TREND FILTER:")
df_htf = calculate_indicators_with_htf(df.copy(), params)

results_htf = []

for fold in range(2):
    start = (fold + 1) * fold_size
    end = (fold + 2) * fold_size
    df_test = df_htf.iloc[start:end]
    
    balance, trades = backtest_with_htf(df_test, params)
    pnl = balance - 10000
    results_htf.append(pnl)
    print(f"   Fold {fold+1}: ${pnl:.2f}")

avg_htf = np.mean(results_htf)
print(f"   AVERAGE: ${avg_htf:.2f}/fold")

# Compare
print("\n" + "="*70)
print("RESULTS")
print("="*70)
print(f"Baseline (current):     ${avg_base:.2f}/fold")
print(f"With H1 Trend Filter:   ${avg_htf:.2f}/fold")
print(f"Difference:             ${avg_htf - avg_base:+.2f}")
print(f"Improvement:            {((avg_htf - avg_base) / avg_base * 100):+.1f}%")

if avg_htf > avg_base * 1.10:
    print("\n✅ RECOMMENDED: H1 Trend Filter improves performance by >10%!")
    print("   Deploy this upgrade.")
elif avg_htf > avg_base:
    print("\n⚠️ MARGINAL: Slight improvement. Consider testing live before full deploy.")
else:
    print("\n❌ NOT RECOMMENDED: H1 Trend Filter reduces performance.")
    print("   Keep current strategy as-is.")
