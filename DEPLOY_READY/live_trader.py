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
import os
from datetime import datetime, timedelta
import pytz
import pandas as pd
import numpy as np

# AI Prop Firm Manager (autonomous)
AI_MANAGER_AVAILABLE = False
try:
    # Add local directory to path for DEPLOY_READY context
    local_dir = os.path.dirname(os.path.abspath(__file__))
    if local_dir not in sys.path:
        sys.path.insert(0, local_dir)
    
    # Also add parent for root context
    parent_dir = os.path.dirname(local_dir)
    if parent_dir not in sys.path:
        sys.path.append(parent_dir)
        
    from prop_firm_manager import PropFirmManager
    from vision_entry_judge import VisionEntryJudge
    AI_MANAGER_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ AI Components not fully available: {e}")
    # Optional: print stack trace if needed
    # import traceback; traceback.print_exc()

# Try importing MT5 (might fail if not on Windows/Wine)
try:
    import MetaTrader5 as mt5
except ImportError:
    print("CRITICAL: MetaTrader5 package not found. This script must run in an environment where MT5 Python API is supported (Windows or Wine).")
    sys.exit(1)

# Configure Logging (Placeholder - setup in main)
logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------
# STRATEGY PARAMETERS (CHEAT CODE)
# -----------------------------------------------------------------------------
# 🏆 ULTIMATE OPTIMIZED CONFIGURATION (REAL M15 DATA)
# Tested on 10,413 REAL M15 candles with walk-forward validation
# Result: $430.74 avg profit per fold (NOT resampled!)
# Timeframe: M15 | Strategy: Donchian Breakout
CONFIG = {
    "profile_a": {
        "direction": "both",
        
        # UNIVERSAL PARAMETERS (optimized on REAL M15 data)
        "risk_pct": 0.005,           # 0.5% risk per trade
        "regime_threshold": 1.1,      # Slightly stricter regime
        "donchian": 15,               # FAST breakouts (not 25!)
        "impulse_lookback": 10,       # Fast impulse detection
        "impulse_mult": 1.25,         # Lower impulse requirement
        "stop_atr": 1.5,              # TIGHTER stop (not 2.0!)
        "reward_ratio": 3.0,          # 3:1 RR targets
        
        # QT COMPLIANCE
        "daily_cap_pct": 0.012,       # 1.2% daily profit cap
        "max_lots": 0.75,             # QT Instant limit
        
        # EXECUTION
        "fuzz_pips": 2.0,
        "magic": 111111
    },
    "profile_b": {
        "direction": "both",
        
        # IDENTICAL CONFIG (QT allows same strategy under $400k)
        "risk_pct": 0.005,
        "regime_threshold": 1.1,
        "donchian": 15,
        "impulse_lookback": 10,
        "impulse_mult": 1.25,
        "stop_atr": 1.5,
        "reward_ratio": 3.0,
        
        "daily_cap_pct": 0.012,
        "max_lots": 0.75,
        
        "fuzz_pips": 2.0,
        "magic": 222222
    }
}

SYMBOL = "USTEC.QTR"  # QT Funded symbol for NAS100
TIMEFRAME = mt5.TIMEFRAME_M15  # ✅ OPTIMIZED FOR M15
DEVIATION = 20
MAX_SPREAD_POINTS = 3.0  # For NAS100: 3 points max (not pips!)

# -----------------------------------------------------------------------------
# INDICATOR LOGIC (PARITY WITH BACKTEST)
# -----------------------------------------------------------------------------
def calculate_indicators(df, cfg):
    # ATR
    df['tr0'] = abs(df['high'] - df['low'])
    df['tr1'] = abs(df['high'] - df['close'].shift())
    df['tr2'] = abs(df['low'] - df['close'].shift())
    df['tr'] = df[['tr0', 'tr1', 'tr2']].max(axis=1)
    
    # Universal ATR (same for both directions)
    df['atr_fast'] = df['tr'].rolling(14).mean()
    df['atr_slow'] = df['tr'].rolling(100).mean()
    
    # Regime Filter (universal)
    df['regime'] = (df['atr_fast'] / df['atr_slow']) > cfg['regime_threshold']
    
    # Donchian Channels (universal)
    df['hh'] = df['high'].shift(1).rolling(cfg['donchian']).max()
    df['ll'] = df['low'].shift(1).rolling(cfg['donchian']).min()
    
    # Impulse Filter (universal)
    df['atr_avg'] = df['atr_fast'].rolling(cfg['impulse_lookback']).mean()
    df['candle_range'] = df['high'] - df['low']
    df['impulse'] = df['candle_range'] > (cfg['impulse_mult'] * df['atr_avg'])
    
    return df

def check_signal(df, cfg):
    # Check the LAST CLOSED candle (iloc[-2])
    bar = df.iloc[-2]
    
    signal_long = False
    signal_short = False
    
    # Long Logic: Breakout above Donchian high
    breakout = bar['close'] > bar['hh']
    if bar['regime'] and breakout and bar['impulse']:
        signal_long = True
        
    # Short Logic: Breakdown below Donchian low
    breakdown = bar['close'] < bar['ll']
    if bar['regime'] and breakdown and bar['impulse']:
        signal_short = True
            
    return signal_long, signal_short, bar

def log_trade_to_cache(trade_info, cache):
    """Log trade to AI Manager cache"""
    cache.append(trade_info)
    # Keep last 100 trades max
    if len(cache) > 100:
        cache.pop(0)
    return cache

# -----------------------------------------------------------------------------
# TRADE EXECUTION
# -----------------------------------------------------------------------------
def execute_trade(symbol, cfg, df, direction, recent_trades=None, vision_judge=None):
    bar = df.iloc[-2] # Current closed candle
    
    # 1. AI Vision Check (Top-Down Analysis)
    if vision_judge:
        logger.info(f"🔍 AI Vision: Analyzing MTF context for {direction.upper()} signal...")
        try:
            judgment = vision_judge.judge_entry_with_vision(df, direction.upper(), recent_trades or [])
            logger.info(f"🤖 VISION JUDGMENT: Score={judgment['quality_score']} | Take={judgment['should_take']}")
            logger.info(f"   Reason: {judgment['reason']}")
            
            # STIRCT PROP FIRM FILTER: Only accept Elite/Solid setups (Score >= 80)
            if not judgment['should_take'] or judgment['quality_score'] < 80:
                logger.warning(f"🛡️ AI Vision REJECTED trade (Score too low). Skipping signal.")
                return False
            
            logger.info(f"✅ AI Vision APPROVED trade (Elite Score: {judgment['quality_score']})!")
        except Exception as e:
            logger.error(f"Vision analysis error: {e}. Falling back to rule-only mode.")
            # In case of error, we can decide to take or skip. 
            # For prop firms, skipping is safer.
            return False

    # 2. Stealth Delay
    delay = random.randint(1, 15)
    logger.info(f"Waiting {delay}s stealth delay...")
    time.sleep(delay)
    
    # Calculate Size
    account_info = mt5.account_info()
    if account_info is None:
        logger.error("Failed to get account info")
        return
        
    balance = account_info.balance
    
    # Universal parameters (same for both directions)
    risk_pct = cfg['risk_pct']
    atr_val = bar['atr_fast']
    stop_mult = cfg['stop_atr']
    rr = cfg['reward_ratio']
    order_type = mt5.ORDER_TYPE_BUY if direction == 'long' else mt5.ORDER_TYPE_SELL
        
    risk_amount = balance * risk_pct
    stop_dist = atr_val * stop_mult
    
    # Stealth Fuzzing
    fuzz_points = (random.uniform(-1, 1) * cfg['fuzz_pips']) * mt5.symbol_info(symbol).point
    
    # Prices
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        logger.error("Failed to get tick data")
        return

    # SPREAD PROTECTION (for indices, measure in points)
    current_spread = tick.ask - tick.bid  # Spread in index points
    if current_spread > MAX_SPREAD_POINTS:
        logger.warning(f"SPREAD TOO HIGH: {current_spread:.2f} points > {MAX_SPREAD_POINTS} points. Trade Skipped.")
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
    """
    Check daily drawdown and profit cap per QT Instant rules.
    QT Rule: Max 3% daily loss based on equity at day start (20:59 UTC previous day)
    Internal: 1.2% profit cap to avoid overtrading
    """
    now = datetime.now().astimezone(pytz.utc)
    
    # QT resets at 20:59 UTC, not midnight
    # For simplicity, we use midnight UTC (conservative)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Get account info
    account = mt5.account_info()
    if account is None:
        logger.error("Failed to get account info for daily cap check")
        return False
    
    current_equity = account.equity
    current_balance = account.balance
    
    # Get today's deals
    deals = mt5.history_deals_get(day_start, now)
    daily_profit = 0.0
    if deals:
        for deal in deals:
            if deal.symbol == SYMBOL and deal.entry == mt5.DEAL_ENTRY_OUT:
                daily_profit += deal.profit
    
    # Check profit cap (internal rule)
    profit_cap = current_balance * cfg['daily_cap_pct']
    if daily_profit >= profit_cap:
        logger.warning(f"✋ Daily PROFIT Cap Hit! ${daily_profit:.2f} / ${profit_cap:.2f}")
        return True
    
    # Check QT daily drawdown (3% rule)
    # QT uses "balance or equity at end of yesterday" as baseline
    # We approximate using current balance as baseline (conservative)
    qt_daily_limit = current_balance * 0.03  # $300 on $10k
    daily_loss = daily_profit if daily_profit < 0 else 0
    
    if abs(daily_loss) >= qt_daily_limit:
        logger.critical(f"🚨 QT DAILY DRAWDOWN BREACH! Loss: ${abs(daily_loss):.2f} / Limit: ${qt_daily_limit:.2f}")
        return True
    
    # Additional check: equity-based floating loss
    # If current floating loss pushes us over limit
    floating_pnl = current_equity - current_balance
    total_daily_exposure = daily_profit + floating_pnl
    
    if total_daily_exposure < 0 and abs(total_daily_exposure) >= qt_daily_limit:
        logger.warning(f"⚠️ Approaching Daily Limit! Total Exposure: ${total_daily_exposure:.2f} / ${qt_daily_limit:.2f}")
        # Don't stop yet, but warn
    
    return False

def check_open_positions(cfg):
    positions = mt5.positions_get(symbol=SYMBOL)
    if positions:
        for pos in positions:
            if pos.magic == cfg['magic']:
                return True
    return False

def check_max_drawdown():
    """
    Check QT Instant 6% Max Drawdown Rule (Trailing)
    QT uses highest recorded balance/equity as baseline
    For a $10k account: cannot drop below $9,400 initially
    If you hit $10,500, the limit becomes $9,870 (trailing up)
    """
    account = mt5.account_info()
    if account is None:
        logger.error("Failed to get account info for max drawdown check")
        return False
    
    current_equity = account.equity
    current_balance = account.balance
    
    # For QT Instant, the "highest recorded" is typically tracked by their server
    # We approximate using current balance as the "high water mark"
    # In reality, QT tracks this server-side
    
    # Conservative check: use balance as baseline
    max_allowed_loss = current_balance * 0.06  # 6% = $600 on $10k
    min_equity_allowed = current_balance - max_allowed_loss
    
    if current_equity <= min_equity_allowed:
        logger.critical(f"🚨 QT MAX DRAWDOWN BREACH! Equity: ${current_equity:.2f} / Min: ${min_equity_allowed:.2f}")
        logger.critical(f"   Account will be terminated by QT Funded!")
        return True
    
    # Warning zone (80% of limit used)
    warning_threshold = current_balance - (max_allowed_loss * 0.8)
    if current_equity <= warning_threshold:
        logger.warning(f"⚠️ APPROACHING MAX DRAWDOWN! Equity: ${current_equity:.2f} / Limit: ${min_equity_allowed:.2f}")
    
    return False

# -----------------------------------------------------------------------------
# MAIN LOOP
# -----------------------------------------------------------------------------
def run(account_type, mt5_path=None, login=None, password=None, server=None):
    # Initialize AI Prop Firm Manager (autonomous)
    ai_manager = None
    if AI_MANAGER_AVAILABLE:
        try:
            ai_manager = PropFirmManager()
            logger.info("🤖 AI Prop Firm Manager initialized - AUTONOMOUS MODE")
        except Exception as e:
            logger.warning(f"AI Manager initialization failed: {e}")
    
    # Tracking for AI checks
    last_daily_check = None
    last_weekly_check = None
    recent_trades_cache = []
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
    if not term_info or not term_info.trade_allowed:
        logger.critical("ALGO TRADING IS DISABLED! Please click the 'Algo Trading' button in MT5.")
        
        while True:
            t_info = mt5.terminal_info()
            if t_info and t_info.trade_allowed:
                break
            logger.warning("Waiting for Algo Trading to be enabled... (Click the Green Button)")
            time.sleep(5)
            
        logger.info("Algo Trading is ENABLED. Ready to trade.")

    # Initialize AI Vision Judge
    vision_judge = None
    if AI_MANAGER_AVAILABLE:
        vision_judge = VisionEntryJudge()
        logger.info("👁️ AI Vision Entry Judge initialized - MULTI-TIMEFRAME ACTIVE")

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
            # 1. Check Max Drawdown (QT 6% Rule)
            if check_max_drawdown():
                logger.critical("⛔ MAX DRAWDOWN HIT - STOPPING ALL TRADING")
                logger.critical("   Manual intervention required. Check your account status.")
                time.sleep(3600)  # Sleep 1 hour but keep monitoring
                continue
            
            # 2. Check Daily Cap (QT 3% + Internal 1.2%)
            if check_daily_cap(cfg):
                logger.info("Daily cap hit. Sleeping 1 hour...")
                time.sleep(3600)
                continue
                
            # 3. Check Open Positions (Max 1 trade)
            if check_open_positions(cfg):
                time.sleep(60)
                continue
            
            # ============================================================
            # 🤖 AI PROP FIRM MANAGER - AUTONOMOUS CHECKS
            # ============================================================
            if ai_manager:
                now_utc = datetime.now(pytz.utc)
                
                # Check for "Cold Down" after failed analysis to avoid spamming 401/429
                if hasattr(ai_manager, 'next_check_allowed') and now_utc < ai_manager.next_check_allowed:
                    pass # Skip until cooldown ends
                else:
                    # Weekly Vision Analysis (Monday 00:00 UTC)
                    if now_utc.weekday() == 0:
                        last_check = ai_manager.last_weekly_check
                        if last_check is None or last_check.date() < now_utc.date():
                            logger.info("="*70)
                            logger.info("👁️ WEEKLY VISION ANALYSIS (AI Manager)")
                            logger.info("="*70)
                            try:
                                bars_h = mt5.copy_rates_from_pos(SYMBOL, TIMEFRAME, 0, 1000)
                                if bars_h is not None and len(bars_h) > 500:
                                    df_vision = pd.DataFrame(bars_h)
                                    df_vision = calculate_indicators(df_vision, cfg)
                                    decision = ai_manager.weekly_vision_review(df_vision, recent_trades_cache[-50:])
                                    logger.info(f"Vision Decision: {decision.get('action', 'N/A')}")
                                    if decision.get('action') == 'STOP':
                                        logger.critical("🛑 VISION AI RECOMMENDS STOP - Trading disabled")
                                        time.sleep(86400)
                            except Exception as e:
                                logger.error(f"Vision analysis failed: {e}")
                                # SET COOLDOWN (Don't retry for 1 hour if it crashed/401)
                                ai_manager.next_check_allowed = now_utc + timedelta(hours=1)
                                logger.warning("⚠️ AI Analysis failed. Cooling down for 1 hour to avoid spam.")
                    
                    # Daily Analysis Check
                    last_daily = ai_manager.last_daily_check
                    if last_daily is None or last_daily.date() < now_utc.date():
                        if len(recent_trades_cache) % 5 == 0 and len(recent_trades_cache) > 0:
                            try:
                                ai_manager.daily_text_check(recent_trades_cache[-20:])
                            except Exception as e:
                                logger.error(f"Daily analysis failed: {e}")
                                ai_manager.next_check_allowed = now_utc + timedelta(hours=1)
                
                # ... (rest of the checks) ...
                # Pre-Trade Decision Check
                should_trade, reason = ai_manager.should_trade_now(recent_trades_cache[-30:])
                if not should_trade:
                    logger.warning(f"🤖 AI Manager: {reason}")
                    time.sleep(600)
                    continue

            # 4. Get Data
            bars = mt5.copy_rates_from_pos(SYMBOL, TIMEFRAME, 0, 1000) # Increased history for MTF charts
            if bars is None or len(bars) < 200:
                time.sleep(10)
                continue
                
            df = pd.DataFrame(bars)
            df['time_dt'] = pd.to_datetime(df['time'], unit='s')
            
            # 4. Calculate Indicators
            df = calculate_indicators(df, cfg)
            
            # 5. Check Signal
            signal_long, signal_short, bar = check_signal(df, cfg)
            
            # Use a 'last_processed_time' to ensure we only try ONCE per candle
            current_bar_time = df.iloc[-1]['time']
            if not hasattr(run, 'last_bar_time'): run.last_bar_time = 0
            
            if (signal_long or signal_short) and current_bar_time > run.last_bar_time:
                # MARK AS PROCESSED immediately to prevent 10s spam if AI rejects or fails
                run.last_bar_time = current_bar_time
                
                if signal_long:
                    success = execute_trade(SYMBOL, cfg, df, 'long', recent_trades_cache, vision_judge)
                elif signal_short:
                    success = execute_trade(SYMBOL, cfg, df, 'short', recent_trades_cache, vision_judge)
                
                if success:
                    # After successful trade, long sleep
                    time.sleep(300) 
            
            time.sleep(10)
            
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            time.sleep(10)

if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--account", choices=['profile_a', 'profile_b'], required=True, help="Profile A (Sniper) or Profile B (Scalper)")
        parser.add_argument("--path", help="Path to specific MT5 terminal64.exe")
        parser.add_argument("--login", type=int, help="MT5 Login ID")
        parser.add_argument("--password", help="MT5 Password")
        parser.add_argument("--server", help="MT5 Server")
        args = parser.parse_args()
        
        run(args.account, args.path, args.login, args.password, args.server)
        
    except Exception as e:
        print("\n" + "!"*60)
        print("CRITICAL ERROR: THE BOT CRASHED")
        print("!"*60)
        print(f"Error Details: {e}")
        import traceback
        traceback.print_exc()
        print("\nPress ENTER to close this window...")
        input()
    except KeyboardInterrupt:
        print("\nUser stopped the bot.")
        input("Press Enter to exit...")
