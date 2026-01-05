"""
VERIFY TURBO MODE
Can we pass in < 13 days without blowing up?
Testing Risk=1.35% and Looser Filters.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.config import EngineConfig, ShotMomentumParams, SymbolCosts, QTInstantRules
from qt_instant.data import load_ohlcv_csv
from qt_instant.engine import run_backtest
from qt_instant.strategies.shot_momentum import ShotMomentum
from qt_instant.__main__ import _augment_with_mc
import pandas as pd
import numpy as np

def run_turbo_check():
    print("="*80)
    print("VERIFYING TURBO MODE (SPEED RUN)")
    print("="*80)

    # Load Data
    nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
    nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)
    
    # -------------------------------------------------------------------------
    # TURBO PARAMS (Aggressive)
    # -------------------------------------------------------------------------
    # We increase risk to 1.35% (2 losses = 2.7%, leaving 0.3% buffer)
    # We lower regime filter to get more trades
    params_turbo = ShotMomentumParams(
        risk_per_trade_pct=0.0135,
        rr_target=1.75,
        regime_ratio_on=1.10, # Looser than 1.20
        donchian_lookback=30, # Faster entry
        impulse_lookback=20,
        impulse_atr_mult=1.50,
        direction="long", 
        max_lots=2.0,
        stop_atr_mult=2.5
    )
    
    cfg = EngineConfig(daily_profit_cap_pct=0.05, drawdown_mode="equity") # Cap at 5% (Target) to measure speed
    strat = ShotMomentum(params_turbo)
    feats = strat.prepare(nas_df)
    
    res = run_backtest(
        ohlc=nas_df,
        symbol="NAS100",
        timeframe="M5",
        strategy=strat,
        features=feats,
        engine_cfg=cfg,
        costs=nas_costs
    )
    
    # Run Monte Carlo to check Time-to-Pass
    print("Running 10,000 Simulations...")
    res_mc = _augment_with_mc(
        result=res,
        ohlc_index=nas_df.index,
        n_sims=10000,
        seed=42,
        max_days=60
    )
    
    mc = res_mc.metrics['montecarlo']
    
    print("\nTURBO MODE RESULTS:")
    print(f"Pass Probability: {mc['p_target_before_dd']:.1%}")
    print(f"Median Days to Pass: {mc['median_days_to_target']}")
    print(f"Fastest (Top 25%): {mc['p25_days_to_target']} Days")
    
    if mc['median_days_to_target'] <= 13:
        print("\n✅ SUCCESS: Median time is under 13 days!")
    else:
        print(f"\n❌ FAIL: Median time is {mc['median_days_to_target']} days (Target: 13)")

if __name__ == "__main__":
    run_turbo_check()
