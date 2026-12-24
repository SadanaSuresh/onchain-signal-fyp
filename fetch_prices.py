import ccxt
import pandas as pd

exchange = ccxt.binance()
start = exchange.parse8601("2026-09-01T00:00:00Z")
end = exchange.parse8601("2026-12-01T00:00:00Z")

for symbol in ["BTC/USDT", "ETH/USDT"]:
    rows = []
    since = start
    while since < end:
        batch = exchange.fetch_ohlcv(symbol, timeframe="5m", since=since, limit=1000)
        if not batch:
            break
        rows += batch
        since = batch[-1][0] + 5 * 60 * 1000
    df = pd.DataFrame(rows, columns=["time", "open", "high", "low", "close", "volume"])
    df = df[df["time"] < end].drop_duplicates("time")
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    name = symbol.split("/")[0].lower()
    df.to_csv(f"{name}_5m.csv", index=False)
    print(symbol, len(df), "candles, expected 26208")