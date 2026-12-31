from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3
import pandas as pd
import streamlit as st
import data
import journal

def moves(names, day, token):
    out = {}
    for ticker, name in names.items():
        try:
            df = data.prices(ticker, day, token)
            c = df["adjusted_close"]
            out[name] = (c.iloc[-1] / c.iloc[-2] - 1) * 100
        except (RuntimeError, KeyError, IndexError):
            continue
    return pd.Series(out, dtype=float).sort_values(ascending=False)

def glance(day, markets, sectors, token):
    with st.container(border=True):
        st.subheader("Today at a glance")
        for label, s in (("Markets", moves(markets, day, token)),
                         ("Sectors", moves(sectors, day, token))):
            if len(s):
                st.markdown(f"**{label}:** {s.index[0]} led ({s.iloc[0]:+.2f}%) and "
                            f"{s.index[-1]} lagged ({s.iloc[-1]:+.2f}%).")
        path = Path(__file__).parent / "cache" / f"sp500-{day}.csv"
        if path.exists():
            m = pd.read_csv(path)["1 day"]
            st.markdown(f"**S&P 500 breadth:** {(m > 0).sum()} up, {(m < 0).sum()} down.")
        else:
            st.markdown("**S&P 500 breadth:** load it on the S&P 500 tab.")
        with closing(sqlite3.connect(journal.DB)) as con:
            try:
                rows = con.execute("SELECT event, actual, expected FROM events WHERE day=?",
                                   (str(day),)).fetchall()
            except sqlite3.OperationalError:
                rows = []
        for event, actual, expected in rows:
            st.markdown(f"**Release:** {event}, actual {actual or '?'} vs. expected {expected or '?'}")

def scorecard(markets, token):
    st.subheader("Forecast scorecard")
    st.caption("Make your call BEFORE the release. It is scored on that day's close "
               "against the previous close.")
    with closing(sqlite3.connect(journal.DB)) as con:
        con.execute("CREATE TABLE IF NOT EXISTS calls (day TEXT, event TEXT, market TEXT, "
                    "direction TEXT, reason TEXT, made TEXT)")
        with st.form("call", clear_on_submit=True):
            event = st.text_input("Event", placeholder="CPI report")
            when = st.date_input("Release date", date.today(), min_value=date.today())
            market = st.selectbox("Market", list(markets), format_func=markets.get)
            direction = st.radio("I expect it to", ["Rise", "Fall"], horizontal=True)
            reason = st.text_area("Why?")
            if st.form_submit_button("Lock in forecast"):
                with con:
                    con.execute("INSERT INTO calls VALUES (?,?,?,?,?,?)",
                                (str(when), event, market, direction, reason, str(date.today())))
                st.success("Forecast saved.")
        calls = pd.read_sql("SELECT * FROM calls ORDER BY day DESC", con)
    results = []
    for _, c in calls.iterrows():
        result = "Waiting"
        when = date.fromisoformat(c["day"])
        if when <= date.today():
            try:
                close = data.prices(c["market"], when, token)["adjusted_close"]
                if close.index[-1].date() == when:
                    result = "Right" if (close.iloc[-1] > close.iloc[-2]) == (c["direction"] == "Rise") else "Wrong"
                elif when < date.today():
                    result = "No trading"
            except (RuntimeError, KeyError, IndexError):
                pass
        results.append(result)
    calls["result"] = results
    done = calls[calls["result"].isin(["Right", "Wrong"])]
    a, b = st.columns(2)
    a.metric("Scored forecasts", len(done))
    b.metric("Hit rate", f"{(done['result'] == 'Right').mean():.0%}" if len(done) else "-")
    st.info("A coin flip gets about 50%, and a small number of calls says very little. "
            "Read your reasons for the wrong ones to see what you missed.")
    st.dataframe(calls, hide_index=True)
    st.download_button("Download forecasts", calls.to_csv(index=False), "forecasts.csv", "text/csv")
