import sqlite3
import numpy as np
import pandas as pd

con = sqlite3.connect("fyp.db")

for coin in ["btc", "eth"]:
    df = pd.read_sql(f"SELECT * FROM {coin}_5m", con)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    df = df.sort_values("time").set_index("time")

    df["r5"] = np.log(df["close"] / df["close"].shift(1))
    hour = df.index.floor("h")

    out = pd.DataFrame({
        "log_return": df["r5"].groupby(hour).sum(min_count=1),
        "realised_vol": np.sqrt((df["r5"] ** 2).groupby(hour).sum(min_count=1)),
        "log_volume": np.log1p(df["volume"].groupby(hour).sum()),
        "candles": df["close"].groupby(hour).count(),
    })
    out.index.name = "hour"
    out.reset_index().to_sql(f"{coin}_hourly", con, if_exists="replace", index=False)
    print(coin, len(out), "hours,", int((out["candles"] == 12).sum()), "with all 12 candles")

con.close()