import sqlite3
import pandas as pd

hours = pd.date_range("2026-09-01", "2026-11-30 23:00", freq="h", tz="UTC")
con = sqlite3.connect("fyp.db")

for coin in ["btc", "eth"]:
    df = pd.read_csv(f"{coin}_whale_transfers.csv")
    df["hour"] = pd.to_datetime(df["hour"].str.replace(" UTC", ""), utc=True)
    df = df.set_index("hour").astype(float)
    missing = len(hours) - len(df)
    df = df.reindex(hours, fill_value=0.0)
    df.index.name = "hour"
    df.reset_index().to_sql(f"{coin}_whale_transfers", con, if_exists="replace", index=False)
    print(coin, len(df), "hours stored,", missing, "hours with no whale transfers filled with 0")

con.close()