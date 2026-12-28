import sqlite3
import pandas as pd
from scipy.stats import mannwhitneyu
from statsmodels.stats.multitest import multipletests

WINDOW = 168
THRESHOLD = 2.0
con = sqlite3.connect("fyp.db")
rows = []

for coin in ["btc", "eth"]:
    whale = pd.read_sql(f"SELECT * FROM {coin}_whale_transfers", con, index_col="hour")
    hourly = pd.read_sql(f"SELECT * FROM {coin}_hourly", con, index_col="hour")
    x = whale[f"whale_{coin}"]

    past = x.shift(1).rolling(WINDOW)
    z = (x - past.mean()) / past.std()
    flag = z > THRESHOLD

    next_abs_return = hourly["log_return"].abs().shift(-1)
    d = pd.DataFrame({"flag": flag, "z": z, "next_abs_return": next_abs_return}).dropna()

    flagged = d.loc[d["flag"], "next_abs_return"]
    normal = d.loc[~d["flag"], "next_abs_return"]
    u, p = mannwhitneyu(flagged, normal, alternative="greater")
    rows.append({
        "coin": coin, "hours_tested": len(d), "flagged_hours": len(flagged),
        "median_next_abs_return_flagged": flagged.median(),
        "median_next_abs_return_normal": normal.median(),
        "U": u, "p_value": p,
    })

res = pd.DataFrame(rows)
res["p_holm"] = multipletests(res["p_value"], method="holm")[1]
res["result"] = res["p_holm"].apply(lambda p: "confirmed" if p < 0.05 else "not confirmed")
res.to_sql("objective3_anomaly_results", con, if_exists="replace", index=False)
pd.set_option("display.width", 200)
print(res.to_string(index=False))
con.close()