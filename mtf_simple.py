"""
Simple MTF Chart - H4, H1, M15 tous visibles
Version simplifiée qui marche à coup sûr
"""
import mplfinance as mpf
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

def create_simple_mtf(df_m15, signal_type='LONG', filename='mtf_simple.png'):
    """Version simple qui MARCHE"""
    
    # Prepare data
    df_m15_indexed = df_m15.copy()
    df_m15_indexed['datetime'] = pd.to_datetime(df_m15_indexed['time'], unit='s')
    df_m15_indexed.set_index('datetime', inplace=True)
    
    # Resample
    df_h1 = df_m15_indexed.resample('1h').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'
    }).dropna()
    
    df_h4 = df_m15_indexed.resample('4h').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'
    }).dropna()
    
    # Create figure
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(16, 12), facecolor='#0E1117')
    
    # Style dark
    for ax in [ax1, ax2, ax3]:
        ax.set_facecolor('#1E2229')
        ax.tick_params(colors='white')
        ax.spines['top'].set_color('#2E3440')
        ax.spines['right'].set_color('#2E3440')
        ax.spines['left'].set_color('white')
        ax.spines['bottom'].set_color('white')
        ax.grid(True, alpha=0.15, color='white', linestyle=':')
    
    # === H4 Chart ===
    df_h4_chart = df_h4.tail(30)
    mpf.plot(df_h4_chart, type='candle', ax=ax1, volume=False,
             style='charles', warn_too_much_data=999)
    ax1.set_title('📊 H4 - Trend Général', color='white', fontsize=14, weight='bold')
    ax1.set_ylabel('Price', color='white')
    
    # === H1 Chart ===
    df_h1_chart = df_h1.tail(50)
    mpf.plot(df_h1_chart, type='candle', ax=ax2, volume=False,
             style='charles', warn_too_much_data=999)
    ax2.set_title('📊 H1 - Trend Moyen Terme', color='white', fontsize=14, weight='bold')
    ax2.set_ylabel('Price', color='white')
    
    # === M15 Chart ===
    df_m15_chart = df_m15_indexed.tail(100)
    
    # Addplots for M15
    addplots = []
    if 'hh' in df_m15_chart.columns:
        addplots.append(mpf.make_addplot(df_m15_chart['hh'], color='lime', linestyle='--', width=1.5))
    if 'll' in df_m15_chart.columns:
        addplots.append(mpf.make_addplot(df_m15_chart['ll'], color='red', linestyle='--', width=1.5))
    
    # Signal
    signal_marker = pd.Series([np.nan] * len(df_m15_chart), index=df_m15_chart.index)
    signal_marker.iloc[-1] = df_m15_chart['close'].iloc[-1]
    marker = '^' if signal_type == 'LONG' else 'v'
    color = 'gold' if signal_type == 'LONG' else 'orange'
    addplots.append(mpf.make_addplot(signal_marker, type='scatter', markersize=200, marker=marker, color=color))
    
    mpf.plot(df_m15_chart, type='candle', ax=ax3, volume=False,
             addplot=addplots, style='charles', warn_too_much_data=999)
    ax3.set_title(f'📊 M15 - {signal_type} SIGNAL Entry', color='white', fontsize=14, weight='bold')
    ax3.set_ylabel('Price', color='white')
    ax3.set_xlabel('Time', color='white')
    
    # Info box
    last_bar = df_m15_chart.iloc[-1]
    info = f"Entry: ${last_bar['close']:.2f}\\nATR: {last_bar.get('atr', 0):.2f}\\nRegime: {'✓' if last_bar.get('regime', False) else '✗'}\\nImpulse: {'✓' if last_bar.get('impulse', False) else '✗'}"
    ax3.text(0.02, 0.98, info, transform=ax3.transAxes, fontsize=10, verticalalignment='top',
            bbox=dict(boxstyle='round', facecolor='#2E3440', edgecolor='white', alpha=0.9),
            color='white', family='monospace')
    
    # Main title
    fig.suptitle('🔍 MULTI-TIMEFRAME ANALYSIS - NAS100', color='white', fontsize=16, weight='bold', y=0.995)
    
    plt.tight_layout()
    plt.savefig(filename, dpi=150, facecolor='#0E1117', bbox_inches='tight')
    plt.close()
    
    print(f"✅ Simple MTF chart: {filename}")
    print(f"   H4: {len(df_h4_chart)} bars")
    print(f"   H1: {len(df_h1_chart)} bars")
    print(f"   M15: {len(df_m15_chart)} bars")
    return filename


if __name__ == "__main__":
    from backtest_engine import load_and_resample_data, calculate_indicators
    
    df = load_and_resample_data('data/QT_USTEC_M15_20260105.csv', 'M15')
    params = {'regime_threshold': 1.1, 'donchian': 15, 'impulse_lookback': 10, 
              'impulse_mult': 1.25, 'stop_atr': 1.5, 'reward_ratio': 3.0}
    df = calculate_indicators(df, params)
    
    print(f"Total M15 bars: {len(df)}")
    create_simple_mtf(df, 'LONG')
