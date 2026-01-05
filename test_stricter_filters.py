"""
Test STRICTER parameters to reduce false breakouts
Goal: Higher win rate, fewer false signals
"""
import pandas as pd
import numpy as np
from backtest_engine import load_and_resample_data, backtest, walk_forward_test, calculate_indicators

# Load QT data
df = load_and_resample_data('data/QT_USTEC_M15_20251223.csv', 'M15')

print("Testing STRICTER filters to avoid false breakouts...")
print("="*70)

# Test parameter ranges focused on QUALITY over quantity
param_sets = []

# Current (baseline)
param_sets.append({
    'name': 'CURRENT',
    'regime_threshold': 1.1,
    'donchian': 15,
    'impulse_lookback': 10,
    'impulse_mult': 1.25,
    'stop_atr': 1.5,
    'reward_ratio': 3.0
})

# Stricter regime filter
param_sets.append({
    'name': 'STRICT_REGIME',
    'regime_threshold': 1.15,  # More volatile market required
    'donchian': 15,
    'impulse_lookback': 10,
    'impulse_mult': 1.5,  # Stronger breakouts
    'stop_atr': 1.5,
    'reward_ratio': 3.0
})

# Longer Donchian (fewer signals, stronger trends)
param_sets.append({
    'name': 'SLOWER_DONCHIAN',
    'regime_threshold': 1.1,
    'donchian': 20,  # Wait for more confirmed breakouts
    'impulse_lookback': 10,
    'impulse_mult': 1.5,
    'stop_atr': 1.5,
    'reward_ratio': 3.0
})

# Combined strict
param_sets.append({
    'name': 'ULTRA_STRICT',
    'regime_threshold': 1.15,
    'donchian': 20,  
    'impulse_lookback': 12,
    'impulse_mult': 1.75,  # Very strong impulse required
    'stop_atr': 1.5,
    'reward_ratio': 3.0
})

# Wider stops (survive more whipsaws)
param_sets.append({
    'name': 'WIDER_STOPS',
    'regime_threshold': 1.1,
    'donchian': 15,
    'impulse_lookback': 10,
    'impulse_mult': 1.25,
    'stop_atr': 2.0,  # Give more room
    'reward_ratio': 3.5  # Higher targets to compensate
})

# Test each
results = []
for params in param_sets:
    name = params.pop('name')
    
    # Calculate indicators
    df_ind = calculate_indicators(df, params)
    
    # Walk-forward test
    wf_results = walk_forward_test(df_ind, params, num_folds=3)
    
    result = {
        'Config': name,
        'Avg PnL': wf_results['avg_pnl'],
        'Best': wf_results['best_pnl'],
        'Worst': wf_results['worst_pnl'],
        'Std': wf_results['std_pnl'],
        **params
    }
    results.append(result)
    
    print(f"\n{name}:")
    print(f"  Avg: ${wf_results['avg_pnl']:.2f}")
    print(f"  Range: ${wf_results['worst_pnl']:.2f} to ${wf_results['best_pnl']:.2f}")

# Sort by average PnL
results_df = pd.DataFrame(results)
results_df = results_df.sort_values('Avg PnL', ascending=False)

print("\n" + "="*70)
print("RANKED RESULTS (Best to Worst)")
print("="*70)
print(results_df[['Config', 'Avg PnL', 'Best', 'Worst']].to_string(index=False))

# Find best
best = results_df.iloc[0]
print("\n" + "="*70)
print("🏆 BEST CONFIGURATION TO REDUCE FALSE SIGNALS")
print("="*70)
print(f"Config: {best['Config']}")
print(f"Expected: ${best['Avg PnL']:.2f}/fold")
print(f"\nParameters:")
for col in ['regime_threshold', 'donchian', 'impulse_lookback', 'impulse_mult', 'stop_atr', 'reward_ratio']:
    print(f"  {col}: {best[col]}")

# Compare to current
current = results_df[results_df['Config'] == 'CURRENT'].iloc[0]
improvement = ((best['Avg PnL'] - current['Avg PnL']) / current['Avg PnL']) * 100

print(f"\n📊 vs CURRENT:")
print(f"  Improvement: {improvement:+.1f}%")
if improvement > 5:
    print("  ✅ RECOMMENDED: Switch to this config")
elif improvement > 0:
    print("  ⚠️ Slight improvement - test live before switching")
else:
    print("  ❌ Current config is optimal - keep it")
