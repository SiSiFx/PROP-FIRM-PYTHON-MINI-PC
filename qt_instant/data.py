from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd


def _parse_time_series(s: pd.Series) -> pd.Series:
    # Supports ISO timestamps and unix epoch (s/ms/us/ns). Heuristic based on magnitude.
    numeric = pd.to_numeric(s, errors="coerce")
    frac_numeric = float(numeric.notna().mean()) if len(numeric) else 0.0
    if frac_numeric >= 0.9:
        med = float(numeric.dropna().median()) if numeric.notna().any() else 0.0
        if med >= 1e17:
            unit = "ns"
        elif med >= 1e14:
            unit = "us"
        elif med >= 1e11:
            unit = "ms"
        else:
            unit = "s"
        return pd.to_datetime(numeric, unit=unit, utc=True, errors="coerce")
    return pd.to_datetime(s, utc=True, errors="coerce")


@dataclass(frozen=True)
class OHLCV:
    df: pd.DataFrame
    symbol: str
    timeframe: str


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    cols = {c.lower().strip(): c for c in df.columns}
    required = ["open", "high", "low", "close"]
    for r in required:
        if r not in cols:
            raise ValueError(f"CSV missing required column: {r}")

    time_col = None
    for candidate in ("time", "timestamp", "date", "datetime"):
        if candidate in cols:
            time_col = cols[candidate]
            break
    if time_col is None:
        raise ValueError("CSV missing time column (expected one of: time/timestamp/date/datetime)")

    out = df.rename(
        columns={
            cols["open"]: "open",
            cols["high"]: "high",
            cols["low"]: "low",
            cols["close"]: "close",
            time_col: "time",
        }
    ).copy()

    if "volume" in cols:
        out = out.rename(columns={cols["volume"]: "volume"})
    else:
        out["volume"] = 0.0

    out["time"] = _parse_time_series(out["time"])
    out = out.dropna(subset=["time"]).sort_values("time")
    out = out.set_index("time")
    out = out[["open", "high", "low", "close", "volume"]].astype(float)
    return out


def load_ohlcv_csv(csv_path: str | Path, symbol: str, timeframe: str) -> OHLCV:
    p = Path(csv_path)
    if not p.exists():
        raise FileNotFoundError(str(p))
    df = pd.read_csv(p)
    df = _normalize_columns(df)
    return OHLCV(df=df, symbol=symbol, timeframe=timeframe)


def infer_csv_path(data_dir: str | Path, symbol: str, timeframe: str) -> Path:
    d = Path(data_dir)
    if not d.exists():
        raise FileNotFoundError(str(d))

    symbol_l = symbol.lower()
    tf_l = timeframe.lower()

    candidates: list[Path] = []
    for p in d.glob("*.csv"):
        name = p.name.lower()
        if symbol_l in name and tf_l in name:
            candidates.append(p)
    if not candidates:
        for p in d.glob("*.csv"):
            if symbol_l in p.name.lower():
                candidates.append(p)

    if not candidates:
        raise FileNotFoundError(f"No CSV found in {d} for symbol={symbol} timeframe={timeframe}")

    candidates.sort(key=lambda x: len(x.name))
    return candidates[0]


def slice_time(df: pd.DataFrame, start: str | None, end: str | None) -> pd.DataFrame:
    out = df
    if start:
        out = out[out.index >= pd.to_datetime(start, utc=True)]
    if end:
        out = out[out.index <= pd.to_datetime(end, utc=True)]
    return out
