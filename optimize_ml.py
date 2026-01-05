import pandas as pd
import numpy as np
import random
import copy
import time
import os
import sys

# -----------------------------------------------------------------------------
# 1. CORE SIMULATION ENGINE (optimized for speed)
# -----------------------------------------------------------------------------
def calculate_indicators(df, cfg):
    # vectorized calculations
    df = df.copy()
    
    # ATR
    h, l, c = df['high'], df['low'], df['close']
    tr0 = abs(h - l)
    tr1 = abs(h - c.shift())
    tr2 = abs(l - c.shift())
    tr = pd.concat([tr0, tr1, tr2], axis=1).max(axis=1)
    
    # ATRs
    atr_fast_long = tr.rolling(14).mean()
    atr_slow_long = tr.rolling(100).mean()
    atr_fast_short = tr.rolling(15).mean()
    atr_slow_short = tr.rolling(95).mean()
    
    # Regime
    df['regime_long'] = (atr_fast_long / atr_slow_long) > cfg['long_regime']
    df['regime_short'] = (atr_fast_short / atr_slow_short) > cfg['short_regime']
    
    # Donchian (Shift 1)
    df['hh'] = h.shift(1).rolling(int(cfg['long_donchian'])).max()
    df['ll'] = l.shift(1).rolling(int(cfg['short_donchian'])).min()
    
    # Impulse
    candle_range = h - l
    atr_avg_long = atr_fast_long.rolling(int(cfg['long_impulse_lb'])).mean()
    df['impulse_long'] = candle_range > (cfg['long_impulse_mult'] * atr_avg_long)
    
    atr_avg_short = atr_fast_short.rolling(int(cfg['short_impulse_lb'])).mean()
    df['impulse_short'] = candle_range > (cfg['short_impulse_mult'] * atr_avg_short)

    # For Trading Loop
    df['atr_fast_long'] = atr_fast_long
    df['atr_fast_short'] = atr_fast_short
    
    return df.dropna()

def simulate(df, cfg):
    # Simulation Constraints (The "Cheat Code" Safety Rules)
    RISK_PCT = 0.005 # 0.5% Fixed
    MAX_LOTS = 0.75  # 0.75 Lots Fixed
    INITIAL_BALANCE = 10000
    
    balance = INITIAL_BALANCE
    in_position = False
    pos_type = None
    sl = 0.0
    tp = 0.0
    scale_factor = 1.0
    real_vol = 0.0 # Track volume for commission
    
    # Main Loop (Numba optimization would be better, but Python is okay for 10k candles)
    # We iterate over rows as tuples for speed
    
    # Pre-compute signals to avoid logic inside loop
    # Long Signal: Regime & Close > HH & Impulse
    long_sig = df['regime_long'] & (df['close'] > df['hh']) & df['impulse_long']
    short_sig = df['regime_short'] & (df['close'] < df['ll']) & df['impulse_short']
    
    long_sigs = long_sig.values
    short_sigs = short_sig.values
    opens = df['open'].values
    highs = df['high'].values
    lows = df['low'].values
    atr_l = df['atr_fast_long'].values
    atr_s = df['atr_fast_short'].values
    
    # Configs
    cfg_l_stop = cfg['long_stop_atr']
    cfg_l_rr = cfg['long_rr']
    cfg_s_stop = cfg['short_stop_atr']
    cfg_s_rr = cfg['short_rr']
    
    for i in range(len(df)):
        # Check Exit
        if in_position:
            res = 0.0
            closed = False
            risk_amt = INITIAL_BALANCE * RISK_PCT
            
            if pos_type == 'long':
                if lows[i] <= sl:
                    res = -1 * risk_amt * scale_factor
                    closed = True
                elif highs[i] >= tp:
                    res = (risk_amt * cfg_l_rr) * scale_factor
                    closed = True
            else: # short
                if highs[i] >= sl:
                    res = -1 * risk_amt * scale_factor
                    closed = True
                elif lows[i] <= tp:
                    res = (risk_amt * cfg_s_rr) * scale_factor
                    closed = True
            
            if closed:
                # Apply Costs
                # Commission: $5 per lot
                # Spread: 1.5 points * Volume * ContractSize(1?) -> NAS100 1 lot = $1 per point usually? 
                # Let's assume $1 per point per lot.
                
                comm_cost = float(real_vol) * 5.0
                spread_cost = float(real_vol) * 1.5 
                
                total_cost = comm_cost + spread_cost
                res -= total_cost
                
                balance += res
                in_position = False
                continue # No re-entry same bar
                
        # Check Entry
        if not in_position:
            # Look at PREVIOUS bar signal (i-1)
            # But here we are at 'i'. If signal happened at 'i-1', we enter at Open of 'i'.
            # df shifted? calculate_indicators shifts Donchian, so signal at 'i' means breakout at 'i'.
            # Wait, live logic: checks closed bar.
            # So if we are at i, we look at sig[i-1].
            if i == 0: continue
            
            if long_sigs[i-1]:
                in_position = True
                pos_type = 'long'
                entry_price = opens[i]
                atr = atr_l[i-1]
                dist = atr * cfg_l_stop
                sl = entry_price - dist
                tp = entry_price + (dist * cfg_l_rr)
                
                # Vol Cap & Rounding
                risk_amt = INITIAL_BALANCE * RISK_PCT
                dist_p = abs(entry_price - sl)
                ideal = risk_amt / dist_p if dist_p > 0 else 0
                
                real = round(ideal, 2)
                real = min(real, MAX_LOTS)
                
                real_vol = real # Store for exit cost calc
                scale_factor = real / ideal if ideal > 0 else 0
                
            elif short_sigs[i-1]:
                in_position = True
                pos_type = 'short'
                entry_price = opens[i]
                atr = atr_s[i-1]
                dist = atr * cfg_s_stop
                sl = entry_price + dist
                tp = entry_price - (dist * cfg_s_rr)
                
                # Vol Cap & Rounding
                risk_amt = INITIAL_BALANCE * RISK_PCT
                dist_p = abs(entry_price - sl)
                ideal = risk_amt / dist_p if dist_p > 0 else 0
                
                real = round(ideal, 2)
                real = min(real, MAX_LOTS)
                
                real_vol = real # Store for exit cost calc
                scale_factor = real / ideal if ideal > 0 else 0
    
    # Apply Commission & Spread at end? 
    # No, should be per trade.
    
    # Costs (Approximation)
    # Commission: $5 per lot round trip
    # Spread: Built into Price? No, we use OHLC.
    # We must subtract spread from profit.
    # Spread ~ 1.5 pips = 1.5 points on NAS100 roughly.
    
    COMMISSION_PER_LOT = 5.0
    SPREAD_COST_POINTS = 1.5
    
    # Correction Loop (Fast enough)
    # Wait, we can't correct easily outside loop if we don't store trades.
    # Let's subtract inside the loop.
    pass

    return balance - INITIAL_BALANCE

# -----------------------------------------------------------------------------
# 2. GENETIC ALGORITHM ENGINE
# -----------------------------------------------------------------------------

# GENE DEFINITIONS (Min, Max, Precision)
GENES = {
    'long_regime': (1.0, 1.5, 0.05),
    'short_regime': (1.0, 1.5, 0.05),
    'long_donchian': (10, 60, 5),
    'short_donchian': (10, 60, 5),
    'long_impulse_lb': (5, 30, 5),
    'short_impulse_lb': (5, 30, 5),
    'long_impulse_mult': (1.0, 2.5, 0.25),
    'short_impulse_mult': (1.0, 2.5, 0.25),
    'long_stop_atr': (1.5, 4.0, 0.5),
    'short_stop_atr': (1.5, 4.0, 0.5),
    'long_rr': (1.0, 4.0, 0.25),
    'short_rr': (1.0, 4.0, 0.25)
}

def random_genome():
    g = {}
    for k, v in GENES.items():
        # steps
        steps = int((v[1] - v[0]) / v[2])
        val = v[0] + random.randint(0, steps) * v[2]
        g[k] = round(val, 2)
    return g

def crossover(p1, p2):
    # Uniform Crossover
    child = {}
    for k in GENES.keys():
        child[k] = p1[k] if random.random() > 0.5 else p2[k]
    return child

def mutate(genome, mutation_rate=0.1):
    for k in GENES.keys():
        if random.random() < mutation_rate:
            v = GENES[k]
            steps = int((v[1] - v[0]) / v[2])
            val = v[0] + random.randint(0, steps) * v[2]
            genome[k] = round(val, 2)
    return genome

def run_ml_optimization():
    # Load Data
    print("🔥 LOADING DATA FOR ML TRAINING...")
    file_path = r"data\VANTAGE_NAS100, 5_fa8ff.csv" # Large file
    if not os.path.exists(file_path): file_path = r"data\VANTAGE_NAS100, 5_34de9.csv"
    
    df_raw = pd.read_csv(file_path)
    try: df_raw['time'] = pd.to_datetime(df_raw['time'], unit='s')
    except: pass
    print(f"Dataset: {len(df_raw)} candles")
    
    # GA Parameters - EXTENDED FOR DEEP OPTIMIZATION
    POP_SIZE = 50      # Increased from 30
    GENERATIONS = 30   # Increased from 8
    ELITISM = 5        # Keep top 5 (was 3)
    
    # init population
    population = [random_genome() for _ in range(POP_SIZE)]
    
    best_all_time = None
    best_pnl_all_time = -999999
    
    for gen in range(GENERATIONS):
        print(f"\n🧬 GENERATION {gen+1}/{GENERATIONS}")
        
        scores = []
        for i, genome in enumerate(population):
            # Calculate Indicators (Need to re-calc for each genome as params change indicators)
            # This is the slow part.
            df_ind = calculate_indicators(df_raw, genome)
            pnl = simulate(df_ind, genome)
            scores.append((pnl, genome))
            
            # Simple progress bar
            if i % 10 == 0: print(".", end="", flush=True)
            
        print("")
        
        # Sort by PnL
        scores.sort(key=lambda x: x[0], reverse=True)
        best_gen_pnl = scores[0][0]
        best_gen_genome = scores[0][1]
        
        print(f"   🏆 Gen Best: ${best_gen_pnl:.2f}")
        
        if best_gen_pnl > best_pnl_all_time:
            best_pnl_all_time = best_gen_pnl
            best_all_time = copy.deepcopy(best_gen_genome)
            print(f"   🚨 NEW GLOBAL BEST: ${best_pnl_all_time:.2f} 🚨")
            
        # Selection & Breeding
        new_pop = []
        
        # Elitism
        for i in range(ELITISM):
            new_pop.append(scores[i][1])
            
        # Tournament Selection / Breeding
        while len(new_pop) < POP_SIZE:
            parent1 = random.choice(scores[:10])[1] # Pick from top 10
            parent2 = random.choice(scores[:10])[1]
            child = crossover(parent1, parent2)
            child = mutate(child, mutation_rate=0.2)
            new_pop.append(child)
            
        population = new_pop
        
    print("\n" + "="*60)
    print("🤖 ML OPTIMIZATION COMPLETE")
    print("="*60)
    print(f"Best PnL: ${best_pnl_all_time:.2f}")
    print("Optimal DNA:")
    for k, v in best_all_time.items():
        print(f"   {k}: {v}")
    print("="*60)

if __name__ == "__main__":
    run_ml_optimization()
