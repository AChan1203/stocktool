# -*- coding: utf-8 -*-
"""玄机星盘 · 梅花易数 × 六爻 × 西方星象 × 塔罗 —— 股市玄学回测与推演"""
import os
import sys
import math
import queue
import random
import threading
import traceback
import datetime as dt
from time import time as time_now
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# 无控制台(--windowed)打包时 stdout/stderr 为 None，重定向到日志文件，避免 print 崩溃
if sys.stdout is None or sys.stderr is None:
    _lf = None
    for _d in (os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "XuanjiXingpan"),
               os.environ.get("TEMP", "")):
        try:
            os.makedirs(_d, exist_ok=True)
            _lf = open(os.path.join(_d, "app.log"), "a", encoding="utf-8", buffering=1)
            break
        except Exception:
            continue
    if _lf is None:
        _lf = open(os.devnull, "w")
    sys.stdout = sys.stdout or _lf
    sys.stderr = sys.stderr or _lf

try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.dates as mdates
import numpy as np

import mystic
import data
import engine
import market_clock as mc
import ta as techta
import webbrowser

# ───────────────────────────── 调色板 ─────────────────────────────
BG = "#0b0f24"
BG2 = "#0f1530"
PANEL = "#141b3c"
PANEL2 = "#1a2350"
LINE = "#2a3670"
GOLD = "#d9b45b"
GOLD2 = "#f3d98b"
GOLD_DIM = "#8f7a45"
TEXT = "#e8e4d6"
MUTED = "#8d93b8"
RED = "#e8484f"      # 涨（中国习惯：红涨绿跌）
GREEN = "#2fbf71"
PURPLE = "#7c5cd6"
CYAN = "#58c4dc"
ELEM_COLOR = {"火": "#ef6b4f", "土": "#c9a35a", "风": "#7fc8e8", "水": "#5a7cf0", "金": "#e6d9a8", "木": "#58c27d"}
UI = "Microsoft YaHei UI"
SYM = "Segoe UI Symbol"

APP_NAME = "玄机星盘"
VERSION = "v1.1.0"
BUILD_DATE = "2026-12-07"
AUTHOR = "AC1203"
LINKS = [("GitHub", "github.com/AChan1203", "https://github.com/AChan1203"),
         ("哔哩哔哩", "space.bilibili.com/544148604", "https://space.bilibili.com/544148604"),
         ("邮箱", "ac1203@126.com", "mailto:ac1203@126.com")]
DISCLAIMER = "实验性项目仅供娱乐 · 证券市场有风险 · 亏损风险自担"

matplotlib.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "Microsoft YaHei UI", "SimHei", "DejaVu Sans"],
    "axes.unicode_minus": False, "figure.facecolor": PANEL, "axes.facecolor": BG2,
    "axes.edgecolor": LINE, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "text.color": TEXT, "axes.titlecolor": GOLD2, "axes.titlesize": 11, "axes.titleweight": "bold",
    "grid.color": "#243064", "grid.linestyle": "--", "grid.alpha": 0.6, "legend.frameon": False,
    "font.size": 9,
})

TAROT_GLYPH = ["✧", "✦", "☾", "♀", "♔", "✝", "♡", "♞", "♌", "✶", "☸", "⚖", "☥", "☠", "⚗", "♆",
               "⚡", "★", "☽", "☀", "♫", "⊕"]
SUIT_GLYPH = {"权杖": "♣", "圣杯": "♥", "宝剑": "♠", "星币": "♦"}

HELP_TEXT = [
    ("h1", f"{APP_NAME} {VERSION} · 方法与声明"),
    ("card", ""),
    ("p", "本软件把四套古老的占验体系转换成「只依赖日期」的确定性信号，再用真实行情逐日回测，"
          "检验它们对 A股 / 港股 / 美股 涨跌的解释力，并据此给出未来逐日的上涨概率。"),
    ("h2", "☯  东方 · 梅花易数时间起卦"),
    ("p", "以 年支数 + 月 + 日 (+ 标的代码数) 之和除 8 取上卦，加时辰数除 8 取下卦，除 6 取动爻。"
          "A股/港股取开盘的巳时，美股取北京时间亥时。得本卦、变卦后，以动爻所在为用卦、另一卦为体卦，"
          "按五行生克判体用：用生体大吉、比和吉、体克用小吉、体生用泄、用克体凶；再参日辰旺衰。"
          "64 卦各自赋予传统断语与多空倾向，三者加权得卦象分（−1 ~ +1）。"
          "注：为便于程序化回测，采用公历月日代替农历，属简化起法。"),
    ("h2", "☲  东方 · 六爻纳甲筮法（金钱课）"),
    ("p", "以「日期 + 代码 + 时辰」做 SHA-256 种子模拟掷三枚铜钱六次（字 2 背 3），得 6 老阴 / 7 少阳 / 8 少阴 / 9 老阳，"
          "6、9 为动爻并生成变卦。按京房八宫定卦宫与世应，纳甲装地支，以卦宫五行定六亲（父母·兄弟·子孙·妻财·官鬼），"
          "以日干起六神（青龙·朱雀·勾陈·螣蛇·白虎·玄武）。占财以「妻财」为用神：不上卦则取本宫首卦伏神（打折）；"
          "按节气月建与日辰论旺相休囚，计月破、日破/暗动、旬空；财爻动则看回头生克与进退神；"
          "子孙(原神)发动生财 +、兄弟(忌神)发动劫财 −；世爻所持六亲与六冲/六合卦再作修正，tanh 压缩为六爻分（−1 ~ +1）。"
          "注：月建按节气近似公历日期，金钱课以伪随机代替实掷，属程序化简化。"),
    ("h2", "✦  西方 · 天文占星"),
    ("p", "使用 NASA JPL 开普勒轨道根数实时演算太阳、月亮、水金火木土七曜的地心黄经（精度约 1°），"
          "判断星座、逆行与相位。规则：新月 +、满月 −、月盈 +/月亏 −；月亮落火/风象 +、水象 −；"
          "水星逆行 −−，火/金/木逆行 −；吉星（木、金）合拱 +，凶星（土、火）合刑冲 −。取 tanh 压缩为星象分。"),
    ("h2", "✶  塔罗 · 三张牌阵"),
    ("p", "以「日期 + 代码」做 SHA-256 种子，从 78 张完整牌组无放回抽取 过去/现在/趋势 三张，约 40% 概率逆位；"
          "再叠加日期数字学求得的「当日主牌」。按牌义加权得塔罗分。同一天同一标的永远抽到同一组牌，可复现。"),
    ("h2", "▤  回测与概率"),
    ("p", "· 逐日：当日信号 > 阈值则持多（可选 < −阈值做空），否则空仓；与买入持有对比净值、年化、回撤、夏普。\n"
          "· 命中率与「同样多空比例下随机猜测的期望命中率」比较，并给出二项检验 p 值。p < 0.05 才算统计显著。\n"
          "· 概率模型：四派分数 + 卦象历史胜率(贝叶斯收缩) + 水逆因子，做 L2 正则逻辑回归；"
          "用前 70% 样本训练、后 30% 做样本外检验（准确率、AUC、Brier）。AUC≈0.5 即等同抛硬币。\n"
          "· 未来推演：将每日上涨概率映射为期望收益，结合近一年波动率画出 ±1σ 区间。"),
    ("h2", "⚖  技术分析对比（可选，默认关闭）"),
    ("p", "勾选侧栏「技术分析对比」后，额外计算 7 项主流技术指标，仅用于与卦象结果对照，不参与玄学信号与回测策略：\n"
          "· 均线排列 MA5/10/20/60、MACD(12,26,9)、RSI(14)、KDJ(9,3,3)、布林带(20,2)、量价配合（量比 × 涨跌，无成交量数据时剔除）、20 日动量。\n"
          "· 每项按经典规则打出 −1 ~ +1 的多空分（金叉/死叉、超买/超卖、多空排列、突破上下轨等），取均值映射为 0 ~ 100 的综合技术分，50 为中性。\n"
          "· 技术概率：用前一日收盘的 7 项指标分做 L2 正则逻辑回归，每 21 个交易日只用过去的数据重新拟合（无未来函数），"
          "与卦象相同口径：≥53% 看涨、≤47% 看跌，其余观望。\n"
          "· 「⚖ 技术对比」页并排展示两者的次日判断、样本外命中率、意见一致/分歧时各自的命中率与概率相关性；"
          "「历史回测」与「逐日复盘」页同时叠加技术面曲线与列。\n"
          "· 实测：经典指标对指数次日涨跌同样只有极弱的预测力，命中率通常在 50% 上下 1~2 个百分点内。它是一把参照尺，不是圣杯。"),
    ("h2", "⚠  免责声明"),
    ("warn", "卦象、六爻、星象与塔罗均不具备经过验证的金融预测能力。在作者对多个市场 10+ 年数据的测试中，"
             "四派信号的命中率与随机猜测无显著差异，样本外 AUC 接近 0.5。本软件定位为文化娱乐与"
             "「用数据检验玄学」的研究工具，所有输出均不构成任何投资建议。股市有风险，投资需谨慎。"),
    ("warn", "本项目为" + DISCLAIMER.replace(" · ", "，") + "。"),
    ("h2", "数据"),
    ("p", "行情来自腾讯证券公开日K接口（前复权），自动缓存于 %LOCALAPPDATA%\\XuanjiXingpan\\cache；"
          "也可通过「导入 CSV」使用自备数据（需含 date/日期 与 close/收盘 列；open/high/low/volume 可选）。"),
]


def rrect(c, x1, y1, x2, y2, r=10, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


def lerp_color(a, b, t):
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def pct(x, d=1):
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x * 100:.{d}f}%"


class FlatButton(tk.Label):
    def __init__(self, master, text, command=None, bg=PANEL2, fg=TEXT, hover=LINE, font=(UI, 10), padx=12, pady=6, **kw):
        super().__init__(master, text=text, bg=bg, fg=fg, font=font, padx=padx, pady=pady, cursor="hand2", **kw)
        self._bg, self._hover, self.command = bg, hover, command
        self.bind("<Enter>", lambda e: self.config(bg=self._hover))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))
        self.bind("<Button-1>", lambda e: self.command and self.command())

    def set_colors(self, bg, fg=None, hover=None):
        self._bg = bg
        if hover:
            self._hover = hover
        self.config(bg=bg, fg=fg or self.cget("fg"))


class ThinScroll(tk.Canvas):
    """细金色滚动条（替代系统滚动条）"""

    def __init__(self, master, target, width=6, **kw):
        super().__init__(master, width=width, bg=master.cget("bg"), highlightthickness=0, bd=0, **kw)
        self.target, self.lo, self.hi = target, 0.0, 1.0
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._drag)

    def set(self, lo, hi):
        self.lo, self.hi = float(lo), float(hi)
        self.draw()

    def draw(self):
        self.delete("all")
        W, H = self.winfo_width(), self.winfo_height()
        self.create_rectangle(W / 2 - 1, 0, W / 2 + 1, H, fill=LINE, outline="")
        rrect(self, 1, self.lo * H, W - 1, max(self.lo * H + 20, self.hi * H), r=W / 2 - 1, fill=GOLD_DIM, outline="")

    def _press(self, e):
        self._y0, self._lo0 = e.y, self.lo

    def _drag(self, e):
        H = max(1, self.winfo_height())
        self.target.yview_moveto(self._lo0 + (e.y - self._y0) / H)


class GoldSlider(tk.Canvas):
    """自绘金色滑杆，绑定 DoubleVar，范围 0~2，步长 0.1"""

    def __init__(self, master, var, lo=0.0, hi=2.0, step=0.1, width=150, height=26, **kw):
        super().__init__(master, width=width, height=height, bg=master.cget("bg"), highlightthickness=0, cursor="hand2", **kw)
        self.var, self.lo, self.hi, self.step = var, lo, hi, step
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self._set)
        self.bind("<B1-Motion>", self._set)
        var.trace_add("write", lambda *a: self.draw())

    def _geom(self):
        W, H = self.winfo_width(), self.winfo_height()
        return 8, W - 44, H / 2

    def _set(self, e):
        x0, x1, _ = self._geom()
        t = min(max((e.x - x0) / max(1, x1 - x0), 0), 1)
        v = round((self.lo + t * (self.hi - self.lo)) / self.step) * self.step
        self.var.set(round(v, 2))

    def draw(self):
        self.delete("all")
        x0, x1, cy = self._geom()
        try:
            v = float(self.var.get())
        except Exception:
            v = 1.0
        t = (v - self.lo) / (self.hi - self.lo)
        x = x0 + t * (x1 - x0)
        self.create_line(x0, cy, x1, cy, fill=LINE, width=4, capstyle="round")
        self.create_line(x0, cy, x, cy, fill=GOLD, width=4, capstyle="round")
        self.create_oval(x - 7, cy - 7, x + 7, cy + 7, fill=GOLD2, outline=BG, width=2)
        self.create_text(x1 + 36, cy, text=f"{v:.1f}", fill=GOLD2, font=(UI, 10, "bold"), anchor="e")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} {VERSION} · 东方卦象 × 六爻 × 西方星象 × 塔罗 · 股市玄学回测与推演 · 仅供娱乐")
        self.configure(bg=BG)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(int(sw * 0.86), 2200), min(int(sh * 0.88), 1400)
        if os.environ.get("XUANJI_GEOM"):  # 开发用：模拟小屏
            w, h = (int(v) for v in os.environ["XUANJI_GEOM"].split("x"))
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 20)}")
        self.minsize(1100, 720)
        self.s = self.winfo_fpixels("1i") / 96.0
        try:
            ico = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "icon.ico")
            if os.path.exists(ico):
                self.iconbitmap(ico)
        except Exception:
            pass
        self.q = queue.Queue()
        self.busy = False
        self.bt = None
        self.fc = None
        self.csv_df = None
        self.market = "A股"
        self.code = "sh000001"
        self.name = "上证指数"
        self.view_date = engine.future_trading_days(dt.date.today() - dt.timedelta(days=1), 1)[0]
        self._style()
        self._build()
        self.select_market(os.environ.get("XUANJI_MARKET", "A股"), run=False)
        self.after(50, self._poll)
        self.after(60, self._animate)
        self.after(300, self.refresh_today)
        self.after(1000, self._tick)
        if os.environ.get("XUANJI_AUTORUN", "1") == "1":
            self.after(700, self.run)

    def S(self, v):
        return int(v * self.s)

    # ───────────── 样式 ─────────────
    def _style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT, bordercolor=LINE,
                     rowheight=self.S(28), font=(UI, 9))
        st.configure("Treeview.Heading", background=PANEL2, foreground=GOLD2, font=(UI, 9, "bold"),
                     bordercolor=LINE, relief="flat")
        st.map("Treeview.Heading", background=[("active", LINE)])
        st.map("Treeview", background=[("selected", "#2d3a80")], foreground=[("selected", GOLD2)])
        st.configure("Vertical.TScrollbar", background=PANEL2, troughcolor=BG2, bordercolor=BG2, arrowcolor=GOLD,
                     lightcolor=PANEL2, darkcolor=PANEL2)
        st.configure("Gold.Horizontal.TProgressbar", troughcolor=BG2, background=GOLD, bordercolor=BG2,
                     lightcolor=GOLD2, darkcolor=GOLD_DIM)
        st.configure("Dark.TEntry", fieldbackground=BG2, foreground=TEXT, insertcolor=GOLD, bordercolor=LINE)
        st.configure("Dark.TSpinbox", fieldbackground=BG2, foreground=TEXT, arrowcolor=GOLD, bordercolor=LINE,
                     background=PANEL2)

    # ───────────── 布局 ─────────────
    def _build(self):
        self.header = tk.Canvas(self, height=self.S(96), bg=BG, highlightthickness=0)
        self.header.pack(fill="x")
        self.header.bind("<Configure>", lambda e: self._draw_header())
        self.header.bind("<Button-1>", self._on_header_click)
        self.stars = [(random.random(), random.random(), random.random()) for _ in range(110)]
        self.rot = 0.0

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        self.side = tk.Frame(body, bg=BG2, width=self.S(300), highlightbackground=LINE, highlightthickness=1)
        self.side.pack(side="left", fill="y")
        self.side.pack_propagate(False)
        self._build_foot()
        # 侧栏内容可滚动（小屏幕时不被截断）
        self.side_cv = tk.Canvas(self.side, bg=BG2, highlightthickness=0, bd=0)
        self.side_sb = ThinScroll(self.side, self.side_cv, width=self.S(5))
        self.side_cv.configure(yscrollcommand=self.side_sb.set)
        self.side_cv.pack(side="left", fill="both", expand=True)
        self.side_in = tk.Frame(self.side_cv, bg=BG2)
        win = self.side_cv.create_window(0, 0, window=self.side_in, anchor="nw")
        self.side_in.bind("<Configure>", lambda e: self._side_resize())
        self.side_cv.bind("<Configure>", lambda e: (self.side_cv.itemconfigure(win, width=e.width), self._side_resize()))
        self.bind_all("<MouseWheel>", self._wheel, add="+")
        self._build_side()

        main = tk.Frame(body, bg=BG)
        main.pack(side="left", fill="both", expand=True, padx=self.S(14), pady=(self.S(8), self.S(10)))
        nav = tk.Frame(main, bg=BG)
        nav.pack(fill="x")
        self.pages, self.tabs = {}, {}
        container = tk.Frame(main, bg=BG)
        container.pack(fill="both", expand=True, pady=(self.S(8), 0))
        for key, label in [("today", "☯  今日天机"), ("bt", "⌛  历史回测"), ("rv", "☑  逐日复盘"), ("fc", "✧  未来推演"), ("tc", "⚖  技术对比"), ("help", "☰  方法与声明")]:
            b = FlatButton(nav, label, command=lambda k=key: self.show(k), bg=BG, fg=MUTED, hover=PANEL,
                           font=(UI, 11, "bold"), padx=18, pady=8)
            b.pack(side="left", padx=(0, 4))
            self.tabs[key] = b
            f = tk.Frame(container, bg=BG)
            f.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.pages[key] = f
        self.nav_line = tk.Frame(main, bg=GOLD, height=2)
        self._build_today(self.pages["today"])
        self._build_bt(self.pages["bt"])
        self._build_rv(self.pages["rv"])
        self._build_fc(self.pages["fc"])
        self._build_tc(self.pages["tc"])
        self._build_help(self.pages["help"])
        self.show("today")
        self._apply_ta(jump=False)

    def show(self, key):
        self.pages[key].tkraise()
        for k, b in self.tabs.items():
            if k == key:
                b.set_colors(PANEL, GOLD2, PANEL)
            else:
                b.set_colors(BG, MUTED, PANEL)
        self.current = key
        if key == "tc" and self.bt is not None:
            self.after(10, self.tc_canvas.draw_idle)
        if key == "bt" and self.bt is not None:
            self.after(10, self.bt_canvas.draw_idle)
        if key == "rv":
            if self.bt is not None:
                self.after(10, self.rv_canvas.draw_idle)
            if self.csv_df is None and self.bt is not None:
                self.fetch_minutes()

    def _label(self, parent, text, size=9, color=MUTED, bold=False, **kw):
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                        font=(UI, size, "bold" if bold else "normal"), anchor="w", **kw)

    def _side_resize(self):
        cv = self.side_cv
        bb = cv.bbox("all")
        if not bb:
            return
        cv.configure(scrollregion=(0, 0, bb[2], bb[3]))
        need = bb[3] > cv.winfo_height() + 2
        shown = bool(self.side_sb.winfo_ismapped())
        if need and not shown:
            self.side_sb.pack(side="right", fill="y", before=cv)
        elif not need and shown:
            self.side_sb.pack_forget()
            cv.yview_moveto(0)

    def _wheel(self, e):
        w = e.widget
        try:
            path = str(w)
        except Exception:
            return
        if not path.startswith(str(self.side)) or isinstance(w, tk.Listbox):
            return
        if self.side_sb.winfo_ismapped():
            self.side_cv.yview_scroll(int(-e.delta / 120), "units")

    def _build_foot(self):
        pad = self.S(16)
        foot = tk.Frame(self.side, bg=BG2)
        foot.pack(side="bottom", fill="x", padx=pad, pady=(self.S(4), self.S(10)))
        tk.Frame(foot, bg=LINE, height=1).pack(fill="x", pady=(0, self.S(10)))
        self.run_btn = FlatButton(foot, "☯  起卦 · 回测 · 推演", command=self.run, bg=GOLD, fg=BG, hover=GOLD2,
                                  font=(UI, 12, "bold"), pady=9)
        self.run_btn.pack(fill="x")
        r2 = tk.Frame(foot, bg=BG2)
        r2.pack(fill="x", pady=(self.S(6), self.S(10)))
        FlatButton(r2, "导入 CSV", command=self.import_csv, font=(UI, 9), pady=4).pack(side="left", fill="x", expand=True)
        FlatButton(r2, "刷新数据", command=lambda: self.run(force=True), font=(UI, 9), pady=4).pack(side="left", fill="x", expand=True, padx=(4, 0))
        self.pb = ttk.Progressbar(foot, style="Gold.Horizontal.TProgressbar", mode="determinate", maximum=100)
        self.pb.pack(fill="x")
        self.status = tk.Label(foot, text="就绪", bg=BG2, fg=MUTED, font=(UI, 8), anchor="w", justify="left",
                               wraplength=self.S(260))
        self.status.pack(fill="x", pady=(self.S(4), 0))
        tk.Label(foot, text="⚠ " + DISCLAIMER, bg=BG2, fg=GOLD_DIM, font=(UI, 8), anchor="w", justify="left",
                 wraplength=self.S(264)).pack(fill="x", pady=(self.S(4), 0))
        tk.Label(foot, text=f"{APP_NAME} {VERSION} · {BUILD_DATE} · by {AUTHOR}", bg=BG2, fg="#5c6390", font=(UI, 7),
                 anchor="w").pack(fill="x")

    def _build_side(self):
        p = self.side_in
        pad = self.S(16)
        self._label(p, "市 场", 10, GOLD, True).pack(fill="x", padx=pad, pady=(self.S(14), self.S(6)))
        seg = tk.Frame(p, bg=BG2)
        seg.pack(fill="x", padx=pad)
        self.mk_btns = {}
        for i, m in enumerate(["A股", "港股", "美股"]):
            b = FlatButton(seg, m, command=lambda m=m: self.select_market(m), font=(UI, 10, "bold"), pady=7)
            b.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 3, 0))
            seg.columnconfigure(i, weight=1)
            self.mk_btns[m] = b

        # ── 三大股指概况 · 运势
        hdr = tk.Frame(p, bg=BG2)
        hdr.pack(fill="x", padx=pad, pady=(self.S(14), self.S(6)))
        self.idx_title = tk.Label(hdr, text="三大股指 · 运势", bg=BG2, fg=GOLD, font=(UI, 10, "bold"), anchor="w")
        self.idx_title.pack(side="left")
        FlatButton(hdr, "⟳", command=lambda: self.load_indices(force=True), bg=BG2, fg=MUTED, hover=PANEL,
                   font=(SYM, 10), padx=4, pady=0).pack(side="right")
        self.idx_cv = tk.Canvas(p, height=self.S(226), bg=PANEL, highlightthickness=1, highlightbackground=LINE, cursor="hand2")
        self.idx_cv.pack(fill="x", padx=pad)
        self.idx_cv.bind("<Configure>", lambda e: self._draw_indices())
        self.idx_cv.bind("<Button-1>", self._on_index_click)
        self.idx_cv.bind("<Motion>", self._on_index_hover)
        self.idx_cv.bind("<Leave>", lambda e: self._on_index_hover(None))
        self.idx_data, self.idx_hover, self._idx_cache = {}, -1, {}

        self._label(p, "标 的", 10, GOLD, True).pack(fill="x", padx=pad, pady=(self.S(14), self.S(6)))
        lf = tk.Frame(p, bg=LINE, padx=1, pady=1)
        lf.pack(fill="x", padx=pad)
        self.lst = tk.Listbox(lf, height=6, bg=PANEL, fg=TEXT, selectbackground="#2d3a80", selectforeground=GOLD2,
                              highlightthickness=0, bd=0, font=(UI, 10), activestyle="none")
        self.lst.pack(fill="x")
        self.lst.bind("<<ListboxSelect>>", self._on_list)
        self.lst.bind("<Double-Button-1>", lambda e: self.run())

        row = tk.Frame(p, bg=BG2)
        row.pack(fill="x", padx=pad, pady=(self.S(8), 0))
        self.code_var = tk.StringVar()
        e = tk.Entry(row, textvariable=self.code_var, bg=BG, fg=TEXT, insertbackground=GOLD, relief="flat",
                     font=(UI, 10), highlightthickness=1, highlightbackground=LINE, highlightcolor=GOLD)
        e.pack(side="left", fill="x", expand=True, ipady=self.S(5))
        e.bind("<Return>", lambda ev: self.on_code_enter())
        hint = "代码 / 名称，如 茅台 AAPL"
        def _ph_in(ev):
            if e.cget("fg") == MUTED:
                e.delete(0, "end"); e.config(fg=TEXT)
        def _ph_out(ev):
            if not self.code_var.get():
                e.insert(0, hint); e.config(fg=MUTED)
        e.insert(0, hint); e.config(fg=MUTED)
        e.bind("<FocusIn>", _ph_in)
        e.bind("<FocusOut>", _ph_out)
        self._code_hint = hint
        FlatButton(row, "搜索", command=self.on_code_enter, bg=PANEL2, fg=GOLD2, padx=10, pady=5).pack(side="left", padx=(4, 0))
        self.sel_label = tk.Label(p, text="", bg=BG2, fg=GOLD2, font=(UI, 11, "bold"), anchor="w")  # 列表已高亮当前标的，不再单独显示

        self._label(p, "参 数", 10, GOLD, True).pack(fill="x", padx=pad, pady=(self.S(12), self.S(4)))
        g = tk.Frame(p, bg=BG2)
        g.pack(fill="x", padx=pad)
        g.columnconfigure(1, weight=1)
        self.start_var = tk.StringVar(value="2012-01-01")
        self.hz_var = tk.IntVar(value=20)
        self.th_var = tk.DoubleVar(value=0.05)
        self.short_var = tk.BooleanVar(value=False)
        self.ta_var = tk.BooleanVar(value=os.environ.get("XUANJI_TA", "0") == "1")
        self.w_vars = [tk.DoubleVar(value=1.0) for _ in range(4)]
        for v in self.w_vars:
            v.trace_add("write", lambda *a: self._draw_indices())

        def ent(r, label, var, width=12):
            self._label(g, label, 9, TEXT).grid(row=r, column=0, sticky="w", pady=self.S(3))
            en = tk.Entry(g, textvariable=var, bg=BG, fg=TEXT, insertbackground=GOLD, relief="flat", width=width,
                          font=(UI, 10), highlightthickness=1, highlightbackground=LINE, highlightcolor=GOLD, justify="center")
            en.grid(row=r, column=1, sticky="e", ipady=self.S(3))
        ent(0, "回测起始日", self.start_var)
        ent(1, "推演天数 (1-60)", self.hz_var, 6)
        ent(2, "信号阈值", self.th_var, 6)

        names = ["☯ 易经权重", "✦ 占星权重", "✧ 塔罗权重", "☲ 六爻权重"]
        for i, (nm, var) in enumerate(zip(names, self.w_vars)):
            self._label(g, nm, 9, TEXT).grid(row=3 + i, column=0, sticky="w")
            GoldSlider(g, var, width=self.S(140), height=self.S(28)).grid(row=3 + i, column=1, sticky="e")
        tk.Checkbutton(g, text="允许做空（信号 < −阈值）", variable=self.short_var, bg=BG2, fg=TEXT,
                       selectcolor=BG, activebackground=BG2, activeforeground=GOLD2, font=(UI, 9),
                       highlightthickness=0, bd=0).grid(row=7, column=0, columnspan=2, sticky="w", pady=(self.S(4), 0))
        tk.Checkbutton(g, text="技术分析对比（主流指标，仅作参照）", variable=self.ta_var, command=self.toggle_ta, bg=BG2, fg=TEXT,
                       selectcolor=BG, activebackground=BG2, activeforeground=GOLD2, font=(UI, 9),
                       highlightthickness=0, bd=0).grid(row=8, column=0, columnspan=2, sticky="w", pady=(self.S(2), self.S(10)))

    # ───────────── 三大股指概况 · 运势 ─────────────
    FORTUNE = [(0.30, "大吉", 5, RED), (0.15, "吉", 4, "#ff7b80"), (0.05, "小吉", 4, "#f0a07a"),
               (-0.05, "平", 3, GOLD2), (-0.15, "小凶", 2, "#8fd6a8"), (-0.30, "凶", 2, "#5fe09a"), (-9, "大凶", 1, GREEN)]
    YIJI = {"大吉": ("进取 · 顺势", "犹疑"), "吉": ("布局 · 持守", "追高"), "小吉": ("小试 · 守正", "重仓"),
            "平": ("观望 · 静守", "妄动"), "小凶": ("减仓 · 谨慎", "逆势"), "凶": ("防守 · 收敛", "冒进"),
            "大凶": ("休养 · 避险", "孤注")}

    def _fortune(self, s):
        for th, name, stars, col in self.FORTUNE:
            if s >= th:
                return name, stars, col
        return self.FORTUNE[-1][1:]

    def load_indices(self, force=False, silent=False):
        m = self.market
        trio = data.INDEX_TRIO[m]
        self.idx_cv.config(height=self.S(4) + len(trio) * self.S(60) + self.S(54))
        self.idx_title.config(text=f"大盘股指 · 运势（{m}）")
        cached = self._idx_cache.get(m)
        if cached and not force and time_now() - cached[0] < 600:
            self.idx_data = cached[1]
            self._draw_indices()
            return
        if not silent:
            self.idx_data = {}
            self._draw_indices()

        def work(market=m):
            res = {}
            for name, code in trio:
                try:
                    df = data.fetch_recent(code)
                    res[code] = (name, df)
                except Exception as ex:
                    res[code] = (name, None)
            self.q.put(("indices", market, res))
        threading.Thread(target=work, daemon=True).start()

    def _idx_rows(self):
        trio = data.INDEX_TRIO[self.market]
        w = engine.norm_weights(self._weights())
        hb = self.hour_branch()
        rows = []
        for name, code in trio:
            nm, df = self.idx_data.get(code, (name, None))
            last_d = df["date"].iloc[-1].date() if df is not None and len(df) else dt.date.today() - dt.timedelta(days=1)
            nd = engine.future_trading_days(last_d, 1, self.market)[0]
            r = mystic.full_reading(nd, code, hb)
            comb = self._comb(w, r)
            rows.append(dict(name=name, code=code, df=df, next=nd, comb=float(comb), hex=r["iching"]["hex"][1]))
        return rows

    def _draw_indices(self):
        c = getattr(self, "idx_cv", None)
        if c is None or not hasattr(self, "market"):
            return
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        if W < 60:
            return
        S = self.S
        rows = self._idx_rows()
        self._idx_rows_cache = rows
        rh = S(60)
        for i, r in enumerate(rows):
            y0 = S(4) + i * rh
            if i == self.idx_hover:
                c.create_rectangle(1, y0, W - 1, y0 + rh - 2, fill=PANEL2, outline="")
            if r["code"] == getattr(self, "code", None):
                c.create_rectangle(1, y0 + S(6), S(4), y0 + rh - S(8), fill=GOLD, outline="")
            if i:
                c.create_line(S(8), y0, W - S(8), y0, fill=LINE)
            df = r["df"]
            c.create_text(S(10), y0 + S(16), text=r["name"], fill=TEXT, font=(UI, 10, "bold"), anchor="w")
            if df is not None and len(df) >= 2:
                cl = df["close"].to_numpy(dtype=float)
                last, prev = cl[-1], cl[-2]
                chg = last / prev - 1
                col = RED if chg > 0 else GREEN if chg < 0 else TEXT
                c.create_text(W - S(10), y0 + S(16), text=f"{last:,.2f}", fill=col, font=(UI, 10, "bold"), anchor="e")
                c.create_text(W - S(10), y0 + S(40), text=f"{'▲' if chg > 0 else '▼' if chg < 0 else '◆'} {chg * 100:+.2f}%",
                              fill=col, font=(UI, 9, "bold"), anchor="e")
                # 近 30 日走势迷你图
                seg = cl[-30:]
                sx0, sx1 = W * 0.40, W * 0.62
                sy0, sy1 = y0 + S(8), y0 + S(26)
                lo, hi = seg.min(), seg.max()
                span = hi - lo if hi > lo else 1
                pts = []
                for k, v in enumerate(seg):
                    pts += [sx0 + (sx1 - sx0) * k / max(1, len(seg) - 1), sy1 - (v - lo) / span * (sy1 - sy0)]
                scol = RED if seg[-1] >= seg[0] else GREEN
                c.create_line(*pts, fill=scol, width=1.4, smooth=True)
                c.create_oval(pts[-2] - 2, pts[-1] - 2, pts[-2] + 2, pts[-1] + 2, fill=scol, outline="")
            else:
                c.create_text(W - S(10), y0 + S(16), text="加载中…" if not self.idx_data else "暂无数据",
                              fill=MUTED, font=(UI, 9), anchor="e")
            fname, stars, fcol = self._fortune(r["comb"])
            bx, by = S(10), y0 + S(40)
            tw = S(14) * len(fname) + S(10)
            rrect(c, bx, by - S(9), bx + tw, by + S(9), r=S(6), fill=fcol, outline="")
            c.create_text(bx + tw / 2, by, text=fname, fill=BG, font=(UI, 9, "bold"))
            c.create_text(bx + tw + S(6), by, text="★" * stars + "☆" * (5 - stars), fill=GOLD, font=(SYM, 8), anchor="w")
            c.create_text(bx + tw + S(70), by, text=r["hex"], fill=MUTED, font=(UI, 8), anchor="w")
        # 总运势
        avg = float(np.mean([r["comb"] for r in rows]))
        fname, stars, fcol = self._fortune(avg)
        yi, ji = self.YIJI[fname]
        y = S(4) + len(rows) * rh + S(4)
        c.create_line(S(8), y - S(2), W - S(8), y - S(2), fill=GOLD_DIM, dash=(2, 3))
        nd = rows[0]["next"]
        dfs = [r["df"] for r in rows if r["df"] is not None and len(r["df"])]
        if dfs:
            ld = max(d["date"].iloc[-1] for d in dfs)
            self.idx_title.config(text=f"大盘股指 · 运势（{self.market}）  {ld.month}/{ld.day} 收盘")
        c.create_text(S(10), y + S(12), text=f"{nd.month}/{nd.day} 大盘运势", fill=MUTED, font=(UI, 9), anchor="w")
        c.create_text(S(98), y + S(12), text=f"{fname}  " + "★" * stars + "☆" * (5 - stars), fill=fcol, font=(UI, 10, "bold"), anchor="w")
        c.create_text(W - S(10), y + S(12), text=f"{avg:+.2f}", fill=fcol, font=(UI, 9, "bold"), anchor="e")
        c.create_text(S(10), y + S(34), text=f"宜 {yi}", fill=RED, font=(UI, 9), anchor="w")
        c.create_text(W / 2 + S(10), y + S(34), text=f"忌 {ji}", fill=GREEN, font=(UI, 9), anchor="w")

    def _idx_at(self, e):
        if e is None:
            return -1
        i = int((e.y - self.S(4)) // self.S(60))
        return i if 0 <= i < len(data.INDEX_TRIO[self.market]) else -1

    def _on_index_hover(self, e):
        i = self._idx_at(e)
        if i != self.idx_hover:
            self.idx_hover = i
            self._draw_indices()

    def _on_index_click(self, e):
        i = self._idx_at(e)
        if i < 0:
            return
        name, code = data.INDEX_TRIO[self.market][i]
        for k, (nm, cd) in enumerate(self.presets):
            if cd == code:
                self.lst.selection_clear(0, "end")
                self.lst.selection_set(k)
                self.lst.see(k)
                break
        self.set_symbol(name, code, run=True)

    # ───────────── 今日天机 ─────────────
    def _build_today(self, p):
        top = tk.Frame(p, bg=BG)
        top.pack(fill="x")
        self.today_title = tk.Label(top, text="", bg=BG, fg=TEXT, font=(UI, 14, "bold"), anchor="w")
        self.today_title.pack(side="left")
        nv = tk.Frame(top, bg=BG)
        nv.pack(side="right")
        FlatButton(nv, "◀ 前一日", command=lambda: self.shift_day(-1), padx=10, pady=4, font=(UI, 9)).pack(side="left")
        FlatButton(nv, "下一交易日", command=lambda: self.shift_day(0), fg=GOLD2, padx=10, pady=4, font=(UI, 9)).pack(side="left", padx=4)
        FlatButton(nv, "后一日 ▶", command=lambda: self.shift_day(1), padx=10, pady=4, font=(UI, 9)).pack(side="left")

        cards = tk.Frame(p, bg=BG)
        cards.pack(fill="both", expand=True, pady=(self.S(10), self.S(10)))
        self.cv_ic = self._card(cards, "☯  易经 · 梅花易数", 0)
        self.cv_as = self._card(cards, "✦  西洋占星 · 天象盘", 1)
        self.cv_ly = self._card(cards, "☲  六爻 · 纳甲筮法", 2)
        self.cv_ta = self._card(cards, "✧  塔罗 · 三张牌阵", 3)
        for i in range(4):
            cards.columnconfigure(i, weight=1, uniform="c")
        cards.rowconfigure(0, weight=1)
        self.verdict = tk.Canvas(p, height=self.S(150), bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        self.verdict.pack(fill="x")
        for c in (self.cv_ic, self.cv_as, self.cv_ly, self.cv_ta, self.verdict):
            c.bind("<Configure>", lambda e: self.refresh_today(redraw_only=True))

    def _card(self, parent, title, col):
        f = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        f.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else self.S(10), 0))
        tk.Label(f, text=title, bg=PANEL, fg=GOLD2, font=(UI, 11, "bold"), anchor="w").pack(fill="x", padx=self.S(14), pady=(self.S(10), 0))
        tk.Frame(f, bg=GOLD_DIM, height=1).pack(fill="x", padx=self.S(14), pady=(self.S(6), 0))
        c = tk.Canvas(f, bg=PANEL, highlightthickness=0)
        c.pack(fill="both", expand=True, padx=self.S(6), pady=self.S(6))
        return c

    def shift_day(self, k):
        if k == 0:
            base = self.bt["dates"].iloc[-1].date() if self.bt is not None else dt.date.today() - dt.timedelta(days=1)
            self.view_date = engine.future_trading_days(base, 1, market=self.market)[0]
        else:
            self.view_date += dt.timedelta(days=k)
        self.refresh_today()

    def hour_branch(self):
        return data.HOUR_BRANCH.get(self.market, 6)

    def refresh_today(self, redraw_only=False):
        if not redraw_only or not hasattr(self, "_reading") or self._reading_key != (self.view_date, self.code, self.market):
            self._reading = mystic.full_reading(self.view_date, self.code, self.hour_branch())
            self._reading_key = (self.view_date, self.code, self.market)
        r = self._reading
        d = self.view_date
        ygz, _ = mystic.year_ganzhi(d.year)
        self.today_title.config(text=f"{d.year}年{d.month}月{d.day}日  周{mystic.WEEK[d.weekday()]}   ·   "
                                     f"{ygz}年 {r['iching']['ganzhi']}日   ·   {self.name}")
        self._draw_iching(self.cv_ic, r["iching"])
        self._draw_astro(self.cv_as, r["astro"])
        self._draw_liuyao(self.cv_ly, r["liuyao"])
        self._draw_tarot(self.cv_ta, r["tarot"])
        self._draw_verdict(r)

    # ── 易经卡
    def _draw_hexagram(self, c, x, y, w, lines, moving=None, color=GOLD2, lh=14, gap=10):
        for i, v in enumerate(lines):
            yy = y + (5 - i) * (lh + gap)
            col = RED if moving == i + 1 else color
            if v:
                c.create_rectangle(x, yy, x + w, yy + lh, fill=col, outline="")
            else:
                c.create_rectangle(x, yy, x + w * 0.42, yy + lh, fill=col, outline="")
                c.create_rectangle(x + w * 0.58, yy, x + w, yy + lh, fill=col, outline="")
            if moving == i + 1:
                c.create_text(x + w + self.S(14), yy + lh / 2, text="○" if v else "✕", fill=RED, font=(UI, 10, "bold"))

    def _draw_iching(self, c, ic):
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        if W < 50:
            return
        S = self.S
        hw = min(W * 0.32, S(170))
        avail = H - S(60) - S(250)
        lh = int(max(S(10), min(S(24), avail / 9.5)))
        gap = int(lh * 0.6)
        hh = 6 * lh + 5 * gap
        top = max(S(4), (H - S(44) - (hh + S(250))) / 2)
        x0 = W * 0.09
        y0 = top + S(30)
        c.create_text(x0 + hw / 2, top + S(10), text="本 卦", fill=MUTED, font=(UI, 9))
        self._draw_hexagram(c, x0, y0, hw, ic["lines"], ic["moving"], GOLD2, lh, gap)
        x1 = W * 0.91 - hw * 0.8
        c.create_text(x1 + hw * 0.4, top + S(10), text="变 卦", fill=MUTED, font=(UI, 9))
        self._draw_hexagram(c, x1, y0 + hh * 0.1, hw * 0.8, ic["changed_lines"], None, GOLD_DIM, int(lh * 0.8), int(gap * 0.8))
        c.create_text((x0 + hw + x1) / 2 + S(6), y0 + hh / 2, text="➜", fill=GOLD_DIM, font=(SYM, 18))
        c.create_text((x0 + hw + x1) / 2 + S(6), y0 + hh / 2 + S(30), text=f"互·{ic['nuclear'][1]}", fill=MUTED, font=(UI, 8))
        up, lo = mystic.TRIGRAMS[ic["upper"]], mystic.TRIGRAMS[ic["lower"]]
        y = y0 + hh + S(30)
        c.create_text(x0 + hw / 2, y, text=ic["hex"][1], fill=GOLD2, font=(UI, 20, "bold"))
        c.create_text(x1 + hw * 0.4, y, text=ic["changed"][1], fill=GOLD, font=(UI, 14, "bold"))
        y += S(26)
        c.create_text(x0 + hw / 2, y, text=f"第 {ic['hex'][0]} 卦", fill=MUTED, font=(UI, 8))
        c.create_text(x1 + hw * 0.4, y, text=f"第 {ic['changed'][0]} 卦", fill=MUTED, font=(UI, 8))
        y += S(32)
        c.create_text(W / 2, y, text=f"上{up[1]}{up[0]}({up[2]}·{up[3]})  下{lo[1]}{lo[0]}({lo[2]}·{lo[3]})  第{ic['moving']}爻动",
                      fill=TEXT, font=(UI, 10))
        y += S(26)
        c.create_text(W / 2, y, text=f"「{ic['hex'][3]}」", fill=GOLD2, font=(UI, 11, "bold"), width=W - S(20))
        y += S(26)
        ti, yo = ic["ti"], ic["yong"]
        col = GREEN if "凶" in ic["tiyong"] or "泄" in ic["tiyong"] else RED
        c.create_text(W / 2, y, text=f"体{ti[0]}({ti[3]})  ·  用{yo[0]}({yo[3]})  →  {ic['tiyong']}", fill=col, font=(UI, 10, "bold"))
        y += S(22)
        c.create_text(W / 2, y, text=ic["day_text"], fill=MUTED, font=(UI, 9))
        self._score_bar(c, S(20), H - S(26), W - S(40), ic["score"], "卦象分")

    # ── 占星卡
    def _draw_astro(self, c, a):
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        if W < 50:
            return
        S = self.S
        R = max(S(60), min(W * 0.42, (H - S(240)) / 2))
        block = 2 * R + S(190)
        cx, cy = W / 2, max(S(6), (H - S(40) - block) / 2) + R
        asc = 0  # 以白羊 0° 置于左侧
        def pos(lon, r):
            ang = math.radians(180 - (lon - asc))
            return cx + r * math.cos(ang), cy - r * math.sin(ang)
        c.create_oval(cx - R, cy - R, cx + R, cy + R, outline=GOLD_DIM, width=2, fill=BG2)
        r_in = R * 0.76
        c.create_oval(cx - r_in, cy - r_in, cx + r_in, cy + r_in, outline=GOLD_DIM, width=1)
        c.create_oval(cx - R * 0.22, cy - R * 0.22, cx + R * 0.22, cy + R * 0.22, outline=LINE)
        for i in range(12):
            x1, y1 = pos(i * 30, r_in)
            x2, y2 = pos(i * 30, R)
            c.create_line(x1, y1, x2, y2, fill=GOLD_DIM)
            gx, gy = pos(i * 30 + 15, (R + r_in) / 2)
            c.create_text(gx, gy, text=mystic.SIGN_GLYPH[i], fill=ELEM_COLOR[mystic.SIGN_ELEM[i]], font=(SYM, max(9, int(R / 11))))
        for k in range(72):
            x1, y1 = pos(k * 5, r_in)
            x2, y2 = pos(k * 5, r_in - (5 if k % 6 else 9))
            c.create_line(x1, y1, x2, y2, fill=LINE)
        pl = {p["name"]: p for p in a["planets"]}
        for pa, nm, pb, v in a["aspects"]:
            x1, y1 = pos(pl[pa]["lon"], R * 0.24)
            x2, y2 = pos(pl[pb]["lon"], R * 0.24)
            col = {"合": GOLD2, "六合": CYAN, "拱": CYAN, "刑": RED, "冲": RED}[nm]
            c.create_line(x1, y1, x2, y2, fill=col, dash=(3, 2) if nm in ("六合", "刑") else None)
        placed = []
        for p in sorted(a["planets"], key=lambda q: q["lon"]):
            r = r_in * 0.80
            for q in placed:
                if abs((p["lon"] - q + 180) % 360 - 180) < 9:
                    r -= R * 0.13
            placed.append(p["lon"])
            x, y = pos(p["lon"], r)
            col = RED if p["retro"] else (GOLD2 if p["name"] in ("太阳", "月亮") else TEXT)
            c.create_text(x, y, text=p["glyph"], fill=col, font=(SYM, max(10, int(R / 9)), "bold"))
            if p["retro"]:
                c.create_text(x + R * 0.07, y + R * 0.05, text="R", fill=RED, font=(UI, 7, "bold"))
            mx, my = pos(p["lon"], r_in)
            c.create_oval(mx - 2, my - 2, mx + 2, my + 2, fill=col, outline="")
        # 月相
        self._moon(c, cx, cy, R * 0.16, a["phase"])
        y = cy + R + S(20)
        ms = a["moon_sign"]
        c.create_text(W / 2, y, text=f"{a['phase_name']} · 月在{mystic.SIGNS[ms]}{mystic.SIGN_GLYPH[ms]}   光照 {a['illum'] * 100:.0f}%",
                      fill=TEXT, font=(UI, 10, "bold"))
        sun = pl["太阳"]
        y += S(22)
        rx = "、".join(a["retro"]) if a["retro"] else "无"
        c.create_text(W / 2, y, text=f"太阳在{mystic.SIGNS[sun['sign']]}{sun['deg']:.0f}°   逆行：{rx}",
                      fill=RED if a["mercury_rx"] else MUTED, font=(UI, 9))
        y += S(20)
        asp = "  ".join(f"{x[0][0]}{x[1]}{x[2][0]}" for x in a["aspects"][:5]) or "无主要相位"
        c.create_text(W / 2, y, text="相位：" + asp, fill=MUTED, font=(UI, 9), width=W - S(20))
        y += S(26)
        ps = a["planets"]
        half = (len(ps) + 1) // 2
        for k, p in enumerate(ps):
            col, row = divmod(k, half)
            txt = f"{p['glyph']} {p['name']} {mystic.SIGNS[p['sign']]}{p['deg']:.0f}°{'℞' if p['retro'] else ''}"
            c.create_text(W * (0.27 + 0.48 * col), y + row * S(18), text=txt, fill=RED if p["retro"] else TEXT, font=(SYM, 9))
        self._score_bar(c, S(20), H - S(26), W - S(40), a["score"], "星象分")

    def _moon(self, c, x, y, r, phase):
        c.create_oval(x - r, y - r, x + r, y + r, fill="#1c2244", outline=GOLD_DIM)
        k = math.cos(math.radians(phase))
        pts = []
        waxing = phase < 180
        for i in range(41):
            t = -math.pi / 2 + math.pi * i / 40
            pts.append((x + (r if waxing else -r) * math.cos(t), y + r * math.sin(t)))
        for i in range(41):
            t = math.pi / 2 - math.pi * i / 40
            pts.append((x + (1 if waxing else -1) * k * r * math.cos(t), y + r * math.sin(t)))
        flat = [v for p in pts for v in p]
        c.create_polygon(flat, fill="#f2e6b8", outline="")
        c.create_oval(x - r, y - r, x + r, y + r, outline=GOLD_DIM)

    # ── 塔罗卡
    def _draw_tarot(self, c, t):
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        if W < 50:
            return
        S = self.S
        gap = S(10)
        cw = min((W - 4 * gap) / 3, (H - S(170)) / 1.65)
        ch = cw * 1.65
        x0 = (W - 3 * cw - 2 * gap) / 2
        y0 = max(S(24), (H - S(40) - (ch + S(140))) / 2 + S(20))
        for i, card in enumerate(t["cards"]):
            x = x0 + i * (cw + gap)
            c.create_text(x + cw / 2, y0 - S(12), text=card["pos"], fill=MUTED, font=(UI, 9))
            major = card["arcana"] == "大"
            rrect(c, x + 3, y0 + 4, x + cw + 3, y0 + ch + 4, r=S(10), fill="#070a18", outline="")
            rrect(c, x, y0, x + cw, y0 + ch, r=S(10), fill="#251a4d" if major else "#1b2550", outline=GOLD, width=2)
            rrect(c, x + S(5), y0 + S(5), x + cw - S(5), y0 + ch - S(5), r=S(7), fill="", outline=GOLD_DIM)
            g = TAROT_GLYPH[card["id"]] if major else SUIT_GLYPH[card["suit"]]
            gcol = GOLD2 if major else {"权杖": "#ef6b4f", "圣杯": "#5a9cf0", "宝剑": "#b8c4e0", "星币": "#e3c25a"}[card["suit"]]
            rev = card["reversed"]
            cy = y0 + ch * 0.45
            c.create_oval(x + cw / 2 - cw * 0.3, cy - cw * 0.3, x + cw / 2 + cw * 0.3, cy + cw * 0.3, outline=GOLD_DIM, dash=(2, 3))
            c.create_text(x + cw / 2, cy, text=g, fill=gcol, font=(SYM, max(14, int(cw * 0.28))), angle=180 if rev else 0)
            c.create_text(x + cw / 2, y0 + S(18), text=card["label"], fill=GOLD, font=("Georgia", 10, "bold") if major else (UI, 9),
                          angle=180 if rev else 0)
            c.create_text(x + cw / 2, y0 + ch - S(30), text=card["name"], fill=TEXT, font=(UI, max(9, int(cw / 11)), "bold"))
            c.create_text(x + cw / 2, y0 + ch - S(13), text="逆 位" if rev else "正 位", fill=GREEN if rev else GOLD2, font=(UI, 8))
            c.create_text(x + cw / 2, y0 + ch + S(18), text=card["meaning"], fill=MUTED, font=(UI, 8), width=cw + gap)
            v = card["value"]
            by, bw = y0 + ch + S(44), cw * 0.7
            bx = x + cw * 0.15
            c.create_rectangle(bx, by - 3, bx + bw, by + 3, fill=BG2, outline=LINE)
            mid = bx + bw / 2
            c.create_rectangle(min(mid, mid + v * bw / 2), by - 3, max(mid, mid + v * bw / 2), by + 3,
                               fill=RED if v > 0 else GREEN, outline="")
            c.create_line(mid, by - 6, mid, by + 6, fill=GOLD_DIM)
        nc = t["num_card"]
        c.create_text(W / 2, y0 + ch + S(80), text=f"日期数字学 · 当日主牌：{mystic.ROMAN[nc['id']]} {nc['name']}（{nc['meaning']}）",
                      fill=GOLD, font=(UI, 9), width=W - S(20))
        self._score_bar(c, S(20), H - S(26), W - S(40), t["score"], "塔罗分")

    # ── 六爻卡
    REL_COL = {"妻财": None, "子孙": "#ff7b80", "兄弟": "#5fe09a", "官鬼": "#b8c4e0", "父母": None}

    def _draw_liuyao(self, c, ly):
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        if W < 50:
            return
        S = self.S
        notes = ly["notes"][:7]
        head = S(58)
        foot = S(74) + S(19) * len(notes)
        rh = max(S(20), min(S(40), (H - S(30) - head - foot) / 6))
        top = max(S(2), (H - S(30) - head - 6 * rh - foot) / 2)
        title = ly["hex"][1] + (f"  ➜  {ly['changed'][1]}" if ly["moving"] else "  · 六爻安静")
        c.create_text(W / 2, top + S(14), text=title, fill=GOLD2, font=(UI, 15, "bold"))
        c.create_text(W / 2, top + S(40), text=f"{ly['palace']}·{ly['gen']}（{ly['palace_elem']}）  月建{ly['month']}  日辰{ly['ganzhi']}  旬空{ly['void']}",
                      fill=MUTED, font=(UI, 8), width=W - S(8))
        y0 = top + head
        x_sp, x_rel, b0, b1, x_sy, x_mv, x_ch = (W * f for f in (0.075, 0.25, 0.42, 0.61, 0.665, 0.73, 0.87))
        lh = max(S(6), min(S(12), rh * 0.40))
        rel_col = dict(self.REL_COL, 妻财=GOLD2, 父母=TEXT)
        for k in range(6):
            r = ly["rows"][5 - k]
            yy = y0 + k * rh + rh / 2
            if r["pos"] == ly["yong"] and not ly["hidden"]:
                c.create_rectangle(S(1), yy - rh / 2 + 1, W - S(1), yy + rh / 2 - 1, fill=BG2, outline=GOLD_DIM)
            c.create_text(x_sp, yy, text=r["spirit"], fill=MUTED, font=(UI, 9))
            c.create_text(x_rel, yy, text=f"{r['rel']}{mystic.BRANCHES[r['branch']]}{r['elem']}", fill=rel_col[r["rel"]], font=(UI, 10))
            if r["void"]:
                c.create_text(b0 - S(3), yy, text="空", fill=MUTED, font=(UI, 7), anchor="e")
            col = RED if r["moving"] else GOLD2
            if r["yang"]:
                c.create_rectangle(b0, yy - lh / 2, b1, yy + lh / 2, fill=col, outline="")
            else:
                c.create_rectangle(b0, yy - lh / 2, b0 + (b1 - b0) * 0.42, yy + lh / 2, fill=col, outline="")
                c.create_rectangle(b0 + (b1 - b0) * 0.58, yy - lh / 2, b1, yy + lh / 2, fill=col, outline="")
            if r["shi"] or r["ying"]:
                c.create_text(x_sy, yy, text="世" if r["shi"] else "应", fill=GOLD if r["shi"] else MUTED, font=(UI, 10, "bold"))
            if r["moving"]:
                c.create_text(x_mv, yy, text="○" if r["yang"] else "✕", fill=RED, font=(UI, 10, "bold"))
                c.create_text(x_ch, yy, text=f"{r['crel']}{mystic.BRANCHES[r['cbranch']]}{r['celem']}", fill=MUTED, font=(UI, 9))
        y = y0 + 6 * rh + S(16)
        for t, v in notes:
            c.create_text(S(14), y, text="· " + t, fill=TEXT, font=(UI, 9), anchor="w", width=W - S(70))
            c.create_text(W - S(14), y, text=f"{v:+.2f}", fill=RED if v > 0 else GREEN, font=(UI, 9), anchor="e")
            y += S(19)
        if ly["hidden"]:
            yd = f"伏神妻财{mystic.BRANCHES[ly['hidden']['branch']]}{ly['hidden']['elem']}"
        else:
            yr = ly["rows"][ly["yong"] - 1]
            yd = f"{'初二三四五上'[yr['pos'] - 1]}爻妻财{mystic.BRANCHES[yr['branch']]}{yr['elem']}"
        vc = RED if ly["score"] > 0.05 else GREEN if ly["score"] < -0.05 else GOLD2
        c.create_text(W / 2, y + S(8), text=f"用神 {yd}  →  {ly['verdict']}", fill=vc, font=(UI, 10, "bold"), width=W - S(10))
        self._score_bar(c, S(20), H - S(26), W - S(40), ly["score"], "六爻分")

    def _score_bar(self, c, x, y, w, v, label):
        S = self.S
        lw = S(54)
        c.create_text(x, y, text=label, fill=MUTED, font=(UI, 9), anchor="w")
        bx, bw = x + lw, w - lw - S(50)
        c.create_rectangle(bx, y - S(4), bx + bw, y + S(4), fill=BG2, outline=LINE)
        mid = bx + bw / 2
        col = RED if v > 0 else GREEN
        c.create_rectangle(min(mid, mid + v * bw / 2), y - S(4), max(mid, mid + v * bw / 2), y + S(4), fill=col, outline="")
        c.create_line(mid, y - S(8), mid, y + S(8), fill=GOLD_DIM)
        c.create_text(x + w, y, text=f"{v:+.2f}", fill=col, font=(UI, 10, "bold"), anchor="e")

    # ── 综合判词
    def _prob_for(self, d):
        if self.bt is None:
            return None
        sig = engine.compute_signals([d], self.code, self.hour_branch())
        return float(self.bt["model"].predict(sig)[0])

    def _weights(self):
        try:
            return tuple(float(v.get()) for v in self.w_vars)
        except Exception:
            return (1, 1, 1, 1)

    @staticmethod
    def _comb(w, r):
        return float(w[0] * r["iching"]["score"] + w[1] * r["astro"]["score"] + w[2] * r["tarot"]["score"]
                     + w[3] * r["liuyao"]["score"])

    def _draw_verdict(self, r):
        c = self.verdict
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        if W < 50:
            return
        S = self.S
        w = engine.norm_weights(self._weights())
        comb = self._comb(w, r)
        prob = self._prob_for(self.view_date)
        # 仪表盘
        cx, cy, R = S(150), H - S(30), min(S(110), H - S(44))
        segs = 40
        for i in range(segs):
            t = i / segs
            col = lerp_color(GREEN, "#4a4f70", t * 2) if t < 0.5 else lerp_color("#4a4f70", RED, (t - 0.5) * 2)
            c.create_arc(cx - R, cy - R, cx + R, cy + R, start=180 - (i + 1) * 180 / segs, extent=180 / segs + 0.5,
                         style="arc", outline=col, width=S(12))
        val = prob if prob is not None else 0.5 + comb * 0.2
        t = min(max((val - 0.3) / 0.4, 0), 1)
        ang = math.radians(180 - t * 180)
        ca, sa = math.cos(ang), math.sin(ang)
        r0, r1 = R * 0.6, R - S(14)
        c.create_line(cx + r0 * ca, cy - r0 * sa, cx + r1 * ca, cy - r1 * sa, fill=GOLD2, width=S(4), capstyle="round")
        c.create_oval(cx - S(7), cy - S(7), cx + S(7), cy + S(7), fill=GOLD, outline="")
        c.create_text(cx - R, cy + S(14), text="30%", fill=MUTED, font=(UI, 8))
        c.create_text(cx + R, cy + S(14), text="70%", fill=MUTED, font=(UI, 8))
        c.create_text(cx, cy - R * 0.36, text=f"{val * 100:.1f}%", fill=GOLD2, font=(UI, 18, "bold"))
        c.create_text(cx, cy + S(14), text="上涨概率" if prob is not None else "信号强度(未校准)", fill=MUTED, font=(UI, 8))
        # 文本
        tx = S(300)
        if val >= 0.53:
            tag, col, icon = "偏 多", RED, "▲"
        elif val <= 0.47:
            tag, col, icon = "偏 空", GREEN, "▼"
        else:
            tag, col, icon = "震 荡", GOLD2, "◆"
        c.create_text(tx, S(30), text=f"{icon} 综合判词：{tag}", fill=col, font=(UI, 18, "bold"), anchor="w")
        ic, a, ta, ly = r["iching"], r["astro"], r["tarot"], r["liuyao"]
        poem = (f"得「{ic['hex'][1]}」之「{ic['changed'][1]}」，{ic['tiyong']}；六爻筮得「{ly['hex'][1]}」，{ly['verdict'].split(' · ')[0]}；"
                f"{a['phase_name']}临{mystic.SIGNS[a['moon_sign']]}" + ("，水星逆行" if a["mercury_rx"] else "") +
                f"；塔罗现「{'逆位' if ta['cards'][1]['reversed'] else ''}{ta['cards'][1]['name']}」，趋于「{'逆位' if ta['cards'][2]['reversed'] else ''}{ta['cards'][2]['name']}」。")
        c.create_text(tx, S(52), text=poem, fill=TEXT, font=(UI, 10), anchor="nw", width=W - tx - S(260))
        extra = f"加权综合分 {comb:+.3f}"
        if self.bt is not None:
            extra += f"   ·   回测命中率 {pct(self.bt['hit_rate'])}（随机基准 {pct(self.bt['baseline_hit'])}，p={self.bt['pval']:.2f}）"
        c.create_text(tx, H - S(16), text=extra, fill=MUTED, font=(UI, 9), anchor="w")
        # 右侧四派小柱
        bx = W - S(230)
        for i, (nm, v) in enumerate([("易经", ic["score"]), ("占星", a["score"]), ("六爻", ly["score"]), ("塔罗", ta["score"])]):
            y = S(28) + i * S(30)
            c.create_text(bx, y, text=nm, fill=MUTED, font=(UI, 9), anchor="w")
            x0, w2 = bx + S(40), S(150)
            c.create_rectangle(x0, y - S(6), x0 + w2, y + S(6), fill=BG2, outline=LINE)
            mid = x0 + w2 / 2
            cc = RED if v > 0 else GREEN
            c.create_rectangle(min(mid, mid + v * w2 / 2), y - S(6), max(mid, mid + v * w2 / 2), y + S(6), fill=cc, outline="")
            c.create_line(mid, y - S(9), mid, y + S(9), fill=GOLD_DIM)

    # ───────────── 回测页 ─────────────
    def _build_bt(self, p):
        self.bt_head = tk.Label(p, text="点击左侧「起卦 · 回测 · 推演」开始", bg=BG, fg=TEXT, font=(UI, 12, "bold"),
                                anchor="w", justify="left")
        self.bt_head.pack(fill="x")
        kp = tk.Frame(p, bg=BG)
        kp.pack(fill="x", pady=(self.S(8), self.S(8)))
        self.kpis = {}
        specs = [("days", "回测交易日"), ("hit", "综合命中率"), ("base", "随机基准"), ("p", "显著性 p 值"),
                 ("auc", "样本外 AUC"), ("cagr", "策略年化"), ("bh", "持有年化"), ("mdd", "策略最大回撤")]
        for i, (k, lab) in enumerate(specs):
            f = tk.Frame(kp, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
            f.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else self.S(6), 0))
            kp.columnconfigure(i, weight=1, uniform="k")
            tk.Label(f, text=lab, bg=PANEL, fg=MUTED, font=(UI, 9)).pack(anchor="w", padx=self.S(10), pady=(self.S(6), 0))
            v = tk.Label(f, text="—", bg=PANEL, fg=GOLD2, font=(UI, 16, "bold"))
            v.pack(anchor="w", padx=self.S(10))
            s = tk.Label(f, text="", bg=PANEL, fg=MUTED, font=(UI, 8), justify="left")
            s.pack(anchor="w", padx=self.S(10), pady=(0, self.S(6)))
            self.kpis[k] = (v, s)
        fr = tk.Frame(p, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        fr.pack(fill="both", expand=True)
        self.bt_fig = Figure(figsize=(10, 6), dpi=96)
        self.bt_canvas = FigureCanvasTkAgg(self.bt_fig, master=fr)
        self.bt_canvas.get_tk_widget().configure(bg=PANEL, highlightthickness=0)
        self.bt_canvas.get_tk_widget().pack(fill="both", expand=True)

    def _render_bt(self):
        b = self.bt
        sig = "显著" if b["pval"] < 0.05 else "不显著"
        edge = b["hit_rate"] - b["baseline_hit"]
        self.bt_head.config(text=(f"{self.name}（{self.code}） {b['dates'].iloc[0]:%Y-%m-%d} → {b['dates'].iloc[-1]:%Y-%m-%d}   ·   "
                                  f"玄学综合信号命中率 {pct(b['hit_rate'])}，较随机 {edge * 100:+.2f} 个百分点，统计{sig}"))
        K = self.kpis
        K["days"][0].config(text=f"{b['n_days']}"); K["days"][1].config(text=f"出手 {b['n_called']} 天")
        K["hit"][0].config(text=pct(b["hit_rate"]), fg=RED if edge > 0 else GREEN); K["hit"][1].config(text=f"阈值 ±{b['threshold']}")
        K["base"][0].config(text=pct(b["baseline_hit"])); K["base"][1].config(text=f"上涨日占比 {pct(b['p0'])}")
        K["p"][0].config(text=f"{b['pval']:.3f}", fg=GOLD2 if b["pval"] < 0.05 else MUTED); K["p"][1].config(text=f"z = {b['z']:+.2f} · {sig}")
        o = b["oos"]
        if o:
            K["auc"][0].config(text=f"{o['auc']:.3f}", fg=GOLD2 if o["auc"] > 0.55 else MUTED)
            K["auc"][1].config(text=f"样本外准确率 {pct(o['acc'])}")
        K["cagr"][0].config(text=pct(b["cagr_s"]), fg=RED if b["cagr_s"] > b["cagr_b"] else GREEN); K["cagr"][1].config(text=f"夏普 {b['sharpe_s']:.2f}")
        K["bh"][0].config(text=pct(b["cagr_b"])); K["bh"][1].config(text=f"夏普 {b['sharpe_b']:.2f}")
        K["mdd"][0].config(text=pct(b["mdd_s"]), fg=GREEN); K["mdd"][1].config(text=f"持有回撤 {pct(b['mdd_b'])}")
        ta = self._ta()
        if ta:
            ru = ta["rule"]
            add = {"days": f"技术面出手 {ru['n']} 天", "hit": f"技术面 {pct(ru['hit'])}", "base": f"技术基准 {pct(ru['base'])}",
                   "p": f"技术 p = {ru['pval']:.3f}", "auc": f"技术样本外 {pct(techta.compare(b, ta, b['n_days'])['ta'][2])}",
                   "cagr": f"技术面 {pct(ru['cagr'])}", "bh": "（同一基准）", "mdd": f"技术面 {pct(ru['mdd'])}"}
            for k, (v, s2) in K.items():
                s2.config(text=s2.cget("text") + "\n" + add[k])

        f = self.bt_fig
        f.clear()
        f.patch.set_facecolor(PANEL)
        gs = f.add_gridspec(2, 3, hspace=0.42, wspace=0.28, left=0.05, right=0.985, top=0.93, bottom=0.08)
        d = b["dates"]
        ax = f.add_subplot(gs[0, :2])
        ax.plot(d, b["eq_b"], color=MUTED, lw=1.1, label="买入持有")
        ax.plot(d, b["eq_s"], color=GOLD, lw=1.5, label="玄学信号策略")
        if ta:
            ax.plot(d, ta["rule"]["eq"], color=CYAN, lw=1.2, alpha=0.9, label="技术面策略（对比）")
        ax.set_yscale("log"); ax.grid(True); ax.legend(loc="upper left")
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.1f}"))
        ax.yaxis.set_minor_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.1f}"))
        ax.tick_params(axis="y", which="minor", labelsize=7)
        ax.set_title("净值曲线（对数坐标）")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

        ax = f.add_subplot(gs[0, 2])
        short = {"易经卦象": "易经", "西洋占星": "占星", "塔罗牌阵": "塔罗", "六爻纳甲": "六爻"}
        names = [short.get(m["name"], m["name"]) for m in b["per_method"]] + ["综合"]
        hits = [m["hit"] for m in b["per_method"]] + [b["hit_rate"]]
        bases = [m["base"] for m in b["per_method"]] + [b["baseline_hit"]]
        if ta and ta["rule"]["n"]:
            names.append("技术"); hits.append(float(ta["rule"]["hit"])); bases.append(float(ta["rule"]["base"]))
        x = np.arange(len(names))
        ax.bar(x - 0.18, bases, 0.36, color="#3a4580", label="随机基准")
        ax.bar(x + 0.18, hits, 0.36, color=[RED if h > bb else GREEN for h, bb in zip(hits, bases)], label="实际命中")
        for xi, h in zip(x, hits):
            ax.text(xi + 0.18, h + 0.004, f"{h * 100:.1f}", ha="center", fontsize=8, color=TEXT)
        ax.set_xticks(x); ax.set_xticklabels(names)
        lo = min(hits + bases) - 0.04
        ax.set_ylim(max(0.3, lo), max(hits + bases) + 0.04)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        if ta and ta["rule"]["n"]:
            ax.axvspan(len(names) - 1.5, len(names) - 0.5, color=CYAN, alpha=0.08, lw=0)
        ax.set_title("四派命中率 vs 随机" + ("（含技术面对比）" if ta else "")); ax.grid(True, axis="y"); ax.legend(loc="upper right", fontsize=8)

        ax = f.add_subplot(gs[1, 0])
        ax.plot(d, b["roll"], color=PURPLE, lw=1)
        ax.axhline(0.5, color=GOLD_DIM, ls="--", lw=1)
        ax.fill_between(d, 0.5, b["roll"], where=np.nan_to_num(b["roll"], nan=0.5) > 0.5, color=RED, alpha=0.25)
        ax.fill_between(d, 0.5, b["roll"], where=np.nan_to_num(b["roll"], nan=0.5) < 0.5, color=GREEN, alpha=0.25)
        if ta:
            ax.plot(d, ta["rule"]["roll"], color=CYAN, lw=0.9, alpha=0.85, label="技术面")
            ax.plot([], [], color=PURPLE, lw=1, label="玄学")
            ax.legend(loc="lower left", fontsize=7, ncol=2)
        ax.set_title("滚动 60 日命中率"); ax.grid(True)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

        ax = f.add_subplot(gs[1, 1])
        bk = b["buckets"]
        ax.bar([q["label"] for q in bk], [q["up"] for q in bk], color=[lerp_color(GREEN, RED, i / max(1, len(bk) - 1)) for i in range(len(bk))])
        ax.axhline(b["p0"], color=GOLD, ls="--", lw=1)
        for i, q in enumerate(bk):
            ax.text(i, q["up"] + 0.003, f"{q['up'] * 100:.1f}%", ha="center", fontsize=8)
        ax.set_ylim(min(q["up"] for q in bk) - 0.04, max(q["up"] for q in bk) + 0.03)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.set_title("综合分五分位 → 次日上涨率"); ax.set_xlabel("信号由弱(Q1)到强(Q5)"); ax.grid(True, axis="y")

        ax = f.add_subplot(gs[1, 2])
        hs = b["hex_stats"][b["hex_stats"]["n"] >= 30].sort_values("up")
        sel = (hs.head(5), hs.tail(5)) if len(hs) >= 10 else (hs.head(0), hs)
        show = __import__("pandas").concat(sel)
        ax.barh(show["name"], show["up"] - b["p0"], color=[RED if v > b["p0"] else GREEN for v in show["up"]])
        ax.axvline(0, color=GOLD_DIM)
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v * 100:+.0f}%"))
        ax.set_title("最吉 / 最凶 五卦（相对平均上涨率）"); ax.grid(True, axis="x")
        ax.tick_params(axis="y", labelsize=8)
        self.bt_canvas.draw_idle()

    # ───────────── 技术分析对比 ─────────────
    def _ta(self):
        if not self.ta_var.get() or self.bt is None:
            return None
        return self.bt.get("ta")

    def _apply_ta(self, jump=True):
        on = bool(self.ta_var.get())
        btn = self.tabs["tc"]
        if on:
            btn.pack(side="left", before=self.tabs["help"], padx=(0, 4))
        else:
            btn.pack_forget()
            if self.current == "tc":
                self.show("today")
        try:
            self.rv_tree.configure(displaycolumns=self._rv_all_cols if on else self._rv_base_cols)
        except Exception:
            pass
        if self.bt is None:
            return
        for fn in (self._render_bt, self._rv_kpi, self._rv_fill, self._render_rv_chart, self._render_tc):
            try:
                fn()
            except Exception:
                traceback.print_exc()
        if on and jump:
            self.show("tc")

    def toggle_ta(self):
        self._apply_ta(jump=True)
        if self.ta_var.get():
            if self.bt is None:
                self.set_status("已开启技术分析对比 · 点击「起卦 · 回测 · 推演」后生成")
            elif self.bt.get("ta") is None:
                self.set_status("技术指标计算失败（数据不足？），请重新运行")
            else:
                self.set_status("已开启技术分析对比 · 仅作参照，不影响玄学信号")
        else:
            self.set_status("已关闭技术分析对比")

    def _ta_cells(self, i, ret=None, live=False):
        ta = self._ta()
        if not ta:
            return ("", "", "")
        if i == "live":
            nx = ta["next"]
            p, tg = nx["prob"], nx["tag"]
            hv = 0 if tg == 0 or ret is None else (1 if (tg == 1) == (ret > 0) else -1)
            res = "⌛ " + ("暂✔" if hv == 1 else "暂✘" if hv == -1 else "观望")
            return (f"{p * 100:.1f}%", self._tag_txt(tg), res)
        p, tg, hv = float(ta["prob"][i]), int(ta["tag"][i]), int(ta["hit"][i])
        res = "✔ 命中" if hv == 1 else "✘ 未中" if hv == -1 else "— 观望"
        if not ta["oos"][i]:
            res = res.split()[0] + " 预热"
        if live:
            res = "⌛ 暂" + res.split()[0]
        return (f"{p * 100:.1f}%", self._tag_txt(tg), res)

    def _build_tc(self, p):
        S = self.S
        self.tc_head = tk.Label(p, text="勾选侧栏「技术分析对比」并点击「起卦 · 回测 · 推演」后显示", bg=BG, fg=TEXT,
                                font=(UI, 12, "bold"), anchor="w", justify="left")
        self.tc_head.pack(fill="x")
        cards = tk.Frame(p, bg=BG)
        cards.pack(fill="x", pady=(S(8), S(8)))
        self.tc_cards = {}
        for i, (k, lab, col) in enumerate([("hex", "☯  卦象 · 次日研判", GOLD), ("ta", "⚖  技术面 · 次日研判", CYAN),
                                            ("cmp", "◎  两者对照", "#c58bff")]):
            f = tk.Frame(cards, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
            f.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else S(6), 0))
            cards.columnconfigure(i, weight=1, uniform="c")
            tk.Label(f, text=lab, bg=PANEL, fg=col, font=(UI, 9, "bold")).pack(anchor="w", padx=S(12), pady=(S(8), 0))
            v = tk.Label(f, text="—", bg=PANEL, fg=GOLD2, font=(UI, 17, "bold"), anchor="w")
            v.pack(anchor="w", padx=S(12))
            s = tk.Label(f, text="", bg=PANEL, fg=MUTED, font=(UI, 8), justify="left", anchor="w")
            s.pack(anchor="w", fill="x", padx=S(12), pady=(0, S(8)))
            s.bind("<Configure>", lambda e, w=s: w.configure(wraplength=max(S(120), e.width - S(4))))
            self.tc_cards[k] = (v, s)
        body = tk.Frame(p, bg=BG)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=5, uniform="b")
        body.columnconfigure(1, weight=8, uniform="b")
        body.rowconfigure(0, weight=1)
        left = tk.Frame(body, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, S(6)))
        right = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        right.grid(row=0, column=1, sticky="nsew")

        # 指标表
        f1 = tk.Frame(left, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        f1.pack(fill="x")
        tk.Label(f1, text="主流技术指标 · 最新收盘读数", bg=PANEL, fg=GOLD, font=(UI, 10, "bold")).pack(anchor="w", padx=S(10), pady=(S(6), S(2)))
        cols = [("name", "指标", 92), ("lab", "判读", 52), ("val", "多空分", 60), ("rate", "历史命中", 70), ("base", "随机基准", 70), ("n", "表态日", 56)]
        self.tc_tree = ttk.Treeview(f1, columns=[c[0] for c in cols], show="headings", selectmode="browse", height=8)
        for k, lab, w in cols:
            self.tc_tree.heading(k, text=lab)
            self.tc_tree.column(k, width=S(w), minwidth=S(40), anchor="center", stretch=True)
        for tg, col in (("up", "#ff7b80"), ("down", "#5fe09a"), ("flat", TEXT), ("off", "#6a7099")):
            self.tc_tree.tag_configure(tg, foreground=col)
        self.tc_tree.tag_configure("sum", background="#1d2654", foreground=GOLD2)
        self.tc_tree.pack(fill="x", padx=S(6))
        self.tc_tree.bind("<<TreeviewSelect>>", self._tc_detail)
        self.tc_det = tk.Label(f1, text="", bg=PANEL, fg=TEXT, font=(UI, 9), justify="left", anchor="nw")
        self.tc_det.pack(fill="x", padx=S(10), pady=(S(4), S(8)))
        self.tc_det.bind("<Configure>", lambda e: self.tc_det.configure(wraplength=max(S(160), e.width - S(6))))

        # 对照表
        f2 = tk.Frame(left, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        f2.pack(fill="both", expand=True, pady=(S(6), 0))
        tk.Label(f2, text="样本外命中率对照（括号内为出手天数）", bg=PANEL, fg=GOLD, font=(UI, 10, "bold")).pack(anchor="w", padx=S(10), pady=(S(6), S(2)))
        cols = [("win", "区间", 56), ("hex", "卦象", 84), ("ta", "技术面", 84), ("agr", "一致时", 84), ("dis", "分歧 卦/技", 104)]
        self.tc_cmp = ttk.Treeview(f2, columns=[c[0] for c in cols], show="headings", selectmode="none", height=4)
        for k, lab, w in cols:
            self.tc_cmp.heading(k, text=lab)
            self.tc_cmp.column(k, width=S(w), minwidth=S(40), anchor="center", stretch=True)
        self.tc_cmp.pack(fill="x", padx=S(6))
        self.tc_note = tk.Label(f2, text="", bg=PANEL, fg=MUTED, font=(UI, 8), justify="left", anchor="nw")
        self.tc_note.pack(fill="both", expand=True, padx=S(10), pady=(S(4), S(8)))
        self.tc_note.bind("<Configure>", lambda e: self.tc_note.configure(wraplength=max(S(160), e.width - S(6))))

        self.tc_fig = Figure(figsize=(7, 5), dpi=96)
        self.tc_canvas = FigureCanvasTkAgg(self.tc_fig, master=right)
        w = self.tc_canvas.get_tk_widget()
        w.configure(bg=PANEL, highlightthickness=0, width=S(300), height=S(300))
        w.pack(fill="both", expand=True)

    def _render_tc(self):
        ta = self._ta()
        if ta is None:
            if self.bt is not None and self.ta_var.get():
                self.tc_head.config(text="技术指标计算失败（数据过短？）——请换标的或拉长回测区间后重新运行")
            return
        try:
            self._render_tc_inner(self.bt, ta)
        except Exception:
            traceback.print_exc()
        self.tc_canvas.draw_idle()

    def _render_tc_inner(self, b, ta):
        N = b["n_days"]
        last = b["dates"].iloc[-1]
        fc = self.fc or {}
        rows = fc.get("rows") or []
        r0 = rows[0] if rows else None
        nd = r0["date"] if r0 else None
        self.tc_head.config(text=f"{self.name}（{self.code}）技术面 vs 卦象   ·   数据截至 {last:%Y-%m-%d}"
                                 + (f"，研判 {nd} " if nd else "") + "   ·   技术分析仅作参照，不参与玄学信号")
        # 卡片 1：卦象
        v, s = self.tc_cards["hex"]
        allst = engine.daily_stats(b, N)
        if r0:
            ht, hp = {"看涨": 1, "看跌": -1}.get(r0["tag"], 0), float(r0["prob"])
            v.config(text=f"{self._tag_txt(ht)}  {hp * 100:.1f}%", fg=RED if ht == 1 else GREEN if ht == -1 else MUTED)
            s.config(text=f"本卦 {r0.get('hex', '')} · {r0.get('moon', '')}\n样本外命中 {pct(allst['rate'])}（随机 {pct(allst['base'])}）")
        else:
            ht, hp = 0, 0.5
            v.config(text="—", fg=MUTED); s.config(text="")
        # 卡片 2：技术
        nx = ta["next"]
        tt, tp = nx["tag"], nx["prob"]
        sig = nx["sig"]
        act = [j for j, (k, _) in enumerate(techta.IND) if ta["has_vol"] or k != "vol"]
        nb = sum(sig[j] >= techta.CALL for j in act)
        ns = sum(sig[j] <= -techta.CALL for j in act)
        tst = techta.compare(b, ta, N)["ta"]
        v, s = self.tc_cards["ta"]
        v.config(text=f"{self._tag_txt(tt)}  {tp * 100:.1f}%", fg=RED if tt == 1 else GREEN if tt == -1 else MUTED)
        s.config(text=f"综合技术分 {nx['score']:.0f}/100 · 偏多 {nb} 项 / 偏空 {ns} 项 / 中性 {len(act) - nb - ns} 项\n"
                      f"样本外命中 {pct(tst[2])}（{tst[1]} 次出手）")
        # 卡片 3：对照
        cp = techta.compare(b, ta, N)
        v, s = self.tc_cards["cmp"]
        if ht == 0 or tt == 0:
            v.config(text="◆ 至少一方观望", fg=MUTED)
        elif ht == tt:
            v.config(text="✔ 方向一致", fg=GOLD2)
        else:
            v.config(text="✘ 方向分歧", fg="#c58bff")
        corr = ta["corr"]
        s.config(text=f"历史上同时出手 {cp['both']} 天，一致时卦象命中 {pct(cp['agree'][2])}（{cp['agree'][1]} 天）\n"
                      f"分歧时 卦 {pct(cp['dis_hex'][2])} / 技 {pct(cp['dis_ta'][2])} · 概率相关系数 "
                      + ("—" if corr != corr else f"{corr:+.2f}"))
        # 指标表
        t = self.tc_tree
        t.delete(*t.get_children())
        self._tc_rows = techta.describe(ta, N - 1)
        for j, r in enumerate(self._tc_rows):
            st = r["stat"]
            on = st["active"]
            tg = "off" if not on else "up" if r["val"] >= techta.CALL else "down" if r["val"] <= -techta.CALL else "flat"
            t.insert("", "end", iid=str(j), values=(r["name"], r["lab"], f"{r['val']:+.2f}" if on else "—",
                                                  pct(st["rate"]) if on else "—", pct(st["base"]) if on else "—",
                                                  st["n"] if on else "—"), tags=(tg,))
        ru = ta["rule"]
        comp = (nx["score"] - 50) / 50
        th = float(b["threshold"])
        lab = "偏多" if comp > th else "偏空" if comp < -th else "中性"
        t.insert("", "end", iid="sum", values=("综合技术分", lab, f"{nx['score']:.0f}", pct(ru["hit"]), pct(ru["base"]), ru["n"]),
                 tags=("sum",))
        t.selection_set("sum")
        self._tc_detail()
        # 对照表
        c = self.tc_cmp
        c.delete(*c.get_children())

        def fm(x):
            h, k, r = x
            return f"{pct(r)} ({k})" if k else "—"
        self._tc_cmp_rows = []
        for n, lab in ((20, "近20日"), (60, "近60日"), (250, "近250日"), (N, "全部")):
            q = techta.compare(b, ta, n)
            self._tc_cmp_rows.append((lab, q))
            dis = (f"{pct(q['dis_hex'][2], 0)}/{pct(q['dis_ta'][2], 0)} ({q['dis_hex'][1]})" if q["dis_hex"][1] else "—")
            c.insert("", "end", values=(lab, fm(q["hex"]), fm(q["ta"]), fm(q["agree"]), dis))
        o = b["oos_flag"] & ta["oos"]
        no = int(o.sum()) or 1
        self.tc_note.config(text=(
            f"样本外 {int(o.sum())} 天中：卦象 看涨 {pct((b['tag_day'][o] == 1).sum() / no, 0)} / 看跌 {pct((b['tag_day'][o] == -1).sum() / no, 0)}；"
            f"技术面 看涨 {pct((ta['tag'][o] == 1).sum() / no, 0)} / 看跌 {pct((ta['tag'][o] == -1).sum() / no, 0)}。"
            f"同期上涨日占比 {pct(ta['p_up'])}。\n"
            "两者命中率都应与 50% 及随机基准比较——基准考虑了多空比例，偏多的一方在牛市里天然更容易命中。"))
        self._draw_tc(b, ta)

    def _tc_detail(self, e=None):
        ta = self._ta()
        sel = self.tc_tree.selection()
        if ta is None or not sel:
            return
        if sel[0] == "sum":
            ru, nx = ta["rule"], ta["next"]
            th = float(self.bt["threshold"])
            txt = (f"综合技术分 = 7 项指标多空分的均值 × 50 + 50（50 为中性）。最新 {nx['score']:.1f}，"
                   f"逻辑回归给出次日上涨概率 {nx['prob'] * 100:.1f}%。\n"
                   f"规则策略（综合分 > {50 + 50 * th:.1f} 持多" + (f"、< {50 - 50 * th:.1f} 做空" if self.short_var.get() else "") +
                   f"，全样本无拟合）：出手 {ru['n']} 天，命中 {pct(ru['hit'])}，随机基准 {pct(ru['base'])}，"
                   f"p = {ru['pval']:.3f}，年化 {pct(ru['cagr'])}，最大回撤 {pct(ru['mdd'])}。")
        else:
            r = self._tc_rows[int(sel[0])]
            st = r["stat"]
            txt = f"{r['name']}：{r['txt']}\n"
            if st["active"] and st["n"]:
                txt += (f"历史上该指标明确表态（|分| ≥ {techta.CALL}）{st['n']} 天，次日方向命中 {pct(st['rate'])}，"
                        f"随机基准 {pct(st['base'])}，" + ("略优于随机。" if st["rate"] > st["base"] else "不及随机。"))
            elif not st["active"]:
                txt += "该项未参与评分。"
        self.tc_det.config(text=txt)

    def _draw_tc(self, b, ta):
        f = self.tc_fig
        f.clear()
        f.patch.set_facecolor(PANEL)
        N = b["n_days"]
        W = min(120, N)
        s = N - W
        x = np.arange(W)
        dates = [d.date() for d in b["dates"].iloc[s:]]
        ind = ta["ind"]
        gs = f.add_gridspec(1, 2, width_ratios=[1.75, 1], wspace=0.2, left=0.075, right=0.985, top=0.94, bottom=0.07)
        gl = gs[0].subgridspec(5, 1, height_ratios=[3, 1.25, 1.25, 1.5, 0.62], hspace=0.12)
        gr = gs[1].subgridspec(2, 1, hspace=0.42)
        # 价格 + 布林 + 均线
        ax = f.add_subplot(gl[0])
        ax.fill_between(x, ind["bl"][s:], ind["bu"][s:], color=PURPLE, alpha=0.12, lw=0)
        ax.plot(x, ind["bu"][s:], color=PURPLE, lw=0.6, alpha=0.6)
        ax.plot(x, ind["bl"][s:], color=PURPLE, lw=0.6, alpha=0.6)
        ax.plot(x, ind["_c"][s:], color=TEXT, lw=1.3, label="收盘")
        for key, col, lab in (("ma5", "#f3d98b", "MA5"), ("ma20", CYAN, "MA20"), ("ma60", "#c58bff", "MA60")):
            ax.plot(x, ind[key][s:], color=col, lw=0.9, label=lab)
        ax.plot([], [], color=PURPLE, lw=4, alpha=0.3, label="布林带")
        ax.legend(loc="upper left", ncol=5, fontsize=7, handlelength=1.2, columnspacing=0.8)
        ax.set_title(f"近 {W} 日 · 价格 / 均线 / 布林带", loc="left", fontsize=9)
        ax.grid(True, alpha=0.3)
        # MACD
        am = f.add_subplot(gl[1], sharex=ax)
        hs = ind["hist"][s:]
        am.bar(x, hs, width=0.7, color=np.where(hs > 0, RED, GREEN), alpha=0.7)
        am.plot(x, ind["dif"][s:], color="#f3d98b", lw=0.8)
        am.plot(x, ind["dea"][s:], color=CYAN, lw=0.8)
        am.axhline(0, color=GOLD_DIM, lw=0.6)
        am.set_ylabel("MACD", fontsize=7)
        # RSI / KD
        ar = f.add_subplot(gl[2], sharex=ax)
        ar.plot(x, ind["rsi"][s:], color="#f3d98b", lw=0.9, label="RSI")
        ar.plot(x, ind["K"][s:], color=CYAN, lw=0.7, label="K")
        ar.plot(x, ind["D"][s:], color="#c58bff", lw=0.7, label="D")
        for y in (30, 70):
            ar.axhline(y, color=GOLD_DIM, lw=0.6, ls="--")
        ar.set_ylim(0, 100)
        ar.set_ylabel("RSI/KD", fontsize=7)
        ar.legend(loc="upper left", ncol=3, fontsize=6, handlelength=1.0, columnspacing=0.6)
        # 概率对比
        ap = f.add_subplot(gl[3], sharex=ax)
        hp = np.asarray(b["prob_day"][s:], float)
        tp = np.asarray(ta["prob"][s:], float)
        ap.plot(x, hp, color=GOLD, lw=1.1, label="卦象概率")
        ap.plot(x, tp, color=CYAN, lw=1.1, label="技术概率")
        ap.axhline(0.5, color=GOLD_DIM, lw=0.7)
        for y in (0.47, 0.53):
            ap.axhline(y, color=GOLD_DIM, lw=0.6, ls="--")
        lim = max(0.06, float(np.nanmax(np.abs(np.concatenate([hp, tp]) - 0.5))) + 0.015)
        ap.set_ylim(0.5 - lim, 0.5 + lim)
        ap.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ap.set_ylabel("上涨概率", fontsize=7)
        ap.legend(loc="upper left", ncol=2, fontsize=7, handlelength=1.2)
        # 命中条
        ah = f.add_subplot(gl[4], sharex=ax)
        for row, hit, col in ((1, b["hit_day"][s:], GOLD), (0, ta["hit"][s:], CYAN)):
            hit = np.asarray(hit)
            m1, m2 = hit == 1, hit == -1
            ah.scatter(x[m1], np.full(m1.sum(), row), marker="s", s=14, c=col, lw=0)
            ah.scatter(x[m2], np.full(m2.sum(), row), marker="s", s=14, facecolors="none", edgecolors=col, lw=0.8)
        ah.set_ylim(-0.7, 1.7)
        ah.set_yticks([0, 1]); ah.set_yticklabels(["技术", "卦象"], fontsize=7)
        ah.text(1.0, 1.02, "实心 = 命中  空心 = 未中", transform=ah.transAxes, ha="right", va="bottom", fontsize=6.5, color=MUTED)
        for a in (ax, am, ar, ap):
            a.tick_params(labelbottom=False, labelsize=7)
            a.grid(True, alpha=0.3)
        ah.tick_params(labelsize=7)
        ah.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(7, integer=True))
        ah.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
            lambda v, _: dates[int(v)].strftime("%m-%d") if 0 <= int(v) < len(dates) else ""))
        ax.set_xlim(-1, W)
        # 分桶
        ab = f.add_subplot(gr[0])
        bk = ta["buckets"]
        if bk:
            labs = [f"{q['lo']}-{q['hi']}" for q in bk]
            ups = [q["up"] for q in bk]
            ab.bar(range(len(bk)), ups, color=[lerp_color(GREEN, RED, i / max(1, len(bk) - 1)) for i in range(len(bk))], width=0.65)
            ab.axhline(ta["p_up"], color=GOLD, ls="--", lw=0.9)
            for i, q in enumerate(bk):
                ab.text(i, q["up"] + 0.004, f"{q['up'] * 100:.0f}%\nn={q['n']}", ha="center", va="bottom", fontsize=6.5, color=TEXT)
            ab.set_xticks(range(len(bk))); ab.set_xticklabels(labs, fontsize=7)
            ab.set_ylim(min(ups) - 0.06, max(ups) + 0.09)
        ab.set_title("综合技术分 → 次日上涨率", fontsize=9)
        ab.set_xlabel("综合技术分区间（虚线 = 平均上涨率）", fontsize=7)
        # 分组柱
        ag = f.add_subplot(gr[1])
        labs = [r[0] for r in self._tc_cmp_rows]
        hv = [r[1]["hex"][2] for r in self._tc_cmp_rows]
        tv = [r[1]["ta"][2] for r in self._tc_cmp_rows]
        xi = np.arange(len(labs))
        hv0 = [0.5 if v != v else v for v in hv]
        tv0 = [0.5 if v != v else v for v in tv]
        ag.bar(xi - 0.19, hv0, 0.36, color=GOLD, alpha=0.85, label="卦象")
        ag.bar(xi + 0.19, tv0, 0.36, color=CYAN, alpha=0.85, label="技术面")
        for xx, a_, b_ in zip(xi, hv, tv):
            for dx, v in ((-0.19, a_), (0.19, b_)):
                ag.text(xx + dx, (0.5 if v != v else v) + 0.004, "—" if v != v else f"{v * 100:.0f}", ha="center", va="bottom", fontsize=7, color=TEXT)
        ag.axhline(0.5, color=RED, ls="--", lw=0.8)
        fin = [v for v in hv + tv if v == v] or [0.5]
        ag.set_ylim(max(0.0, min(fin + [0.5]) - 0.08), min(1.0, max(fin + [0.5]) + 0.08))
        ag.set_xticks(xi); ag.set_xticklabels(labs, fontsize=7)
        ag.legend(loc="upper right", fontsize=7, ncol=2)
        ag.set_title("样本外命中率（虚线 = 50%）", fontsize=9)
        for a in (ab, ag):
            a.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
            a.grid(True, axis="y", alpha=0.3)
            a.tick_params(labelsize=7)

    # ───────────── 作者卡片 ─────────────
    def _author_card(self, t):
        S = self.S
        card = tk.Frame(t, bg=PANEL2, highlightthickness=1, highlightbackground=GOLD_DIM)
        top = tk.Frame(card, bg=PANEL2)
        top.pack(fill="x", padx=S(16), pady=(S(12), S(6)))
        tk.Label(top, text="✎", bg=PANEL2, fg=GOLD, font=(SYM, 16)).pack(side="left")
        tk.Label(top, text=f"作者 {AUTHOR}", bg=PANEL2, fg=GOLD2, font=(UI, 13, "bold")).pack(side="left", padx=(S(6), S(10)))
        tk.Label(top, text="通过 Opus 5.5 辅助制作", bg=PANEL2, fg=TEXT, font=(UI, 10)).pack(side="left")
        tk.Label(top, text=f" {VERSION} · {BUILD_DATE} ", bg=GOLD_DIM, fg=BG, font=(UI, 9, "bold")).pack(side="left", padx=(S(12), 0))
        tk.Frame(card, bg=LINE, height=1).pack(fill="x", padx=S(16))
        g = tk.Frame(card, bg=PANEL2)
        g.pack(fill="x", padx=S(16), pady=(S(8), S(4)))
        for i, (name, txt, url) in enumerate(LINKS):
            tk.Label(g, text=name, bg=PANEL2, fg=MUTED, font=(UI, 9), width=8, anchor="w").grid(row=i, column=0, sticky="w", pady=S(2))
            lk = tk.Label(g, text=txt, bg=PANEL2, fg=CYAN, font=(UI, 10, "underline"), cursor="hand2", anchor="w")
            lk.grid(row=i, column=1, sticky="w", pady=S(2))
            lk.bind("<Button-1>", lambda e, u=url: self._open_url(u))
            lk.bind("<Enter>", lambda e, w=lk: w.configure(fg=GOLD2))
            lk.bind("<Leave>", lambda e, w=lk: w.configure(fg=CYAN))
            cp = tk.Label(g, text="复制", bg=PANEL2, fg=GOLD_DIM, font=(UI, 8), cursor="hand2")
            cp.grid(row=i, column=2, sticky="w", padx=(S(14), 0))
            val = url[7:] if url.startswith("mailto:") else url
            cp.bind("<Button-1>", lambda e, v=val: self._copy(v))
            cp.bind("<Enter>", lambda e, w=cp: w.configure(fg=GOLD2))
            cp.bind("<Leave>", lambda e, w=cp: w.configure(fg=GOLD_DIM))
        tk.Label(card, text="⚠ " + DISCLAIMER, bg=PANEL2, fg="#ffb36b", font=(UI, 9, "bold"), anchor="w").pack(
            fill="x", padx=S(16), pady=(S(4), S(12)))

        def wheel(e):
            t.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")
            return "break"

        def bind_all(w):
            w.bind("<MouseWheel>", wheel)
            for ch in w.winfo_children():
                bind_all(ch)
        bind_all(card)
        return card

    def _open_url(self, url):
        try:
            webbrowser.open(url)
            self.set_status(f"已在浏览器中打开 {url}")
        except Exception:
            self._copy(url[7:] if url.startswith("mailto:") else url)

    def _copy(self, text):
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.set_status(f"已复制到剪贴板：{text}")
        except Exception:
            pass

    # ───────────── 推演页 ─────────────
    def _build_fc(self, p):
        self.fc_head = tk.Label(p, text="", bg=BG, fg=TEXT, font=(UI, 12, "bold"), anchor="w")
        self.fc_head.pack(fill="x")
        pw = tk.PanedWindow(p, orient="vertical", bg=BG, sashwidth=self.S(6), bd=0, sashrelief="flat")
        pw.pack(fill="both", expand=True, pady=(self.S(8), 0))
        fr = tk.Frame(pw, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        self.fc_fig = Figure(figsize=(10, 4), dpi=96)
        self.fc_canvas = FigureCanvasTkAgg(self.fc_fig, master=fr)
        self.fc_canvas.get_tk_widget().configure(bg=PANEL, highlightthickness=0)
        self.fc_canvas.get_tk_widget().pack(fill="both", expand=True)
        pw.add(fr, stretch="always", minsize=self.S(240))
        tf = tk.Frame(pw, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        cols = [("date", "日期", 96), ("week", "星期", 50), ("gz", "日辰", 56), ("hex", "本卦 → 变卦", 170),
                ("ty", "体用", 110), ("moon", "月相·月宫", 120), ("rx", "逆行", 90), ("card", "塔罗趋势牌", 110),
                ("ly", "六爻", 120), ("ic", "易", 52), ("as", "星", 52), ("ta", "塔", 52), ("lys", "爻", 52), ("prob", "上涨概率", 84), ("tag", "研判", 70),
                ("cum", "区间累计涨概率", 110), ("px", "推演价位", 96)]
        self.tree = ttk.Treeview(tf, columns=[c[0] for c in cols], show="headings", selectmode="browse")
        for k, lab, w in cols:
            self.tree.heading(k, text=lab)
            self.tree.column(k, width=self.S(w), anchor="center", stretch=k in ("hex", "moon", "card", "ly"))
        self.tree.tag_configure("up", foreground="#ff7b80")
        self.tree.tag_configure("down", foreground="#5fe09a")
        self.tree.tag_configure("flat", foreground=TEXT)
        self.tree.tag_configure("odd", background="#18204a")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview, style="Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-Button-1>", self._on_tree)
        tk.Label(tf, text="提示：双击任意一行，可在「今日天机」中查看该日完整卦象、星盘与牌阵", bg=PANEL, fg=MUTED,
                 font=(UI, 8), anchor="w").pack(fill="x", padx=self.S(8), pady=self.S(3))
        pw.add(tf, stretch="always", minsize=self.S(200))

    def _on_tree(self, e):
        it = self.tree.focus()
        if it:
            self.view_date = dt.date.fromisoformat(self.tree.item(it, "values")[0])
            self.refresh_today()
            self.show("today")

    def _render_fc(self):
        fc, b = self.fc, self.bt
        rows = fc["rows"]
        end = rows[-1]
        chg = end["price"] / fc["last"] - 1
        n_up = sum(1 for r in rows if r["tag"] == "看涨")
        n_dn = sum(1 for r in rows if r["tag"] == "看跌")
        self.fc_head.config(text=(f"{self.name} 未来 {len(rows)} 个交易日推演   ·   基准收盘 {fc['last']:.2f}（{fc['last_date']}）   ·   "
                                  f"看涨 {n_up} 日 / 看跌 {n_dn} 日   ·   期末推演 {end['price']:.2f}（{chg * 100:+.2f}%），"
                                  f"区间收涨概率 {end['p_cum'] * 100:.1f}%"))
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(rows):
            tag = {"看涨": "up", "看跌": "down"}.get(r["tag"], "flat")
            self.tree.insert("", "end", values=(
                r["date"].isoformat(), r["week"], r["ganzhi"], f"{r['hex']} → {r['changed']}", r["tiyong"].split(" · ")[1] if " · " in r["tiyong"] else r["tiyong"],
                r["moon"], r["retro"], r["card"], r["ly"], f"{r['s_ic']:+.2f}", f"{r['s_as']:+.2f}", f"{r['s_ta']:+.2f}", f"{r['s_ly']:+.2f}",
                f"{r['prob'] * 100:.1f}%", ("▲ " if tag == "up" else "▼ " if tag == "down" else "◆ ") + r["tag"],
                f"{r['p_cum'] * 100:.1f}%", f"{r['price']:.2f}"), tags=(tag, "odd") if i % 2 else (tag,))

        f = self.fc_fig
        f.clear()
        gs = f.add_gridspec(2, 1, height_ratios=[3, 1.25], hspace=0.08, left=0.05, right=0.985, top=0.93, bottom=0.1)
        ax = f.add_subplot(gs[0])
        n_hist = 60
        hd = b["dates"].iloc[-n_hist:]
        hc = b["close"][-n_hist:]
        ax.plot(hd, hc, color=MUTED, lw=1.3, label="历史收盘")
        fd = [np.datetime64(fc["last_date"])] + [np.datetime64(d) for d in fc["days"]]
        path = np.concatenate([[fc["last"]], fc["path"]])
        hi = np.concatenate([[fc["last"]], fc["hi"]])
        lo = np.concatenate([[fc["last"]], fc["lo"]])
        ax.fill_between(fd, lo, hi, color=GOLD, alpha=0.14, label="±1σ 区间")
        ax.plot(fd, path, color=GOLD, lw=2, label="玄学推演路径")
        ax.scatter(fd[1:], path[1:], c=[RED if p >= 0.5 else GREEN for p in fc["prob"]], s=18, zorder=3)
        ax.axvline(fd[0], color=PURPLE, ls=":", lw=1)
        ax.text(fd[0], ax.get_ylim()[1], "  今日起推演", color=PURPLE, va="top", fontsize=8)
        ax.grid(True); ax.legend(loc="upper left", ncol=3)
        ax.set_title(f"{self.name} · 历史 {n_hist} 日 + 未来 {len(rows)} 日玄学推演")
        ax.tick_params(labelbottom=False)
        ax2 = f.add_subplot(gs[1], sharex=ax)
        ax2.bar(fd[1:], fc["prob"] - 0.5, bottom=0.5, color=[RED if p >= 0.5 else GREEN for p in fc["prob"]], width=0.7)
        ax2.axhline(0.5, color=GOLD_DIM, lw=1)
        lim = max(0.08, float(np.abs(fc["prob"] - 0.5).max()) + 0.02)
        ax2.set_ylim(0.5 - lim, 0.5 + lim)
        ax2.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax2.set_ylabel("上涨概率"); ax2.grid(True, axis="y")
        ax2.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
        self.fc_canvas.draw_idle()

    # ───────────── 逐日复盘页 ─────────────
    def _seg(self, parent, label, options, var, cb):
        """分段按钮组"""
        fr = tk.Frame(parent, bg=BG)
        tk.Label(fr, text=label, bg=BG, fg=MUTED, font=(UI, 9)).pack(side="left", padx=(0, self.S(5)))
        btns = {}

        def paint():
            for k, b in btns.items():
                on = var.get() == k
                b.set_colors(GOLD_DIM if on else PANEL2, GOLD2 if on else MUTED, GOLD_DIM if on else LINE)

        def click(k):
            if var.get() != k:
                var.set(k)
                paint()
                cb()

        for k, txt in options:
            b = FlatButton(fr, txt, command=lambda k=k: click(k), font=(UI, 9), padx=10, pady=3)
            b.pack(side="left", padx=1)
            btns[k] = b
        paint()
        fr.paint = paint
        return fr

    def _build_rv(self, p):
        self.rv_sel = None        # 选中：bt 行号 或 "live"
        self.rv_min_day = None    # 分时单日放大的日期；None = 近 5 日总览
        self.minutes, self._min_busy = {}, set()
        self._bt_idx = {}
        self._rv_k_off, self._rv_min_spans, self._rv_back = 0, [], None
        self.rv_head = tk.Label(p, text="点击左侧「起卦 · 回测 · 推演」后，这里逐日列出每个交易日的玄学预测与实际涨跌，逐条核对对错",
                                bg=BG, fg=TEXT, font=(UI, 12, "bold"), anchor="w", justify="left")
        self.rv_head.pack(fill="x")
        kp = tk.Frame(p, bg=BG)
        kp.pack(fill="x", pady=(self.S(8), self.S(6)))
        self.rv_kpis = {}
        specs = [(20, "近 20 日命中率"), (60, "近 60 日命中率"), (250, "近 250 日命中率"), (0, "全部样本外命中率"), ("streak", "最近 12 次出手")]
        for i, (k, lab) in enumerate(specs):
            f = tk.Frame(kp, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
            f.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else self.S(6), 0))
            kp.columnconfigure(i, weight=1, uniform="k")
            tk.Label(f, text=lab, bg=PANEL, fg=MUTED, font=(UI, 9)).pack(anchor="w", padx=self.S(10), pady=(self.S(6), 0))
            v = tk.Label(f, text="—", bg=PANEL, fg=GOLD2, font=(SYM, 15, "bold") if k == "streak" else (UI, 16, "bold"))
            v.pack(anchor="w", padx=self.S(10))
            s = tk.Label(f, text="", bg=PANEL, fg=MUTED, font=(UI, 8), justify="left")
            s.pack(anchor="w", padx=self.S(10), pady=(0, self.S(6)))
            self.rv_kpis[k] = (v, s)
        ctl = tk.Frame(p, bg=BG)
        ctl.pack(fill="x", pady=(0, self.S(6)))
        self.rv_n = tk.StringVar(value="60")
        self.rv_filter = tk.StringVar(value="all")
        self.rv_mode = tk.StringVar(value="k")
        self._seg(ctl, "区间", [("60", "60日"), ("120", "120日"), ("250", "250日"), ("0", "全部")], self.rv_n,
                  self._rv_reload).pack(side="left")
        self._seg(ctl, "筛选", [("all", "全部"), ("call", "仅出手"), ("hit", "命中"), ("miss", "未中")], self.rv_filter,
                  self._rv_fill).pack(side="left", padx=(self.S(18), 0))
        self._rv_mode_seg = self._seg(ctl, "图表", [("k", "日K线"), ("m", "分时")], self.rv_mode, self._rv_mode_changed)
        self._rv_mode_seg.pack(side="left", padx=(self.S(18), 0))
        self.rv_info = tk.Label(ctl, text="", bg=BG, fg=MUTED, font=(UI, 9))
        self.rv_info.pack(side="right")

        pw = tk.PanedWindow(p, orient="vertical", bg=BG, sashwidth=self.S(6), bd=0, sashrelief="flat")
        pw.pack(fill="both", expand=True)
        fr = tk.Frame(pw, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        self.rv_fig = Figure(figsize=(10, 4.4), dpi=96)
        self.rv_canvas = FigureCanvasTkAgg(self.rv_fig, master=fr)
        self.rv_canvas.get_tk_widget().configure(bg=PANEL, highlightthickness=0)
        self.rv_canvas.get_tk_widget().pack(fill="both", expand=True)
        self.rv_canvas.mpl_connect("button_press_event", self._rv_click)
        self.rv_canvas.mpl_connect("pick_event", self._rv_pick)
        pw.add(fr, stretch="always", minsize=self.S(260), height=self.S(420))
        tf = tk.Frame(pw, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        cols = [("date", "日期", 96), ("week", "星期", 50), ("hex", "本卦", 96), ("ly", "六爻", 96), ("moon", "月宫", 64), ("card", "塔罗趋势牌", 120),
                ("prob", "上涨概率", 80), ("tag", "玄学预测", 88), ("ret", "实际涨跌", 88), ("close", "收盘", 96),
                ("res", "结果", 110), ("tp", "技术概率", 76), ("tt", "技术判读", 84), ("tr", "技术结果", 84)]
        self._rv_base_cols = [c[0] for c in cols[:11]]
        self._rv_all_cols = [c[0] for c in cols]
        self.rv_tree = ttk.Treeview(tf, columns=[c[0] for c in cols], show="headings", selectmode="browse")
        for k, lab, w in cols:
            self.rv_tree.heading(k, text=lab)
            self.rv_tree.column(k, width=self.S(w), minwidth=self.S(40), anchor="center", stretch=k in ("hex", "ly", "card", "res", "tr"))
        self.rv_tree.configure(displaycolumns=self._rv_base_cols)
        t = self.rv_tree
        t.tag_configure("up", foreground="#ff7b80")
        t.tag_configure("down", foreground="#5fe09a")
        t.tag_configure("flat", foreground=TEXT)
        t.tag_configure("warm", foreground="#6a7099")
        t.tag_configure("odd", background="#18204a")
        t.tag_configure("hit", background="#3a3113")
        t.tag_configure("miss", background="#2c1f48")
        t.tag_configure("live", background="#123a52")
        sb = ttk.Scrollbar(tf, orient="vertical", command=t.yview, style="Vertical.TScrollbar")
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        t.bind("<<TreeviewSelect>>", self._rv_on_select)
        t.bind("<Double-Button-1>", self._rv_dbl)
        tk.Label(tf, text="底色：金 = 命中 · 紫 = 未中 · 蓝 = 今日盘中（暂定）；单击行在上方图中定位该日，双击查看当日完整卦象。"
                          "「预热」为样本内拟合，不计入命中率", bg=PANEL, fg=MUTED, font=(UI, 8), anchor="w").pack(fill="x", padx=self.S(8), pady=self.S(3))
        pw.add(tf, stretch="always", minsize=self.S(160))

    # —— 数据辅助 ——
    def _market_today(self):
        st = mc.status(self.market)
        return st["local"].date(), st["kind"]

    def _is_live_day(self, d):
        today, kind = self._market_today()
        return d == today and kind in ("open", "pause")

    def _min_data(self):
        ent = self.minutes.get(self.code)
        return ent[1] if ent else None

    def _prev_close(self, d):
        b = self.bt
        if b is None:
            return None
        import bisect
        j = bisect.bisect_left(self._bt_dates, d)
        return float(b["close"][j - 1]) if j > 0 else None

    def _pred_for_day(self, d):
        b = self.bt
        j = self._bt_idx.get(d)
        if j is not None:
            sg = b["sig"].iloc[j]
            return dict(t=int(b["tag_day"][j]), prob=float(b["prob_day"][j]), hex=engine._hex_name(int(sg["hex_id"])),
                        moon=mystic.SIGNS[int(sg["moon_sign"])], oos=bool(b["oos_flag"][j]),
                        ret=float(b["ret"][j]), close=float(b["close"][j]), i=j)
        for r in (self.fc or {}).get("rows", []):
            if r["date"] == d:
                return dict(t={"看涨": 1, "看跌": -1}.get(r["tag"], 0), prob=float(r["prob"]), hex=r["hex"],
                            moon=r["moon"], oos=True, ret=None, close=None, i="live")
        return None

    @staticmethod
    def _verdict(t, ret):
        if ret is None or t == 0:
            return 0
        return 1 if (t == 1) == (ret > 0) else -1

    def _live_row(self):
        """今日盘中（日K尚未收录今天）的预测与最新涨跌"""
        b, res = self.bt, self._min_data()
        if b is None or not res:
            return None
        today, kind = self._market_today()
        if today in self._bt_idx or today not in res or today <= self._bt_dates[-1]:
            return None
        pr = self._pred_for_day(today)
        if pr is None:
            return None
        last = float(res[today]["price"].iloc[-1])
        pc = float(b["close"][-1])
        pr.update(ret=last / pc - 1, close=last, date=today, live=kind in ("open", "pause"))
        return pr

    # —— 表格 ——
    def _rv_reload(self):
        self._rv_fill()
        self._render_rv_chart()

    def _rv_mode_changed(self):
        if self.rv_mode.get() == "m":
            d = self._rv_sel_date()
            res = self._min_data() or {}
            self.rv_min_day = d if (d in res and self.rv_sel is not None) else None
            self.fetch_minutes()
        self._render_rv_chart()

    def _rv_fill(self):
        if self.bt is None:
            return
        b, t = self.bt, self.rv_tree
        n = int(self.rv_n.get()) or b["n_days"]
        rows = engine.daily_rows(b, n)
        flt = self.rv_filter.get()
        if flt == "call":
            rows = [r for r in rows if r["t"] != 0]
        elif flt == "hit":
            rows = [r for r in rows if r["hit"] == 1]
        elif flt == "miss":
            rows = [r for r in rows if r["hit"] == -1]
        t.delete(*t.get_children())
        lv = self._live_row()
        if lv:
            hv = self._verdict(lv["t"], lv["ret"])
            ok = flt == "all" or (flt == "call" and lv["t"]) or (flt == "hit" and hv == 1) or (flt == "miss" and hv == -1)
            if ok:
                d = lv["date"]
                state = "盘中" if lv["live"] else "待收录"
                res = f"⌛ {state}" + (" 暂✔" if hv == 1 else " 暂✘" if hv == -1 else "")
                t.insert("", "end", iid="live", values=(
                    d.isoformat(), "周" + mystic.WEEK[d.weekday()], lv["hex"], engine._ly_name(d, b.get("code", ""), b.get("hb", 6)),
                    lv["moon"], engine._card_name(d, b.get("code", "")),
                    f"{lv['prob'] * 100:.1f}%", self._tag_txt(lv["t"]), f"{lv['ret'] * 100:+.2f}%", f"{lv['close']:.2f}", res)
                    + self._ta_cells("live", lv["ret"]),
                    tags=(self._dir_tag(lv["t"]), "live"))
        nc = nh = 0
        for k, r in enumerate(rows):
            live = self._is_live_day(r["date"])
            if r["hit"] == 1:
                res, bg = "✔ 命中", "hit"
            elif r["hit"] == -1:
                res, bg = "✘ 未中", "miss"
            else:
                res, bg = "— 观望", ("odd" if k % 2 else None)
            if not r["oos"]:
                res = res.split()[0] + " 预热"
            if live:
                res, bg = "⌛ 盘中 暂" + res.split()[0], "live"
            if r["oos"] and r["hit"] and not live:
                nc += 1
                nh += r["hit"] == 1
            tags = [self._dir_tag(r["t"]) if r["oos"] else "warm"]
            if bg:
                tags.append(bg)
            t.insert("", "end", iid=str(r["i"]), values=(
                r["date"].isoformat(), r["week"], r["hex"], r["ly"], r["moon"], r["card"], f"{r['prob'] * 100:.1f}%",
                self._tag_txt(r["t"]), f"{r['ret'] * 100:+.2f}%", f"{r['close']:.2f}", res) + self._ta_cells(r["i"], live=live),
                tags=tuple(tags))
        self.rv_info.config(text=f"列表 {len(rows)} 行 · 样本外出手 {nc} 次 · 命中 {nh} 次" + (f"（{nh / nc * 100:.1f}%）" if nc else ""))
        if self.rv_sel is not None:
            iid = str(self.rv_sel)
            if t.exists(iid):
                t.selection_set(iid)
                t.see(iid)

    @staticmethod
    def _dir_tag(t):
        return {1: "up", -1: "down"}.get(t, "flat")

    @staticmethod
    def _tag_txt(t):
        return {1: "▲ 看涨", -1: "▼ 看跌"}.get(t, "◆ 震荡")

    def _rv_sel_date(self):
        if self.rv_sel == "live":
            return self._market_today()[0]
        if isinstance(self.rv_sel, int) and self.bt is not None:
            return self._bt_dates[self.rv_sel]
        return None

    def _rv_on_select(self, e=None):
        sel = self.rv_tree.selection()
        if not sel:
            return
        key = "live" if sel[0] == "live" else int(sel[0])
        if key == self.rv_sel:
            return
        self.rv_sel = key
        if self.rv_mode.get() == "m":
            d = self._rv_sel_date()
            self.rv_min_day = d if d in (self._min_data() or {}) else None
        self._render_rv_chart()

    def _rv_select(self, key):
        self.rv_sel = key
        iid = str(key)
        if self.rv_tree.exists(iid):
            self.rv_tree.selection_set(iid)
            self.rv_tree.see(iid)
        self._render_rv_chart()

    def _rv_dbl(self, e):
        d = self._rv_sel_date()
        if d:
            self.view_date = d
            self.refresh_today()
            self.show("today")

    def _render_rv(self):
        b = self.bt
        self._bt_dates = [x.date() for x in b["dates"]]
        self._bt_idx = {d: i for i, d in enumerate(self._bt_dates)}
        self.rv_sel, self.rv_min_day = None, None
        self._rv_kpi()
        oo = np.where(b["oos_flag"])[0]
        since = f"，自 {self._bt_dates[oo[0]]} 起为样本外滚动预测" if len(oo) else ""
        self.rv_head.config(text=f"{self.name}（{self.code}）逐日复盘   ·   每日开盘前研判（上涨概率 ≥53% 看涨 / ≤47% 看跌）"
                                 f"对照当日实际收盘涨跌{since}")
        self._rv_fill()
        self._render_rv_chart()

    def _rv_kpi(self):
        b, ta = self.bt, self._ta()
        for k, (v, s) in self.rv_kpis.items():
            if k == "streak":
                idx = [i for i in range(b["n_days"] - 1, -1, -1) if b["hit_day"][i] != 0 and b["oos_flag"][i]][:12][::-1]
                if idx:
                    v.config(text="".join("✔" if b["hit_day"][i] == 1 else "✘" for i in idx), fg=GOLD2)
                    s.config(text=f"旧 → 新，其中命中 {sum(b['hit_day'][i] == 1 for i in idx)} 次")
                    if ta:
                        ti = [i for i in range(b["n_days"] - 1, -1, -1) if ta["hit"][i] != 0 and ta["oos"][i]][:12][::-1]
                        s.config(text=s.cget("text") + f"\n技术面同期 {sum(ta['hit'][i] == 1 for i in ti)}/{len(ti)} 次")
                else:
                    v.config(text="—", fg=MUTED); s.config(text="")
                continue
            st = engine.daily_stats(b, k or b["n_days"])
            if st["called"]:
                v.config(text=pct(st["rate"]), fg=RED if st["rate"] > st["base"] else GREEN)
                s.config(text=f"出手 {st['called']} 中 {st['hits']} · 随机基准 {pct(st['base'])}")
            else:
                v.config(text="—", fg=MUTED)
                s.config(text=f"{st['n']} 日内无样本外出手" + (f"（预热 {st['n_in']} 次）" if st["n_in"] else ""))
            if ta:
                h, n_, r_ = techta.compare(b, ta, k or b["n_days"])["ta"]
                s.config(text=s.cget("text") + "\n" + (f"技术面 {pct(r_)}（{n_} 中 {h}）" if n_ else "技术面 无出手"))

    # —— 图表 ——
    def _render_rv_chart(self):
        if self.bt is None:
            return
        try:
            if self.rv_mode.get() == "m":
                self._draw_minutes()
            else:
                self._draw_kline()
        except Exception:
            traceback.print_exc()
        self.rv_canvas.draw_idle()

    def _fig_msg(self, msg):
        f = self.rv_fig
        f.clear()
        ax = f.add_subplot(111)
        ax.axis("off")
        ax.text(0.5, 0.5, msg, ha="center", va="center", color=MUTED, fontsize=12, transform=ax.transAxes)

    def _draw_kline(self):
        b, f = self.bt, self.rv_fig
        f.clear()
        N = b["n_days"]
        W = max(60, min(250, int(self.rv_n.get()) or 250))
        sel = self.rv_sel if isinstance(self.rv_sel, int) else None
        e = N
        if sel is not None and sel < N - W:
            e = min(N, sel + W // 3)
        s = max(0, e - W)
        self._rv_k_off = s
        x = np.arange(e - s)
        o, h, l, c = (np.asarray(b[k][s:e], dtype=float) for k in ("open", "high", "low", "close"))
        vol = np.asarray(b["volume"][s:e], dtype=float)
        t, hd, oos = b["tag_day"][s:e], b["hit_day"][s:e], b["oos_flag"][s:e]
        prob = b["prob_day"][s:e]
        dates = self._bt_dates[s:e]
        hasvol = np.nansum(vol) > 0
        gs = f.add_gridspec(3 if hasvol else 2, 1, height_ratios=[3.3, 0.85, 0.95] if hasvol else [3.3, 1],
                            hspace=0.06, left=0.055, right=0.985, top=0.92, bottom=0.07)
        ax = f.add_subplot(gs[0])
        axs = [ax]
        up = c >= o
        ohlc = not np.allclose(o, c)
        if ohlc:
            cols = np.where(up, RED, GREEN)
            ax.vlines(x, l, h, colors=cols, lw=0.8, zorder=2)
            bot, hgt = np.minimum(o, c), np.maximum(np.abs(c - o), (h.max() - l.min()) * 0.0015)
            ax.bar(x[up], hgt[up], bottom=bot[up], width=0.64, color=BG2, edgecolor=RED, lw=0.9, zorder=3)
            ax.bar(x[~up], hgt[~up], bottom=bot[~up], width=0.64, color=GREEN, edgecolor=GREEN, lw=0.9, zorder=3)
        else:
            ax.plot(x, c, color=TEXT, lw=1.2)
        ta = self._ta()
        if ta:
            for key, col, lab in (("ma5", "#f3d98b", "MA5"), ("ma20", CYAN, "MA20"), ("ma60", "#c58bff", "MA60")):
                ax.plot(x, ta["ind"][key][s:e], color=col, lw=0.9, alpha=0.85, label=lab, zorder=4)
        rng = float(np.nanmax(h) - np.nanmin(l)) or 1.0
        off = rng * 0.03
        from matplotlib.lines import Line2D
        for cond, y, mk in ((t == 1, l - off, "^"), (t == -1, h + off, "v")):
            hm = cond & (hd == 1)
            mm = cond & (hd == -1)
            ax.scatter(x[hm], y[hm], marker=mk, s=36, c=GOLD2, edgecolors=GOLD, lw=0.8, zorder=5)
            ax.scatter(x[mm], y[mm], marker=mk, s=36, facecolors="none", edgecolors="#b593ff", lw=1.2, zorder=5)
        hnd = [Line2D([], [], ls="", marker="^", ms=7, mfc=GOLD2, mec=GOLD, label="看涨·命中"),
               Line2D([], [], ls="", marker="^", ms=7, mfc="none", mec="#b593ff", label="看涨·未中"),
               Line2D([], [], ls="", marker="v", ms=7, mfc=GOLD2, mec=GOLD, label="看跌·命中"),
               Line2D([], [], ls="", marker="v", ms=7, mfc="none", mec="#b593ff", label="看跌·未中")]
        if ta:
            hnd += [Line2D([], [], color=cc, lw=1.2, label=lb) for cc, lb in (("#f3d98b", "MA5"), (CYAN, "MA20"), ("#c58bff", "MA60"))]
        ax.legend(handles=hnd, loc="upper left", ncol=len(hnd), fontsize=8, handletextpad=0.2, columnspacing=1.0)
        ax.set_ylim(np.nanmin(l) - off * 2.2, np.nanmax(h) + off * 4.5)
        ax.grid(True, alpha=0.35)
        ax.tick_params(labelbottom=False)
        wn = int((~oos).sum())
        if wn:
            last_w = int(np.where(~oos)[0].max())
            ax.axvspan(-0.5, last_w + 0.5, color=PURPLE, alpha=0.08, lw=0)
            ax.text(last_w / 2, 0.02, "预热期（样本内拟合）", transform=ax.get_xaxis_transform(), ha="center",
                    color="#9b86e6", fontsize=8)
        called = (hd != 0) & oos
        nc, nh = int(called.sum()), int((hd[called] == 1).sum())
        ax.set_title(f"{self.name} 日K · {dates[0]} → {dates[-1]}   样本外出手 {nc} 次，命中 {nh} 次"
                     + (f"（{nh / nc * 100:.1f}%）" if nc else ""), loc="left")
        # 量
        if hasvol:
            av = f.add_subplot(gs[1], sharex=ax)
            av.bar(x, vol, width=0.64, color=np.where(up, RED, GREEN), alpha=0.65)
            av.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
                lambda v, _: f"{v / 1e8:.1f}亿" if v >= 1e8 else f"{v / 1e4:.0f}万" if v >= 1e4 else f"{v:.0f}"))
            av.tick_params(labelbottom=False, labelsize=7)
            av.set_ylabel("成交量", fontsize=8)
            av.grid(True, axis="y", alpha=0.3)
            axs.append(av)
        ap = f.add_subplot(gs[-1], sharex=ax)
        pv = np.nan_to_num(prob, nan=0.5)
        colors = [matplotlib.colors.to_rgba(RED if p >= 0.5 else GREEN, 1.0 if tt else 0.35) for p, tt in zip(pv, t)]
        ap.bar(x, pv - 0.5, bottom=0.5, width=0.64, color=colors)
        ap.axhline(0.5, color=GOLD_DIM, lw=0.9)
        for th in (0.53, 0.47):
            ap.axhline(th, color=GOLD_DIM, lw=0.8, ls="--")
        lim = max(0.06, float(np.abs(pv - 0.5).max()) + 0.015)
        if ta:
            tp = np.asarray(ta["prob"][s:e], float)
            ap.plot(x, tp, color=CYAN, lw=1.1, label="技术概率")
            ap.legend(loc="upper left", fontsize=7, handlelength=1.2)
            lim = max(lim, float(np.nanmax(np.abs(tp - 0.5))) + 0.015)
        ap.set_ylim(0.5 - lim, 0.5 + lim)
        ap.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ap.set_ylabel("上涨概率", fontsize=8)
        ap.tick_params(labelsize=7)
        ap.grid(True, axis="y", alpha=0.3)
        axs.append(ap)
        span_days = (dates[-1] - dates[0]).days
        fmt = "%y-%m" if span_days > 400 else "%m-%d"
        ap.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(10, integer=True))
        ap.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
            lambda v, _: dates[int(v)].strftime(fmt) if 0 <= int(v) < len(dates) else ""))
        ax.set_xlim(-1, len(x))
        if sel is not None and s <= sel < e:
            for a in axs:
                a.axvspan(sel - s - 0.5, sel - s + 0.5, color=GOLD, alpha=0.2, lw=0, zorder=0)
            r = engine.daily_rows(b, N - sel)[-1]
            hv = r["hit"]
            ax.set_title(f"{r['date']} {r['week']} · {r['hex']} · {r['tag']} {r['prob'] * 100:.1f}% · 实际 {r['ret'] * 100:+.2f}% · "
                         + ("√ 命中" if hv == 1 else "× 未中" if hv == -1 else "观望") + ("" if r["oos"] else "（预热）"),
                         loc="right", fontsize=9, color=GOLD2 if hv == 1 else "#b593ff" if hv == -1 else MUTED)
        self._rv_axes = axs

    def _mpos(self, hhmm, sess):
        m = int(hhmm[:2]) * 60 + int(hhmm[2:4])
        pos = 0
        for a, z in sess:
            if m <= z:
                return pos + max(0, m - a)
            pos += z - a
        return pos

    def _sess(self):
        return {"A股": [(570, 690), (780, 900)], "港股": [(570, 720), (780, 960)]}.get(self.market, [(570, 960)])

    def _draw_minutes(self):
        f = self.rv_fig
        if self.csv_df is not None or self.code.startswith("csv"):
            return self._fig_msg("CSV 导入的数据没有分时行情，请切换为在线标的")
        res = self._min_data()
        if res is None:
            self.fetch_minutes()
            return self._fig_msg("正在获取近 5 日分时数据 …")
        if not res:
            return self._fig_msg("分时数据获取失败（接口仅提供近 5 个交易日，需联网）")
        if self.rv_min_day in res:
            return self._draw_min_day(self.rv_min_day, res[self.rv_min_day])
        f.clear()
        sess = self._sess()
        L = sum(z - a for a, z in sess)
        gap = L * 0.05
        days = sorted(res)[-5:]
        gs = f.add_gridspec(2, 1, height_ratios=[3.2, 1], hspace=0.05, left=0.055, right=0.985, top=0.8, bottom=0.08)
        ax = f.add_subplot(gs[0])
        av = f.add_subplot(gs[1], sharex=ax)
        spans, ticks, labels = [], [], []
        sel_d = self._rv_sel_date()
        for k, d in enumerate(days):
            df = res[d]
            x0 = k * (L + gap)
            xs = x0 + np.array([self._mpos(tm, sess) for tm in df["time"]], dtype=float)
            p = df["price"].values.astype(float)
            pc = self._prev_close(d) or p[0]
            y = (p / pc - 1) * 100
            col = RED if y[-1] >= 0 else GREEN
            ax.plot(xs, y, color=col, lw=1.1)
            ax.fill_between(xs, 0, y, color=col, alpha=0.12, lw=0)
            dv = np.diff(p, prepend=pc)
            av.vlines(xs, 0, df["vol"].values, colors=np.where(dv >= 0, RED, GREEN), lw=0.7, alpha=0.8)
            if k:
                for a in (ax, av):
                    a.axvline(x0 - gap / 2, color=LINE, lw=1)
            if d == sel_d:
                for a in (ax, av):
                    a.axvspan(x0, x0 + L, color=GOLD, alpha=0.09, lw=0)
            ret = p[-1] / pc - 1
            pr = self._pred_for_day(d)
            live = self._is_live_day(d)
            if pr:
                hv = self._verdict(pr["t"], ret)
                mark = ("√" if hv == 1 else "×" if hv == -1 else "—") + (" 暂" if live else "")
                pred = f"{self._tag_txt(pr['t'])} {pr['prob'] * 100:.1f}%"
            else:
                hv, mark, pred = 0, "", "无预测"
            color = GOLD2 if hv == 1 else "#b593ff" if hv == -1 else MUTED
            ax.text(x0 + L / 2, 1.025, f"{d:%m-%d} 周{mystic.WEEK[d.weekday()]}{'（盘中）' if live else ''}\n"
                                       f"{pred}  ·  实际 {ret * 100:+.2f}%  {mark}",
                    transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=8.5, color=color,
                    bbox=dict(boxstyle="round,pad=0.35", fc=PANEL2, ec=color if hv else LINE, lw=1))
            spans.append((x0 - gap / 2, x0 + L + gap / 2, d))
            ticks.append(x0 + L / 2)
            labels.append(f"{d:%m-%d}")
        ax.axhline(0, color=GOLD_DIM, lw=0.8, ls="--")
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.1f}%"))
        ax.grid(True, axis="y", alpha=0.35)
        ax.tick_params(labelbottom=False)
        av.set_xticks(ticks)
        av.set_xticklabels(labels)
        av.tick_params(labelsize=8)
        av.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
            lambda v, _: f"{v / 1e4:.0f}万" if v >= 1e4 else f"{v:.0f}"))
        av.grid(True, axis="y", alpha=0.3)
        ax.set_xlim(-gap / 2, len(days) * (L + gap) - gap / 2)
        f.text(0.055, 0.965, f"{self.name} 近 {len(days)} 日分时（相对前收盘涨跌幅）  ·  点击某一天放大查看",
               color=GOLD2, fontsize=11, fontweight="bold", va="center")
        self._rv_min_spans = spans

    def _draw_min_day(self, d, df):
        f = self.rv_fig
        f.clear()
        sess = self._sess()
        L = sum(z - a for a, z in sess)
        xs = np.array([self._mpos(tm, sess) for tm in df["time"]], dtype=float)
        p = df["price"].values.astype(float)
        vol = df["vol"].values.astype(float)
        pc = self._prev_close(d) or p[0]
        cv = np.cumsum(vol)
        avg = np.where(cv > 0, np.cumsum(p * vol) / np.where(cv > 0, cv, 1), p)
        gs = f.add_gridspec(2, 1, height_ratios=[3.2, 1], hspace=0.05, left=0.06, right=0.94, top=0.92, bottom=0.08)
        ax = f.add_subplot(gs[0])
        av = f.add_subplot(gs[1], sharex=ax)
        ax.fill_between(xs, pc, p, where=p >= pc, color=RED, alpha=0.13, lw=0, interpolate=True)
        ax.fill_between(xs, pc, p, where=p < pc, color=GREEN, alpha=0.13, lw=0, interpolate=True)
        ax.plot(xs, p, color=TEXT, lw=1.2, label="价格")
        ax.plot(xs, avg, color=GOLD, lw=1.0, label="均价")
        ax.axhline(pc, color=GOLD_DIM, lw=0.9, ls="--")
        m = max(abs(p.max() - pc), abs(p.min() - pc), pc * 0.002) * 1.32
        ax.set_ylim(pc - m, pc + m)
        ax2 = ax.twinx()
        ax2.set_ylim(-m / pc * 100, m / pc * 100)
        ax2.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.2f}%"))
        ax2.tick_params(labelsize=8)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.2f}"))
        ih, il = int(p.argmax()), int(p.argmin())
        for i, col, dy in ((ih, RED, 1), (il, GREEN, -1)):
            edge = 0 if L * 0.06 < xs[i] < L * 0.94 else (1 if xs[i] <= L * 0.06 else -1)
            ax.annotate(f"{p[i]:.2f}", (xs[i], p[i]), xytext=(22 * edge, 14 * dy), textcoords="offset points",
                        ha={0: "center", 1: "left", -1: "right"}[edge],
                        va="bottom" if dy > 0 else "top", color=col, fontsize=8,
                        arrowprops=dict(arrowstyle="-", color=col, lw=0.8))
        live = self._is_live_day(d)
        if live:
            ax.scatter([xs[-1]], [p[-1]], s=28, color=GOLD2, zorder=5)
        dv = np.diff(p, prepend=pc)
        av.vlines(xs, 0, vol, colors=np.where(dv >= 0, RED, GREEN), lw=0.8, alpha=0.85)
        av.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
            lambda v, _: f"{v / 1e4:.0f}万" if v >= 1e4 else f"{v:.0f}"))
        av.grid(True, axis="y", alpha=0.3)
        ticks, labs, pos = [], [], 0
        for k, (a, z) in enumerate(sess):
            for mm in range(a, z + 1, 30):
                tx = pos + mm - a
                lab = f"{mm // 60:02d}:{mm % 60:02d}"
                if k and mm == a and ticks and ticks[-1] == tx:
                    labs[-1] += "/" + lab
                    continue
                ticks.append(tx)
                labs.append(lab)
            pos += z - a
        av.set_xticks(ticks)
        av.set_xticklabels(labs)
        av.tick_params(labelsize=8)
        ax.set_xlim(0, L)
        ax.grid(True, alpha=0.3)
        ax.tick_params(labelbottom=False)
        ax.legend(loc="lower right", ncol=2, fontsize=8)
        ret = p[-1] / pc - 1
        pr = self._pred_for_day(d)
        wk = "周" + mystic.WEEK[d.weekday()]
        if pr:
            hv = self._verdict(pr["t"], ret)
            vt = {1: "√ 命中", -1: "× 未中"}.get(hv, "— 观望（概率在 47%~53% 之间不出手）")
            info = (f"{d} {wk}  ·  {pr['hex']} · 月亮 {pr['moon']}\n"
                    f"玄学预测：{self._tag_txt(pr['t'])}（上涨概率 {pr['prob'] * 100:.1f}%）\n"
                    f"实际：{'最新' if live else '收盘'} {p[-1]:.2f}，{ret * 100:+.2f}%（前收 {pc:.2f}）\n"
                    f"结果：{vt}{'（盘中暂定）' if live else ''}{'' if pr['oos'] else '（预热期·样本内）'}")
        else:
            hv, info = 0, f"{d} {wk}\n无对应预测（不在回测区间内）\n实际：{ret * 100:+.2f}%"
        early = p[xs < L * 0.35]
        top = len(early) and float(np.mean(early > pc + m * 0.2)) > 0.3
        ax.text(0.008, 0.03 if top else 0.975, info, transform=ax.transAxes, va="bottom" if top else "top", ha="left",
                fontsize=9, linespacing=1.5, zorder=6,
                color=GOLD2 if hv == 1 else "#c7b0ff" if hv == -1 else TEXT,
                bbox=dict(boxstyle="round,pad=0.5", fc=PANEL, ec=GOLD if hv == 1 else PURPLE if hv == -1 else LINE, alpha=0.93))
        ax.set_title(f"{self.name} {d} {wk} 分时" + ("（盘中，每分钟自动刷新）" if live else ""), loc="left")
        self._rv_back = ax.text(0.995, 1.012, "« 返回 5 日分时", transform=ax.transAxes, ha="right", va="bottom",
                                color=CYAN, fontsize=9.5, picker=True,
                                bbox=dict(boxstyle="round,pad=0.3", fc=PANEL2, ec=CYAN, lw=0.8))

    def _rv_pick(self, ev):
        if ev.artist is self._rv_back and self.rv_min_day is not None:
            self.rv_min_day = None
            self._rv_back = None
            self.after(1, self._render_rv_chart)

    def _rv_click(self, ev):
        if self.bt is None or ev.inaxes is None or ev.xdata is None:
            return
        if self.rv_mode.get() == "k":
            if ev.button != 1:
                return
            i = int(round(ev.xdata)) + self._rv_k_off
            if 0 <= i < self.bt["n_days"]:
                self._rv_select(i)
        elif self.rv_min_day is None:
            for a, z, d in self._rv_min_spans:
                if a <= ev.xdata < z:
                    self.rv_min_day = d
                    key = self._bt_idx.get(d, "live")
                    if key == "live" and not self.rv_tree.exists("live"):
                        self._render_rv_chart()
                    else:
                        self._rv_select(key)
                    break
        elif ev.button == 3 or ev.dblclick:
            self.rv_min_day = None
            self._render_rv_chart()

    def fetch_minutes(self, force=False):
        code = self.code
        if self.csv_df is not None or code.startswith("csv") or code in self._min_busy:
            return
        ent = self.minutes.get(code)
        ttl = 60 if mc.status(self.market)["kind"] == "open" else 600
        if ent and not force and time_now() - ent[0] < ttl:
            return
        self._min_busy.add(code)

        def work():
            try:
                res = data.fetch_minutes(code)
            except Exception:
                traceback.print_exc()
                res = {}
            self.q.put(("minutes", code, res))
        threading.Thread(target=work, daemon=True).start()

    # ───────────── 说明页 ─────────────
    def _build_help(self, p):
        fr = tk.Frame(p, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        fr.pack(fill="both", expand=True)
        t = tk.Text(fr, bg=PANEL, fg=TEXT, wrap="char", relief="flat", padx=self.S(30), pady=self.S(20),
                    font=(UI, 10), spacing1=self.S(3), spacing3=self.S(6), highlightthickness=0, cursor="arrow")
        sb = ttk.Scrollbar(fr, orient="vertical", command=t.yview, style="Vertical.TScrollbar")
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        t.tag_configure("h1", font=(UI, 18, "bold"), foreground=GOLD2, spacing3=self.S(12))
        t.tag_configure("h2", font=(UI, 12, "bold"), foreground=GOLD, spacing1=self.S(14))
        t.tag_configure("p", lmargin1=self.S(4), lmargin2=self.S(4), foreground=TEXT)
        t.tag_configure("warn", foreground="#ffb36b", lmargin1=self.S(4), lmargin2=self.S(4))
        for tag, s in HELP_TEXT:
            if tag == "card":
                t.window_create("end", window=self._author_card(t), padx=0, pady=self.S(6))
                t.insert("end", "\n", "p")
                continue
            t.insert("end", s + "\n", tag)
        t.configure(state="disabled")

    # ───────────── 页眉动画 ─────────────
    def _draw_header(self):
        c = self.header
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        steps = 24
        for i in range(steps):
            col = lerp_color("#121a44", BG, i / steps)
            c.create_rectangle(W * i / steps, 0, W * (i + 1) / steps + 1, H, fill=col, outline="")
        self.star_ids = []
        for x, y, b in self.stars:
            r = 1 if b < 0.8 else 1.6
            self.star_ids.append(c.create_oval(x * W - r, y * H - r, x * W + r, y * H + r, fill=lerp_color(BG, "#ffffff", 0.3 + 0.5 * b), outline=""))
        c.create_line(0, H - 1, W, H - 1, fill=GOLD_DIM)
        S = self.S
        cx, cy, R = S(56), H / 2, H * 0.44
        self.emb = (cx, cy, R)
        c.create_oval(cx - R, cy - R, cx + R, cy + R, outline=GOLD_DIM, width=1)
        c.create_oval(cx - R * 0.68, cy - R * 0.68, cx + R * 0.68, cy + R * 0.68, outline=GOLD_DIM, width=1)
        self.zod_ids = [c.create_text(cx, cy, text=g, fill=GOLD, font=(SYM, max(7, int(R / 6.5)))) for g in mystic.SIGN_GLYPH]
        self.tri_ids = [c.create_text(cx, cy, text=mystic.TRIGRAMS[k][1], fill=GOLD2, font=(SYM, max(7, int(R / 6)))) for k in (1, 5, 6, 7, 8, 4, 3, 2)]
        # 太极
        r = R * 0.36
        c.create_arc(cx - r, cy - r, cx + r, cy + r, start=90, extent=180, fill="#f2e6b8", outline="")
        c.create_arc(cx - r, cy - r, cx + r, cy + r, start=270, extent=180, fill="#141b3c", outline="")
        c.create_oval(cx - r / 2, cy - r, cx + r / 2, cy, fill="#f2e6b8", outline="")
        c.create_oval(cx - r / 2, cy, cx + r / 2, cy + r, fill="#141b3c", outline="")
        c.create_oval(cx - r / 8, cy - r / 2 - r / 8, cx + r / 8, cy - r / 2 + r / 8, fill="#141b3c", outline="")
        c.create_oval(cx - r / 8, cy + r / 2 - r / 8, cx + r / 8, cy + r / 2 + r / 8, fill="#f2e6b8", outline="")
        c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=GOLD, width=1)
        tx = cx + R + S(20)
        c.create_text(tx + 2, cy - S(10) + 2, text=APP_NAME, fill="#000000", font=(UI, 24, "bold"), anchor="w")
        c.create_text(tx, cy - S(10), text=APP_NAME, fill=GOLD2, font=(UI, 24, "bold"), anchor="w")
        self.sub_id = c.create_text(tx + 2, cy + S(22), text="易 经 卦 象  ·  六 爻 纳 甲  ·  西 洋 占 星  ·  塔 罗 牌 阵    ——    A股 · 港股 · 美股 玄学回测与推演",
                                    fill=MUTED, font=(UI, 9), anchor="w")
        self._title_r = tx + S(200)
        bb = c.bbox(self.sub_id)
        self._sub_r = (bb[2] if bb else tx + S(680)) + S(16)
        self._place_rings()
        self._draw_clock()

    # ───────────── 页眉时钟 + 三市状态 ─────────────
    MK_COLOR = {"open": "#ff6b6b", "pause": "#f0a040", "pre": CYAN, "closed": MUTED, "holiday": "#a98bf0"}

    def _draw_clock(self):
        c = getattr(self, "header", None)
        if c is None or not hasattr(self, "sub_id"):
            return
        c.delete("clk")
        W, H = c.winfo_width(), c.winfo_height()
        if W < 50:
            return
        S = self.S
        cy = H / 2
        now = dt.datetime.now(mc.BJ)
        d = now.date()
        self._clk_date = d
        ygz, _ = mystic.year_ganzhi(d.year)
        if getattr(self, "_astro_day", None) != d:
            self._astro_day, self._astro = d, mystic.astro_reading(d)
        a = self._astro
        xr = W - S(22)
        c.create_text(xr, cy - S(14), text=now.strftime("%H:%M:%S"), fill=GOLD2, font=("Consolas", 22, "bold"),
                      anchor="e", tags="clk")
        c.create_text(xr, cy + S(14), text=f"北京时间  {d:%Y-%m-%d} 周{mystic.WEEK[d.weekday()]}", fill=TEXT,
                      font=(UI, 9, "bold"), anchor="e", tags="clk")
        c.create_text(xr, cy + S(32), text=f"{ygz}年 · {mystic.day_ganzhi(d)[0]}日 · {a['phase_name']} · 月在{mystic.SIGNS[a['moon_sign']]}"
                      + (" · 水逆" if a["mercury_rx"] else ""), fill=GOLD, font=(UI, 8), anchor="e", tags="clk")
        # 三市状态卡
        clock_w = S(230)
        cw, gap = S(150), S(8)
        right = xr - clock_w
        left_lim = self._title_r + S(16)
        n = 3
        avail = right - left_lim
        if avail < n * S(110) + 2 * gap:
            self._chip_boxes = {}
            c.itemconfigure(self.sub_id, state="normal")
            return
        cw = min(cw, (avail - 2 * gap) / n)
        x0 = right - n * cw - (n - 1) * gap
        c.itemconfigure(self.sub_id, state="hidden" if x0 < self._sub_r else "normal")
        y1, y2 = S(12), H - S(12)
        self._chip_boxes = {}
        blink = now.second % 2 == 0
        for k, m in enumerate(("A股", "港股", "美股")):
            st = mc.status(m)
            col = self.MK_COLOR.get(st["kind"], MUTED)
            bx1 = x0 + k * (cw + gap)
            bx2 = bx1 + cw
            cur = m == self.market
            rrect(c, bx1, y1, bx2, y2, r=S(10), fill=lerp_color(BG, col, 0.10 if st["kind"] != "closed" else 0.04),
                  outline=GOLD if cur else lerp_color(BG, col, 0.45), width=2 if cur else 1, tags="clk")
            self._chip_boxes[m] = (bx1, y1, bx2, y2)
            px = bx1 + S(12)
            loc = st["local"]
            head = m + ("" if m == "A股" else f"  {loc:%H:%M} {st['tz']}")
            c.create_text(px, y1 + S(13), text=head, fill=GOLD2 if cur else TEXT, font=(UI, 8, "bold"), anchor="w", tags="clk")
            dot_on = st["kind"] != "open" or blink
            r = S(4)
            c.create_oval(px - r + S(3), cy + S(1) - r, px + r + S(3), cy + S(1) + r,
                          fill=col if dot_on else BG, outline=col, tags="clk")
            c.create_text(px + S(12), cy + S(1), text=st["state"], fill=col, font=(UI, 11, "bold"), anchor="w", tags="clk")
            c.create_text(px, y2 - S(12), text=st["detail"], fill=MUTED, font=(UI, 8), anchor="w", tags="clk")

    def _on_header_click(self, e):
        for m, (x1, y1, x2, y2) in getattr(self, "_chip_boxes", {}).items():
            if x1 <= e.x <= x2 and y1 <= e.y <= y2:
                if m != self.market:
                    self.select_market(m)
                return

    def _tick(self):
        try:
            self._draw_clock()
            self._live_tick()
        except Exception:
            traceback.print_exc()
        now = dt.datetime.now()
        self.after(max(50, 1000 - now.microsecond // 1000 + 5), self._tick)

    def _live_tick(self):
        """交易时段内：每 60 秒静默刷新大盘指数与分时"""
        t = time_now()
        if t - getattr(self, "_last_live", 0) < 60:
            return
        self._last_live = t
        if mc.status(self.market)["kind"] != "open":
            return
        self.load_indices(force=True, silent=True)
        if getattr(self, "current", "") == "rv" and self.csv_df is None:
            self.fetch_minutes(force=True)

    def _place_rings(self):
        if not hasattr(self, "emb"):
            return
        cx, cy, R = self.emb
        c = self.header
        for i, it in enumerate(self.zod_ids):
            a = math.radians(self.rot + i * 30)
            c.coords(it, cx + R * 0.84 * math.cos(a), cy + R * 0.84 * math.sin(a))
        for i, it in enumerate(self.tri_ids):
            a = math.radians(-self.rot * 0.6 + i * 45 - 90)
            c.coords(it, cx + R * 0.53 * math.cos(a), cy + R * 0.53 * math.sin(a))

    def _animate(self):
        self.rot = (self.rot + 0.35) % 360
        self._place_rings()
        if getattr(self, "star_ids", None) and random.random() < 0.5:
            i = random.randrange(len(self.star_ids))
            self.header.itemconfig(self.star_ids[i], fill=random.choice(["#ffffff", GOLD2, "#6670a0", "#9aa3d0"]))
        self.after(50, self._animate)

    # ───────────── 交互 ─────────────
    def select_market(self, m, run=True):
        self.market = m
        for k, b in self.mk_btns.items():
            if k == m:
                b.set_colors(GOLD, BG, GOLD2)
            else:
                b.set_colors(PANEL2, TEXT, LINE)
        self.lst.delete(0, "end")
        self.presets = list(data.PRESETS[m])
        for nm, cd in self.presets:
            self.lst.insert("end", f"  {nm}    {cd}")
        self.lst.selection_set(0)
        self.set_symbol(*self.presets[0], run=run)
        self.load_indices()
        self._draw_clock()

    def _on_list(self, e):
        s = self.lst.curselection()
        if s and s[0] < len(self.presets):
            self.set_symbol(*self.presets[s[0]], run=False)

    def set_symbol(self, name, code, run=True):
        changed = code != self.code
        self.name, self.code = name, code
        self.market = data.market_of(code) if not code.startswith("csv:") else self.market
        self.sel_label.config(text=f"◈ {name}  {code}")
        self.csv_df = None if not code.startswith("csv:") else self.csv_df
        if changed:
            self.bt = None
        self.refresh_today()
        self._draw_indices()
        if run:
            self.run()

    def on_code_enter(self):
        txt = self.code_var.get().strip()
        if not txt or txt == getattr(self, "_code_hint", None):
            return
        code = data.normalize_code(txt)
        if code and any(ch.isdigit() for ch in txt) or (code and txt.isascii() and len(txt) <= 5 and txt.upper() == txt):
            self._add_and_run(txt.upper(), code)
            return
        self.set_status(f"正在搜索「{txt}」…")
        def work():
            try:
                res = data.search(txt)
            except Exception as ex:
                res = ex
            self.q.put(("search", res, txt))
        threading.Thread(target=work, daemon=True).start()

    def _add_and_run(self, name, code):
        m = data.market_of(code)
        if m != self.market:
            self.select_market(m, run=False)
        self.presets.insert(0, (name, code))
        self.lst.insert(0, f"  {name}    {code}")
        self.lst.selection_clear(0, "end")
        self.lst.selection_set(0)
        self.set_symbol(name, code, run=True)

    def _search_dialog(self, res, kw):
        if isinstance(res, Exception) or not res:
            code = data.normalize_code(kw)
            if code:
                self._add_and_run(kw.upper(), code)
            else:
                messagebox.showinfo(APP_NAME, f"未找到「{kw}」相关标的")
            self.set_status("就绪")
            return
        if len(res) == 1:
            self._add_and_run(res[0][0], res[0][1])
            return
        win = tk.Toplevel(self)
        win.title("选择标的")
        win.configure(bg=BG2)
        win.transient(self)
        win.geometry(f"{self.S(420)}x{self.S(380)}+{self.winfo_rootx() + self.S(320)}+{self.winfo_rooty() + self.S(160)}")
        tk.Label(win, text=f"「{kw}」搜索结果（双击选择）", bg=BG2, fg=GOLD2, font=(UI, 11, "bold")).pack(anchor="w", padx=12, pady=8)
        lb = tk.Listbox(win, bg=PANEL, fg=TEXT, selectbackground="#2d3a80", selectforeground=GOLD2, font=(UI, 10),
                        highlightthickness=0, bd=0, activestyle="none")
        lb.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        for nm, cd, mk in res:
            lb.insert("end", f"  [{mk}]  {nm}    {cd}")
        def pick(e=None):
            s = lb.curselection()
            if s:
                nm, cd, _ = res[s[0]]
                win.destroy()
                self._add_and_run(nm, cd)
        lb.bind("<Double-Button-1>", pick)
        lb.bind("<Return>", pick)
        self.set_status("就绪")

    def import_csv(self):
        path = filedialog.askopenfilename(title="导入行情 CSV", filetypes=[("CSV", "*.csv"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            df = data.load_csv(path)
        except Exception as ex:
            messagebox.showerror(APP_NAME, f"CSV 读取失败：{ex}")
            return
        nm = os.path.splitext(os.path.basename(path))[0]
        self.csv_df = df
        self.name, self.code = nm, nm
        self.sel_label.config(text=f"◈ {nm}  (CSV · {len(df)} 行)")
        self.bt = None
        self.run(use_csv=True)

    def set_status(self, s):
        self.status.config(text=s)

    def run(self, force=False, use_csv=False):
        if self.busy:
            return
        try:
            start = dt.date.fromisoformat(self.start_var.get().strip())
            hz = max(1, min(60, int(self.hz_var.get())))
            th = float(self.th_var.get())
        except Exception:
            messagebox.showerror(APP_NAME, "参数格式有误：起始日形如 2012-01-01，推演天数 1-60，阈值为小数")
            return
        self.busy = True
        self.run_btn.config(text="☯  推演中 …")
        self.pb["value"] = 0
        args = dict(code=self.code, start=start, hz=hz, th=th, w=self._weights(), short=self.short_var.get(),
                    force=force, csv=self.csv_df if (use_csv or self.csv_df is not None) else None, hb=self.hour_branch(),
                    market=self.market)
        threading.Thread(target=self._worker, args=(args,), daemon=True).start()

    def _worker(self, a):
        try:
            log = lambda s: self.q.put(("status", s))
            if a["csv"] is not None:
                df, name, code = a["csv"], None, a["code"]
                df = df[df["date"].dt.date >= a["start"]].reset_index(drop=True)
            else:
                df, name, code = data.load_history(a["code"], a["start"], force=a["force"], log=log)
            if len(df) < 120:
                raise RuntimeError("有效行情不足 120 个交易日，请调早起始日期")
            log(f"已取得 {len(df)} 根日K，正在逐日起卦 / 排盘 / 抽牌 …")
            prog = lambda i, n: self.q.put(("prog", 5 + 85 * i / n))
            bt = engine.backtest(df, code, a["hb"], a["w"], a["th"], a["short"], progress=prog)
            try:
                bt["ta"] = techta.analyze(bt, a["short"])
            except Exception:
                traceback.print_exc()
                bt["ta"] = None
            log("回测完成，正在推演未来 …")
            fc = engine.forecast(bt, code, a["hb"], a["hz"], a["w"], market=a.get("market"))
            self.q.put(("done", bt, fc, name, code))
        except Exception as ex:
            traceback.print_exc()
            self.q.put(("error", str(ex)))

    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "status":
                    self.set_status(msg[1])
                elif kind == "prog":
                    self.pb["value"] = msg[1]
                elif kind == "search":
                    self._search_dialog(msg[1], msg[2])
                elif kind == "indices":
                    _, mk, res = msg
                    self._idx_cache[mk] = (time_now(), res)
                    if mk == self.market:
                        self.idx_data = res
                        self._draw_indices()
                elif kind == "minutes":
                    _, code, res = msg
                    self._min_busy.discard(code)
                    old = self.minutes.get(code)
                    if res or not old:
                        self.minutes[code] = (time_now(), res)
                    if code == self.code and self.bt is not None:
                        lv_before = self.rv_tree.exists("live")
                        if self._live_row() is not None or lv_before:
                            self._rv_fill()
                        if self.rv_mode.get() == "m" and getattr(self, "current", "") == "rv":
                            self._render_rv_chart()
                elif kind == "error":
                    self.busy = False
                    self.run_btn.config(text="☯  起卦 · 回测 · 推演")
                    self.pb["value"] = 0
                    self.set_status("出错：" + msg[1])
                    messagebox.showerror(APP_NAME, msg[1])
                elif kind == "done":
                    _, bt, fc, name, code = msg
                    self.busy = False
                    self.run_btn.config(text="☯  起卦 · 回测 · 推演")
                    self.pb["value"] = 100
                    if code != self.code and not self.code.startswith("csv"):
                        # 美股代码可能被补全了交易所后缀
                        self.code = code
                    if name and (self.name.isascii() or self.name == code):
                        self.name = name
                        self.sel_label.config(text=f"◈ {name}  {code}")
                    self.bt, self.fc = bt, fc
                    self.view_date = fc["days"][0]
                    self.set_status(f"完成 · {self.name} {bt['n_days']} 个交易日回测，推演 {len(fc['rows'])} 日")
                    self._render_bt()
                    self._render_fc()
                    self._render_rv()
                    self._render_tc()
                    self.fetch_minutes()
                    self.refresh_today()
                    if os.environ.get("XUANJI_SNAP"):
                        self.after(800, self._snap)
        except queue.Empty:
            pass
        self.after(60, self._poll)

    def _snap(self):
        """开发用：自动截取四个页面"""
        from PIL import ImageGrab
        out = os.environ["XUANJI_SNAP"]
        seq = ["today", "bt", "rv", "rvsel", "rvmin", "rvday", "fc"] + (["tc"] if self.ta_var.get() else []) + ["help"]

        def prep(name):
            if name == "rvsel":
                idx = [i for i in range(self.bt["n_days"] - 1, -1, -1) if self.bt["hit_day"][i] == -1]
                self._rv_select(idx[3] if len(idx) > 3 else self.bt["n_days"] - 5)
            elif name == "rvmin":
                self.rv_sel = None
                self.rv_mode.set("m"); self._rv_mode_seg.paint(); self.rv_min_day = None
                self._render_rv_chart()
            elif name == "rvday":
                res = self._min_data() or {}
                if res:
                    self.rv_min_day = sorted(res)[-2] if len(res) > 1 else sorted(res)[-1]
                self._render_rv_chart()
            else:
                self.show(name)

        def grab(path):
            """优先用 PrintWindow 抓取窗口自身内容（不受其他置顶窗口遮挡），失败回退屏幕截图"""
            try:
                import ctypes
                from ctypes import wintypes
                from PIL import Image
                u32, g32 = ctypes.windll.user32, ctypes.windll.gdi32
                hwnd = u32.GetParent(self.winfo_id()) or self.winfo_id()
                r = wintypes.RECT()
                u32.GetWindowRect(hwnd, ctypes.byref(r))
                W, H = r.right - r.left, r.bottom - r.top
                hdc = u32.GetWindowDC(hwnd)
                mdc = g32.CreateCompatibleDC(hdc)
                bmp = g32.CreateCompatibleBitmap(hdc, W, H)
                g32.SelectObject(mdc, bmp)
                ok = u32.PrintWindow(hwnd, mdc, 2)

                class BIH(ctypes.Structure):
                    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32), ("biHeight", ctypes.c_int32),
                                ("biPlanes", ctypes.c_uint16), ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                                ("biSizeImage", ctypes.c_uint32), ("a", ctypes.c_int32), ("b", ctypes.c_int32),
                                ("c", ctypes.c_uint32), ("d", ctypes.c_uint32)]
                bi = BIH(ctypes.sizeof(BIH), W, -H, 1, 32, 0, 0, 0, 0, 0, 0)
                buf = ctypes.create_string_buffer(W * H * 4)
                g32.GetDIBits(mdc, bmp, 0, H, buf, ctypes.byref(bi), 0)
                g32.DeleteObject(bmp)
                g32.DeleteDC(mdc)
                u32.ReleaseDC(hwnd, hdc)
                if not ok:
                    raise RuntimeError("PrintWindow failed")
                im = Image.frombuffer("RGB", (W, H), buf, "raw", "BGRX", 0, 1)
                ox, oy = self.winfo_rootx() - r.left, self.winfo_rooty() - r.top
                im.crop((ox, oy, ox + self.winfo_width(), oy + self.winfo_height())).save(path)
            except Exception:
                x, y = self.winfo_rootx(), self.winfo_rooty()
                ImageGrab.grab(bbox=(x, y, x + self.winfo_width(), y + self.winfo_height())).save(path)

        def shot(i=0):
            if i > 0:
                self.update_idletasks()
                grab(f"{out}_{seq[i - 1]}.png")
            if i < len(seq):
                prep(seq[i])
                self.after(2000 if seq[i].startswith("rvm") else 1200, lambda: shot(i + 1))
            else:
                self.destroy()
        self.lift(); self.attributes("-topmost", True)
        def wait(n=0):
            if (self.idx_data and (self.code in self.minutes or self.csv_df is not None)) or n > 60:
                shot(0)
            else:
                self.after(300, lambda: wait(n + 1))
        wait()


def main():
    try:
        app = App()
        app.report_callback_exception = lambda *a: traceback.print_exception(*a)
        app.mainloop()
    except Exception:
        traceback.print_exc()
        try:
            messagebox.showerror(APP_NAME, traceback.format_exc())
        except Exception:
            pass


if __name__ == "__main__":
    main()
