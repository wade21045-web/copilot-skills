---
name: ashare-short-term-pullback-screen
description: >-
  Use when asked to pick a short-term (≤5 trading days) A-share to buy, e.g.
  "卖掉后买什么", "帮我选短线股": screens liquid A-shares for uptrend pullbacks to MA5/MA10
  using free public quotes; advice only, no trading.
---
# A股短线回踩选股

Adapted from GitHub: online0001/short-term-stock-picker (MA alignment idea) and shizl918/a-stock-short-term-skill (trend judgment). Both were reviewed as safe (read-only public data, no deletes, no outbound sends, no trading); neither fit directly, so this is an adapted method.

## Safety
- Read public quotes only (Sina list / Sina daily K-line / Tencent qt fallback). No account, key, or broker.
- Never delete files, send data out, or place orders. Write results only to a task work folder. Advice only; the user places orders.

## Steps
1. Universe: top 200 A-shares by turnover from Sina:
   `https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData?page=1&num=100&sort=amount&asc=0&node=hs_a` (and page=2), header `Referer: https://finance.sina.com.cn`.
   Exclude ST, 688/689 (STAR, needs permission), 8xx/4xx/9xx (BSE/B shares), price outside the user's budget range (default ¥10–50 for a 100-share lot), and any stock the user is currently selling. Flag 300/301 as ChiNext (needs permission).
2. Daily K-lines, 16 parallel workers:
   `https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol=sh600xxx&scale=240&ma=no&datalen=30` (same Referer).
   If the last bar is not today and the market is open, append the live price as today's bar. Fallback live quote: `https://qt.gtimg.cn/q=sz000063` (GBK; field 3 price, 4 prev close, 30 time, 32 % change).
3. Criteria (pullback in an uptrend, no chasing):
   - price > MA20, and MA20 above its value 5 trading days ago
   - 20-day return > 0 and ≤ 25%
   - price within 0–2% above MA5 or MA10
   - today's change between -2% and +3%
4. Rank by 20-day return, take the top 2–3, list a few runners-up.
5. For each: name, code, price, today's %, MA5/MA10/MA20, 20-day return; plan: limit buy (lower of price and MA5), stop loss (buy -5%, or close below MA10), take profit (+8%), time stop 5 trading days, cost for 100 shares incl. the ¥5 minimum commission. Note risks (e.g. MA10 stop very close, big recent swings).
6. State data timestamps (Beijing and user's local time). If data fails, say so; never invent figures.

## Notes
- A-shares are T+1; sale proceeds are usable for buying the same day.
- Eastmoney industry endpoints are flaky; skip sector if unavailable.
