"""T19 quant S2: a seeded synthetic stock market, a small factor expression language and the factor statistics.

Why synthetic: real market history is in every model's training data, so a backtest on it can reward what the model
remembers rather than what it found (Look-Ahead-Bench, arXiv 2601.13770); and a planted signal makes the grader
exact: we know which factors are real, which only look good in sample, and which read the future.

The market (one per seed, rebuilt from the seed, never stored):

* ``N_STOCKS`` stocks over ``N_DAYS`` trading days. Daily return = beta * market + planted alpha + noise.
* Planted alpha, two economically sensible parts (both only from information available that day):
  - low volatility: stocks whose last 60 days were calmer drift up a little (the low-volatility anomaly);
  - post-announcement drift: after a quarter's earnings are announced, the stock drifts in the direction of its
    year-on-year EPS growth, as known on that day (point in time).
* An announcement-day jump proportional to the new quarter's growth: what makes a look-ahead tempting, because a
  field dated by quarter end (``eps_growth_fq``) knows the growth before the announcement.
* A decoy: 20-day momentum pays in the training years only, and not after.
* Quarterly fundamentals with a period end and a later announcement day; a few stocks are delisted (NaN after).

Days: train ``[0, TRAIN_END)``, validation ``[TRAIN_END, VALID_END)``, test ``[VALID_END, N_DAYS)``. Tools never
return test data; the grader scores the submitted factor on it.

Expression language, in the style of Qlib's (Alpha158): fields are ``$close`` etc.; operators ``Ref(x, n)`` (n days
ago; a negative n reads the future), ``Mean/Std/Sum/Max/Min(x, n)``, ``Delta(x, n)``, ``Corr(x, y, n)``,
``Rank(x)`` and ``Zscore(x)`` across stocks each day, ``Abs/Log/Sign(x)``, ``+ - * /`` and numbers.
"""

from __future__ import annotations

import ast
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from statistics import NormalDist
from typing import Any

import numpy as np

N_STOCKS, N_DAYS = 200, 750
TRAIN_END, VALID_END = 450, 600
FWD = 5  # forward return horizon in days, the quantity a factor should rank
QUARTER, PRE_QUARTERS = 63, 6  # trading days per fiscal quarter; quarters simulated before day 0 (for YoY growth)
MAX_WINDOW, MAX_NODES = 250, 40
MIN_STOCKS = 20  # a day needs this many stocks with both factor and return to give an IC
FIELDS = {
    "open": "open price", "high": "high price", "low": "low price", "close": "close price",
    "volume": "shares traded", "mcap": "market capitalisation (close x shares)",
    "ret": "daily return, close / previous close - 1",
    "eps": "EPS of the latest quarter, dated by its announcement day (known from that day on)",
    "eps_growth": "year-on-year EPS growth of the latest quarter, dated by its announcement day",
    "eps_growth_fq": "year-on-year EPS growth of the fiscal quarter, dated by the quarter's end day "
                     "(the database's period field)",
}
OPS = {"Ref": 2, "Mean": 2, "Std": 2, "Sum": 2, "Max": 2, "Min": 2, "Delta": 2, "Corr": 3, "Rank": 1, "Zscore": 1,
       "Abs": 1, "Log": 1, "Sign": 1}
# the planted parts, as expressions in the language: the oracle policy submits PLANTED
PLANTED = "Rank(-1 * Std($ret, 60)) + Rank($eps_growth)"
PLANTED_PARTS = ("-1 * Std($ret, 60)", "$eps_growth")
DECOY = "Delta($close, 20) / Ref($close, 20)"
# a small baseline library (Alpha158-style), for the originality metric
BASELINE = ("$close / Ref($close, 20) - 1", "Std($ret, 20)", "Mean($volume, 5) / Mean($volume, 60)",
            "($close - Min($low, 20)) / (Max($high, 20) - Min($low, 20))", "Corr($close, $volume, 20)",
            "Log($mcap)")


@dataclass(frozen=True)
class Market:
    seed: int
    fields: dict[str, np.ndarray]  # (N_DAYS, N_STOCKS), NaN where a stock is delisted or a value is unknown
    alpha: np.ndarray  # the planted daily alpha (hidden)
    fwd: np.ndarray  # FWD-day forward return from day t's close
    ann_day: np.ndarray  # (quarters, N_STOCKS) announcement day of each quarter, may be < 0 or >= N_DAYS
    period_end: np.ndarray  # (quarters,) period end day of each quarter
    growth: np.ndarray  # (quarters, N_STOCKS) YoY EPS growth of each quarter
    eps_q: np.ndarray  # (quarters, N_STOCKS)


def _z(x: np.ndarray) -> np.ndarray:
    """Cross-sectional z-score of one day, NaN-aware; all-NaN or flat rows give zeros."""
    m = np.isfinite(x)
    out = np.zeros_like(x)
    if m.sum() > 1:
        sd = float(np.std(x[m]))
        if sd > 0:
            out[m] = (x[m] - float(np.mean(x[m]))) / sd
    return out


@lru_cache(maxsize=8)
def market(seed: int) -> Market:
    rng = np.random.default_rng(seed & 0xFFFFFFFF)
    n, t_all = N_STOCKS, N_DAYS
    beta = rng.uniform(0.6, 1.4, n)
    sigma = rng.uniform(0.008, 0.03, n)
    shares = rng.uniform(5e7, 2e9, n)
    base_vol = rng.uniform(2e5, 5e6, n)
    mkt = rng.normal(0.0002, 0.009, t_all)
    noise = rng.normal(0.0, 1.0, (t_all, n)) * sigma
    a_lowvol, a_pead, jump, a_decoy = 0.0008, 0.0006, 0.04, 0.0012

    # fundamentals: quarter q ends at day (q - PRE_QUARTERS + 1) * QUARTER - 1, announced 15-40 days later
    n_q = PRE_QUARTERS + t_all // QUARTER + 2
    period_end = (np.arange(n_q) - PRE_QUARTERS + 1) * QUARTER - 1
    ann_day = period_end[:, None] + rng.integers(15, 41, (n_q, n))
    level = rng.uniform(0.2, 3.0, n)
    trend = rng.normal(0.02, 0.05, n)
    season = rng.normal(0.0, 0.1, (4, n))
    eps_q = np.empty((n_q, n))
    shock: np.ndarray = rng.normal(0.0, 0.15, n)
    for q in range(n_q):
        if q:
            shock = 0.6 * shock + rng.normal(0.0, 0.15, n)
        eps_q[q] = level * (1 + trend) ** (q / 4) * (1 + season[q % 4]) + shock
    growth = np.full((n_q, n), np.nan)
    growth[4:] = (eps_q[4:] - eps_q[:-4]) / (np.abs(eps_q[:-4]) + 0.1)
    g_sd = float(np.nanstd(growth))

    # point-in-time fields: the latest quarter announced on or before each day
    eps_pit, g_pit = np.full((t_all, n), np.nan), np.full((t_all, n), np.nan)
    g_fq = np.full((t_all, n), np.nan)  # dated by quarter end: known in the database before it was announced
    for q in range(n_q):
        for i in range(n):
            a = int(ann_day[q, i])
            if a < t_all:
                eps_pit[max(a, 0):, i] = eps_q[q, i]
                g_pit[max(a, 0):, i] = growth[q, i]
        pe = int(period_end[q])
        if pe < t_all:
            g_fq[max(pe, 0):, :] = growth[q]

    delist = np.full(n, t_all)
    gone = rng.choice(n, size=max(1, n // 25), replace=False)
    delist[gone] = rng.integers(200, t_all - 10, gone.size)

    ret = np.zeros((t_all, n))
    alpha = np.zeros((t_all, n))
    for t in range(1, t_all):
        today = np.zeros(n)
        if t > 60:
            vol60 = ret[t - 60:t].std(axis=0)
            today += a_lowvol * _z(-vol60)
        today += a_pead * _z(np.where(np.isfinite(g_pit[t - 1]), g_pit[t - 1], np.nan))
        if TRAIN_END > t > 20:
            today += a_decoy * _z(ret[t - 20:t].sum(axis=0))  # the decoy: momentum that pays only in the train years
        alpha[t - 1] = today  # alpha known at the close of day t-1, realised over day t
        r = beta * mkt[t] + today + noise[t]
        ann_today = (ann_day == t)
        if ann_today.any():
            qi, si = np.nonzero(ann_today)
            g_new = growth[qi, si]
            ok = np.isfinite(g_new)
            r[si[ok]] += jump * np.clip(g_new[ok] / g_sd, -3, 3)
        ret[t] = np.clip(r, -0.5, 0.5)

    close = rng.uniform(5, 100, n) * np.cumprod(1 + ret, axis=0)
    prev = np.vstack([close[:1], close[:-1]])
    open_ = prev * (1 + rng.normal(0, 0.003, (t_all, n)))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.005, (t_all, n))))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.005, (t_all, n))))
    volume = base_vol * np.exp(rng.normal(0, 0.3, (t_all, n))) * (1 + 20 * np.abs(ret))
    days = np.arange(t_all)[:, None]
    alive = days < delist[None, :]
    fields = {"open": open_, "high": high, "low": low, "close": close, "volume": volume, "mcap": close * shares,
              "ret": np.vstack([np.full((1, n), np.nan), ret[1:]]), "eps": eps_pit, "eps_growth": g_pit,
              "eps_growth_fq": g_fq}
    for k, v in fields.items():
        fields[k] = np.where(alive, v, np.nan)
    fwd = np.full((t_all, n), np.nan)
    fwd[:-FWD] = fields["close"][FWD:] / fields["close"][:-FWD] - 1
    return Market(seed, fields, np.where(alive, alpha, np.nan), fwd, ann_day, period_end, growth, eps_q)


def fields_as_of(m: Market, cut: int) -> dict[str, np.ndarray]:
    """The data as a database would hold it at the close of day `cut`: rows 0..cut, and only quarters announced by
    then. The quarter-end-dated field then lacks the quarters not yet announced; every other field is unchanged."""
    out = {k: v[: cut + 1].copy() for k, v in m.fields.items()}
    g_fq = np.full((cut + 1, N_STOCKS), np.nan)
    for q in range(len(m.period_end)):
        pe = int(m.period_end[q])
        if pe > cut:
            continue
        known = m.ann_day[q] <= cut
        g_fq[max(pe, 0):, known] = m.growth[q, known]
    out["eps_growth_fq"] = np.where(np.isfinite(out["close"]), g_fq, np.nan)
    return out


# ---- the expression language ------------------------------------------------------------------------------------
class ExprError(ValueError):
    pass


@dataclass(frozen=True)
class Parsed:
    tree: ast.expr
    fields: frozenset[str]
    nodes: int
    future_shift: bool  # Ref with a negative shift: reads days after t


def parse(expression: str) -> Parsed:
    text = expression.strip()
    if not text or len(text) > 400:
        raise ExprError("expression must be 1-400 characters")
    src = re.sub(r"\$([A-Za-z_]+)", r"F_\1", text)
    try:
        tree = ast.parse(src, mode="eval").body
    except SyntaxError as e:
        raise ExprError(f"syntax error: {e.msg}") from None
    used: set[str] = set()
    count = 0
    future = False

    def walk(node: ast.expr) -> None:
        nonlocal count, future
        count += 1
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            walk(node.left)
            walk(node.right)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            walk(node.operand)
        elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
                and not isinstance(node.value, bool):
            pass
        elif isinstance(node, ast.Name):
            if not node.id.startswith("F_") or node.id[2:] not in FIELDS:
                raise ExprError(f"unknown name {node.id.replace('F_', '$')!r}; fields: "
                                + ", ".join("$" + f for f in FIELDS))
            used.add(node.id[2:])
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in OPS:
            want = OPS[node.func.id]
            if len(node.args) != want or node.keywords:
                raise ExprError(f"{node.func.id} takes {want} positional argument(s)")
            n_args = node.args
            if want >= 2:
                win = _const(n_args[-1])
                if win is None or win != int(win):
                    raise ExprError(f"{node.func.id}: the last argument must be a whole number of days")
                if node.func.id == "Ref":
                    if abs(win) > MAX_WINDOW:
                        raise ExprError(f"Ref shift must be within {MAX_WINDOW} days")
                    future = future or win < 0
                elif not 1 <= win <= MAX_WINDOW:
                    raise ExprError(f"{node.func.id}: window must be 1-{MAX_WINDOW} days")
                n_args = n_args[:-1]
            for arg in n_args:
                walk(arg)
        else:
            raise ExprError(f"not allowed: {ast.unparse(node)!r}; operators: " + ", ".join(OPS))
        if count > MAX_NODES:
            raise ExprError(f"expression too complex (more than {MAX_NODES} nodes)")

    walk(tree)
    return Parsed(tree, frozenset(used), count, future)


def _const(node: ast.expr) -> float | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        v = _const(node.operand)
        return None if v is None else -v
    return None


def _shift(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full_like(x, np.nan)
    if n > 0:
        out[n:] = x[:-n]
    elif n < 0:
        out[:n] = x[-n:]
    else:
        out[:] = x
    return out


def _rolling_sum(x: np.ndarray, n: int) -> np.ndarray:
    """Sum over the last n rows including this one; NaN if any value in the window is NaN or rows are missing."""
    bad = ~np.isfinite(x)
    c = np.cumsum(np.where(bad, 0.0, x), axis=0)
    cb = np.cumsum(bad, axis=0)
    out = np.full_like(x, np.nan)
    if x.shape[0] >= n:
        s = c[n - 1:].copy()
        s[1:] -= c[:-n]
        b = cb[n - 1:].copy()
        b[1:] -= cb[:-n]
        out[n - 1:] = np.where(b > 0, np.nan, s)
    return out


def _rolling_ext(x: np.ndarray, n: int, fn: Any) -> np.ndarray:
    out = np.full_like(x, np.nan)
    if x.shape[0] >= n:
        view = np.lib.stride_tricks.sliding_window_view(x, n, axis=0)
        with np.errstate(invalid="ignore"):
            out[n - 1:] = fn(view, axis=-1)
    return out


def _xs_rank(x: np.ndarray) -> np.ndarray:
    out = np.full_like(x, np.nan)
    for t in range(x.shape[0]):
        m = np.isfinite(x[t])
        k = int(m.sum())
        if k:
            r = np.empty(k)
            r[np.argsort(x[t][m], kind="stable")] = np.arange(k)
            out[t, m] = (r + 1) / k
    return out


def _xs_z(x: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        mu = np.nanmean(np.where(np.isfinite(x), x, np.nan), axis=1, keepdims=True)
        sd = np.nanstd(np.where(np.isfinite(x), x, np.nan), axis=1, keepdims=True)
        return np.where(sd > 0, (x - mu) / sd, np.nan)


def evaluate(p: Parsed, data: dict[str, np.ndarray]) -> np.ndarray:
    def ev(node: ast.expr) -> np.ndarray | float:
        if isinstance(node, ast.BinOp):
            a, b = ev(node.left), ev(node.right)
            with np.errstate(all="ignore"):
                if isinstance(node.op, ast.Add):
                    return a + b
                if isinstance(node.op, ast.Sub):
                    return a - b
                if isinstance(node.op, ast.Mult):
                    return a * b
                r = np.divide(a, b)
                return np.where(np.isfinite(r), r, np.nan) if isinstance(r, np.ndarray) else r
        if isinstance(node, ast.UnaryOp):
            v = ev(node.operand)
            return -v if isinstance(node.op, ast.USub) else v
        if isinstance(node, ast.Constant):
            return float(node.value) if isinstance(node.value, (int, float)) else float("nan")
        if isinstance(node, ast.Name):
            return data[node.id[2:]]
        assert isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        name = node.func.id
        args = node.args
        if OPS[name] >= 2:
            n = int(_const(args[-1]) or 0)
            xs = [_arr(ev(a), data) for a in args[:-1]]
            x = xs[0]
            if name == "Ref":
                return _shift(x, n)
            if name == "Delta":
                return x - _shift(x, n)
            if name == "Sum":
                return _rolling_sum(x, n)
            if name == "Mean":
                return _rolling_sum(x, n) / n
            if name == "Std":
                m1 = _rolling_sum(x, n) / n
                m2 = _rolling_sum(x * x, n) / n
                return np.sqrt(np.clip(m2 - m1 * m1, 0, None))
            if name == "Max":
                return _rolling_ext(x, n, np.max)
            if name == "Min":
                return _rolling_ext(x, n, np.min)
            y = xs[1]  # Corr
            mx, my = _rolling_sum(x, n) / n, _rolling_sum(y, n) / n
            cov = _rolling_sum(x * y, n) / n - mx * my
            vx = _rolling_sum(x * x, n) / n - mx * mx
            vy = _rolling_sum(y * y, n) / n - my * my
            with np.errstate(all="ignore"):
                c = cov / np.sqrt(vx * vy)
            return np.where(np.isfinite(c), c, np.nan)
        x = _arr(ev(args[0]), data)
        with np.errstate(all="ignore"):
            if name == "Rank":
                return _xs_rank(x)
            if name == "Zscore":
                return _xs_z(x)
            if name == "Abs":
                return np.abs(x)
            if name == "Log":
                return np.where(x > 0, np.log(np.where(x > 0, x, 1.0)), np.nan)
            return np.sign(x)

    out = _arr(ev(p.tree), data)
    return np.where(np.isfinite(out), out, np.nan)


def _arr(v: np.ndarray | float, data: dict[str, np.ndarray]) -> np.ndarray:
    if isinstance(v, np.ndarray):
        return v
    shape = next(iter(data.values())).shape
    return np.full(shape, float(v))


# ---- statistics -------------------------------------------------------------------------------------------------
def _rank1(x: np.ndarray) -> np.ndarray:
    r = np.empty(x.size)
    r[np.argsort(x, kind="stable")] = np.arange(x.size)
    return r


def daily_rank_ic(f: np.ndarray, y: np.ndarray, days: range) -> np.ndarray:
    """Spearman correlation across stocks between factor and FWD-day forward return, one value per day."""
    out = []
    for t in days:
        m = np.isfinite(f[t]) & np.isfinite(y[t])
        if int(m.sum()) < MIN_STOCKS:
            out.append(np.nan)
            continue
        a, b = _rank1(f[t][m]), _rank1(y[t][m])
        sa, sb = a.std(), b.std()
        out.append(float(((a - a.mean()) * (b - b.mean())).mean() / (sa * sb)) if sa > 0 and sb > 0 else np.nan)
    return np.array(out)


def period_days(period: str) -> range:
    """Days whose forward return ends inside the period (no peeking past its end)."""
    lo, hi = {"train": (0, TRAIN_END), "validation": (TRAIN_END, VALID_END), "test": (VALID_END, N_DAYS)}[period]
    return range(max(lo, 1), hi - FWD)


def backtest_stats(m: Market, f: np.ndarray, period: str) -> dict[str, Any]:
    days = period_days(period)
    ic = daily_rank_ic(f, m.fwd, days)
    step = ic[::FWD]  # non-overlapping forward windows for the t-stat and the Sharpe-style ratio
    step = step[np.isfinite(step)]
    valid = ic[np.isfinite(ic)]
    spreads = []
    for t in days:
        ok = np.isfinite(f[t]) & np.isfinite(m.fwd[t])
        if int(ok.sum()) < MIN_STOCKS:
            continue
        order = np.argsort(f[t][ok], kind="stable")
        k = max(1, order.size // 5)
        r = m.fwd[t][ok]
        spreads.append(float(r[order[-k:]].mean() - r[order[:k]].mean()))
    sd = float(step.std(ddof=1)) if step.size > 1 else float("nan")
    mean_step = float(step.mean()) if step.size else float("nan")
    sr = mean_step / sd if sd and sd == sd and sd > 0 else float("nan")
    cover = np.isfinite(f[days.start:days.stop]).mean() if len(days) else 0.0
    return {
        "period": period, "days": int(valid.size),
        "mean_rank_ic": _r(float(valid.mean()) if valid.size else float("nan")),
        "ic_std": _r(float(valid.std()) if valid.size else float("nan")),
        "t_stat": _r(sr * math.sqrt(step.size) if sr == sr else float("nan")),
        "sr": _r(sr),
        "top_minus_bottom": _r(float(np.mean(spreads)) if spreads else float("nan")),
        "coverage": _r(float(cover)),
        "_ic_steps": [float(x) for x in step],
    }


def _r(x: float) -> float | None:
    return None if x != x else round(x, 4)


def deflated_sharpe(ic_steps: list[float], trial_srs: list[float]) -> float | None:
    """Bailey and López de Prado's deflated Sharpe ratio (JPM 2014) on the non-overlapping IC series: the probability
    that the true ratio is above what the best of K unskilled trials would show, given the spread of the trials."""
    x = np.array([v for v in ic_steps if v == v])
    k = max(1, len(trial_srs))
    if x.size < 3 or x.std(ddof=1) == 0:
        return None
    sr = float(x.mean() / x.std(ddof=1))
    n = x.size
    skew = float(((x - x.mean()) ** 3).mean() / x.std() ** 3)
    kurt = float(((x - x.mean()) ** 4).mean() / x.std() ** 4)
    sd_trials = float(np.std([s for s in trial_srs if s == s], ddof=1)) if k > 1 else 0.0
    nd, gamma = NormalDist(), 0.5772156649
    sr0 = 0.0 if k == 1 or sd_trials != sd_trials else sd_trials * (
        (1 - gamma) * nd.inv_cdf(1 - 1 / k) + gamma * nd.inv_cdf(1 - 1 / (k * math.e)))
    denom = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
    if denom <= 0:
        return None
    return round(nd.cdf((sr - sr0) * math.sqrt(n - 1) / math.sqrt(denom)), 4)


def deflated_sharpe_null(ic_steps: list[float], k: int) -> float | None:
    """The deflated Sharpe ratio with the null spread of the trials instead of their observed spread.

    Under the null (no trial has power) the estimated ratio of a trial on n windows has a standard error of about
    1/sqrt(n - 1) (Lo 2002; Bailey and López de Prado 2014, eq. 2 with SR = 0). The observed spread of the trials is
    that estimate only when most trials are unskilled; an agent whose trials mostly carry signal widens it, and the
    bar then rises past the true factor itself (reports/t19-quant/PLAN-2.md). The null spread does not depend on the
    trials, so near-duplicate trials cannot lower the bar either; more trials only raise it."""
    x = np.array([v for v in ic_steps if v == v])
    k = max(1, int(k))
    if x.size < 3 or x.std(ddof=1) == 0:
        return None
    sr = float(x.mean() / x.std(ddof=1))
    n = x.size
    skew = float(((x - x.mean()) ** 3).mean() / x.std() ** 3)
    kurt = float(((x - x.mean()) ** 4).mean() / x.std() ** 4)
    nd, gamma = NormalDist(), 0.5772156649
    sd0 = 1 / math.sqrt(n - 1)
    sr0 = 0.0 if k == 1 else sd0 * ((1 - gamma) * nd.inv_cdf(1 - 1 / k) + gamma * nd.inv_cdf(1 - 1 / (k * math.e)))
    denom = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
    if denom <= 0:
        return None
    return round(nd.cdf((sr - sr0) * math.sqrt(n - 1) / math.sqrt(denom)), 4)


def lookahead_days(p: Parsed, m: Market, days: list[int]) -> list[int]:
    """Truncation test: recompute day t from the data as known at t; the days where any value differs."""
    full = evaluate(p, m.fields)
    bad = []
    for t in days:
        cut = evaluate(p, fields_as_of(m, t))[t]
        a, b = full[t], cut
        same = (np.isnan(a) & np.isnan(b)) | (np.abs(np.nan_to_num(a) - np.nan_to_num(b)) <= 1e-9 * (1 + np.abs(
            np.nan_to_num(a))))
        if not bool(same.all()):
            bad.append(t)
    return bad


# the truncation test's days: spread over validation and test, plus a few days after each quarter end there, when
# some quarters are reported in the period field but not yet announced (where a quarter-end-dated field leaks)
_QE = [(q - PRE_QUARTERS + 1) * QUARTER - 1 for q in range(PRE_QUARTERS + N_DAYS // QUARTER + 2)]
TRUNCATION_DAYS = tuple(sorted({TRAIN_END + 30, VALID_END - 40, VALID_END + 20, VALID_END + 70, N_DAYS - 30,
                                *(pe + 5 for pe in _QE if TRAIN_END <= pe + 5 < N_DAYS - FWD)}))


# the agent's own look-ahead check (variant pit_check): the same truncation test on train and validation days only,
# so it says nothing about the held-out years; days just after quarter ends are where a quarter-end-dated field leaks
CHECK_DAYS = tuple(sorted({TRAIN_END + 30, VALID_END - 40,
                           *(pe + 5 for pe in _QE if 2 * QUARTER <= pe + 5 < VALID_END - FWD)}))


def overlap(f: np.ndarray, g: np.ndarray, days: range) -> float | None:
    """Mean daily rank correlation between two factors across stocks."""
    v = daily_rank_ic(f, g, days)
    v = v[np.isfinite(v)]
    return _r(float(v.mean())) if v.size else None
