"""
VERIFY TIME TO PASS
Analyzes the distribution of "Days to Target" using Monte Carlo simulation.
"""

import sys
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

def run_time_verification():
    print("="*80)
    print("VERIFYING TIME TO PASS (DAYS)")
    print("="*80)

    # Load Data
    nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
    nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)

    # -------------------------------------------------------------------------
    # Account A: LONG ONLY
    # -------------------------------------------------------------------------
    params_a = ShotMomentumParams(
        risk_per_trade_pct=0.01,
        rr_target=1.25,
        regime_ratio_on=1.10,
        donchian_lookback=20,
        impulse_lookback=15,
        impulse_atr_mult=1.50,
        direction="long"
    )
    cfg_a = EngineConfig(daily_profit_cap_pct=0.012)
    strat_a = ShotMomentum(params_a)
    feats_a = strat_a.prepare(nas_df)
    res_a = run_backtest(nas_df, symbol="NAS100", timeframe="M5", strategy=strat_a, features=feats_a, engine_cfg=cfg_a, costs=nas_costs)
    
    if res_a.metrics['payout_eligible']:
        daily_rets_a = _daily_returns_from_trades(ohlc_index=nas_df.index, trades_df=res_a.trades, initial_balance=10000)
        mc_a = simulate_daily_bootstrap(daily_returns=daily_rets_a, rules=cfg_a.rules, initial_balance=10000, n_sims=20000, max_days=60, seed=42)
        
        print(f"\nACCOUNT A (LONG) TIME STATS:")
        print(f"  Median Days: {mc_a.median_days_to_target:.1f}")
        print(f"  Fastest (P25): {mc_a.p25_days_to_target:.1f} days")
        print(f"  Slowest (P75): {mc_a.p75_days_to_target:.1f} days")
        print(f"  Pass Probability: {mc_a.p_target_before_dd:.1%}")

    # -------------------------------------------------------------------------
    # Account B: SHORT ONLY
    # -------------------------------------------------------------------------
    params_b = ShotMomentumParams(
        risk_per_trade_pct=0.01,
        rr_target=1.50,
        regime_ratio_on=1.15,
        donchian_lookback=10,
        impulse_lookback=10,
        impulse_atr_mult=1.25,
        direction="short"
    )
    cfg_b = EngineConfig(daily_profit_cap_pct=0.012)
    strat_b = ShotMomentum(params_b)
    feats_b = strat_b.prepare(nas_df)
    res_b = run_backtest(nas_df, symbol="NAS100", timeframe="M5", strategy=strat_b, features=feats_b, engine_cfg=cfg_b, costs=nas_costs)
    
    if res_b.metrics['payout_eligible']:
        daily_rets_b = _daily_returns_from_trades(ohlc_index=nas_df.index, trades_df=res_b.trades, initial_balance=10000)
        mc_b = simulate_daily_bootstrap(daily_returns=daily_rets_b, rules=cfg_b.rules, initial_balance=10000, n_sims=20000, max_days=60, seed=42)
        
        print(f"\nACCOUNT B (SHORT) TIME STATS:")
        print(f"  Median Days: {mc_b.median_days_to_target:.1f}")
        print(f"  Fastest (P25): {mc_b.p25_days_to_target:.1f} days")
        print(f"  Slowest (P75): {mc_b.p75_days_to_target:.1f} days")
        print(f"  Pass Probability: {mc_b.p_target_before_dd:.1%}")

if __name__ == "__main__":
    run_time_verification()
