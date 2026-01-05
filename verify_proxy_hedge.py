"""
VERIFY PROXY HEDGE (EURUSD + USDJPY)
Tests the "Stealth Level 2" configuration:
- Account A: Long EURUSD
- Account B: Long USDJPY
Hypothesis: Negative correlation (-0.63) provides a hedge on USD volatility.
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

def run_proxy_verification():
    print("="*80)
    print("VERIFYING PROXY HEDGE: EURUSD (LONG) + USDJPY (LONG)")
    print("="*80)

    # Load Data
    eur_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\EURUSD_M5.csv", "EURUSD", "M5").df
    jpy_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\USDJPY_M5.csv", "USDJPY", "M5").df
    
    # Forex Costs (Approximate)
    # Spread: 1.0 pip (0.00010) -> 0.00010 price units
    # Comm: $2.0 per lot -> approx 0.2 pips
    costs = SymbolCosts(spread=0.00010, commission_per_side=2.0) 

    # -------------------------------------------------------------------------
    # Account A: EURUSD LONG
    # -------------------------------------------------------------------------
    # Using slightly adjusted params for Forex (lower vol than NAS100)
    params_a = ShotMomentumParams(
        risk_per_trade_pct=0.01,
        rr_target=1.5,
        regime_ratio_on=1.05, # Lower threshold for Forex
        donchian_lookback=20,
        impulse_lookback=20,
        impulse_atr_mult=1.2, # Lower impulse for Forex
        direction="long"
    )
    cfg_a = EngineConfig(daily_profit_cap_pct=0.012)
    strat_a = ShotMomentum(params_a)
    feats_a = strat_a.prepare(eur_df)
    res_a = run_backtest(eur_df, symbol="EURUSD", timeframe="M5", strategy=strat_a, features=feats_a, engine_cfg=cfg_a, costs=costs)
    
    prob_a = 0.0
    if res_a.metrics['payout_eligible']:
        daily_rets_a = _daily_returns_from_trades(ohlc_index=eur_df.index, trades_df=res_a.trades, initial_balance=10000)
        mc_a = simulate_daily_bootstrap(daily_returns=daily_rets_a, rules=cfg_a.rules, initial_balance=10000, n_sims=20000, max_days=60, seed=42)
        prob_a = mc_a.p_target_before_dd
        print(f"\nACCOUNT A (EURUSD LONG):")
        print(f"  Trades: {len(res_a.trades)}")
        print(f"  Win Rate: {res_a.metrics['win_rate']:.1%}")
        print(f"  Pass Probability: {prob_a:.1%}")
    else:
        print("\nACCOUNT A (EURUSD LONG): FAILED ELIGIBILITY")

    # -------------------------------------------------------------------------
    # Account B: USDJPY LONG
    # -------------------------------------------------------------------------
    params_b = ShotMomentumParams(
        risk_per_trade_pct=0.01,
        rr_target=1.5,
        regime_ratio_on=1.05,
        donchian_lookback=20,
        impulse_lookback=20,
        impulse_atr_mult=1.2,
        direction="long"
    )
    cfg_b = EngineConfig(daily_profit_cap_pct=0.012)
    strat_b = ShotMomentum(params_b)
    feats_b = strat_b.prepare(jpy_df)
    res_b = run_backtest(jpy_df, symbol="USDJPY", timeframe="M5", strategy=strat_b, features=feats_b, engine_cfg=cfg_b, costs=costs)
    
    prob_b = 0.0
    if res_b.metrics['payout_eligible']:
        daily_rets_b = _daily_returns_from_trades(ohlc_index=jpy_df.index, trades_df=res_b.trades, initial_balance=10000)
        mc_b = simulate_daily_bootstrap(daily_returns=daily_rets_b, rules=cfg_b.rules, initial_balance=10000, n_sims=20000, max_days=60, seed=42)
        prob_b = mc_b.p_target_before_dd
        print(f"\nACCOUNT B (USDJPY LONG):")
        print(f"  Trades: {len(res_b.trades)}")
        print(f"  Win Rate: {res_b.metrics['win_rate']:.1%}")
        print(f"  Pass Probability: {prob_b:.1%}")
    else:
        print("\nACCOUNT B (USDJPY LONG): FAILED ELIGIBILITY")

    # -------------------------------------------------------------------------
    # Combined Probability
    # -------------------------------------------------------------------------
    # Assuming -0.63 correlation reduces simultaneous failures
    # P(At least one pass) = 1 - P(Fail A)*P(Fail B)
    # But since they are negatively correlated, if A fails (USD strong?), B might win.
    # We will use the standard formula for now as a baseline.
    
    p_fail_a = 1.0 - prob_a
    p_fail_b = 1.0 - prob_b
    
    # With negative correlation, failures are LESS likely to happen together?
    # Actually, if A wins (USD Weak), B loses (USD Weak).
    # So they are somewhat mutually exclusive for "Big Wins".
    # This might actually LOWER the combined probability compared to uncorrelated.
    # Let's see the raw numbers first.
    
    combined_prob = 1.0 - (p_fail_a * p_fail_b)
    
    print(f"\nCOMBINED PROBABILITY (Estimated): {combined_prob:.1%}")

if __name__ == "__main__":
    run_proxy_verification()
