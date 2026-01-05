"""
Verify NAS100 Dual Account Strategy (CHEAT CODE EDITION)
Runs backtests for both Account A (Long) and Account B (Short) using the CHEAT CODE parameters.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.config import EngineConfig, ShotMomentumParams, SymbolCosts, QTInstantRules
from qt_instant.data import load_ohlcv_csv
from qt_instant.engine import run_backtest
from qt_instant.strategies.shot_momentum import ShotMomentum
from qt_instant.montecarlo import simulate_daily_bootstrap
from qt_instant.__main__ import _daily_returns_from_trades
import pandas as pd
import numpy as np

def run_verification():
    print("="*80)
    print("VERIFYING NAS100 CHEAT CODE STRATEGY")
    print("="*80)

    # Load Data
    print("Loading NAS100 data...")
    nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
    
    # Common Costs
    nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)

    # -------------------------------------------------------------------------
    # Account A: LONG ONLY (LARK 1-STAGE - FASTEST)
    # -------------------------------------------------------------------------
    print("\n" + "-"*40)
    print("ACCOUNT A: LONG ONLY")
    print("-"*40)
    
    params_a = ShotMomentumParams(
        risk_per_trade_pct=0.012,    # 1.2% Risk (Optimized)
        rr_target=1.75,              # 1.75 RR
        regime_ratio_on=1.20,        # > 1.20
        donchian_lookback=40,        # 40 bars
        impulse_lookback=20,         # 20 bars
        impulse_atr_mult=1.75,       # 1.75x ATR
        direction="long",            # LONG ONLY
        max_lots=2.0,                # 2.0 Lot Limit
        stop_atr_mult=2.5,           # WIDE STOP
        max_trades_per_day=None
    )
    
    # QT Instant Rules: 3% Daily DD, 6% Max DD, 1.2% Daily Cap
    cfg_a = EngineConfig(
        daily_profit_cap_pct=0.012,  # 1.2% Daily Cap
        drawdown_mode="equity",      # EQUITY BASED (QT Instant)
        rules=QTInstantRules(
            daily_loss_max_pct=0.03,  # 3% Daily DD
            total_loss_max_pct=0.06,  # 6% Max DD
            profit_target_pct=0.10,   # 10% Target
            min_trading_days=0,       # No Min Days
            max_risk_per_trade_pct=None
        )
    )
    
    strat_a = ShotMomentum(params_a)
    feats_a = strat_a.prepare(nas_df)
    
    res_a = run_backtest(
        nas_df,
        symbol="NAS100",
        timeframe="M5",
        strategy=strat_a,
        features=feats_a,
        engine_cfg=cfg_a,
        costs=nas_costs
    )
    
    print(f"Trades: {len(res_a.trades) if res_a.trades is not None else 0}")
    print(f"Profit: {res_a.metrics['profit_pct_at_check']:.2%}")
    print(f"Max DD: {res_a.metrics['max_total_drawdown_pct']:.2%}")
    print(f"Payout Eligible: {res_a.metrics['payout_eligible']}")
    
    prob_a = 0.0
    if res_a.metrics['payout_eligible']:
        daily_rets_a = _daily_returns_from_trades(
            ohlc_index=nas_df.index,
            trades_df=res_a.trades,
            initial_balance=10000
        )
        mc_a = simulate_daily_bootstrap(
            daily_returns=daily_rets_a,
            rules=cfg_a.rules,
            initial_balance=10000,
            n_sims=10000,
            max_days=30, # 30 Days (Speed Test)
            seed=42
        )
        prob_a = mc_a.p_target_before_dd
        print(f"MC Probability: {prob_a:.1%}")
    else:
        # Force run for probability check
        daily_rets_a = _daily_returns_from_trades(
            ohlc_index=nas_df.index,
            trades_df=res_a.trades,
            initial_balance=10000
        )
        mc_a = simulate_daily_bootstrap(
            daily_returns=daily_rets_a,
            rules=cfg_a.rules,
            initial_balance=10000,
            n_sims=10000,
            max_days=30,
            seed=42
        )
        prob_a = mc_a.p_target_before_dd
        print(f"MC Probability (Force Run): {prob_a:.1%}")

    # -------------------------------------------------------------------------
    # Account B: SHORT ONLY (LARK 1-STAGE - FASTEST)
    # -------------------------------------------------------------------------
    print("\n" + "-"*40)
    print("ACCOUNT B: SHORT ONLY")
    print("-"*40)
    
    params_b = ShotMomentumParams(
        risk_per_trade_pct=0.011,    # 1.1% Risk (Variant)
        rr_target=2.0,               # 2.0 RR
        regime_ratio_on=1.10,        # > 1.10 (Stricter than A)
        donchian_lookback=30,        # 30 bars (Faster)
        impulse_lookback=20,         # 20 bars
        impulse_atr_mult=2.0,        # 2.0x ATR
        direction="short",           # SHORT ONLY
        max_lots=2.0,                # 2.0 Lot Limit
        stop_atr_mult=2.5,           # WIDE STOP
        max_trades_per_day=None
    )
    
    cfg_b = EngineConfig(
        daily_profit_cap_pct=0.012,
        drawdown_mode="equity",      # EQUITY BASED
        rules=QTInstantRules(
            daily_loss_max_pct=0.03,
            total_loss_max_pct=0.06,
            profit_target_pct=0.10,
            min_trading_days=0,
            max_risk_per_trade_pct=None
        )
    )
    
    strat_b = ShotMomentum(params_b)
    feats_b = strat_b.prepare(nas_df)
    
    res_b = run_backtest(
        nas_df,
        symbol="NAS100",
        timeframe="M5",
        strategy=strat_b,
        features=feats_b,
        engine_cfg=cfg_b,
        costs=nas_costs
    )
    
    print(f"Trades: {len(res_b.trades) if res_b.trades is not None else 0}")
    print(f"Profit: {res_b.metrics['profit_pct_at_check']:.2%}")
    print(f"Max DD: {res_b.metrics['max_total_drawdown_pct']:.2%}")
    print(f"Payout Eligible: {res_b.metrics['payout_eligible']}")
    
    prob_b = 0.0
    if res_b.metrics['payout_eligible']:
        daily_rets_b = _daily_returns_from_trades(
            ohlc_index=nas_df.index,
            trades_df=res_b.trades,
            initial_balance=10000
        )
        mc_b = simulate_daily_bootstrap(
            daily_returns=daily_rets_b,
            rules=cfg_b.rules,
            initial_balance=10000,
            n_sims=10000,
            max_days=30,
            seed=42
        )
        prob_b = mc_b.p_target_before_dd
        print(f"MC Probability: {prob_b:.1%}")
    else:
        # Force run for probability check
        daily_rets_b = _daily_returns_from_trades(
            ohlc_index=nas_df.index,
            trades_df=res_b.trades,
            initial_balance=10000
        )
        mc_b = simulate_daily_bootstrap(
            daily_returns=daily_rets_b,
            rules=cfg_b.rules,
            initial_balance=10000,
            n_sims=10000,
            max_days=30,
            seed=42
        )
        prob_b = mc_b.p_target_before_dd
        print(f"MC Probability (Force Run): {prob_b:.1%}")

    # -------------------------------------------------------------------------
    # SINGLE ACCOUNT FULL STRATEGY (LONG + SHORT COMBINED)
    # -------------------------------------------------------------------------
    print("\n" + "="*80)
    print("SINGLE ACCOUNT FULL STRATEGY (LONG + SHORT)")
    print("Simulating running BOTH strategies on ONE account to maximize probability.")
    print("="*80)

    if res_a.trades is not None and res_b.trades is not None:
        # Combine trades
        trades_a = res_a.trades.copy()
        trades_b = res_b.trades.copy()
        
        # Add suffix to IDs to avoid collision if needed (though they should be unique by index)
        trades_a['ticket'] = trades_a.index.astype(str) + "_A"
        trades_b['ticket'] = trades_b.index.astype(str) + "_B"
        
        combined_trades = pd.concat([trades_a, trades_b])
        combined_trades.sort_values('entry_time', inplace=True)
        combined_trades.reset_index(drop=True, inplace=True)
        
        print(f"Combined Trades: {len(combined_trades)}")
        
        # Calculate Daily Returns for Combined Strategy
        daily_rets_combined = _daily_returns_from_trades(
            ohlc_index=nas_df.index,
            trades_df=combined_trades,
            initial_balance=10000
        )
        
        # Run Monte Carlo on Combined Strategy
        # Using QT Instant Rules (3% Daily, 6% Max)
        mc_combined = simulate_daily_bootstrap(
            daily_returns=daily_rets_combined,
            rules=cfg_a.rules, # Same rules for both
            initial_balance=10000,
            n_sims=10000,
            max_days=30, # 30 Days Limit
            seed=42
        )
        
        print(f"Combined Single Account Probability: {mc_combined.p_target_before_dd:.1%}")
        
        # EV Calculation (Approximate)
        # Payout ~ $800 (80% of $1000 target), Cost ~ $160
        ev_combined = (mc_combined.p_target_before_dd * 800) - 160
        print(f"Expected Value: ${ev_combined:.2f}")
        
        # Probability of AT LEAST ONE of two accounts passing (Independent)
        p_single = mc_combined.p_target_before_dd
        p_at_least_one = 1 - ((1 - p_single) * (1 - p_single))
        print(f"Probability with TWO Accounts (Independent): {p_at_least_one:.1%}")
        
    else:
        print("Error: Could not combine trades (one or both strategies had no trades).")

if __name__ == "__main__":
    run_verification()
