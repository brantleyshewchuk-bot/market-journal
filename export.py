from pathlib import Path
import pandas as pd
import streamlit as st
import data


def lines(names, day, token):
    out = []
    for ticker, name in names.items():
        try:
            df = data.prices(ticker, day, token)
            c = df["adjusted_close"]
            out.append(f"- {name} ({ticker}), close {df.index[-1]:%b %d}: "
                       f"1 day {c.iloc[-1] / c.iloc[-2] - 1:+.2%}, "
                       f"1 week {c.iloc[-1] / c.iloc[-6] - 1:+.2%}, "
                       f"1 month {c.iloc[-1] / c.iloc[-22] - 1:+.2%}")
        except (RuntimeError, KeyError, IndexError):
            out.append(f"- {name} ({ticker}): not available")
    return "\n".join(out)


def show(day, markets, sectors, stocks, token):
    st.divider()
    st.header("Presentation export")
    if not st.toggle("Build the text for a PowerPoint"):
        return
    ranked = stocks.dropna(subset=["1 day"]).sort_values("1 day", ascending=False)
    movers = "\n".join(f"- {r['Ticker']}: {r['1 day']:+.2f}%"
                       for _, r in pd.concat([ranked.head(5), ranked.tail(5)]).iterrows())
    folder = Path(__file__).parent
    breadth = "Not loaded"
    path = folder / "cache" / f"sp500-{day}.csv"
    if path.exists():
        m = pd.read_csv(path)["1 day"]
        breadth = f"{(m > 0).sum()} members up, {(m < 0).sum()} down"
    stories = []
    for ticker, name in markets.items():
        path = folder / "summaries" / f"{day}-{ticker}.txt"
        summary = path.read_text() if path.exists() else (
            f"None saved. Write one short, plain paragraph on what affected {name} around {day}, "
            "using only the headlines below. Ignore unrelated ones and say if the cause is unclear.")
        try:
            news = "\n".join(f"- {n['date'][:10]} {n['title']}: "
                             f"{' '.join(n.get('content', '').split())[:250]}"
                             for n in data.news(ticker, day, token)) or "No headlines."
        except RuntimeError:
            news = "Headlines not available."
        stories.append(f"{name.upper()} ({ticker})\nSummary: {summary}\nHeadlines:\n{news}")
    stories = "\n\n".join(stories)

    text = f"""Create a professional PowerPoint for clients of a wealth management business,
reviewing the markets as of {day}. About 6 slides: overview, major markets, sectors,
notable stocks, what drove the day, and risks to watch.
Use only the figures below. Do not invent data or causes, and say when a cause is unclear.
Use plain language, give no buy or sell recommendations, and end with a disclaimer that
this is for information only and past performance does not guarantee future results.
The market figures are ETF proxies, so label them that way.

MAJOR MARKETS (ETF proxies)
{lines(markets, day, token)}

SECTORS (sector ETFs)
{lines(sectors, day, token)}

STOCKS (top and bottom 5 of a 30-stock watchlist, not the whole S&P 500)
{movers}

S&P 500 BREADTH: {breadth}

NEWS AND SUMMARIES (ignore headlines unrelated to the market they are under)
{stories}
"""
    st.caption("Use the copy icon at the top right of the box, then paste into a Claude chat.")
    st.code(text, language=None, wrap_lines=True, height=400)
    st.download_button("Download as text", text, f"market-review-{day}.txt")
