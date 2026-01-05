from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ..config import ShotMomentumParams
from ..indicators import atr, rolling_max, rolling_min


@dataclass(frozen=True)
class ShotFeatures:
    signal_long: pd.Series
    signal_short: pd.Series
    stop_dist: pd.Series
    regime_active: pd.Series


class ShotMomentum:
    name = "shot"

    def __init__(self, params: ShotMomentumParams):
        self.params = params

    @property
    def max_trades_per_day(self) -> int:
        return self.params.max_trades_per_day

    @property
    def risk_per_trade_pct(self) -> float:
        return self.params.risk_per_trade_pct

    def prepare(self, df: pd.DataFrame) -> ShotFeatures:
        a_fast = atr(df["high"], df["low"], df["close"], self.params.atr_fast)
        a_slow = atr(df["high"], df["low"], df["close"], self.params.atr_slow)
        ratio = a_fast / a_slow
        regime = ratio > self.params.regime_ratio_on

        atr_avg = a_fast.rolling(self.params.impulse_lookback, min_periods=self.params.impulse_lookback).mean()
        candle_range = (df["high"] - df["low"]).abs()
        impulse = candle_range > (self.params.impulse_atr_mult * atr_avg)

        hh = rolling_max(df["high"].shift(1), self.params.donchian_lookback)
        ll = rolling_min(df["low"].shift(1), self.params.donchian_lookback)

        signal_long = (df["close"] > hh) & regime & impulse
        signal_short = (df["close"] < ll) & regime & impulse

        # Apply directional filter
        if self.params.direction == "long":
            signal_short = pd.Series(False, index=signal_short.index)
        elif self.params.direction == "short":
            signal_long = pd.Series(False, index=signal_long.index)

        # Apply session time filter (GMT hours)
        if self.params.session_start_hour is not None and self.params.session_end_hour is not None:
            hours = df.index.hour
            if self.params.session_start_hour <= self.params.session_end_hour:
                # Normal range: e.g., 8-12
                session_mask = (hours >= self.params.session_start_hour) & (hours < self.params.session_end_hour)
            else:
                # Wraps midnight: e.g., 22-2
                session_mask = (hours >= self.params.session_start_hour) | (hours < self.params.session_end_hour)
            
            signal_long = signal_long & session_mask
            signal_short = signal_short & session_mask

        stop_dist = self.params.stop_atr_mult * a_fast

        return ShotFeatures(
            signal_long=signal_long.fillna(False),
            signal_short=signal_short.fillna(False),
            stop_dist=stop_dist,
            regime_active=regime.fillna(False),
        )
