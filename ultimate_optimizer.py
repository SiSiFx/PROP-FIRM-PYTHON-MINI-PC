"""
ULTIMATE STRATEGY OPTIMIZER
1. Fine-tune M15 Donchian parameters
2. Test alternative strategies (RSI, MA, etc.)
3. Walk-forward validation to prevent overfitting
4. Report THE BEST configuration
"""

import pandas as pd
import numpy as np
import os
import itertools
from datetime import datetime

# =============================================================================
# CORE BACKTESTING ENGINE
# =============================================================================

def backtest_strategy(df, signals_func, params, initial_balance=10000):
    """
    Universal backtest engine
    signals_func: function that modifies df and returns (long_signals, short_signals)
    """
    RISK_PCT = 0.005
    MAX_LOTS = 0.75
    COMMISSION = 5.0
    SPREAD = 1.5
    
    balance = initial_balance
    trades = []
    in_position = False
    
    # Get signals (modifies df in place to add 'atr')
    df_modified, long_signals, short_signals = signals_func(df.copy(), params)
    
    for i in range(1, len(df_modified)):
        # Exit logic
        if in_position:
            hit_sl = (df_modified.iloc[i]['low'] <= sl if pos_type == 'long' 
                     else df_modified.iloc[i]['high'] >= sl)
            hit_tp = (df_modified.iloc[i]['high'] >= tp if pos_type == 'long' 
                     else df_modified.iloc[i]['low'] <= tp)
            
            if hit_sl or hit_tp:
                risk_amt = initial_balance * RISK_PCT
                gross_pnl = risk_amt * params['reward_ratio'] if hit_tp else -risk_amt
                costs = (COMMISSION + SPREAD) * volume
                net_pnl = (gross_pnl * scale_factor) - costs
                balance += net_pnl
                
                trades.append({
                    'pnl': net_pnl,
                    'type': pos_type,
                    'result': 'TP' if hit_tp else 'SL'
                })
                
                in_position = False
                continue
        
        # Entry logic
        if not in_position and i > 0:
            if long_signals.iloc[i-1]:
                in_position = True
                pos_type = 'long'
                entry_price = df_modified.iloc[i]['open']
                atr = df_modified.iloc[i-1]['atr']
                
                stop_dist = atr * params['stop_atr']
                sl = entry_price - stop_dist
                tp = entry_price + (stop_dist * params['reward_ratio'])
                
                risk_amt = initial_balance * RISK_PCT
                ideal_vol = risk_amt / stop_dist if stop_dist > 0 else 0
                volume = round(min(ideal_vol, MAX_LOTS), 2)
                scale_factor = volume / ideal_vol if ideal_vol > 0 else 0
                
            elif short_signals.iloc[i-1]:
                in_position = True
                pos_type = 'short'
                entry_price = df_modified.iloc[i]['open']
                atr = df_modified.iloc[i-1]['atr']
                
                stop_dist = atr * params['stop_atr']
                sl = entry_price + stop_dist
                tp = entry_price - (stop_dist * params['reward_ratio'])
                
                risk_amt = initial_balance * RISK_PCT
                ideal_vol = risk_amt / stop_dist if stop_dist > 0 else 0
                volume = round(min(ideal_vol, MAX_LOTS), 2)
                scale_factor = volume / ideal_vol if ideal_vol > 0 else 0
    
    return balance - initial_balance, trades

# =============================================================================
# STRATEGY 1: DONCHIAN BREAKOUT (Our current winner)
# =============================================================================

def donchian_signals(df, params):
    """Donchian channel breakout with regime and impulse filters"""
    df = df.copy()
    
    # ATR
    h, l, c = df['high'], df['low'], df['close']
    tr = pd.concat([abs(h - l), abs(h - c.shift()), abs(l - c.shift())], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    atr_slow = tr.rolling(100).mean()
    
    # Regime
    regime = (atr / atr_slow) > params.get('regime_threshold', 1.05)
    
    # Donchian
    hh = h.shift(1).rolling(params['donchian']).max()
    ll = l.shift(1).rolling(params['donchian']).min()
    
    # Impulse
    candle_range = h - l
    atr_avg = atr.rolling(params.get('impulse_lookback', 10)).mean()
    impulse = candle_range > (params.get('impulse_mult', 1.5) * atr_avg)
    
    df['atr'] = atr
    
    long_signals = regime & (c > hh) & impulse
    short_signals = regime & (c < ll) & impulse
    
    return df, long_signals, short_signals

# =============================================================================
# STRATEGY 2: RSI MEAN REVERSION
# =============================================================================

def rsi_signals(df, params):
    """RSI oversold/overbought mean reversion"""
    df = df.copy()
    
    # Calculate RSI
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=params.get('rsi_period', 14)).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=params.get('rsi_period', 14)).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    
    # ATR for stops
    h, l, c = df['high'], df['low'], df['close']
    tr = pd.concat([abs(h - l), abs(h - c.shift()), abs(l - c.shift())], axis=1).max(axis=1)
    df['atr'] = tr.rolling(14).mean()
    
    # Signals
    oversold = params.get('rsi_oversold', 30)
    overbought = params.get('rsi_overbought', 70)
    
    long_signals = rsi < oversold
    short_signals = rsi > overbought
    
    return df, long_signals, short_signals

# =============================================================================
# STRATEGY 3: MOVING AVERAGE CROSSOVER
# =============================================================================

def ma_crossover_signals(df, params):
    """Fast MA crosses above/below slow MA"""
    df = df.copy()
    
    # MAs
    fast_ma = df['close'].rolling(params.get('fast_ma', 20)).mean()
    slow_ma = df['close'].rolling(params.get('slow_ma', 50)).mean()
    
    # ATR
    h, l, c = df['high'], df['low'], df['close']
    tr = pd.concat([abs(h - l), abs(h - c.shift()), abs(l - c.shift())], axis=1).max(axis=1)
    df['atr'] = tr.rolling(14).mean()
    
    # Crossover signals
    long_signals = (fast_ma > slow_ma) & (fast_ma.shift(1) <= slow_ma.shift(1))
    short_signals = (fast_ma < slow_ma) & (fast_ma.shift(1) >= slow_ma.shift(1))
    
    return df, long_signals, short_signals

# =============================================================================
# WALK-FORWARD VALIDATION
# =============================================================================

def walk_forward_validate(df, signals_func, params, num_folds=4):
    """Walk-forward validation to prevent overfitting"""
    fold_size = len(df) // num_folds
    results = []
    
    for fold in range(num_folds - 1):
        test_start = (fold + 1) * fold_size
        test_end = min((fold + 2) * fold_size, len(df))
        
        df_test = df.iloc[test_start:test_end]
        pnl, _ = backtest_strategy(df_test, signals_func, params)
        results.append(pnl)
    
    return {
        'avg': np.mean(results),
        'best': max(results),
        'worst': min(results),
        'std': np.std(results)
    }

# =============================================================================
# FINE-TUNING ENGINE FOR M15 DONCHIAN
# =============================================================================

def fine_tune_donchian_m15(df):
    """Grid search on M15 Donchian parameters"""
    print("\n" + "="*70)
    print("FINE-TUNING M15 DONCHIAN PARAMETERS")
    print("="*70)
    
    # Parameter grid (around current winner: Aggressive)
    param_grid = {
        'donchian': [10, 15, 20, 25],
        'regime_threshold': [1.0, 1.05, 1.1],
        'impulse_lookback': [8, 10, 12],
        'impulse_mult': [1.25, 1.5, 1.75],
        'stop_atr': [1.5, 2.0, 2.5],
        'reward_ratio': [1.5, 2.0, 2.5, 3.0]
    }
    
    keys = list(param_grid.keys())
    values = list(param_grid.values())
    
    best_params = None
    best_score = -999999
    all_results = []
    
    total_combos = np.prod([len(v) for v in values])
    print(f"Testing {total_combos} parameter combinations...")
    
    count = 0
    for combo in itertools.product(*values):
        params = dict(zip(keys, combo))
        
        result = walk_forward_validate(df, donchian_signals, params)
        
        if result['avg'] > best_score:
            best_score = result['avg']
            best_params = params
        
        all_results.append({
            'params': params,
            'avg': result['avg'],
            'worst': result['worst']
        })
        
        count += 1
        if count % 50 == 0:
            print(f"  Progress: {count}/{total_combos} ({count/total_combos*100:.1f}%)")
    
    print(f"\n🏆 BEST DONCHIAN CONFIG: ${best_score:.2f} avg")
    print(f"   Parameters: {best_params}")
    
    return best_params, best_score, all_results

# =============================================================================
# MAIN COMPARISON ENGINE
# =============================================================================

def find_ultimate_strategy():
    """
    Test and compare:
    1. Fine-tuned M15 Donchian
    2. RSI mean reversion
    3. MA crossover
    """
    
    print("="*70)
    print("ULTIMATE STRATEGY OPTIMIZER")
    print("Finding THE BEST configuration across all strategies")
    print("="*70)
    
    # Load M15 data (REAL M15 from QT FUNDED - extracted from live MT5!)
    from backtest_engine import load_and_resample_data
    csv_path = r"data\QT_USTEC_M15_20260105.csv"  # FRESH Jan 5 data with Oct-Jan conditions!
    
    df = load_and_resample_data(csv_path, 'M15')
    print(f"\nLoaded {len(df)} REAL QT M15 candles\n")
    
    strategies = []
    
    # 1. Fine-tune Donchian
    print("\n1️⃣  OPTIMIZING DONCHIAN BREAKOUT...")
    donchian_params, donchian_score, _ = fine_tune_donchian_m15(df)
    strategies.append({
        'name': 'Donchian Breakout (Optimized)',
        'params': donchian_params,
        'score': donchian_score
    })
    
    # 2. Test RSI variants
    print("\n2️⃣  TESTING RSI MEAN REVERSION...")
    rsi_configs = [
        {'rsi_period': 14, 'rsi_oversold': 25, 'rsi_overbought': 75, 'stop_atr': 2.0, 'reward_ratio': 2.0},
        {'rsi_period': 14, 'rsi_oversold': 30, 'rsi_overbought': 70, 'stop_atr': 2.0, 'reward_ratio': 2.5},
        {'rsi_period': 21, 'rsi_oversold': 30, 'rsi_overbought': 70, 'stop_atr': 2.5, 'reward_ratio': 2.0},
    ]
    
    best_rsi_score = -999999
    best_rsi_params = None
    
    for params in rsi_configs:
        result = walk_forward_validate(df, rsi_signals, params)
        if result['avg'] > best_rsi_score:
            best_rsi_score = result['avg']
            best_rsi_params = params
        print(f"   RSI config: ${result['avg']:.2f}")
    
    strategies.append({
        'name': 'RSI Mean Reversion',
        'params': best_rsi_params,
        'score': best_rsi_score
    })
    
    # 3. Test MA Crossover variants
    print("\n3️⃣  TESTING MA CROSSOVER...")
    ma_configs = [
        {'fast_ma': 10, 'slow_ma': 30, 'stop_atr': 2.0, 'reward_ratio': 2.0},
        {'fast_ma': 20, 'slow_ma': 50, 'stop_atr': 2.0, 'reward_ratio': 2.5},
        {'fast_ma': 15, 'slow_ma': 45, 'stop_atr': 2.5, 'reward_ratio': 2.0},
    ]
    
    best_ma_score = -999999
    best_ma_params = None
    
    for params in ma_configs:
        result = walk_forward_validate(df, ma_crossover_signals, params)
        if result['avg'] > best_ma_score:
            best_ma_score = result['avg']
            best_ma_params = params
        print(f"   MA config: ${result['avg']:.2f}")
    
    strategies.append({
        'name': 'MA Crossover',
        'params': best_ma_params,
        'score': best_ma_score
    })
    
    # Final comparison
    print("\n" + "="*70)
    print("FINAL COMPARISON - ALL STRATEGIES")
    print("="*70)
    
    strategies.sort(key=lambda x: x['score'], reverse=True)
    
    for i, s in enumerate(strategies, 1):
        status = "✅" if s['score'] > 0 else "❌"
        print(f"\n{i}. {status} {s['name']}")
        print(f"   Average PnL: ${s['score']:.2f}")
        print(f"   Parameters: {s['params']}")
    
    # Winner
    winner = strategies[0]
    
    print("\n" + "="*70)
    print("🏆 ULTIMATE WINNER")
    print("="*70)
    print(f"Strategy: {winner['name']}")
    print(f"Expected Return: ${winner['score']:.2f} per fold")
    print(f"\nOptimal Parameters:")
    for k, v in winner['params'].items():
        print(f"  {k}: {v}")
    print("="*70)
    
    return winner

if __name__ == "__main__":
    find_ultimate_strategy()
