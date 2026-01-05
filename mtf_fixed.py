"""
Fixed Multi-TimeFrame Chart - Displays H4, H1, and M15 properly
Uses separate plots combined into one image
"""
import mplfinance as mpf
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
import matplotlib.image as mpimg
from PIL import Image

def create_working_mtf_chart(df_m15, signal_type, filename='mtf_working.png'):
    """
    Crée un chart MTF qui MARCHE - avec H4, H1, M15 visibles
    Génère 3 charts séparés puis les combine
    """
    
    # Prepare data
    df_m15_indexed = df_m15.copy()
    df_m15_indexed['datetime'] = pd.to_datetime(df_m15_indexed['time'], unit='s')
    df_m15_indexed.set_index('datetime', inplace=True)
    
    # Resample to H1 and H4
    df_h1 = df_m15_indexed.resample('1h').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last'
    }).dropna()
    
    df_h4 = df_m15_indexed.resample('4h').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last'
    }).dropna()
    
    # Take last N bars
    df_h4_chart = df_h4.tail(24)
    df_h1_chart = df_h1.tail(48)
    df_m15_chart = df_m15_indexed.tail(96)
    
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
            'font.size': 10,
            'axes.labelcolor': 'white',
            'xtick.color': 'white',
            'ytick.color': 'white',
            'figure.facecolor': '#1E2229',
            'axes.facecolor': '#1E2229',
        },
        gridcolor='#2E3440',
        gridstyle=':',
        y_on_right=False
    )
    
    # === Generate H4 chart ===
    fig_h4, axes_h4 = mpf.plot(
        df_h4_chart,
        type='candle',
        style=style,
        title='\\n📊 H4  - Trend Général',
        ylabel='',
        figsize=(16, 3),
        returnfig=True,
        volume=False,
        warn_too_much_data=999
    )
    
    # Add MA to H4
    ax_h4 = axes_h4[0]
    ma_h4 = df_h4_chart['close'].rolling(10).mean()
    ax_h4.plot(ma_h4.index, ma_h4.values, color='#FFD700', linewidth=2, alpha=0.7, label='MA10')
    ax_h4.legend(loc='upper left', fontsize=9, facecolor='#2E3440', labelcolor='white')
    
    fig_h4.savefig('temp_h4.png', dpi=150, facecolor='#1E2229', bbox_inches='tight')
    plt.close(fig_h4)
    
    # === Generate H1 chart ===
    fig_h1, axes_h1 = mpf.plot(
        df_h1_chart,
        type='candle',
        style=style,
        title='\\n📊 H1 - Trend Moyen Terme',
        ylabel='Price ($)',
        figsize=(16, 3),
        returnfig=True,
        volume=False,
        warn_too_much_data=999
    )
    
    # Add MA to H1
    ax_h1 = axes_h1[0]
    ma_h1 = df_h1_chart['close'].rolling(20).mean()
    ax_h1.plot(ma_h1.index, ma_h1.values, color='#00D9FF', linewidth=2, alpha=0.7, label='MA20')
    ax_h1.legend(loc='upper left', fontsize=9, facecolor='#2E3440', labelcolor='white')
    
    fig_h1.savefig('temp_h1.png', dpi=150, facecolor='#1E2229', bbox_inches='tight')
    plt.close(fig_h1)
    
    # === Generate M15 chart with signal ===
    addplots_m15 = []
    
    # Donchian
    if 'hh' in df_m15_chart.columns:
        addplots_m15.append(mpf.make_addplot(df_m15_chart['hh'], color='lime', linestyle='--', width=1.5))
    if 'll' in df_m15_chart.columns:
        addplots_m15.append(mpf.make_addplot(df_m15_chart['ll'], color='red', linestyle='--', width=1.5))
    
    # Signal marker
    import numpy as np
    signal_marker = pd.Series([np.nan] * len(df_m15_chart), index=df_m15_chart.index)
    signal_marker.iloc[-1] = df_m15_chart['close'].iloc[-1]
    marker_style = '^' if signal_type == 'LONG' else 'v'
    marker_color = 'gold' if signal_type == 'LONG' else 'orange'
    addplots_m15.append(mpf.make_addplot(signal_marker, type='scatter', markersize=200, 
                                         marker=marker_style, color=marker_color))
    
    fig_m15, axes_m15 = mpf.plot(
        df_m15_chart,
        type='candle',
        style=style,
        title=f'\\n📊 M15 - {signal_type} SIGNAL Entry',
        ylabel='Price ($)',
        figsize=(16, 4),
        addplot=addplots_m15 if addplots_m15 else None,
        returnfig=True,
        volume=False,
        warn_too_much_data=999
    )
    
    # Info box
    ax_m15 = axes_m15[0]
    last_bar = df_m15_chart.iloc[-1]
    info_text = (f"Entry: ${last_bar['close']:.2f}\\n"
                f"ATR: {last_bar.get('atr', 0):.2f}\\n"
                f"Regime: {'✓' if last_bar.get('regime', False) else '✗'}\\n"
                f"Impulse: {'✓' if last_bar.get('impulse', False) else '✗'}")
    
    ax_m15.text(0.02, 0.98, info_text,
               transform=ax_m15.transAxes,
               fontsize=9,
               verticalalignment='top',
               bbox=dict(boxstyle='round', facecolor='#2E3440', edgecolor='white', alpha=0.9),
               color='white',
               family='monospace')
    
    fig_m15.savefig('temp_m15.png', dpi=150, facecolor='#1E2229', bbox_inches='tight')
    plt.close(fig_m15)
    
    # === Combine all 3 charts into one ===
    img_h4 = Image.open('temp_h4.png')
    img_h1 = Image.open('temp_h1.png')
    img_m15 = Image.open('temp_m15.png')
    
    # Calculate total height
    total_width = max(img_h4.width, img_h1.width, img_m15.width)
    total_height = img_h4.height + img_h1.height + img_m15.height + 100  # +100 for title
    
    # Create combined image
    combined = Image.new('RGB', (total_width, total_height), color='#1E2229')
    
    # Paste charts
    y_offset = 80
    combined.paste(img_h4, (0, y_offset))
    y_offset += img_h4.height
    combined.paste(img_h1, (0, y_offset))
    y_offset += img_h1.height
    combined.paste(img_m15, (0, y_offset))
    
    # Add main title
    from PIL import ImageDraw, ImageFont
    draw = ImageDraw.Draw(combined)
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except:
        font = ImageFont.load_default()
    
    draw.text((total_width // 2, 30), "🔍 MULTI-TIMEFRAME ANALYSIS - NAS100", 
             fill='white', anchor='mm', font=font)
    
    # Save
    combined.save(filename, quality=95)
    
    # Clean up temp files
    import os
    os.remove('temp_h4.png')
    os.remove('temp_h1.png')
    os.remove('temp_m15.png')
    
    print(f"✅ MTF Chart (WORKING) saved: {filename}")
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
    
    print(f"Total M15 bars: {len(df_m15)}")
    print("\\nGenerating MTF chart (FIXED VERSION)...")
    chart_path = create_working_mtf_chart(df_m15, 'LONG')
    
    print(f"\\n✅ Chart saved: {chart_path}")
    print("\\n📊 Ce chart montre VRAIMENT:")
    print("  - H4: 24 bougies (visible!)")
    print("  - H1: 48 bougies (visible!)")
    print("  - M15: 96 bougies + signal (visible!)")
    print("\\n👁️ Vision AI peut maintenant voir TOUT!")
