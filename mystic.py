# -*- coding: utf-8 -*-
"""玄学信号引擎：易经梅花易数(时间起卦) / 西洋占星(天文历算) / 塔罗(日期种子抽牌)
所有信号只依赖"日期 + 标的代码"，完全确定、可复现，因此可以做严格的历史回测。
"""
import math
import hashlib
import random
import datetime as dt

# ───────────────────────────── 干支 ─────────────────────────────
STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
STEM_ELEM = "木木火火土土金金水水"
BRANCH_ELEM = ["水", "土", "木", "木", "土", "火", "火", "土", "金", "金", "土", "水"]
ZODIAC_ANIMAL = "鼠牛虎兔龙蛇马羊猴鸡狗猪"
WEEK = "一二三四五六日"
_JIAZI_REF = dt.date(2000, 1, 7).toordinal()  # 2000-01-07 为甲子日


def day_ganzhi(d):
    i = (d.toordinal() - _JIAZI_REF) % 60
    return STEMS[i % 10] + BRANCHES[i % 12], i % 10, i % 12


def year_ganzhi(year):
    i = (year - 4) % 60
    return STEMS[i % 10] + BRANCHES[i % 12], i % 12


# ───────────────────────────── 易经 ─────────────────────────────
# 先天八卦数: 乾1 兑2 离3 震4 巽5 坎6 艮7 坤8 ; 爻自下而上
TRIGRAMS = {
    1: ("乾", "☰", "天", "金", (1, 1, 1)),
    2: ("兑", "☱", "泽", "金", (1, 1, 0)),
    3: ("离", "☲", "火", "火", (1, 0, 1)),
    4: ("震", "☳", "雷", "木", (1, 0, 0)),
    5: ("巽", "☴", "风", "木", (0, 1, 1)),
    6: ("坎", "☵", "水", "水", (0, 1, 0)),
    7: ("艮", "☶", "山", "土", (0, 0, 1)),
    8: ("坤", "☷", "地", "土", (0, 0, 0)),
}
LINES_TO_TRI = {v[4]: k for k, v in TRIGRAMS.items()}

# HEX[upper][lower] = (文王序, 卦名, 市场倾向 -2..2, 断语)
_HEX_ROWS = {
    1: [(1, "乾为天", 2, "元亨利贞，自强不息"), (10, "天泽履", 0, "履虎尾，谨慎前行"),
        (13, "天火同人", 1, "同人于野，众志成城"), (25, "天雷无妄", -1, "无妄之灾，勿妄动"),
        (44, "天风姤", -1, "阴始生，防暗流"), (6, "天水讼", -2, "讼不可成，终凶"),
        (33, "天山遁", -1, "遁世避险，宜退守"), (12, "天地否", -2, "天地不交，否塞不通")],
    2: [(43, "泽天夬", 1, "决而能和，扬于王庭"), (58, "兑为泽", 1, "和兑之喜，亨利贞"),
        (49, "泽火革", 0, "革故鼎新，趋势转换"), (17, "泽雷随", 1, "随时而动，顺势而为"),
        (28, "泽风大过", -2, "栋桡，过犹不及"), (47, "泽水困", -2, "困于株木，资金受困"),
        (31, "泽山咸", 1, "感而遂通，人气汇聚"), (45, "泽地萃", 2, "萃聚而亨，资金云集")],
    3: [(14, "火天大有", 2, "大有元亨，丰收之象"), (38, "火泽睽", -1, "睽违乖离，多空分歧"),
        (30, "离为火", 1, "附丽光明，热度高涨"), (21, "火雷噬嗑", 0, "噬嗑除梗，消化阻力"),
        (50, "火风鼎", 1, "鼎新元吉，稳中有升"), (64, "火水未济", 0, "未济待成，方向未明"),
        (56, "火山旅", -1, "旅途不安，客居无定"), (35, "火地晋", 2, "晋如日出，步步高升")],
    4: [(34, "雷天大壮", 2, "大壮利贞，阳气鼎盛"), (54, "雷泽归妹", -1, "归妹征凶，不宜追高"),
        (55, "雷火丰", 1, "丰亨盛大，日中则昃"), (51, "震为雷", -1, "震来虩虩，波动剧烈"),
        (32, "雷风恒", 0, "恒久不变，维持原势"), (40, "雷水解", 1, "雷雨作而解，脱困"),
        (62, "雷山小过", -1, "可小事，不可大事"), (16, "雷地豫", 1, "豫顺以动，乐观情绪")],
    5: [(9, "风天小畜", 0, "密云不雨，小有积蓄"), (61, "风泽中孚", 1, "中孚信及，诚信得利"),
        (37, "风火家人", 0, "家道正，守成为宜"), (42, "风雷益", 2, "损上益下，利有攸往"),
        (57, "巽为风", 0, "随风而入，小亨"), (59, "风水涣", -1, "涣散离析，资金流出"),
        (53, "风山渐", 1, "渐进吉，循序上行"), (20, "风地观", 0, "观望待时，按兵不动")],
    6: [(5, "水天需", 0, "需于郊，等待时机"), (60, "水泽节", 0, "节制有度，区间震荡"),
        (63, "水火既济", -1, "初吉终乱，盛极防衰"), (3, "水雷屯", -1, "屯难始生，艰于起步"),
        (48, "水风井", 0, "井养不穷，底部徘徊"), (29, "坎为水", -2, "习坎重险，险中又险"),
        (39, "水山蹇", -2, "蹇难当前，举步维艰"), (8, "水地比", 1, "比辅亲和，吉")],
    7: [(26, "山天大畜", 1, "大畜利贞，蓄势待发"), (41, "山泽损", -1, "损下益上，先损后益"),
        (22, "山火贲", 0, "贲饰外表，虚有其华"), (27, "山雷颐", 0, "颐养自守，慎言节食"),
        (18, "山风蛊", -1, "蛊坏积弊，需整饬"), (4, "山水蒙", -1, "蒙昧未明，方向不清"),
        (52, "艮为山", -1, "艮止其所，行情停滞"), (23, "山地剥", -2, "剥落侵蚀，不利有攸往")],
    8: [(11, "地天泰", 2, "天地交泰，上下同心"), (19, "地泽临", 2, "临大亨，阳气渐长"),
        (36, "地火明夷", -2, "明入地中，光明受损"), (24, "地雷复", 1, "一阳来复，反转之机"),
        (46, "地风升", 2, "升而不已，积小成大"), (7, "地水师", -1, "师出以律，多空鏖战"),
        (15, "地山谦", 1, "谦亨，君子有终"), (2, "坤为地", 0, "厚德载物，柔顺承势")],
}
HEX = {u: {l + 1: row[l] for l in range(8)} for u, row in _HEX_ROWS.items()}

GEN = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}   # A 生 B
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}    # A 克 B


def _mod(n, m):
    r = n % m
    return m if r == 0 else r


def symbol_number(code):
    """标的代码转为起卦数（大盘指数与个股都参与，使不同标的得到不同卦）"""
    return sum(ord(c) for c in (code or "")) % 64


def tiyong(ti, yong):
    if GEN[yong] == ti:
        return 1.0, "用生体 · 大吉"
    if ti == yong:
        return 0.5, "体用比和 · 吉"
    if KE[ti] == yong:
        return 0.3, "体克用 · 小吉"
    if GEN[ti] == yong:
        return -0.5, "体生用 · 泄气"
    return -1.0, "用克体 · 凶"


def iching_reading(d, code="", hour_branch=6):
    """梅花易数·时间起卦(公历简化版)。hour_branch: 1..12, 子=1 … 巳=6 … 亥=12"""
    _, ybr = year_ganzhi(d.year)
    Y = ybr + 1
    k = symbol_number(code)
    base = Y + d.month + d.day + k
    up = _mod(base, 8)
    lo = _mod(base + hour_branch, 8)
    mv = _mod(base + hour_branch, 6)
    lines = list(TRIGRAMS[lo][4] + TRIGRAMS[up][4])  # 自下而上 6 爻
    ch = lines[:]
    ch[mv - 1] = 1 - ch[mv - 1]
    c_lo, c_up = LINES_TO_TRI[tuple(ch[:3])], LINES_TO_TRI[tuple(ch[3:])]
    hx, chx = HEX[up][lo], HEX[c_up][c_lo]
    nuclear = HEX[LINES_TO_TRI[tuple(lines[2:5])]][LINES_TO_TRI[tuple(lines[1:4])]]   # 互卦
    # 动爻所在为用，另一卦为体
    if mv <= 3:
        ti_t, yong_t = up, lo
    else:
        ti_t, yong_t = lo, up
    ti_e, yong_e = TRIGRAMS[ti_t][3], TRIGRAMS[yong_t][3]
    ty_score, ty_text = tiyong(ti_e, yong_e)
    gz, ds, db = day_ganzhi(d)
    day_e = BRANCH_ELEM[db]
    if day_e == ti_e or GEN[day_e] == ti_e:
        day_adj, day_text = 0.15, f"日辰{gz}({day_e})扶体，体旺"
    elif KE[day_e] == ti_e:
        day_adj, day_text = -0.15, f"日辰{gz}({day_e})克体，体衰"
    else:
        day_adj, day_text = 0.0, f"日辰{gz}({day_e})与体平"
    raw = 0.40 * hx[2] / 2 + 0.35 * ty_score + 0.25 * chx[2] / 2 + day_adj
    score = max(-1.0, min(1.0, raw))
    return {
        "upper": up, "lower": lo, "moving": mv, "lines": lines, "changed_lines": ch,
        "hex": hx, "changed": chx, "nuclear": nuclear, "ti": TRIGRAMS[ti_t], "yong": TRIGRAMS[yong_t],
        "tiyong": ty_text, "day_text": day_text, "ganzhi": gz, "score": score,
        "hex_id": hx[0],
    }


# ───────────────────────────── 占星 ─────────────────────────────
# JPL 近似开普勒轨道根数 (1800-2050)：a, e, I, L, 近日点经度, 升交点经度 及每世纪变化率
_ELEM = {
    "水星": ((0.38709927, 0.20563593, 7.00497902, 252.25032350, 77.45779628, 48.33076593),
             (0.00000037, 0.00001906, -0.00594749, 149472.67411175, 0.16047689, -0.12534081)),
    "金星": ((0.72333566, 0.00677672, 3.39467605, 181.97909950, 131.60246718, 76.67984255),
             (0.00000390, -0.00004107, -0.00078890, 58517.81538729, 0.00268329, -0.27769418)),
    "地球": ((1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0.0),
             (0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0.0)),
    "火星": ((1.52371034, 0.09339410, 1.84969142, -4.55343205, -23.94362959, 49.55953891),
             (0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343)),
    "木星": ((5.20288700, 0.04838624, 1.30439695, 34.39644051, 14.72847983, 100.47390909),
             (-0.00011607, -0.00013253, -0.00183714, 3034.74612775, 0.21252668, 0.20469106)),
    "土星": ((9.53667594, 0.05386179, 2.48599187, 49.95424423, 92.59887831, 113.66242448),
             (-0.00125060, -0.00050991, 0.00193609, 1222.49362201, -0.41897216, -0.28867794)),
}
PLANET_GLYPH = {"太阳": "☉", "月亮": "☽", "水星": "☿", "金星": "♀", "火星": "♂", "木星": "♃", "土星": "♄"}
SIGNS = ["白羊", "金牛", "双子", "巨蟹", "狮子", "处女", "天秤", "天蝎", "射手", "摩羯", "水瓶", "双鱼"]
SIGN_GLYPH = "♈♉♊♋♌♍♎♏♐♑♒♓"
SIGN_ELEM = ["火", "土", "风", "水"] * 3
MOON_PHASES = ["新月", "娥眉月", "上弦月", "盈凸月", "满月", "亏凸月", "下弦月", "残月"]


def _jd(d):
    return d.toordinal() + 1721424.5 + 0.5  # 当日 12:00 UT


def _helio(name, T):
    (a, e, I, L, wb, O), (da, de, dI, dL, dwb, dO) = _ELEM[name]
    a += da * T; e += de * T; I += dI * T; L += dL * T; wb += dwb * T; O += dO * T
    M = math.radians((L - wb) % 360)
    E = M + e * math.sin(M)
    for _ in range(8):
        E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    xp, yp = a * (math.cos(E) - e), a * math.sqrt(1 - e * e) * math.sin(E)
    w, O, I = math.radians(wb - O), math.radians(O), math.radians(I)
    cw, sw, cO, sO, cI, sI = math.cos(w), math.sin(w), math.cos(O), math.sin(O), math.cos(I), math.sin(I)
    x = (cw * cO - sw * sO * cI) * xp + (-sw * cO - cw * sO * cI) * yp
    y = (cw * sO + sw * cO * cI) * xp + (-sw * sO + cw * cO * cI) * yp
    z = (sw * sI) * xp + (cw * sI) * yp
    return x, y, z


def _moon_lon(jd):
    d = jd - 2451545.0
    L = 218.316 + 13.176396 * d
    Mm = math.radians(134.963 + 13.064993 * d)
    Ms = math.radians(357.529 + 0.98560028 * d)
    D = math.radians(297.850 + 12.190749 * d)
    F = math.radians(93.272 + 13.229350 * d)
    lon = (L + 6.289 * math.sin(Mm) + 1.274 * math.sin(2 * D - Mm) + 0.658 * math.sin(2 * D)
           + 0.214 * math.sin(2 * Mm) - 0.186 * math.sin(Ms) - 0.114 * math.sin(2 * F))
    return lon % 360


def geo_longitudes(jd):
    T = (jd - 2451545.0) / 36525
    ex, ey, _ = _helio("地球", T)
    out = {"太阳": math.degrees(math.atan2(-ey, -ex)) % 360, "月亮": _moon_lon(jd)}
    for p in ("水星", "金星", "火星", "木星", "土星"):
        x, y, _ = _helio(p, T)
        out[p] = math.degrees(math.atan2(y - ey, x - ex)) % 360
    return out


ASPECTS = [(0, "合", 7), (60, "六合", 4), (90, "刑", 6), (120, "拱", 6), (180, "冲", 7)]
_ASPECT_PAIRS = [("太阳", "木星"), ("月亮", "木星"), ("金星", "木星"), ("太阳", "金星"), ("月亮", "金星"),
                 ("太阳", "土星"), ("月亮", "土星"), ("火星", "土星"), ("太阳", "火星"), ("月亮", "火星"),
                 ("水星", "土星"), ("水星", "木星")]
_BENEFIC = {0: 0.30, 60: 0.20, 90: -0.10, 120: 0.30, 180: -0.10}
_MALEFIC = {0: -0.30, 60: 0.10, 90: -0.30, 120: 0.10, 180: -0.30}


def astro_reading(d):
    jd = _jd(d)
    lon = geo_longitudes(jd)
    lon_next = geo_longitudes(jd + 1)
    planets = []
    retro = []
    for p, L in lon.items():
        dl = (lon_next[p] - L + 540) % 360 - 180
        rx = dl < 0 and p not in ("太阳", "月亮")
        if rx:
            retro.append(p)
        planets.append({"name": p, "glyph": PLANET_GLYPH[p], "lon": L, "sign": int(L // 30),
                        "deg": L % 30, "retro": rx})
    phase = (lon["月亮"] - lon["太阳"]) % 360
    phase_name = MOON_PHASES[int(((phase + 22.5) % 360) // 45)]
    illum = (1 - math.cos(math.radians(phase))) / 2
    s, notes = 0.0, []
    if phase < 30 or phase > 330:
        s += 0.30; notes.append("新月：新周期启动 +")
    elif 150 < phase < 210:
        s -= 0.30; notes.append("满月：情绪见顶 −")
    s += 0.15 if phase < 180 else -0.15
    moon_sign = int(lon["月亮"] // 30)
    me = SIGN_ELEM[moon_sign]
    s += {"火": 0.20, "风": 0.10, "土": 0.0, "水": -0.20}[me]
    notes.append(f"月亮入{SIGNS[moon_sign]}座({me}象)")
    rx_pen = {"水星": -0.50, "火星": -0.25, "金星": -0.20, "木星": -0.10, "土星": 0.0}
    for p in retro:
        s += rx_pen[p]
        if p == "水星":
            notes.append("水星逆行：沟通失灵，交易易出错 −")
        elif rx_pen[p]:
            notes.append(f"{p}逆行 −")
    aspects = []
    for a, b in _ASPECT_PAIRS:
        diff = abs((lon[a] - lon[b] + 180) % 360 - 180)
        for ang, nm, orb in ASPECTS:
            if abs(diff - ang) <= orb:
                malefic = ("土星" in (a, b) or "火星" in (a, b)) and not ("木星" in (a, b) or "金星" in (a, b))
                v = (_MALEFIC if malefic else _BENEFIC)[ang]
                if "月亮" in (a, b):
                    v *= 0.5
                s += v
                aspects.append((a, nm, b, v))
                break
    score = math.tanh(s)
    return {"planets": planets, "phase": phase, "phase_name": phase_name, "illum": illum,
            "moon_sign": moon_sign, "retro": retro, "aspects": aspects, "notes": notes,
            "score": score, "mercury_rx": "水星" in retro}


# ───────────────────────────── 塔罗 ─────────────────────────────
_MAJOR = [("愚人", 0.3, "新的开始，大胆冒险"), ("魔术师", 0.6, "主动创造，资源整合"),
          ("女祭司", 0.0, "静观其变，内情未明"), ("女皇", 0.7, "丰饶增长，滋养繁荣"),
          ("皇帝", 0.4, "秩序稳固，主力控盘"), ("教皇", 0.1, "遵循传统，按章办事"),
          ("恋人", 0.3, "抉择与共识"), ("战车", 0.8, "强势推进，突破阻力"),
          ("力量", 0.5, "以柔克刚，韧性十足"), ("隐士", -0.3, "退隐观望，量能萎缩"),
          ("命运之轮", 0.2, "周期轮转，临近变盘"), ("正义", 0.0, "价值回归，多空均衡"),
          ("倒吊人", -0.4, "停滞僵持，换位思考"), ("死神", -0.6, "旧势终结，破而后立"),
          ("节制", 0.2, "平衡调和，温和运行"), ("恶魔", -0.5, "贪婪与杠杆陷阱"),
          ("高塔", -1.0, "突变崩塌，黑天鹅"), ("星星", 0.6, "希望重燃，修复行情"),
          ("月亮", -0.5, "迷雾不安，真假难辨"), ("太阳", 1.0, "光明普照，全面上扬"),
          ("审判", 0.3, "觉醒重估，价值重塑"), ("世界", 0.8, "圆满达成，周期完成")]
ROMAN = ["0", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII",
         "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI"]
_SUITS = [("权杖", 0.20, "行动·激情", "火"), ("圣杯", 0.10, "情绪·人气", "水"),
          ("宝剑", -0.30, "冲突·理性", "风"), ("星币", 0.15, "财富·实物", "土")]
_RANKS = [("王牌", 0.5, "萌芽"), ("二", 0.0, "抉择"), ("三", 0.3, "扩张"), ("四", 0.1, "稳固"),
          ("五", -0.5, "冲突受挫"), ("六", 0.3, "恢复胜利"), ("七", -0.1, "考验坚守"),
          ("八", 0.1, "变动加速"), ("九", 0.3, "临近完成"), ("十", 0.0, "极致终局"),
          ("侍从", 0.1, "消息萌动"), ("骑士", 0.2, "快速行动"), ("王后", 0.2, "沉稳掌控"),
          ("国王", 0.3, "权威主导")]
_OVERRIDE = {"宝剑十": -1.0, "宝剑三": -0.8, "宝剑九": -0.7, "星币五": -0.7, "星币十": 0.8,
             "圣杯十": 0.6, "权杖六": 0.7, "星币王牌": 0.8, "圣杯五": -0.6, "权杖十": -0.3,
             "宝剑八": -0.6, "宝剑王牌": 0.2}

DECK = []
for i, (n, sc, m) in enumerate(_MAJOR):
    DECK.append({"id": i, "name": n, "score": sc, "meaning": m, "arcana": "大", "label": ROMAN[i], "suit": "大阿卡纳"})
for si, (sn, sb, skw, sel) in enumerate(_SUITS):
    for ri, (rn, rb, rkw) in enumerate(_RANKS):
        nm = sn + rn
        sc = _OVERRIDE.get(nm, max(-1.0, min(1.0, sb + rb)))
        DECK.append({"id": 22 + si * 14 + ri, "name": nm, "score": sc, "meaning": f"{skw} · {rkw}",
                     "arcana": "小", "label": rn, "suit": sn})

SPREAD = [("过去", 0.2), ("现在", 0.3), ("趋势", 0.5)]


def _numerology_card(d):
    n = sum(int(c) for c in d.strftime("%Y%m%d"))
    while n > 21:
        n = sum(int(c) for c in str(n))
    return n


def tarot_reading(d, code=""):
    seed = int(hashlib.sha256(f"{d.isoformat()}|{code}".encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    idx = rng.sample(range(78), 3)
    cards, spread_score = [], 0.0
    for (pos, w), i in zip(SPREAD, idx):
        c = DECK[i]
        rev = rng.random() < 0.4
        v = (-0.7 * c["score"] - 0.1) if rev else c["score"]
        spread_score += w * v
        cards.append({**c, "pos": pos, "reversed": rev, "value": v})
    num = _numerology_card(d)
    nc = DECK[num]
    score = max(-1.0, min(1.0, 0.8 * spread_score + 0.2 * nc["score"]))
    return {"cards": cards, "num_card": nc, "score": score, "present_id": cards[1]["id"]}


# ───────────────────────────── 六爻 · 纳甲筮法 ─────────────────────────────
# 金钱课：每爻掷三枚铜钱（字=2 背=3），和为 6 老阴(动) / 7 少阳 / 8 少阴 / 9 老阳(动)
# 京房八宫定卦宫与世应，纳甲装支，五行定六亲，日干起六神，月建/日辰论旺衰，以「妻财」为用神占财运
LY_PALACE_ORDER = [1, 6, 7, 4, 5, 3, 8, 2]          # 乾 坎 艮 震 巽 离 坤 兑
LY_GEN_NAMES = ["本宫", "一世", "二世", "三世", "四世", "五世", "游魂", "归魂"]
# 纳甲：每卦 (内卦初二三爻地支, 外卦四五六爻地支)，地支以 BRANCHES 下标表示
NAJIA = {1: ((0, 2, 4), (6, 8, 10)), 6: ((2, 4, 6), (8, 10, 0)), 7: ((4, 6, 8), (10, 0, 2)),
         4: ((0, 2, 4), (6, 8, 10)), 5: ((1, 11, 9), (7, 5, 3)), 3: ((3, 1, 11), (9, 7, 5)),
         8: ((7, 5, 3), (1, 11, 9)), 2: ((5, 3, 1), (11, 9, 7))}
SPIRITS = ["青龙", "朱雀", "勾陈", "螣蛇", "白虎", "玄武"]
_SPIRIT_START = [0, 0, 1, 1, 2, 3, 4, 4, 5, 5]       # 甲乙青龙 丙丁朱雀 戊勾陈 己螣蛇 庚辛白虎 壬癸玄武
# 节气月建（近似公历日期）：小寒丑 立春寅 惊蛰卯 清明辰 立夏巳 芒种午 小暑未 立秋申 白露酉 寒露戌 立冬亥 大雪子
_MONTH_BOUNDS = [(1, 6, 1), (2, 4, 2), (3, 6, 3), (4, 5, 4), (5, 6, 5), (6, 6, 6), (7, 7, 7), (8, 8, 8),
                 (9, 8, 9), (10, 8, 10), (11, 7, 11), (12, 7, 0)]
_JIN = {(11, 0), (2, 3), (5, 6), (8, 9), (1, 4), (4, 7), (7, 10), (10, 1)}   # 化进神
_REL_MOVE = {"子孙": (0.35, "子孙(原神)发动生财 +"), "兄弟": (-0.35, "兄弟(忌神)发动劫财 −"),
             "官鬼": (-0.10, "官鬼发动泄财气 −"), "妻财": (0.20, "财爻另动 +"), "父母": (0.0, "")}
_REL_SHI = {"妻财": (0.20, "世持妻财，财来就我 +"), "子孙": (0.10, "世持子孙，福神临身 +"),
            "兄弟": (-0.25, "世持兄弟，破耗之象 −"), "官鬼": (-0.10, "世持官鬼，忧疑多阻 −"), "父母": (0.0, "")}


def _build_palaces():
    tab = {}
    for p in LY_PALACE_ORDER:
        base = list(TRIGRAMS[p][4]) * 2
        seq = []
        cur = base[:]
        seq.append((cur[:], 6))
        for k in range(5):                      # 一世 … 五世：自初爻起逐爻变
            cur[k] = 1 - cur[k]
            seq.append((cur[:], k + 1))
        cur[3] = 1 - cur[3]                      # 游魂：五世卦四爻复变
        seq.append((cur[:], 4))
        cur[:3] = base[:3]                       # 归魂：内卦复归本宫
        seq.append((cur[:], 3))
        for g, (ln, shi) in enumerate(seq):
            tab[tuple(ln)] = (p, shi, g)
    return tab


LY_PALACE = _build_palaces()
assert len(LY_PALACE) == 64


def month_branch(d):
    b = 0
    for m, dd, br in _MONTH_BOUNDS:
        if (d.month, d.day) >= (m, dd):
            b = br
    return b


def _relative(pe, le):
    if le == pe:
        return "兄弟"
    if GEN[pe] == le:
        return "子孙"
    if KE[pe] == le:
        return "妻财"
    if KE[le] == pe:
        return "官鬼"
    return "父母"


def _hex_of(lines):
    lo, up = LINES_TO_TRI[tuple(lines[:3])], LINES_TO_TRI[tuple(lines[3:])]
    return HEX[up][lo]


def _najia(lines):
    lo, up = LINES_TO_TRI[tuple(lines[:3])], LINES_TO_TRI[tuple(lines[3:])]
    return list(NAJIA[lo][0]) + list(NAJIA[up][1])


def _clash(a, b):
    return (a - b) % 12 == 6


def _strength(br, moving, mb, db, void):
    """用神旺衰：月建、日辰、月破、日破/暗动、旬空"""
    le, me, de = BRANCH_ELEM[br], BRANCH_ELEM[mb], BRANCH_ELEM[db]
    s, notes = 0.0, []
    if le == me:
        s += 0.5; notes.append((f"临月建{BRANCHES[mb]}，旺", 0.5))
    elif GEN[me] == le:
        s += 0.3; notes.append((f"月建{BRANCHES[mb]}生之，相", 0.3))
    elif KE[me] == le:
        s -= 0.5; notes.append((f"月建{BRANCHES[mb]}克之，死", -0.5))
    else:
        s -= 0.1; notes.append((f"月令{BRANCHES[mb]}不扶，休囚", -0.1))
    if _clash(br, mb) and not moving:
        s -= 0.3; notes.append(("月破", -0.3))
    if le == de or GEN[de] == le:
        s += 0.3; notes.append((f"日辰{BRANCHES[db]}扶生", 0.3))
    elif KE[de] == le:
        s -= 0.3; notes.append((f"日辰{BRANCHES[db]}克之", -0.3))
    if _clash(br, db):
        if moving or s > 0:
            s += 0.15; notes.append(("旺而逢日冲，暗动", 0.15))
        else:
            s -= 0.3; notes.append(("衰而逢日冲，日破", -0.3))
    if br in void and not moving:
        s -= 0.3; notes.append(("旬空", -0.3))
    return s, notes


def liuyao_reading(d, code="", hour_branch=6):
    seed = int(hashlib.sha256(f"liuyao|{d.isoformat()}|{code}|{hour_branch}".encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    coins = [sum(rng.choice((2, 3)) for _ in range(3)) for _ in range(6)]
    lines = [c % 2 for c in coins]                     # 7/9 为阳
    moving = [c in (6, 9) for c in coins]
    ch_lines = [1 - v if m else v for v, m in zip(lines, moving)]
    palace, shi, gen = LY_PALACE[tuple(lines)]
    ying = (shi + 2) % 6 + 1
    pe = TRIGRAMS[palace][3]
    brs, cbrs = _najia(lines), _najia(ch_lines)
    gz, ds, db = day_ganzhi(d)
    di = (d.toordinal() - _JIAZI_REF) % 60
    xs = di - di % 10
    void = ((xs + 10) % 12, (xs + 11) % 12)
    mb = month_branch(d)
    sp0 = _SPIRIT_START[ds]
    rows = []
    for i in range(6):
        b, cb = brs[i], cbrs[i]
        rows.append({"pos": i + 1, "yang": lines[i], "moving": moving[i], "coin": coins[i],
                     "branch": b, "elem": BRANCH_ELEM[b], "rel": _relative(pe, BRANCH_ELEM[b]),
                     "spirit": SPIRITS[(sp0 + i) % 6], "shi": i + 1 == shi, "ying": i + 1 == ying,
                     "cbranch": cb, "celem": BRANCH_ELEM[cb], "crel": _relative(pe, BRANCH_ELEM[cb]),
                     "void": b in void})
    notes = []
    # ── 用神：妻财。多现取动爻 > 持世 > 最旺；不上卦则取本宫首卦伏神
    cands = [r for r in rows if r["rel"] == "妻财"]
    hidden = None
    if cands:
        def key(r):
            return (r["moving"], r["shi"], _strength(r["branch"], r["moving"], mb, db, void)[0])
        y = max(cands, key=key)
        ys, yn = _strength(y["branch"], y["moving"], mb, db, void)
    else:
        pure = _najia(list(TRIGRAMS[palace][4]) * 2)
        pos = next(i for i in range(6) if _relative(pe, BRANCH_ELEM[pure[i]]) == "妻财")
        hb_ = pure[pos]
        y = rows[pos]
        hidden = {"pos": pos + 1, "branch": hb_, "elem": BRANCH_ELEM[hb_]}
        ys, yn = _strength(hb_, False, mb, db, void)
        ys *= 0.6
        yn = [(f"妻财不上卦，伏于{['初', '二', '三', '四', '五', '上'][pos]}爻{BRANCHES[y['branch']]}{y['rel']}之下", -0.15)] + \
             [(t, v * 0.6) for t, v in yn]
        ys -= 0.15
    notes += yn
    s = ys
    yb = hidden["branch"] if hidden else y["branch"]
    ye = BRANCH_ELEM[yb]
    if not hidden and y["moving"]:
        ce = y["celem"]
        if GEN[ce] == ye:
            v, t = 0.4, "财爻化回头生"
        elif KE[ce] == ye:
            v, t = -0.5, "财爻化回头克"
        elif ce == ye:
            v, t = ((0.3, "财爻化进神") if (y["branch"], y["cbranch"]) in _JIN else
                    (-0.3, "财爻化退神") if (y["cbranch"], y["branch"]) in _JIN else (0.0, "财爻化比和"))
        elif GEN[ye] == ce:
            v, t = -0.15, "财爻化泄"
        else:
            v, t = 0.0, "财爻化财"
        if v:
            s += v; notes.append((t, v))
    for r in rows:
        if r["moving"] and r is not y:
            v, t = _REL_MOVE[r["rel"]]
            if v:
                s += v; notes.append((t, v))
    v, t = _REL_SHI[rows[shi - 1]["rel"]]
    if v:
        s += v; notes.append((t, v))
    clash6 = all(_clash(brs[i], brs[i + 3]) for i in range(3))
    harm6 = all((brs[i] + brs[i + 3]) % 12 == 1 for i in range(3))
    if clash6:
        s -= 0.15; notes.append(("六冲卦，主散", -0.15))
    elif harm6:
        s += 0.15; notes.append(("六合卦，主聚", 0.15))
    score = math.tanh(s)
    if score > 0.25:
        verdict = "财爻旺相 · 吉"
    elif score > 0.05:
        verdict = "财爻得地 · 小吉"
    elif score >= -0.05:
        verdict = "财爻平平 · 平"
    elif score >= -0.25:
        verdict = "财爻休囚 · 小凶"
    else:
        verdict = "财爻受制 · 凶"
    hx, chx = _hex_of(lines), _hex_of(ch_lines)
    return {"rows": rows, "lines": lines, "changed_lines": ch_lines, "moving": [r["pos"] for r in rows if r["moving"]],
            "hex": hx, "changed": chx, "palace": TRIGRAMS[palace][0] + "宫", "palace_elem": pe,
            "gen": LY_GEN_NAMES[gen], "shi": shi, "ying": ying, "yong": y["pos"], "hidden": hidden,
            "month": BRANCHES[mb], "ganzhi": gz, "void": BRANCHES[void[0]] + BRANCHES[void[1]],
            "notes": notes, "score": score, "verdict": verdict, "clash6": clash6, "harm6": harm6}


# ───────────────────────────── 汇总 ─────────────────────────────
def full_reading(d, code="", hour_branch=6):
    return {"date": d, "iching": iching_reading(d, code, hour_branch), "astro": astro_reading(d),
            "tarot": tarot_reading(d, code), "liuyao": liuyao_reading(d, code, hour_branch)}


def signal_vector(d, code="", hour_branch=6):
    """回测用的轻量版本：只返回分数与类别特征"""
    ic = iching_reading(d, code, hour_branch)
    asr = astro_reading(d)
    ta = tarot_reading(d, code)
    ly = liuyao_reading(d, code, hour_branch)
    return (ic["score"], asr["score"], ta["score"], ly["score"], ic["hex_id"], asr["moon_sign"],
            ta["present_id"], int(asr["mercury_rx"]))
