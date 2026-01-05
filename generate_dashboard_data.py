"""
GENERATE DASHBOARD DATA
Runs the backtest and exports JSON data for the frontend dashboard.
"""

import sys
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.config import EngineConfig, ShotMomentumParams, SymbolCosts
from qt_instant.data import load_ohlcv_csv
from qt_instant.engine import run_backtest
from qt_instant.strategies.shot_momentum import ShotMomentum
from qt_instant.__main__ import _daily_returns_from_trades
import pandas as pd
import numpy as np

def generate_data():
    print("="*80)
    print("GENERATING DASHBOARD DATA")
    print("="*80)

    # Output Dir
    out_dir = Path("dashboard/data")
    out_dir.mkdir(parents=True, exist_ok=True)

    # Load Data
    print("Loading NAS100 data...")
    nas_df = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5").df
    nas_costs = SymbolCosts(spread=1.2, commission_per_side=2.0)
    
    # Export OHLC (Sampled for performance if needed, but M5 isn't too huge)
    # Lightweight Charts expects: { time: '2019-04-11', open: 80.01, high: 96.63, low: 76.64, close: 81.89 }
    # Time must be unix timestamp
    print("Exporting OHLC...")
    ohlc_data = []
    for t, row in nas_df.iterrows():
        ohlc_data.append({
            "time": int(t.timestamp()),
            "open": row['open'],
            "high": row['high'],
            "low": row['low'],
            "close": row['close']
        })
    
    with open(out_dir / "ohlc.json", "w") as f:
        json.dump(ohlc_data, f)

    # -------------------------------------------------------------------------
    # Account A: LONG ONLY
    # -------------------------------------------------------------------------
    print("Running Account A Backtest...")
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
    
    # Export Trades A
    trades_a = []
    if res_a.trades is not None:
        for _, t in res_a.trades.iterrows():
            trades_a.append({
                "entry_time": int(t['entry_time'].timestamp()),
                "exit_time": int(t['exit_time'].timestamp()),
                "entry_price": t['entry_price'],
                "exit_price": t['exit_price'],
                "pnl": t['pnl'],
                "side": t['side'],
                "qty": t['qty'],
                "exit_reason": t['exit_reason'],
                "commission": 4.0, # Hardcoded based on nas_costs
                "account": "A"
            })
    with open(out_dir / "trades_a.json", "w") as f:
        json.dump(trades_a, f)
        
    # Export Equity A
    equity_a = []
    for _, e in res_a.equity.iterrows():
        equity_a.append({
            "time": int(e['time'].timestamp()),
            "value": e['equity']
        })
    with open(out_dir / "equity_a.json", "w") as f:
        json.dump(equity_a, f)

    # -------------------------------------------------------------------------
    # Account B: SHORT ONLY
    # -------------------------------------------------------------------------
    print("Running Account B Backtest...")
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
    
    # Export Trades B
    trades_b = []
    if res_b.trades is not None:
        for _, t in res_b.trades.iterrows():
            trades_b.append({
                "entry_time": int(t['entry_time'].timestamp()),
                "exit_time": int(t['exit_time'].timestamp()),
                "entry_price": t['entry_price'],
                "exit_price": t['exit_price'],
                "pnl": t['pnl'],
                "side": t['side'],
                "qty": t['qty'],
                "exit_reason": t['exit_reason'],
                "commission": 4.0,
                "account": "B"
            })
    with open(out_dir / "trades_b.json", "w") as f:
        json.dump(trades_b, f)

    # Export Equity B
    equity_b = []
    for _, e in res_b.equity.iterrows():
        equity_b.append({
            "time": int(e['time'].timestamp()),
            "value": e['equity']
        })
    
    # SORT DATA (Critical for Lightweight Charts)
    ohlc_data.sort(key=lambda x: x['time'])
    trades_a.sort(key=lambda x: x['entry_time'])
    trades_b.sort(key=lambda x: x['entry_time'])
    equity_a.sort(key=lambda x: x['time'])
    equity_b.sort(key=lambda x: x['time'])
    
    # Deduplicate Equity (Keep last value for each timestamp)
    def dedupe(data):
        seen = {}
        for item in data:
            seen[item['time']] = item
        return sorted(seen.values(), key=lambda x: x['time'])
        
    equity_a = dedupe(equity_a)
    equity_b = dedupe(equity_b)
    with open(out_dir / "equity_b.json", "w") as f:
        json.dump(equity_b, f)
        
    # Export Config
    config = {
        "account_a": params_a.__dict__,
        "account_b": params_b.__dict__
    }

    # COMBINE ALL DATA INTO ONE JS FILE (To avoid CORS issues with file://)
    print("Exporting data.js...")
    
    full_data = {
        "ohlc": ohlc_data,
        "tradesA": trades_a,
        "tradesB": trades_b,
        "equityA": equity_a,
        "equityB": equity_b,
        "config": config
    }
    
    js_content = f"window.DASHBOARD_DATA = {json.dumps(full_data)};"
    
    with open(out_dir / "data.js", "w") as f:
        f.write(js_content)

    print("Done! Data saved to dashboard/data/data.js")

if __name__ == "__main__":
    generate_data()
