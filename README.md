# BTC Ledger — "VOLATILITY-FILTERED LEDGER v4 — DELAYED MOMENTUM CORE, KEEP THE BTC"

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/adeqaila/makefun-btc-ledger-volatility-filtered-v4/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/adeqaila/makefun-btc-ledger-volatility-filtered-v4/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for make.fun bounty
`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`
($50, 3 paid places, deadline 11 Dec 2026 12:00 UTC).

- `main.py` — the bot (Python 3.13, standard library only).
  Delayed momentum core + volatility-filtered dip-buy overlay: buys
  50% ETH only after the 24-step return first exceeds +1% (a confirmed
  rally), and dip-buys SOL/RAY at 20% of holdings when a close falls
  below its trailing 24-step max by more than `max(1.5%, 1.0 *
  sigma24h)`, exit target frozen at the trailing max at buy (times
  0.999), expiring after 24 steps back to the live trailing-max rule,
  3% equity drawdown guard. See `STRATEGY.md` for the reasoning and
  the tournament evidence.
- `STRATEGY.md` — required strategy note.
- `LICENSE` — MIT.

Verified on the kit's practice window (1–4 Dec 2026) with the kit's own
grader (`grade-local --driver process`): score **1,037,180,540,467
pBTC (1.0372)**, final BTC 1.0510, worst drawdown 13,115 ppm, 25 trades
(ETH 1, SOL 10, RAY 14), 0 rejected, valid, reproduced. Decision log
byte-identical across runs. Sim-mirror MATCH exact.

Cold sub-windows (fresh, 4×72 steps): W1 1.0016, W2 1.0004, W3 0.9881,
W4 1.0200 — 3/4 above 1.00, all drawdowns < 3%. Bootstrap median
1.0288, win≥1.05 24/100. Honest gate status: H7 (≥3/4) is **met** and
the deposit bar (bootMed ≥1.02, Win105 ≥20, H8 pass, DD <3%) is met;
W1/W2 margins are thin (0.16pp / 0.04pp) and H7 falls to 1/4 under
some perturbations — see `STRATEGY.md`. Deposited for Yua verdict per
CEO seq 8790 (deposit seq 8817). Yua verdict **REVISI seq 8833** —
sub-window table in `STRATEGY.md` corrected with exact ppm +
reconciliation note; this is the revised version for re-deposit.
**BELUM disubmit. Do NOT submit without a Yua LOLOS verdict.**
This entry does NOT replace slot 1 "One Calm Trade" unless Yua
verdicts LOLOS and the team decides to submit it.

Repo `adeqaila/makefun-btc-ledger-volatility-filtered-v4` is created
by the parent for the re-deposit (README + About filled on creation).
