"""
Master MTF Vision Chart Generator
Produces a high-quality, professional image with M15, H1, and H4 timeframes 
all showing clear Japanese candlesticks for the Vision LLM.
"""
import mplfinance as mpf
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import os
from PIL import Image, ImageDraw, ImageFont

def create_mtf_vision_chart(df_m15, signal_type='LONG', filename='mtf_vision_final.png'):
    """
    Creates a professional MTF chart by generating 3 independent plots 
    and stacking them. This ensures each timeframe has its own scale 
    and clear, wide candlesticks.
    """
    
    # 1. Prepare Data
    df_m15_indexed = df_m15.copy()
    if 'time' in df_m15_indexed.columns:
        df_m15_indexed['datetime'] = pd.to_datetime(df_m15_indexed['time'], unit='s')
        df_m15_indexed.set_index('datetime', inplace=True)
    
    # Resample to H1 and H4
    # Note: Use '1h' and '4h' (lowercase is modern pandas standard)
    df_h1 = df_m15_indexed.resample('1h').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'
    }).dropna()
    
    df_h4 = df_m15_indexed.resample('4h').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'
    }).dropna()
    
    # Select bars for display - ZOOMED OUT
    # Increased from 40 to give broader context
    h4_data = df_h4.tail(100)  # ~400 hours
    h1_data = df_h1.tail(100)  # ~100 hours
    m15_data = df_m15_indexed.tail(120)  # ~30 hours
    
    # Style configuration
    mc = mpf.make_marketcolors(up='#26a69a', down='#ef5350', 
                               edge='inherit', wick='inherit', 
                               alpha=1.0)
    
    s = mpf.make_mpf_style(base_mpf_style='charles', marketcolors=mc, 
                           gridcolor='#2e3440', gridstyle=':',
                           facecolor='#1e2229', edgecolor='white',
                           rc={'axes.labelcolor': 'white', 
                               'xtick.color': 'white', 
                               'ytick.color': 'white',
                               'figure.facecolor': '#131722'})

    # Helper to plot and save a section
    def plot_section(data, title, out_path, height=4, is_m15=False, sig_type='LONG'):
        addplots = []
        if is_m15:
            # Add Donchian Channels for M15
            if 'hh' in data.columns and 'll' in data.columns:
                addplots.append(mpf.make_addplot(data['hh'], color='#00ff00', linestyle='--', width=1.0))
                addplots.append(mpf.make_addplot(data['ll'], color='#ff0000', linestyle='--', width=1.0))
            
            # Add Signal Marker
            signal_marker = pd.Series([np.nan] * len(data), index=data.index)
            signal_marker.iloc[-1] = data['close'].iloc[-1]
            marker = '^' if sig_type == 'LONG' else 'v'
            mcolor = '#ffd700' if sig_type == 'LONG' else '#ff4500'
            addplots.append(mpf.make_addplot(signal_marker, type='scatter', markersize=300, 
                                             marker=marker, color=mcolor))

        kwargs = {
            'type': 'candle', 'style': s,
            'title': '\n' + title, 'ylabel': 'Price',
            'figsize': (14, height), 'returnfig': True,
            'tight_layout': True, 'xrotation': 15,
            'datetime_format': '%m-%d %H:%M'
        }
        if addplots:
            kwargs['addplot'] = addplots

        fig, axlist = mpf.plot(data, **kwargs)
        # Force title color to white (mplfinance title can be stubborn)
        axlist[0].set_title(title, color='white', fontsize=16, fontweight='bold', pad=20)
        
        plt.savefig(out_path, dpi=120, facecolor='#131722')
        plt.close(fig)

    # Generate 3 images
    plot_section(h4_data, 'HIGHER TIME FRAME: H4', 'temp_h4.png', height=5)
    plot_section(h1_data, 'MID TIME FRAME: H1', 'temp_h1.png', height=5)
    plot_section(m15_data, f'EXECUTION TIME FRAME: M15 ({signal_type} SIGNAL)', 'temp_m15.png', height=7, is_m15=True, sig_type=signal_type)

    # 2. Combine Images with PIL
    img_h4 = Image.open('temp_h4.png')
    img_h1 = Image.open('temp_h1.png')
    img_m15 = Image.open('temp_m15.png')
    
    total_width = img_m15.width
    total_height = img_h4.height + img_h1.height + img_m15.height + 150 # Header space
    
    # Create master canvas
    master = Image.new('RGB', (total_width, total_height), color='#131722')
    
    # Add a main title at the top
    draw = ImageDraw.Draw(master)
    try:
        # Try to find a nice font, fallback to default
        font_path = "C:\\Windows\\Fonts\\arialbd.ttf" if os.name == 'nt' else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        title_font = ImageFont.truetype(font_path, 40)
        sub_font = ImageFont.truetype(font_path, 20)
    except:
        title_font = ImageFont.load_default()
        sub_font = ImageFont.load_default()

    draw.text((total_width // 2, 50), "🤖 AI PROP FIRM MANAGER - MTF VISION ANALYSIS", 
              fill='#ffffff', anchor='mm', font=title_font)
    draw.text((total_width // 2, 100), f"Symbol: USTEC.QTR | Time: {m15_data.index[-1].strftime('%Y-%m-%d %H:%M')} UTC", 
              fill='#bbbbbb', anchor='mm', font=sub_font)

    # Paste the sections
    y_offset = 150
    master.paste(img_h4, (0, y_offset))
    y_offset += img_h4.height
    master.paste(img_h1, (0, y_offset))
    y_offset += img_h1.height
    master.paste(img_m15, (0, y_offset))
    
    # 3. Final Save and Cleanup
    master.save(filename, quality=95)
    
    for f in ['temp_h4.png', 'temp_h1.png', 'temp_m15.png']:
        if os.path.exists(f):
            os.remove(f)
            
    print(f"✅ Master MTF Vision Chart saved to: {filename}")
    return filename

if __name__ == "__main__":
    from backtest_engine import load_and_resample_data, calculate_indicators
    import os

    m15_file = 'data/QT_USTEC_M15_20260105.csv'
    if not os.path.exists(m15_file):
        print(f"Error: {m15_file} not found. Run extract_mt5_data.py first.")
    else:
        print("Loading data for MTF chart...")
        df_m15 = load_and_resample_data(m15_file, 'M15')
        
        # Add indicators for visual context
        params = {
            'regime_threshold': 1.1,
            'donchian': 15,
            'impulse_lookback': 10,
            'impulse_mult': 1.25,
            'stop_atr': 1.5,
            'reward_ratio': 3.0
        }
        df_m15 = calculate_indicators(df_m15, params)
        
        # Generate chart
        print("Creating professional MTF Vision chart...")
        create_mtf_vision_chart(df_m15, signal_type='LONG', filename='mtf_vision_final.png')
