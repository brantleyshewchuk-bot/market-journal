from datetime import date, timedelta
from html import escape
import pandas as pd
import streamlit as st
import charts
import data
import journal
import views
import extras
import daily
import events
views.backup()
import recap

MARKETS = {"SPY": "S&P 500", "QQQ": "Nasdaq-100", "USO": "Crude oil",
           "GLD": "Gold", "IEF": "Treasuries"}
SECTORS = {"XLK": "Technology", "XLF": "Financials", "XLE": "Energy", "XLV": "Health care",
           "XLY": "Cons. discretionary", "XLP": "Cons. staples", "XLI": "Industrials",
           "XLB": "Materials", "XLU": "Utilities", "XLRE": "Real estate",
           "XLC": "Communications"}
STOCKS = "AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, AVGO, AMD, NFLX, JPM, BAC, GS, V, MA, XOM, CVX, UNH, LLY, JNJ, WMT, COST, HD, PG, KO, MCD, DIS, BA, CAT, CRM"
PERIODS = {"1 day": 1, "1 week": 5, "1 month": 21}
LEVELS = ["Unsure", "Plausible", "Clear"]

st.set_page_config(page_title="Shewchuk Overview", layout="wide",
                   initial_sidebar_state="collapsed")
st.markdown("""<style>
.block-container{padding-top:2.5rem;max-width:1400px}
.hero{background:linear-gradient(120deg,#0b1f3a,#14532d);padding:20px 28px;border-radius:14px;color:#fff}
.hero b{font-size:2.3rem;letter-spacing:.5px}.hero span{display:block;opacity:.8}
.tape{overflow:hidden;white-space:nowrap;background:#111c2e;border-radius:10px;padding:10px 0;margin:10px 0;color:#fff}
.tape div{display:inline-block;animation:roll 40s linear infinite}
.tape:hover div{animation-play-state:paused}
.tape i{font-style:normal;margin:0 26px;font-weight:600}
@keyframes roll{to{transform:translateX(-50%)}}
[data-testid="stMetric"]{border:1px solid #26354d;border-radius:12px;padding:12px 16px}
</style>""", unsafe_allow_html=True)
token = st.secrets["EODHD_API_TOKEN"]
import hmac
if not st.session_state.get("ok"):
    st.title("Shewchuk Overview")
    pw = st.text_input("Password", type="password")
    if hmac.compare_digest(pw.encode(), st.secrets["APP_PASSWORD"].encode()):
        st.session_state["ok"] = True
        st.rerun()
    if pw:
        st.error("Wrong password.")
    st.stop()


def table(names, day):
    rows = []
    for ticker, name in names.items():
        try:
            df = data.prices(ticker, day, token)
            close = df["adjusted_close"]
        except (RuntimeError, KeyError):
            continue
        row = {"Ticker": ticker, "Name": name, "As of": f"{df.index[-1]:%b %d}"}
        for label, n in PERIODS.items():
            row[label] = (close.iloc[-1] / close.iloc[-n - 1] - 1) * 100 if len(close) > n else None
        rows.append(row)
    return pd.DataFrame(rows, columns=["Ticker", "Name", "As of", *PERIODS])


def ranking(df, key):
    if df.empty:
        st.info("No data for this date.")
        return
    period = st.radio("Rank by", list(PERIODS), horizontal=True, key=key)
    df = df.sort_values(period, ascending=False)
    st.bar_chart(df, x="Name", y=period, horizontal=True, sort=False)
    st.dataframe(df, hide_index=True,
                 column_config={p: st.column_config.NumberColumn(format="%.2f%%") for p in PERIODS})


head, pick = st.columns([4, 1], vertical_alignment="center")
head.markdown('<div class="hero"><b>Shewchuk Overview</b>'
              '<span>Markets, sectors and your daily journal</span></div>', unsafe_allow_html=True)
day = pick.date_input("Date", date.today(), max_value=date.today())

sectors = table(SECTORS, day)
stocks = table({t: t for t in STOCKS.split(", ")}, day)
s = sectors.dropna(subset=["1 day"]).sort_values("1 day", ascending=False)
m = stocks.dropna(subset=["1 day"]).sort_values("1 day", ascending=False)
if len(s) and len(m):
    items = "".join(
        f'<i>{label}: {escape(r["Name"])} <span style="color:{"#4ade80" if r["1 day"] >= 0 else "#f87171"}">'
        f'{r["1 day"]:+.2f}%</span></i>'
        for label, part in (("Top mover", m.head(4)), ("Top sector", s.head(3)))
        for _, r in part.iterrows())
    st.markdown(f'<div class="tape"><div>{items}{items}</div></div>', unsafe_allow_html=True)
    cards = [("Best sector", s.iloc[0]), ("Weakest sector", s.iloc[-1]),
             ("Top stock", m.iloc[0]), ("Weakest stock", m.iloc[-1])]
    for col, (label, r) in zip(st.columns(4), cards):
        col.metric(label, r["Name"], f'{r["1 day"]:+.2f}%')
    st.caption(f"Latest close: {s.iloc[0]['As of']}. Stocks are from your watchlist.")

daily.glance(day, MARKETS, SECTORS, token)
main, rail = st.columns([3.3, 1], gap="large")
tabs = main.tabs(["Dashboard", "All markets", "Sectors", "Movers", "Weekly review", "History", "Events", "S&P 500", "Company", "Scorecard"])
with tabs[0]:
    market = st.radio("Market", list(MARKETS), format_func=MARKETS.get, horizontal=True)
    title, note = st.columns([5, 1], vertical_alignment="center")
    title.subheader(MARKETS[market])
    saved = journal.load(day, market)
    # Joins anything saved in the old separate boxes into one note
    old = [saved.get(f) for f in ("forecast", "outcome", "my_take", "claude_take")]
    with note.popover("📝 Notes", width="stretch"):
        with st.form(f"{day}-{market}"):
            text = st.text_area("Notes", "\\n\\n".join(t for t in old if t),
                                height=250, key=f"n{day}{market}")
            if st.form_submit_button("Save"):
                entry = dict.fromkeys(journal.FIELDS, "")
                entry.update(tags=saved.get("tags", ""), my_take=text)
                journal.save(day, market, entry)
                st.success("Saved.")
    try:
        df = data.prices(market, day, token)
        if df.empty:
            st.info("No prices found for this date.")
        else:
            charts.show(df)
            views.stats(df)
    except RuntimeError as e:
        st.warning(str(e))
    recap.show(MARKETS[market], market, day, token)
with tabs[1]:
    views.markets(table(MARKETS, day), MARKETS, day, token)
with tabs[2]:
    views.ranking(sectors, "r2")
with tabs[3]:
    views.ranking(stocks, "r3")
with tabs[4]:
    friday = day + timedelta(days=4 - day.weekday())
    st.subheader(f"Week ending {friday:%b %d, %Y}")
    saved = journal.load(friday, "WEEK")
    with st.form(f"week{friday}"):
        entry = dict.fromkeys(journal.FIELDS, "")
        for f, label in [("my_take", "Biggest moves and why"), ("outcome", "What did I get wrong?"),
                         ("forecast", "What to watch next week")]:
            entry[f] = st.text_area(label, saved.get(f, ""), key=f"w{f}{friday}")
        if st.form_submit_button("Save review"):
            journal.save(friday, "WEEK", entry)
            st.success("Review saved.")
with tabs[5]:
    past = journal.history()
    st.dataframe(past, hide_index=True)
    st.download_button("Download as CSV", past.to_csv(index=False), "journal.csv", "text/csv")

with rail:
    st.subheader("Leaderboard")
    st.caption("1-day change, 30 large US stocks")
    for title, part in (("Top 8", m.head(8)), ("Bottom 5", m.tail(5).iloc[::-1])):
        with st.container(border=True):
            st.markdown(f"**{title}**")
            for _, r in part.iterrows():
                color = "green" if r["1 day"] >= 0 else "red"
                st.markdown(f"{r['Ticker']} :{color}[{r['1 day']:+.2f}%]")
    st.subheader("Market headlines")
    try:
        for n in data.news("SPY", day, token):
            st.markdown(f"[{n['title']}]({n['link']})")
            st.caption(n["date"][:10])
    except RuntimeError as e:
        st.warning(str(e))

with tabs[6]:
    events.show(day)

with tabs[4]:
    extras.week(day, MARKETS, token)
with tabs[6]:
    extras.reaction(day, MARKETS, token)
with tabs[7]:
    extras.sp500(day, token)
with tabs[8]:
    extras.company(day, token)
with tabs[9]:
    daily.scorecard(MARKETS, token)
import export
export.show(day, MARKETS, SECTORS, stocks, token)
