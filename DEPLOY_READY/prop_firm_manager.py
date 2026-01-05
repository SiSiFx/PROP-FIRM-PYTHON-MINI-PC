"""
AI Prop Firm Manager - Master System
Combines text LLM + vision LLM + automated decisions

Acts as professional prop firm risk manager:
- Daily analysis (text)
- Weekly deep dive (vision)
- Automatic trading decisions
- Risk management
- Reporting
"""
import os
import json
import logging
from datetime import datetime, timedelta
from llm_market_analyst import LLMMarketAnalyst
from vision_chart_analyst import ChartGenerator, VisionLLMAnalyst

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class PropFirmManager:
    """
    Master AI Manager pour prop firm
    Gère 2 comptes, analyse performance, prend décisions automatiques
    """
    
    def __init__(self, openrouter_key=None):
        """
        Initialise le gestionnaire
        """
        DEFAULT_KEY = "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"
        self.api_key = (openrouter_key or os.getenv('OPENROUTER_API_KEY') or DEFAULT_KEY).strip()
        
        # Analysts
        self.text_analyst = LLMMarketAnalyst(api_key=self.api_key) if self.api_key else None
        self.vision_analyst = VisionLLMAnalyst(api_key=self.api_key) if self.api_key else None
        self.chart_generator = ChartGenerator()
        
        # State
        self.trading_enabled = True
        self.last_daily_check = None
        self.last_weekly_check = None
        
        # History
        self.decision_history = []
        self.alerts = []
        self.state_file = 'local_ai_state.json'
        
        # Load persistent state
        self._load_state()
        
        logger.info("🏦 AI Prop Firm Manager initialized")
    
    def _load_state(self):
        """Loads last check dates from local file"""
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, 'r') as f:
                    state = json.load(f)
                    if 'last_daily_check' in state:
                        self.last_daily_check = datetime.fromisoformat(state['last_daily_check'])
                    if 'last_weekly_check' in state:
                        self.last_weekly_check = datetime.fromisoformat(state['last_weekly_check'])
                    logger.info(f"💾 Loaded AI state. Last weekly: {self.last_weekly_check}")
            except Exception as e:
                logger.error(f"Failed to load AI state: {e}")

    def _save_state(self):
        """Saves last check dates to local file"""
        try:
            state = {
                'last_daily_check': self.last_daily_check.isoformat() if self.last_daily_check else None,
                'last_weekly_check': self.last_weekly_check.isoformat() if self.last_weekly_check else None
            }
            with open(self.state_file, 'w') as f:
                json.dump(state, f, indent=2)
            logger.info("💾 AI state saved")
        except Exception as e:
            logger.error(f"Failed to save AI state: {e}")
        
    def weekly_vision_review(self, df, recent_trades):
        """
        Revue hebdomadaire approfondie avec Vision AI
        Appelé chaque lundi
        """
        logger.info("="*70)
        logger.info("🔍 WEEKLY VISION REVIEW")
        logger.info("="*70)
        
        if not self.vision_analyst:
            logger.warning("⚠️ No API key - skipping vision analysis")
            return {'recommendation': 'continue', 'reason': 'No vision available'}
        
        try:
            # 1. Generate professional chart
            logger.info("📊 Generating trading chart...")
            chart_path = self.chart_generator.generate_trading_chart(
                df, 
                recent_trades,
                'weekly_review_chart.png'
            )
            logger.info(f"✅ Chart saved: {chart_path}")
            
            # 2. Prepare performance data
            performance_data = self._calculate_performance(recent_trades)
            
            # 3. Vision analysis
            logger.info("👁️ Running vision AI analysis...")
            analysis = self.vision_analyst.analyze_chart(
                chart_path,
                performance_data,
                context={
                    'date': datetime.now().strftime('%Y-%m-%d'),
                    'symbol': 'NAS100',
                    'timeframe': 'M15',
                    'strategy': 'Donchian Breakout'
                }
            )
            
            if analysis:
                logger.info("✅ Vision analysis complete")
                logger.info(json.dumps(analysis, indent=2))
                
                # Update state
                self.last_weekly_check = datetime.now()
                self._save_state()
                
                # Save report
                self._save_weekly_report(analysis, performance_data)
                
                # Make decision
                decision = self._make_weekly_decision(analysis, performance_data)
                return decision
            else:
                logger.error("❌ Vision analysis failed")
                return self._fallback_decision(performance_data)
                
        except Exception as e:
            logger.error(f"Vision review failed: {e}")
            return self._fallback_decision(performance_data)
    
    def daily_text_check(self, recent_trades):
        """
        Check quotidien rapide avec Text LLM
        Appelé chaque jour
        """
        logger.info("="*70)
        logger.info("📊 DAILY PERFORMANCE CHECK")
        logger.info("="*70)
        
        if not self.text_analyst:
            logger.warning("⚠️ No API key - using fallback rules")
            return self._fallback_daily_check(recent_trades)
        
        try:
            # Calculate performance
            performance_data = self._calculate_performance(recent_trades)
            
            logger.info(f"Trades: {performance_data['total_trades']}")
            logger.info(f"Win Rate: {performance_data['win_rate']:.1f}%")
            logger.info(f"P&L: ${performance_data['total_pnl']:+.2f}")
            
            # LLM analysis
            logger.info("🤖 Running LLM analysis...")
            analysis = self.text_analyst.analyze_trading_performance(
                performance_data,
                market_context={
                    'date': datetime.now().strftime('%Y-%m-%d'),
                    'symbol': 'NAS100',
                    'timeframe': 'M15',
                    'strategy': 'Donchian Breakout'
                }
            )
            
            if analysis:
                logger.info("✅ LLM analysis complete")
                logger.info(f"Recommendation: {analysis['recommendation'].upper()}")
                logger.info(f"Reason: {analysis['reason']}")
                
                # Update state
                self.last_daily_check = datetime.now()
                self._save_state()
                
                # Make decision
                decision = self._make_daily_decision(analysis, performance_data)
                return decision
            else:
                logger.error("❌ LLM analysis failed")
                return self._fallback_daily_check(recent_trades)
                
        except Exception as e:
            logger.error(f"Daily check failed: {e}")
            return self._fallback_daily_check(recent_trades)
    
    def hourly_safety_check(self, recent_trades):
        """
        Check de sécurité toutes les heures
        Règles strictes sans LLM
        """
        performance = self._calculate_performance(recent_trades)
        
        total_trades = performance['total_trades']
        win_rate = performance['win_rate']
        consecutive_losses = performance['consecutive_losses']
        total_pnl = performance['total_pnl']
        
        # Hard stop conditions
        if total_trades >= 25 and win_rate < 15:
            logger.critical("🛑 CRITICAL: Win rate <15% after 25 trades")
            return {
                'action': 'STOP',
                'reason': f'Critical low win rate: {win_rate:.1f}%',
                'severity': 'CRITICAL'
            }
        
        if consecutive_losses >= 10:
            logger.critical("🛑 CRITICAL: 10+ consecutive losses")
            return {
                'action': 'STOP',
                'reason': f'{consecutive_losses} consecutive losses',
                'severity': 'CRITICAL'
            }
        
        if total_pnl < -500:
            logger.critical("🛑 CRITICAL: Total loss >$500")
            return {
                'action': 'STOP',
                'reason': f'Drawdown: ${total_pnl}',
                'severity': 'CRITICAL'
            }
        
        # Warning conditions
        if total_trades >= 15 and win_rate < 20:
            logger.warning("⚠️ WARNING: Low win rate")
            return {
                'action': 'PAUSE',
                'reason': f'Win rate only {win_rate:.1f}%',
                'severity': 'HIGH'
            }
        
        # All good
        return {
            'action': 'CONTINUE',
            'reason': 'All safety checks passed',
            'severity': 'LOW'
        }
    
    def should_trade_now(self, recent_trades):
        """
        Décision finale: doit-on trader maintenant?
        
        Returns: (bool, str) - (should_trade, reason)
        """
        # Safety check first
        safety = self.hourly_safety_check(recent_trades)
        
        if safety['action'] == 'STOP':
            self.trading_enabled = False
            self._send_alert(f"🛑 TRADING STOPPED: {safety['reason']}")
            return False, safety['reason']
        
        if safety['action'] == 'PAUSE':
            self._send_alert(f"⚠️ TRADING PAUSED: {safety['reason']}")
            return False, safety['reason']
        
        # If enabled by manager, trade
        if self.trading_enabled:
            return True, "Trading enabled"
        else:
            return False, "Disabled by manager decision"
    
    def _calculate_performance(self, trades):
        """Calculate performance metrics"""
        if not trades:
            return {
                'total_trades': 0,
                'wins': 0,
                'losses': 0,
                'win_rate': 0,
                'total_pnl': 0,
                'consecutive_losses': 0,
                'recent_trades': []
            }
        
        wins = len([t for t in trades if t['result'] == 'TP'])
        losses = len([t for t in trades if t['result'] == 'SL'])
        win_rate = (wins / len(trades) * 100) if trades else 0
        total_pnl = sum(t['pnl'] for t in trades)
        
        # Consecutive losses
        consecutive_losses = 0
        for trade in reversed(trades):
            if trade['result'] == 'SL':
                consecutive_losses += 1
            else:
                break
        
        return {
            'total_trades': len(trades),
            'wins': wins,
            'losses': losses,
            'win_rate': win_rate,
            'total_pnl': total_pnl,
            'consecutive_losses': consecutive_losses,
            'recent_trades': trades
        }
    
    def _make_weekly_decision(self, analysis, performance):
        """Make decision based on weekly vision analysis"""
        recommendation = analysis.get('recommendation', 'continue')
        
        if recommendation == 'stop':
            self.trading_enabled = False
            logger.critical(f"🛑 Vision AI recommends STOP")
            self._send_alert(f"Vision AI: STOP TRADING\n{analysis.get('visual_diagnosis', 'See report')}")
            
        elif recommendation == 'pause':
            self.trading_enabled = False
            logger.warning(f"⚠️ Vision AI recommends PAUSE")
            self._send_alert(f"Vision AI: PAUSE TRADING\n{analysis.get('visual_diagnosis', 'See report')}")
        
        else:
            self.trading_enabled = True
            logger.info(f"✅ Vision AI says CONTINUE")
        
        return {
            'action': recommendation.upper(),
            'source': 'vision',
            'confidence': analysis.get('confidence', 50),
            'reason': analysis.get('visual_diagnosis', 'No diagnosis'),
            'performance': performance
        }
    
    def _make_daily_decision(self, analysis, performance):
        """Make decision based on daily text analysis"""
        recommendation = analysis.get('recommendation', 'continue')
        
        if recommendation == 'stop':
            self.trading_enabled = False
            logger.critical(f"🛑 LLM recommends STOP")
            
        elif recommendation == 'pause':
            # Don't override if already disabled
            if self.trading_enabled:
                logger.warning(f"⚠️ LLM recommends PAUSE")
        
        return {
            'action': recommendation.upper(),
            'source': 'text_llm',
            'confidence': analysis.get('confidence', 50),
            'reason': analysis.get('reason', 'No reason'),
            'performance': performance
        }
    
    def _fallback_decision(self, performance):
        """Fallback decision without LLM"""
        win_rate = performance['win_rate']
        total_trades = performance['total_trades']
        
        if total_trades >= 15 and win_rate < 15:
            return {'action': 'STOP', 'source': 'fallback', 'reason': 'Critical win rate'}
        elif total_trades >= 10 and win_rate < 20:
            return {'action': 'PAUSE', 'source': 'fallback', 'reason': 'Low win rate'}
        else:
            return {'action': 'CONTINUE', 'source': 'fallback', 'reason': 'Acceptable'}
    
    def _fallback_daily_check(self, trades):
        """Fallback daily check without LLM"""
        performance = self._calculate_performance(trades)
        return self._fallback_decision(performance)
    
    def _send_alert(self, message):
        """Send alert (log for now, could email/SMS later)"""
        logger.critical(f"🚨 ALERT: {message}")
        self.alerts.append({
            'time': datetime.now(),
            'message': message
        })
    
    def _save_weekly_report(self, analysis, performance):
        """Save weekly vision report"""
        report = {
            'date': datetime.now().strftime('%Y-%m-%d'),
            'type': 'weekly_vision',
            'analysis': analysis,
            'performance': performance
        }
        
        filename = f"reports/weekly_{datetime.now().strftime('%Y%m%d')}.json"
        os.makedirs('reports', exist_ok=True)
        
        with open(filename, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"📄 Report saved: {filename}")


# =============================================================================
# DEMO / TEST
# =============================================================================

def demo_prop_firm_manager():
    """Demo du système complet"""
    
    print("="*70)
    print("🏦 AI PROP FIRM MANAGER - DEMO")
    print("="*70)
    
    # Initialize
    manager = PropFirmManager()
    
    # Fake trades (vos données réelles)
    fake_trades = [
        {'type': 'LONG', 'result': 'SL', 'pnl': -28, 'entry_time': '2025-12-23 16:50'},
        {'type': 'SHORT', 'result': 'TP', 'pnl': 145, 'entry_time': '2025-12-29 10:45'},
        {'type': 'SHORT', 'result': 'SL', 'pnl': -30, 'entry_time': '2025-12-29 16:00'},
        {'type': 'LONG', 'result': 'SL', 'pnl': -45, 'entry_time': '2025-12-29 16:45'},
        {'type': 'LONG', 'result': 'SL', 'pnl': -37, 'entry_time': '2025-12-30 17:00'},
        {'type': 'SHORT', 'result': 'SL', 'pnl': -42, 'entry_time': '2025-12-31 18:00'},
        {'type': 'SHORT', 'result': 'SL', 'pnl': -39, 'entry_time': '2025-12-31 22:15'},
        {'type': 'SHORT', 'result': 'TP', 'pnl': 145, 'entry_time': '2026-01-02 17:15'},
        {'type': 'SHORT', 'result': 'SL', 'pnl': -53, 'entry_time': '2026-01-02 18:00'},
        {'type': 'LONG', 'result': 'SL', 'pnl': -28, 'entry_time': '2026-01-05 14:00'},
        {'type': 'SHORT', 'result': 'SL', 'pnl': -35, 'entry_time': '2026-01-05 16:00'},
        {'type': 'LONG', 'result': 'SL', 'pnl': -42, 'entry_time': '2026-01-05 18:00'},
        {'type': 'SHORT', 'result': 'SL', 'pnl': -38, 'entry_time': '2026-01-05 19:00'},
        {'type': 'LONG', 'result': 'SL', 'pnl': -29, 'entry_time': '2026-01-05 20:00'},
        {'type': 'SHORT', 'result': 'SL', 'pnl': -31, 'entry_time': '2026-01-05 21:00'},
    ]
    
    # Hourly safety check
    print("\n1️⃣ HOURLY SAFETY CHECK")
    print("-"*70)
    safety = manager.hourly_safety_check(fake_trades)
    print(f"Action: {safety['action']}")
    print(f"Reason: {safety['reason']}")
    print(f"Severity: {safety['severity']}")
    
    # Should trade?
    print("\n2️⃣ TRADING DECISION")
    print("-"*70)
    should_trade, reason = manager.should_trade_now(fake_trades)
    print(f"Should trade: {should_trade}")
    print(f"Reason: {reason}")
    
    # Daily check (needs API key)
    if os.getenv('OPENROUTER_API_KEY'):
        print("\n3️⃣ DAILY LLM CHECK")
        print("-"*70)
        decision = manager.daily_text_check(fake_trades)
        print(f"Decision: {decision}")
    else:
        print("\n⚠️ Daily LLM check skipped (no API key)")
    
    print("\n" + "="*70)
    print("✅ Demo complete!")
    print("="*70)


if __name__ == "__main__":
    demo_prop_firm_manager()
