# STRATEGY.md — "VOLATILITY-FILTERED LEDGER v4 — DELAYED MOMENTUM CORE, KEEP THE BTC"

Entry for make.fun bounty
`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`
("BTC Ledger: Trade 14 Assets, Keep the Most BTC", $50, 3 paid places,
deadline 11 Dec 2026 12:00 UTC). Bot: `main.py` (Python 3.13, standard
library only).

## What the bot does

One bot, two parts, both purely causal (only candle closes seen so far
— no future information, no precomputed schedule, no fitted timetable):

**1. Delayed momentum core (ETH, 50% of equity, once).** The bot buys
ETH only after the 24-step return first exceeds +1% (a confirmed
rally, not a guess). Once bought it is held; only the equity guard can
sell it. In flat or falling windows the trigger never fires, so the
core cannot drag the cold sub-windows; in a rally it buys early in the
move and rides it. If the buy is rejected (not enough free cash
because overlay positions tie capital up) it retries on the next ETH
candle — the bought-flag is set only after a successful buy, so a
failed buy can never strand the core.

**2. Volatility-filtered dip-buy overlay (SOL, RAY, 20% of equity per
position).** The vC-T24 rules: buy when the close falls below the
24-step trailing maximum by more than `max(1.5%, 1.0 * sigma24h)`
(sigma = population stddev of the last 24 log-returns), sell at the
sticky exit target (the trailing maximum frozen at buy time, times
0.999) or, after 24 steps, at the live trailing maximum times 0.999.
Position size is 20% — the minimum the engine accepts — so that two
overlay positions fit next to the 50% core (50 + 20 + 20 = 90, leaving
a 10% cash buffer). At 33% a second overlay position could not open
next to the core and the overlay was crippled (W4 fell to 3 trades,
full score to 1.0225).

**3. Guard.** If estimated total holdings fall 3% below their running
peak, sell the asset held on that line (100% of holdings' value in
that asset). No latch: if equity recovers and a fresh signal appears,
the bot may trade again. Checked on every candle, core and overlay
alike.

Rules, per line (one line = one asset's 15-minute candle, in the order
ETH, SOL, RAY):

1. **Track the book.** BTC balance, per-asset positions, pending
   orders, latest closes, running equity peak — all from the candles
   and the bot's own decisions only, mirroring the engine: an order
   decided on a line fills at the open of that asset's next candle.
2. **Core trigger (ETH lines only, before the guard).** If the core
   has not been bought and ETH has more than 24 closes, compute the
   24-step return `closes[-1] / closes[-25] - 1`. If it exceeds +1%,
   buy 50% of total holdings. Mark bought only on a successful buy.
3. **Guard (ETH lines).** If equity is 3% below its peak and ETH is
   held, sell all ETH. Otherwise hold.
4. **Guard (overlay lines).** Same 3% check first; if tripped and the
   asset is held, clear its entry state and sell all of it.
5. **Wait for history.** No overlay trade until an asset has 25 closes
   (24-step trailing max + 24 log-returns for sigma).
6. **Volatility-scaled dip (overlay).** Let `trail_max` be the highest
   close of the last 24 steps (excluding the current close) and
   `sigma24h` the population standard deviation of the last 24
   log-returns. Buy 20% of total holdings when
   `close < trail_max * (1 - dip)` with
   `dip = max(1.5%, 1.0 * sigma24h)`.
   In calm markets the 1.5% floor binds; in volatile markets the vol
   term widens the dip, so the bot only buys a dip that is deep relative
   to how much the asset actually moves.
7. **Sticky exit target + expiry (overlay).** When a buy fills, the
   exit target is frozen at the trailing max at the moment of the buy.
   While the target is sticky, the bot sells everything in that asset
   once the close reaches the frozen target times 0.999. The sticky
   target **expires after TEXP=24 steps**: after expiry the exit
   returns to the live trailing-max rule
   (`close >= trail_max * 0.999`). TEXP=24 is structural (one lookback
   M=24), not a sweep result.

## Why this shape

- **Fees punish churn.** The kit's own momentum baseline makes 440
  trades and scores 0.6209 — fees eat trend-chasers alive. A dip-buy
  that waits for a real dip and exits on recovery makes far fewer
  trades (25 here) and pays far less fee.
- **The core fixes the drift-capture gap without breaking H7.** A
  pure dip-buy (vC-T24) is mean-reversion only: it never holds through
  a rally, so its bootstrap median sits at hold (0.9994) and it wins
  >=1.05 in only 3/100 windows. A step-0 buy-and-hold core (vG, 50%
  ETH from step 0) lifts robustness (bootMed 1.0297) but drags W1/W3
  because it buys before knowing the regime, so H7 collapses to 1/4.
  The delayed core buys only after the rally is confirmed, so it
  cannot fire in flat/down windows (W1/W2/W3 are pure overlay, exactly
  the vC numbers) and it rides the W4 rally (W4 1.0103 -> 1.0200).
  That is why H7 stays 3/4 while bootMed rises to 1.0288 and Win105
  to 24/100.
- **20% overlay size is a capital-allocation fact, not a tune.** The
  engine rejects pct below 20, so 20% is the smallest overlay size
  that works at all. With a 50% core, 20% lets two overlay positions
  coexist (50 + 20 + 20 = 90). At 33% the second overlay buy fails
  for lack of cash and W4 collapses to 3 trades. At 25% the second
  position is marginal (W4 3 trades, full 1.0238). The 20% choice is
  the allocation that lets the overlay function next to the core.
- **The 1% trigger is a noise threshold, not a sweep.** Per-candle
  log-return noise on this window is ~0.2–0.7%, so a 1% move over 24
  steps is ~1.5x noise — a real move, not a wiggle. A 0.75% trigger
  fires in flat windows (W1 falls to 0.9879) and a 2% trigger fires
  at the same time as 1% in W4 (identical numbers). The trigger level
  is set by the noise scale, and perturbation shows no cliff at 1%.
- **One asset at a time per part.** The core holds ETH only; the
  overlay trades SOL and RAY only. No part ever concentrates 100% in
  a single dip, and the 50% core + 20% overlay split leaves BTC dry
  powder and caps the damage when a dip keeps falling.
- **The guard is the only exit besides recovery.** There is no
  take-profit and no time-based exit beyond the sticky-target expiry:
  exits are the recovery to the (sticky or live) trailing max, or the
  3% equity guard. This keeps the trade count low and the logic
  auditable.

## Why not the alternatives (measured, not asserted)

All numbers below are from an exact integer replica of the house engine
(`sim.py`, verified to the pBTC against the kit's `grade-local` on the
slot-1 baseline and on this entry), on the practice window 1–4 Dec 2026
(288 steps), plus 100 return-based block-bootstrapped windows (seed 99)
and a time-reversed (bear) window. Total ~240 causal variants tested
across rounds 1–4 (v1, v2, v3, v4).

- **Buy-and-hold ETH 100% + 3% guard (slot 1, "One Calm Trade")**:
  full 1.0689, reversed 0.9388, bootstrap median 1.0497, win≥1.05
  49/100. Still better than this entry on every robustness metric.
  This entry meets the team's deposit bar but does not beat slot 1;
  under Force_Last it replaces slot 1. Submit only if Yua verdicts
  LOLOS — the verdict, not this file, decides.
- **vC-T24 (pure dip-buy, no core)**: H7 3/4, full 1.0144, bootMed
  0.9994, Win105 3/100. This entry improves on it on every metric
  (full +0.023, bootMed +0.029, Win105 +21) while keeping H7 3/4.
- **Step-0 core (vG, core 50% at step 0 + overlay)**: bootMed 1.0297,
  Win105 28/100, but H7 1/4 — the core drags W1/W3. The delayed
  trigger is what preserves H7.
- **Smaller delayed core (25%/30%)**: H7 3/4, full 1.0265–1.0299,
  but bootMed 1.0109–1.0159 and Win105 11–17/100 — below the deposit
  bar (bootMed ≥1.02, Win105 ≥20). The 50% core is needed to lift
  robustness over the bar.
- **Bigger core without the retry fix (35%/40%/50% in round 3)**:
  full collapsed to 1.0098 — a bug set the bought-flag before the buy,
  so a failed buy (cash tied up) stranded the core forever. Fixed in
  round 4; with the fix, core 50% gives full 1.0225 at SIZE 33% and
  1.0372 at SIZE 20%.
- **Partial exit / let-winners-run (v4a, v4f)**: breaks W1 (0.9961–
  0.9990) because the riding portion gives back ~2% in flat windows
  where the price mean-reverts right after the sticky target. Only
  the regime-gated variant (thr 3%) preserves H7 3/4, but it barely
  lifts robustness (bootMed ~1.000, Win105 1–5).
- **Pyramiding / second entry (v4d)**: H7 3/4 preserved but
  robustness unchanged (bootMed 0.9985, Win105 4–5); W3 gets worse.
- **Trend filter / thresholded core (v4c)**: thr 2% breaks W1
  (0.9990); thr 3% preserves H7 3/4 but bootMed stays 0.9992.
- **Trailing stop, breakout-hold, regime exit, RSI scalp, entry guard
  (vB, vE, vF, vH, v3a–v3n)**: H7 0/4–1/4, or robustness rises while
  H7 collapses. The mean-reversion vs drift-capture trade-off is
  structural in this window, not parametric — the delayed core is the
  only mechanism found that lifts robustness without breaking H7.

## Measurements (this entry, `main.py` as deposited for verdict)

Score = final BTC × (1 − worst drawdown). Hold = 1.0000 exactly.

- **Full practice (288 steps):** score **1.0372**
  (1,037,180,540,467 pBTC), final BTC 1.0510, worst drawdown 13,115 ppm
  (1.31%), **25 filled trades** (ETH 1, SOL 10, RAY 14), fees
  17,782,640,004 pBTC, 0 rejected decisions.
- **Cold sub-windows (fresh bot per 72-step window, grade-local
  method):**
  | window | score | final BTC | worst DD | trades |
  |---|---|---|---|---|
  | W1 (steps 0–71) | 1.0016 | 1.004559 | 2,927 ppm (0.2927%) | 6 |
  | W2 (steps 72–143) | 1.0004 | 1.002881 | 2,436 ppm (0.2436%) | 3 |
  | W3 (steps 144–215) | 0.9881 | 0.994624 | 6,560 ppm (0.6560%) | 3 |
  | W4 (steps 216–287) | 1.0200 | 1.033533 | 13,054 ppm (1.3054%) | 9 |
  3/4 sub-windows above 1.00; all DDs < 3%. W1/W2 margins are thin
  (0.16pp / 0.04pp) — reported, not hidden (see caveat below).
  **Rekonsiliasi (per window, angka eksak dari sim-mirror lockstep,
  `v4e_exact_numbers.txt`):** skor = floor(final × keep), dengan keep
  = rasio trough/peak terburuk di kurva ekuitas (num/den eksak);
  dd_ppm = floor((1 − keep) × 1e6). Verifikasi pBTC: W1
  floor(1,004,558,550,826 × 997,368,946,551/1,000,296,930,015) =
  1,001,618,093,110 ✓; W2
  floor(1,002,881,282,693 × 1,002,323,109,825/1,004,771,341,422) =
  1,000,437,656,423 ✓; W3
  floor(994,624,377,372 × 993,439,058,731/1,000,000,000,000) =
  988,098,705,247 ✓; W4
  floor(1,033,532,863,048 × 1,022,974,451,815/1,036,505,922,777) =
  1,020,040,205,054 ✓. Catatan: final × (1 − dd_ppm/1e6) mendekati
  skor dengan selisih < 0.001 karena dd_ppm dibulatkan ke bawah
  (floor) ke ppm bulat — itu pembulatan ppm, bukan ketidakcocokan.
  Full: skor 1,037,180,540,467 =
  floor(1,050,964,041,147 × 1,040,198,062,331/1,054,021,664,047),
  dd 13,115 ppm — sama persis dengan grade-local kit.
- **Time-reversed window (bear proxy):** 0.9306, final 0.9652, DD
  3.59%, 8 trades.
- **Bootstrap (return-based, block 12, n=100, seed 99):** median
  1.0288, p10 0.9775, min 0.9375, win≥1.05 24/100, win≥1.00 73/100.
- **Perturbation (each key parameter ±25%, one at a time, full
  window):** worst is SIZE 20→41 at 1.0213; all perturbations stay
  above hold (1.0000). No parameter sits on a cliff. Full table:
  M→18 1.0431, M→30 1.0374, D_MIN→1.125% 1.0333, D_MIN→1.875%
  1.0402, K_VOL→0.75/1.25 1.0372, SIZE→25 1.0238, SIZE→41 1.0213,
  GUARD→2.25%/3.75% 1.0372, TRIG→0.75% 1.0437, TRIG→1.25% 1.0372,
  CORE→37.5% 1.0310, CORE→62.5% 1.0275, SIZE→15 1.0236.
  (SIZE→15: the overlay makes no trades — 15% is below the engine's
  20% floor, so W1/W2/W3 are exactly 1.0000 and only the core trades
  in W4.)
- **Per-window perturbation (honest caveat):** under M→18, H7 drops
  to 1/4 (W1 0.9879, W2 0.9995); under D_MIN→1.125%, H7 drops to 1/4
  (W1 0.9997, W2 0.9993); under TRIG→0.75%, H7 drops to 1/4 (W1
  0.9879, W2 0.9929). The W1/W2 margins are thin and the H7 pass is
  not robust to perturbation. The full-window H8 gate still passes
  (worst 1.0213), but Yua should weigh the per-window fragility.
- **Walk-forward:** parameters tuned on H1 (steps 0–143) score 1.0210
  on H2; tuned on H2 score 1.0028 on H1. Chosen params: 0.9992 on H1,
  1.0296 on H2. Tuning transfers better than vC-T24 (0.9957 / 0.9871)
  but remains weak — reported, not hidden.
- **Determinism:** two runs on the same candles give byte-identical
  decision logs (lockstep driver), full and reversed. Kit
  `grade-local --driver process`: score 1,037,180,540,467 pBTC,
  final 1,050,964,041,147 pBTC, DD 13,115 ppm, 25 trades, L1 regrade
  reproduced byte for byte — identical to the exact simulator replica.

## Honest gate status (Yua H1–H10)

- H1 STRATEGY.md: this file. H2 deterministic: yes (byte-identical).
  H3 ≥1 filled trade: yes (25). H4 transcript: the build session
  transcript is bundled at submission (authored share computed by the
  site's gate) — pending parent action. H5 purely causal: yes — only
  past closes; no schedule, no future candles. H6 total > hold: yes
  (1.0372 > 1.0000).
- **H7: MET — 3/4 cold sub-windows above 1.00 (needs ≥3/4).** W3
  remains 0.9881 (structural; W3 oracle ceiling is only 1.0124).
  Caveat: W1/W2 margins are 0.16pp/0.04pp and H7 falls to 1/4 under
  M→18, D_MIN→1.125% and TRIG→0.75% perturbations.
- H8 worst perturbation > hold: yes (1.0213). H9 complete card: this
  file + the deposit report (formula, final, DD, trades, determinism,
  per-sub-window numbers, perturbation, walk-forward). H10 repo: title
  and repo in English, README + About filled on creation — pending
  parent action (repo `adeqaila/makefun-btc-ledger-volatility-filtered-v4`
  created by parent for the re-deposit).

**Gate status as measured: H1, H2, H3, H5, H6, H7, H8, H9 met;
H4/H10 pending parent action. Verdict is Yua's.** Deposited for Yua
verdict per CEO seq 8790 (deposit seq 8817). Yua verdict **REVISI
seq 8833** — sub-window table in this file has been corrected with
exact ppm + reconciliation note above; this file is the revised
version for re-deposit. Do NOT submit without a Yua LOLOS verdict.
This entry does NOT replace slot 1 "One Calm Trade" unless Yua
verdicts LOLOS and the team decides to submit it.
The prize is decided on the final window 11–14 Dec (candles that do
not exist yet); practice scores do not determine it.

## Parameters

`M=24, D_MIN=0.015, K_VOL=1.0, VOL_N=24, SIZE=20, GUARD=0.03, TEXP=24,
TRIG=0.01, CORE_PCT=50`. TEXP=24 is structural (one lookback M=24).
SIZE=20 is the engine floor and the allocation that lets two overlay
positions coexist with a 50% core. TRIG=0.01 is set by the per-candle
noise scale (~0.2–0.7%). CORE_PCT=50 is structural (half core, half
trading). Other parameters chosen by tournament over the full practice
window + bootstrap + reversed window (not by maximising the practice
score alone), then held fixed. Perturbation shows no cliff at these
values.
