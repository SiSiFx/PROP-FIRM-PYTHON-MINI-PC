"""
Multi-TimeFrame Chart Generator
Montre M15 + H1 + H4 sur le même graphique pour analyse Vision complète
"""
import mplfinance as mpf
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

def create_mtf_chart(df_m15, signal_type, filename='mtf_chart.png'):
    """
    Crée un chart Multi-TimeFrame (MTF)
    
    Layout:
    - Top: H4 (trend général)
    - Middle: H1 (trend moyen terme)
    - Bottom: M15 (entrée précise) + ATR
    """
    
    # Resample to H1 and H4
    df_m15_indexed = df_m15.copy()
    df_m15_indexed['datetime'] = pd.to_datetime(df_m15_indexed['time'], unit='s')
    df_m15_indexed.set_index('datetime', inplace=True)
    
    # H1 data
    df_h1 = df_m15_indexed.resample('1H').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last'
    }).dropna()
    
    # H4 data
    df_h4 = df_m15_indexed.resample('4H').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last'
    }).dropna()
    
    # Take last N bars
    df_h4_chart = df_h4.tail(20)
    df_h1_chart = df_h1.tail(30)
    df_m15_chart = df_m15_indexed.tail(50)
    
    # Create figure with GridSpec for custom layout
    fig = plt.figure(figsize=(18, 12), facecolor='#0E1117')
    gs = GridSpec(4, 1, height_ratios=[1, 1, 1.5, 0.5], hspace=0.3)
    
    # Style
    style = mpf.make_mpf_style(
        base_mpf_style='charles',
        marketcolors=mpf.make_marketcolors(
            up='#26A69A',
            down='#EF5350',
            edge='inherit',
            wick={'up':'#26A69A', 'down':'#EF5350'},
            alpha=0.9
        ),
        rc={
            'font.size': 9,
            'axes.labelcolor': 'white',
            'xtick.color': 'white',
            'ytick.color': 'white',
            'axes.facecolor': '#1E2229',
        },
        gridcolor='#2E3440',
        gridstyle=':',
        y_on_right=False
    )
    
    # ===== H4 CHART (Top) =====
    ax_h4 = plt.subplot(gs[0])
    mpf.plot(df_h4_chart, type='candle', style=style, ax=ax_h4,
             ylabel='', volume=False, warn_too_much_data=999)
    ax_h4.set_title('📊 H4 - Trend Général', color='white', fontsize=12, weight='bold', pad=10)
    ax_h4.set_facecolor('#1E2229')
    ax_h4.grid(True, alpha=0.15, color='white', linestyle=':')
    
    # Add trend line
    if len(df_h4_chart) >= 10:
        ma_h4 = df_h4_chart['close'].rolling(10).mean()
        ax_h4.plot(ma_h4.index, ma_h4.values, color='#FFD700', linewidth=2, alpha=0.7, label='MA10')
        ax_h4.legend(loc='upper left', fontsize=8, facecolor='#2E3440', edgecolor='white', labelcolor='white')
    
    # ===== H1 CHART (Middle) =====
    ax_h1 = plt.subplot(gs[1])
    mpf.plot(df_h1_chart, type='candle', style=style, ax=ax_h1,
             ylabel='Price ($)', volume=False, warn_too_much_data=999)
    ax_h1.set_title('📊 H1 - Trend Moyen Terme', color='white', fontsize=12, weight='bold', pad=10)
    ax_h1.set_facecolor('#1E2229')
    ax_h1.grid(True, alpha=0.15, color='white', linestyle=':')
    
    # Add MA
    if len(df_h1_chart) >= 20:
        ma_h1 = df_h1_chart['close'].rolling(20).mean()
        ax_h1.plot(ma_h1.index, ma_h1.values, color='#00D9FF', linewidth=2, alpha=0.7, label='MA20')
        ax_h1.legend(loc='upper left', fontsize=8, facecolor='#2E3440', edgecolor='white', labelcolor='white')
    
    # ===== M15 CHART (Bottom - Entry setup) =====
    ax_m15 = plt.subplot(gs[2])
    
    # Prepare addplots for M15
    addplots_m15 = []
    
    # Donchian channels
    if 'hh' in df_m15_chart.columns:
        addplots_m15.append(mpf.make_addplot(df_m15_chart['hh'],
                                             color='lime',
                                             linestyle='--',
                                             width=1.5,
                                             ax=ax_m15))
    
    if 'll' in df_m15_chart.columns:
        addplots_m15.append(mpf.make_addplot(df_m15_chart['ll'],
                                             color='red',
                                             linestyle='--',
                                             width=1.5,
                                             ax=ax_m15))
    
    # Signal marker
    signal_marker = pd.Series([None] * len(df_m15_chart), index=df_m15_chart.index)
    signal_marker.iloc[-1] = df_m15_chart['close'].iloc[-1]
    
    marker_style = '^' if signal_type == 'LONG' else 'v'
    marker_color = 'gold' if signal_type == 'LONG' else 'orange'
    
    addplots_m15.append(mpf.make_addplot(signal_marker,
                                         type='scatter',
                                         markersize=200,
                                         marker=marker_style,
                                         color=marker_color,
                                         ax=ax_m15))
    
    mpf.plot(df_m15_chart, type='candle', style=style, ax=ax_m15,
             ylabel='Price ($)', volume=False, addplot=addplots_m15,
             warn_too_much_data=999)
    
    ax_m15.set_title(f'📊 M15 - {signal_type} SIGNAL ENTRY', 
                     color='white', fontsize=12, weight='bold', pad=10)
    ax_m15.set_facecolor('#1E2229')
    ax_m15.grid(True, alpha=0.15, color='white', linestyle=':')
    
    # Add signal annotation
    last_close = df_m15_chart['close'].iloc[-1]
    if signal_type == 'LONG':
        y_pos = df_m15_chart['low'].iloc[-1]
        va='top'
    else:
        y_pos = df_m15_chart['high'].iloc[-1]
        va='bottom'
    
    ax_m15.text(len(df_m15_chart)-1, y_pos,
               f'  {signal_type} SIGNAL  ',
               color='white',
               fontsize=11,
               weight='bold',
               ha='center',
               va=va,
               bbox=dict(boxstyle='round,pad=0.7',
                        facecolor=marker_color,
                        edgecolor='white',
                        linewidth=2,
                        alpha=0.9),
               transform=ax_m15.transData)
    
    # Info box on M15
    last_bar = df_m15_chart.iloc[-1]
    info_text = (f"Entry: ${last_bar['close']:.2f}\\n"
                f"ATR: {last_bar.get('atr', 0):.2f}\\n"
                f"Regime: {'✓' if last_bar.get('regime', False) else '✗'}\\n"
                f"Impulse: {'✓' if last_bar.get('impulse', False) else '✗'}")
    
    ax_m15.text(0.02, 0.98, info_text,
               transform=ax_m15.transAxes,
               fontsize=9,
               verticalalignment='top',
               bbox=dict(boxstyle='round',
                        facecolor='#2E3440',
                        edgecolor='white',
                        alpha=0.9),
               color='white',
               family='monospace')
    
    # ===== ATR SUBPLOT =====
    ax_atr = plt.subplot(gs[3])
    
    if 'atr' in df_m15_chart.columns:
        ax_atr.plot(df_m15_chart.index, df_m15_chart['atr'],
                   color='cyan', linewidth=2, label='ATR')
        ax_atr.fill_between(df_m15_chart.index, 0, df_m15_chart['atr'],
                           alpha=0.3, color='cyan')
        
        # Average line
        atr_avg = df_m15_chart['atr'].mean()
        ax_atr.axhline(y=atr_avg, color='gold', linestyle='--', linewidth=1, alpha=0.5)
    
    ax_atr.set_title('Volatility (ATR)', color='white', fontsize=10, pad=5)
    ax_atr.set_ylabel('ATR', color='white', fontsize=9)
    ax_atr.set_facecolor('#1E2229')
    ax_atr.tick_params(colors='white', labelsize=8)
    ax_atr.grid(True, alpha=0.15, color='white', linestyle=':')
    ax_atr.legend(loc='upper left', fontsize=8, facecolor='#2E3440', 
                 edgecolor='white', labelcolor='white')
    
    # Main title
    fig.suptitle('🔍 MULTI-TIMEFRAME ANALYSIS - NAS100',
                color='white', fontsize=16, weight='bold', y=0.98)
    
    # Save
    plt.savefig(filename, dpi=150, facecolor='#0E1117', bbox_inches='tight')
    plt.close()
    
    print(f"✅ MTF Chart saved: {filename}")
    return filename


# Test
if __name__ == "__main__":
    from backtest_engine import load_and_resample_data, calculate_indicators
    
    print("Loading M15 data...")
    df_m15 = load_and_resample_data('data/QT_USTEC_M15_20260105.csv', 'M15')
    
    params = {
        'regime_threshold': 1.1,
        'donchian': 15,
        'impulse_lookback': 10,
        'impulse_mult': 1.25,
        'stop_atr': 1.5,
        'reward_ratio': 3.0
    }
    
    df_m15 = calculate_indicators(df_m15, params)
    
    # Use ALL data (not just tail) for proper H1/H4 resampling
    print(f"Total M15 bars loaded: {len(df_m15)}")
    
    print("\\nGenerating Multi-TimeFrame chart...")
    chart_path = create_mtf_chart(df_m15, 'LONG')  # Use all data
    
    print(f"\\n📊 MTF Chart: {chart_path}")
    print("\\nCe chart montre:")
    print("  - H4: Trend général (20 dernières bougies)")
    print("  - H1: Trend moyen terme (30 dernières bougies)")
    print("  - M15: Setup d'entrée précis (50 dernières bougies)")
    print("  - ATR: Volatilité actuelle")
    print("\\n👁️ Vision AI peut maintenant voir le contexte COMPLET!")
