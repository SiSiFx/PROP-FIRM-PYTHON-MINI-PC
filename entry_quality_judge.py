"""
Entry Quality Judge - L'IA évalue chaque signal avant trade
Utilise LLM pour juger si l'entrée est de qualité
"""
import requests
import json
import os
from datetime import datetime

class EntryQualityJudge:
    """
    Juge la qualité d'une entrée de trade AVANT exécution
    Utilise Gemini 2.0 Flash gratuit
    """
    
    def __init__(self, api_key=None):
        self.api_key = api_key or os.getenv('OPENROUTER_API_KEY')
        if not self.api_key:
            raise ValueError("OpenRouter API key required")
        
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"
        self.model = "google/gemini-2.0-flash-exp:free"
        
    def judge_entry(self, signal_data, market_data, recent_performance):
        """
        Juge la qualité d'un signal de trade
        
        signal_data: {
            'type': 'LONG' ou 'SHORT',
            'entry_price': 25500,
            'sl': 25450,
            'tp': 25650,
            'regime': True,
            'impulse': True,
            'donchian_breakout': True
        }
        
        market_data: {
            'current_price': 25500,
            'high_24h': 25600,
            'low_24h': 25400,
            'atr': 50,
            'volatility': 'normal'
        }
        
        recent_performance: {
            'last_10_trades': [wins/losses],
            'win_rate': 30,
            'consecutive_losses': 2
        }
        
        Returns: {
            'quality_score': 0-100,
            'should_take': True/False,
            'reason': 'explanation',
            'confidence': 0-100
        }
        """
        
        prompt = self._build_entry_prompt(signal_data, market_data, recent_performance)
        
        try:
            response = requests.post(
                self.base_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are an expert trading entry judge. Evaluate trade setups and give quality scores."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    "temperature": 0.3,
                    "max_tokens": 300
                },
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                content = result['choices'][0]['message']['content']
                
                # Parse JSON response
                try:
                    judgment = json.loads(content)
                except:
                    # Fallback parsing
                    judgment = self._parse_text_judgment(content)
                
                return judgment
            else:
                return self._fallback_judgment(signal_data, market_data, recent_performance)
                
        except Exception as e:
            print(f"Entry judge failed: {e}")
            return self._fallback_judgment(signal_data, market_data, recent_performance)
    
    def _build_entry_prompt(self, signal, market, performance):
        """Build prompt for entry judgment"""
        
        prompt = f"""Judge this NAS100 M15 trade entry quality:

SIGNAL:
- Type: {signal.get('type', 'N/A')}
- Entry: ${signal.get('entry_price', 0):.2f}
- Stop Loss: ${signal.get('sl', 0):.2f}
- Take Profit: ${signal.get('tp', 0):.2f}
- Risk/Reward: {abs((signal.get('tp', 0) - signal.get('entry_price', 0)) / (signal.get('entry_price', 0) - signal.get('sl', 0))):.1f}:1

CONDITIONS:
- Regime Filter: {signal.get('regime', False)}
- Impulse: {signal.get('impulse', False)}
- Donchian Breakout: {signal.get('donchian_breakout', False)}

MARKET CONTEXT:
- Current Price: ${market.get('current_price', 0):.2f}
- 24H Range: ${market.get('low_24h', 0):.2f} - ${market.get('high_24h', 0):.2f}
- ATR: {market.get('atr', 0):.2f}
- Volatility: {market.get('volatility', 'normal')}

RECENT PERFORMANCE:
- Last 10 trades: {performance.get('last_10_trades', [])}
- Win Rate: {performance.get('win_rate', 0):.1f}%
- Consecutive Losses: {performance.get('consecutive_losses', 0)}

QUESTIONS:
1. Is this a HIGH QUALITY setup? (clear breakout, good conditions)
2. Or is it MARGINAL? (borderline, risky conditions)
3. Should we SKIP it? (low quality, high risk)

Consider:
- Is price near 24H high/low? (good breakout or false breakout?)
- Is volatility appropriate? (not too choppy)
- Are recent results suggesting strategy working?
- Is this a clear signal or marginal?

Respond ONLY JSON:
{{
    "quality_score": 0-100,
    "should_take": true/false,
    "reason": "1-sentence explanation",
    "confidence": 0-100,
    "risk_assessment": "low|medium|high"
}}"""
        
        return prompt
    
    def _parse_text_judgment(self, text):
        """Fallback text parsing"""
        text_lower = text.lower()
        
        # Detect decision
        if 'skip' in text_lower or 'avoid' in text_lower:
            should_take = False
            quality = 30
        elif 'high quality' in text_lower or 'excellent' in text_lower:
            should_take = True
            quality = 80
        elif 'marginal' in text_lower or 'borderline' in text_lower:
            should_take = False
            quality = 50
        else:
            should_take = True
            quality = 60
        
        return {
            'quality_score': quality,
            'should_take': should_take,
            'reason': text[:100],
            'confidence': 60,
            'risk_assessment': 'medium'
        }
    
    def _fallback_judgment(self, signal, market, performance):
        """Fallback judgment without LLM"""
        
        # Simple rules
        quality = 50
        
        # Check conditions
        if signal.get('regime') and signal.get('impulse'):
            quality += 20
        
        # Check recent performance
        if performance.get('win_rate', 0) > 30:
            quality += 10
        
        if performance.get('consecutive_losses', 0) >= 5:
            quality -= 20
        
        # Check if near extremes
        current = market.get('current_price', 0)
        high_24h = market.get('high_24h', 0)
        low_24h = market.get('low_24h', 0)
        
        if signal.get('type') == 'LONG' and current < (low_24h + (high_24h - low_24h) * 0.3):
            quality += 15  # Buying low
        elif signal.get('type') == 'SHORT' and current > (low_24h + (high_24h - low_24h) * 0.7):
            quality += 15  # Selling high
        
        should_take = quality >= 60
        
        return {
            'quality_score': quality,
            'should_take': should_take,
            'reason': f'Fallback rule-based score: {quality}/100',
            'confidence': 50,
            'risk_assessment': 'medium'
        }


# =============================================================================
# INTEGRATION AVEC LIVE TRADER
# =============================================================================

def should_take_this_entry(signal_long, signal_short, current_df, recent_trades, api_key=None):
    """
    Fonction helper pour live_trader.py
    Juge si on doit prendre ce signal
    
    Returns: (should_take, reason)
    """
    
    judge = EntryQualityJudge(api_key=api_key)
    
    # Prépare signal data
    if signal_long:
        signal_type = 'LONG'
    elif signal_short:
        signal_type = 'SHORT'
    else:
        return False, "No signal"
    
    last_bar = current_df.iloc[-1]
    
    signal_data = {
        'type': signal_type,
        'entry_price': last_bar['close'],
        'sl': 0,  # Calculate from strategy
        'tp': 0,  # Calculate from strategy
        'regime': last_bar.get('regime', False),
        'impulse': last_bar.get('impulse', False),
        'donchian_breakout': True
    }
    
    market_data = {
        'current_price': last_bar['close'],
        'high_24h': current_df.tail(96)['high'].max(),  # 96 bars = 24h on M15
        'low_24h': current_df.tail(96)['low'].min(),
        'atr': last_bar.get('atr', 50),
        'volatility': 'normal'
    }
    
    # Performance récente
    if recent_trades:
        last_10 = recent_trades[-10:]
        wins = len([t for t in last_10 if t.get('result') == 'TP'])
        win_rate = wins / len(last_10) * 100 if last_10 else 0
        
        consecutive_losses = 0
        for trade in reversed(recent_trades):
            if trade.get('result') == 'SL':
                consecutive_losses += 1
            else:
                break
    else:
        win_rate = 100
        consecutive_losses = 0
    
    recent_performance = {
        'last_10_trades': [t.get('result') for t in recent_trades[-10:]] if recent_trades else [],
        'win_rate': win_rate,
        'consecutive_losses': consecutive_losses
    }
    
    # Judge
    judgment = judge.judge_entry(signal_data, market_data, recent_performance)
    
    return judgment['should_take'], judgment['reason']


# =============================================================================
# TEST
# =============================================================================

def test_entry_judge():
    """Test du juge d'entrée"""
    
    # Signal de test
    signal_data = {
        'type': 'LONG',
        'entry_price': 25500,
        'sl': 25450,
        'tp': 25650,
        'regime': True,
        'impulse': True,
        'donchian_breakout': True
    }
    
    market_data = {
        'current_price': 25500,
        'high_24h': 25600,
        'low_24h': 25400,
        'atr': 50,
        'volatility': 'normal'
    }
    
    recent_performance = {
        'last_10_trades': ['SL', 'SL', 'TP', 'SL', 'SL', 'SL', 'TP', 'SL', 'SL', 'SL'],
        'win_rate': 20,
        'consecutive_losses': 4
    }
    
    # Test
    api_key = os.getenv('OPENROUTER_API_KEY')
    if not api_key:
        api_key = input("Enter OpenRouter API key (or ENTER for fallback): ").strip()
    
    if api_key:
        judge = EntryQualityJudge(api_key=api_key)
        judgment = judge.judge_entry(signal_data, market_data, recent_performance)
    else:
        judge = EntryQualityJudge(api_key="dummy")
        judgment = judge._fallback_judgment(signal_data, market_data, recent_performance)
    
    print("\n" + "="*70)
    print("ENTRY QUALITY JUDGMENT")
    print("="*70)
    print(f"Quality Score: {judgment['quality_score']}/100")
    print(f"Should Take: {judgment['should_take']}")
    print(f"Reason: {judgment['reason']}")
    print(f"Confidence: {judgment['confidence']}%")
    print(f"Risk: {judgment['risk_assessment']}")
    print("="*70)
    
    if judgment['should_take']:
        print("\n✅ TAKE THIS TRADE")
    else:
        print("\n❌ SKIP THIS TRADE")


if __name__ == "__main__":
    test_entry_judge()
