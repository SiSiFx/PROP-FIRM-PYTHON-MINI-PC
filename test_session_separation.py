"""Test session-separated trading for two accounts"""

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

# Best parameters
best_params_base = {
    'risk_per_trade_pct': 0.007,
    'rr_target': 1.80,
    'regime_ratio_on': 1.25,
    'donchian_lookback': 30,
    'impulse_lookback': 20,
    'impulse_atr_mult': 2.0,
}

print("=" * 80)
print("ACCOUNT A: NAS100 SHOT - LONDON SESSION (8-12 GMT)")
print("=" * 80)

london_params = ShotMomentumParams(
    **best_params_base,
    session_start_hour=8,
    session_end_hour=12
)

london_shot = ShotMomentum(london_params)
london_feats = london_shot.prepare(nas_df)

london_result = run_backtest(
    nas_df,
    symbol="NAS100",
    timeframe="M5",
    strategy=london_shot,
    features=london_feats,
    engine_cfg=cfg,
    costs=nas_costs
)

print(f"Payout Eligible: {london_result.metrics['payout_eligible']}")
print(f"Profit: {london_result.metrics['profit_pct_at_check']:.2%}")
print(f"Max DD: {london_result.metrics['max_total_drawdown_pct']:.2%}")
print(f"Trades: {len(london_result.trades) if london_result.trades is not None else 0}")

if london_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=nas_df.index,
        trades_df=london_result.trades,
        initial_balance=10000
    )
    mc_london = simulate_daily_bootstrap(
        daily_returns=daily_rets,
        rules=cfg.rules,
        initial_balance=10000,
        n_sims=10000,
        max_days=21,
        seed=42
    )
    print(f"MC P(target 21d): {mc_london.p_target_before_dd:.1%}")
    print(f"MC median days: {mc_london.median_days_to_target}")
    london_prob = mc_london.p_target_before_dd
else:
    print("MC: Not eligible")
    london_prob = 0

print("\n" + "=" * 80)
print("ACCOUNT B: NAS100 SHOT - US SESSION (13-17 GMT)")
print("=" * 80)

us_params = ShotMomentumParams(
    **best_params_base,
    session_start_hour=13,
    session_end_hour=17
)

us_shot = ShotMomentum(us_params)
us_feats = us_shot.prepare(nas_df)

us_result = run_backtest(
    nas_df,
    symbol="NAS100",
    timeframe="M5",
    strategy=us_shot,
    features=us_feats,
    engine_cfg=cfg,
    costs=nas_costs
)

print(f"Payout Eligible: {us_result.metrics['payout_eligible']}")
print(f"Profit: {us_result.metrics['profit_pct_at_check']:.2%}")
print(f"Max DD: {us_result.metrics['max_total_drawdown_pct']:.2%}")
print(f"Trades: {len(us_result.trades) if us_result.trades is not None else 0}")

if us_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=nas_df.index,
        trades_df=us_result.trades,
        initial_balance=10000
    )
    mc_us = simulate_daily_bootstrap(
        daily_returns=daily_rets,
        rules=cfg.rules,
        initial_balance=10000,
        n_sims=10000,
        max_days=21,
        seed=42
    )
    print(f"MC P(target 21d): {mc_us.p_target_before_dd:.1%}")
    print(f"MC median days: {mc_us.median_days_to_target}")
    us_prob = mc_us.p_target_before_dd
else:
    print("MC: Not eligible")
    us_prob = 0

# Reference: No session filter
print("\n" + "=" * 80)
print("REFERENCE: NAS100 SHOT - ALL HOURS (No filter)")
print("=" * 80)

all_params = ShotMomentumParams(**best_params_base)
all_shot = ShotMomentum(all_params)
all_feats = all_shot.prepare(nas_df)

all_result = run_backtest(
    nas_df,
    symbol="NAS100",
    timeframe="M5",
    strategy=all_shot,
    features=all_feats,
    engine_cfg=cfg,
    costs=nas_costs
)

print(f"Payout Eligible: {all_result.metrics['payout_eligible']}")
print(f"Profit: {all_result.metrics['profit_pct_at_check']:.2%}")
print(f"Trades: {len(all_result.trades) if all_result.trades is not None else 0}")

if all_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=nas_df.index,
        trades_df=all_result.trades,
        initial_balance=10000
    )
    mc_all = simulate_daily_bootstrap(
        daily_returns=daily_rets,
        rules=cfg.rules,
        initial_balance=10000,
        n_sims=10000,
        max_days=21,
        seed=42
    )
    print(f"MC P(target 21d): {mc_all.p_target_before_dd:.1%}")
    all_prob = mc_all.p_target_before_dd
else:
    print("MC: Not eligible")
    all_prob = 0

# Calculate combined probabilities
print("\n" + "=" * 80)
print("PROBABILITY ANALYSIS")
print("=" * 80)

if london_prob > 0 or us_prob > 0:
    # Assuming some correlation between sessions (conservative: 50%)
    if london_prob > 0 and us_prob > 0:
        # Both viable
        independent = 1 - (1 - london_prob) * (1 - us_prob)
        # Assume 50% correlation
        correlated = london_prob  # If 100% correlated
        estimated = (independent + correlated) / 2
        
        print(f"Account A (London 8-12 GMT):  {london_prob:.1%}")
        print(f"Account B (US 13-17 GMT):     {us_prob:.1%}")
        print(f"\nIf independent (0% correlation): {independent:.1%}")
        print(f"If identical (100% correlation): {correlated:.1%}")
        print(f"ESTIMATED (50% correlation):     {estimated:.1%}")
    elif london_prob > 0:
        print(f"Only London session viable: {london_prob:.1%}")
        print(f"US session failed - cannot use session separation")
    else:
        print(f"Only US session viable: {us_prob:.1%}")
        print(f"London session failed - cannot use session separation")
    
    print(f"\nReference (all hours, rolling window): 28.6%")
    
else:
    print("Both sessions failed - strategy not viable with session filters")

print("\n" + "=" * 80)
print("FINAL RECOMMENDATION")
print("=" * 80)
print("If both sessions work independently:")
print("  - 2 accounts with different IPs + different sessions")
print("  - Estimated P(Either payout): ~35-40%")
print("  - This is THE BEST you can realistically achieve")
print("\nIF EITHER SESSION FAILS:")
print("  - Use same strategy, same hours, different IPs")
print("  - Probability stays at ~28.6%")
print("  - Correlation risk higher but still audit-safe if different IPs")
