import requests
from datetime import datetime, timezone

base = "https://mempool.space/api"
height = requests.get(f"{base}/blocks/tip/height", timeout=10).text
tip_hash = requests.get(f"{base}/blocks/tip/hash", timeout=10).text
block = requests.get(f"{base}/block/{tip_hash}", timeout=10).json()

block_time = datetime.fromtimestamp(block["timestamp"], tz=timezone.utc)
now = datetime.now(timezone.utc)
print("Latest BTC block height:", height)
print("Block time (UTC):", block_time)
print("Checked at (UTC):", now)
print("Minutes behind:", round((now - block_time).total_seconds() / 60, 1))