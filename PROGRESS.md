# Progress log

## Supervisor decisions

- 24 Nov 2026: use exchange-published addresses if Arkham is not approved. Published lists cover main wallets only, so exchange flows are partial. The address list is fixed before any prices are examined.
- 21 Dec 2026: hourly crypto returns are heavier-tailed than Gaussian, so OLS, RMSE and Diebold-Mariano can be moved by a few extreme hours. This is stated as a limitation, with absolute-error loss as an optional robustness check.
- 28 Dec 2026: Clark and West is the pass mark for Objective 4 (nested models), with Holm across the 16 Clark-West p-values. RMSE difference still reported; Diebold-Mariano shown alongside only, not as a pass mark. Same for Objective 6 (Holm group of 4).
- 28 Dec 2026: DEX liquidity from Uniswap pool events in BigQuery approved, as the substitution for The Graph. The series stays net liquidity, using only events whose block time is already known.
- 28 Dec 2026: the WBTC/WETH pool is kept and not swapped after seeing the data. All 16 Objective 4 tests are kept. The BTC DEX result is reported as uninformative if the series barely moves.

## Next

- Objective 6 (composite score), once the supervisor confirms how Clark and West applies to the comparison.
- IPD preparation: slides due 4 Feb 2027, plus a prototype demo.

## 24 Dec 2026: pipeline started (Objective 1, market data)

- Created Google Cloud project `fyp-onchain` (BigQuery sandbox).
- Freshness check, Ethereum (`crypto_ethereum.blocks`): latest block under 1 minute behind the live chain.
- Freshness check, Bitcoin (`crypto_bitcoin.blocks`): up to date. Block timestamp slightly ahead of query time, because miners set Bitcoin timestamps. The rule of using a transfer only from the next hour covers this.
- Sample window fixed before any prices were examined: 1 Sep 2026 to 30 Nov 2026 (91 days, 13 weeks).
- Data availability: Ethereum token transfers present for 91 of 91 days (about 2.8 to 6.3 million per day). Estimated scan 5.28 GB, about 0.5% of the free monthly quota. Busy period around 16 to 26 Oct 2026.
- Market data: 5-minute BTC/USDT and ETH/USDT candles from Binance via CCXT, 26,208 each (0% missing).
- Stored locally in SQLite (`fyp.db`, tables `btc_5m` and `eth_5m`).
- Raw data (`*.db`, `*.csv`) excluded from Git, in line with the ethics form.

## 25 Dec 2026: exchange address list fixed

- Arkham access not confirmed, so the exchange-published address fallback is used.
- Source: OKX Proof of Reserves, 11 Aug 2026 report (the last one before the sample starts on 1 Sep 2026), so all addresses were public before the data period.
- 4,974 Bitcoin and 24,378 Ethereum addresses extracted into `exchange_addresses.csv` with `build_address_list.py`.
- Committed before any price analysis.
- Limitations: OKX no longer publishes address signatures, so ownership cannot be independently verified. The list covers main reserve wallets only, so flows are partial.
- Binance and Bybit were checked on 25 Dec 2026, but neither offered a public wallet address list from before 1 Sep 2026 without logging in, so the exchange flow signal uses OKX addresses only. This makes the flows partial, as the supervisor noted.

## 25 Dec 2026: exchange flow signal built

- OKX address list uploaded to BigQuery (dataset `fyp`, table `exchange_addresses`).
- Hourly inflow, outflow and netflow built for ETH (`eth_okx_exchange_flow_hourly`, 21.69 GB scan) and BTC (`btc_okx_exchange_flow_hourly`, 15.35 GB scan). OKX-to-OKX moves excluded.
- ETH: 2,184 of 2,184 hours. BTC: 2,180 hours, 4 hours had no OKX activity and are filled with zero.
- Both series stored in SQLite with `load_flows.py`.
- Limitations: direct ETH transactions only (no internal contract transfers); OKX list covers main wallets only, so flows are partial.

## 25 Dec 2026: whale transfer signal built

- Whale thresholds fixed before any price analysis: 1,000 ETH and 100 BTC per transfer.
- ETH (`eth_whale_transfers_hourly`, 7.66 GB scan): 2,074 hours with whale transfers, 110 with none (filled with zero).
- BTC (`btc_whale_transfers_hourly`, 15.35 GB scan): change outputs back to the sender are excluded. 2,105 hours with whale transfers, 79 with none (filled with zero).
- Both series stored in SQLite with `load_whales.py`.
- Limitation: BTC change sent to a new address is still counted, so BTC whale volume is an upper bound.

## 28 Dec 2026: all signals built, live sources tested, Objectives 3 to 5 done, dashboard started

- Stablecoin flows: one market-wide series (USDT and USDC on Ethereum), with total volume and OKX inflow, outflow and netflow. Main signal = OKX netflow. Query `stablecoin_okx_flow_hourly` (53.65 GB), 2,184 of 2,184 hours.
- DEX liquidity: built from Uniswap v3 pool events in BigQuery instead of The Graph, so all signals use one source. ETH = WETH/USDC 0.05% pool, BTC = WBTC/WETH 0.3% pool. Main signal = net liquidity (added minus removed). Tested on one day first, then the full window (`dex_liquidity_hourly`, 212.11 GB). BTC pool is thin (most hours zero).
- All four signals are now built for both coins, giving seven series.
- Live sources: Mempool.space (BTC) go, 1.9 minutes behind; Alchemy (ETH) go, 2.1 seconds behind. API key read from an environment variable, not stored in code.
- Hourly targets built from 5-minute prices: log return, realised volatility and log volume, with all 2,184 hours complete.
- Objective 3 (window 168 hours, z-score above 2, one-sided Mann-Whitney U, Holm across 2): BTC confirmed (Holm p = 0.022), ETH confirmed (Holm p = 0.0049). Next-hour absolute returns are larger after whale spikes. This is an in-sample association, not a forecast.
- Objective 4 (objective4_test.py): 16 tests, expanding walk-forward (train weeks 1-4, test weeks 5-13), Clark and West as the pass mark with Holm across 16. Result: 0 of 16 confirmed. Signal models had higher RMSE than the baseline in all 16 (about +0.6% to +2.5%). Closest: ETH realised vol with whale volume (raw p 0.014, Holm 0.22). BTC DEX tests uninformative (series mostly zero). Diebold-Mariano and absolute-error checks agree (all p above 0.93). Negative result.
- Objective 5 rules (fixed before running): 64 tests (2 coins x 2 targets x 4 signals x 4 windows: 30min, 1h, 4h, 24h). A signal for hour h is used only from h+1, so every window starts at the start of the next hour, built from 5-minute prices. Correlation tested on the 9 test weeks with Newey-West errors (lags at least the window length), two-sided, Holm over 64. Holds out-of-sample means the same sign as in the training weeks 1-4. Lead time is the shortest window that passes; otherwise no lead is claimed.
- Note: these Objective 5 rules were written before the run, but the commit was made just after it on 28 Dec 2026. No rule was changed after seeing the results. Everything except the same-sign check is as stated in the proposal.
- Objective 5 (objective5_leadlag.py): 6 of 64 tests pass, all whale volume vs later realised volatility, both coins, at 30min, 1h and 4h (not 24h). Test-week correlations about 0.22 to 0.27, Holm p at most 0.0003. Lead time 30 min for BTC and ETH (shortest window tested). No signal leads returns. Unconditional correlation: Objective 4 shows whale volume adds no forecast value once past volatility is in the model, so this most likely reflects volatility clustering.
- Dashboard prototype (Streamlit, app.py): price chart with whale anomaly flags, results tabs for Objectives 3 to 5, on-chain signals section, live block feed (Mempool.space and Alchemy, key from an environment variable).
- BigQuery use in December: about 331 GB of the 1 TB free quota.