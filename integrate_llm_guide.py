"""
Intégration LLM dans le trading bot
À ajouter dans live_trader.py
"""

# ============================================================================
# AJOUTEZ CES IMPORTS EN HAUT DU FICHIER
# ============================================================================
from llm_market_analyst import LLMMarketAnalyst
import json

# ============================================================================
# AJOUTEZ CETTE FONCTION POUR CHARGER LES TRADES RÉCENTS
# ============================================================================
def load_recent_trades_from_log(log_file, days=7):
    """
    Parse le fichier log pour extraire les trades récents
    """
    import re
    from datetime import datetime, timedelta
    
    trades = []
    cutoff_date = datetime.now() - timedelta(days=days)
    
    try:
        with open(log_file, 'r') as f:
            lines = f.readlines()
        
        for line in lines:
            # Cherche les lignes de trade
            if 'TP hit' in line or 'SL hit' in line:
                # Parse la ligne
                # Format: 2026-01-05 18:00 - TP hit - LONG - PnL: +150.00
                try:
                    parts = line.split(' - ')
                    date_str = parts[0].strip()
                    result = 'TP' if 'TP' in parts[1] else 'SL'
                    trade_type = parts[2].strip()
                    pnl_str = parts[3].split(':')[1].strip()
                    pnl = float(pnl_str.replace('$', '').replace('+', ''))
                    
                    trade_date = datetime.strptime(date_str, '%Y-%m-%d %H:%M')
                    
                    if trade_date >= cutoff_date:
                        trades.append({
                            'type': trade_type,
                            'result': result,
                            'pnl': pnl,
                            'entry_time': date_str
                        })
                except:
                    continue
    except FileNotFoundError:
        pass
    
    return trades

# ============================================================================
# AJOUTEZ CETTE FONCTION POUR L'ANALYSE LLM QUOTIDIENNE
# ============================================================================
def daily_llm_analysis(cfg, log_file):
    """
    Analyse quotidienne avec LLM - Appelé chaque jour à 00:00 UTC
    """
    logger.info("=" * 70)
    logger.info("DAILY LLM MARKET ANALYSIS")
    logger.info("=" * 70)
    
    # Charge les trades récents
    recent_trades = load_recent_trades_from_log(log_file, days=7)
    
    if len(recent_trades) < 5:
        logger.info("Not enough trades for LLM analysis (need 5+)")
        return True  # Continue trading
    
    # Calcule statistiques
    total_trades = len(recent_trades)
    wins = len([t for t in recent_trades if t['result'] == 'TP'])
    losses = len([t for t in recent_trades if t['result'] == 'SL'])
    win_rate = (wins / total_trades * 100) if total_trades > 0 else 0
    total_pnl = sum(t['pnl'] for t in recent_trades)
    
    # Compte pertes consécutives
    consecutive_losses = 0
    for trade in reversed(recent_trades):
        if trade['result'] == 'SL':
            consecutive_losses += 1
        else:
            break
    
    # Prépare données pour LLM
    trades_data = {
        'total_trades': total_trades,
        'wins': wins,
        'losses': losses,
        'win_rate': win_rate,
        'total_pnl': total_pnl,
        'consecutive_losses': consecutive_losses,
        'recent_trades': recent_trades
    }
    
    market_context = {
        'date': datetime.now().strftime('%Y-%m-%d'),
        'symbol': 'NAS100',
        'timeframe': 'M15',
        'strategy': 'Donchian Breakout'
    }
    
    # Appel LLM
    try:
        # Récupère clé API depuis env
        api_key = os.getenv('OPENROUTER_API_KEY')
        if not api_key:
            logger.warning("OPENROUTER_API_KEY not set, using fallback analysis")
            analyst = LLMMarketAnalyst(api_key="dummy")
            analysis = analyst._fallback_analysis(trades_data)
        else:
            analyst = LLMMarketAnalyst(api_key=api_key)
            analysis = analyst.analyze_trading_performance(trades_data, market_context)
        
        # Log résultat
        logger.info(f"LLM Analysis: {json.dumps(analysis, indent=2)}")
        
        # Prend décision
        if analysis['recommendation'] == 'stop':
            logger.critical(f"🛑 LLM RECOMMENDS STOP: {analysis['reason']}")
            logger.critical(f"Risk Level: {analysis['risk_level']}")
            logger.critical("Bot will pause trading for 24 hours")
            return False  # Stop trading
        
        elif analysis['recommendation'] == 'pause':
            logger.warning(f"⚠️ LLM RECOMMENDS PAUSE: {analysis['reason']}")
            logger.warning("Bot will reduce activity")
            # Vous pouvez augmenter le sleep time ici
            return True  # Continue mais avec prudence
        
        else:  # continue
            logger.info(f"✅ LLM RECOMMENDS CONTINUE: {analysis['reason']}")
            logger.info(f"Market Regime: {analysis['market_regime']}")
            return True
            
    except Exception as e:
        logger.error(f"LLM analysis failed: {e}")
        # En cas d'erreur, continue trading (safer)
        return True

# ============================================================================
# AJOUTEZ CETTE VERIFICATION DANS LA MAIN LOOP
# ============================================================================

# Dans la fonction run(), après la vérification d'initialisation MT5,
# AJOUTEZ ce code:

def run(account_type, mt5_path, login, password, server):
    # ... code existant ...
    
    # Variables pour tracking LLM
    last_llm_check = None
    trading_enabled = True  # Contrôlé par LLM
    
    while True:
        try:
            # ... code existant de connexion MT5 ...
            
            # ============== NOUVEAU: LLM Daily Check ==============
            now = datetime.now(pytz.utc)
            
            # Check quotidien à 00:00 UTC
            if last_llm_check is None or now.date() > last_llm_check.date():
                logger.info("Running daily LLM analysis...")
                log_file = f"live_trader_{account_type}.log"
                trading_enabled = daily_llm_analysis(cfg, log_file)
                last_llm_check = now
                
                # Si LLM dit STOP, pause 24h
                if not trading_enabled:
                    logger.critical("Trading DISABLED by LLM for 24 hours")
                    time.sleep(86400)  # 24 heures
                    trading_enabled = True  # Re-enable après 24h
                    continue
            # =====================================================
            
            # ... reste du code existant ...
            # (checks de drawdown, news, etc.)
            
        except KeyboardInterrupt:
            # ... code existant ...


# ============================================================================
# USAGE RAPIDE (Sans modifier live_trader.py)
# ============================================================================

def test_llm_on_current_performance():
    """
    Test rapide de l'analyse LLM sur vos données actuelles
    """
    # VOS DONNÉES RÉELLES
    trades_data = {
        'total_trades': 15,
        'wins': 2,
        'losses': 13,
        'win_rate': 13.3,
        'total_pnl': -300,
        'consecutive_losses': 13,
        'recent_trades': []  # Rempli depuis logs
    }
    
    # Récupère clé API
    import os
    api_key = os.getenv('OPENROUTER_API_KEY')
    if not api_key:
        api_key = input("Entrez votre OpenRouter API key: ").strip()
    
    # Analyse
    analyst = LLMMarketAnalyst(api_key=api_key)
    result = analyst.analyze_trading_performance(trades_data)
    
    print("\n" + "="*70)
    print("LLM RECOMMENDATION")
    print("="*70)
    print(f"Action: {result['recommendation'].upper()}")
    print(f"Confidence: {result['confidence']}%")
    print(f"Market: {result['market_regime']}")
    print(f"Risk: {result['risk_level'].upper()}")
    print(f"Reason: {result['reason']}")
    print("="*70)
    
    return result

if __name__ == "__main__":
    test_llm_on_current_performance()
