"""
LLM Vision Chart Analyst - Génère des charts et les analyse avec vision AI
"""
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
import pandas as pd
import numpy as np
from datetime import datetime
import base64
import io
import requests
import json
import os

class ChartGenerator:
    """Génère des charts professionnels pour analyse LLM"""
    
    def __init__(self):
        self.style = 'dark_background'  # Style professionnel
        
    def generate_trading_chart(self, df, trades=None, save_path='chart.png'):
        """
        Génère un chart complet avec:
        - Candlesticks
        - Donchian channels
        - ATR
        - Trades markers (wins/losses)
        - Support/Resistance zones
        """
        plt.style.use(self.style)
        
        # Create figure avec subplots
        fig = plt.figure(figsize=(16, 10))
        
        # Main chart (candlesticks + indicateurs)
        ax1 = plt.subplot2grid((4, 1), (0, 0), rowspan=3)
        
        # ATR subplot
        ax2 = plt.subplot2grid((4, 1), (3, 0), sharex=ax1)
        
        # Prépare données
        df['time_dt'] = pd.to_datetime(df['time'], unit='s')
        
        # === CANDLESTICKS ===
        self._plot_candlesticks(ax1, df)
        
        # === DONCHIAN CHANNELS ===
        if 'hh' in df.columns and 'll' in df.columns:
            ax1.plot(df['time_dt'], df['hh'], 'g--', alpha=0.5, label='Donchian High')
            ax1.plot(df['time_dt'], df['ll'], 'r--', alpha=0.5, label='Donchian Low')
        
        # === TRADES MARKERS ===
        if trades is not None:
            self._plot_trades(ax1, trades)
        
        # === ATR ===
        if 'atr' in df.columns:
            ax2.plot(df['time_dt'], df['atr'], 'cyan', label='ATR')
            ax2.fill_between(df['time_dt'], 0, df['atr'], alpha=0.3)
        
        # === STYLING ===
        ax1.set_title('NAS100 M15 - Trading Analysis', fontsize=16, fontweight='bold')
        ax1.set_ylabel('Price', fontsize=12)
        ax1.legend(loc='upper left')
        ax1.grid(True, alpha=0.3)
        
        ax2.set_xlabel('Time', fontsize=12)
        ax2.set_ylabel('ATR', fontsize=12)
        ax2.legend(loc='upper left')
        ax2.grid(True, alpha=0.3)
        
        # Format x-axis
        ax1.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d %H:%M'))
        plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45)
        
        plt.tight_layout()
        
        # Save
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        return save_path
    
    def _plot_candlesticks(self, ax, df):
        """Dessine les candlesticks"""
        
        for i in range(len(df)):
            row = df.iloc[i]
            
            # Détermine couleur (green = up, red = down)
            color = 'lime' if row['close'] >= row['open'] else 'red'
            
            # Body
            body_height = abs(row['close'] - row['open'])
            body_bottom = min(row['open'], row['close'])
            
            ax.add_patch(Rectangle(
                (mdates.date2num(row['time_dt']), body_bottom),
                0.0003,  # Width
                body_height,
                facecolor=color,
                edgecolor='white',
                alpha=0.8
            ))
            
            # Wicks
            ax.plot([row['time_dt'], row['time_dt']], 
                   [row['low'], row['high']], 
                   color=color, linewidth=0.5, alpha=0.6)
    
    def _plot_trades(self, ax, trades):
        """Marque les trades sur le chart"""
        
        for trade in trades:
            # Parse time
            if isinstance(trade['entry_time'], str):
                trade_time = pd.to_datetime(trade['entry_time'])
            else:
                trade_time = pd.to_datetime(trade['entry_time'], unit='s')
            
            # Marker selon résultat
            if trade['result'] == 'TP':
                marker = '^'  # Triangle up (win)
                color = 'lime'
                size = 200
            else:
                marker = 'v'  # Triangle down (loss)
                color = 'red'
                size = 150
            
            # Place marker (y position approximative)
            ax.scatter(trade_time, trade.get('entry_price', 0), 
                      marker=marker, color=color, s=size, 
                      alpha=0.7, edgecolors='white', linewidths=1.5,
                      zorder=10)


class VisionLLMAnalyst:
    """Analyse charts avec LLM Vision"""
    
    def __init__(self, api_key=None):
        self.api_key = api_key or os.getenv('OPENROUTER_API_KEY')
        if not self.api_key:
            raise ValueError("OpenRouter API key required")
        
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"
        # Utilise Gemini 2.0 Flash Experimental (GRATUIT + Vision + Plus récent)
        self.model = "google/gemini-2.0-flash-exp:free"
        
    def analyze_chart(self, chart_path, performance_data, context=None):
        """
        Analyse le chart avec vision AI
        
        chart_path: Chemin vers l'image du chart
        performance_data: Stats de performance
        context: Info additionnelle
        """
        
        # Convert image to base64
        with open(chart_path, 'rb') as f:
            image_bytes = f.read()
        image_base64 = base64.b64encode(image_bytes).decode('utf-8')
        
        # Build prompt
        prompt = self._build_vision_prompt(performance_data, context)
        
        try:
            response = requests.post(
                self.base_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/trading-bot",
                    "X-Title": "Chart Vision Analyst"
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
                    "temperature": 0.2,
                    "max_tokens": 1000
                },
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                content = result['choices'][0]['message']['content']
                
                # Try parse JSON
                try:
                    analysis = json.loads(content)
                except:
                    # If not JSON, structure response
                    analysis = {
                        'visual_analysis': content,
                        'recommendation': 'review',
                        'patterns_detected': [],
                        'confidence': 50
                    }
                
                return analysis
            else:
                raise Exception(f"API error: {response.status_code} - {response.text}")
                
        except Exception as e:
            print(f"Vision analysis failed: {e}")
            return None
    
    def _build_vision_prompt(self, performance_data, context):
        """Construit le prompt pour vision analysis"""
        
        ctx = context or {}
        
        prompt = f"""You are an expert technical analyst. Analyze this NAS100 M15 trading chart.

CURRENT PERFORMANCE:
- Total Trades: {performance_data.get('total_trades', 'N/A')}
- Win Rate: {performance_data.get('win_rate', 0):.1f}%
- P&L: ${performance_data.get('total_pnl', 0):+.2f}
- Strategy: {ctx.get('strategy', 'Donchian Breakout')}

CHART ELEMENTS:
- Green/Red candlesticks
- Green dashed line = Donchian High (breakout level)
- Red dashed line = Donchian Low (breakdown level)
- Green triangles (^) = Winning trades
- Red triangles (v) = Losing trades
- Bottom panel = ATR (volatility measure)

ANALYSIS QUESTIONS:
1. What market regime do you see? (trending/ranging/choppy)
2. Are there clear support/resistance levels?
3. Do you see any chart patterns? (head&shoulders, triangles, etc.)
4. Is the Donchian strategy appropriate for this market structure?
5. Why are most trades losing? (too many false breakouts?)
6. What would you recommend?

Provide detailed visual analysis with:
- Market structure description
- Pattern identification
- Trend analysis
- Why strategy is failing/working
- Concrete recommendations

Respond in JSON:
{{
    "market_regime": "trending|ranging|choppy",
    "trend_direction": "up|down|sideways",
    "patterns_detected": ["pattern1", "pattern2"],
    "support_levels": [price1, price2],
    "resistance_levels": [price1, price2],
    "visual_diagnosis": "why trades failing - be specific about chart",
    "recommendation": "continue|pause|stop|switch_strategy",
    "suggested_changes": "specific actionable changes",
    "confidence": 0-100
}}"""
        
        return prompt


def full_chart_analysis(df, trades, api_key=None):
    """
    Fonction complète: génère chart + analyse vision
    """
    print("="*70)
    print("FULL VISION CHART ANALYSIS")
    print("="*70)
    
    # 1. Génère le chart
    print("\n1. Generating chart...")
    generator = ChartGenerator()
    chart_path = generator.generate_trading_chart(df, trades, 'trading_chart.png')
    print(f"   ✅ Chart saved: {chart_path}")
    
    # 2. Prépare données de performance
    performance_data = {
        'total_trades': len(trades),
        'wins': len([t for t in trades if t['result'] == 'TP']),
        'losses': len([t for t in trades if t['result'] == 'SL']),
        'win_rate': len([t for t in trades if t['result'] == 'TP']) / len(trades) * 100 if trades else 0,
        'total_pnl': sum(t['pnl'] for t in trades)
    }
    
    # 3. Analyse avec Vision LLM
    print("\n2. Analyzing chart with Vision AI...")
    analyst = VisionLLMAnalyst(api_key=api_key)
    analysis = analyst.analyze_chart(chart_path, performance_data)
    
    if analysis:
        print("\n" + "="*70)
        print("VISION AI ANALYSIS")
        print("="*70)
        print(json.dumps(analysis, indent=2))
    else:
        print("\n❌ Vision analysis failed")
    
    return chart_path, analysis


# =============================================================================
# EXEMPLE D'UTILISATION
# =============================================================================

def test_vision_analysis():
    """Test complet du système"""
    
    # Load recent data
    from backtest_engine import load_and_resample_data
    
    print("Loading data...")
    df = load_and_resample_data('data/QT_USTEC_M15_20260105.csv', 'M15')
    
    # Get last 200 candles
    df = df.tail(200).copy()
    
    # Fake trades pour démonstration
    trades = [
        {'entry_time': df.iloc[50]['time'], 'result': 'SL', 'pnl': -28, 'type': 'LONG', 'entry_price': df.iloc[50]['close']},
        {'entry_time': df.iloc[70]['time'], 'result': 'TP', 'pnl': 145, 'type': 'SHORT', 'entry_price': df.iloc[70]['close']},
        {'entry_time': df.iloc[90]['time'], 'result': 'SL', 'pnl': -30, 'type': 'SHORT', 'entry_price': df.iloc[90]['close']},
        {'entry_time': df.iloc[120]['time'], 'result': 'SL', 'pnl': -45, 'type': 'LONG', 'entry_price': df.iloc[120]['close']},
        {'entry_time': df.iloc[150]['time'], 'result': 'SL', 'pnl': -37, 'type': 'LONG', 'entry_price': df.iloc[150]['close']},
        {'entry_time': df.iloc[180]['time'], 'result': 'SL', 'pnl': -42, 'type': 'SHORT', 'entry_price': df.iloc[180]['close']},
    ]
    
    # Get API key
    api_key = os.getenv('OPENROUTER_API_KEY')
    if not api_key:
        api_key = input("Enter OpenRouter API key (or ENTER to skip vision): ").strip()
    
    # Run full analysis
    if api_key:
        chart_path, analysis = full_chart_analysis(df, trades, api_key)
        
        print(f"\n📊 Chart generated: {chart_path}")
        print(f"🤖 Vision analysis complete!")
        
        if analysis:
            print(f"\n🎯 Recommendation: {analysis.get('recommendation', 'N/A')}")
            print(f"📈 Market Regime: {analysis.get('market_regime', 'N/A')}")
            print(f"💡 Visual Diagnosis: {analysis.get('visual_diagnosis', 'N/A')}")
    else:
        # Just generate chart without analysis
        generator = ChartGenerator()
        chart_path = generator.generate_trading_chart(df, trades, 'trading_chart.png')
        print(f"\n📊 Chart generated: {chart_path}")
        print("(Vision analysis skipped - no API key)")
        

if __name__ == "__main__":
    test_vision_analysis()
