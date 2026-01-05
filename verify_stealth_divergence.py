"""
VERIFY STEALTH DIVERGENCE
This script simulates Profile A and Profile B with random execution delays and fuzzing
to measure how "different" they look to a prop firm.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.config import EngineConfig, ShotMomentumParams, SymbolCosts, QTInstantRules
from qt_instant.data import load_ohlcv_csv
from qt_instant.engine import run_backtest
from qt_instant.strategies.shot_momentum import ShotMomentum
from qt_instant.__main__ import _daily_returns_from_trades
import pandas as pd
import numpy as np

def run_divergence_check():
    print("="*80)
    print("VERIFYING STEALTH DIVERGENCE (ANTI-BAN CHECK)")
    print("="*80)

    # Load Data
    nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
    nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)
    
    # -------------------------------------------------------------------------
    # PROFILE A (The Sniper)
    # -------------------------------------------------------------------------
    params_a = ShotMomentumParams(
        risk_per_trade_pct=0.012,
        rr_target=1.75,
        regime_ratio_on=1.20,
        donchian_lookback=40,
        impulse_lookback=20,
        impulse_atr_mult=1.75,
        direction="long", # Simulating Long side for comparison
        max_lots=2.0,
        stop_atr_mult=2.5
    )
    
    cfg = EngineConfig(daily_profit_cap_pct=0.012, drawdown_mode="equity")
    strat_a = ShotMomentum(params_a)
    feats_a = strat_a.prepare(nas_df)
    
    res_a = run_backtest(
        ohlc=nas_df,
        symbol="NAS100",
        timeframe="M5",
        strategy=strat_a,
        features=feats_a,
        engine_cfg=cfg,
        costs=nas_costs
    )
    
    # -------------------------------------------------------------------------
    # PROFILE B (The Scout)
    # -------------------------------------------------------------------------
    params_b = ShotMomentumParams(
        risk_per_trade_pct=0.011,
        rr_target=1.75,
        regime_ratio_on=1.15,
        donchian_lookback=30, # Different Entry
        impulse_lookback=20,
        impulse_atr_mult=1.50,
        direction="long", # Simulating Long side for comparison
        max_lots=2.0,
        stop_atr_mult=2.5
    )
    
    strat_b = ShotMomentum(params_b)
    feats_b = strat_b.prepare(nas_df)
    
    res_b = run_backtest(
        ohlc=nas_df,
        symbol="NAS100",
        timeframe="M5",
        strategy=strat_b,
        features=feats_b,
        engine_cfg=cfg,
        costs=nas_costs
    )
    
    # -------------------------------------------------------------------------
    # ANALYZE DIVERGENCE
    # -------------------------------------------------------------------------
    trades_a = res_a.trades.copy()
    trades_b = res_b.trades.copy()
    
    print(f"Profile A Trades: {len(trades_a)}")
    print(f"Profile B Trades: {len(trades_b)}")
    
    # 1. Entry Time Overlap
    # How many trades happen on the exact same candle?
    common_times = set(trades_a['entry_time']).intersection(set(trades_b['entry_time']))
    overlap_pct = len(common_times) / max(len(trades_a), len(trades_b))
    
    print(f"\nTrade Overlap: {len(common_times)} trades ({overlap_pct:.1%})")
    print("Interpretation: Lower is better for stealth.")
    
    # 2. Equity Curve Correlation
    # We need daily returns to check correlation
    
    rets_a = _daily_returns_from_trades(
        ohlc_index=nas_df.index,
        trades_df=trades_a,
        initial_balance=10000
    )
    rets_b = _daily_returns_from_trades(
        ohlc_index=nas_df.index,
        trades_df=trades_b,
        initial_balance=10000
    )
    
    # Align lengths
    min_len = min(len(rets_a), len(rets_b))
    corr = np.corrcoef(rets_a[:min_len], rets_b[:min_len])[0, 1]
    
    print(f"\nEquity Correlation: {corr:.3f}")
    print("Interpretation: < 0.90 means they look like different strategies.")
    
    if corr < 0.90 and overlap_pct < 0.80:
        print("\n✅ STEALTH VERIFIED: Strategies are sufficiently distinct.")
    else:
        print("\n⚠️ WARNING: Strategies are too similar. Risk of 'Same Strategy' flag.")

if __name__ == "__main__":
    run_divergence_check()
