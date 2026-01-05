from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

from urllib.error import HTTPError

import pandas as pd

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None


class OandaError(RuntimeError):
    pass


def list_accounts() -> list[dict[str, Any]]:
    if load_dotenv is not None:
        load_dotenv()

    api_key = os.getenv("OANDA_API_KEY")
    if not api_key:
        raise OandaError("Missing env var OANDA_API_KEY")

    account_type = os.getenv("OANDA_ACCOUNT_TYPE", "practice")
    base = _get_oanda_base_url(account_type)
    payload = _request_json(f"{base}/v3/accounts", api_key)
    accounts = payload.get("accounts")
    if not isinstance(accounts, list):
        raise OandaError("Unexpected response from /v3/accounts")
    return accounts


def list_account_instruments(account_id: str) -> list[dict[str, Any]]:
    if load_dotenv is not None:
        load_dotenv()

    api_key = os.getenv("OANDA_API_KEY")
    if not api_key:
        raise OandaError("Missing env var OANDA_API_KEY")

    account_type = os.getenv("OANDA_ACCOUNT_TYPE", "practice")
    base = _get_oanda_base_url(account_type)

    url = f"{base}/v3/accounts/{urllib.parse.quote(str(account_id))}/instruments"
    payload = _request_json(url, api_key)
    instruments = payload.get("instruments")
    if not isinstance(instruments, list):
        raise OandaError("Unexpected response from /v3/accounts/{id}/instruments")
    return instruments


def _get_oanda_base_url(account_type: str) -> str:
    t = (account_type or "practice").strip().lower()
    if t == "practice":
        return "https://api-fxpractice.oanda.com"
    if t == "live":
        return "https://api-fxtrade.oanda.com"
    raise ValueError("OANDA_ACCOUNT_TYPE must be 'practice' or 'live'")


def _rfc3339(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc)
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse_time(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def _granularity_step(granularity: str) -> timedelta:
    g = granularity.upper().strip()
    if g.startswith("M") and g[1:].isdigit():
        return timedelta(minutes=int(g[1:]))
    if g.startswith("H") and g[1:].isdigit():
        return timedelta(hours=int(g[1:]))
    if g == "D":
        return timedelta(days=1)
    raise ValueError(f"Unsupported granularity for stepping: {granularity}")


def _request_json(url: str, api_key: str) -> dict[str, Any]:
    req = urllib.request.Request(url)
    req.add_header("Authorization", f"Bearer {api_key}")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw)
    except HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8")
        except Exception:
            body = ""
        msg = f"HTTP {e.code} {e.reason}"
        if body:
            msg = msg + f": {body}"
        raise OandaError(msg) from e
    except Exception as e:
        raise OandaError(str(e)) from e


def fetch_candles_to_dataframe(
    *,
    instrument: str,
    granularity: str,
    start: datetime,
    end: datetime,
    price: str = "M",
    include_incomplete_last: bool = False,
) -> pd.DataFrame:
    if load_dotenv is not None:
        load_dotenv()

    api_key = os.getenv("OANDA_API_KEY")
    if not api_key:
        raise OandaError("Missing env var OANDA_API_KEY")

    account_type = os.getenv("OANDA_ACCOUNT_TYPE", "practice")
    base = _get_oanda_base_url(account_type)

    step = _granularity_step(granularity)
    cur = start.astimezone(timezone.utc)
    end = end.astimezone(timezone.utc)

    rows: list[dict[str, Any]] = []
    last_time: datetime | None = None

    while cur < end:
        params = {
            "granularity": granularity,
            "from": _rfc3339(cur),
            "price": price,
            "count": "5000",
            "includeFirst": "true",
        }
        url = f"{base}/v3/instruments/{urllib.parse.quote(instrument)}/candles?{urllib.parse.urlencode(params)}"
        payload = _request_json(url, api_key)

        candles = payload.get("candles")
        if not candles:
            break

        for c in candles:
            complete = bool(c.get("complete", False))
            if not complete and not include_incomplete_last:
                continue

            t = _parse_time(str(c["time"]))
            if t > end:
                continue
            p = c.get("mid") or c.get("bid") or c.get("ask")
            if not p:
                continue

            rows.append(
                {
                    "timestamp": t,
                    "open": float(p["o"]),
                    "high": float(p["h"]),
                    "low": float(p["l"]),
                    "close": float(p["c"]),
                    "volume": float(c.get("volume", 0.0)),
                }
            )

        newest = _parse_time(str(candles[-1]["time"]))
        if last_time is not None and newest <= last_time:
            break
        last_time = newest
        cur = newest + step

        if newest >= end:
            break

    if not rows:
        return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])

    df = pd.DataFrame(rows)
    df = df.drop_duplicates(subset=["timestamp"], keep="last").sort_values("timestamp")
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df["timestamp"] = df["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    return df
