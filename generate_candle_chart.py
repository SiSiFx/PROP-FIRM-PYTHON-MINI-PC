import mplfinance as mpf
import pandas as pd
import json
import sys

def generate_candle_chart():
    # 1. Load Data
    csv_file = r"data\VANTAGE_NAS100, 5_34de9.csv"
    try:
        df = pd.read_csv(csv_file)
    except FileNotFoundError:
        print(f"Error: {csv_file} not found.")
        sys.exit(1)

    # 1.1 Parse Timestamps (Unix Seconds)
    try:
        df['time'] = pd.to_datetime(df['time'], unit='s')
    except:
        df['time'] = pd.to_datetime(df['time'])

    df.set_index('time', inplace=True)

    # 1.2 Filter for LAST DATE (Today)
    last_date = df.index.date.max()
    df = df[df.index.date == last_date]
    print(f"Plotting data for: {last_date}")

    if df.empty:
        print("No data for last date.")
        return

    # 2. Load Trades
    try:
        with open('simulation_results.json', 'r') as f:
            sim_data = json.load(f)
    except FileNotFoundError:
        print("Error: simulation_results.json not found.")
        sys.exit(1)

    trades_a = sim_data.get('trades_a', [])
    trades_b = sim_data.get('trades_b', [])
    all_trades = trades_a + trades_b

    # 3. Create Markers
    # We need to map trades to the DataFrame index
    # Markers: ^ (Buy), v (Sell)
    
    # Initialize marker columns with NaN
    # We use 'Price' level for marker position
    # But usually mplfinance likes a list of equal length to DataFrame
    
    buys = []
    sells = []
    
    # We need to iterate through the DF and check if there's a trade at that time
    for idx, row in df.iterrows():
        buy_price = float('nan')
        sell_price = float('nan')
        
        # Check if trade happened at this exact time (idx)
        # JSON time string matches text format?
        # JSON format: "2025-12-15 14:30:00"
        
        ts_str = idx.strftime("%Y-%m-%d %H:%M:%S")
        
        for t in all_trades:
            if t['time'] == ts_str:
                # MARKER LOGIC
                # Result > 0 = Win (Green), Result < 0 = Loss (Red)
                # But here we just want Entry Markers.
                # Valid 'type' in JSON is 'long' or 'short'
                
                # To keep it simple, let's just mark entries.
                # If it matches 'long' -> Buy Marker below Low
                # If it matches 'short' -> Sell Marker above High
                
                if t['type'] == 'long':
                    buy_price = row['low'] * 0.9995 # Slightly below
                else:
                    sell_price = row['high'] * 1.0005 # Slightly above
        
        buys.append(buy_price)
        sells.append(sell_price)

    # 4. Add Plots
    # make_addplot expects data to match df index
    ap_buys = mpf.make_addplot(buys, type='scatter', markersize=100, marker='^', color='#4ade80', panel=0)
    ap_sells = mpf.make_addplot(sells, type='scatter', markersize=100, marker='v', color='#f87171', panel=0)
    
    plots = []
    # Only add if there are valid markers (list isn't all nan)
    if not all(pd.isna(x) for x in buys):
        plots.append(ap_buys)
    if not all(pd.isna(x) for x in sells):
        plots.append(ap_sells)

    # 5. Verify OHLC columns for mplfinance
    # mpf expects: Open, High, Low, Close (Case insensitive usually, but checks map)
    # Our CSV: open, high, low, close (lowercase) -> Rename to Capitalized
    df.rename(columns={'open': 'Open', 'high': 'High', 'low': 'Low', 'close': 'Close'}, inplace=True)
    df.rename(columns={'volume': 'Volume'}, inplace=True) # if exists

    # 6. Plot
    # Style: 'nightclouds' or 'charles' are dark
    mpf_style = mpf.make_mpf_style(base_mpf_style='nightclouds', rc={'font.size': 10})
    
    output_file = 'candle_chart.png'
    mpf.plot(
        df, 
        type='candle', 
        style=mpf_style,
        title=f"NAS100 Perfect Stack Execution ({last_date})",
        ylabel='Price ($)',
        addplot=plots,
        volume=False, # CSV might not have volume or we ignore it
        savefig=output_file,
        figratio=(16, 9),
        figscale=1.5
    )
    print(f"Chart generated: {output_file}")

if __name__ == "__main__":
    generate_candle_chart()
