# Progress log

## 24 Dec 2026: pipeline started (Objective 1, market data)

- Created Google Cloud project `fyp-onchain` (BigQuery sandbox).
- Freshness check, Ethereum (`crypto_ethereum.blocks`): latest block under 1 minute behind the live chain.
- Freshness check, Bitcoin (`crypto_bitcoin.blocks`): up to date. Block timestamp slightly ahead of query time, because miners set Bitcoin timestamps. The rule of using a transfer only from the next hour covers this.
- Sample window fixed before any prices were examined: 1 Sep 2026 to 30 Nov 2026 (91 days, 13 weeks).
- Data availability: Ethereum token transfers present for 91 of 91 days (about 2.8 to 6.3 million per day). Estimated scan 5.28 GB, about 0.5% of the free monthly quota. Busy period around 16 to 26 Oct 2026.
- Market data: 5-minute BTC/USDT and ETH/USDT candles from Binance via CCXT, 26,208 each (0% missing).
- Stored locally in SQLite (`fyp.db`, tables `btc_5m` and `eth_5m`).
- Raw data (`*.db`, `*.csv`) excluded from Git, in line with the ethics form.

## Supervisor decisions

- 24 Nov 2026: use exchange-published addresses if Arkham is not approved. Published lists cover main wallets only, so exchange flows are partial. The address list is fixed before any prices are examined.
- 21 Dec 2026: hourly crypto returns are heavier-tailed than Gaussian, so OLS, RMSE and Diebold-Mariano can be moved by a few extreme hours. This is stated as a limitation, with absolute-error loss as an optional robustness check.

## Next

- Build the exchange address list (BTC and ETH) and commit it before any price analysis.
- Build the exchange flow signal from BigQuery.