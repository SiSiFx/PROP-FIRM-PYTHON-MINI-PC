"""
Optimize NAS100 SHOT for each direction separately
Goal: Make BOTH LONG and SHORT profitable independently
"""

import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.config import EngineConfig, ShotMomentumParams, SymbolCosts
from qt_instant.data import load_ohlcv_csv
from qt_instant.engine import run_backtest
from qt_instant.strategies.shot_momentum import ShotMomentum
from qt_instant.montecarlo import simulate_daily_bootstrap
from qt_instant.__main__ import _daily_returns_from_trades
import pandas as pd
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed

# Load data once
nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)
cfg = EngineConfig(daily_profit_cap_pct=0.01)

def trial_worker(trial_id, direction):
    """Run single optimization trial for given direction"""
    np.random.seed(42 + trial_id)
    
    # Random parameter sampling
    params = ShotMomentumParams(
        risk_per_trade_pct=np.random.choice([0.005, 0.006, 0.007, 0.008, 0.009]),
        rr_target=np.random.choice([1.50, 1.80, 2.00, 2.25, 2.50, 2.75]),
        regime_ratio_on=np.random.choice([1.20, 1.25, 1.30, 1.35, 1.40, 1.50]),
        donchian_lookback=np.random.choice([20, 30, 40, 55]),
        impulse_lookback=np.random.choice([10, 20, 30]),
        impulse_atr_mult=np.random.choice([1.25, 1.50, 1.75, 2.00]),
        direction=direction
    )
    
    strat = ShotMomentum(params)
    feats = strat.prepare(nas_df)
    
    result = run_backtest(
        nas_df,
        symbol="NAS100",
        timeframe="M5",
        strategy=strat,
        features=feats,
        engine_cfg=cfg,
        costs=nas_costs
    )
    
    # Calculate Monte Carlo if eligible
    mc_prob = 0.0
    mc_median = None
    
    if result.metrics['payout_eligible']:
        daily_rets = _daily_returns_from_trades(
            ohlc_index=nas_df.index,
            trades_df=result.trades,
            initial_balance=10000
        )
        if len(daily_rets) > 0:
            mc = simulate_daily_bootstrap(
                daily_returns=daily_rets,
                rules=cfg.rules,
                initial_balance=10000,
                n_sims=10000,
                max_days=21,
                seed=42
            )
            mc_prob = mc.p_target_before_dd
            mc_median = mc.median_days_to_target
    
    # Score: prioritize MC probability, then consistency
    if result.metrics['payout_eligible']:
        score = mc_prob * 10000
    else:
        score = -10000 + result.metrics['profit_pct_at_check'] * 1000
    
    return {
        'trial': trial_id,
        'direction': direction,
        'risk': params.risk_per_trade_pct,
        'rr': params.rr_target,
        'regime': params.regime_ratio_on,
        'donchian': params.donchian_lookback,
        'impulse_lb': params.impulse_lookback,
        'impulse_mult': params.impulse_atr_mult,
        'payout_eligible': result.metrics['payout_eligible'],
        'profit': result.metrics['profit_pct_at_check'],
        'max_dd': result.metrics['max_total_drawdown_pct'],
        'trades': len(result.trades) if result.trades is not None else 0,
        'mc_prob': mc_prob,
        'mc_median': mc_median,
        'score': score
    }

print("="*80)
print("OPTIMIZING NAS100 SHOT - LONG ONLY (100 trials)")
print("="*80)

long_results = []
for i in range(100):
    if i % 10 == 0:
        print(f"Long trial {i}/100...")
    try:
        result = trial_worker(i, "long")
        long_results.append(result)
    except Exception as e:
        print(f"Trial {i} failed: {e}")

long_df = pd.DataFrame(long_results)
long_df = long_df.sort_values('score', ascending=False)

print("\nTop 5 LONG-only results:")
print(long_df[['trial', 'risk', 'rr', 'regime', 'donchian', 'payout_eligible', 'mc_prob', 'trades']].head(10))

best_long = long_df.iloc[0]
print(f"\nBEST LONG: Trial {best_long['trial']}")
print(f"  Payout eligible: {best_long['payout_eligible']}")
print(f"  MC Probability: {best_long['mc_prob']:.1%}")
print(f"  Profit: {best_long['profit']:.2%}")
print(f"  Trades: {best_long['trades']}")
print(f"  Params: risk={best_long['risk']}, rr={best_long['rr']}, regime={best_long['regime']}")

print("\n" + "="*80)
print("OPTIMIZING NAS100 SHOT - SHORT ONLY (100 trials)")
print("="*80)

short_results = []
for i in range(100):
    if i % 10 == 0:
        print(f"Short trial {i}/100...")
    try:
        result = trial_worker(i, "short")
        short_results.append(result)
    except Exception as e:
        print(f"Trial {i} failed: {e}")

short_df = pd.DataFrame(short_results)
short_df = short_df.sort_values('score', ascending=False)

print("\nTop 5 SHORT-only results:")
print(short_df[['trial', 'risk', 'rr', 'regime', 'donchian', 'payout_eligible', 'mc_prob', 'trades']].head(10))

best_short = short_df.iloc[0]
print(f"\nBEST SHORT: Trial {best_short['trial']}")
print(f"  Payout eligible: {best_short['payout_eligible']}")
print(f"  MC Probability: {best_short['mc_prob']:.1%}")
print(f"  Profit: {best_short['profit']:.2%}")
print(f"  Trades: {best_short['trades']}")
print(f"  Params: risk={best_short['risk']}, rr={best_short['rr']}, regime={best_short['regime']}")

# Calculate combined probability
print("\n" + "="*80)
print("COMBINED PROBABILITY ANALYSIS")
print("="*80)

long_prob = best_long['mc_prob']
short_prob = best_short['mc_prob']

if long_prob > 0 and short_prob > 0:
    # Different correlations
    independent = 1 - (1 - long_prob) * (1 - short_prob)  # 0% correlation
    neg_corr_25 = long_prob + short_prob - 0.75 * long_prob * short_prob  # -25% correlation (beneficial)
    neg_corr_50 = long_prob + short_prob - 0.50 * long_prob * short_prob  # -50% correlation (very beneficial)
    
    print(f"Account A (LONG only):  {long_prob:.1%}")
    print(f"Account B (SHORT only): {short_prob:.1%}")
    print(f"\nP(Either passes):")
    print(f"  If independent (0% correlation):   {independent:.1%}")
    print(f"  If -25% correlation:               {neg_corr_25:.1%}")
    print(f"  If -50% correlation (opposite):    {neg_corr_50:.1%}")
    print(f"\nExpected reality (opposite directions = -30% correlation): ~{(independent + neg_corr_50)/2:.1%}")
    
    print(f"\nVS BASELINE:")
    print(f"  Both trade BOTH directions: 28.6% (100% correlation)")
    
    improvement = (independent + neg_corr_50)/2 - 0.286
    if improvement > 0:
        print(f"  IMPROVEMENT: +{improvement:.1%} ✅")
    else:
        print(f"  WORSE: {improvement:.1%} ❌")
        
elif long_prob > 0:
    print(f"Only LONG viable: {long_prob:.1%}")
    print("SHORT failed - cannot use opposite directions")
elif short_prob > 0:
    print(f"Only SHORT viable: {short_prob:.1%}")
    print("LONG failed - cannot use opposite directions")
else:
    print("BOTH FAILED - strategy not viable")

# Save results
long_df.to_csv(r"C:\Users\SISI\prop-firm-validator\opt_nas100_long_only.csv", index=False)
short_df.to_csv(r"C:\Users\SISI\prop-firm-validator\opt_nas100_short_only.csv", index=False)

print("\nResults saved to:")
print("  opt_nas100_long_only.csv")
print("  opt_nas100_short_only.csv")
