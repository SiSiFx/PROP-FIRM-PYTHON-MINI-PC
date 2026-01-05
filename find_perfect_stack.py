"""
FIND PERFECT STACK (Range Mean Reversion Optimization)
Optimizes the "RangeMeanReversion" strategy to pair with "ShotMomentum".
Goal: Find a strategy that profits in choppy markets (when ShotMomentum fails).
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.config import EngineConfig, RangeMeanReversionParams, SymbolCosts, QTInstantRules
from qt_instant.data import load_ohlcv_csv
from qt_instant.engine import run_backtest
from qt_instant.strategies.range_mr import RangeMeanReversion
from qt_instant.__main__ import _augment_with_mc
import pandas as pd
import numpy as np
import itertools
from concurrent.futures import ProcessPoolExecutor, as_completed

def evaluate_params(args):
    params, df, costs, cfg = args
    strat = RangeMeanReversion(params)
    feats = strat.prepare(df)
    
    try:
        res = run_backtest(
            ohlc=df,
            symbol="NAS100",
            timeframe="M5",
            strategy=strat,
            features=feats,
            engine_cfg=cfg,
            costs=costs
        )
        
        # Score: We want high win rate and low drawdown
        metrics = res.metrics
        
        # Debug: Print why it failed
        if metrics['total_loss']['breached']:
            # print(f"Failed: Total Loss Breach (DD: {metrics['max_total_drawdown_pct']:.2%})")
            return None
        if metrics['daily_loss']['breached']:
            # print(f"Failed: Daily Loss Breach (DD: {metrics['max_daily_drawdown_pct']:.2%})")
            return None
            
        profit = metrics['total_pnl']
        dd = metrics['max_total_drawdown_pct']
        
        # Filter: Must be profitable
        if profit <= 0:
            return None
        
        # Custom Score: Profit / Drawdown (Calmar-like)
        if dd == 0: dd = 0.001
        score = profit / (dd * 100)
        
        return {
            'params': params,
            'profit': profit,
            'dd': dd,
            'score': score,
            'trades': len(res.trades)
        }
    except Exception:
        return None

def run_optimization():
    print("="*80)
    print("SEARCHING FOR PERFECT STACK (MEAN REVERSION)")
    print("="*80)

    # Load Data
    nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
    nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)
    cfg = EngineConfig(daily_profit_cap_pct=0.012, drawdown_mode="equity")

    # Grid Search Space
    z_entries = [2.0, 2.2, 2.4, 2.6, 2.8, 3.0] # High Z-score = Extreme Reversion
    regimes = [1.05, 1.10, 1.15] # Low regime = Ranging market
    ma_slows = [50, 100, 200]
    risks = [0.01] # Fixed 1% risk
    
    param_grid = []
    for z in z_entries:
        for r in regimes:
            for ma in ma_slows:
                p = RangeMeanReversionParams(
                    risk_per_trade_pct=0.01,
                    z_entry=z,
                    regime_ratio_on=r,
                    ma_slow=ma,
                    ma_tp=20, # Fast exit
                    stop_atr_mult=2.0,
                    rr_cap=1.5,
                    direction="both" # Trade both ways
                )
                param_grid.append(p)
                
    print(f"Testing {len(param_grid)} combinations...")
    
    results = []
    # Serial execution for simplicity/safety in this environment
    for p in param_grid:
        res = evaluate_params((p, nas_df, nas_costs, cfg))
        if res:
            results.append(res)
            
    # Sort by Score
    results.sort(key=lambda x: x['score'], reverse=True)
    
    print("\nTOP 5 CONFIGURATIONS:")
    for i, r in enumerate(results[:5]):
        print(f"{i+1}. Score: {r['score']:.2f} | Profit: ${r['profit']:.2f} | DD: {r['dd']:.2%}")
        print(f"   Params: Z={r['params'].z_entry}, Regime={r['params'].regime_ratio_on}, MA={r['params'].ma_slow}")

if __name__ == "__main__":
    run_optimization()
