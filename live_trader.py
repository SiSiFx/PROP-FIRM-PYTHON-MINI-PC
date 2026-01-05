"""
QT INSTANT LIVE TRADER (PYTHON EDITION)
Executes the "Cheat Code" strategy via MetaTrader5 Python API.
Ensures 100% logic parity with backtests and includes Stealth Mode.

USAGE:
    python live_trader.py --account a  (Run for Long Account)
    python live_trader.py --account b  (Run for Short Account)

PREREQUISITES:
    pip install MetaTrader5 pandas numpy pytz
"""

import sys
import time
import argparse
import random
import logging
from datetime import datetime, timedelta
import pytz
import pandas as pd
import numpy as np

# Try importing MT5 (might fail if not on Windows/Wine)
try:
    import MetaTrader5 as mt5
except ImportError:
    print("CRITICAL: MetaTrader5 package not found. This script must run in an environment where MT5 Python API is supported (Windows or Wine).")
    sys.exit(1)

# Configure Logging (Placeholder - setup in main)
logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# STRATEGY PARAMETERS (CHEAT CODE)
# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------
# STRATEGY PARAMETERS (CHEAT CODE)
# -----------------------------------------------------------------------------
CONFIG = {
    "profile_a": {
        "direction": "both",
        # LONG PARAMS (Optimized: 28.2% Prob)
        "long_risk_pct": 0.012,      # 1.2% Risk
        "long_rr": 1.75,             # Higher Reward
        "long_regime": 1.20,         # Stricter Trend
        "long_donchian": 40,         # Slower Breakout
        "long_impulse_lb": 20,       # Slower Impulse
        "long_impulse_mult": 1.75,
        "long_stop_atr": 2.5,        # Wide Stop
        # SHORT PARAMS (Optimized: 37.3% Prob)
        "short_risk_pct": 0.012,     # 1.2% Risk
        "short_rr": 2.0,             # High Reward
        "short_regime": 1.05,        # Loose Trend
        "short_donchian": 40,        # Slower Breakout
        "short_impulse_lb": 20,      # Slower Impulse
        "short_impulse_mult": 2.0,
        "short_stop_atr": 2.5,       # Wide Stop
        # COMMON
        "daily_cap_pct": 0.012,      # 1.2% Cap
        "fuzz_pips": 2.0,
        "magic": 111111,
        "max_lots": 2.0
    },
    "profile_b": {
        "direction": "both",
        # SCALPER PARAMS (Optimized: 0.20 Correlation)
        "long_risk_pct": 0.012,      # 1.2% Risk
        "long_rr": 1.75,
        "long_regime": 1.05,         # Loose Trend
        "long_donchian": 10,         # Fast Breakout
        "long_impulse_lb": 10,       # Fast Impulse
        "long_impulse_mult": 1.75,
        "long_stop_atr": 2.5,
        # SHORT PARAMS (Scalper)
        "short_risk_pct": 0.012,     # 1.2% Risk
        "short_rr": 1.75,
        "short_regime": 1.05,        # Loose Trend
        "short_donchian": 10,        # Fast Breakout
        "short_impulse_lb": 10,      # Fast Impulse
        "short_impulse_mult": 1.75,
        "short_stop_atr": 2.5,
        # COMMON
        "daily_cap_pct": 0.012,
        "fuzz_pips": 3.0,            # More Fuzz
        "magic": 222222,
        "max_lots": 2.0
    }
}

SYMBOL = "NAS100"
TIMEFRAME = mt5.TIMEFRAME_M5
DEVIATION = 20
MAX_SPREAD_PIPS = 2.5 # Safety: Don't trade if spread > 2.5 pips

# -----------------------------------------------------------------------------
# INDICATOR LOGIC (PARITY WITH BACKTEST)
# -----------------------------------------------------------------------------
def calculate_indicators(df, cfg):
    # ATR
    df['tr0'] = abs(df['high'] - df['low'])
    df['tr1'] = abs(df['high'] - df['close'].shift())
    df['tr2'] = abs(df['low'] - df['close'].shift())
    df['tr'] = df[['tr0', 'tr1', 'tr2']].max(axis=1)
    
    # Calculate BOTH sets of indicators if needed, or just the superset
    # Long uses 14/100, Short uses 15/95. We need both.
    
    # Long ATRs
    df['atr_fast_long'] = df['tr'].rolling(14).mean()
    df['atr_slow_long'] = df['tr'].rolling(100).mean()
    
    # Short ATRs
    df['atr_fast_short'] = df['tr'].rolling(15).mean()
    df['atr_slow_short'] = df['tr'].rolling(95).mean()
    
    # Regime
    df['regime_long'] = (df['atr_fast_long'] / df['atr_slow_long']) > cfg['long_regime']
    df['regime_short'] = (df['atr_fast_short'] / df['atr_slow_short']) > cfg['short_regime']
    
    # Donchian
    df['hh'] = df['high'].shift(1).rolling(cfg['long_donchian']).max()
    df['ll'] = df['low'].shift(1).rolling(cfg['short_donchian']).min()
    
    # Impulse Long
    df['atr_avg_long'] = df['atr_fast_long'].rolling(cfg['long_impulse_lb']).mean()
    df['candle_range'] = df['high'] - df['low']
    df['impulse_long'] = df['candle_range'] > (cfg['long_impulse_mult'] * df['atr_avg_long'])
    
    # Impulse Short
    df['atr_avg_short'] = df['atr_fast_short'].rolling(cfg['short_impulse_lb']).mean()
    df['impulse_short'] = df['candle_range'] > (cfg['short_impulse_mult'] * df['atr_avg_short'])
    
    return df

def check_signal(df, cfg):
    # We check the LAST CLOSED candle (iloc[-2])
    bar = df.iloc[-2]
    
    signal_long = False
    signal_short = False
    
    # Long Logic
    breakout = bar['close'] > bar['hh']
    if bar['regime_long'] and breakout and bar['impulse_long']:
        signal_long = True
        
    # Short Logic
    breakdown = bar['close'] < bar['ll']
    if bar['regime_short'] and breakdown and bar['impulse_short']:
        signal_short = True
            
    return signal_long, signal_short, bar

# -----------------------------------------------------------------------------
# TRADE EXECUTION
# -----------------------------------------------------------------------------
def execute_trade(symbol, cfg, bar, direction):
    # Stealth Delay
    delay = random.randint(1, 15)
    logger.info(f"Signal {direction.upper()} detected! Waiting {delay}s stealth delay...")
    time.sleep(delay)
    
    # Calculate Size
    account_info = mt5.account_info()
    if account_info is None:
        logger.error("Failed to get account info")
        return
        
    balance = account_info.balance
    
    if direction == 'long':
        risk_pct = cfg['long_risk_pct']
        atr_val = bar['atr_fast_long']
        stop_mult = cfg['long_stop_atr']
        rr = cfg['long_rr']
        order_type = mt5.ORDER_TYPE_BUY
    else:
        risk_pct = cfg['short_risk_pct']
        atr_val = bar['atr_fast_short']
        stop_mult = cfg['short_stop_atr']
        rr = cfg['short_rr']
        order_type = mt5.ORDER_TYPE_SELL
        
    risk_amount = balance * risk_pct
    stop_dist = atr_val * stop_mult
    
    # Stealth Fuzzing
    fuzz_points = (random.uniform(-1, 1) * cfg['fuzz_pips']) * mt5.symbol_info(symbol).point
    
    # Prices
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        logger.error("Failed to get tick data")
        return

    # SPREAD PROTECTION
    current_spread_pips = (tick.ask - tick.bid) / mt5.symbol_info(symbol).point
    if current_spread_pips > MAX_SPREAD_PIPS:
        logger.warning(f"SPREAD TOO HIGH: {current_spread_pips:.1f} pips > {MAX_SPREAD_PIPS} pips. Trade Skipped.")
        return

    if direction == 'long':
        price = tick.ask
        sl = price - stop_dist + fuzz_points
        tp = price + (stop_dist * rr) + fuzz_points
    else:
        price = tick.bid
        sl = price + stop_dist + fuzz_points
        tp = price - (stop_dist * rr) + fuzz_points
        
    # Volume calculation
    sym_info = mt5.symbol_info(symbol)
    if sym_info is None: return
    
    dist_price = abs(price - sl)
    if dist_price == 0: return
    
    volume = risk_amount / dist_price
    volume = round(volume, 2)
    
    # Min/Max lot check
    if volume < sym_info.volume_min: volume = sym_info.volume_min
    if volume > sym_info.volume_max: volume = sym_info.volume_max
    
    # INSTANT FUNDING CAP
    if 'max_lots' in cfg and volume > cfg['max_lots']:
        logger.warning(f"Volume {volume} capped at {cfg['max_lots']} (Instant Funding Rule)")
        volume = cfg['max_lots']
    
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": volume,
        "type": order_type,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": DEVIATION,
        "magic": cfg['magic'],
        "comment": "QT Stealth",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    
    logger.info(f"Sending Order: {direction.upper()} {volume} lots @ {price} SL={sl} TP={tp}")
    
    # RETRY LOGIC
    max_retries = 3
    for attempt in range(max_retries):
        result = mt5.order_send(request)
        
        if result.retcode == mt5.TRADE_RETCODE_DONE:
            logger.info(f"Order Executed! Ticket: {result.order}")
            
            # VERIFY POSITION
            time.sleep(1) # Wait for broker
            positions = mt5.positions_get(ticket=result.order)
            if positions:
                logger.info(f"Position Verified: {positions[0].ticket}")
            else:
                logger.critical(f"Order {result.order} DONE but Position NOT FOUND! Check Terminal.")
            return
            
        elif result.retcode in [mt5.TRADE_RETCODE_CONNECTION, mt5.TRADE_RETCODE_TIMEOUT, mt5.TRADE_RETCODE_REQUOTE, mt5.TRADE_RETCODE_PRICE_OFF]:
            logger.warning(f"Order Failed (Retriable): {result.comment} (Code: {result.retcode}). Retrying {attempt+1}/{max_retries}...")
            time.sleep(1)
            # Refresh Price
            tick = mt5.symbol_info_tick(symbol)
            if tick:
                if direction == 'long':
                    request['price'] = tick.ask
                    request['sl'] = tick.ask - stop_dist + fuzz_points
                    request['tp'] = tick.ask + (stop_dist * rr) + fuzz_points
                else:
                    request['price'] = tick.bid
                    request['sl'] = tick.bid + stop_dist + fuzz_points
                    request['tp'] = tick.bid - (stop_dist * rr) + fuzz_points
        else:
            logger.error(f"Order Failed (Fatal): {result.comment} (Code: {result.retcode})")
            return

    logger.error("Order Failed after max retries.")

# -----------------------------------------------------------------------------
# RISK MANAGEMENT
# -----------------------------------------------------------------------------
def check_daily_cap(cfg):
    now = datetime.now().astimezone(pytz.utc)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    
    deals = mt5.history_deals_get(day_start, now)
    daily_profit = 0.0
    if deals:
        for deal in deals:
            if deal.symbol == SYMBOL and deal.entry == mt5.DEAL_ENTRY_OUT:
                daily_profit += deal.profit
                
    account = mt5.account_info()
    cap_amount = account.balance * cfg['daily_cap_pct']
    
    if daily_profit >= cap_amount:
        logger.warning(f"Daily Cap Reached! Profit: {daily_profit:.2f} / Cap: {cap_amount:.2f}")
        return True
    return False

def check_open_positions(cfg):
    positions = mt5.positions_get(symbol=SYMBOL)
    if positions:
        for pos in positions:
            if pos.magic == cfg['magic']:
                return True
    return False

# -----------------------------------------------------------------------------
# MAIN LOOP
# -----------------------------------------------------------------------------
def run(account_type, mt5_path=None, login=None, password=None, server=None):
    # Setup Logging per account
    log_file = f"live_trader_{account_type}.log"
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ],
        force=True # Reset any existing config
    )
    
    logger.info(f"Starting Live Trader for Account {account_type.upper()}")
    
    # Initialize MT5
    init_args = {}
    if mt5_path:
        init_args['path'] = mt5_path
        
    if not mt5.initialize(**init_args):
        logger.error(f"MT5 Initialize failed (Path: {mt5_path})")
        return

    # Login if credentials provided
    if login and password and server:
        logger.info(f"Logging in to account {login} on server {server}...")
        if not mt5.login(login=login, password=password, server=server):
            logger.error(f"MT5 Login Failed: {mt5.last_error()}")
            return
        logger.info("MT5 Login Successful")
    else:
        logger.warning("No credentials provided. Using currently logged-in account.")
        
    # Verify Connection
    account_info = mt5.account_info()
    if account_info is None:
        logger.error("Failed to get account info. Is MT5 connected?")
        return
    logger.info(f"Connected: {account_info.login} | Balance: {account_info.balance} | Equity: {account_info.equity}")
        
    # CHECK ALGO TRADING PERMISSION
    term_info = mt5.terminal_info()
    if not term_info.trade_allowed:
        logger.critical("ALGO TRADING IS DISABLED! Please click the 'Algo Trading' button in MT5.")
        # We don't exit, we just warn, because user might enable it later.
        # But we loop and wait for it.
        while not mt5.terminal_info().trade_allowed:
            logger.warning("Waiting for Algo Trading to be enabled...")
            time.sleep(5)
        logger.info("Algo Trading is ENABLED. Ready to trade.")

    cfg = CONFIG[account_type]
    logger.info(f"Loaded Configuration: {cfg}")
    
    if not mt5.symbol_select(SYMBOL, True):
        logger.error(f"Failed to select {SYMBOL}")
        return

    logger.info("Waiting for next candle close...")
    
    # CONNECTION GUARD LOOP
    while True:
        if not mt5.terminal_info().connected:
            logger.warning("Connection Lost! Attempting to reconnect...")
            if not mt5.initialize(**init_args):
                logger.error("Reconnection failed.")
                time.sleep(5)
                continue
            if login and password and server:
                mt5.login(login=login, password=password, server=server)
            logger.info("Reconnected!")
            
        try:
            # 1. Check Daily Cap
            if check_daily_cap(cfg):
                logger.info("Daily cap hit. Sleeping 1 hour...")
                time.sleep(3600)
                continue
                
            # 2. Check Open Positions (Max 1 trade)
            if check_open_positions(cfg):
                time.sleep(60)
                continue

            # 3. Check News Block (Manual Safety)
            # Add critical news times here (UTC) to avoid trading
            # Format: "YYYY-MM-DD HH:MM"
            NEWS_BLOCK = [
                "2025-12-18 13:30", # Example: CPI
                "2025-12-19 19:00", # Example: FOMC
            ]
            
            is_news = False
            now_utc = datetime.now(pytz.utc)
            for t_str in NEWS_BLOCK:
                t_news = datetime.strptime(t_str, "%Y-%m-%d %H:%M").replace(tzinfo=pytz.utc)
                # Block 30 mins before and after
                if abs((now_utc - t_news).total_seconds()) < 1800:
                    logger.warning(f"News Block Active! ({t_str}). Sleeping...")
                    is_news = True
                    break
            
            if is_news:
                time.sleep(60)
                continue
                
            # 4. Get Data
            bars = mt5.copy_rates_from_pos(SYMBOL, TIMEFRAME, 0, 200)
            if bars is None or len(bars) < 150:
                time.sleep(10)
                continue
                
            df = pd.DataFrame(bars)
            df['time'] = pd.to_datetime(df['time'], unit='s')
            
            # 4. Calculate Indicators
            df = calculate_indicators(df, cfg)
            
            # 5. Check Signal
            signal_long, signal_short, bar = check_signal(df, cfg)
            
            if signal_long:
                execute_trade(SYMBOL, cfg, bar, 'long')
                time.sleep(300) 
            elif signal_short:
                execute_trade(SYMBOL, cfg, bar, 'short')
                time.sleep(300)
            
            time.sleep(10)
            
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            time.sleep(10)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--account", choices=['profile_a', 'profile_b'], required=True, help="Profile A (Sniper) or Profile B (Scalper)")
    parser.add_argument("--path", help="Path to specific MT5 terminal64.exe")
    parser.add_argument("--login", type=int, help="MT5 Login ID")
    parser.add_argument("--password", help="MT5 Password")
    parser.add_argument("--server", help="MT5 Server")
    args = parser.parse_args()
    
    run(args.account, args.path, args.login, args.password, args.server)
