"""EODHD requests. Errors never include the URL, so the token is not shown."""
from datetime import timedelta
import pandas as pd
import requests
import streamlit as st


def _get(path, token, **params):
    params.update(api_token=token, fmt="json")
    try:
        r = requests.get(f"https://eodhd.com/api/{path}", params=params, timeout=20)
    except requests.RequestException as e:
        raise RuntimeError(f"Could not reach EODHD ({type(e).__name__}).") from None
    if r.status_code != 200:
        raise RuntimeError(f"EODHD refused the request (HTTP {r.status_code}).")
    return r.json()


@st.cache_data(ttl=3600, show_spinner=False)
def prices(ticker, day, _token):
    rows = _get(f"eod/{ticker}.US", _token,
                **{"from": str(day - timedelta(days=120)), "to": str(day)})
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")


@st.cache_data(ttl=3600, show_spinner=False)
def news(ticker, day, _token):
    # Starts two days early so Monday includes weekend headlines
    return _get("news", _token, s=f"{ticker}.US", limit=8,
                **{"from": str(day - timedelta(days=2)), "to": str(day)})
