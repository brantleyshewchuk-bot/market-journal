from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import pandas as pd
import requests
import streamlit as st
import plotly.express as px
import charts
import data
import views

LIST = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"

def one_day(row, day, token):
    ticker, name, sector = row
    try:
        rows = data._get(f"eod/{ticker.replace('.', '-')}.US", token,
                         **{"from": str(day - timedelta(days=10)), "to": str(day)})
        a, b = rows[-2], rows[-1]
        return {"Ticker": ticker, "Company": name, "Sector": sector, "As of": b["date"],
                "1 day": (b["adjusted_close"] / a["adjusted_close"] - 1) * 100}
    except (RuntimeError, IndexError, KeyError, TypeError, ZeroDivisionError):
        return None

def sp500(day, token):
    st.subheader("S&P 500 movers")
    path = Path(__file__).parent / "cache" / f"sp500-{day}.csv"
    if st.button("Load or update S&P 500 (about 500 requests)"):
        try:
            members = pd.read_csv(LIST)[["Symbol", "Security", "GICS Sector"]].values.tolist()
        except Exception:
            st.warning("Could not download the S&P 500 list. Try again later.")
            return
        with st.spinner("Loading prices..."), ThreadPoolExecutor(8) as pool:
            rows = [r for r in pool.map(lambda m: one_day(m, day, token), members) if r]
        if not rows:
            st.warning("No prices came back.")
            return
        path.parent.mkdir(exist_ok=True)
        pd.DataFrame(rows).to_csv(path, index=False)
        st.caption(f"Loaded {len(rows)} of {len(members)} members.")
    if not path.exists():
        st.info("Not loaded for this date yet.")
        return
    df = pd.read_csv(path).sort_values("1 day", ascending=False)
    st.caption(f"{(df['1 day'] > 0).sum()} up, {(df['1 day'] < 0).sum()} down. "
               f"Latest close in this data: {df['As of'].max()}. Uses today's member list.")
    fmt = {"1 day": st.column_config.NumberColumn(format="%.2f%%")}
    for col, title, part in zip(st.columns(2), ("Top 15", "Bottom 15"),
                                (df.head(15), df.tail(15).iloc[::-1])):
        col.markdown(f"**{title}**")
        col.dataframe(part[["Ticker", "Company", "1 day"]], hide_index=True, column_config=fmt)
    st.markdown("**Average move by sector**")
    avg = df.groupby("Sector")["1 day"].mean().sort_values()
    fig = px.bar(avg, orientation="h", labels={"value": "Average % move", "Sector": ""})
    fig.update_layout(showlegend=False)
    charts.lock(fig, "spsector")
    st.info(f"**What this shows:** {(df['1 day'] > 0).mean():.0%} of members rose. "
            f"{avg.index[-1]} had the best average and {avg.index[0]} the weakest. "
            "The more members rise together, the broader the move.")

def company(day, token):
    ticker = st.text_input("Look up a US ticker", "AAPL").strip().upper().replace(".", "-")
    if not ticker.replace("-", "").isalnum():
        return
    try:
        df = data.prices(ticker, day, token)
        if df.empty:
            st.info("No prices found.")
            return
        charts.show(df, "company")
        views.stats(df)
        for n in data.news(ticker, day, token):
            st.markdown(f"- [{n['title']}]({n['link']}) ({n['date'][:10]})")
    except RuntimeError as e:
        st.warning(str(e))
        return
    if st.button("Company fundamentals"):
        try:
            info = data._get(f"fundamentals/{ticker}.US", token, filter="Highlights")
            st.json(info)
        except RuntimeError as e:
            st.warning(f"{e} Your plan may not include fundamentals.")

def week(day, markets, token):
    monday = day - timedelta(days=day.weekday())
    st.markdown("**This week so far**")
    for col, (ticker, name) in zip(st.columns(len(markets)), markets.items()):
        try:
            close = data.prices(ticker, day, token)["adjusted_close"]
            before = close[close.index < pd.Timestamp(monday)]
            col.metric(name, f"{close.iloc[-1] / before.iloc[-1] - 1:+.2%}")
        except (RuntimeError, KeyError, IndexError):
            col.metric(name, "-")

def reaction(day, markets, token):
    st.markdown("**How markets moved on a release date**")
    when = st.date_input("Date to check", day, max_value=day, key="react")
    for col, (ticker, name) in zip(st.columns(len(markets)), markets.items()):
        try:
            close = data.prices(ticker, when, token)["adjusted_close"]
            if close.index[-1].date() != when:
                col.metric(name, "Closed")
            else:
                col.metric(name, f"{close.iloc[-1] / close.iloc[-2] - 1:+.2%}")
        except (RuntimeError, KeyError, IndexError):
            col.metric(name, "-")
