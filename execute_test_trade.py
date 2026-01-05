import MetaTrader5 as mt5
import sys

def execute_trade():
    path = r"C:\Program Files\MetaTrader 5\terminal64.exe"
    login = 1512190293
    password = r"6$$?xB5q!"
    server = "FTMO-Demo"
    symbol = "BTCUSD"

    print("-" * 60)
    print(f"EXECUTING TEST TRADE: {symbol} on {server}")
    print("-" * 60)

    # Initialize & Login
    if not mt5.initialize(path=path, login=login, password=password, server=server):
        print(f"❌ Connection Failed: {mt5.last_error()}")
        return

    # Select Symbol
    if not mt5.symbol_select(symbol, True):
        print(f"❌ Failed to select {symbol}. It might not exist on this broker.")
        # Try finding it in all symbols
        symbols = mt5.symbols_get()
        matches = [s.name for s in symbols if "BTC" in s.name] if symbols else []
        print(f"Did you mean? {matches[:5]}")
        mt5.shutdown()
        return

    # Get Symbol Info
    info = mt5.symbol_info(symbol)
    if info is None:
        print(f"❌ Failed to get symbol info for {symbol}")
        mt5.shutdown()
        return

    # Check Market Open
    if not info.trade_mode == mt5.SYMBOL_TRADE_MODE_FULL:
         print(f"⚠️ Warning: Trade mode is {info.trade_mode} (Not FULL). Market might be closed.")

    # Prepare Order
    price = mt5.symbol_info_tick(symbol).ask
    volume = info.volume_min # Use minimum volume
    
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": volume,
        "type": mt5.ORDER_TYPE_BUY,
        "price": price,
        "sl": 0.0,
        "tp": 0.0,
        "deviation": 20,
        "magic": 999999,
        "comment": "Test Trade User Request",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    print(f"Sending BUY {volume} lots @ {price}...")
    result = mt5.order_send(request)
    
    print(f"Result Code: {result.retcode}")
    if result.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"✅ SUCCESS! Order Opened: {result.order}")
        print(f"   Price: {result.price}")
        print(f"   Volume: {result.volume}")
    else:
        print(f"❌ FAILED: {result.comment} (Code: {result.retcode})")

    mt5.shutdown()

if __name__ == "__main__":
    execute_trade()
