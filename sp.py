"""S&P 500 movers, loaded once and shared by the whole app."""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import pandas as pd
import streamlit as st
import data

LIST = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
COLS = ["Ticker", "Name", "Company", "Sector", "As of", "1 day", "1 week", "1 month"]
PERIODS = ["1 day", "1 week", "1 month"]


def _one(member, day, token):
    ticker, company, sector = member
    try:
        rows = data._get(f"eod/{ticker.replace('.', '-')}.US", token,
                         **{"from": str(day - timedelta(days=45)), "to": str(day)})
        c = [r["adjusted_close"] for r in rows]
        change = lambda n: (c[-1] / c[-n - 1] - 1) * 100 if len(c) > n else None
        return [ticker, ticker, company, sector, rows[-1]["date"], change(1), change(5), change(21)]
    except (RuntimeError, IndexError, KeyError, TypeError, ZeroDivisionError):
        return None


@st.cache_data(ttl=3600, show_spinner="Loading the S&P 500 (first time takes a minute)...")
def _load(day, _token):
    path = Path(__file__).parent / "cache" / f"sp500-{day}.csv"
    if path.exists():
        df = pd.read_csv(path)
        final = str(df["As of"].max()) == str(day)
        if set(COLS) <= set(df.columns) and (final or time.time() - path.stat().st_mtime < 3600):
            return df
    members = pd.read_csv(LIST)[["Symbol", "Security", "GICS Sector"]].values.tolist()
    with ThreadPoolExecutor(8) as pool:
        rows = [r for r in pool.map(lambda m: _one(m, day, _token), members) if r]
    if len(rows) < 400:
        raise RuntimeError(f"Only {len(rows)} stocks loaded.")
    df = pd.DataFrame(rows, columns=COLS)
    path.parent.mkdir(exist_ok=True)
    df.to_csv(path, index=False)
    return df


def load(day, token):
    try:
        return _load(day, token)
    except Exception as e:
        st.warning(f"S&P 500 data is not available right now ({type(e).__name__}).")
        return pd.DataFrame(columns=COLS)


def show(df, key, sectors=False):
    if df.empty:
        st.info("No S&P 500 data for this date.")
        return
    period = st.radio("Rank by", PERIODS, horizontal=True, key=key)
    ranked = df.dropna(subset=[period]).sort_values(period, ascending=False)
    st.caption(f"{len(ranked)} stocks: {(ranked[period] > 0).sum()} up, "
               f"{(ranked[period] < 0).sum()} down. Latest close: {df['As of'].max()}. "
               "Uses today's member list.")
    fmt = {period: st.column_config.NumberColumn(format="%.2f%%")}
    for col, title, part in zip(st.columns(2), ("Top 15", "Bottom 15"),
                                (ranked.head(15), ranked.tail(15).iloc[::-1])):
        col.markdown(f"**{title}**")
        col.dataframe(part[["Ticker", "Company", period]], hide_index=True, column_config=fmt)
    if sectors:
        st.markdown("**Average move by sector**")
        st.bar_chart(ranked.groupby("Sector")[period].mean(), horizontal=True)
