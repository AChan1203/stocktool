# -*- coding: utf-8 -*-
"""行情数据：腾讯证券日K接口（A股 / 港股 / 美股），本地 CSV 缓存，支持 CSV 导入"""
import os
import re
import json
import time
import datetime as dt
import urllib.request
import urllib.parse

import pandas as pd

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) XuanjiXingpan/1.0",
      "Referer": "https://gu.qq.com/"}

PRESETS = {
    "A股": [("上证指数", "sh000001"), ("深证成指", "sz399001"), ("沪深300", "sh000300"),
            ("创业板指", "sz399006"), ("科创50", "sh000688"), ("贵州茅台", "sh600519"),
            ("宁德时代", "sz300750"), ("中国平安", "sh601318")],
    "港股": [("恒生指数", "hkHSI"), ("恒生科技", "hkHSTECH"), ("国企指数", "hkHSCEI"),
            ("腾讯控股", "hk00700"), ("阿里巴巴", "hk09988"), ("美团", "hk03690"),
            ("小米集团", "hk01810"), ("汇丰控股", "hk00005")],
    "美股": [("标普500", "us.INX"), ("纳斯达克", "us.IXIC"), ("道琼斯", "us.DJI"),
            ("苹果", "usAAPL.OQ"), ("英伟达", "usNVDA.OQ"), ("特斯拉", "usTSLA.OQ"),
            ("微软", "usMSFT.OQ"), ("阿里巴巴ADR", "usBABA.N")],
}

# 侧栏「三大股指」
INDEX_TRIO = {
    "A股": [("上证指数", "sh000001"), ("深证成指", "sz399001"), ("创业板指", "sz399006"), ("科创50", "sh000688")],
    "港股": [("恒生指数", "hkHSI"), ("恒生科技", "hkHSTECH"), ("国企指数", "hkHSCEI")],
    "美股": [("标普500", "us.INX"), ("纳斯达克", "us.IXIC"), ("道琼斯", "us.DJI")],
}

# 起卦时辰：A股/港股 9:30 开盘属巳时(6)；美股 21:30/22:30 北京时间属亥时(12)
HOUR_BRANCH = {"A股": 6, "港股": 6, "美股": 12}


def market_of(code):
    c = code.lower()
    if c.startswith("hk"):
        return "港股"
    if c.startswith("us"):
        return "美股"
    return "A股"


def normalize_code(text, market_hint=None):
    """将用户输入转换为腾讯代码。支持 600519 / sh600519 / 00700 / hk700 / AAPL / us.INX"""
    t = text.strip()
    if not t:
        return None
    low = t.lower()
    if re.fullmatch(r"(sh|sz|bj)\d{6}", low):
        return low
    if low.startswith("hk"):
        rest = t[2:]
        return "hk" + (rest.zfill(5) if rest.isdigit() else rest.upper())
    if low.startswith("us"):
        rest = t[2:]
        if rest.startswith("."):
            return "us." + rest[1:].upper()
        return "us" + rest.upper()
    if re.fullmatch(r"\d{6}", t):
        if t[0] in "569" or t.startswith("688"):
            return "sh" + t
        if t[0] in "48":
            return "bj" + t
        return "sz" + t
    if re.fullmatch(r"\d{1,5}", t):
        return "hk" + t.zfill(5)
    if re.fullmatch(r"[A-Za-z.\-]{1,8}", t):
        return "us" + t.upper()
    return None


def _get(url, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _fetch_tencent(code, start, end):
    rows, cur_end, name = [], end, None
    for _ in range(12):
        p = f"{code},day,{start.isoformat()},{cur_end.isoformat()},2000,qfq"
        js = json.loads(_get("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=" + urllib.parse.quote(p, safe=",.")))
        data = js.get("data") or {}
        if not isinstance(data, dict) or not data:
            break
        v = list(data.values())[0]
        if not isinstance(v, dict):
            break
        arr = v.get("qfqday") or v.get("day") or []
        qt = v.get("qt") or {}
        q = qt.get(code) or qt.get(list(data.keys())[0])
        if isinstance(q, list) and len(q) > 2 and q[1]:
            name = q[1]
        if not arr:
            break
        rows = [r[:6] for r in arr] + rows
        first = dt.date.fromisoformat(arr[0][0])
        if len(arr) < 2000 or first <= start:
            break
        cur_end = first - dt.timedelta(days=1)
        time.sleep(0.2)
    if not rows:
        return None, None
    df = pd.DataFrame(rows, columns=["date", "open", "close", "high", "low", "volume"])
    df["date"] = pd.to_datetime(df["date"])
    for c in ["open", "close", "high", "low", "volume"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.drop_duplicates("date").sort_values("date").dropna(subset=["close"]).reset_index(drop=True)
    return df, name


def _try_us_variants(code):
    if code.startswith("us.") or code.count(".") >= 1:
        return [code]
    return [code + ".OQ", code + ".N", code + ".AM", code]


def cache_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "XuanjiXingpan", "cache")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def fetch_recent(code, days=90):
    """近期日K（侧栏概况用）。网络失败时回退到本地缓存。"""
    end = dt.date.today() + dt.timedelta(days=1)
    start = end - dt.timedelta(days=days)
    try:
        df, _ = _fetch_tencent(code, start, end)
        if df is not None and len(df) >= 2:
            return df
    except Exception:
        pass
    path = os.path.join(cache_dir(), re.sub(r"[^\w.]", "_", code) + ".csv")
    if os.path.exists(path):
        return pd.read_csv(path, parse_dates=["date"]).tail(days)
    return None


def load_history(code, start, force=False, log=print):
    """返回 (DataFrame[date, open, close, high, low, volume], name, code)"""
    end = dt.date.today() + dt.timedelta(days=1)
    candidates = _try_us_variants(code) if code.startswith("us") else [code]
    last_err = None
    for cd in candidates:
        path = os.path.join(cache_dir(), re.sub(r"[^\w.]", "_", cd) + ".csv")
        meta_path = path + ".json"
        if not force and os.path.exists(path) and os.path.exists(meta_path):
            try:
                meta = json.load(open(meta_path, encoding="utf-8"))
                df = pd.read_csv(path, parse_dates=["date"])
                fresh = time.time() - meta.get("ts", 0) < 6 * 3600
                covers = df["date"].iloc[0].date() <= start + dt.timedelta(days=10) or meta.get("start") <= start.isoformat()
                if fresh and covers:
                    log(f"使用本地缓存 {cd}（{len(df)} 条）")
                    return df[df["date"].dt.date >= start].reset_index(drop=True), meta.get("name") or cd, cd
            except Exception:
                pass
        try:
            log(f"正在从腾讯证券下载 {cd} 日K …")
            df, name = _fetch_tencent(cd, start, end)
            if df is not None and len(df) > 20:
                try:
                    df.to_csv(path, index=False)
                    with open(meta_path, "w", encoding="utf-8") as fh:
                        json.dump({"ts": time.time(), "name": name, "start": start.isoformat()}, fh, ensure_ascii=False)
                except Exception:
                    pass  # 缓存写入失败不影响使用
                return df, name or cd, cd
        except Exception as e:  # noqa
            last_err = e
    # 网络失败时回退到任意旧缓存
    for cd in candidates:
        path = os.path.join(cache_dir(), re.sub(r"[^\w.]", "_", cd) + ".csv")
        if os.path.exists(path):
            log("网络不可用，使用旧缓存数据")
            df = pd.read_csv(path, parse_dates=["date"])
            return df[df["date"].dt.date >= start].reset_index(drop=True), cd, cd
    raise RuntimeError(f"无法获取 {code} 的行情数据" + (f"：{last_err}" if last_err else "（代码可能有误）"))


def fetch_minutes(code):
    """近 5 个交易日分时：{date: DataFrame[time(str HHMM), price, vol(单分钟量)]}。失败返回 {}"""
    us = code.startswith("us")
    urls = ([f"https://web.ifzq.gtimg.cn/appstock/app/dayus/query?code={code}",
             f"https://web.ifzq.gtimg.cn/appstock/app/UsMinute/query?code={code}"] if us else
            [f"https://web.ifzq.gtimg.cn/appstock/app/day/query?code={code}",
             f"https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={code}"])
    out = {}
    for url in urls:
        try:
            js = json.loads(_get(url, timeout=10))
            d = (js.get("data") or {})
            if not isinstance(d, dict) or not d:
                continue
            v = d.get(code) or list(d.values())[0]
            blk = v.get("data") if isinstance(v, dict) else None
            days = blk if isinstance(blk, list) else ([blk] if isinstance(blk, dict) else [])
            for day in days:
                ds = str(day.get("date") or "")
                pts = day.get("data") or []
                if len(ds) != 8 or not pts:
                    continue
                dd = dt.date(int(ds[:4]), int(ds[4:6]), int(ds[6:]))
                if dd in out:
                    continue
                tt, pp, vv = [], [], []
                for s in pts:
                    f = str(s).split()
                    if len(f) < 3:
                        continue
                    try:
                        tt.append(f[0]); pp.append(float(f[1])); vv.append(float(f[2]))
                    except ValueError:
                        continue
                if len(pp) < 5:
                    continue
                df = pd.DataFrame({"time": tt, "price": pp, "cum": vv})
                df["vol"] = df["cum"].diff().fillna(df["cum"].iloc[0]).clip(lower=0)
                out[dd] = df
            if out:
                break
        except Exception:
            continue
    return out


def load_csv(path):
    """导入自备 CSV：需含 日期/date 与 收盘/close 列"""
    df = pd.read_csv(path)
    cols = {c.lower().strip(): c for c in df.columns}
    dcol = next((cols[k] for k in ("date", "日期", "交易日期", "time", "trade_date") if k in cols), df.columns[0])
    ccol = next((cols[k] for k in ("close", "收盘", "收盘价", "adj close", "close_price") if k in cols), None)
    if ccol is None:
        raise ValueError("CSV 中找不到收盘价列（close / 收盘）")
    out = pd.DataFrame({"date": pd.to_datetime(df[dcol].astype(str)), "close": pd.to_numeric(df[ccol], errors="coerce")})
    alias = {"open": ("open", "开盘", "开盘价"), "high": ("high", "最高", "最高价"), "low": ("low", "最低", "最低价"),
             "volume": ("volume", "vol", "成交量")}
    for k, names in alias.items():
        src = next((cols[a] for a in names if a in cols), None)
        if src is not None:
            out[k] = pd.to_numeric(df[src], errors="coerce")
        else:
            out[k] = 0.0 if k == "volume" else out["close"]
    out["volume"] = out["volume"].fillna(0)
    for k in ("open", "high", "low"):
        out[k] = out[k].fillna(out["close"])
    return out.dropna(subset=["close"]).sort_values("date").drop_duplicates("date").reset_index(drop=True)


def search(keyword):
    """腾讯 smartbox 搜索，返回 [(显示名, 代码, 市场)]"""
    url = "https://smartbox.gtimg.cn/s3/?v=2&t=all&q=" + urllib.parse.quote(keyword)
    txt = _get(url, timeout=8)
    m = re.search(r'v_hint="(.*)"', txt, re.S)
    if not m or m.group(1) in ("", "N"):
        return []
    body = m.group(1).encode("latin-1", "backslashreplace").decode("unicode_escape")
    out = []
    for item in body.split("^"):
        f = item.split("~")
        if len(f) < 5:
            continue
        mk, cd, nm, typ = f[0], f[1], f[2], f[4]
        if mk not in ("sh", "sz", "bj", "hk", "us"):
            continue
        if not any(t in typ for t in ("GP", "ZS", "ETF", "LOF", "FJ", "KJ")):
            continue
        if mk == "us":
            code = "us" + (cd.upper() if not cd.startswith(".") else cd.upper())
            if cd.startswith("."):
                code = "us" + cd.upper()
        elif mk == "hk":
            code = "hk" + cd.upper()
        else:
            code = mk + cd
        out.append((nm, code, market_of(code)))
    return out[:20]
