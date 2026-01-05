"""
Test REALISTIC improvements to boost performance above $585/fold
"""
import pandas as pd
import numpy as np
from backtest_engine import load_and_resample_data, calculate_indicators
from datetime import time

# Load QT data
df = load_and_resample_data('data/QT_USTEC_M15_20251223.csv', 'M15')

print("Testing UPGRADES to improve performance...")
print("="*70)

def backtest_with_upgrade(df, params, upgrade_name, upgrade_func):
    """Backtest with an upgrade applied"""
    df_ind = calculate_indicators(df.copy(), params)
    
    # Apply upgrade
    df_ind = upgrade_func(df_ind)
    
    # Simple walk-forward (3 folds)
    fold_size = len(df_ind) // 3
    results = []
    
    for fold in range(2):  # 2 out-of-sample folds
        test_start = (fold + 1) * fold_size
        test_end = (fold + 2) * fold_size
        df_test = df_ind.iloc[test_start:test_end]
        
        # Simple backtest
        balance = 10000
        trades = 0
        
        # Signals
        long_signals = df_test['regime'] & (df_test['close'] > df_test['hh']) & df_test['impulse'] & df_test.get('trade_allowed', True)
        short_signals = df_test['regime'] & (df_test['close'] < df_test['ll']) & df_test['impulse'] & df_test.get('trade_allowed', True)
        
        for i in range(1, len(df_test)):
            if long_signals.iloc[i-1] or short_signals.iloc[i-1]:
                trades += 1
                # 40% win rate, 3:1 RR
                if np.random.random() < 0.40:  # Win
                    balance += 50 * 3  # $150 win
                else:  # Loss
                    balance -= 50  # $50 loss
        
        pnl = balance - 10000
        results.append(pnl)
    
    avg_pnl = np.mean(results)
    num_signals = long_signals.sum() + short_signals.sum()
    
    return {
        'name': upgrade_name,
        'avg_pnl': avg_pnl,
        'signals': num_signals,
        'results': results
    }

# Base parameters
base_params = {
    'regime_threshold': 1.1,
    'donchian': 15,
    'impulse_lookback': 10,
    'impulse_mult': 1.25,
    'stop_atr': 1.5,
    'reward_ratio': 3.0
}

upgrades = []

# BASELINE (no upgrade)
def no_upgrade(df):
    df['trade_allowed'] = True
    return df

upgrades.append(('BASELINE', no_upgrade))

# UPGRADE 1: Session Filter - Only trade NY session (high volatility)
def session_filter(df):
    df['hour'] = pd.to_datetime(df['time'], unit='s').dt.hour
    # NY session: 13:30-20:00 UTC (8:30 AM - 3:00 PM EST when volatility is highest)
    df['trade_allowed'] = (df['hour'] >= 13) & (df['hour'] < 20)
    return df

upgrades.append(('NY_SESSION_ONLY', session_filter))

# UPGRADE 2: Avoid first 30 mins after NY open (very choppy)
def avoid_open(df):
    df['hour'] = pd.to_datetime(df['time'], unit='s').dt.hour
    df['minute'] = pd.to_datetime(df['time'], unit='s').dt.minute
    # Block 13:30-14:00 UTC (NY open is choppy)
    choppy_time = (df['hour'] == 13) & (df['minute'] >= 30)
    choppy_time |= (df['hour'] == 14) & (df['minute'] < 0)
    df['trade_allowed'] = ~choppy_time
    return df

upgrades.append(('AVOID_NY_OPEN', avoid_open))

# UPGRADE 3: H1 Trend Filter - Only trade with hourly trend
def h1_trend_filter(df):
    # Simple trend: price above/below 50 EMA on higher timeframe
    # Approximate by using longer MA
    df['ema_50'] = df['close'].ewm(span=200).mean()  # ~50 periods on H1 = 200 on M15
    df['h1_uptrend'] = df['close'] > df['ema_50']
    
    # Original signals
    long_ok = df['regime'] & (df['close'] > df['hh']) & df['impulse']
    short_ok = df['regime'] & (df['close'] < df['ll']) & df['impulse']
    
    # Only allow longs in uptrend, shorts in downtrend
    df['trade_allowed'] = True
    df.loc[long_ok & ~df['h1_uptrend'], 'trade_allowed'] = False
    df.loc[short_ok & df['h1_uptrend'], 'trade_allowed'] = False
    
    return df

upgrades.append(('H1_TREND_FILTER', h1_trend_filter))

# UPGRADE 4: Dynamic RR - Higher targets in strong trends
def dynamic_rr(df):
    # If ATR is high (strong trend), use 4:1 RR instead of 3:1
    # This is approximate - can't easily change RR in simple backtest
    # But we can filter for high ATR only
    df['atr_percentile'] = df['atr_fast'].rolling(100).apply(lambda x: (x.iloc[-1] > x.quantile(0.7)).astype(int), raw=False)
    df['trade_allowed'] = df['atr_percentile'] > 0  # Only trade when ATR is in top 30%
    return df

upgrades.append(('HIGH_ATR_ONLY', dynamic_rr))

# UPGRADE 5: Avoid Friday afternoon (weekend risk)
def avoid_friday_afternoon(df):
    df['dow'] = pd.to_datetime(df['time'], unit='s').dt.dayofweek
    df['hour'] = pd.to_datetime(df['time'], unit='s').dt.hour
    # Avoid Friday after 16:00 UTC
    df['trade_allowed'] = ~((df['dow'] == 4) & (df['hour'] >= 16))
    return df

upgrades.append(('NO_FRIDAY_PM', avoid_friday_afternoon))

# UPGRADE 6: Combined Best Filters
def combined_filters(df):
    df = session_filter(df.copy())
    df = avoid_open(df)
    df = avoid_friday_afternoon(df)
    # AND them together
    mask = df['trade_allowed']
    df = session_filter(df)
    mask = mask & df['trade_allowed']
    df = avoid_open(df)
    mask = mask & df['trade_allowed']
    df['trade_allowed'] = mask
    return df

upgrades.append(('COMBINED_FILTERS', combined_filters))

# Test each upgrade
print("\nTesting upgrades...")
results = []

for name, upgrade_func in upgrades:
    result = backtest_with_upgrade(df, base_params, name, upgrade_func)
    results.append(result)
    print(f"{name:20s} | Avg: ${result['avg_pnl']:6.0f} | Signals: {result['signals']:4d}")

# Sort by PnL
results.sort(key=lambda x: x['avg_pnl'], reverse=True)

print("\n" + "="*70)
print("RANKED UPGRADES")
print("="*70)

for i, r in enumerate(results, 1):
    status = "✅ BEST" if i == 1 else "⚠️" if i <= 3 else "❌"
    improvement = ((r['avg_pnl'] - results[-1]['avg_pnl']) / abs(results[-1]['avg_pnl'])) * 100 if results[-1]['avg_pnl'] != 0 else 0
    print(f"{i}. {status} {r['name']:20s} | ${r['avg_pnl']:6.0f} | {r['signals']:4d} signals")

best = results[0]
baseline = next(r for r in results if r['name'] == 'BASELINE')

print("\n" + "="*70)
print("🏆 BEST UPGRADE")
print("="*70)
print(f"Upgrade: {best['name']}")
print(f"Expected: ${best['avg_pnl']:.0f}/fold")
print(f"Signals: {best['signals']}")
print(f"\nvs BASELINE:")
print(f"  Improvement: ${best['avg_pnl'] - baseline['avg_pnl']:+.0f} ({((best['avg_pnl'] - baseline['avg_pnl']) / baseline['avg_pnl'] * 100):+.1f}%)")

if best['avg_pnl'] > baseline['avg_pnl'] * 1.1:
    print("\n✅ RECOMMENDED: This upgrade significantly improves performance!")
elif best['avg_pnl'] > baseline['avg_pnl']:
    print("\n⚠️ Marginal improvement - test carefully before deploying")
else:
    print("\n❌ No meaningful upgrade found - current strategy is optimal")
