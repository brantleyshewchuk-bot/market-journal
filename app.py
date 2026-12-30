from datetime import date
import streamlit as st
import data
import journal
import charts

MARKETS = {"SPY": "S&P 500", "QQQ": "Nasdaq-100", "USO": "Crude oil",
           "GLD": "Gold", "IEF": "7-10 year Treasuries"}
LEVELS = ["Unsure", "Plausible", "Clear"]

st.set_page_config(page_title="Market journal", layout="wide")

try:
    token = st.secrets["EODHD_API_TOKEN"]
except Exception:
    st.error("Add EODHD_API_TOKEN to .streamlit/secrets.toml, then restart the app.")
    st.stop()

st.title("Market journal")
day = st.sidebar.date_input("Date", date.today(), max_value=date.today())
market = st.sidebar.radio("Market", list(MARKETS),
                          format_func=lambda t: f"{MARKETS[t]} ({t})")
today_tab, history_tab = st.tabs(["Daily entry", "History"])

with today_tab:
    left, right = st.columns([3, 2], gap="large")
    with left:
        try:
            df = data.prices(market, day, token)
            if df.empty:
                st.info("No prices found for this date.")
            else:
                last = df.iloc[-1]
                change = None
                if len(df) > 1:
                    change = f"{last.adjusted_close / df.adjusted_close.iloc[-2] - 1:+.2%}"
                st.metric(f"{MARKETS[market]} close, {df.index[-1]:%b %d, %Y}",
                          f"${last.close:,.2f}", change)
                charts.show(df)
        except RuntimeError as e:
            st.warning(str(e))
        st.subheader("Headlines")
        try:
            items = data.news(market, day, token)
            if not items:
                st.info("No headlines found for these dates.")
            for n in items:
                st.markdown(f"- [{n['title']}]({n['link']}) ({n['date'][:10]})")
            if items:
                with st.expander("Get an AI recap: copy this into Claude"):
                    st.code(f"Write a short paragraph on what moved {MARKETS[market]} on {day}. "
                            "Use only these headlines and say if the cause is unclear.\n\n"
                            + "\n".join(f"- {n['date'][:10]} {n['title']}: {n.get('content', '')[:300]}"
                                        for n in items), language=None, wrap_lines=True)
        except RuntimeError as e:
            st.warning(str(e))

    with right:
        saved = journal.load(day, market)
        key = f"{day}-{market}"
        with st.form(key):
            entry = {
                "forecast": st.text_area("Forecast: what do you expect?",
                                         saved.get("forecast", ""), key=f"f{key}"),
                "outcome": st.text_area("What happened? (actual vs. consensus, reaction)",
                                        saved.get("outcome", ""), key=f"o{key}"),
                "my_take": st.text_area("Your take", saved.get("my_take", ""),
                                        height=160, key=f"m{key}"),
                "claude_take": st.text_area("Claude’s take (paste it in)",
                                            saved.get("claude_take", ""), key=f"c{key}"),
                "confidence": st.selectbox(
                    "How sure are you of the cause?", LEVELS,
                    LEVELS.index(saved.get("confidence", "Unsure")), key=f"s{key}"),
                "tags": st.text_input("Tags, separated by commas",
                                      saved.get("tags", ""), key=f"t{key}",
                                      placeholder="fed, inflation, jobs"),
            }
            if st.form_submit_button("Save entry"):
                journal.save(day, market, entry)
                st.success("Entry saved.")

with history_tab:
    entries = journal.history()
    query = st.text_input("Search tags and notes")
    if query:
        text = entries.drop(columns=["day", "market"]).fillna("").agg(" ".join, axis=1)
        entries = entries[text.str.contains(query, case=False, regex=False)] if len(entries) else entries
    if entries.empty:
        st.info("No entries to show. Save one on the Daily entry tab.")
    else:
        st.dataframe(entries, hide_index=True)
        st.download_button("Download as CSV", entries.to_csv(index=False),
                           "journal.csv", "text/csv")
