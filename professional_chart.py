"""
Professional Chart Generator for Vision AI
Clean, beautiful, easy to analyze
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mplfinance.original_flavor import candlestick_ohlc
import matplotlib.dates as mdates
import pandas as pd
import numpy as np

def generate_professional_entry_chart(df, signal_type, filename='entry_setup_pro.png'):
    """
    Génère un chart PROFESSIONNEL pour analyse Vision
    Style: TradingView-like, clean, lisible
    """
    
    # Prepare data (last 50 bars)
    df_chart = df.tail(50).copy().reset_index(drop=True)
    
    # Convert time to matplotlib dates
    df_chart['time_dt'] = pd.to_datetime(df_chart['time'], unit='s')
    df_chart['date_num'] = mdates.date2num(df_chart['time_dt'])
    
    # Prepare OHLC for candlestick
    ohlc = df_chart[['date_num', 'open', 'high', 'low', 'close']].values
    
    # Create figure with 2 subplots
    fig = plt.figure(figsize=(16, 10), facecolor='#0E1117')
    
    # Grid layout: main chart + volume/indicators
    ax1 = plt.subplot2grid((5, 1), (0, 0), rowspan=4, facecolor='#0E1117')
    ax2 = plt.subplot2grid((5, 1), (4, 0), sharex=ax1, facecolor='#0E1117')
    
    # ===== MAIN CHART: Candlesticks =====
    
    # Candlestick colors
    candlestick_ohlc(ax1, ohlc, width=0.6, 
                     colorup='#26A69A', colordown='#EF5350',
                     alpha=0.9)
    
    # Highlight last candle (signal bar)
    last_idx = len(df_chart) - 1
    last_candle = ohlc[last_idx]
    
    if signal_type == 'LONG':
        signal_color = '#FFD700'  # Gold
        arrow_y = last_candle[3]  # Low
        arrow_offset = -15
        arrow_direction = '^'
    else:
        signal_color = '#FF6B6B'  # Coral red
        arrow_y = last_candle[2]  # High
        arrow_offset = 15
        arrow_direction = 'v'
    
    # Mark signal bar
    ax1.scatter(last_candle[0], arrow_y, 
               marker=arrow_direction, s=500, 
               color=signal_color, zorder=10, 
               edgecolors='white', linewidths=2)
    
    # Add signal text
    ax1.text(last_candle[0], arrow_y + arrow_offset,
            f'{signal_type} SIGNAL',
            color=signal_color, fontsize=14, weight='bold',
            ha='center', va='bottom' if signal_type == 'LONG' else 'top',
            bbox=dict(boxstyle='round,pad=0.5', 
                     facecolor='#0E1117', 
                     edgecolor=signal_color, linewidth=2))
    
    # ===== DONCHIAN CHANNELS =====
    if 'hh' in df_chart.columns and 'll' in df_chart.columns:
        ax1.plot(df_chart['date_num'], df_chart['hh'], 
                color='#4CAF50', linestyle='--', linewidth=2, 
                alpha=0.7, label='Donchian High')
        ax1.plot(df_chart['date_num'], df_chart['ll'], 
                color='#F44336', linestyle='--', linewidth=2, 
                alpha=0.7, label='Donchian Low')
        
        # Fill between
        ax1.fill_between(df_chart['date_num'], 
                        df_chart['ll'], df_chart['hh'],
                        alpha=0.05, color='#90CAF9')
    
    # ===== STYLING MAIN CHART =====
    ax1.set_title(f'📊 ENTRY SETUP - {signal_type} - NAS100 M15', 
                 fontsize=18, weight='bold', color='white', pad=20)
    ax1.set_ylabel('Price ($)', fontsize=12, color='white', weight='bold')
    ax1.tick_params(colors='white', labelsize=10)
    ax1.spines['top'].set_color('#1E2732')
    ax1.spines['right'].set_color('#1E2732')
    ax1.spines['left'].set_color('white')
    ax1.spines['bottom'].set_color('white')
    ax1.grid(True, alpha=0.15, color='white', linestyle=':')
    ax1.legend(loc='upper left', fontsize=10, 
              facecolor='#1E2732', edgecolor='white',
              labelcolor='white')
    
    # ===== ATR SUBPLOT =====
    if 'atr' in df_chart.columns:
        ax2.plot(df_chart['date_num'], df_chart['atr'], 
                color='#00D9FF', linewidth=2, label='ATR (Volatility)')
        ax2.fill_between(df_chart['date_num'], 0, df_chart['atr'],
                        alpha=0.3, color='#00D9FF')
        
        # Add horizontal line for average
        atr_avg = df_chart['atr'].mean()
        ax2.axhline(y=atr_avg, color='#FFD700', 
                   linestyle='--', linewidth=1, alpha=0.5)
    
    # ===== STYLING ATR =====
    ax2.set_xlabel('Time', fontsize=12, color='white', weight='bold')
    ax2.set_ylabel('ATR', fontsize=10, color='white', weight='bold')
    ax2.tick_params(colors='white', labelsize=9)
    ax2.spines['top'].set_color('#1E2732')
    ax2.spines['right'].set_color('#1E2732')
    ax2.spines['left'].set_color('white')
    ax2.spines['bottom'].set_color('white')
    ax2.grid(True, alpha=0.15, color='white', linestyle=':')
    ax2.legend(loc='upper left', fontsize=9,
              facecolor='#1E2732', edgecolor='white',
              labelcolor='white')
    
    # ===== TIME AXIS =====
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha='right', color='white')
    plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45, ha='right', color='white')
    
    # ===== INFO BOX =====
    last_bar = df_chart.iloc[-1]
    info_text = f"""
    Entry: ${last_bar['close']:.2f}
    ATR: {last_bar.get('atr', 0):.2f}
    Regime: {'✓' if last_bar.get('regime', False) else '✗'}
    Impulse: {'✓' if last_bar.get('impulse', False) else '✗'}
    """
    
    ax1.text(0.02, 0.98, info_text,
            transform=ax1.transAxes,
            fontsize=10, verticalalignment='top',
            bbox=dict(boxstyle='round', facecolor='#1E2732', 
                     edgecolor='white', alpha=0.9),
            color='white', family='monospace')
    
    plt.tight_layout()
    plt.savefig(filename, dpi=150, facecolor='#0E1117', 
               bbox_inches='tight')
    plt.close()
    
    print(f"✅ Professional chart saved: {filename}")
    return filename


# Test
if __name__ == "__main__":
    from backtest_engine import load_and_resample_data, calculate_indicators
    
    print("Loading data...")
    df = load_and_resample_data('data/QT_USTEC_M15_20260105.csv', 'M15')
    
    params = {
        'regime_threshold': 1.1,
        'donchian': 15,
        'impulse_lookback': 10,
        'impulse_mult': 1.25,
        'stop_atr': 1.5,
        'reward_ratio': 3.0
    }
    
    df = calculate_indicators(df, params)
    
    print("Generating professional chart...")
    chart_path = generate_professional_entry_chart(df.tail(100), 'LONG')
    
    print(f"\n📊 Chart generated: {chart_path}")
    print("Open this file to see the beautiful chart!")
