from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _find_runs(root: Path) -> list[Path]:
    runs: list[Path] = []
    if not root.exists():
        return runs
    for p in root.rglob("metrics.json"):
        runs.append(p.parent)
    runs.sort()
    return runs


def _safe_read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


st.set_page_config(page_title="QT Instant Dashboard", layout="wide")

st.title("QT Instant — Dashboard")
project_root = Path(__file__).resolve().parent

tab_runs, tab_scans, tab_opts, tab_sim = st.tabs(["Runs", "Scans", "Optimize", "Simulations"])

with tab_runs:
    st.subheader("Run viewer")
    runs = _find_runs(project_root)
    if not runs:
        st.info("No runs found yet. Run: python -m qt_instant run ...")
    else:
        selected = st.selectbox(
            "Select run folder",
            options=runs,
            format_func=lambda p: str(p.relative_to(project_root)),
        )

        metrics_path = Path(selected) / "metrics.json"
        trades_path = Path(selected) / "trades.csv"
        equity_path = Path(selected) / "equity.csv"
        report_path = Path(selected) / "report.md"

        metrics = _load_json(metrics_path)
        trades = _safe_read_csv(trades_path)
        equity = _safe_read_csv(equity_path)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("payout_eligible", str(metrics.get("payout_eligible")))
        c2.metric("profit_pct_at_check", f"{float(metrics.get('profit_pct_at_check', 0.0))*100:.2f}%")
        c3.metric("days_to_hit_5pct", str(metrics.get("days_to_hit_5pct")))
        c4.metric("max_total_dd", f"{float(metrics.get('max_total_drawdown_pct', 0.0))*100:.2f}%")

        st.json(metrics, expanded=False)

        if not equity.empty:
            eq = equity.copy()
            eq["time"] = pd.to_datetime(eq["time"], utc=True, errors="coerce")
            eq = eq.dropna(subset=["time"]).sort_values("time")
            eq = eq.set_index("time")
            st.line_chart(eq["equity"], height=260)

        st.markdown("### Trades")
        st.dataframe(trades, use_container_width=True, height=260)

        if report_path.exists():
            st.markdown("### Report")
            st.markdown(report_path.read_text(encoding="utf-8"))

with tab_scans:
    st.subheader("Scan results")
    scan_files = sorted(project_root.rglob("out_scan*/scan_*.csv"))
    if not scan_files:
        st.info("No scan outputs found. Run: python -m qt_instant scan-oanda ...")
    else:
        scan = st.selectbox(
            "Select scan CSV",
            options=scan_files,
            format_func=lambda p: str(p.relative_to(project_root)),
        )
        df = pd.read_csv(scan)
        st.dataframe(df, use_container_width=True, height=520)

        if "payout_eligible" in df.columns:
            st.write("Eligible count:", int(df["payout_eligible"].sum()))

with tab_opts:
    st.subheader("Optimization outputs")
    opt_files = sorted(project_root.rglob("out_opt*/opt_*.csv"))
    if not opt_files:
        st.info("No optimize outputs found. Run: python -m qt_instant optimize ...")
    else:
        opt = st.selectbox(
            "Select optimization CSV",
            options=opt_files,
            format_func=lambda p: str(p.relative_to(project_root)),
        )
        df = pd.read_csv(opt)
        df = df.sort_values("score", ascending=False) if "score" in df.columns else df
        st.dataframe(df.head(200), use_container_width=True, height=520)

with tab_sim:
    st.subheader("Rolling-window simulations")
    sim_files = sorted(project_root.rglob("out_sim*/sim_*.csv"))
    if not sim_files:
        st.info("No simulation outputs found. Run: python -m qt_instant simulate-duo ...")
    else:
        sim = st.selectbox(
            "Select simulation CSV",
            options=sim_files,
            format_func=lambda p: str(p.relative_to(project_root)),
        )
        df = pd.read_csv(sim)
        st.dataframe(df, use_container_width=True, height=520)

        if "either_ok" in df.columns:
            st.write("P(either_ok):", float(df["either_ok"].mean()))
