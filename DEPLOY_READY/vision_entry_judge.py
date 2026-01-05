"""
Vision-Enhanced Entry Quality Judge
L'IA VOIT le chart avant de décider si le trade est bon!
"""
import matplotlib
matplotlib.use('Agg')  # Non-GUI backend
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
import pandas as pd
import numpy as np
import base64
import io
import requests
import json
import os
from datetime import datetime

class VisionEntryJudge:
    """
    Entry Judge avec VISION - voit le chart avant de décider
    """
    
    def __init__(self, api_key=None):
        # HARDCODED FALLBACK FOR RESILIENCE
        DEFAULT_KEY = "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"
        self.api_key = (api_key or os.getenv('OPENROUTER_API_KEY') or DEFAULT_KEY).strip()
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"
        self.model = "google/gemini-2.0-flash-exp:free"
        
        # Log masked key to verify which one is actually being used
        masked = f"{self.api_key[:6]}...{self.api_key[-4:]}" if len(self.api_key) > 10 else "INVALID"
        print(f"👁️ Vision Judge initialized with key: {masked}")
    
    def judge_entry_with_vision(self, df, signal_type, recent_trades):
        """
        Juge une entrée EN VOYANT LE CHART MTF
        
        df: DataFrame avec historique suffisant pour H1/H4 (besoin de ~1000 bars)
        signal_type: 'LONG' ou 'SHORT'
        recent_trades: Liste des trades récents
        """
        from mtf_vision import create_mtf_vision_chart
        
        # 1. Generate MTF chart (High Quality)
        chart_path = "mtf_vision_entry.png"
        create_mtf_vision_chart(df, signal_type, filename=chart_path)
        
        # 2. Prepare context
        context = self._prepare_context(df, signal_type, recent_trades)
        
        # 3. Vision analysis
        judgment = self._vision_analysis(chart_path, signal_type, context)
        
        return judgment
    
    def _generate_entry_chart(self, df, signal_type, filename='entry_setup.png'):
        """Obsolete - replaced by create_mtf_vision_chart"""
        return filename
    
    def _prepare_context(self, df, signal_type, recent_trades):
        """Prépare le contexte pour l'IA"""
        
        last_bar = df.iloc[-1]
        
        # Recent performance
        if recent_trades:
            last_10 = recent_trades[-10:]
            wins = len([t for t in last_10 if t.get('result') == 'TP'])
            win_rate = wins / len(last_10) * 100 if last_10 else 0
            consecutive_losses = 0
            for t in reversed(recent_trades):
                if t.get('result') == 'SL':
                    consecutive_losses += 1
                else:
                    break
        else:
            win_rate = 100
            consecutive_losses = 0
        
        context = {
            'signal_type': signal_type,
            'entry_price': last_bar['close'],
            'regime': last_bar.get('regime', False),
            'impulse': last_bar.get('impulse', False),
            'atr': last_bar.get('atr', 50),
            'recent_win_rate': win_rate,
            'consecutive_losses': consecutive_losses,
            'total_recent_trades': len(recent_trades[-10:]) if recent_trades else 0
        }
        
        return context
    
    def _vision_analysis(self, chart_path, signal_type, context):
        """Analyse avec Gemini Vision"""
        
        # Load image
        with open(chart_path, 'rb') as f:
            image_bytes = f.read()
        image_base64 = base64.b64encode(image_bytes).decode('utf-8')
        
        # Build prompt for Institutional-Grade Top-Down Analysis
        prompt = f"""You are a Lead Institutional Risk Manager for a $500k Prop Firm account. 
You have ONE CHANCE to approve or reject this {signal_type} trade on NAS100.

TIME PANELS:
- TOP: Higher Time Frame (H4) - Look for major trend, key order blocks, and direction.
- MIDDLE: Mid Time Frame (H1) - Look for medium-term momentum and structure alignment.
- BOTTOM: Execution Time Frame (M15) - Look for the entry signal ({signal_type}), Donchian breakout quality, and local volatility.

INSTITUTIONAL CHECKLIST:
1. **Liquidity Sweep**: Did price recently sweep a major H4/H1 high/low before this signal? (Look for long wicks indicating stop hunts).
2. **Top-Down Alignment**: Is the M15 breakout moving WITH the H1/H4 momentum? If H4 is bearish and the M15 signal is LONG, it must be an exceptional reversal setup or be REJECTED.
3. **Breakout Quality**: Is the breakout bar strong and full-bodied? Avoid weak, "wicky" breakouts that lack conviction.
4. **Volume/Volatility Context**: Check the ATR panel. Do we have healthy expansion or is the move already exhausted?
5. **Key Levels**: Are we longing into a major H4 resistance or shorting into a major H1 support?

DECISION CRITERIA (PROP FIRM RULES):
- Be EXTREMELY AGGRESSIVE with rejections. Only "Elite" setups which show clear HTF alignment are allowed.
- If the market looks choppy or sideways on HTF, REJECT.
- The goal is to PROTECT CAPITAL at all costs.

Respond ONLY in JSON:
{{
    "should_take": true/false,
    "quality_score": 0-100,
    "visual_assessment": "Elite summary of H4 structure, H1 alignment, and M15 breakout strength.",
    "reason": "Specific institutional reason for approval or rejection - 1 sentence.",
    "confidence": 0-100
}}"""
        
        try:
            response = requests.post(
                self.base_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://openrouter.ai",
                    "X-Title": "QT Funded Bot AI"
                },
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": prompt
                                },
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:image/png;base64,{image_base64}"
                                    }
                                }
                            ]
                        }
                    ],
                    "temperature": 0.1,
                    "max_tokens": 500
                },
                timeout=45
            )
            
            if response.status_code == 200:
                result = response.json()
                content = result['choices'][0]['message']['content']
                
                # Parse JSON
                try:
                    # Remove markdown code blocks if present
                    if '```json' in content:
                        content = content.split('```json')[1].split('```')[0]
                    elif '```' in content:
                        content = content.split('```')[1].split('```')[0]
                    
                    judgment = json.loads(content.strip())
                except:
                    # Fallback
                    judgment = {
                        'should_take': 'skip' not in content.lower(),
                        'quality_score': 50,
                        'visual_assessment': content[:200],
                        'reason': 'Failed to parse JSON',
                        'confidence': 50
                    }
                
                return judgment
            else:
                if response.status_code == 401:
                    print(f"❌ AI API AUTH ERROR (401): {response.text}")
                    print("   Please check your key or account status at OpenRouter.ai")
                return self._fallback_judgment(context)
                
        except Exception as e:
            print(f"Vision analysis failed: {e}")
            return self._fallback_judgment(context)
    
    def _fallback_judgment(self, context):
        """Jugement de secours sans vision"""
        
        quality = 50
        
        # Simple rules
        if context['regime'] and context['impulse']:
            quality += 20
        
        if context['recent_win_rate'] > 30:
            quality += 10
        
        if context['consecutive_losses'] >= 5:
            quality -= 20
        
        return {
            'should_take': quality >= 60,
            'quality_score': quality,
            'visual_assessment': 'Fallback - no vision analysis',
            'reason': f'Rule-based score: {quality}/100',
            'confidence': 50
        }


# =============================================================================
# TEST
# =============================================================================

def test_vision_judge():
    """Test du Vision Entry Judge"""
    
    print("="*80)
    print("👁️ VISION ENTRY JUDGE - TEST")
    print("="*80)
    
    # Load real data
    from backtest_engine import load_and_resample_data, calculate_indicators
    
    print("\nLoading data...")
    df = load_and_resample_data('data/QT_USTEC_M15_20260105.csv', 'M15')
    
    # Calculate indicators
    params = {
        'regime_threshold': 1.1,
        'donchian': 15,
        'impulse_lookback': 10,
        'impulse_mult': 1.25,
        'stop_atr': 1.5,
        'reward_ratio': 3.0
    }
    
    df = calculate_indicators(df, params)
    
    # Take last 100 bars
    df_test = df.tail(100)
    
    # Simulate LONG signal
    signal_type = 'LONG'
    
    # Fake recent trades
    recent_trades = [
        {'result': 'SL'},
        {'result': 'SL'},
        {'result': 'TP'},
        {'result': 'SL'},
        {'result': 'SL'},
    ]
    
    # Initialize judge
    api_key = os.getenv('OPENROUTER_API_KEY')
    if not api_key:
        print("\n⚠️ No API key - using fallback")
        api_key = "dummy"
    
    judge = VisionEntryJudge(api_key=api_key)
    
    # Judge
    print(f"\n🤖 Analyzing {signal_type} signal with VISION...")
    judgment = judge.judge_entry_with_vision(df_test, signal_type, recent_trades)
    
    # Display
    print("\n" + "="*80)
    print("VISION JUDGMENT")
    print("="*80)
    print(f"Should Take: {judgment['should_take']}")
    print(f"Quality Score: {judgment['quality_score']}/100")
    print(f"Confidence: {judgment['confidence']}%")
    print(f"\nVisual Assessment:")
    print(f"  {judgment['visual_assessment']}")
    print(f"\nReason:")
    print(f"  {judgment['reason']}")
    print("="*80)
    
    if judgment['should_take']:
        print("\n✅ TAKE THIS TRADE")
    else:
        print("\n❌ SKIP THIS TRADE")
    
    print(f"\n📊 Chart saved: entry_setup.png")


if __name__ == "__main__":
    test_vision_judge()
