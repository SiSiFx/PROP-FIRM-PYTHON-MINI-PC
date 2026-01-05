import pandas as pd
import numpy as np
import argparse
import sys

# Import logic from live_trader to ensure 100% parity
# We need to mock 'mt5' or just extract the logic functions.
# Since live_trader imports mt5 at the top, we might need to suppress that or copy the logic.
# To be safe and independent of MT5 installation (for this simulation), I will COPY the logic functions.

# ==============================================================================
# STRATEGY LOGIC (COPIED FROM live_trader.py)
# ==============================================================================

CONFIG = {
    "profile_a": {
        "direction": "both",
        "long_risk_pct": 0.005, "long_rr": 3.75, "long_regime": 1.25, "long_donchian": 30, "long_impulse_lb": 5, "long_impulse_mult": 2.0, "long_stop_atr": 1.5,
        "short_risk_pct": 0.005, "short_rr": 3.25, "short_regime": 1.2, "short_donchian": 15, "short_impulse_lb": 10, "short_impulse_mult": 1.5, "short_stop_atr": 2.0,
        "max_lots": 0.75
    },
    "profile_b": {
        "direction": "both",
        "long_risk_pct": 0.005, "long_rr": 1.75, "long_regime": 1.05, "long_donchian": 10, "long_impulse_lb": 10, "long_impulse_mult": 1.75, "long_stop_atr": 2.5,
        "short_risk_pct": 0.005, "short_rr": 1.75, "short_regime": 1.05, "short_donchian": 10, "short_impulse_lb": 10, "short_impulse_mult": 1.75, "short_stop_atr": 2.5,
        "max_lots": 0.75
    }
}

def calculate_indicators(df, cfg):
    # Standardize column names
    df.columns = [c.lower() for c in df.columns]
    
    # ATR
    df['tr0'] = abs(df['high'] - df['low'])
    df['tr1'] = abs(df['high'] - df['close'].shift())
    df['tr2'] = abs(df['low'] - df['close'].shift())
    df['tr'] = df[['tr0', 'tr1', 'tr2']].max(axis=1)
    
    # Long ATRs
    df['atr_fast_long'] = df['tr'].rolling(14).mean()
    df['atr_slow_long'] = df['tr'].rolling(100).mean()
    
    # Short ATRs
    df['atr_fast_short'] = df['tr'].rolling(15).mean()
    df['atr_slow_short'] = df['tr'].rolling(95).mean()
    
    # Regime
    df['regime_long'] = (df['atr_fast_long'] / df['atr_slow_long']) > cfg['long_regime']
    df['regime_short'] = (df['atr_fast_short'] / df['atr_slow_short']) > cfg['short_regime']
    
    # Donchian (Shift 1 for breakout)
    df['hh'] = df['high'].shift(1).rolling(cfg['long_donchian']).max()
    df['ll'] = df['low'].shift(1).rolling(cfg['short_donchian']).min()
    
    # Impulse
    df['atr_avg_long'] = df['atr_fast_long'].rolling(cfg['long_impulse_lb']).mean()
    df['candle_range'] = df['high'] - df['low']
    df['impulse_long'] = df['candle_range'] > (cfg['long_impulse_mult'] * df['atr_avg_long'])
    
    df['atr_avg_short'] = df['atr_fast_short'].rolling(cfg['short_impulse_lb']).mean()
    df['impulse_short'] = df['candle_range'] > (cfg['short_impulse_mult'] * df['atr_avg_short'])
    
    return df

def simulate_trades(df, cfg, initial_balance=10000):
    balance = initial_balance
    trades = []
    
    in_position = False
    pos_type = None # 'long' or 'short'
    entry_price = 0.0
    sl = 0.0
    tp = 0.0
    scale_factor = 1.0
    
    # Iterator = 1.0 # Default

    # Iterator
    for i in range(100, len(df)):
        bar = df.iloc[i]
        prev_bar = df.iloc[i-1] # Signal checked on LAST CLOSED Candle
        
        # Check Exits if in position
        if in_position:
            result = 0.0
            exit_price = 0.0
            closed = False
            
            # Recalculate Risk Amount for PnL (Using Scale Factor)
            # base_risk = initial_balance * risk_pct
            # actual_pnl = base_risk * rr * scale_factor
            
            if pos_type == 'long':
                risk_amt = initial_balance * cfg['long_risk_pct']
                if bar['low'] <= sl: # Stop Loss
                    exit_price = sl
                    result = -1 * risk_amt * scale_factor
                    closed = True
                    reason = "SL"
                elif bar['high'] >= tp: # Take Profit
                    exit_price = tp
                    result = (risk_amt * cfg['long_rr']) * scale_factor
                    closed = True
                    reason = "TP"
            elif pos_type == 'short':
                risk_amt = initial_balance * cfg['short_risk_pct']
                if bar['high'] >= sl: # Stop Loss
                    exit_price = sl
                    result = -1 * risk_amt * scale_factor
                    closed = True
                    reason = "SL"
                elif bar['low'] <= tp: # Take Profit
                    exit_price = tp
                    result = (risk_amt * cfg['short_rr']) * scale_factor
                    closed = True
                    reason = "TP"
            
            if closed:
                balance += result
                trades.append({
                    'entry_time': entry_time,
                    'exit_time': bar['time'],
                    'type': pos_type,
                    'result': result,
                    'reason': reason,
                    'balance': balance
                })
                in_position = False
                continue # Don't enter on same bar as exit
        
        # Check Entries (if not in position)
        if not in_position:
            # Signal Logic (Matches check_signal)
            # Long
            breakout = prev_bar['close'] > prev_bar['hh']
            sig_long = prev_bar['regime_long'] and breakout and prev_bar['impulse_long']
            
            # Short
            breakdown = prev_bar['close'] < prev_bar['ll']
            sig_short = prev_bar['regime_short'] and breakdown and prev_bar['impulse_short']
            
            if sig_long:
                in_position = True
                pos_type = 'long'
                entry_time = bar['time'] # Capture Entry Time
                entry_price = bar['open'] # Enter on open of current bar
                atr_val = prev_bar['atr_fast_long']
                stop_dist = atr_val * cfg['long_stop_atr']
                sl = entry_price - stop_dist
                tp = entry_price + (stop_dist * cfg['long_rr'])
                
                # Volume Cap Logic
                risk_amt = initial_balance * cfg['long_risk_pct']
                dist_price = abs(entry_price - sl)
                ideal_vol = risk_amt / dist_price if dist_price > 0 else 0
                max_l = cfg.get('max_lots', 2.0)
                real_vol = min(ideal_vol, max_l)
                scale_factor = real_vol / ideal_vol if ideal_vol > 0 else 0
                
            elif sig_short:
                in_position = True
                pos_type = 'short'
                entry_time = bar['time'] # Capture Entry Time
                entry_price = bar['open']
                atr_val = prev_bar['atr_fast_short']
                stop_dist = atr_val * cfg['short_stop_atr']
                sl = entry_price + stop_dist
                tp = entry_price - (stop_dist * cfg['short_rr'])
                
                # Volume Cap Logic
                risk_amt = initial_balance * cfg['short_risk_pct']
                dist_price = abs(entry_price - sl)
                ideal_vol = risk_amt / dist_price if dist_price > 0 else 0
                max_l = cfg.get('max_lots', 2.0)
                real_vol = min(ideal_vol, max_l)
                scale_factor = real_vol / ideal_vol if ideal_vol > 0 else 0

    return balance, trades

def run_simulation(file_path):
    print(f"Loading data from: {file_path}")
    try:
        # Try finding the CSV
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print("File not found.")
        return

    # Convert time (Handling TradingView ISO format or others)
    try:
        df['time'] = pd.to_datetime(df['time'], unit='s')
    except Exception as e:
        print(f"Error parsing time column: {e}")
        return

    # Filter for "Today" (Last available date in the CSV)
    last_date = df['time'].dt.date.max()
    print(f"Loaded {len(df)} bars. Last Date in data: {last_date} (Assuming this is 'Today')")
    
    # Filter DF to only include this last date for the simulation/output?
    # Actually, indicators need history. So we keep full history for calc, but filter TRADES output.
    sim_start_date = pd.Timestamp(last_date)
    print("-" * 60)
    
    # -----------------------------------------------------------------
    # SIMULATE PROFILE A (SNIPER)
    # -----------------------------------------------------------------
    print("🚀 SIMULATING PROFILE A (SNIPER)")
    df_a = df.copy()
    df_a = calculate_indicators(df_a, CONFIG['profile_a'])
    bal_a, trades_a = simulate_trades(df_a, CONFIG['profile_a'])
    
    print(f"Trades: {len(trades_a)}")
    total_pnl_a = bal_a - 10000
    print(f"Final Balance: ${bal_a:.2f}")
    print(f"PnL: ${total_pnl_a:.2f} ({total_pnl_a/100:.2f}%)")
    for t in trades_a:
        if t['entry_time'].date() >= sim_start_date.date():
            res_icon = "✅" if t['result'] > 0 else "❌"
            print(f"   OPEN: {t['entry_time'].strftime('%H:%M')} | {t['type'].upper()} | {res_icon} {t['reason']} | ${t['result']:.2f}")
    
    print("-" * 60)
    
    # -----------------------------------------------------------------
    # SIMULATE PROFILE B (SCALPER)
    # -----------------------------------------------------------------
    print("⚡ SIMULATING PROFILE B (SCALPER)")
    df_b = df.copy()
    df_b = calculate_indicators(df_b, CONFIG['profile_b'])
    bal_b, trades_b = simulate_trades(df_b, CONFIG['profile_b'])
    
    print(f"Trades: {len(trades_b)}")
    total_pnl_b = bal_b - 10000
    print(f"Final Balance: ${bal_b:.2f}")
    print(f"PnL: ${total_pnl_b:.2f} ({total_pnl_b/100:.2f}%)")
    for t in trades_b:
        # Filter output for "Today"
        if t['entry_time'].date() >= sim_start_date.date():
             res_icon = "✅" if t['result'] > 0 else "❌"
             print(f"   OPEN: {t['entry_time'].strftime('%H:%M')} | {t['type'].upper()} | {res_icon} {t['reason']} | ${t['result']:.2f}")
         
    print("=" * 60)
    print(f"TOTAL SYSTEM PNL (All Time): ${total_pnl_a + total_pnl_b:.2f}")

    # Export Results to JSON for Dashboard
    import json
    results = {
        "summary": {
            "total_pnl": total_pnl_a + total_pnl_b,
            "profile_a_pnl": total_pnl_a,
            "profile_b_pnl": total_pnl_b,
            "total_trades": len(trades_a) + len(trades_b)
        },
        "trades_a": [{
            "time": t['entry_time'].strftime("%Y-%m-%d %H:%M:%S"), 
            "result": t['result'], 
            "type": t['type']
        } for t in trades_a],
        "trades_b": [{
            "time": t['entry_time'].strftime("%Y-%m-%d %H:%M:%S"), 
            "result": t['result'], 
            "type": t['type']
        } for t in trades_b]
    }
    
    with open("simulation_results.json", "w") as f:
        json.dump(results, f, indent=4)
    print("\n✅ Results saved to simulation_results.json")

if __name__ == "__main__":
    # Hardcoded filename as requested
    run_simulation(r"data\VANTAGE_NAS100, 5_34de9.csv")

