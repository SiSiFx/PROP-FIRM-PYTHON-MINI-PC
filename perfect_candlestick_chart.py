"""
Perfect Japanese Candlestick Chart using mplfinance
Professional TradingView-style chart for Vision AI
"""
import mplfinance as mpf
import pandas as pd
import matplotlib.pyplot as plt

def create_perfect_candlestick_chart(df, signal_type, filename='perfect_chart.png'):
    """
    Crée un chart PARFAIT avec vraies bougies japonaises
    Style: TradingView professionnel
    """
    
    # Prepare data (last 50 bars)
    df_chart = df.tail(50).copy()
    
    # Convert time to datetime index (required by mplfinance)
    df_chart['datetime'] = pd.to_datetime(df_chart['time'], unit='s')
    df_chart.set_index('datetime', inplace=True)
    
    # Prepare data format for mplfinance (OHLC)
    ohlc_data = df_chart[['open', 'high', 'low', 'close']].copy()
    
    # Add volume if exists (optional)
    if 'volume' in df_chart.columns:
        ohlc_data['volume'] = df_chart['volume']
    
    # Prepare additional plots (Donchian channels)
    addplots = []
    
    if 'hh' in df_chart.columns:
        addplots.append(mpf.make_addplot(df_chart['hh'], 
                                         color='lime', 
                                         linestyle='--', 
                                         width=1.5,
                                         label='Donchian High'))
    
    if 'll' in df_chart.columns:
        addplots.append(mpf.make_addplot(df_chart['ll'], 
                                         color='red', 
                                         linestyle='--', 
                                         width=1.5,
                                         label='Donchian Low'))
    
    if 'atr' in df_chart.columns:
        addplots.append(mpf.make_addplot(df_chart['atr'], 
                                         panel=1,
                                         color='cyan',
                                         ylabel='ATR',
                                         secondary_y=False))
    
    # Mark signal bar
    signal_marker = [None] * len(df_chart)
    signal_marker[-1] = df_chart['close'].iloc[-1]
    signal_series = pd.Series(signal_marker, index=df_chart.index)
    
    if signal_type == 'LONG':
        marker_style = '^'
        marker_color = 'gold'
        marker_size = 200
    else:
        marker_style = 'v'
        marker_color = 'orange'
        marker_size = 200
    
    addplots.append(mpf.make_addplot(signal_series, 
                                     type='scatter',
                                     markersize=marker_size,
                                     marker=marker_style,
                                     color=marker_color))
    
    # Style configuration (TradingView-like dark theme)
    style = mpf.make_mpf_style(
        base_mpf_style='charles',
        marketcolors=mpf.make_marketcolors(
            up='#26A69A',      # Vert pour hauss
            down='#EF5350',    # Rouge pour baisse
            edge='inherit',
            wick={'up':'#26A69A', 'down':'#EF5350'},
            volume='in',
            alpha=0.9
        ),
        rc={
            'font.size': 10,
            'axes.labelcolor': 'white',
            'axes.edgecolor': '#2E3440',
            'xtick.color': 'white',
            'ytick.color': 'white',
            'figure.facecolor': '#1E2229',
            'axes.facecolor': '#1E2229',
            'savefig.facecolor': '#1E2229'
        },
        gridcolor='#2E3440',
        gridstyle=':',
        y_on_right=False
    )
    
    # Create the plot
    fig, axes = mpf.plot(
        ohlc_data,
        type='candle',
        style=style,
        title=f'\\n{signal_type} SIGNAL - NAS100 M15\\n',
        ylabel='Price ($)',
        volume=False,
        addplot=addplots if addplots else None,
        figsize=(16, 10),
        panel_ratios=(3, 1) if 'atr' in df_chart.columns else (1,),
        returnfig=True,
        warn_too_much_data=999
    )
    
    # Add signal annotation
    ax = axes[0]
    last_idx = len(df_chart) - 1
    last_close = df_chart['close'].iloc[-1]
    
    if signal_type == 'LONG':
        y_pos = df_chart['low'].iloc[-1] - 15
        va = 'top'
    else:
        y_pos = df_chart['high'].iloc[-1] + 15
        va = 'bottom'
    
    ax.text(last_idx, y_pos,
           f'  {signal_type} SIGNAL  ',
           color='white',
           fontsize=12,
           weight='bold',
           ha='center',
           va=va,
           bbox=dict(boxstyle='round,pad=0.8',
                    facecolor=marker_color,
                    edgecolor='white',
                    linewidth=2,
                    alpha=0.9))
    
    # Add info box
    last_bar = df_chart.iloc[-1]
    info_text = (f"Entry: ${last_bar['close']:.2f}\\n"
                f"ATR: {last_bar.get('atr', 0):.2f}\\n"
                f"Regime: {'✓' if last_bar.get('regime', False) else '✗'}\\n"
                f"Impulse: {'✓' if last_bar.get('impulse', False) else '✗'}")
    
    ax.text(0.02, 0.98, info_text,
           transform=ax.transAxes,
           fontsize=10,
           verticalalignment='top',
           bbox=dict(boxstyle='round',
                    facecolor='#2E3440',
                    edgecolor='white',
                    alpha=0.9),
           color='white',
           family='monospace')
    
    # Save
    plt.savefig(filename, dpi=150, bbox_inches='tight')
    plt.close()
    
    print(f"✅ Perfect candlestick chart saved: {filename}")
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
    
    print("\\nGenerating PERFECT candlestick chart...")
    chart_path = create_perfect_candlestick_chart(df.tail(100), 'LONG')
    
    print(f"\\n📊 Chart generated: {chart_path}")
    print("Check this file - VRAIES bougies japonaises!")
