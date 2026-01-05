"""Find best LONG strategy to pair with XAUUSD SHOT SHORT"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.config import (
    EngineConfig, ShotMomentumParams, SymbolCosts
)
from qt_instant.data import load_ohlcv_csv
from qt_instant.engine import run_backtest
from qt_instant.strategies.shot_momentum import ShotMomentum
from qt_instant.montecarlo import simulate_daily_bootstrap
from qt_instant.__main__ import _daily_returns_from_trades

cfg = EngineConfig(daily_profit_cap_pct=0.01)

# Test NAS100 SHOT LONG ONLY
print("=" * 60)
print("NAS100 SHOT - LONG ONLY")
print("=" * 60)

nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df

nas_params = ShotMomentumParams(
    risk_per_trade_pct=0.006,
    rr_target=2.0,
    regime_ratio_on=1.25,
    donchian_lookback=40,
    impulse_lookback=30,
    impulse_atr_mult=1.25,
    direction="long"
)

nas_shot = ShotMomentum(nas_params)
nas_feats = nas_shot.prepare(nas_df)
nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)

nas_result = run_backtest(
    nas_df,
    symbol="NAS100",
    timeframe="M5",
    strategy=nas_shot,
    features=nas_feats,
    engine_cfg=cfg,
    costs=nas_costs
)

print(f"Payout Eligible: {nas_result.metrics['payout_eligible']}")
print(f"Profit: {nas_result.metrics['profit_pct_at_check']:.2%}")
print(f"Trades: {len(nas_result.trades) if nas_result.trades is not None else 0}")

if nas_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=nas_df.index,
        trades_df=nas_result.trades,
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
    print(f"MC P(target 21d): {mc.p_target_before_dd:.2%}")
    print(f"MC median days: {mc.median_days_to_target}")
    nas_prob = mc.p_target_before_dd
else:
    print("MC: Not eligible")
    nas_prob = 0

# Test XAUUSD SHOT LONG ONLY
print("\n" + "=" * 60)
print("XAUUSD SHOT - LONG ONLY")
print("=" * 60)

xau_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\XAUUSD_M5.csv", "XAUUSD", "M5").df

xau_long_params = ShotMomentumParams(
    risk_per_trade_pct=0.006,
    rr_target=2.25,
    regime_ratio_on=1.40,
    donchian_lookback=30,
    impulse_lookback=10,
    impulse_atr_mult=2.0,
    direction="long"
)

xau_long_shot = ShotMomentum(xau_long_params)
xau_long_feats = xau_long_shot.prepare(xau_df)
xau_costs = SymbolCosts(spread=0.20, commission_per_side=2.0)

xau_long_result = run_backtest(
    xau_df,
    symbol="XAUUSD",
    timeframe="M5",
    strategy=xau_long_shot,
    features=xau_long_feats,
    engine_cfg=cfg,
    costs=xau_costs
)

print(f"Payout Eligible: {xau_long_result.metrics['payout_eligible']}")
print(f"Profit: {xau_long_result.metrics['profit_pct_at_check']:.2%}")
print(f"Trades: {len(xau_long_result.trades) if xau_long_result.trades is not None else 0}")

if xau_long_result.metrics['payout_eligible']:
    daily_rets = _daily_returns_from_trades(
        ohlc_index=xau_df.index,
        trades_df=xau_long_result.trades,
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
    print(f"MC P(target 21d): {mc.p_target_before_dd:.2%}")
    print(f"MC median days: {mc.median_days_to_target}")
    xau_long_prob = mc.p_target_before_dd
else:
    print("MC: Not eligible")
    xau_long_prob = 0

# XAUUSD SHORT (already tested, use 3.12%)
xau_short_prob = 0.0312

print("\n" + "=" * 60)
print("BEST COMBINATIONS")
print("=" * 60)

# Combo 1: NAS100 LONG + XAUUSD SHORT
if nas_prob > 0:
    combo1 = 1 - (1 - nas_prob) * (1 - xau_short_prob)
    print(f"NAS100 SHOT LONG ({nas_prob:.1%}) + XAUUSD SHOT SHORT (3.1%)")
    print(f"  P(Either payout) = {combo1:.1%}")

# Combo 2: XAUUSD LONG + XAUUSD SHORT (same instrument, opposite)
if xau_long_prob > 0:
    combo2 = 1 - (1 - xau_long_prob) * (1 - xau_short_prob)
    print(f"\nXAUUSD SHOT LONG ({xau_long_prob:.1%}) + XAUUSD SHOT SHORT (3.1%)")
    print(f"  P(Either payout) = {combo2:.1%}")
    print(f"  ⚠️ SAME INSTRUMENT - May trigger correlation flags")

# Combo 3: NAS100 BOTH directions (baseline)
print(f"\nNAS100 SHOT BOTH (35.6%) + NAS100 SHOT BOTH (35.6%) [BASELINE]")
print(f"  P(Either payout) = 58.5%")
