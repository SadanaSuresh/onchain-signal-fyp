import sqlite3
import pandas as pd

con = sqlite3.connect("fyp.db")
for name in ["btc", "eth"]:
    df = pd.read_csv(f"{name}_5m.csv")
    df.to_sql(f"{name}_5m", con, if_exists="replace", index=False)
    count = con.execute(f"SELECT COUNT(*) FROM {name}_5m").fetchone()[0]
    print(name, count, "rows in database")
con.close()