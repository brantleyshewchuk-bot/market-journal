import os
from pathlib import Path
import requests
import streamlit as st
import data

def write_summary(prompt, key):
    r = requests.post("https://api.anthropic.com/v1/messages", timeout=60,
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        json={"model": "claude-haiku-5-5", "max_tokens": 600,
              "messages": [{"role": "user", "content": prompt}]})
    if r.status_code != 200:
        raise RuntimeError(f"Summary failed (HTTP {r.status_code}). Check your API key and credit.")
    return "".join(b.get("text", "") for b in r.json()["content"] if b["type"] == "text")

def tone(n):
    score = (n.get("sentiment") or {}).get("polarity")
    if score is None:
        return ""
    return (" :green[positive]" if score > 0.25 else
            " :red[negative]" if score < -0.25 else " :gray[neutral]")

def show(name, ticker, day, token):
    st.header("AI headline summary")
    try:
        items = data.news(ticker, day, token)
    except RuntimeError as e:
        st.warning(str(e))
        return
    path = Path(__file__).parent / "summaries" / f"{day}-{ticker}.txt"
    text = path.read_text() if path.exists() else ""
    prompt = (f"In one short, plain paragraph, summarize what affected {name} around {day}. "
              "Use only these headlines, ignore unrelated ones, and say if the cause is unclear.\n\n"
              + "\n".join(f"- {n['date'][:10]} {n['title']}: {n.get('content', '')[:300]}" for n in items))
    key = os.environ.get("ANTHROPIC_API_KEY")
    again = bool(text) and bool(key) and st.button("Rewrite summary")
    if items and key and (again or not text):
        try:
            text = write_summary(prompt, key)
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
        except (RuntimeError, requests.RequestException) as e:
            st.warning(str(e))
    if text:
        safe = text.replace("$", "\\$")
        st.markdown(f"#### {safe}")
    elif not key:
        st.info("Automatic summaries are off. Add ANTHROPIC_API_KEY in Colab Secrets, then rerun the cell.")
    if items and not key:
        with st.expander("Or write one by hand with a Claude chat"):
            st.code(prompt, language=None, wrap_lines=True)
            pasted = st.text_area("Paste the summary", text, key=f"p{day}{ticker}")
            if st.button("Save summary"):
                path.parent.mkdir(exist_ok=True)
                path.write_text(pasted)
                st.rerun()
    st.subheader("Sources")
    if not items:
        st.info("No headlines found for these dates.")
    for n in items:
        st.markdown(f"- [{n['title']}]({n['link']}) ({n['date'][:10]}){tone(n)}")
