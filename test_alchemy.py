import os
import requests
from datetime import datetime, timezone

url = f"https://eth-mainnet.g.alchemy.com/v2/{os.environ['ALCHEMY_KEY']}"
payload = {"jsonrpc": "2.0", "id": 1, "method": "eth_getBlockByNumber", "params": ["latest", False]}
block = requests.post(url, json=payload, timeout=10).json()["result"]

block_time = datetime.fromtimestamp(int(block["timestamp"], 16), tz=timezone.utc)
now = datetime.now(timezone.utc)
print("Latest ETH block number:", int(block["number"], 16))
print("Block time (UTC):", block_time)
print("Checked at (UTC):", now)
print("Seconds behind:", round((now - block_time).total_seconds(), 1))