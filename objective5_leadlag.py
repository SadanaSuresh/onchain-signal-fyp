import sqlite3
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests

# Objective 5 rules, fixed 28 Dec 2026 before running:
# - signal for hour h (blocks mined in h) is used only from h+1, so every window starts at h+1:00
# - windows 30min, 1h, 4h, 24h built from 5-minute prices: return = sum of 5-min log returns,
#   volatility = sqrt of sum of squared 5-min log returns
# - correlation tested on the 9 test weeks (weeks 5-13), Newey-West errors, two-sided, Holm over 64
# - holds out-of-sample = same sign as the correlation in the training weeks (weeks 1-4)
# - lead time = shortest window that passes; otherwise no lead is claimed
WINDOWS = {"30min": 6, "1h": 12, "4h": 48, "24h": 288}   # number of 5-minute bars
WEEK = 168
FIRST_TEST_WEEK = 4
con = sqlite3.connect("fyp.db")


def load(table, col):
    d = pd.read_sql(f"SELECT hour, {col} FROM {table}", con)
    d["hour"] = pd.to_datetime(d["hour"], utc=True)
    return d.set_index("hour")[col].astype(float)


def load_5m(coin):
    d = pd.read_sql(f"SELECT * FROM {coin}_5m", con)
    tcol = next(c for c in d.columns if c.lower() not in ("open", "high", "low", "close", "volume", "index"))
    t = d[tcol]
    if pd.api.types.is_numeric_dtype(t):
        d.index = pd.to_datetime(t, unit="ms" if t.max() > 1e11 else "s", utc=True)
    else:
        d.index = pd.to_datetime(t, utc=True)
    return d.sort_index()["close"].astype(float)


def nw_corr_test(x, y, lags):
    x = ((x - x.mean()) / x.std()).values
    y = ((y - y.mean()) / y.std()).values
    res = sm.OLS(y, sm.add_constant(x)).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    t = res.tvalues[1]
    return np.corrcoef(x, y)[0, 1], t, 2 * (1 - norm.cdf(abs(t)))


signals = {
    "exchange_netflow": lambda c: load(f"{c}_exchange_flow", f"netflow_{c}"),
    "whale_volume": lambda c: load(f"{c}_whale_transfers", f"whale_{c}"),
    "stablecoin_netflow": lambda c: load("stablecoin_flow", "stable_netflow_usd"),
    "dex_net_liquidity": lambda c: load(f"{c}_dex_liquidity", "net_liquidity"),
}

rows = []
for coin in ["btc", "eth"]:
    close = load_5m(coin)
    r5 = np.log(close / close.shift(1))
    hours = load(f"{coin}_hourly", "log_return").index
    week = pd.Series(np.arange(len(hours)) // WEEK, index=hours)
    for wname, bars in WINDOWS.items():
        # window for signal hour h covers the bars that close from h+1:05 to h+1:00 + window
        ret_sum = r5[::-1].rolling(bars).sum()[::-1]
        sq_sum = (r5 ** 2)[::-1].rolling(bars).sum()[::-1]
        start = hours + pd.Timedelta(hours=1)
        fut_ret = pd.Series(ret_sum.reindex(start).values, index=hours)
        fut_vol = pd.Series(np.sqrt(sq_sum.reindex(start).values), index=hours)
        h = bars / 12
        for target, fut in [("log_return", fut_ret), ("realised_vol", fut_vol)]:
            for sig_name, get in signals.items():
                sig = get(coin).reindex(hours)
                d = pd.concat([sig.rename("s"), fut.rename("f"), week.rename("w")], axis=1).dropna()
                train, test = d[d["w"] < FIRST_TEST_WEEK], d[d["w"] >= FIRST_TEST_WEEK]
                n = len(test)
                lags = max(int(np.floor(4 * (n / 100) ** (2 / 9))), int(np.ceil(h)) - 1)
                r_train = np.corrcoef(train["s"], train["f"])[0, 1]
                r_test, t, p = nw_corr_test(test["s"], test["f"], lags)
                rows.append({"coin": coin, "target": target, "signal": sig_name, "window": wname,
                             "window_hours": h, "test_hours": n, "corr_train": r_train,
                             "corr_test": r_test, "nw_t": t, "p_value": p,
                             "same_sign": bool(np.sign(r_train) == np.sign(r_test))})

res = pd.DataFrame(rows)
res["p_holm"] = multipletests(res["p_value"], method="holm")[1]
res["passes"] = (res["p_holm"] < 0.05) & res["same_sign"]
res.to_sql("objective5_leadlag_results", con, if_exists="replace", index=False)

pd.set_option("display.width", 250)
print(f"Tests: {len(res)}  Passing after Holm and same sign: {int(res['passes'].sum())}")
print(res.sort_values("p_value").head(10)[["coin", "target", "signal", "window", "corr_train", "corr_test",
      "p_value", "p_holm", "same_sign"]].to_string(index=False, float_format=lambda v: f"{v:.4f}"))
print("\nLead time per coin, target and signal:")
for (c, tg, s), g in res.groupby(["coin", "target", "signal"], sort=False):
    ok = g[g["passes"]].sort_values("window_hours")
    print(f"  {c} {tg} {s}: {ok.iloc[0]['window'] if len(ok) else 'no lead claimed'}")
con.close()