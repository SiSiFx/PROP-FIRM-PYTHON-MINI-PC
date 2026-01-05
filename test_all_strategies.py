"""
Test MULTIPLE STRATEGY TYPES on QT data
Find if anything beats current Donchian ($585/fold)
"""
import pandas as pd
import numpy as np
from backtest_engine import load_and_resample_data

# Load QT data
df = load_and_resample_data('data/QT_USTEC_M15_20251223.csv', 'M15')

print("="*70)
print("TESTING ALTERNATIVE STRATEGIES ON YOUR QT DATA")
print(f"Data: {len(df)} candles from QT MT5")
print(f"Baseline to beat: $585/fold (Donchian Breakout)")
print("="*70)

def backtest_strategy(df, signal_func, stop_atr=1.5, rr=3.0):
    """Generic backtest for any strategy"""
    RISK_PCT = 0.005
    MAX_LOTS = 0.75
    COMMISSION = 5.0
    SPREAD = 1.5
    
    balance = 10000
    trades = []
    in_position = False
    
    # Get signals from strategy
    long_signals, short_signals = signal_func(df)
    
    for i in range(1, len(df)):
        if in_position:
            hit_sl = (df.iloc[i]['low'] <= sl if pos_type == 'long' else df.iloc[i]['high'] >= sl)
            hit_tp = (df.iloc[i]['high'] >= tp if pos_type == 'long' else df.iloc[i]['low'] <= tp)
            
            if hit_sl or hit_tp:
                risk_amt = 10000 * RISK_PCT
                gross_pnl = risk_amt * rr if hit_tp else -risk_amt
                costs = (COMMISSION + SPREAD) * volume
                net_pnl = (gross_pnl * scale_factor) - costs
                balance += net_pnl
                
                trades.append({
                    'pnl': net_pnl,
                    'result': 'TP' if hit_tp else 'SL'
                })
                in_position = False
                continue
        
        if not in_position:
            if long_signals.iloc[i-1]:
                in_position = True
                pos_type = 'long'
                entry_price = df.iloc[i]['open']
                atr = df.iloc[i-1]['atr']
                
                stop_dist = atr * stop_atr
                sl = entry_price - stop_dist
                tp = entry_price + (stop_dist * rr)
                
                risk_amt = 10000 * RISK_PCT
                ideal_vol = risk_amt / stop_dist if stop_dist > 0 else 0
                volume = round(min(ideal_vol, MAX_LOTS), 2)
                scale_factor = volume / ideal_vol if ideal_vol > 0 else 0
                
            elif short_signals.iloc[i-1]:
                in_position = True
                pos_type = 'short'
                entry_price = df.iloc[i]['open']
                atr = df.iloc[i-1]['atr']
                
                stop_dist = atr * stop_atr
                sl = entry_price + stop_dist
                tp = entry_price - (stop_dist * rr)
                
                risk_amt = 10000 * RISK_PCT
                ideal_vol = risk_amt / stop_dist if stop_dist > 0 else 0
                volume = round(min(ideal_vol, MAX_LOTS), 2)
                scale_factor = volume / ideal_vol if ideal_vol > 0 else 0
    
    win_rate = len([t for t in trades if t['result'] == 'TP']) / len(trades) * 100 if trades else 0
    return balance, trades, win_rate

def walk_forward(df, signal_func, stop_atr=1.5, rr=3.0):
    """Walk-forward test"""
    fold_size = len(df) // 3
    results = []
    
    for fold in range(2):
        start = (fold + 1) * fold_size
        end = (fold + 2) * fold_size
        df_test = df.iloc[start:end].copy()
        
        balance, trades, win_rate = backtest_strategy(df_test, signal_func, stop_atr, rr)
        pnl = balance - 10000
        results.append({'pnl': pnl, 'trades': len(trades), 'win_rate': win_rate})
    
    avg_pnl = np.mean([r['pnl'] for r in results])
    avg_trades = np.mean([r['trades'] for r in results])
    avg_wr = np.mean([r['win_rate'] for r in results])
    
    return avg_pnl, results, avg_trades, avg_wr

# Calculate base indicators
def add_indicators(df):
    h, l, c = df['high'], df['low'], df['close']
    
    # ATR
    tr = pd.concat([abs(h - l), abs(h - c.shift()), abs(l - c.shift())], axis=1).max(axis=1)
    df['atr'] = tr.rolling(14).mean()
    
    # EMAs
    df['ema_20'] = c.ewm(span=20).mean()
    df['ema_50'] = c.ewm(span=50).mean()
    df['ema_200'] = c.ewm(span=200).mean()
    
    # RSI
    delta = c.diff()
    gain = (delta.where(delta > 0, 0)).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # MACD
    ema_12 = c.ewm(span=12).mean()
    ema_26 = c.ewm(span=26).mean()
    df['macd'] = ema_12 - ema_26
    df['macd_signal'] = df['macd'].ewm(span=9).mean()
    
    # Bollinger Bands
    df['bb_mid'] = c.rolling(20).mean()
    df['bb_std'] = c.rolling(20).std()
    df['bb_upper'] = df['bb_mid'] + (2 * df['bb_std'])
    df['bb_lower'] = df['bb_mid'] - (2 * df['bb_std'])
    
    # Donchian
    df['hh'] = h.shift(1).rolling(15).max()
    df['ll'] = l.shift(1).rolling(15).min()
    
    # Volume (if available, otherwise use range as proxy)
    if 'tick_volume' in df.columns:
        df['volume_ma'] = df['tick_volume'].rolling(20).mean()
    else:
        df['volume_ma'] = (h - l).rolling(20).mean()
    
    return df.dropna()

df = add_indicators(df)

# ============================================================================
# STRATEGY DEFINITIONS
# ============================================================================

strategies = []

# STRATEGY 1: Current Donchian (baseline)
def donchian_breakout(df):
    atr_fast = df['atr']
    atr_slow = df['atr'].rolling(50).mean()
    regime = (atr_fast / atr_slow) > 1.1
    
    h, l = df['high'], df['low']
    candle_range = h - l
    atr_avg = atr_fast.rolling(10).mean()
    impulse = candle_range > (1.25 * atr_avg)
    
    long_sig = regime & (df['close'] > df['hh']) & impulse
    short_sig = regime & (df['close'] < df['ll']) & impulse
    return long_sig, short_sig

avg, results, trades, wr = walk_forward(df, donchian_breakout, 1.5, 3.0)
strategies.append(('Donchian Breakout (current)', avg, trades, wr, results))

# STRATEGY 2: RSI Mean Reversion
def rsi_mean_reversion(df):
    long_sig = (df['rsi'] < 30) & (df['rsi'].shift(1) >= 30)  # Oversold bounce
    short_sig = (df['rsi'] > 70) & (df['rsi'].shift(1) <= 70)  # Overbought drop
    return long_sig, short_sig

avg, results, trades, wr = walk_forward(df, rsi_mean_reversion, 2.0, 2.0)
strategies.append(('RSI Mean Reversion', avg, trades, wr, results))

# STRATEGY 3: Bollinger Band Bounce
def bb_bounce(df):
    long_sig = (df['close'] < df['bb_lower']) & (df['close'].shift(1) >= df['bb_lower'])
    short_sig = (df['close'] > df['bb_upper']) & (df['close'].shift(1) <= df['bb_upper'])
    return long_sig, short_sig

avg, results, trades, wr = walk_forward(df, bb_bounce, 2.0, 2.5)
strategies.append(('Bollinger Band Bounce', avg, trades, wr, results))

# STRATEGY 4: EMA Crossover  
def ema_crossover(df):
    long_sig = (df['ema_20'] > df['ema_50']) & (df['ema_20'].shift(1) <= df['ema_50'].shift(1))
    short_sig = (df['ema_20'] < df['ema_50']) & (df['ema_20'].shift(1) >= df['ema_50'].shift(1))
    return long_sig, short_sig

avg, results, trades, wr = walk_forward(df, ema_crossover, 2.0, 3.0)
strategies.append(('EMA Crossover (20/50)', avg, trades, wr, results))

# STRATEGY 5: MACD Crossover
def macd_cross(df):
    long_sig = (df['macd'] > df['macd_signal']) & (df['macd'].shift(1) <= df['macd_signal'].shift(1))
    short_sig = (df['macd'] < df['macd_signal']) & (df['macd'].shift(1) >= df['macd_signal'].shift(1))
    return long_sig, short_sig

avg, results, trades, wr = walk_forward(df, macd_cross, 2.0, 3.0)
strategies.append(('MACD Crossover', avg, trades, wr, results))

# STRATEGY 6: EMA Pullback (trend following with retracement)
def ema_pullback(df):
    uptrend = df['close'] > df['ema_200']
    downtrend = df['close'] < df['ema_200']
    
    # Long: uptrend + price pulls back to EMA20
    long_sig = uptrend & (df['close'] < df['ema_20']) & (df['close'].shift(1) >= df['ema_20'].shift(1))
    
    # Short: downtrend + price rallies to EMA20
    short_sig = downtrend & (df['close'] > df['ema_20']) & (df['close'].shift(1) <= df['ema_20'].shift(1))
    
    return long_sig, short_sig

avg, results, trades, wr = walk_forward(df, ema_pullback, 1.5, 3.0)
strategies.append(('EMA Pullback (Trend+Retrace)', avg, trades, wr, results))

# STRATEGY 7: ATR Expansion (volatility breakout)
def atr_expansion(df):
    atr_avg = df['atr'].rolling(20).mean()
    atr_expanding = df['atr'] > (atr_avg * 1.5)  # ATR spikes
    
    # Trade breakouts when volatility expands
    long_sig = atr_expanding & (df['close'] > df['hh'])
    short_sig = atr_expanding & (df['close'] < df['ll'])
    
    return long_sig, short_sig

avg, results, trades, wr = walk_forward(df, atr_expansion, 1.5, 3.0)
strategies.append(('ATR Expansion Breakout', avg, trades, wr, results))

# STRATEGY 8: Simple Support/Resistance
def support_resistance(df):
    # Use rolling highs/lows as S/R
    resistance = df['high'].rolling(50).max()
    support = df['low'].rolling(50).min()
    
    # Breakout above resistance
    long_sig = (df['close'] > resistance.shift(1)) & (df['close'].shift(1) <= resistance.shift(2))
    
    # Breakdown below support
    short_sig = (df['close'] < support.shift(1)) & (df['close'].shift(1) >= support.shift(2))
    
    return long_sig, short_sig

avg, results, trades, wr = walk_forward(df, support_resistance, 2.0, 3.0)
strategies.append(('Support/Resistance Break', avg, trades, wr, results))

# Sort by performance
strategies.sort(key=lambda x: x[1], reverse=True)

# Display results
print("\nRESULTS (sorted best to worst):")
print("="*70)
print(f"{'#':2} {'Strategy':30} {'Avg PnL':>10} {'Trades':>7} {'Win Rate':>9}")
print("-"*70)

baseline_pnl = next(s[1] for s in strategies if s[0] == 'Donchian Breakout (current)')

for i, (name, avg_pnl, avg_trades, avg_wr, folds) in enumerate(strategies, 1):
    improvement = ((avg_pnl - baseline_pnl) / baseline_pnl * 100) if baseline_pnl != 0 else 0
    status = "🏆" if i == 1 else "✅" if avg_pnl > baseline_pnl * 1.10 else "⚠️" if avg_pnl > baseline_pnl else "❌"
    
    print(f"{i:2d}. {status} {name:28} ${avg_pnl:8.2f}   {avg_trades:5.0f}   {avg_wr:6.1f}%")
    print(f"      Folds: ${folds[0]['pnl']:7.2f} (WR:{folds[0]['win_rate']:4.1f}%), ${folds[1]['pnl']:7.2f} (WR:{folds[1]['win_rate']:4.1f}%)")

best = strategies[0]
print("\n" + "="*70)
print("🏆 BEST STRATEGY FOUND")
print("="*70)
print(f"Strategy: {best[0]}")
print(f"Expected: ${best[1]:.2f}/fold")
print(f"Avg Trades: {best[2]:.0f} per fold")
print(f"Win Rate: {best[3]:.1f}%")
print(f"Improvement vs baseline: {((best[1] - baseline_pnl) / baseline_pnl * 100):+.1f}%")

if best[1] > baseline_pnl * 1.20:
    print("\n🎯 MAJOR FIND: This strategy is 20%+ better than current!")
    print("   Recommend switching to this strategy.")
elif best[1] > baseline_pnl * 1.10:
    print("\n✅ GOOD FIND: This strategy is 10-20% better.")
    print("   Consider testing live before switching.")
elif best[0] == 'Donchian Breakout (current)':
    print("\n⚠️ NO BETTER STRATEGY: Current Donchian is already the best!")
    print("   Stick with what you have.")
else:
    print("\n⚠️ MARGINAL: <10% improvement, probably not worth switching.")
