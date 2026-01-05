"""Test NAS100 opposite directions with BEST parameters"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.config import EngineConfig, ShotMomentumParams, SymbolCosts
from qt_instant.data import load_ohlcv_csv
from qt_instant.engine import run_backtest
from qt_instant.strategies.shot_momentum import ShotMomentum
from qt_instant.montecarlo import simulate_daily_bootstrap
from qt_instant.__main__ import _daily_returns_from_trades

cfg = EngineConfig(daily_profit_cap_pct=0.01)
nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)

# Best parameters from optimization (trial 128)
best_params_base = {
    'risk_per_trade_pct': 0.007,
    'rr_target': 1.80,
    'regime_ratio_on': 1.25,
    'donchian_lookback': 30,
    'impulse_lookback': 20,
    'impulse_atr_mult': 2.0,
}

print("=" * 70)
print("NAS100 SHOT - LONG ONLY (Best params)")
print("=" * 70)

long_params = ShotMomentumParams(**best_params_base, direction="long")
long_shot = ShotMomentum(long_params)
long_feats = long_shot.prepare(nas_df)

long_result = run_backtest(
    nas_df,
    symbol="NAS100",
    timeframe="M5",
    strategy=long_shot,
    features=long_feats,
    engine_cfg=cfg,
    costs=nas_costs
)

print(f"Payout Eligible: {long_result.metrics['payout_eligible']}")
print(f"Profit: {long_result.metrics['profit_pct_at_check']:.2%}")
print(f"Max DD: {long_result.metrics['max_total_drawdown_pct']:.2%}")
print(f"Trades: {len(long_result.trades) if long_result.trades is not None else 0}")

if long_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=nas_df.index,
        trades_df=long_result.trades,
        initial_balance=10000
    )
    mc_long = simulate_daily_bootstrap(
        daily_returns=daily_rets,
        rules=cfg.rules,
        initial_balance=10000,
        n_sims=10000,
        max_days=21,
        seed=42
    )
    print(f"MC P(target 21d): {mc_long.p_target_before_dd:.1%}")
    print(f"MC median days: {mc_long.median_days_to_target}")
    long_prob = mc_long.p_target_before_dd
else:
    print("MC: Not eligible")
    long_prob = 0

print("\n" + "=" * 70)
print("NAS100 SHOT - SHORT ONLY (Best params)")
print("=" * 70)

short_params = ShotMomentumParams(**best_params_base, direction="short")
short_shot = ShotMomentum(short_params)
short_feats = short_shot.prepare(nas_df)

short_result = run_backtest(
    nas_df,
    symbol="NAS100",
    timeframe="M5",
    strategy=short_shot,
    features=short_feats,
    engine_cfg=cfg,
    costs=nas_costs
)

print(f"Payout Eligible: {short_result.metrics['payout_eligible']}")
print(f"Profit: {short_result.metrics['profit_pct_at_check']:.2%}")
print(f"Max DD: {short_result.metrics['max_total_drawdown_pct']:.2%}")
print(f"Trades: {len(short_result.trades) if short_result.trades is not None else 0}")

if short_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=nas_df.index,
        trades_df=short_result.trades,
        initial_balance=10000
    )
    mc_short = simulate_daily_bootstrap(
        daily_returns=daily_rets,
        rules=cfg.rules,
        initial_balance=10000,
        n_sims=10000,
        max_days=21,
        seed=42
    )
    print(f"MC P(target 21d): {mc_short.p_target_before_dd:.1%}")
    print(f"MC median days: {mc_short.median_days_to_target}")
    short_prob = mc_short.p_target_before_dd
else:
    print("MC: Not eligible")
    short_prob = 0

# Calculate combined probabilities
print("\n" + "=" * 70)
print("COMBINED PROBABILITY ANALYSIS")
print("=" * 70)

if long_prob > 0 and short_prob > 0:
    # Assuming negative correlation (opposite directions)
    # Conservative: assume 0% correlation
    independent = 1 - (1 - long_prob) * (1 - short_prob)
    
    print(f"Account A (LONG only):  {long_prob:.1%}")
    print(f"Account B (SHORT only): {short_prob:.1%}")
    print(f"\nAssuming independent (negative correlation):")
    print(f"P(Either payout) = {independent:.1%}")
    
    # Compare to baseline
    baseline_single = 0.286  # From rolling window
    print(f"\nBaseline (both trade BOTH directions):")
    print(f"Single account: 28.6%")
    print(f"Two accounts (100% correlated): 28.6%")
    
    print(f"\n{'='*70}")
    if independent > baseline_single:
        improvement = independent - baseline_single
        print(f"✅ OPPOSITE DIRECTIONS IS BETTER by {improvement:.1%}")
        print(f"   {independent:.1%} vs {baseline_single:.1%}")
    else:
        decline = baseline_single - independent
        print(f"❌ OPPOSITE DIRECTIONS IS WORSE by {decline:.1%}")
        print(f"   {independent:.1%} vs {baseline_single:.1%}")
else:
    print("❌ One or both directions failed - strategy not viable")

# Also print long/short split
if long_result.trades is not None and len(long_result.trades) > 0:
    print(f"\nLONG trades: {len(long_result.trades)}")
if short_result.trades is not None and len(short_result.trades) > 0:
    print(f"SHORT trades: {len(short_result.trades)}")

# Test BOTH directions for comparison
print("\n" + "=" * 70)
print("NAS100 SHOT - BOTH DIRECTIONS (Best params) [REFERENCE]")
print("=" * 70)

both_params = ShotMomentumParams(**best_params_base, direction="both")
both_shot = ShotMomentum(both_params)
both_feats = both_shot.prepare(nas_df)

both_result = run_backtest(
    nas_df,
    symbol="NAS100",
    timeframe="M5",
    strategy=both_shot,
    features=both_feats,
    engine_cfg=cfg,
    costs=nas_costs
)

print(f"Payout Eligible: {both_result.metrics['payout_eligible']}")
print(f"Profit: {both_result.metrics['profit_pct_at_check']:.2%}")
print(f"Trades: {len(both_result.trades) if both_result.trades is not None else 0}")

if both_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=nas_df.index,
        trades_df=both_result.trades,
        initial_balance=10000
    )
    mc_both = simulate_daily_bootstrap(
        daily_returns=daily_rets,
        rules=cfg.rules,
        initial_balance=10000,
        n_sims=10000,
        max_days=21,
        seed=42
    )
    print(f"MC P(target 21d): {mc_both.p_target_before_dd:.1%}")
