import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

UP, DOWN = "#22c55e", "#ef4444"

def lock(fig, key):
    """Draws a chart that can't be dragged or zoomed. Hover still works."""
    fig.update_layout(dragmode=False)
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    st.plotly_chart(fig, key=key, config={"displayModeBar": False, "scrollZoom": False,
                                          "doubleClick": False})

def show(df, key=""):
    _, menu = st.columns([9, 1])
    with menu.popover("⋮"):
        days = st.radio("Trading days", [5, 10, 30, 50, 100, 200], index=2, key=f"range{key}")
        style = st.radio("Style", ["Candlestick", "Line"], key=f"style{key}")
        averages = st.checkbox("Show averages", True, key=f"avg{key}")
    d = df.tail(days)
    x = d.index.strftime("%b %d %y")
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        row_heights=[0.75, 0.25], vertical_spacing=0.03)
    if style == "Line":
        fig.add_trace(go.Scatter(x=x, y=d.close, name="Close"), 1, 1)
    else:
        fig.add_trace(go.Candlestick(x=x, open=d.open, high=d.high, low=d.low, close=d.close,
                      name="Price", increasing_line_color=UP, decreasing_line_color=DOWN), 1, 1)
    if averages:
        for n, color in ((20, "#e09f3e"), (50, "#a78bfa")):
            fig.add_trace(go.Scatter(x=x, y=df.close.rolling(n).mean().tail(days), opacity=0.5,
                          name=f"{n}-day average", line=dict(color=color, width=1)), 1, 1)
    colors = [UP if c >= o else DOWN for o, c in zip(d.open, d.close)]
    fig.add_trace(go.Bar(x=x, y=d.volume, name="Volume", marker_color=colors), 2, 1)
    fig.update_xaxes(type="category", nticks=8, rangeslider_visible=False)
    fig.update_layout(height=500, margin=dict(l=0, r=0, t=10, b=0), hovermode="x unified",
                      legend=dict(orientation="h", y=1.08))
    lock(fig, f"price{key}")

    move = d.close.iloc[-1] / d.open.iloc[0] - 1
    avg = df.close.tail(50).mean()
    st.info(f"**What this shows:** over these {len(d)} trading days the price "
            f"{'rose' if move >= 0 else 'fell'} {abs(move):.1%}. It is "
            f"{'above' if d.close.iloc[-1] >= avg else 'below'} its recent 50-day average, "
            f"which suggests the longer trend is {'firm' if d.close.iloc[-1] >= avg else 'weak'}. "
            f"{int((d.close >= d.open).sum())} days closed at or above their open. "
            "A green candle closed above its open, a red one below. Price alone can't show why.")
