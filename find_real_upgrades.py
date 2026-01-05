"""
Test ALL possible upgrades on REAL QT data
Find what ACTUALLY works (no guessing!)
"""
import pandas as pd
import numpy as np
from backtest_engine import load_and_resample_data

# Load QT data
df = load_and_resample_data('data/QT_USTEC_M15_20251223.csv', 'M15')

print("="*70)
print("TESTING ALL UPGRADES ON YOUR QT DATA")
print(f"Data: {len(df)} candles from QT MT5")
print("="*70)

def calculate_indicators(df, params):
    """Calculate all indicators"""
    df = df.copy()
    
    h, l, c = df['high'], df['low'], df['close']
    tr = pd.concat([abs(h - l), abs(h - c.shift()), abs(l - c.shift())], axis=1).max(axis=1)
    
    atr_fast = tr.rolling(14).mean()
    atr_slow = tr.rolling(100).mean()
    
    df['regime'] = (atr_fast / atr_slow) > params['regime_threshold']
    df['hh'] = h.shift(1).rolling(params['donchian']).max()
    df['ll'] = l.shift(1).rolling(params['donchian']).min()
    
    candle_range = h - l
    atr_avg = atr_fast.rolling(params['impulse_lookback']).mean()
    df['impulse'] = candle_range > (params['impulse_mult'] * atr_avg)
    df['atr'] = atr_fast
    
    return df.dropna()

def backtest(df, params, filter_func=None):
    """Backtest with optional filter"""
    RISK_PCT = 0.005
    MAX_LOTS = 0.75
    COMMISSION = 5.0
    SPREAD = 1.5
    
    balance = 10000
    trades = []
    in_position = False
    
    # Apply filter if provided
    if filter_func:
        df = filter_func(df)
    
    long_signals = df['regime'] & (df['close'] > df['hh']) & df['impulse'] & df.get('trade_ok', True)
    short_signals = df['regime'] & (df['close'] < df['ll']) & df['impulse'] & df.get('trade_ok', True)
    
    for i in range(1, len(df)):
        if in_position:
            hit_sl = (df.iloc[i]['low'] <= sl if pos_type == 'long' else df.iloc[i]['high'] >= sl)
            hit_tp = (df.iloc[i]['high'] >= tp if pos_type == 'long' else df.iloc[i]['low'] <= tp)
            
            if hit_sl or hit_tp:
                risk_amt = 10000 * RISK_PCT
                gross_pnl = risk_amt * params['reward_ratio'] if hit_tp else -risk_amt
                costs = (COMMISSION + SPREAD) * volume
                net_pnl = (gross_pnl * scale_factor) - costs
                balance += net_pnl
                
                trades.append({
                    'pnl': net_pnl,
                    'result': 'TP' if hit_tp else 'SL'
                })
                in_position = False
                continue
        
        if not in_position:
            if long_signals.iloc[i-1]:
                in_position = True
                pos_type = 'long'
                entry_price = df.iloc[i]['open']
                atr = df.iloc[i-1]['atr']
                
                stop_dist = atr * params['stop_atr']
                sl = entry_price - stop_dist
                tp = entry_price + (stop_dist * params['reward_ratio'])
                
                risk_amt = 10000 * RISK_PCT
                ideal_vol = risk_amt / stop_dist if stop_dist > 0 else 0
                volume = round(min(ideal_vol, MAX_LOTS), 2)
                scale_factor = volume / ideal_vol if ideal_vol > 0 else 0
                
            elif short_signals.iloc[i-1]:
                in_position = True
                pos_type = 'short'
                entry_price = df.iloc[i]['open']
                atr = df.iloc[i-1]['atr']
                
                stop_dist = atr * params['stop_atr']
                sl = entry_price + stop_dist
                tp = entry_price - (stop_dist * params['reward_ratio'])
                
                risk_amt = 10000 * RISK_PCT
                ideal_vol = risk_amt / stop_dist if stop_dist > 0 else 0
                volume = round(min(ideal_vol, MAX_LOTS), 2)
                scale_factor = volume / ideal_vol if ideal_vol > 0 else 0
    
    return balance, trades

def walk_forward(df, params, filter_func=None):
    """Walk-forward test"""
    fold_size = len(df) // 3
    results = []
    
    for fold in range(2):
        start = (fold + 1) * fold_size
        end = (fold + 2) * fold_size
        df_test = df.iloc[start:end].copy()
        
        balance, trades = backtest(df_test, params, filter_func)
        pnl = balance - 10000
        results.append(pnl)
    
    return np.mean(results), results

# Parameters
params = {
    'regime_threshold': 1.1,
    'donchian': 15,
    'impulse_lookback': 10,
    'impulse_mult': 1.25,
    'stop_atr': 1.5,
    'reward_ratio': 3.0
}

# Calculate indicators once
df_ind = calculate_indicators(df, params)
df_ind['time_dt'] = pd.to_datetime(df_ind['time'], unit='s')
df_ind['hour'] = df_ind['time_dt'].dt.hour
df_ind['dow'] = df_ind['time_dt'].dt.dayofweek

# TEST ALL UPGRADES
upgrades = []

# BASELINE
def no_filter(df):
    df['trade_ok'] = True
    return df

avg, folds = walk_forward(df_ind.copy(), params, no_filter)
upgrades.append(('BASELINE (current)', avg, folds))

# UPGRADE 1: NY Session Only (14:00-20:00 UTC)
def ny_session(df):
    df['trade_ok'] = (df['hour'] >= 14) & (df['hour'] < 20)
    return df

avg, folds = walk_forward(df_ind.copy(), params, ny_session)
upgrades.append(('NY Session Only', avg, folds))

# UPGRADE 2: EU+NY Session (08:00-20:00 UTC)
def eu_ny_session(df):
    df['trade_ok'] = (df['hour'] >= 8) & (df['hour'] < 20)
    return df

avg, folds = walk_forward(df_ind.copy(), params, eu_ny_session)
upgrades.append(('EU+NY Sessions', avg, folds))

# UPGRADE 3: Avoid Monday
def no_monday(df):
    df['trade_ok'] = df['dow'] != 0  # Monday = 0
    return df

avg, folds = walk_forward(df_ind.copy(), params, no_monday)
upgrades.append(('Avoid Monday', avg, folds))

# UPGRADE 4: Avoid Friday
def no_friday(df):
    df['trade_ok'] = df['dow'] != 4  # Friday = 4
    return df

avg, folds = walk_forward(df_ind.copy(), params, no_friday)
upgrades.append(('Avoid Friday', avg, folds))

# UPGRADE 5: Prime hours only (13:00-17:00 UTC = NY morning)
def prime_hours(df):
    df['trade_ok'] = (df['hour'] >= 13) & (df['hour'] < 17)
    return df

avg, folds = walk_forward(df_ind.copy(), params, prime_hours)
upgrades.append(('Prime Hours (13-17 UTC)', avg, folds))

# UPGRADE 6: Avoid first hour of NY (14:00-15:00)
def avoid_ny_open(df):
    df['trade_ok'] = ~((df['hour'] == 14))
    return df

avg, folds = walk_forward(df_ind.copy(), params, avoid_ny_open)
upgrades.append(('Avoid NY Open Hour', avg, folds))

# UPGRADE 7: Higher RR (4:1 instead of 3:1)
params_high_rr = params.copy()
params_high_rr['reward_ratio'] = 4.0

avg, folds = walk_forward(df_ind.copy(), params_high_rr, no_filter)
upgrades.append(('Higher RR (4:1)', avg, folds))

# UPGRADE 8: Wider stops (2.0 instead of 1.5)
params_wide = params.copy()
params_wide['stop_atr'] = 2.0

avg, folds = walk_forward(df_ind.copy(), params_wide, no_filter)
upgrades.append(('Wider Stops (2.0 ATR)', avg, folds))

# UPGRADE 9: Stricter regime (1.15 instead of 1.1)
params_strict = params.copy()
params_strict['regime_threshold'] = 1.15

avg, folds = walk_forward(df_ind.copy(), params_strict, no_filter)
upgrades.append(('Stricter Regime (1.15)', avg, folds))

# UPGRADE 10: Combined Best (NY session + avoid Monday)
def combined_best(df):
    df['trade_ok'] = (df['hour'] >= 14) & (df['hour'] < 20) & (df['dow'] != 0)
    return df

avg, folds = walk_forward(df_ind.copy(), params, combined_best)
upgrades.append(('NY Session + No Monday', avg, folds))

# Sort by performance
upgrades.sort(key=lambda x: x[1], reverse=True)

# Display results
print("\nRESULTS (sorted best to worst):")
print("="*70)

baseline_avg = next(u[1] for u in upgrades if u[0] == 'BASELINE (current)')

for i, (name, avg, folds) in enumerate(upgrades, 1):
    improvement = ((avg - baseline_avg) / baseline_avg * 100) if baseline_avg != 0 else 0
    status = "🏆" if i == 1 else "✅" if avg > baseline_avg * 1.05 else "⚠️" if avg > baseline_avg else "❌"
    
    print(f"{i:2d}. {status} {name:30s} | ${avg:7.2f}/fold | {improvement:+6.1f}%")
    print(f"     Folds: ${folds[0]:6.2f}, ${folds[1]:6.2f}")

best = upgrades[0]
print("\n" + "="*70)
print("🏆 BEST UPGRADE FOUND")
print("="*70)
print(f"Upgrade: {best[0]}")
print(f"Expected: ${best[1]:.2f}/fold")
print(f"Improvement: {((best[1] - baseline_avg) / baseline_avg * 100):+.1f}%")
print(f"Folds: ${best[2][0]:.2f}, ${best[2][1]:.2f}")

if best[1] > baseline_avg * 1.10:
    print("\n✅ DEPLOY: This upgrade improves performance by >10%!")
elif best[1] > baseline_avg * 1.05:
    print("\n⚠️ MARGINAL: 5-10% improvement. Test live first.")
elif best[0] == 'BASELINE (current)':
    print("\n❌ NO UPGRADE WORKS: Current strategy is already optimal!")
else:
    print("\n⚠️ MINOR: <5% improvement. Probably not worth the complexity.")
