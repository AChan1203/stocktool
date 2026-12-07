# -*- coding: utf-8 -*-
"""回测与概率推演引擎（纯 numpy/pandas，无前视偏差：信号只依赖日期）"""
import math
import datetime as dt

import numpy as np
import pandas as pd

import mystic

METHODS = [("s_ic", "易经卦象"), ("s_as", "西洋占星"), ("s_ta", "塔罗牌阵"), ("s_ly", "六爻纳甲")]
SIG_COLS = ["s_ic", "s_as", "s_ta", "s_ly", "hex_id", "moon_sign", "card_id", "merc_rx"]
N_METHODS = len(METHODS)


def norm_weights(weights):
    """权重归一化；兼容旧的三元组（六爻缺省为 1）"""
    w = [max(0.0, float(x)) for x in weights][:N_METHODS]
    w += [1.0] * (N_METHODS - len(w))
    w = np.array(w, dtype=float)
    if w.sum() == 0:
        w = np.ones(N_METHODS)
    return w / w.sum()


def compute_signals(dates, code, hb, progress=None):
    rows = []
    n = len(dates)
    for i, ts in enumerate(dates):
        d = ts.date() if hasattr(ts, "date") else ts
        rows.append(mystic.signal_vector(d, code, hb))
        if progress and (i % 100 == 0 or i == n - 1):
            progress(i + 1, n)
    return pd.DataFrame(rows, columns=SIG_COLS, index=range(n))


def combine(sig, weights):
    w = norm_weights(weights)
    return sum(sig[col].values * w[k] for k, (col, _) in enumerate(METHODS))


# ─────────────── 逻辑回归 (L2, Newton) ───────────────
def _sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def fit_logit(X, y, lam=5.0, iters=30):
    X1 = np.hstack([np.ones((len(X), 1)), X])
    w = np.zeros(X1.shape[1])
    R = np.eye(X1.shape[1]) * lam
    R[0, 0] = 0
    for _ in range(iters):
        p = _sigmoid(X1 @ w)
        g = X1.T @ (p - y) + R @ w
        H = (X1 * (p * (1 - p))[:, None]).T @ X1 + R
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def predict_logit(w, X):
    return _sigmoid(np.hstack([np.ones((len(X), 1)), X]) @ w)


def _logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


class ProbModel:
    """特征：四派分数 + 卦象历史上涨率(贝叶斯收缩) + 水逆哑变量"""
    K = 40.0  # 收缩强度

    def fit(self, sig, up):
        self.p0 = float(up.mean())
        g = pd.DataFrame({"h": sig["hex_id"].values, "u": up}).groupby("h")["u"].agg(["sum", "count"])
        self.hex_rate = ((g["sum"] + self.K * self.p0) / (g["count"] + self.K)).to_dict()
        self.hex_n = g["count"].to_dict()
        self.w = fit_logit(self._X(sig), up.astype(float))
        return self

    def _X(self, sig):
        hx = np.array([_logit(self.hex_rate.get(h, self.p0)) - _logit(self.p0) for h in sig["hex_id"].values])
        return np.column_stack([sig["s_ic"].values, sig["s_as"].values, sig["s_ta"].values, sig["s_ly"].values, hx * 3,
                                sig["merc_rx"].values.astype(float)])

    def predict(self, sig):
        return predict_logit(self.w, self._X(sig))


def _auc(y, p):
    y = np.asarray(y)
    pos, neg = p[y == 1], p[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    ranks = pd.Series(np.concatenate([pos, neg])).rank().values
    return (ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def _norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


def _perf(r, ann=252):
    r = np.nan_to_num(r)
    eq = np.cumprod(1 + r)
    years = max(len(r) / ann, 1e-9)
    cagr = eq[-1] ** (1 / years) - 1 if eq[-1] > 0 else -1
    peak = np.maximum.accumulate(eq)
    mdd = float((eq / peak - 1).min())
    sd = r.std()
    sharpe = float(r.mean() / sd * math.sqrt(ann)) if sd > 0 else 0.0
    return eq, cagr, mdd, sharpe


def backtest(df, code, hb, weights=(1, 1, 1, 1), threshold=0.05, allow_short=False, progress=None):
    df = df.reset_index(drop=True).copy()
    df["ret"] = df["close"].pct_change()
    df = df.iloc[1:].reset_index(drop=True)
    sig = compute_signals(df["date"], code, hb, progress)
    comb = combine(sig, weights)
    ret = df["ret"].values
    up = (ret > 0).astype(int)
    p0 = up.mean()

    pos = np.where(comb > threshold, 1.0, np.where((comb < -threshold) & allow_short, -1.0, 0.0))
    strat = pos * ret

    called = np.abs(comb) > threshold
    pred_up = comb > 0
    hits = (pred_up == (ret > 0)) & called
    n = int(called.sum())
    n_long = int((called & pred_up).sum())
    n_short = n - n_long
    hit_rate = hits.sum() / n if n else float("nan")
    exp_hits = n_long * p0 + n_short * (1 - p0)
    var = n_long * p0 * (1 - p0) + n_short * p0 * (1 - p0)
    z = (hits.sum() - exp_hits) / math.sqrt(var) if var > 0 else 0.0
    pval = 2 * _norm_sf(abs(z))
    baseline_hit = exp_hits / n if n else p0

    per_method = []
    for col, label in METHODS:
        s = sig[col].values
        c = np.abs(s) > threshold
        h = ((s > 0) == (ret > 0)) & c
        nl = int((c & (s > 0)).sum()); ns = int(c.sum()) - nl
        e = (nl * p0 + ns * (1 - p0)) / max(1, c.sum())
        per_method.append({"name": label, "hit": h.sum() / max(1, c.sum()), "base": e, "n": int(c.sum()),
                           "corr": float(np.corrcoef(s, ret)[0, 1]) if s.std() > 0 else 0.0})

    eq_s, cagr_s, mdd_s, sh_s = _perf(strat)
    eq_b, cagr_b, mdd_b, sh_b = _perf(ret)

    roll = pd.Series(np.where(called, hits.astype(float), np.nan)).rolling(60, min_periods=20).mean().values

    # 分数分桶
    qs = pd.qcut(pd.Series(comb), 5, labels=False, duplicates="drop")
    buckets = []
    for b in sorted(qs.dropna().unique()):
        m = (qs == b).values
        buckets.append({"label": f"Q{int(b) + 1}", "lo": comb[m].min(), "hi": comb[m].max(),
                        "up": up[m].mean(), "mean": ret[m].mean(), "n": int(m.sum())})

    # 概率模型：前 70% 训练，后 30% 样本外检验
    cut = int(len(df) * 0.7)
    oos = {}
    if cut > 100 and len(df) - cut > 30:
        m = ProbModel().fit(sig.iloc[:cut], up[:cut])
        p = m.predict(sig.iloc[cut:])
        yt = up[cut:]
        acc = float(((p > 0.5) == (yt == 1)).mean())
        base_acc = max(yt.mean(), 1 - yt.mean())
        brier = float(((p - yt) ** 2).mean())
        brier0 = float(((m.p0 - yt) ** 2).mean())
        oos = {"acc": acc, "base_acc": base_acc, "brier": brier, "brier0": brier0, "auc": _auc(yt, p),
               "n": len(yt), "start": df["date"].iloc[cut]}
    model = ProbModel().fit(sig, up)

    # 逐日复盘概率：扩展窗口滚动拟合（每 21 日重训一次，仅用当日之前的数据 → 样本外）
    N = len(df)
    warm = min(250, max(60, N // 3))
    prob_day = np.full(N, np.nan)
    oos_flag = np.zeros(N, dtype=bool)
    if N > warm + 5:
        i = warm
        while i < N:
            j = min(N, i + 21)
            try:
                mw = ProbModel().fit(sig.iloc[:i], up[:i])
                prob_day[i:j] = mw.predict(sig.iloc[i:j])
                oos_flag[i:j] = True
            except Exception:
                pass
            i = j
    nanm = np.isnan(prob_day)
    if nanm.any():  # 预热期用全样本模型（样本内，仅供参考）
        prob_day[nanm] = model.predict(sig.iloc[np.where(nanm)[0]])
    tag_day = np.where(prob_day >= 0.53, 1, np.where(prob_day <= 0.47, -1, 0))
    hit_day = np.where(tag_day == 0, 0, np.where((tag_day == 1) == (ret > 0), 1, -1))

    # 卦象排行
    hex_stats = (pd.DataFrame({"h": sig["hex_id"], "u": up, "r": ret}).groupby("h")
                 .agg(n=("u", "size"), up=("u", "mean"), mean=("r", "mean")).reset_index())
    names = {v[0]: v[1] for row in mystic.HEX.values() for v in row.values()}
    hex_stats["name"] = hex_stats["h"].map(names)

    # 水逆效应
    mr = sig["merc_rx"].values == 1
    merc = {"rx_up": up[mr].mean() if mr.any() else float("nan"), "rx_n": int(mr.sum()),
            "dx_up": up[~mr].mean() if (~mr).any() else float("nan"), "rx_mean": ret[mr].mean() if mr.any() else 0,
            "dx_mean": ret[~mr].mean()}

    return {
        "dates": df["date"], "close": df["close"].values, "ret": ret, "sig": sig, "comb": comb,
        "pos": pos, "eq_s": eq_s, "eq_b": eq_b, "roll": roll, "p0": p0,
        "n_days": len(df), "n_called": n, "hit_rate": hit_rate, "baseline_hit": baseline_hit,
        "z": z, "pval": pval, "cagr_s": cagr_s, "cagr_b": cagr_b, "mdd_s": mdd_s, "mdd_b": mdd_b,
        "sharpe_s": sh_s, "sharpe_b": sh_b, "per_method": per_method, "buckets": buckets, "oos": oos,
        "model": model, "hex_stats": hex_stats, "merc": merc, "weights": weights, "threshold": threshold,
        "open": df["open"].values if "open" in df else df["close"].values,
        "high": df["high"].values if "high" in df else df["close"].values,
        "low": df["low"].values if "low" in df else df["close"].values,
        "volume": df["volume"].values if "volume" in df else np.zeros(N),
        "prob_day": prob_day, "oos_flag": oos_flag, "tag_day": tag_day, "hit_day": hit_day, "warm": warm,
        "code": code, "hb": hb,
    }


def daily_rows(bt, n=120, only_called=False):
    """逐日复盘明细（最近 n 个交易日，新→旧）"""
    N = bt["n_days"]
    idx = list(range(N - 1, -1, -1))
    if only_called:
        idx = [i for i in idx if bt["tag_day"][i] != 0]
    idx = idx[:n]
    rows = []
    for i in idx:
        d = bt["dates"].iloc[i].date()
        sg = bt["sig"].iloc[i]
        pr = float(bt["prob_day"][i])
        t = int(bt["tag_day"][i])
        rows.append({
            "i": i, "date": d, "week": "周" + mystic.WEEK[d.weekday()],
            "hex": _hex_name(int(sg["hex_id"])), "moon": mystic.SIGNS[int(sg["moon_sign"])],
            "card": _card_name(d, bt.get("code", "")), "merc": int(sg["merc_rx"]),
            "s_ly": float(sg["s_ly"]), "ly": _ly_name(d, bt.get("code", ""), bt.get("hb", 6)),
            "prob": pr, "tag": {1: "看涨", -1: "看跌", 0: "震荡"}[t], "t": t,
            "ret": float(bt["ret"][i]), "close": float(bt["close"][i]), "hit": int(bt["hit_day"][i]),
            "oos": bool(bt["oos_flag"][i]),
        })
    return rows


def daily_stats(bt, n):
    """最近 n 日命中统计（只计样本外出手日）"""
    N = bt["n_days"]
    s = slice(max(0, N - n), N)
    h = bt["hit_day"][s]; o = bt["oos_flag"][s]; r = bt["ret"][s]; t = bt["tag_day"][s]
    called = (h != 0) & o
    nc = int(called.sum()); nh = int((h[called] == 1).sum())
    p_up = float((r > 0).mean()) if len(r) else 0.5
    nl = int(((t == 1) & called).sum())
    base = (nl * p_up + (nc - nl) * (1 - p_up)) / nc if nc else float("nan")
    return {"n": len(r), "called": nc, "hits": nh, "rate": nh / nc if nc else float("nan"), "base": base,
            "n_in": int(((h != 0) & ~o).sum())}


_HEXN = None


def _hex_name(h):
    global _HEXN
    if _HEXN is None:
        _HEXN = {v[0]: v[1] for row in mystic.HEX.values() for v in row.values()}
    return _HEXN.get(h, "?")


def _ly_name(d, code, hb):
    try:
        return mystic.liuyao_reading(d, code, hb)["hex"][1]
    except Exception:
        return "—"


def _card_name(d, code):
    try:
        c = mystic.tarot_reading(d, code)["cards"][2]
        return ("逆·" if c["reversed"] else "") + c["name"]
    except Exception:
        return "—"


def future_trading_days(last_date, horizon, market=None):
    try:
        import market_clock as mc
    except Exception:
        mc = None
    out, d = [], last_date
    while len(out) < horizon:
        d += dt.timedelta(days=1)
        if mc and market:
            if mc.is_trading_day(market, d):
                out.append(d)
        elif d.weekday() < 5:
            out.append(d)
    return out


def forecast(bt, code, hb, horizon=20, weights=(1, 1, 1, 1), market=None):
    last_date = bt["dates"].iloc[-1].date()
    days = future_trading_days(last_date, horizon, market)
    readings = [mystic.full_reading(d, code, hb) for d in days]
    sig = pd.DataFrame([mystic.signal_vector(d, code, hb) for d in days], columns=SIG_COLS)
    comb = combine(sig, weights)
    prob = bt["model"].predict(sig)
    ret = bt["ret"][-250:]
    up_avg = ret[ret > 0].mean() if (ret > 0).any() else 0.01
    dn_avg = ret[ret <= 0].mean() if (ret <= 0).any() else -0.01
    vol = ret.std()
    # 概率>50% 给正期望、<50% 给负期望，幅度按近一年平均涨/跌幅缩放（中性时零漂移）
    exp_r = (prob - 0.5) * (up_avg - dn_avg)
    last = bt["close"][-1]
    path = last * np.cumprod(1 + exp_r)
    t = np.arange(1, horizon + 1)
    hi = path * np.exp(vol * np.sqrt(t))
    lo = path * np.exp(-vol * np.sqrt(t))
    # 区间累计上涨概率（独立近似 + 正态）
    mu_c = np.cumsum(exp_r)
    sd_c = vol * np.sqrt(t)
    p_cum = np.array([1 - _norm_sf(m / s) if s > 0 else 0.5 for m, s in zip(mu_c, sd_c)])
    rows = []
    for i, (d, r) in enumerate(zip(days, readings)):
        pr = prob[i]
        if pr >= 0.53:
            tag = "看涨"
        elif pr <= 0.47:
            tag = "看跌"
        else:
            tag = "震荡"
        rows.append({
            "date": d, "week": "周" + mystic.WEEK[d.weekday()], "ganzhi": r["iching"]["ganzhi"],
            "hex": r["iching"]["hex"][1], "changed": r["iching"]["changed"][1], "tiyong": r["iching"]["tiyong"],
            "moon": r["astro"]["phase_name"] + "·" + mystic.SIGNS[r["astro"]["moon_sign"]],
            "retro": "、".join(r["astro"]["retro"]) or "—",
            "card": ("逆·" if r["tarot"]["cards"][2]["reversed"] else "") + r["tarot"]["cards"][2]["name"],
            "ly": r["liuyao"]["hex"][1] + ("·" + r["liuyao"]["verdict"].split(" · ")[-1]),
            "s_ic": sig["s_ic"][i], "s_as": sig["s_as"][i], "s_ta": sig["s_ta"][i], "s_ly": sig["s_ly"][i], "comb": comb[i],
            "prob": pr, "tag": tag, "exp_r": exp_r[i], "price": path[i], "p_cum": p_cum[i], "reading": r,
        })
    return {"rows": rows, "path": path, "hi": hi, "lo": lo, "days": days, "prob": prob, "last": last,
            "last_date": last_date, "vol": vol}
