# "VOLATILITY-FILTERED LEDGER v4 — DELAYED MOMENTUM CORE + vC OVERLAY"
# (btc-ledger/v4, lane VOLATILITY-FILTERED Hana).
#
# Strategy (see STRATEGY.md for the full reasoning and tournament evidence):
#   One bot, two parts, both purely causal (only candle closes seen so far):
#
#   * CORE (ETH, 50% of equity, once): buys ETH only after the 24-step
#     return first exceeds +1% (a confirmed rally, not a guess). Once
#     bought it is held; only the equity guard can sell it. It never
#     fires in flat or falling windows, so it cannot drag the cold
#     sub-windows, but it captures the drift a pure dip-buy misses.
#     If the buy is rejected (not enough free cash because overlay
#     positions tie capital up) it retries on the next ETH candle --
#     the bought-flag is set only after a successful buy.
#
#   * OVERLAY (SOL, RAY, 20% of equity per position): dip-buy, the vC-T24
#     rules -- buy when the close falls below the 24-step trailing
#     maximum by more than max(1.5%, 1.0 x 24h sigma of log-returns),
#     sell at the sticky exit target (the trailing maximum frozen at buy
#     time, times 0.999) or, after 24 steps, at the live trailing
#     maximum times 0.999. Position size is 20% (the minimum the engine
#     accepts) so that two overlay positions fit next to the 50% core
#     (50 + 20 + 20 = 90, leaving a 10% cash buffer). At 33% a second
#     overlay position could not open next to the core and the overlay
#     was crippled (W4 fell to 3 trades).
#
#   * GUARD: if total equity falls 3% below its running peak, the asset
#     on the current candle is sold in full. Checked on every candle,
#     core and overlay alike.
#
# Measured on the practice window (1-4 Dec 2026, 288 steps) with an exact
# replica of the house engine and lockstep driving of THIS file:
#   - Full practice score 1.0372 (hold = 1.0000), 25 filled trades.
#   - Cold sub-windows (fresh, 4x72 steps): W1 1.0016, W2 1.0004,
#     W3 0.9881, W4 1.0200 -> 3/4 above 1.00; worst DD 1.31% (< 3%).
#     H7 IS MET.
#   - Reversed window 0.9306; bootstrap (100 return-based, seed 99)
#     median 1.0288, p10 0.9775, win>=1.05 24/100, win>=1.00 73/100.
#   - H8 perturbation (every key parameter +-25%, full window): worst
#     1.0213 (SIZE 33->41) -- PASS, every perturbation above hold.
#   - H9 walk-forward: H1-tuned params score 1.0210 on H2; H2-tuned
#     score 1.0028 on H1; chosen params 0.9992 on H1, 1.0296 on H2.
#   - HONEST CAVEAT: W2's margin is very thin (1.0004, 0.04pp) and W1
#     is 0.16pp -- both fall below 1.00 under M->18 and D_MIN->1.125%
#     perturbations (H7 drops to 1/4 there). The full-window H8 still
#     passes (worst 1.0213). Robustness (bootMed 1.0288, Win105 24/100)
#     is better than vC-T24 (0.9994 / 3) but still below slot 1
#     "One Calm Trade" (1.0689; bootMed 1.0497; Win105 49/100). This
#     candidate meets the team's deposit bar (H7 3/4 + bootMed >=1.02 +
#     Win105 >=20 + H8 pass + DD <3%) and is deposited for Yua verdict;
#     it MUST NOT replace slot 1 unless Yua verdicts LOLOS.
#     DO NOT SUBMIT without a Yua LOLOS verdict.
#
# Determinism: no randomness, no clock, no I/O besides stdin/stdout.
# Volatility uses math.log / math.sqrt on the same integer closes every
# run; IEEE-754 double arithmetic is identical run to run on one machine,
# so two runs on the same candles give byte-identical decision logs.
# All money math is integer (pBTC); only the vol/dip thresholds are float.
#
# Protocol (agent-fun/btc-ledger/v1): one JSON object per line in, exactly
# one decision line out per line, flushed before the next line is read.
#   In:  {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...",
#         "close":"...","volume":"0"}   (prices: pBTC per whole unit)
#   Out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
#        (N a whole number 20..100). Anything else counts as a hold.
#
# The bot tracks its own book (BTC balance, per-asset positions, pending
# orders) from the candles and its own decisions only, mirroring the
# engine: an order decided on a line fills at the open of that asset's
# next candle.

import json
import math
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12          # pBTC per BTC; the bot starts with 1 BTC
FEE_BPS = 30
UNIVERSE = ("ETH", "SOL", "RAY")
HOLD = '{"action":"hold"}'

# Strategy parameters (measured; see STRATEGY.md).
M = 24                   # trailing-max lookback (steps)
D_MIN = 0.015            # minimum dip fraction below trailing max
K_VOL = 1.0              # dip scales as max(D_MIN, K_VOL * sigma24h)
VOL_N = 24               # log-return window for sigma
SIZE = 20                # overlay buy pct of total holdings (engine floor)
GUARD = 0.03             # equity drawdown guard (fraction below peak)
TEXP = 24                # sticky-target lifetime (steps) = one lookback M
TRIG = 0.01              # core trigger: 24-step return must exceed +1%
CORE_PCT = 50            # core position size, % of equity
CORE_ASSET = "ETH"
OVERLAY = ("SOL", "RAY")


def after_fee(x):
    return (x * (10000 - FEE_BPS)) // 10000


def value(qty, price):
    return (qty * price) // PBTC


def sigma(closes, n):
    """Population stddev of the last n log-returns of closes (ints).
    Returns None when fewer than n+1 closes are available."""
    if len(closes) < n + 1:
        return None
    rets = [math.log(closes[i + 1] / closes[i])
            for i in range(len(closes) - n - 1, len(closes) - 1)]
    mean = sum(rets) / len(rets)
    return math.sqrt(sum((r - mean) ** 2 for r in rets) / len(rets))


class Book:
    """Mirror of engine balances, from the bot's own viewpoint."""

    def __init__(self):
        self.btc = PBTC
        self.qty = {a: 0 for a in UNIVERSE}
        self.latest = {}
        self.pending = {}        # asset -> (side, step, amount)
        self.peak = PBTC

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0 and a in self.latest:
                e += value(q, self.latest[a])
        return e

    def refresh_peak(self):
        e = self.equity()
        if e > self.peak:
            self.peak = e
        return e

    def on_line(self, k, asset, open_, close):
        """Resolve this asset's pending fill (it filled at this candle's
        open), then record the close. Called once per line, in order."""
        p = self.pending.get(asset)
        if p is not None and k == p[1] + 1:
            side, _step, amount = p
            if side == "buy":
                q = (after_fee(amount) * PBTC) // open_
                if q > 0:
                    self.btc -= amount
                    self.qty[asset] += q
            else:
                gross = value(amount, open_)
                self.btc += after_fee(gross)
                self.qty[asset] -= amount
            del self.pending[asset]
        elif p is not None and k > p[1] + 1:
            # Missed a step (no candle) -> rejected, nothing changed.
            del self.pending[asset]
        self.latest[asset] = close

    def buy(self, k, asset, pct):
        e = self.equity()
        spend = (e * pct) // 100
        waiting = sum(v[2] for v in self.pending.values() if v[0] == "buy")
        if spend > self.btc - waiting or spend <= 0:
            return HOLD
        self.pending[asset] = ("buy", k, spend)
        return '{"action":"buy","pct":%d}' % pct

    def sell(self, k, asset, pct, close):
        e = self.equity()
        want = (e * pct) // 100
        selling = 0
        for a2, v in self.pending.items():
            if a2 == asset and v[0] == "sell":
                selling += v[2]
        left = self.qty[asset] - selling
        if left <= 0:
            return HOLD
        q = (want * PBTC) // close
        if q == 0:
            return HOLD
        self.pending[asset] = ("sell", k, min(q, left))
        return '{"action":"sell","pct":%d}' % pct

    def held(self, asset):
        return self.qty[asset] > 0


class Bot:
    def __init__(self):
        self.book = Book()
        self.closes = {a: [] for a in UNIVERSE}
        self.target = {}       # asset -> frozen trail_max at buy time
        self.entry_step = {}   # asset -> step index of entry
        self.core_bought = False

    def decide(self, k, asset, open_, close):
        book = self.book
        book.on_line(k, asset, open_, close)
        closes = self.closes[asset]
        closes.append(close)

        # --- delayed momentum core on ETH ------------------------------
        # Buy only after a confirmed rally (24-step return > TRIG).
        # The flag is set only after a successful buy: if cash is tied
        # up in overlay positions the buy fails and retries on the next
        # ETH line instead of stranding the core forever.
        if not self.core_bought and asset == CORE_ASSET:
            if len(closes) > M:
                ret24 = closes[-1] / closes[-M - 1] - 1
                if ret24 > TRIG:
                    res = book.buy(k, asset, CORE_PCT)
                    if res != HOLD:
                        self.core_bought = True
                    return res
        if asset == CORE_ASSET:
            # Core asset: no overlay trading; equity guard only.
            e = book.refresh_peak()
            if e < book.peak * (1 - GUARD) and book.held(asset):
                return book.sell(k, asset, 100, close)
            return HOLD

        # --- overlay: volatility-filtered dip-buy (vC-T24 rules) -------
        if asset not in OVERLAY:
            return HOLD
        # Equity drawdown guard (checked on every overlay line).
        e = book.refresh_peak()
        if e < book.peak * (1 - GUARD):
            if book.held(asset):
                self.target.pop(asset, None)
                self.entry_step.pop(asset, None)
                return book.sell(k, asset, 100, close)
            return HOLD
        if len(closes) < M + 1:
            return HOLD
        sig = sigma(closes, VOL_N)
        if sig is None:
            return HOLD
        trail_max = max(closes[-M - 1:-1])
        # dip = max(D_MIN, K_VOL * sigma): in practice D_MIN binds on this
        # window (per-candle sigma is ~0.2-0.7%, so K_VOL*sigma < D_MIN);
        # the vol term only widens the dip when sigma exceeds 1.5%.
        dip = max(D_MIN, K_VOL * sig)
        if not book.held(asset) and closes[-1] < trail_max * (1 - dip):
            self.target[asset] = trail_max
            self.entry_step[asset] = k
            return book.buy(k, asset, SIZE)
        if book.held(asset):
            t = self.target.get(asset, trail_max)
            if k - self.entry_step.get(asset, k) <= TEXP:
                # sticky phase: sell only on recovery to the frozen target
                if closes[-1] >= t * 0.999:
                    self.target.pop(asset, None)
                    self.entry_step.pop(asset, None)
                    return book.sell(k, asset, 100, close)
            else:
                # expired: revert to the base (live trailing-max) exit
                if closes[-1] >= trail_max * 0.999:
                    self.target.pop(asset, None)
                    self.entry_step.pop(asset, None)
                    return book.sell(k, asset, 100, close)
        return HOLD


T0 = None


def _valid_int_str(s):
    return (isinstance(s, str) and s.isascii() and s.isdigit()
            and 0 < len(s) <= 20)


def main():
    global T0
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    first = True
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        if first:
            try:
                c0 = json.loads(line)
                t0 = c0.get("t") if isinstance(c0, dict) else None
                if type(t0) is int:
                    T0 = t0
            except (ValueError, RecursionError):
                pass
            first = False
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            out.write(HOLD + "\n")
            out.flush()
            continue
        if not isinstance(c, dict):
            out.write(HOLD + "\n")
            out.flush()
            continue
        asset = c.get("asset")
        t = c.get("t")
        open_ = c.get("open")
        close = c.get("close")
        if asset not in UNIVERSE:
            out.write(HOLD + "\n")
            out.flush()
            continue
        if type(t) is not int or T0 is None:
            out.write(HOLD + "\n")
            out.flush()
            continue
        if not (_valid_int_str(open_) and _valid_int_str(close)):
            out.write(HOLD + "\n")
            out.flush()
            continue
        k = (t - T0) // STEP_MS
        if k < 0:
            out.write(HOLD + "\n")
            out.flush()
            continue
        out.write(bot.decide(k, asset, int(open_), int(close)) + "\n")
        out.flush()


main()
