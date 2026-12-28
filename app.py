import sqlite3
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st

st.set_page_config(page_title="On-Chain Signal Dashboard", layout="wide")
DB = "fyp.db"


@st.cache_data
def load(table, col):
    con = sqlite3.connect(DB)
    d = pd.read_sql(f"SELECT hour, {col} FROM {table}", con)
    con.close()
    d["hour"] = pd.to_datetime(d["hour"], utc=True)
    return d.set_index("hour")[col].astype(float)


@st.cache_data
def hourly_price(coin):
    con = sqlite3.connect(DB)
    d = pd.read_sql(f"SELECT * FROM {coin}_5m", con)
    con.close()
    tcol = next(c for c in d.columns if c.lower() not in ("open", "high", "low", "close", "volume", "index"))
    t = d[tcol]
    if pd.api.types.is_numeric_dtype(t):
        d.index = pd.to_datetime(t, unit="ms" if t.max() > 1e11 else "s", utc=True)
    else:
        d.index = pd.to_datetime(t, utc=True)
    return d.sort_index()["close"].astype(float).resample("h").last()


st.title("On-Chain Signal Dashboard")
st.caption("Research tool only. Not financial advice. Sample: 1 Sep to 30 Nov 2026.")

coin = st.sidebar.radio("Coin", ["BTC", "ETH"]).lower()
threshold = 2.0

# Whale anomaly flags (same rule as Objective 3: 168-hour rolling z-score, past data only, z > 2)
whale = load(f"{coin}_whale_transfers", f"whale_{coin}")
past = whale.shift(1).rolling(168)
z = (whale - past.mean()) / past.std()
price = hourly_price(coin).reindex(whale.index)

df = pd.DataFrame({"hour": whale.index, "price": price.values, "whale": whale.values,
                   "z": z.values, "flag": (z > threshold).values})

c1, c2, c3 = st.columns(3)
c1.metric("Hours in sample", f"{len(df):,}")
c2.metric("Flagged whale hours", int(df["flag"].sum()))
c3.metric("Latest price (30 Nov)", f"${df['price'].dropna().iloc[-1]:,.0f}")

st.subheader(f"{coin.upper()} price with unusual whale activity")
line = alt.Chart(df).mark_line().encode(x=alt.X("hour:T", title="Hour (UTC)"),
                                         y=alt.Y("price:Q", title="Price (USD)", scale=alt.Scale(zero=False)))
pts = alt.Chart(df[df["flag"]]).mark_point(color="#d62728", filled=True, size=40, shape="triangle-up").encode(
    x="hour:T", y="price:Q",
    tooltip=[alt.Tooltip("hour:T", format="%d %b %H:%M"), alt.Tooltip("whale:Q", format=",.0f", title="Whale volume"),
             alt.Tooltip("z:Q", format=".1f", title="z-score")])
st.altair_chart((line + pts).interactive(), width="stretch")
st.caption("Triangles mark hours where whale volume was more than 2 standard deviations above its past 7-day average.")