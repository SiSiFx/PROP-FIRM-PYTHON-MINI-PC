from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class QTInstantRules:
    profit_target_pct: float = 0.05
    consistency_max_share: float = 0.25
    daily_loss_max_pct: float = 0.03  # FIXED 3% Daily Drawdown
    total_loss_max_pct: float = 0.06  # Trailing 6%
    min_trading_days: int = 5
    max_risk_per_trade_pct: float = 0.02 # Max Risk Rule


@dataclass(frozen=True)
class EngineConfig:
    initial_balance: float = 10_000.0
    rules: QTInstantRules = QTInstantRules()
    max_open_positions: int = 1
    daily_profit_cap_pct: float | None = None
    drawdown_mode: str = "equity" # 'equity' or 'balance'


@dataclass(frozen=True)
class SymbolCosts:
    spread: float = 0.0
    slippage: float = 0.0
    commission_per_side: float = 0.0


@dataclass(frozen=True)
class ShotMomentumParams:
    atr_fast: int = 14
    atr_slow: int = 100
    regime_ratio_on: float = 1.30
    donchian_lookback: int = 20
    impulse_lookback: int = 20
    impulse_atr_mult: float = 1.5
    stop_atr_mult: float = 1.2
    rr_target: float = 2.75
    risk_per_trade_pct: float = 0.009
    max_trades_per_day: int = 1
    direction: str = "both"  # "long", "short", or "both"
    session_start_hour: int | None = None  # GMT hour to start trading (0-23), None = any time
    session_end_hour: int | None = None    # GMT hour to end trading (0-23), None = any time
    max_lots: float | None = None          # Optional max lot cap (e.g. for Instant Funding)


@dataclass(frozen=True)
class RangeMeanReversionParams:
    atr_fast: int = 14
    atr_slow: int = 100
    regime_ratio_on: float = 1.10
    ma_slow: int = 50
    ma_tp: int = 20
    z_entry: float = 2.0
    stop_atr_mult: float = 3.0
    rr_cap: float = 1.25
    risk_per_trade_pct: float = 0.004
    max_trades_per_day: int = 3
    direction: str = "both"  # "long", "short", or "both"
