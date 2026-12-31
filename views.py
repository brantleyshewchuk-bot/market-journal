import shutil
from datetime import date
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
import data
import charts
import journal

UP, DOWN = "#22c55e", "#ef4444"
PERIODS = ["1 day", "1 week", "1 month"]


def backup():
    """One dated copy of the journal per day, keeping the newest 30."""
    db = Path(journal.DB)
    folder = db.with_name("backups")
    copy = folder / f"journal-{date.today()}.db"
    if db.exists() and not copy.exists():
        folder.mkdir(exist_ok=True)
        shutil.copy(db, copy)
        for old in sorted(folder.glob("journal-*.db"))[:-30]:
            old.unlink()


def ranking(df, key):
    if df.empty:
        st.info("No data for this date.")
        return
    _, menu = st.columns([9, 1])
    with menu.popover("⋮"):
        period = st.radio("Rank by", PERIODS, key=key)
    df = df.dropna(subset=[period]).sort_values(period, ascending=False)
    if df.empty:
        return
    fig = px.bar(df, x=period, y="Name", orientation="h", text=period)
    fig.update_traces(marker_color=[UP if v >= 0 else DOWN for v in df[period]],
                      texttemplate="%{text:+.2f}%", textposition="outside", cliponaxis=False)
    fig.update_layout(height=max(300, 34 * len(df)), margin=dict(l=0, r=50, t=10, b=0),
                      yaxis=dict(autorange="reversed", title=None), xaxis_title="% change")
    charts.lock(fig, f"bar{key}")
    top, low = df.iloc[0], df.iloc[-1]
    st.info(f"**Over {period}:** {(df[period] > 0).sum()} of {len(df)} rose. "
            f"{top['Name']} did best ({top[period]:+.2f}%) and {low['Name']} worst "
            f"({low[period]:+.2f}%), a gap of {top[period] - low[period]:.2f} points. "
            "A wide gap means money is favoring some areas over others.")
    color = lambda v: "" if pd.isna(v) else f"color: {UP if v >= 0 else DOWN}; font-weight: 600"
    st.dataframe(df.style.map(color, subset=PERIODS).format("{:+.2f}%", subset=PERIODS, na_rep="-"),
                 hide_index=True)


SECTORS = {"XLK": "Technology", "XLF": "Financials", "XLE": "Energy", "XLV": "Health care",
           "XLY": "Discretionary", "XLP": "Staples", "XLI": "Industrials", "XLB": "Materials",
           "XLU": "Utilities", "XLRE": "Real estate", "XLC": "Communications"}


def markets(df, names, day, token):
    ranking(df, "r1")
    closes = {}
    for ticker, name in {**names, **SECTORS}.items():
        try:
            closes[name] = data.prices(ticker, day, token)["adjusted_close"]
        except (RuntimeError, KeyError):
            continue
    prices = pd.DataFrame(closes).dropna().tail(63)
    if len(prices) < 3:
        return
    main = prices[[n for n in names.values() if n in prices]]
    st.subheader("Which market is leading? (3 months, all start at 100)")
    rebased = main / main.iloc[0] * 100
    charts.lock(px.line(rebased, labels={"value": "", "variable": "", "index": ""}), "compare")
    end = rebased.iloc[-1]
    st.info(f"**What this shows:** {end.idxmax()} is ahead at {end.max():.1f} and "
            f"{end.idxmin()} is behind at {end.min():.1f}. Above 100 means up over the period.")

    st.subheader("What moves together? (markets and sectors)")
    corr = prices.pct_change().dropna().corr()
    left, right = st.columns([3, 1])
    with left:
        fig = px.imshow(corr, text_auto=".1f", zmin=-1, zmax=1,
                        color_continuous_scale="RdBu_r", aspect="auto")
        fig.update_layout(height=620, margin=dict(l=0, r=0, t=10, b=0))
        charts.lock(fig, "corr")
    pairs = [(corr.iloc[i, j], corr.index[i], corr.index[j])
             for i in range(len(corr)) for j in range(i) if pd.notna(corr.iloc[i, j])]
    pairs.sort(reverse=True)
    for title, part in (("Move most together", pairs[:5]), ("Move least together", pairs[::-1][:5])):
        right.markdown(f"**{title}**")
        for value, x, y in part:
            right.markdown(f"{x} / {y}: **{value:+.2f}**")
    st.info("**How to read it:** near +1, two things usually rise and fall on the same days. "
            "Near 0 there is little link, and below 0 they tend to move in opposite directions, "
            "which can help spread risk. This does not show that one causes the other.")


def stats(df):
    close, last = df["close"], df["close"].iloc[-1]
    year = df[df.index > df.index[-1] - pd.Timedelta(days=365)]
    cards = [("Close", f"${last:,.2f}", f"{last / close.iloc[-2] - 1:+.2%}" if len(df) > 1 else None),
             ("52-week high", f"${year['high'].max():,.2f}", f"{last / year['high'].max() - 1:+.1%}"),
             ("52-week low", f"${year['low'].min():,.2f}", f"{last / year['low'].min() - 1:+.1%}")]
    for n in (50, 200):
        if len(close) >= n:
            avg = close.tail(n).mean()
            cards.append((f"{n}-day average", f"${avg:,.2f}", f"{last / avg - 1:+.1%}"))
    usual = df["volume"].iloc[-21:-1].mean()
    if usual > 0:
        cards.append(("Volume vs. usual", f"{df['volume'].iloc[-1] / usual:.1f}x", None))
    for row in (cards[:3], cards[3:]):
        for col, (label, value, delta) in zip(st.columns(3), row):
            col.metric(label, value, delta)
