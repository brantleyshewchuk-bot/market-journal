from contextlib import closing
import sqlite3
import pandas as pd
import streamlit as st
import journal

def show(day):
    st.subheader("Economic events")
    st.caption("Log CPI, jobs and Fed releases, then note how markets reacted.")
    with closing(sqlite3.connect(journal.DB)) as con:
        con.execute("CREATE TABLE IF NOT EXISTS events "
                    "(day TEXT, event TEXT, expected TEXT, actual TEXT, reaction TEXT)")
        with st.form("event", clear_on_submit=True):
            name = st.selectbox("Event", ["CPI", "Jobs report", "Fed decision", "GDP", "PCE", "Other"])
            when = st.date_input("Release date", day)
            expected = st.text_input("Expected (consensus)")
            actual = st.text_input("Actual")
            reaction = st.text_area("How did markets react?")
            if st.form_submit_button("Add event"):
                with con:
                    con.execute("INSERT INTO events VALUES (?,?,?,?,?)",
                                (str(when), name, expected, actual, reaction))
                st.success("Event added.")
        past = pd.read_sql("SELECT * FROM events ORDER BY day DESC", con)
    st.dataframe(past, hide_index=True)
    st.download_button("Download events", past.to_csv(index=False), "events.csv", "text/csv")
