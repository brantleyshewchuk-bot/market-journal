"""Saves one entry per date and market in a local SQLite file."""
import sqlite3
from contextlib import closing
from pathlib import Path
import pandas as pd

DB = Path(__file__).with_name("journal.db")
FIELDS = ["tags", "confidence", "forecast", "outcome", "my_take", "claude_take"]


def _connect():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS entries (day TEXT, market TEXT, "
                + ", ".join(f"{f} TEXT" for f in FIELDS)
                + ", PRIMARY KEY (day, market))")
    return con


def load(day, market):
    with closing(_connect()) as con:
        row = con.execute(f"SELECT {', '.join(FIELDS)} FROM entries "
                          "WHERE day=? AND market=?", (str(day), market)).fetchone()
    return dict(zip(FIELDS, row)) if row else {}


def save(day, market, entry):
    with closing(_connect()) as con, con:
        con.execute(f"INSERT OR REPLACE INTO entries (day, market, {', '.join(FIELDS)}) "
                    f"VALUES ({', '.join('?' * (len(FIELDS) + 2))})",
                    [str(day), market] + [entry[f] for f in FIELDS])


def history():
    with closing(_connect()) as con:
        return pd.read_sql("SELECT * FROM entries ORDER BY day DESC, market", con)
