import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

def show(df):
    days = st.radio("Range (trading days)", [10, 21, 63], index=1, horizontal=True)
    avg = df["close"].rolling(20).mean().tail(days)
    d = df.tail(days)
    x = d.index.strftime("%b %d")
    up, down = "#1b9e77", "#d1495b"
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        row_heights=[0.75, 0.25], vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(x=x, open=d.open, high=d.high, low=d.low, close=d.close,
                  name="Price", increasing_line_color=up, decreasing_line_color=down), 1, 1)
    fig.add_trace(go.Scatter(x=x, y=avg, name="20-day average",
                  line=dict(color="#e09f3e", width=2)), 1, 1)
    colors = [up if c >= o else down for o, c in zip(d.open, d.close)]
    fig.add_trace(go.Bar(x=x, y=d.volume, name="Volume", marker_color=colors), 2, 1)
    fig.update_xaxes(type="category", nticks=8)
    fig.update_layout(height=480, margin=dict(l=0, r=0, t=10, b=0),
                      xaxis_rangeslider_visible=False, legend=dict(orientation="h", y=1.08))
    st.plotly_chart(fig)
