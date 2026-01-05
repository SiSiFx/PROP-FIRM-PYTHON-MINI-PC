"""
CHEAT CODE HUNTER
Massive optimization search to find the absolute highest probability configuration.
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

# Load data once
nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)

def evaluate_trial(trial_id, direction, seed):
    np.random.seed(seed)
    
    # Aggressive parameter space
    risk = np.random.choice([0.005, 0.008, 0.010, 0.012]) # Lower risk for QT Instant
    rr = np.random.choice([1.0, 1.25, 1.5, 1.75, 2.0])
    regime = np.random.choice([1.05, 1.10, 1.15, 1.20])
    donchian = np.random.choice([15, 20, 30, 40])
    impulse_lb = np.random.choice([5, 10, 15, 20])
    impulse_mult = np.random.choice([1.25, 1.5, 1.75, 2.0])
    stop_atr = np.random.choice([1.5, 2.0, 2.5])
    
    params = ShotMomentumParams(
        risk_per_trade_pct=risk,
        rr_target=rr,
        regime_ratio_on=regime,
        donchian_lookback=donchian,
        impulse_lookback=impulse_lb,
        impulse_atr_mult=impulse_mult,
        direction=direction,
        max_lots=2.0, # Hard Limit
        stop_atr_mult=stop_atr,
        max_trades_per_day=None
    )
    
    # QT Instant Rules
    cfg = EngineConfig(
        daily_profit_cap_pct=0.012,
        drawdown_mode="equity",
        rules=QTInstantRules(
            daily_loss_max_pct=0.03,
            total_loss_max_pct=0.06,
            profit_target_pct=0.10,
            min_trading_days=0,
            max_risk_per_trade_pct=None
        )
    )
    
    try:
        strat = ShotMomentum(params)
        feats = strat.prepare(nas_df)
        
        result = run_backtest(
            nas_df,
            symbol="NAS100",
            timeframe="M5",
            strategy=strat,
            features=feats,
            engine_cfg=cfg,
            costs=nas_costs
        )
        
        if not result.metrics['payout_eligible']:
            return None
            
        daily_rets = _daily_returns_from_trades(
            ohlc_index=nas_df.index,
            trades_df=result.trades,
            initial_balance=10000
        )
        
        if len(daily_rets) < 5:
            return None
            
        mc = simulate_daily_bootstrap(
            daily_returns=daily_rets,
            rules=cfg.rules,
            initial_balance=10000,
            n_sims=1000, # Faster check
            max_days=30,
            seed=42
        )
        
        return {
            'trial': trial_id,
            'direction': direction,
            'risk': risk,
            'rr': rr,
            'regime': regime,
            'donchian': donchian,
            'impulse_lb': impulse_lb,
            'impulse_mult': impulse_mult,
            'stop_atr': stop_atr,
            'mc_prob': mc.p_target_before_dd,
            'trades': len(result.trades)
        }
        
    except Exception:
        return None

def run_search():
    print("="*80)
    print("CHEAT CODE HUNTER: INITIALIZING MASSIVE SEARCH (QT INSTANT)")
    print("="*80)
    
    n_trials = 200 # 200 trials per direction
    results_long = []
    results_short = []
    
    print(f"Running {n_trials} trials per direction...")
    
    # LONG Optimization
    print("\nOptimizing LONG...")
    for i in range(n_trials):
        if i % 20 == 0: print(f"  Trial {i}/{n_trials}")
        res = evaluate_trial(i, "long", 10000 + i)
        if res: results_long.append(res)
            
    # SHORT Optimization
    print("\nOptimizing SHORT...")
    for i in range(n_trials):
        if i % 20 == 0: print(f"  Trial {i}/{n_trials}")
        res = evaluate_trial(i, "short", 20000 + i)
        if res: results_short.append(res)
            
    # Convert to DF
    df_long = pd.DataFrame(results_long).sort_values('mc_prob', ascending=False)
    df_short = pd.DataFrame(results_short).sort_values('mc_prob', ascending=False)
    
    print("\n" + "="*80)
    print("SEARCH COMPLETE")
    print("="*80)
    
    if df_long.empty or df_short.empty:
        print("Failed to find valid strategies.")
        return

    best_long = df_long.iloc[0]
    best_short = df_short.iloc[0]
    
    print("\nBEST LONG:")
    print(best_long)
    print("\nBEST SHORT:")
    print(best_short)
    
    # Combined
    p_long = best_long['mc_prob']
    p_short = best_short['mc_prob']
    
    # Realistic -30% correlation
    combined = p_long + p_short - 0.70 * p_long * p_short
    
    print("\n" + "="*80)
    print(f"CHEAT CODE FOUND?")
    print(f"Current Best: 18.8% (Single) / 34.1% (Dual)")
    print(f"New Combined (Single Account): {combined:.1%}")
    print("="*80)
    
    if combined > 0.35:
        print("🚀 NEW HIGH SCORE! CHEAT CODE ACQUIRED!")
        print("Update your plan with these parameters!")
    else:
        print("No significant improvement found.")

if __name__ == "__main__":
    run_search()
