from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ..config import RangeMeanReversionParams
from ..indicators import atr, sma


@dataclass(frozen=True)
class RangeFeatures:
    signal_long: pd.Series
    signal_short: pd.Series
    stop_dist: pd.Series
    tp_ref: pd.Series
    regime_active: pd.Series


class RangeMeanReversion:
    name = "range"

    def __init__(self, params: RangeMeanReversionParams):
        self.params = params

    @property
    def max_trades_per_day(self) -> int:
        return self.params.max_trades_per_day

    @property
    def risk_per_trade_pct(self) -> float:
        return self.params.risk_per_trade_pct

    def prepare(self, df: pd.DataFrame) -> RangeFeatures:
        a_fast = atr(df["high"], df["low"], df["close"], self.params.atr_fast)
        a_slow = atr(df["high"], df["low"], df["close"], self.params.atr_slow)
        ratio = a_fast / a_slow
        regime = ratio < self.params.regime_ratio_on

        ma_slow = sma(df["close"], self.params.ma_slow)
        tp_ref = sma(df["close"], self.params.ma_tp)

        z = (df["close"] - ma_slow) / a_fast

        signal_short = (z > self.params.z_entry) & regime
        signal_long = (z < -self.params.z_entry) & regime

        # Apply directional filter
        if self.params.direction == "long":
            signal_short = pd.Series(False, index=signal_short.index)
        elif self.params.direction == "short":
            signal_long = pd.Series(False, index=signal_long.index)

        stop_dist = self.params.stop_atr_mult * a_fast

        return RangeFeatures(
            signal_long=signal_long.fillna(False),
            signal_short=signal_short.fillna(False),
            stop_dist=stop_dist,
            tp_ref=tp_ref,
            regime_active=regime.fillna(False),
        )
