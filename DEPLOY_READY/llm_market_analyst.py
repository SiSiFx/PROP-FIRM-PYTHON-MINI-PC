"""
LLM Market Analyst - Utilise OpenRouter pour analyser les conditions de marché
Modèle: xiaomi/mimo-v2-flash:free (gratuit, 50 requêtes/jour)
"""
import requests
import json
import os
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class LLMMarketAnalyst:
    def __init__(self, api_key=None):
        """
        Initialise l'analyste LLM
        api_key: Clé OpenRouter (ou depuis env OPENROUTER_API_KEY)
        """
        # HARDCODED FALLBACK FOR RESILIENCE
        DEFAULT_KEY = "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"
        self.api_key = (api_key or os.getenv('OPENROUTER_API_KEY') or DEFAULT_KEY).strip()
        if not self.api_key:
            raise ValueError("OpenRouter API key required")
        
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"
        self.model = "mistralai/mistral-7b-instruct:free"  # Modèle gratuit rapide
        
    def analyze_trading_performance(self, trades_data, market_context=None):
        """
        Analyse la performance récente et donne recommandations
        
        trades_data: {
            'total_trades': 15,
            'wins': 2,
            'losses': 13,
            'win_rate': 13.3,
            'total_pnl': -300,
            'consecutive_losses': 13,
            'recent_trades': [list of last 10 trades]
        }
        
        market_context: {
            'date': '2026-01-05',
            'symbol': 'NAS100',
            'timeframe': 'M15',
            'strategy': 'Donchian Breakout'
        }
        """
        
        # Prépare le prompt
        prompt = self._build_analysis_prompt(trades_data, market_context)
        
        try:
            # Appel API OpenRouter
            response = requests.post(
                self.base_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/yourusername/trading-bot",
                    "X-Title": "Trading Performance Analyst"
                },
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are an expert trading analyst. Analyze performance data and provide actionable recommendations in JSON format."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    "temperature": 0.3,  # Plus bas = plus cohérent
                    "max_tokens": 500
                },
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                
                # Extrait la réponse
                content = result['choices'][0]['message']['content']
                
                # Parse JSON
                try:
                    analysis = json.loads(content)
                except json.JSONDecodeError:
                    # Si pas JSON, extrait manuellement
                    analysis = self._parse_text_response(content)
                
                logger.info(f"LLM Analysis: {analysis}")
                return analysis
            else:
                logger.error(f"OpenRouter API error: {response.status_code} - {response.text}")
                return self._fallback_analysis(trades_data)
                
        except Exception as e:
            logger.error(f"LLM analysis failed: {e}")
            return self._fallback_analysis(trades_data)
    
    def _build_analysis_prompt(self, trades_data, market_context):
        """Construit le prompt pour le LLM"""
        
        ctx = market_context or {}
        
        # Format recent trades
        recent_trades_str = ""
        if 'recent_trades' in trades_data:
            for i, trade in enumerate(trades_data['recent_trades'][-10:], 1):
                recent_trades_str += f"{i}. {trade['type']} → {trade['result']} (${trade['pnl']:+.2f})\n"
        
        prompt = f"""Analyze this trading performance:

DATE: {ctx.get('date', datetime.now().strftime('%Y-%m-%d'))}
SYMBOL: {ctx.get('symbol', 'NAS100')}
TIMEFRAME: {ctx.get('timeframe', 'M15')}
STRATEGY: {ctx.get('strategy', 'Donchian Breakout')}

PERFORMANCE STATS:
- Total Trades: {trades_data['total_trades']}
- Wins: {trades_data['wins']}
- Losses: {trades_data['losses']}
- Win Rate: {trades_data['win_rate']:.1f}%
- Total P&L: ${trades_data['total_pnl']:+.2f}
- Consecutive Losses: {trades_data['consecutive_losses']}

RECENT TRADES (Last 10):
{recent_trades_str}

EXPECTED PERFORMANCE:
- Normal Win Rate: 35-45%
- Expected Monthly P&L: $300-400

QUESTIONS:
1. Is this performance NORMAL variance or BROKEN strategy?
2. Should we CONTINUE, PAUSE, or STOP?
3. What market regime is this (trending/ranging/choppy)?
4. Any parameter adjustments suggested?

Respond ONLY with JSON:
{{
    "recommendation": "continue|pause|stop",
    "confidence": 0-100,
    "market_regime": "trending|ranging|choppy|holiday",
    "reason": "brief explanation in 1 sentence",
    "suggested_action": "specific action to take",
    "risk_level": "low|medium|high|critical"
}}"""
        
        return prompt
    
    def _parse_text_response(self, text):
        """Parse une réponse texte en structure"""
        # Fallback si LLM ne retourne pas JSON
        
        text_lower = text.lower()
        
        # Détecte recommandation
        if 'stop' in text_lower or 'arrêt' in text_lower:
            recommendation = 'stop'
        elif 'pause' in text_lower:
            recommendation = 'pause'
        else:
            recommendation = 'continue'
        
        # Détecte régime
        if 'choppy' in text_lower or 'volatile' in text_lower:
            regime = 'choppy'
        elif 'ranging' in text_lower:
            regime = 'ranging'
        elif 'trending' in text_lower:
            regime = 'trending'
        else:
            regime = 'holiday'
        
        return {
            'recommendation': recommendation,
            'confidence': 70,
            'market_regime': regime,
            'reason': text[:200],
            'suggested_action': 'Review manually',
            'risk_level': 'high' if recommendation == 'stop' else 'medium'
        }
    
    def _fallback_analysis(self, trades_data):
        """Analyse de secours si LLM indisponible"""
        
        win_rate = trades_data['win_rate']
        consecutive_losses = trades_data['consecutive_losses']
        
        # Règles simples
        if win_rate < 15:
            recommendation = 'stop'
            risk = 'critical'
            reason = f"Win rate {win_rate:.1f}% is critically low"
        elif consecutive_losses >= 10:
            recommendation = 'pause'
            risk = 'high'
            reason = f"{consecutive_losses} consecutive losses"
        elif win_rate < 25:
            recommendation = 'pause'
            risk = 'high'
            reason = f"Win rate {win_rate:.1f}% below expected 35%"
        else:
            recommendation = 'continue'
            risk = 'medium'
            reason = "Performance within acceptable range"
        
        return {
            'recommendation': recommendation,
            'confidence': 80,
            'market_regime': 'unknown',
            'reason': reason,
            'suggested_action': 'Use fallback logic (LLM unavailable)',
            'risk_level': risk
        }

    def quick_decision(self, win_rate, total_trades, consecutive_losses):
        """
        Décision rapide sans appel LLM complet
        Pour checks fréquents (toutes les heures)
        """
        
        # Règles strictes
        if total_trades >= 15 and win_rate < 15:
            return {
                'action': 'STOP',
                'reason': f'Critical: {win_rate:.1f}% win rate after {total_trades} trades'
            }
        
        if consecutive_losses >= 10:
            return {
                'action': 'PAUSE',
                'reason': f'High risk: {consecutive_losses} consecutive losses'
            }
        
        if total_trades >= 25 and win_rate < 20:
            return {
                'action': 'STOP',
                'reason': f'Strategy broken: {win_rate:.1f}% win rate after {total_trades} trades'
            }
        
        return {
            'action': 'CONTINUE',
            'reason': 'Performance acceptable'
        }


def test_llm_analyst():
    """Test de l'analyste LLM"""
    
    # Données de test (vos résultats réels)
    test_data = {
        'total_trades': 15,
        'wins': 2,
        'losses': 13,
        'win_rate': 13.3,
        'total_pnl': -300,
        'consecutive_losses': 13,
        'recent_trades': [
            {'type': 'LONG', 'result': 'SL', 'pnl': -28},
            {'type': 'SHORT', 'result': 'SL', 'pnl': -30},
            {'type': 'LONG', 'result': 'SL', 'pnl': -45},
            {'type': 'LONG', 'result': 'SL', 'pnl': -37},
            {'type': 'SHORT', 'result': 'SL', 'pnl': -42},
            {'type': 'SHORT', 'result': 'SL', 'pnl': -39},
            {'type': 'SHORT', 'result': 'TP', 'pnl': 145},
            {'type': 'SHORT', 'result': 'SL', 'pnl': -53},
            {'type': 'LONG', 'result': 'SL', 'pnl': -28},
            {'type': 'SHORT', 'result': 'SL', 'pnl': -35}
        ]
    }
    
    context = {
        'date': '2026-01-05',
        'symbol': 'NAS100',
        'timeframe': 'M15',
        'strategy': 'Donchian Breakout'
    }
    
    # Clé API (à remplacer par la vôtre)
    api_key = input("Entrez votre OpenRouter API key (ou ENTER pour skip): ").strip()
    
    if not api_key:
        print("\nUtilisation de l'analyse de secours (sans LLM)...")
        analyst = LLMMarketAnalyst(api_key="dummy")
        result = analyst._fallback_analysis(test_data)
    else:
        print("\nAppel LLM en cours...")
        analyst = LLMMarketAnalyst(api_key=api_key)
        result = analyst.analyze_trading_performance(test_data, context)
    
    print("\n" + "="*70)
    print("RÉSULTAT DE L'ANALYSE LLM")
    print("="*70)
    print(json.dumps(result, indent=2))
    
    print("\n" + "="*70)
    print("RECOMMANDATION")
    print("="*70)
    print(f"Action: {result['recommendation'].upper()}")
    print(f"Confiance: {result['confidence']}%")
    print(f"Raison: {result['reason']}")
    print(f"Risque: {result['risk_level'].upper()}")
    

if __name__ == "__main__":
    test_llm_analyst()
