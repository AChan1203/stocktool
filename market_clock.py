# -*- coding: utf-8 -*-
"""三地交易所时钟：交易时段、周末与节假日休市判断（北京时间 / 香港时间 UTC+8，美东自动夏令时）"""
import datetime as dt

BJ = dt.timezone(dt.timedelta(hours=8))


def _rng(y, m1, d1, m2, d2, name):
    a, b = dt.date(y, m1, d1), dt.date(y, m2, d2)
    out = {}
    while a <= b:
        out[a] = name
        a += dt.timedelta(days=1)
    return out


# ---------------- 内地（沪深北交易所）：国务院办公厅节假日安排；调休上班的周末交易所仍休市 ----------------
CN_HOLI = {}
for _y, _items in {
    2025: [(1, 1, 1, 1, "元旦"), (1, 28, 2, 4, "春节"), (4, 4, 4, 6, "清明节"), (5, 1, 5, 5, "劳动节"),
           (5, 31, 6, 2, "端午节"), (10, 1, 10, 8, "国庆·中秋")],
    2026: [(1, 1, 1, 3, "元旦"), (2, 15, 2, 23, "春节"), (4, 4, 4, 6, "清明节"), (5, 1, 5, 5, "劳动节"),
           (6, 19, 6, 21, "端午节"), (9, 25, 9, 27, "中秋节"), (10, 1, 10, 7, "国庆节")],
    # 国办发明电〔2026〕10号
    2027: [(1, 1, 1, 3, "元旦"), (2, 5, 2, 13, "春节"), (4, 3, 4, 5, "清明节"), (5, 1, 5, 5, "劳动节"),
           (6, 9, 6, 9, "端午节"), (9, 15, 9, 15, "中秋节"), (10, 1, 10, 7, "国庆节")],
}.items():
    for _it in _items:
        CN_HOLI.update(_rng(_y, *_it))

# ---------------- 香港交易所 ----------------
HK_HOLI = {}
for _d, _n in [
    ("2025-01-01", "元旦"), ("2025-01-29", "农历新年"), ("2025-01-30", "农历新年"), ("2025-01-31", "农历新年"),
    ("2025-04-04", "清明节"), ("2025-04-18", "耶稣受难节"), ("2025-04-21", "复活节"), ("2025-05-01", "劳动节"),
    ("2025-05-05", "佛诞"), ("2025-07-01", "回归纪念日"), ("2025-10-01", "国庆日"), ("2025-10-07", "中秋节翌日"),
    ("2025-10-29", "重阳节"), ("2025-12-25", "圣诞节"), ("2025-12-26", "圣诞节翌日"),
    ("2026-01-01", "元旦"), ("2026-02-17", "农历新年"), ("2026-02-18", "农历新年"), ("2026-02-19", "农历新年"),
    ("2026-04-03", "耶稣受难节"), ("2026-04-06", "清明节翌日"), ("2026-04-07", "复活节翌日"),
    ("2026-05-01", "劳动节"), ("2026-05-25", "佛诞翌日"), ("2026-06-19", "端午节"), ("2026-07-01", "回归纪念日"),
    ("2026-10-01", "国庆日"), ("2026-10-19", "重阳节翌日"), ("2026-12-25", "圣诞节"),
    ("2027-01-01", "元旦"), ("2027-02-08", "农历新年"), ("2027-02-09", "农历新年"),
    ("2027-03-26", "耶稣受难节"), ("2027-03-29", "复活节"), ("2027-04-05", "清明节"),
    ("2027-05-13", "佛诞"), ("2027-06-09", "端午节"), ("2027-07-01", "回归纪念日"), ("2027-09-16", "中秋节翌日"),
    ("2027-10-01", "国庆日"), ("2027-10-08", "重阳节"), ("2027-12-27", "圣诞节"),
]:
    HK_HOLI[dt.date.fromisoformat(_d)] = _n
# 半日市（只开上午）：平安夜、除夕、农历除夕
HK_HALF = {dt.date.fromisoformat(x) for x in [
    "2025-01-28", "2025-12-24", "2025-12-31", "2026-02-16", "2026-12-24", "2026-12-31",
    "2027-02-05", "2027-12-24", "2027-12-31"]}


# ---------------- 纽约（NYSE / NASDAQ）：规则推算 ----------------
def _easter(y):
    a = y % 19; b = y // 100; c = y % 100; d = b // 4; e = b % 4
    f = (b + 8) // 25; g = (b - f + 1) // 3; h = (19 * a + b - d - g + 15) % 30
    i = c // 4; k = c % 4; l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(y, month, day)


def _nth_wd(y, m, wd, n):
    d = dt.date(y, m, 1)
    d += dt.timedelta(days=(wd - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def _last_wd(y, m, wd):
    d = (dt.date(y, m + 1, 1) if m < 12 else dt.date(y + 1, 1, 1)) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - wd) % 7)


def _observed(d):
    if d.weekday() == 5:
        return d - dt.timedelta(days=1)
    if d.weekday() == 6:
        return d + dt.timedelta(days=1)
    return d


_US_CACHE = {}


def us_holidays(y):
    if y in _US_CACHE:
        return _US_CACHE[y]
    h = {}
    ny = dt.date(y, 1, 1)
    if ny.weekday() != 5:  # 元旦落在周六时不补休
        h[_observed(ny)] = "元旦"
    h[_nth_wd(y, 1, 0, 3)] = "马丁·路德·金纪念日"
    h[_nth_wd(y, 2, 0, 3)] = "总统日"
    h[_easter(y) - dt.timedelta(days=2)] = "耶稣受难日"
    h[_last_wd(y, 5, 0)] = "阵亡将士纪念日"
    h[_observed(dt.date(y, 6, 19))] = "六月节"
    h[_observed(dt.date(y, 7, 4))] = "独立日"
    h[_nth_wd(y, 9, 0, 1)] = "劳动节"
    h[_nth_wd(y, 11, 3, 4)] = "感恩节"
    h[_observed(dt.date(y, 12, 25))] = "圣诞节"
    nxt = dt.date(y + 1, 1, 1)
    if nxt.weekday() == 6:
        pass
    half = set()
    for d in (dt.date(y, 7, 3), _nth_wd(y, 11, 3, 4) + dt.timedelta(days=1), dt.date(y, 12, 24)):
        if d.weekday() < 5 and d not in h:
            half.add(d)
    _US_CACHE[y] = (h, half)
    return h, half


def _us_dst(utc):
    y = utc.year
    start = dt.datetime.combine(_nth_wd(y, 3, 6, 2), dt.time(7), dt.timezone.utc)   # 02:00 EST = 07:00 UTC
    end = dt.datetime.combine(_nth_wd(y, 11, 6, 1), dt.time(6), dt.timezone.utc)    # 02:00 EDT = 06:00 UTC
    return start <= utc < end


def us_now(utc=None):
    utc = utc or dt.datetime.now(dt.timezone.utc)
    dst = _us_dst(utc)
    return utc.astimezone(dt.timezone(dt.timedelta(hours=-4 if dst else -5))), dst


def holiday_name(market, d):
    if market == "A股":
        return CN_HOLI.get(d)
    if market == "港股":
        return HK_HOLI.get(d)
    return us_holidays(d.year)[0].get(d)


def is_trading_day(market, d):
    return d.weekday() < 5 and not holiday_name(market, d)


def next_trading_day(market, d):
    d += dt.timedelta(days=1)
    while not is_trading_day(market, d):
        d += dt.timedelta(days=1)
    return d


# 交易时段（本地时间，分钟）
def _m(h, m=0):
    return h * 60 + m


def status(market, utc=None):
    """返回 dict(state, kind, local, detail)。kind: open / pause / pre / closed / holiday"""
    utc = utc or dt.datetime.now(dt.timezone.utc)
    if market == "美股":
        loc, dst = us_now(utc)
        tzname = "美东" + ("夏令" if dst else "冬令")
    else:
        loc, tzname = utc.astimezone(BJ), "北京" if market == "A股" else "香港"
    d, t = loc.date(), _m(loc.hour, loc.minute)
    out = {"local": loc, "tz": tzname, "detail": ""}

    def nxt():
        n = next_trading_day(market, d)
        return f"下一交易日 {n.month}/{n.day} 周{'一二三四五六日'[n.weekday()]}"

    if d.weekday() >= 5:
        out.update(state="周末休市", kind="holiday", detail=nxt())
        return out
    hn = holiday_name(market, d)
    if hn:
        out.update(state=f"{hn}休市", kind="holiday", detail=nxt())
        return out

    if market == "A股":
        if t < _m(9, 15):
            out.update(state="未开盘", kind="pre", detail="09:15 集合竞价")
        elif t < _m(9, 25):
            out.update(state="集合竞价", kind="pre", detail="09:30 连续竞价")
        elif t < _m(9, 30):
            out.update(state="等待开盘", kind="pre", detail="09:30 开盘")
        elif t < _m(11, 30):
            out.update(state="交易中", kind="open", detail="上午 09:30-11:30")
        elif t < _m(13):
            out.update(state="午间休市", kind="pause", detail="13:00 复市")
        elif t < _m(14, 57):
            out.update(state="交易中", kind="open", detail="下午 13:00-15:00")
        elif t < _m(15):
            out.update(state="收盘集合竞价", kind="open", detail="15:00 收盘")
        else:
            out.update(state="已收盘", kind="closed", detail=nxt())
    elif market == "港股":
        half = d in HK_HALF
        if t < _m(9):
            out.update(state="未开盘", kind="pre", detail="09:00 开市前时段")
        elif t < _m(9, 30):
            out.update(state="开市前竞价", kind="pre", detail="09:30 持续交易")
        elif t < _m(12):
            out.update(state="交易中" + ("(半日市)" if half else ""), kind="open", detail="上午 09:30-12:00")
        elif half:
            if t < _m(12, 10):
                out.update(state="收市竞价", kind="open", detail="半日市 12:10 收市")
            else:
                out.update(state="已收市(半日市)", kind="closed", detail=nxt())
        elif t < _m(13):
            out.update(state="午间休市", kind="pause", detail="13:00 复市")
        elif t < _m(16):
            out.update(state="交易中", kind="open", detail="下午 13:00-16:00")
        elif t < _m(16, 10):
            out.update(state="收市竞价", kind="open", detail="16:10 收市")
        else:
            out.update(state="已收市", kind="closed", detail=nxt())
    else:
        half = d in us_holidays(d.year)[1]
        close = _m(13) if half else _m(16)
        if t < _m(4):
            out.update(state="未开盘", kind="pre", detail="04:00 盘前交易")
        elif t < _m(9, 30):
            out.update(state="盘前交易", kind="pre", detail="09:30 开盘")
        elif t < close:
            out.update(state="交易中" + ("(提前收市)" if half else ""), kind="open",
                       detail=f"09:30-{close // 60}:00 美东")
        elif t < _m(20) and not half:
            out.update(state="盘后交易", kind="pause", detail="20:00 结束")
        elif half and t < _m(17):
            out.update(state="盘后交易", kind="pause", detail="17:00 结束")
        else:
            out.update(state="已收盘", kind="closed", detail=nxt())
    return out


if __name__ == "__main__":
    import sys
    for s in ["2026-12-07T02:36:00+08:00", "2026-12-07T10:00:00+08:00", "2026-12-07T12:10:00+08:00",
              "2026-12-07T23:00:00+08:00", "2026-12-24T11:00:00+08:00", "2027-02-08T10:00:00+08:00",
              "2026-11-26T23:00:00+08:00", "2026-07-03T22:00:00+08:00", "2027-04-02T22:00:00+08:00"]:
        u = dt.datetime.fromisoformat(s).astimezone(dt.timezone.utc)
        print(s, {k: (v["state"], v["detail"], v["local"].strftime("%m-%d %H:%M")) for k, v in
                  ((mk, status(mk, u)) for mk in ("A股", "港股", "美股"))})
