import pandas as pd
import glob
import os
import itertools

# -----------------------------------------------------------------------------
# CORE SIMULATION LOGIC (Simplified for Speed)
# -----------------------------------------------------------------------------
def calculate_indicators(df, cfg):
    df = df.copy()
    # ATR
    df['tr0'] = abs(df['high'] - df['low'])
    df['tr1'] = abs(df['high'] - df['close'].shift())
    df['tr2'] = abs(df['low'] - df['close'].shift())
    df['tr'] = df[['tr0', 'tr1', 'tr2']].max(axis=1)
    
    # ATRs
    df['atr_fast_long'] = df['tr'].rolling(14).mean()
    df['atr_slow_long'] = df['tr'].rolling(100).mean()
    df['atr_fast_short'] = df['tr'].rolling(15).mean()
    df['atr_slow_short'] = df['tr'].rolling(95).mean()
    
    # Regime
    df['regime_long'] = (df['atr_fast_long'] / df['atr_slow_long']) > cfg['long_regime']
    df['regime_short'] = (df['atr_fast_short'] / df['atr_slow_short']) > cfg['short_regime']
    
    # Donchian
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
    pos_type = None
    sl = 0.0
    tp = 0.0
    scale_factor = 1.0
    
    # Pre-calculate signals to speed up loop? 
    # Hard because 'in_position' state depends on execution.
    # We stick to loop for accuracy.
    
    # Optimization: Filter loop range
    start_idx = 100
    
    for i in range(start_idx, len(df)):
        bar = df.iloc[i]
        prev_bar = df.iloc[i-1]
        
        # Check Exits
        if in_position:
            closed = False
            result = 0.0
            
            if pos_type == 'long':
                risk_amt = initial_balance * cfg['long_risk_pct']
                if bar['low'] <= sl:
                    result = -1 * risk_amt * scale_factor
                    closed = True
                elif bar['high'] >= tp:
                    result = (risk_amt * cfg['long_rr']) * scale_factor
                    closed = True
            elif pos_type == 'short':
                risk_amt = initial_balance * cfg['short_risk_pct']
                if bar['high'] >= sl:
                    result = -1 * risk_amt * scale_factor
                    closed = True
                elif bar['low'] <= tp:
                    result = (risk_amt * cfg['short_rr']) * scale_factor
                    closed = True
            
            if closed:
                balance += result
                trades.append(result)
                in_position = False
                continue

        # Check Entries
        if not in_position:
            # Long
            if prev_bar['regime_long'] and prev_bar['close'] > prev_bar['hh'] and prev_bar['impulse_long']:
                if cfg['direction'] in ['both', 'long']:
                    in_position = True
                    pos_type = 'long'
                    entry_price = bar['open']
                    atr_val = prev_bar['atr_fast_long']
                    stop_dist = atr_val * cfg['long_stop_atr']
                    sl = entry_price - stop_dist
                    tp = entry_price + (stop_dist * cfg['long_rr'])
                    
                    # Volume Cap Calculation
                    risk_amt = initial_balance * cfg['long_risk_pct']
                    dist_price = abs(entry_price - sl)
                    ideal_vol = risk_amt / dist_price if dist_price > 0 else 0
                    real_vol = min(ideal_vol, cfg['max_lots'])
                    scale_factor = real_vol / ideal_vol if ideal_vol > 0 else 0
            
            # Short
            elif prev_bar['regime_short'] and prev_bar['close'] < prev_bar['ll'] and prev_bar['impulse_short']:
                if cfg['direction'] in ['both', 'short']:
                    in_position = True
                    pos_type = 'short'
                    entry_price = bar['open']
                    atr_val = prev_bar['atr_fast_short']
                    stop_dist = atr_val * cfg['short_stop_atr']
                    sl = entry_price + stop_dist
                    tp = entry_price - (stop_dist * cfg['short_rr'])
                    
                    risk_amt = initial_balance * cfg['short_risk_pct']
                    dist_price = abs(entry_price - sl)
                    ideal_vol = risk_amt / dist_price if dist_price > 0 else 0
                    real_vol = min(ideal_vol, cfg['max_lots'])
                    scale_factor = real_vol / ideal_vol if ideal_vol > 0 else 0

    return balance - initial_balance

# -----------------------------------------------------------------------------
# OPTIMIZATION LOOP
# -----------------------------------------------------------------------------
def run_optimization():
    file_path = r"data\VANTAGE_NAS100, 5_fa8ff.csv" # Use the larger file
    if not os.path.exists(file_path):
        # Fallback
        file_path = r"data\VANTAGE_NAS100, 5_34de9.csv"
        
    print(f"🔥 LOADING DATA: {file_path}")
    df_raw = pd.read_csv(file_path)
    try:
        df_raw['time'] = pd.to_datetime(df_raw['time'], unit='s')
    except: pass
    
    print(f"Data Loaded: {len(df_raw)} candles.")
    
    # BASE CONFIG (Fixed Constraints)
    base_cfg = {
        "direction": "both",
        "long_regime": 1.20, "long_impulse_lb": 20, "long_impulse_mult": 1.75,
        "short_regime": 1.05, "short_impulse_lb": 20, "short_impulse_mult": 2.0,
        "max_lots": 0.75,       # CONSTANT
        "long_risk_pct": 0.005, # CONSTANT
        "short_risk_pct": 0.005 # CONSTANT
    }
    
    # PARAMETER GRID
    # We focus on RR and Donchian Speed, as those affect Frequency vs Accuracy
    
    rr_options = [1.5, 1.75, 2.0, 2.5]
    donchian_options = [20, 40, 60] # Faster vs Slower Breakouts
    stop_atr_options = [2.0, 2.5, 3.0] # Tighter vs Wider Stops
    
    combinations = list(itertools.product(rr_options, donchian_options, stop_atr_options))
    print(f"🧪 Testing {len(combinations)} combinations... (This might take a moment)")
    
    best_pnl = -999999
    best_params = None
    
    # Baseline PnL (Current Settings)
    # Current: RR=1.75/2.0, Donchian=40, Stop=2.5
    
    count = 0
    
    for rr, donch, stop in combinations:
        count += 1
        curr_cfg = base_cfg.copy()
        
        # Apply Symmetric Params for simplicity of search
        curr_cfg['long_rr'] = rr
        curr_cfg['short_rr'] = rr
        curr_cfg['long_donchian'] = donch
        curr_cfg['short_donchian'] = donch
        curr_cfg['long_stop_atr'] = stop
        curr_cfg['short_stop_atr'] = stop
        
        # Recalculate indicators only if donchian changes? 
        # Indicators depend on donchian. So yes.
        # Ideally we'd cache indicators, but for 36 combos, recalculating 36 times is fast enough.
        
        df_ind = calculate_indicators(df_raw, curr_cfg)
        pnl = simulate_trades(df_ind, curr_cfg)
        
        if pnl > best_pnl:
            best_pnl = pnl
            best_params = (rr, donch, stop)
            print(f"   ► New Best [{count}/{len(combinations)}]: PnL=${pnl:.2f} | RR={rr}, Donch={donch}, Stop={stop}")
            
    print("\n" + "="*50)
    print("🏆 OPTIMIZATION RESULT")
    print("="*50)
    print(f"Best PnL: ${best_pnl:.2f}")
    print(f"Best Params: RR={best_params[0]}, Donchian={best_params[1]}, StopATR={best_params[2]}")
    print("="*50)

if __name__ == "__main__":
    try:
        run_optimization()
    except KeyboardInterrupt:
        print("\nOptimization stopped by user.")
