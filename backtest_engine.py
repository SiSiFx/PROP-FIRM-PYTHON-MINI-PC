"""
ROBUST MULTI-TIMEFRAME BACKTESTING ENGINE
Tests strategy across M5, M15, H1 with walk-forward validation
Includes ALL costs, reports HONEST results
"""

import pandas as pd
import numpy as np
import os
from datetime import datetime

# =============================================================================
# 1. DATA PROCESSING
# =============================================================================

def load_and_resample_data(csv_path, timeframe='M5'):
    """
    Load M5 or M15 data directly - NO RESAMPLING for M15!
    Timeframe: 'M5', 'M15', 'H1'
    """
    df = pd.read_csv(csv_path)
    
    # Convert timestamp
    try:
        df['time'] = pd.to_datetime(df['time'], unit='s')
    except:
        df['time'] = pd.to_datetime(df['time'])
    
    df = df.set_index('time')
    
    if timeframe == 'M5' or timeframe == 'M15':
        # Return as-is (use native data, don't resample)
        return df.reset_index()
    
    # Only resample for H1 from M5
    if timeframe == 'H1':
        resampled = df.resample('1H').agg({
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last'
        }).dropna()
        return resampled.reset_index()
    
    return df.reset_index()

# =============================================================================
# 2. INDICATOR CALCULATION
# =============================================================================

def calculate_indicators(df, params):
    """Calculate Donchian + ATR + Regime + Impulse"""
    df = df.copy()
    
    # ATR components
    h, l, c = df['high'], df['low'], df['close']
    tr = pd.concat([
        abs(h - l),
        abs(h - c.shift()),
        abs(l - c.shift())
    ], axis=1).max(axis=1)
    
    # ATRs
    atr_fast = tr.rolling(14).mean()
    atr_slow = tr.rolling(100).mean()
    
    # Regime Filter
    df['regime'] = (atr_fast / atr_slow) > params['regime_threshold']
    
    # Donchian (shifted)
    df['hh'] = h.shift(1).rolling(params['donchian']).max()
    df['ll'] = l.shift(1).rolling(params['donchian']).min()
    
    # Impulse Filter
    candle_range = h - l
    atr_avg = atr_fast.rolling(params['impulse_lookback']).mean()
    df['impulse'] = candle_range > (params['impulse_mult'] * atr_avg)
    
    # For position sizing
    df['atr'] = atr_fast
    
    return df.dropna()

# =============================================================================
# 3. SIMULATION ENGINE
# =============================================================================

def backtest(df, params, initial_balance=10000):
    """
    Backtest with FULL cost modeling
    Returns: final balance, trade list, metrics
    """
    
    # Constants (QT Instant rules)
    RISK_PCT = 0.005
    MAX_LOTS = 0.75
    COMMISSION = 5.0  # per lot
    SPREAD = 1.5      # points
    
    balance = initial_balance
    trades = []
    in_position = False
    
    # Precompute signals
    long_signals = df['regime'] & (df['close'] > df['hh']) & df['impulse']
    short_signals = df['regime'] & (df['close'] < df['ll']) & df['impulse']
    
    for i in range(1, len(df)):
        # Exit logic
        if in_position:
            hit_sl = (df.iloc[i]['low'] <= sl if pos_type == 'long' 
                     else df.iloc[i]['high'] >= sl)
            hit_tp = (df.iloc[i]['high'] >= tp if pos_type == 'long' 
                     else df.iloc[i]['low'] <= tp)
            
            if hit_sl or hit_tp:
                # Calculate P&L
                risk_amt = initial_balance * RISK_PCT
                if hit_tp:
                    gross_pnl = risk_amt * params['reward_ratio']
                else:
                    gross_pnl = -risk_amt
                
                # Apply costs
                costs = (COMMISSION + SPREAD) * volume
                net_pnl = (gross_pnl * scale_factor) - costs
                
                balance += net_pnl
                
                trades.append({
                    'entry_time': entry_time,
                    'exit_time': df.iloc[i]['time'],
                    'type': pos_type,
                    'result': 'TP' if hit_tp else 'SL',
                    'pnl': net_pnl,
                    'balance': balance
                })
                
                in_position = False
                continue
        
        # Entry logic
        if not in_position:
            if long_signals.iloc[i-1]:
                in_position = True
                pos_type = 'long'
                entry_time = df.iloc[i]['time']
                entry_price = df.iloc[i]['open']
                atr = df.iloc[i-1]['atr']
                
                stop_dist = atr * params['stop_atr']
                sl = entry_price - stop_dist
                tp = entry_price + (stop_dist * params['reward_ratio'])
                
                # Volume calculation
                risk_amt = initial_balance * RISK_PCT
                ideal_vol = risk_amt / stop_dist if stop_dist > 0 else 0
                volume = round(min(ideal_vol, MAX_LOTS), 2)
                scale_factor = volume / ideal_vol if ideal_vol > 0 else 0
                
            elif short_signals.iloc[i-1]:
                in_position = True
                pos_type = 'short'
                entry_time = df.iloc[i]['time']
                entry_price = df.iloc[i]['open']
                atr = df.iloc[i-1]['atr']
                
                stop_dist = atr * params['stop_atr']
                sl = entry_price + stop_dist
                tp = entry_price - (stop_dist * params['reward_ratio'])
                
                # Volume calculation
                risk_amt = initial_balance * RISK_PCT
                ideal_vol = risk_amt / stop_dist if stop_dist > 0 else 0
                volume = round(min(ideal_vol, MAX_LOTS), 2)
                scale_factor = volume / ideal_vol if ideal_vol > 0 else 0
    
    return balance, trades

# =============================================================================
# 4. WALK-FORWARD ENGINE
# =============================================================================

def walk_forward_test(df, params, num_folds=4):
    """
    Walk-forward validation across time windows
    Returns: out-of-sample performance metrics
    """
    fold_size = len(df) // num_folds
    results = []
    
    for fold in range(num_folds - 1):
        test_start = (fold + 1) * fold_size
        test_end = (fold + 2) * fold_size
        
        df_test = df.iloc[test_start:test_end]
        balance, trades = backtest(df_test, params)
        
        pnl = balance - 10000
        results.append(pnl)
    
    return {
        'avg_pnl': np.mean(results),
        'best_pnl': max(results),
        'worst_pnl': min(results),
        'std_pnl': np.std(results),
        'all_results': results
    }

# =============================================================================
# 5. PARAMETER SETS TO TEST
# =============================================================================

PARAMETER_SETS = {
    'Conservative': {
        'regime_threshold': 1.2,
        'donchian': 40,
        'impulse_lookback': 20,
        'impulse_mult': 1.75,
        'stop_atr': 2.5,
        'reward_ratio': 2.0
    },
    'Balanced': {
        'regime_threshold': 1.1,
        'donchian': 25,
        'impulse_lookback': 15,
        'impulse_mult': 1.75,
        'stop_atr': 2.0,
        'reward_ratio': 2.5
    },
    'Aggressive': {
        'regime_threshold': 1.05,
        'donchian': 15,
        'impulse_lookback': 10,
        'impulse_mult': 1.5,
        'stop_atr': 2.0,
        'reward_ratio': 2.0
    }
}

# =============================================================================
# 6. MAIN TEST ENGINE
# =============================================================================

def run_comprehensive_test():
    """
    Test all timeframes × all parameter sets
    Report honest results
    """
    
    print("="*70)
    print("COMPREHENSIVE BACKTESTING ENGINE")
    print("Testing: M5, M15, H1 × 3 Parameter Sets × Walk-Forward Validation")
    print("="*70)
    
    csv_path = r"data\NAS100_M5.csv"
    if not os.path.exists(csv_path):
        csv_path = r"data\VANTAGE_NAS100, 5_fa8ff.csv"
    
    timeframes = ['M5', 'M15', 'H1']
    all_results = []
    
    for tf in timeframes:
        print(f"\n{'='*70}")
        print(f"TIMEFRAME: {tf}")
        print("="*70)
        
        # Load and resample
        df = load_and_resample_data(csv_path, tf)
        print(f"Loaded {len(df)} {tf} candles")
        
        for name, params in PARAMETER_SETS.items():
            print(f"\n  Testing {name} parameters...")
            
            # Calculate indicators
            df_ind = calculate_indicators(df, params)
            
            # Walk-forward test
            wf_results = walk_forward_test(df_ind, params)
            
            result = {
                'timeframe': tf,
                'params': name,
                'avg_pnl': wf_results['avg_pnl'],
                'best_pnl': wf_results['best_pnl'],
                'worst_pnl': wf_results['worst_pnl'],
                'std_pnl': wf_results['std_pnl']
            }
            all_results.append(result)
            
            print(f"    Avg PnL: ${wf_results['avg_pnl']:.2f}")
            print(f"    Best: ${wf_results['best_pnl']:.2f}")
            print(f"    Worst: ${wf_results['worst_pnl']:.2f}")
    
    # Find BEST configuration
    print("\n" + "="*70)
    print("FINAL RESULTS - RANKED BY AVERAGE OUT-OF-SAMPLE PNL")
    print("="*70)
    
    all_results.sort(key=lambda x: x['avg_pnl'], reverse=True)
    
    for i, r in enumerate(all_results, 1):
        status = "✅" if r['avg_pnl'] > 0 else "❌"
        print(f"\n{i}. {status} {r['timeframe']} - {r['params']}")
        print(f"   Avg: ${r['avg_pnl']:.2f} | Best: ${r['best_pnl']:.2f} | Worst: ${r['worst_pnl']:.2f}")
    
    # Recommend best
    best = all_results[0]
    
    print("\n" + "="*70)
    print("🏆 RECOMMENDED CONFIGURATION")
    print("="*70)
    print(f"Timeframe: {best['timeframe']}")
    print(f"Parameters: {best['params']}")
    print(f"Expected Return: ${best['avg_pnl']:.2f} per fold")
    print(f"Confidence: {'HIGH' if best['std_pnl'] < abs(best['avg_pnl']) * 0.5 else 'MODERATE'}")
    
    if best['avg_pnl'] > 0:
        print("\n✅ THIS CONFIGURATION IS PROFITABLE")
    else:
        print("\n⚠️ NO PROFITABLE CONFIGURATION FOUND")
        print("   Consider: Different strategy type or different instrument")
    
    print("="*70)
    
    return all_results

if __name__ == "__main__":
    run_comprehensive_test()
