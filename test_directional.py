"""Test directional strategies: EURUSD SHOT LONG + XAUUSD RANGE SHORT"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.config import (
    EngineConfig, ShotMomentumParams, RangeMeanReversionParams, SymbolCosts
)
from qt_instant.data import load_ohlcv_csv
from qt_instant.engine import run_backtest
from qt_instant.strategies.shot_momentum import ShotMomentum
from qt_instant.strategies.range_mr import RangeMeanReversion
from qt_instant.montecarlo import simulate_daily_bootstrap
from qt_instant.__main__ import _daily_returns_from_trades

# Test 1: EURUSD SHOT LONG ONLY
print("=" * 60)
print("TEST 1: EURUSD SHOT - LONG ONLY (buy breakouts)")
print("=" * 60)

eurusd_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\EURUSD_M5.csv", "EURUSD", "M5").df

shot_params = ShotMomentumParams(
    risk_per_trade_pct=0.007,
    rr_target=1.80,
    regime_ratio_on=1.60,
    donchian_lookback=55,
    impulse_lookback=10,
    impulse_atr_mult=2.0,
    direction="long"  # LONG ONLY
)

shot = ShotMomentum(shot_params)
shot_feats = shot.prepare(eurusd_df)

costs = SymbolCosts(spread=0.00008, commission_per_side=2.0)  # 0.8 pips
cfg = EngineConfig(daily_profit_cap_pct=0.01)

eurusd_result = run_backtest(
    eurusd_df,
    symbol="EURUSD",
    timeframe="M5",
    strategy=shot,
    features=shot_feats,
    engine_cfg=cfg,
    costs=costs
)

print(f"Payout Eligible: {eurusd_result.metrics['payout_eligible']}")
print(f"Profit: {eurusd_result.metrics['profit_pct_at_check']:.2%}")
print(f"Max DD: {eurusd_result.metrics['max_total_drawdown_pct']:.2%}")
print(f"Trades: {len(eurusd_result.trades) if eurusd_result.trades is not None else 0}")

# Monte Carlo
if eurusd_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=eurusd_df.index,
        trades_df=eurusd_result.trades,
        initial_balance=10000
    )
    mc = simulate_daily_bootstrap(
        daily_returns=daily_rets,
        rules=cfg.rules,
        initial_balance=10000,
        n_sims=10000,
        max_days=21,
        seed=42
    )
    print(f"MC P(target): {mc.p_target_before_dd:.2%}")
    print(f"MC median days: {mc.median_days_to_target}")
else:
    print("MC: Not eligible for payout")

# Test 2: XAUUSD RANGE SHORT ONLY
print("\n" + "=" * 60)
print("TEST 2: XAUUSD RANGE - SHORT ONLY (sell mean reversion)")
print("=" * 60)

xau_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\XAUUSD_M5.csv", "XAUUSD", "M5").df

range_params = RangeMeanReversionParams(
    risk_per_trade_pct=0.004,
    z_entry=2.0,
    regime_ratio_on=1.10,
    rr_cap=1.25,
    direction="short"  # SHORT ONLY
)

range_strat = RangeMeanReversion(range_params)
range_feats = range_strat.prepare(xau_df)

xau_costs = SymbolCosts(spread=0.20, commission_per_side=2.0)

xau_result = run_backtest(
    xau_df,
    symbol="XAUUSD",
    timeframe="M5",
    strategy=range_strat,
    features=range_feats,
    engine_cfg=cfg,
    costs=xau_costs
)

print(f"Payout Eligible: {xau_result.metrics['payout_eligible']}")
print(f"Profit: {xau_result.metrics['profit_pct_at_check']:.2%}")
print(f"Max DD: {xau_result.metrics['max_total_drawdown_pct']:.2%}")
print(f"Trades: {len(xau_result.trades) if xau_result.trades is not None else 0}")

if xau_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=xau_df.index,
        trades_df=xau_result.trades,
        initial_balance=10000
    )
    mc = simulate_daily_bootstrap(
        daily_returns=daily_rets,
        rules=cfg.rules,
        initial_balance=10000,
        n_sims=10000,
        max_days=21,
        seed=42
    )
    print(f"MC P(target): {mc.p_target_before_dd:.2%}")
    print(f"MC median days: {mc.median_days_to_target}")
else:
    print("MC: Not eligible for payout")

# Test 3: Both SHOT but opposite directions
print("\n" + "=" * 60)
print("TEST 3: EURUSD SHOT LONG + XAUUSD SHOT SHORT")
print("=" * 60)

xau_shot_params = ShotMomentumParams(
    risk_per_trade_pct=0.006,
    rr_target=2.25,
    regime_ratio_on=1.40,
    donchian_lookback=30,
    impulse_lookback=10,
    impulse_atr_mult=2.0,
    direction="short"  # SHORT ONLY
)

xau_shot = ShotMomentum(xau_shot_params)
xau_shot_feats = xau_shot.prepare(xau_df)

xau_shot_result = run_backtest(
    xau_df,
    symbol="XAUUSD",
    timeframe="M5",
    strategy=xau_shot,
    features=xau_shot_feats,
    engine_cfg=cfg,
    costs=xau_costs
)

print(f"XAUUSD SHOT SHORT - Payout Eligible: {xau_shot_result.metrics['payout_eligible']}")
print(f"XAUUSD SHOT SHORT - Profit: {xau_shot_result.metrics['profit_pct_at_check']:.2%}")
print(f"XAUUSD SHOT SHORT - Trades: {len(xau_shot_result.trades) if xau_shot_result.trades is not None else 0}")

if xau_shot_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=xau_df.index,
        trades_df=xau_shot_result.trades,
        initial_balance=10000
    )
    mc = simulate_daily_bootstrap(
        daily_returns=daily_rets,
        rules=cfg.rules,
        initial_balance=10000,
        n_sims=10000,
        max_days=21,
        seed=42
    )
    print(f"MC P(target): {mc.p_target_before_dd:.2%}")
else:
    print("MC: Not eligible")

print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)
print(f"EURUSD SHOT LONG:   {eurusd_result.metrics['payout_eligible']}")
print(f"XAUUSD RANGE SHORT: {xau_result.metrics['payout_eligible']}")
print(f"XAUUSD SHOT SHORT:  {xau_shot_result.metrics['payout_eligible']}")
