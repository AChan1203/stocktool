# -*- coding: utf-8 -*-
"""主流技术分析（对比用，默认关闭）
均线排列 / MACD / RSI / KDJ / 布林带 / 量价 / 动量 → 每项多空打分(−1~+1) → 综合分(0~100)
→ 与卦象模型同口径的「扩展窗口滚动逻辑回归」得到样本外上涨概率，逐日判定对错。
无前视偏差：第 i 日的信号只使用第 i−1 日收盘及之前的数据。
"""
import math

import numpy as np
import pandas as pd

import engine

IND = [("ma", "均线排列"), ("macd", "MACD"), ("rsi", "RSI(14)"), ("kdj", "KDJ(9,3,3)"),
       ("boll", "布林带(20,2)"), ("vol", "量价配合"), ("mom", "20日动量")]
WARM_IND = 26          # 指标自身的预热（不足则信号记 0）
CALL = 0.25            # 单项指标 |分| ≥ 此值才算表态


def _sma(x, n):
    return pd.Series(x).rolling(n, min_periods=1).mean().values


def _ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().values


def _sign(x):
    return np.sign(np.nan_to_num(x))


def indicators(o, h, l, c, v):
    c = np.asarray(c, float)
    h = np.asarray(h, float)
    l = np.asarray(l, float)
    v = np.nan_to_num(np.asarray(v, float))
    N = len(c)
    out = {"ma5": _sma(c, 5), "ma10": _sma(c, 10), "ma20": _sma(c, 20), "ma60": _sma(c, 60)}
    dif = _ema(c, 12) - _ema(c, 26)
    dea = _ema(dif, 9)
    out.update(dif=dif, dea=dea, hist=2 * (dif - dea))
    d = np.diff(c, prepend=c[0])
    au = pd.Series(np.clip(d, 0, None)).ewm(alpha=1 / 14, adjust=False).mean().values
    ad = pd.Series(np.clip(-d, 0, None)).ewm(alpha=1 / 14, adjust=False).mean().values
    with np.errstate(divide="ignore", invalid="ignore"):
        rsi = np.where(ad > 0, 100 - 100 / (1 + au / np.where(ad > 0, ad, 1)), np.where(au > 0, 100.0, 50.0))
    out["rsi"] = rsi
    ll = pd.Series(l).rolling(9, min_periods=1).min().values
    hh = pd.Series(h).rolling(9, min_periods=1).max().values
    rng = hh - ll
    rsv = np.where(rng > 0, (c - ll) / np.where(rng > 0, rng, 1) * 100, 50.0)
    K = np.empty(N)
    D = np.empty(N)
    k = dd = 50.0
    for i in range(N):
        k = k * 2 / 3 + rsv[i] / 3
        dd = dd * 2 / 3 + k / 3
        K[i], D[i] = k, dd
    out.update(K=K, D=D, J=3 * K - 2 * D)
    mid = out["ma20"]
    sd = pd.Series(c).rolling(20, min_periods=5).std(ddof=0).fillna(0).values
    up, lo = mid + 2 * sd, mid - 2 * sd
    w = up - lo
    out.update(bu=up, bm=mid, bl=lo, pb=np.where(w > 0, (c - lo) / np.where(w > 0, w, 1), 0.5))
    vma5 = _sma(v, 5)
    out["vr"] = np.where(vma5 > 0, v / np.where(vma5 > 0, vma5, 1), 1.0)
    r = np.diff(c, prepend=c[0]) / np.where(np.roll(c, 1) > 0, np.roll(c, 1), 1)
    r[0] = 0
    out["r"] = r
    c20 = np.concatenate([np.full(20, c[0]), c[:-20]]) if N > 20 else np.full(N, c[0])
    out["roc20"] = c / c20 - 1
    out["vol20"] = pd.Series(r).rolling(20, min_periods=5).std().fillna(0.01).values
    out["has_vol"] = bool(v.sum() > 0 and np.count_nonzero(v) > N * 0.5)
    return out


def signals(ind):
    """收盘时点的各项多空分（N×7），用于预测下一交易日"""
    c = ind["ma5"] * 0  # 形状占位
    N = len(c)
    close = ind["_c"]
    s_ma = 0.6 * np.mean([_sign(close - ind[k]) for k in ("ma5", "ma10", "ma20", "ma60")], axis=0) + 0.4 * np.where(
        (ind["ma5"] > ind["ma10"]) & (ind["ma10"] > ind["ma20"]), 1,
        np.where((ind["ma5"] < ind["ma10"]) & (ind["ma10"] < ind["ma20"]), -1, 0))
    hs = _sign(ind["hist"])
    hs_prev = np.concatenate([[0], hs[:-1]])
    s_macd = np.where((hs != hs_prev) & (hs != 0), hs, 0.6 * hs + 0.4 * _sign(ind["dif"]))
    rsi = ind["rsi"]
    s_rsi = np.where(rsi >= 80, -1, np.where(rsi >= 70, -0.5, np.where(rsi <= 20, 1, np.where(rsi <= 30, 0.5, (rsi - 50) / 40))))
    kd = _sign(ind["K"] - ind["D"])
    J = ind["J"]
    s_kdj = 0.6 * kd + np.where(J > 100, -0.4, np.where(J < 0, 0.4, 0.4 * kd))
    bm = ind["bm"]
    bm5 = np.concatenate([np.full(5, bm[0]), bm[:-5]]) if N > 5 else bm
    pb = ind["pb"]
    s_boll = 0.5 * _sign(close - bm) + np.where(pb > 1, -0.5, np.where(pb < 0, 0.5, 0.5 * _sign(bm - bm5)))
    s_vol = _sign(ind["r"]) * np.clip(ind["vr"] - 0.8, 0, 1) if ind["has_vol"] else np.zeros(N)
    s_mom = np.tanh(ind["roc20"] / (ind["vol20"] * math.sqrt(20) + 1e-9))
    S = np.clip(np.column_stack([s_ma, s_macd, s_rsi, s_kdj, s_boll, s_vol, s_mom]).astype(float), -1, 1)
    S[:min(N, WARM_IND)] = 0
    return np.nan_to_num(S)


def _composite(S, has_vol):
    cols = [i for i, (k, _) in enumerate(IND) if has_vol or k != "vol"]
    return S[:, cols].mean(axis=1)


def analyze(bt, allow_short=False):
    """在回测结果 bt 上计算技术面对比；返回 dict（不修改 bt）"""
    N = bt["n_days"]
    c = np.asarray(bt["close"], float)
    ind = indicators(bt["open"], bt["high"], bt["low"], c, bt["volume"])
    ind["_c"] = c
    S = signals(ind)
    has_vol = ind["has_vol"]
    X = np.vstack([np.zeros((1, S.shape[1])), S[:-1]])  # 第 i 日特征 = 第 i−1 日收盘信号
    comp_close = _composite(S, has_vol)
    comp = np.concatenate([[0.0], comp_close[:-1]])
    score = 50 + 50 * comp
    ret = np.asarray(bt["ret"], float)
    up = (ret > 0).astype(float)
    cols = [i for i, (k, _) in enumerate(IND) if has_vol or k != "vol"]
    Xf = X[:, cols]
    warm = bt["warm"]
    prob = np.full(N, np.nan)
    oos = np.zeros(N, dtype=bool)
    i = warm
    while i < N:
        j = min(N, i + 21)
        try:
            w = engine.fit_logit(Xf[:i], up[:i], lam=5.0)
            prob[i:j] = engine.predict_logit(w, Xf[i:j])
            oos[i:j] = True
        except Exception:
            pass
        i = j
    w_all = engine.fit_logit(Xf, up, lam=5.0)
    nanm = np.isnan(prob)
    if nanm.any():
        prob[nanm] = engine.predict_logit(w_all, Xf[nanm])
    tag = np.where(prob >= 0.53, 1, np.where(prob <= 0.47, -1, 0))
    hit = np.where(tag == 0, 0, np.where((tag == 1) == (ret > 0), 1, -1))
    # 单项指标历史表现（规则直接判读，无拟合）
    st = []
    rng = np.arange(N) >= WARM_IND + 1
    p_up = float(up[rng].mean()) if rng.any() else 0.5
    for k, (key, name) in enumerate(IND):
        x = X[:, k]
        called = rng & (np.abs(x) >= CALL)
        n = int(called.sum())
        h = int(((x > 0) == (ret > 0))[called].sum())
        nl = int((called & (x > 0)).sum())
        base = (nl * p_up + (n - nl) * (1 - p_up)) / n if n else float("nan")
        st.append({"key": key, "name": name, "n": n, "hits": h, "rate": h / n if n else float("nan"), "base": base,
                   "active": has_vol or key != "vol"})
    # 综合分分桶 → 次日上涨率（“相关概率”的直观经验值）
    buckets = []
    edges = [0, 30, 40, 50, 60, 70, 101]
    for a, b in zip(edges[:-1], edges[1:]):
        m = rng & (score >= a) & (score < b)
        if m.sum() >= 5:
            buckets.append({"lo": a, "hi": min(b, 100), "n": int(m.sum()), "up": float(up[m].mean()),
                            "mean": float(ret[m].mean())})
    # 规则策略（与「历史回测」页同口径：综合分 > 阈值持多，< −阈值可选做空，全样本无拟合）
    th = float(bt["threshold"])
    called_r = np.abs(comp) > th
    pu = comp > 0
    hr = (pu == (ret > 0)) & called_r
    nr = int(called_r.sum())
    nlr = int((called_r & pu).sum())
    p0 = float(bt["p0"])
    exp_h = nlr * p0 + (nr - nlr) * (1 - p0)
    var = nr * p0 * (1 - p0)
    z = (hr.sum() - exp_h) / math.sqrt(var) if var > 0 else 0.0
    pos = np.where(comp > th, 1.0, np.where((comp < -th) & allow_short, -1.0, 0.0))
    eq, cagr, mdd, sh = engine._perf(pos * ret)
    roll = pd.Series(np.where(called_r, hr.astype(float), np.nan)).rolling(60, min_periods=20).mean().values
    rule = {"n": nr, "hit": hr.sum() / nr if nr else float("nan"), "base": exp_h / nr if nr else p0, "z": float(z),
            "pval": 2 * engine._norm_sf(abs(z)), "eq": eq, "cagr": cagr, "mdd": mdd, "sharpe": sh, "roll": roll}
    nxt_x = S[-1][cols][None, :]
    nxt = {"sig": S[-1].copy(), "score": float(50 + 50 * comp_close[-1]), "prob": float(engine.predict_logit(w_all, nxt_x)[0])}
    nxt["tag"] = 1 if nxt["prob"] >= 0.53 else -1 if nxt["prob"] <= 0.47 else 0
    corr = float(np.corrcoef(prob[oos], bt["prob_day"][oos])[0, 1]) if oos.sum() > 10 and np.std(prob[oos]) > 0 and np.std(bt["prob_day"][oos]) > 0 else float("nan")
    return {"S": S, "X": X, "score": score, "prob": prob, "tag": tag, "hit": hit, "oos": oos, "ind": ind,
            "stats": st, "buckets": buckets, "rule": rule, "next": nxt, "has_vol": has_vol, "corr": corr, "p_up": p_up}


def describe(ta, k):
    """第 k 日收盘后的各指标读数与判读（用于展示）"""
    ind, s = ta["ind"], ta["S"][k]
    c = ind["_c"][k]

    def lab(x):
        return "偏多" if x >= CALL else "偏空" if x <= -CALL else "中性"
    ma_state = ("多头排列" if ind["ma5"][k] > ind["ma10"][k] > ind["ma20"][k] else
                "空头排列" if ind["ma5"][k] < ind["ma10"][k] < ind["ma20"][k] else "均线缠绕")
    above = sum(c > ind[m][k] for m in ("ma5", "ma10", "ma20", "ma60"))
    rows = [
        ("ma", f"MA5 {ind['ma5'][k]:.2f} · MA20 {ind['ma20'][k]:.2f} · MA60 {ind['ma60'][k]:.2f}；{ma_state}，收盘站上 {above}/4 条均线"),
        ("macd", f"DIF {ind['dif'][k]:.2f} · DEA {ind['dea'][k]:.2f} · 柱 {ind['hist'][k]:+.2f}"
                 f"（{'红柱' if ind['hist'][k] > 0 else '绿柱'}{'，今日金叉' if s[1] == 1 and ind['hist'][k - 1] <= 0 else '，今日死叉' if s[1] == -1 and ind['hist'][k - 1] >= 0 else ''}）"),
        ("rsi", f"RSI {ind['rsi'][k]:.1f}（" + ("严重超买" if ind["rsi"][k] >= 80 else "超买" if ind["rsi"][k] >= 70 else
                                                "严重超卖" if ind["rsi"][k] <= 20 else "超卖" if ind["rsi"][k] <= 30 else
                                                "强势区" if ind["rsi"][k] > 50 else "弱势区") + "）"),
        ("kdj", f"K {ind['K'][k]:.1f} · D {ind['D'][k]:.1f} · J {ind['J'][k]:.1f}（" +
                ("K>D " if ind["K"][k] > ind["D"][k] else "K<D ") +
                ("J>100 超买" if ind["J"][k] > 100 else "J<0 超卖" if ind["J"][k] < 0 else "") + "）"),
        ("boll", f"上轨 {ind['bu'][k]:.2f} · 中轨 {ind['bm'][k]:.2f} · 下轨 {ind['bl'][k]:.2f}；%B {ind['pb'][k]:.2f}" +
                 ("（突破上轨）" if ind["pb"][k] > 1 else "（跌破下轨）" if ind["pb"][k] < 0 else "")),
        ("vol", (f"量比 {ind['vr'][k]:.2f}，当日{'放量' if ind['vr'][k] > 1.2 else '缩量' if ind['vr'][k] < 0.8 else '平量'}"
                 f"{'上涨' if ind['r'][k] > 0 else '下跌'}") if ta["has_vol"] else "无成交量数据，不参与评分"),
        ("mom", f"近 20 日涨跌 {ind['roc20'][k] * 100:+.2f}%，日波动率 {ind['vol20'][k] * 100:.2f}%"),
    ]
    out = []
    for j, (key, txt) in enumerate(rows):
        out.append({"key": key, "name": IND[j][1], "val": float(s[j]), "lab": lab(s[j]) if (ta["has_vol"] or key != "vol") else "—",
                    "txt": txt, "stat": ta["stats"][j]})
    return out


def compare(bt, ta, n):
    """最近 n 日（样本外）卦象 vs 技术面 对比统计"""
    N = bt["n_days"]
    s = slice(max(0, N - n), N)
    o = bt["oos_flag"][s] & ta["oos"][s]
    hh, th = bt["hit_day"][s], ta["hit"][s]
    hc, tc = (hh != 0) & o, (th != 0) & o
    both = hc & tc
    agree = both & (bt["tag_day"][s] == ta["tag"][s])
    dis = both & ~agree

    def rate(h, m):
        k = int(m.sum())
        return (int((h[m] == 1).sum()), k, (h[m] == 1).sum() / k if k else float("nan"))
    return {"hex": rate(hh, hc), "ta": rate(th, tc), "both": int(both.sum()), "agree": rate(hh, agree),
            "dis_hex": rate(hh, dis), "dis_ta": rate(th, dis), "n": int(o.sum())}
