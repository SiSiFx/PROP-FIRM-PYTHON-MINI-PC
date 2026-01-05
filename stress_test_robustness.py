"""
STRESS TEST: ROBUSTNESS CHECK
Verifies if the strategy survives poor data feeds (High Spread + Slippage).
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

def run_stress_test():
    print("="*80)
    print("STRESS TEST: DATA FEED ROBUSTNESS")
    print("="*80)

    # Load Data
    print("Loading NAS100 data...")
    nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
    
    # Scenarios
    # Slippage is modeled as extra spread (1.0 slippage = 1.0 point worse fill = equivalent to +1.0 spread)
    scenarios = [
        {"name": "BASELINE    ", "spread": 1.2, "slippage": 0.0},
        {"name": "BAD FEED    ", "spread": 2.5, "slippage": 0.5}, # Eff spread = 2.5 + 0.5*2? Or just add to spread? 
                                                                  # Usually slippage is per execution. Entry+Exit = 2 execs.
                                                                  # So 0.5 slippage/order = 1.0 total cost.
                                                                  # We will add (slippage * 2) to spread to model total round-trip cost increase.
        {"name": "WORST CASE  ", "spread": 4.0, "slippage": 1.0},
    ]

    for scen in scenarios:
        name = scen['name']
        base_spread = scen['spread']
        slip = scen['slippage']
        
        # Effective spread = Base Spread + (Slippage * 2)
        # Because spread is paid once (entry or exit depending on order type, but captures the bid-ask width),
        # and slippage makes both entry and exit worse.
        # Actually, simpler: Cost = Spread + Commission.
        # We will just increase the 'spread' parameter passed to the engine to cover both.
        effective_spread = base_spread + (slip * 2)
        
        costs = SymbolCosts(spread=effective_spread, commission_per_side=2.0)
        
        print(f"\nTesting {name} | Spread: {base_spread} | Slippage: {slip} | Eff. Cost: {effective_spread}")
        
        # ---------------------------------------------------------------------
        # Account A (Long)
        # ---------------------------------------------------------------------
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
        res_a = run_backtest(nas_df, symbol="NAS100", timeframe="M5", strategy=strat_a, features=feats_a, engine_cfg=cfg_a, costs=costs)
        
        prob_a = 0.0
        if res_a.metrics['payout_eligible']:
            daily_rets_a = _daily_returns_from_trades(ohlc_index=nas_df.index, trades_df=res_a.trades, initial_balance=10000)
            mc_a = simulate_daily_bootstrap(daily_returns=daily_rets_a, rules=cfg_a.rules, initial_balance=10000, n_sims=5000, max_days=21, seed=42)
            prob_a = mc_a.p_target_before_dd

        # ---------------------------------------------------------------------
        # Account B (Short)
        # ---------------------------------------------------------------------
        params_b = ShotMomentumParams(
            risk_per_trade_pct=0.01,
            rr_target=1.50,
            regime_ratio_on=1.15,
            donchian_lookback=10,
            impulse_lookback=10,
            impulse_atr_mult=1.25,
            direction="short"
        )
        cfg_b = EngineConfig(daily_profit_cap_pct=0.02)
        strat_b = ShotMomentum(params_b)
        feats_b = strat_b.prepare(nas_df)
        res_b = run_backtest(nas_df, symbol="NAS100", timeframe="M5", strategy=strat_b, features=feats_b, engine_cfg=cfg_b, costs=costs)
        
        prob_b = 0.0
        if res_b.metrics['payout_eligible']:
            daily_rets_b = _daily_returns_from_trades(ohlc_index=nas_df.index, trades_df=res_b.trades, initial_balance=10000)
            mc_b = simulate_daily_bootstrap(daily_returns=daily_rets_b, rules=cfg_b.rules, initial_balance=10000, n_sims=5000, max_days=21, seed=42)
            prob_b = mc_b.p_target_before_dd

        # ---------------------------------------------------------------------
        # Combined
        # ---------------------------------------------------------------------
        combined = prob_a + prob_b - 0.70 * prob_a * prob_b
        print(f"  Long: {prob_a:.1%} | Short: {prob_b:.1%} | COMBINED: {combined:.1%}")
        
        if combined > 0.80:
            print("  [PASS] Strategy remains highly profitable.")
        elif combined > 0.50:
            print("  [WARN] Strategy degraded but viable.")
        else:
            print("  [FAIL] Strategy failed under stress.")

if __name__ == "__main__":
    run_stress_test()
