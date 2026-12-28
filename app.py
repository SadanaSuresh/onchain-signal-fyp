import sqlite3
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st
import os
import requests
from datetime import datetime, timezone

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

# ---------------- Results ----------------
@st.cache_data
def results(table):
    con = sqlite3.connect(DB)
    d = pd.read_sql(f"SELECT * FROM {table}", con)
    con.close()
    return d


st.header("Test results")
st.caption("Every rule was fixed before testing. Holm correction controls for running many tests. "
           "Results hold for this 3-month sample only.")
t3, t4, t5 = st.tabs(["Anomaly flags (Obj 3)", "Forecast value (Obj 4)", "Lead time (Obj 5)"])

with t3:
    st.write("Are hours after unusual whale activity followed by bigger price moves? "
             "One-sided Mann-Whitney U, Holm over 2 tests.")
    st.dataframe(results("objective3_anomaly_results"), hide_index=True)
    st.info("In-sample association only. Objective 4 checks whether it helps forecast out-of-sample.")

with t4:
    st.write("Does adding a signal to a market-only model lower out-of-sample forecast error? "
             "Clark and West test, Holm over 16. Positive RMSE change means the signal made forecasts worse.")
    r4 = results("objective4_results")
    r4 = r4[r4["coin"] == coin][["target", "signal", "rmse_change_pct", "clark_west_p", "clark_west_p_holm", "result"]]
    st.dataframe(r4.rename(columns={"rmse_change_pct": "RMSE change %", "clark_west_p": "CW p",
                                    "clark_west_p_holm": "CW p (Holm)"}).round(4), hide_index=True)

with t5:
    st.write("Does a signal move before later returns or volatility? Correlation in the 9 test weeks, "
             "Newey-West errors, Holm over 64. Must keep the same sign as in training.")
    r5 = results("objective5_leadlag_results")
    r5 = r5[r5["coin"] == coin].copy()
    r5["passes"] = r5["passes"].astype(bool)
    target = st.radio("Target", ["realised_vol", "log_return"], horizontal=True,
                      format_func=lambda v: "Volatility" if v == "realised_vol" else "Returns")
    r5 = r5[r5["target"] == target]
    heat = alt.Chart(r5).mark_rect().encode(
        x=alt.X("window:N", sort=["30min", "1h", "4h", "24h"], title="Window ahead"),
        y=alt.Y("signal:N", title=None),
        color=alt.Color("corr_test:Q", scale=alt.Scale(scheme="redblue", domain=[-0.3, 0.3], reverse=True),
                        title="Correlation"),
        tooltip=["signal", "window", alt.Tooltip("corr_test:Q", format=".3f"),
                 alt.Tooltip("p_holm:Q", format=".4f", title="Holm p"), "passes"])
    text = alt.Chart(r5).mark_text().encode(
        x=alt.X("window:N", sort=["30min", "1h", "4h", "24h"]), y="signal:N",
        text=alt.condition("datum.passes", alt.value("PASS"), alt.value("")))
    st.altair_chart(heat + text, width="stretch")
    leads = r5[r5["passes"]].sort_values("window_hours").groupby("signal").first()
    if len(leads):
        for s, row in leads.iterrows():
            st.success(f"{s}: lead time {row['window']}")
    else:
        st.write("No lead claimed for this target.")

# ---------------- Signals ----------------
st.header("On-chain signals")
unit = coin.upper()
SIGNALS = {
    "Exchange netflow": (f"{coin}_exchange_flow", f"netflow_{coin}", unit,
                         "Coins into OKX minus coins out, per hour. Positive = more sent to the exchange. "
                         "OKX published addresses only (11 Aug 2026 list), so flows are partial."),
    "Whale transfers": (f"{coin}_whale_transfers", f"whale_{coin}", unit,
                        "Total size of large transfers per hour (1,000+ ETH or 100+ BTC)."),
    "Stablecoin netflow": ("stablecoin_flow", "stable_netflow_usd", "USD",
                           "USDT and USDC into OKX minus out, per hour. One market-wide series, same for BTC and ETH."),
    "DEX net liquidity": (f"{coin}_dex_liquidity", "net_liquidity", "WETH" if coin == "eth" else "WBTC",
                          "Liquidity added minus removed in one Uniswap v3 pool per hour "
                          "(ETH: WETH/USDC 0.05%, BTC: WBTC/WETH 0.3%)."),
}
choice = st.selectbox("Signal", list(SIGNALS))
table, col, sig_unit, note = SIGNALS[choice]
sig = load(table, col)
sdf = pd.DataFrame({"hour": sig.index, "value": sig.values})

s1, s2, s3 = st.columns(3)
s1.metric("Median per hour", f"{sdf['value'].median():,.1f} {sig_unit}")
s2.metric("Largest hour", f"{sdf['value'].max():,.0f} {sig_unit}")
s3.metric("Hours with zero", f"{(sdf['value'] == 0).mean():.0%}")

sig_chart = alt.Chart(sdf).mark_line(strokeWidth=1).encode(
    x=alt.X("hour:T", title="Hour (UTC)"), y=alt.Y("value:Q", title=f"{choice} ({sig_unit})"),
    tooltip=[alt.Tooltip("hour:T", format="%d %b %H:%M"), alt.Tooltip("value:Q", format=",.1f")])
zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="gray").encode(y="y:Q")
st.altair_chart((sig_chart + zero).interactive(), width="stretch")
st.caption(note)
if (sdf["value"] == 0).mean() > 0.75:
    st.warning("Most hours are zero, so tests on this signal are reported as uninformative.")

# ---------------- Live feed ----------------
st.sidebar.divider()
st.sidebar.subheader("Live feed")


@st.cache_data(ttl=30)
def latest_btc():
    blocks = requests.get("https://mempool.space/api/blocks", timeout=10).json()
    return blocks[0]["height"], blocks[0]["timestamp"]


@st.cache_data(ttl=30)
def latest_eth(key):
    url = f"https://eth-mainnet.g.alchemy.com/v2/{key}"
    body = {"jsonrpc": "2.0", "id": 1, "method": "eth_getBlockByNumber", "params": ["latest", False]}
    block = requests.post(url, json=body, timeout=10).json()["result"]
    return int(block["number"], 16), int(block["timestamp"], 16)


def show_block(label, fetch):
    try:
        height, ts = fetch()
        behind = datetime.now(timezone.utc).timestamp() - ts
        st.sidebar.metric(f"{label} latest block", f"{height:,}", f"{behind / 60:.1f} min ago", delta_color="off")
    except Exception as e:
        st.sidebar.error(f"{label} feed unavailable ({type(e).__name__})")


show_block("BTC", latest_btc)
key = os.environ.get("ALCHEMY_KEY")
if key:
    show_block("ETH", lambda: latest_eth(key))
else:
    st.sidebar.warning("ETH feed off: set ALCHEMY_KEY before starting.")
if st.sidebar.button("Refresh"):
    st.cache_data.clear()
    st.rerun()
st.sidebar.caption("Sources: Mempool.space (BTC), Alchemy (ETH). Updates at most every 30 seconds.")