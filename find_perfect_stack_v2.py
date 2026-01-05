"""
FIND PERFECT STACK V2 (Uncorrelated Trend Optimization)
Goal: Find a ShotMomentum configuration that is profitable but has LOW correlation with Profile A.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.config import EngineConfig, ShotMomentumParams, SymbolCosts
from qt_instant.data import load_ohlcv_csv
from qt_instant.engine import run_backtest
from qt_instant.strategies.shot_momentum import ShotMomentum
from qt_instant.__main__ import _daily_returns_from_trades
import pandas as pd
import numpy as np

def run_optimization():
    print("="*80)
    print("SEARCHING FOR PERFECT STACK (UNCORRELATED TREND)")
    print("="*80)

    # Load Data
    nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
    nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)
    cfg = EngineConfig(daily_profit_cap_pct=0.012, drawdown_mode="equity")

    # 1. Run Profile A (Baseline)
    params_a = ShotMomentumParams(
        risk_per_trade_pct=0.012,
        rr_target=1.75,
        regime_ratio_on=1.20,
        donchian_lookback=40,
        impulse_lookback=20,
        impulse_atr_mult=1.75,
        direction="both",
        max_lots=2.0,
        stop_atr_mult=2.5
    )
    strat_a = ShotMomentum(params_a)
    feats_a = strat_a.prepare(nas_df)
    res_a = run_backtest(nas_df, symbol="NAS100", timeframe="M5", strategy=strat_a, features=feats_a, engine_cfg=cfg, costs=nas_costs)
    rets_a = _daily_returns_from_trades(ohlc_index=nas_df.index, trades_df=res_a.trades, initial_balance=10000)
    
    profit_a = res_a.metrics['balance_at_check'] - res_a.metrics['initial_balance']
    print(f"Profile A Profit: ${profit_a:.2f}")

    # 2. Search for Profile B
    # We want something FASTER or SLOWER
    donchians = [10, 20, 60, 80] # Very fast or very slow
    impulses = [10, 30]
    regimes = [1.05, 1.30]
    
    results = []
    
    for d in donchians:
        for i in impulses:
            for r in regimes:
                params_b = ShotMomentumParams(
                    risk_per_trade_pct=0.012,
                    rr_target=1.75,
                    regime_ratio_on=r,
                    donchian_lookback=d,
                    impulse_lookback=i,
                    impulse_atr_mult=1.75,
                    direction="both",
                    max_lots=2.0,
                    stop_atr_mult=2.5
                )
                
                strat_b = ShotMomentum(params_b)
                feats_b = strat_b.prepare(nas_df)
                res_b = run_backtest(nas_df, symbol="NAS100", timeframe="M5", strategy=strat_b, features=feats_b, engine_cfg=cfg, costs=nas_costs)
                
                metrics = res_b.metrics
                profit_b = metrics['balance_at_check'] - metrics['initial_balance']
                
                if metrics['total_loss']['breached'] or metrics['daily_loss']['breached'] or profit_b <= 0:
                    continue
                    
                # Calculate Correlation
                rets_b = _daily_returns_from_trades(ohlc_index=nas_df.index, trades_df=res_b.trades, initial_balance=10000)
                min_len = min(len(rets_a), len(rets_b))
                if min_len < 5: continue
                
                corr = np.corrcoef(rets_a[:min_len], rets_b[:min_len])[0, 1]
                
                results.append({
                    'params': params_b,
                    'profit': profit_b,
                    'corr': corr,
                    'trades': len(res_b.trades)
                })

    # Sort by Lowest Correlation
    results.sort(key=lambda x: x['corr'])
    
    print("\nTOP 5 UNCORRELATED STRATEGIES:")
    for i, r in enumerate(results[:5]):
        print(f"{i+1}. Correlation: {r['corr']:.2f} | Profit: ${r['profit']:.2f} | Trades: {r['trades']}")
        print(f"   Params: Donchian={r['params'].donchian_lookback}, Impulse={r['params'].impulse_lookback}, Regime={r['params'].regime_ratio_on}")

if __name__ == "__main__":
    run_optimization()
