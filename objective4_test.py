import sqlite3
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests

# Pass mark (supervisor, 28 Dec 2026): Clark-West, Holm across 16. DM and MAE shown only.
LAGS = 24
WEEK = 168
FIRST_TEST_WEEK = 4      # 0-based: weeks 0-3 train, week 4 (= week 5) is the first test week
LAST_TEST_WEEK = 12      # week 13
con = sqlite3.connect("fyp.db")


def load(table, col):
    d = pd.read_sql(f"SELECT hour, {col} FROM {table}", con)
    d["hour"] = pd.to_datetime(d["hour"], utc=True)
    return d.set_index("hour")[col].astype(float)


def lagged(s, name):
    return pd.concat({f"{name}_lag{k}": s.shift(k) for k in range(LAGS)}, axis=1)


def fit_predict(X_train, y_train, X_test):
    mu, sd = X_train.mean(0), X_train.std(0)
    sd[sd == 0] = 1.0
    A = np.column_stack([np.ones(len(X_train)), (X_train - mu) / sd])
    B = np.column_stack([np.ones(len(X_test)), (X_test - mu) / sd])
    beta = np.linalg.lstsq(A, y_train, rcond=None)[0]
    return B @ beta


def hac_one_sided(series):
    n = len(series)
    maxlags = int(np.floor(4 * (n / 100) ** (2 / 9)))
    res = sm.OLS(series, np.ones(n)).fit(cov_type="HAC", cov_kwds={"maxlags": maxlags})
    t = res.tvalues[0]
    return t, 1 - norm.cdf(t)


signals = {
    "exchange_netflow": lambda c: load(f"{c}_exchange_flow", f"netflow_{c}"),
    "whale_volume": lambda c: load(f"{c}_whale_transfers", f"whale_{c}"),
    "stablecoin_netflow": lambda c: load("stablecoin_flow", "stable_netflow_usd"),
    "dex_net_liquidity": lambda c: load(f"{c}_dex_liquidity", "net_liquidity"),
}

rows = []
for coin in ["btc", "eth"]:
    vol = load(f"{coin}_hourly", "log_volume")
    for target in ["log_return", "realised_vol"]:
        y_now = load(f"{coin}_hourly", target)
        base_X = pd.concat([lagged(y_now, "y"), lagged(vol, "vol")], axis=1)
        y_next = y_now.shift(-1)
        week = pd.Series(np.arange(len(y_now)) // WEEK, index=y_now.index)

        for sig_name, get in signals.items():
            sig = get(coin).reindex(y_now.index)
            full_X = pd.concat([base_X, lagged(sig, "sig")], axis=1)
            data = pd.concat([full_X, y_next.rename("y_next"), week.rename("week")], axis=1).dropna()
            base_cols = list(base_X.columns)
            all_cols = list(full_X.columns)

            y_true, p_base, p_sig = [], [], []
            for w in range(FIRST_TEST_WEEK, LAST_TEST_WEEK + 1):
                train = data[data["week"] < w]
                test = data[data["week"] == w]
                p_base.append(fit_predict(train[base_cols].values, train["y_next"].values, test[base_cols].values))
                p_sig.append(fit_predict(train[all_cols].values, train["y_next"].values, test[all_cols].values))
                y_true.append(test["y_next"].values)

            y_true = np.concatenate(y_true)
            p_base = np.concatenate(p_base)
            p_sig = np.concatenate(p_sig)
            e_base, e_sig = y_true - p_base, y_true - p_sig

            dm_t, dm_p = hac_one_sided(e_base ** 2 - e_sig ** 2)
            cw_t, cw_p = hac_one_sided(e_base ** 2 - (e_sig ** 2 - (p_base - p_sig) ** 2))
            abs_t, abs_p = hac_one_sided(np.abs(e_base) - np.abs(e_sig))

            zero_share = float((sig == 0).mean())
            rmse_b = np.sqrt(np.mean(e_base ** 2))
            rmse_s = np.sqrt(np.mean(e_sig ** 2))
            rows.append({
                "coin": coin, "target": target, "signal": sig_name, "test_hours": len(y_true),
                "zero_share": zero_share,
                "rmse_baseline": rmse_b, "rmse_signal": rmse_s,
                "rmse_change_pct": 100 * (rmse_s - rmse_b) / rmse_b,
                "dm_stat": dm_t, "dm_p": dm_p,
                "mae_baseline": np.mean(np.abs(e_base)), "mae_signal": np.mean(np.abs(e_sig)),
                "mae_dm_p": abs_p,
                "clark_west_stat": cw_t, "clark_west_p": cw_p,
            })

res = pd.DataFrame(rows)
res["clark_west_p_holm"] = multipletests(res["clark_west_p"], method="holm")[1]


def status(r):
    if r["clark_west_p_holm"] < 0.05:
        return "confirmed"
    if r["zero_share"] > 0.75:
        return "uninformative"
    return "not confirmed"


res["result"] = res.apply(status, axis=1)
res.to_sql("objective4_results", con, if_exists="replace", index=False)
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)
show = res[["coin", "target", "signal", "rmse_change_pct", "clark_west_p", "clark_west_p_holm",
            "dm_p", "mae_dm_p", "result"]].copy()
print(show.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
con.close()