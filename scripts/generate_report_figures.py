#!/usr/bin/env python3
"""TimeAgent v2.3 report figures (Pillow only, 300 DPI, white background).

Usage:
    backend/.venv/bin/python scripts/generate_report_figures.py

Outputs four PNGs into docs/reports/figures/:
    fig1_architecture.png        system architecture (three layers)
    fig2_internal_benchmark.png  24-scenario internal benchmark, five iterations
    fig3_public_benchmarks.png   exhaustive public datasets & live Mistral Small 4 E2E
    fig4_workflow_demo.png       end-to-end workflow demo (three steps)

All numbers are measured values recorded in benchmarks/results/;
nothing here is estimated. Rendering is supersampled (S x) and downscaled with
LANCZOS for anti-aliased shapes. Every glyph is checked against the font chain
so that no missing-glyph boxes can appear.
"""
from __future__ import annotations

import math
import re
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "reports" / "figures"
S = 3  # supersampling factor
DPI = (300, 300)

FONT_FILES = {
    "b": "/System/Library/Fonts/STHeiti Medium.ttc",  # CJK primary (medium)
    "l": "/System/Library/Fonts/STHeiti Light.ttc",  # CJK light
    "e": "/System/Library/Fonts/SFNS.ttf",  # Latin fallback
    "m": "/System/Library/Fonts/SFNSMono.ttf",  # monospace for identifiers
}
FONT_VARIATION = {"e": b"Medium", "m": b"Medium"}
CHAINS = {
    "b": ["b", "e", "m"],
    "l": ["l", "b", "e", "m"],
    "m": ["m", "b", "e"],
    "e": ["e", "b", "m"],
}

# ---------------------------------------------------------------- palette
NAVY = "#0F2A4A"
INK = "#1F2937"
MUTED = "#64748B"
LINE = "#CBD5E1"
GRID = "#E2E8F0"
TRACK = "#E9EEF5"
BLUE = "#2563EB"
BLUE_L = "#EFF6FF"
BLUE_B = "#BFDBFE"
TEAL = "#0D9488"
TEAL_L = "#F0FDFA"
TEAL_B = "#99F6E4"
AMBER = "#D97706"
AMBER_D = "#B45309"
AMBER_L = "#FFFBEB"
AMBER_B = "#FCD34D"
GREEN = "#059669"
GREEN_L = "#ECFDF5"
GREEN_B = "#6EE7B7"
RED = "#DC2626"
RED_L = "#FEF2F2"
RED_B = "#FCA5A5"
PURPLE = "#7C3AED"
PURPLE_L = "#F5F3FF"
PURPLE_B = "#DDD6FE"
INDIGO_L = "#EEF2FF"
INDIGO_B = "#C7D2FE"
GRAY = "#94A3B8"
SHADOW = "#E6EBF2"
CODE = "#1D4ED8"

FOOT_STACK = (
    "技術棧：Serverless-Stdio MCP · 20 MCP Tools · 3 Portable Skills · Google OR-Tools CP-SAT · "
    "SQLite WAL (LiteMemoryProvider) · RFC 5545 (.ics)"
)


# ---------------------------------------------------------------- fonts
@lru_cache(maxsize=None)
def F(key: str, size: float) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(FONT_FILES[key], int(round(size * S)))
    var = FONT_VARIATION.get(key)
    if var:
        try:
            font.set_variation_by_name(var)
        except Exception:  # pragma: no cover - older font builds
            pass
    return font


_PROBE_MISSING = "\U000F0001"  # private-use plane: never present in these fonts


@lru_cache(maxsize=None)
def _probe(key: str, ch: str) -> bytes | None:
    font = F(key, 16)
    im = Image.new("L", (32 * S, 32 * S), 0)
    ImageDraw.Draw(im).text((4 * S, 4 * S), ch, font=font, fill=255)
    if im.getbbox() is None:
        return None
    return im.tobytes()


@lru_cache(maxsize=None)
def has_glyph(key: str, ch: str) -> bool:
    if ch.isspace():
        return True
    got = _probe(key, ch)
    if got is None:
        return False
    return got != _probe(key, _PROBE_MISSING)


@lru_cache(maxsize=None)
def runs(text: str, style: str) -> tuple[tuple[str, str], ...]:
    out: list[list[str]] = []
    for ch in text:
        key = next((k for k in CHAINS[style] if has_glyph(k, ch)), None)
        if key is None:
            raise ValueError(f"missing glyph {ch!r} (U+{ord(ch):04X}) in all fonts")
        if out and out[-1][1] == key:
            out[-1][0] += ch
        else:
            out.append([ch, key])
    return tuple((a, b) for a, b in out)


def run_width(text: str, style: str, size: float) -> float:
    return sum(F(k, size).getlength(sub) for sub, k in runs(text, style)) / S


TOKEN_RE = re.compile(r"[\x21-\x7e]+|\n|\s|.", re.S)
CLOSE_PUNCT = set("，。、；：！？）」』】〉》｜·,.;:!?)%")


def parse(s: str, style: str, color: str, code_color: str | None, bold_color: str | None):
    segs = []
    for part in re.split(r"(`[^`]*`|\*\*[^*]*\*\*)", s):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`") and len(part) >= 2:
            segs.append((part[1:-1], "m", code_color or color))
        elif part.startswith("**") and part.endswith("**") and len(part) >= 4:
            segs.append((part[2:-2], "b", bold_color or color))
        else:
            segs.append((part, style, color))
    return segs


def layout(segs, size: float, maxw: float | None):
    tokens = []
    for text, st, col in segs:
        if st == "m":
            pieces = re.findall(r"[^ \n]+|\n| ", text)
        else:
            pieces = TOKEN_RE.findall(text)
        for p in pieces:
            tokens.append((p, st, col))
    lines: list[list] = [[]]
    widths = [0.0]
    for tok in tokens:
        t = tok[0]
        if t == "\n":
            lines.append([])
            widths.append(0.0)
            continue
        tw = run_width(t, tok[1], size)
        if (
            maxw is not None
            and lines[-1]
            and widths[-1] + tw > maxw
            and t not in CLOSE_PUNCT
        ):
            if t.isspace():
                continue
            lines.append([])
            widths.append(0.0)
        if not lines[-1] and t.isspace():
            continue
        lines[-1].append(tok)
        widths[-1] += tw
    for i, ln in enumerate(lines):
        while ln and ln[-1][0].isspace():
            widths[i] -= run_width(ln[-1][0], ln[-1][1], size)
            ln.pop()
    return lines, widths


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w: int, h: int, name: str):
        self.w, self.h, self.name = w, h, name
        self.img = Image.new("RGB", (w * S, h * S), "white")
        self.d = ImageDraw.Draw(self.img)
        self._dry = 0
        self.warnings: list[str] = []

    @contextmanager
    def dry(self):
        self._dry += 1
        try:
            yield
        finally:
            self._dry -= 1

    @staticmethod
    def _b(box):
        return [v * S for v in box]

    def warn(self, msg: str):
        if not self._dry:
            self.warnings.append(msg)

    # shapes -----------------------------------------------------------
    def rrect(self, box, r=12, fill=None, outline=None, width=0.0, corners=None):
        if self._dry:
            return
        kw = {"corners": corners} if corners is not None else {}
        self.d.rounded_rectangle(
            self._b(box), radius=r * S, fill=fill, outline=outline,
            width=int(round(width * S)), **kw,
        )

    def card(self, box, fill="white", outline=LINE, r=14, width=2.0, shadow=True):
        if shadow:
            x0, y0, x1, y1 = box
            self.rrect((x0 + 2, y0 + 5, x1 + 2, y1 + 5), r, fill=SHADOW)
        self.rrect(box, r, fill=fill, outline=outline, width=width)

    def rect(self, box, fill=None, outline=None, width=0.0):
        if self._dry:
            return
        self.d.rectangle(self._b(box), fill=fill, outline=outline, width=int(round(width * S)))

    def ellipse(self, cx, cy, rx, ry=None, fill=None, outline=None, width=0.0):
        if self._dry:
            return
        ry = rx if ry is None else ry
        self.d.ellipse(self._b((cx - rx, cy - ry, cx + rx, cy + ry)), fill=fill,
                       outline=outline, width=int(round(width * S)))

    def polygon(self, pts, fill=None, outline=None, width=0.0):
        if self._dry:
            return
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=fill, outline=outline,
                       width=int(round(width * S)))

    def line(self, pts, fill=INK, width=2.0, dash=None):
        if self._dry:
            return
        if dash:
            on, off = dash
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                L = math.hypot(x1 - x0, y1 - y0)
                if L == 0:
                    continue
                ux, uy = (x1 - x0) / L, (y1 - y0) / L
                t = 0.0
                while t < L:
                    t2 = min(L, t + on)
                    self.d.line([((x0 + ux * t) * S, (y0 + uy * t) * S),
                                 ((x0 + ux * t2) * S, (y0 + uy * t2) * S)],
                                fill=fill, width=int(round(width * S)))
                    t = t2 + off
            return
        self.d.line([(x * S, y * S) for x, y in pts], fill=fill,
                    width=int(round(width * S)), joint="curve")

    def _head(self, tip, frm, fill, head):
        (px, py), (qx, qy) = tip, frm
        L = math.hypot(px - qx, py - qy) or 1.0
        ux, uy = (px - qx) / L, (py - qy) / L
        bx, by = px - ux * head, py - uy * head
        nx, ny = -uy, ux
        w = head * 0.58
        self.polygon([(px, py), (bx + nx * w, by + ny * w), (bx - nx * w, by - ny * w)], fill=fill)
        return bx + ux * 1.5, by + uy * 1.5

    def arrow(self, pts, fill=NAVY, width=4.0, head=18, both=False, dash=None):
        pts = list(pts)
        if self._dry:
            return
        end = self._head(pts[-1], pts[-2], fill, head)
        pts[-1] = end
        if both:
            start = self._head(pts[0], pts[1], fill, head)
            pts[0] = start
        self.line(pts, fill=fill, width=width, dash=dash)

    def check(self, cx, cy, r=13, color=GREEN):
        self.ellipse(cx, cy, r, fill=color)
        self.line([(cx - r * 0.45, cy + r * 0.02), (cx - r * 0.1, cy + r * 0.38),
                   (cx + r * 0.5, cy - r * 0.35)], fill="white", width=max(2.0, r * 0.22))

    def diamond(self, cx, cy, r, fill=AMBER, outline=None, width=0):
        self.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=fill,
                     outline=outline, width=width)

    # text -------------------------------------------------------------
    def text(self, x, y, s, size, style="l", color=INK, anchor="l", maxw=None,
             lh=1.34, valign="t", code_color=None, bold_color=None):
        segs = parse(s, style, color, code_color, bold_color)
        lines, widths = layout(segs, size, maxw)
        lhp = size * lh
        H = lhp * len(lines)
        top = y - H / 2 if valign == "m" else (y - H if valign == "b" else y)
        W = max(widths) if widths else 0.0
        if maxw is not None and W > maxw + 0.5:
            self.warn(f"text overflow ({W:.0f}>{maxw:.0f}): {s[:40]!r}")
        if not self._dry:
            for i, (toks, w) in enumerate(zip(lines, widths)):
                X = x if anchor == "l" else (x - w / 2 if anchor == "c" else x - w)
                base = top + i * lhp + lhp / 2 + 0.33 * size
                for t, st, col in toks:
                    for sub, key in runs(t, st):
                        f = F(key, size)
                        self.d.text((X * S, base * S), sub, font=f, fill=col, anchor="ls")
                        X += f.getlength(sub) / S
        return W, H

    def measure(self, s, size, style="l", maxw=None, lh=1.34):
        with self.dry():
            return self.text(0, 0, s, size, style, maxw=maxw, lh=lh)

    def chip(self, x, y, s, size, fg, bg, border=None, padx=12, pady=5, anchor="l",
             style="b", r=None, valign="t"):
        w, h = self.measure(s, size, style, lh=1.25)
        bw, bh = w + 2 * padx, h + 2 * pady
        x0 = x if anchor == "l" else (x - bw / 2 if anchor == "c" else x - bw)
        y0 = y if valign == "t" else y - bh / 2
        self.rrect((x0, y0, x0 + bw, y0 + bh), r if r is not None else bh / 2, fill=bg,
                   outline=border, width=2 if border else 0)
        self.text(x0 + padx, y0 + pady, s, size, style, fg, lh=1.25)
        return bw, bh

    def bullets(self, x, y, items, size, style="l", color=INK, maxw=None, gap=8,
                dot=None, code_color=CODE, lh=1.34):
        dot = dot or color
        indent = size * 0.95
        for it in items:
            self.ellipse(x + size * 0.32, y + size * lh / 2, size * 0.13, fill=dot)
            _, h = self.text(x + indent, y, it, size, style, color,
                             maxw=None if maxw is None else maxw - indent,
                             code_color=code_color, lh=lh)
            y += h + gap
        return y

    def save(self):
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out = OUT_DIR / self.name
        img = self.img.resize((self.w, self.h), Image.LANCZOS)
        img.save(out, dpi=DPI, optimize=True)
        for w in self.warnings:
            print(f"  [warn] {self.name}: {w}")
        print(f"wrote {out.relative_to(ROOT)}  {self.w}x{self.h}px @300dpi")
        return out


# ---------------------------------------------------------------- shared parts
def header(c: Canvas, title: str, subtitle: str):
    c.rect((0, 0, c.w, 10), fill=NAVY)
    c.rect((0, 10, c.w, 14), fill=BLUE)
    c.text(c.w / 2, 34, title, 50, "b", NAVY, anchor="c")
    c.text(c.w / 2, 104, subtitle, 25, "l", MUTED, anchor="c")


def footer(c: Canvas, left: str, right: str = "TimeAgent v2.3"):
    y = c.h - 56
    c.line([(50, y), (c.w - 50, y)], fill=GRID, width=2)
    c.text(50, y + 13, left, 21, "l", MUTED)
    c.text(c.w - 50, y + 13, right, 21, "b", MUTED, anchor="r")


def panel(c: Canvas, box, title, accent, band=72, size=29):
    x0, y0, x1, y1 = box
    c.card(box, fill="white", outline=LINE, r=20, width=2)
    c.rrect((x0, y0, x1, y0 + band), 20, fill=accent, corners=(True, True, False, False))
    c.text((x0 + x1) / 2, y0 + band / 2, title, size, "b", "white", anchor="c", valign="m",
           maxw=x1 - x0 - 30)


def plain_panel(c: Canvas, box, title, size=26, legend=None):
    """White panel with a dark title row and optional right-aligned legend."""
    x0, y0, x1, y1 = box
    c.card(box, fill="white", outline=LINE, r=18, width=2)
    c.rect((x0 + 24, y0 + 20, x0 + 31, y0 + 20 + size * 1.4), fill=BLUE)
    c.text(x0 + 44, y0 + 20, title, size, "b", NAVY)
    if legend:
        lx = x1 - 26
        for label, color, kind in reversed(legend):
            w, _ = c.measure(label, 22, "b")
            c.text(lx, y0 + 20 + size * 0.7, label, 22, "b", INK, anchor="r", valign="m")
            lx -= w + 12
            cy = y0 + 20 + size * 0.7
            if kind == "bar":
                c.rrect((lx - 26, cy - 11, lx, cy + 11), 4, fill=color)
                lx -= 26
            elif kind == "line":
                c.line([(lx - 44, cy), (lx, cy)], fill=color, width=5)
                c.ellipse(lx - 22, cy, 8, fill="white", outline=color, width=4)
                lx -= 44
            elif kind == "dash":
                c.line([(lx - 44, cy), (lx, cy)], fill=color, width=4, dash=(9, 6))
                c.ellipse(lx - 22, cy, 7, fill=color)
                lx -= 44
            lx -= 30


# ================================================================ FIG 1
def fig1():
    W, H = 2400, 1450
    c = Canvas(W, H, "fig1_architecture.png")
    header(c, "TimeAgent v2.3 雙腦協作與零刪除確定性排程系統架構圖",
           "Host-LLM-First：宿主 AI 負責語意理解與對話；所有寫入一律通過安全閘門，並交由 CP-SAT 確定性求解與守門驗證")
    top, bot = 160, 1290
    L = (50, top, 616, bot)
    M = (884, top, 1534, bot)
    R = (1640, top, 2350, bot)
    panel(c, L, "宿主 AI 認知層 (Host-LLM-First)", PURPLE)
    panel(c, M, "安全閘門與情境感知編譯層", AMBER)
    panel(c, R, "確定性求解與永續同步核心", BLUE)

    # ---- left column
    lx0, lx1 = L[0] + 24, L[2] - 24
    c.text(lx0, 252, "宿主平台（任一皆可）", 23, "b", MUTED)
    hosts = [("G", "Google Antigravity (Gemini)", "#1A73E8"),
             ("A", "Anthropic Claude (Code/Desktop)", "#B4532A"),
             ("C", "Cursor", "#111827"),
             ("H", "Hermes Agent", "#6D28D9")]
    y = 292
    for letter, name, col in hosts:
        c.card((lx0, y, lx1, y + 68), fill=PURPLE_L, outline=PURPLE_B, r=14, width=2, shadow=False)
        c.ellipse(lx0 + 38, y + 34, 22, fill=col)
        c.text(lx0 + 38, y + 34, letter, 24, "e", "white", anchor="c", valign="m")
        c.text(lx0 + 76, y + 34, name, 26, "b", INK, valign="m", maxw=lx1 - lx0 - 90)
        y += 68 + 13
    # loads
    c.arrow([(340, y - 2), (340, y + 40)], fill=PURPLE, width=4, head=14)
    c.text(360, y + 19, "啟動即載入守則與技能", 22, "l", MUTED, valign="m")
    y += 50
    c.card((lx0, y, lx1, y + 112), fill="white", outline=PURPLE_B, r=14, width=2.5)
    c.rrect((lx0, y, lx0 + 10, y + 112), 5, fill=PURPLE)
    c.text(lx0 + 28, y + 16, "`rules/AGENTS.md`（防幻覺守則）", 26, "b", INK, code_color=PURPLE)
    c.text(lx0 + 28, y + 60, "禁止臆測補齊欄位 · 寫入前必經確認卡", 23, "l", MUTED, maxw=lx1 - lx0 - 40)
    y += 112 + 20
    sk_top = y
    c.card((lx0, sk_top, lx1, bot - 24), fill="white", outline=PURPLE_B, r=14, width=2.5)
    c.rrect((lx0, sk_top, lx0 + 10, bot - 24), 5, fill=PURPLE)
    c.text(lx0 + 28, sk_top + 16, "3 大可攜式 Skills", 27, "b", INK)
    c.text(lx1 - 18, sk_top + 22, "SKILL.md · 跨宿主可攜", 21, "l", MUTED, anchor="r")
    skills = [("time-assistant-pipeline", "行程安排 · 查詢空檔 · 突發重排"),
              ("pm-partner-wbs", "專案 WBS 拆解 · DAG 依賴 · 連鎖風險審查"),
              ("habit-memory-curator", "作息偏好 · 睡眠精力 · 實際耗時記憶")]
    y = sk_top + 70
    avail = (bot - 24 - 18) - y
    sh = (avail - 2 * 12) / 3
    for name, desc in skills:
        c.rrect((lx0 + 24, y, lx1 - 18, y + sh), 12, fill=PURPLE_L, outline=PURPLE_B, width=1.5)
        c.text(lx0 + 44, y + sh * 0.33, name, 24, "m", PURPLE, valign="m")
        c.text(lx0 + 44, y + sh * 0.70, desc, 22, "l", INK, valign="m", maxw=lx1 - lx0 - 80)
        y += sh + 12

    # ---- protocol gap
    gx0, gx1 = L[2], M[0]
    gcx = (gx0 + gx1) / 2
    c.arrow([(gx0 + 6, 430), (gx1 - 6, 430)], fill=PURPLE, width=4, head=16)
    c.text(gcx, 420, "工具呼叫 · 語意欄位", 21, "l", MUTED, anchor="c", valign="b")
    c.arrow([(gx1 - 6, 1050), (gx0 + 6, 1050)], fill=AMBER, width=4, head=16)
    c.text(gcx, 1060, "結構化結果 · 反問", 21, "l", MUTED, anchor="c")
    c.arrow([(gx0 + 6, 740), (gx1 - 6, 740)], fill=NAVY, width=7, head=22, both=True)
    pw = 232
    items = [("Serverless-Stdio MCP 協定", 23, "b", NAVY),
             ("20 個確定性工具", 24, "b", BLUE),
             ("零額外金鑰", 22, "l", INK)]
    hs = [c.measure(t, s, st, maxw=pw - 24)[1] for t, s, st, _ in items]
    ph = sum(hs) + 2 * 10 + 44
    py0 = 740 - ph / 2
    c.card((gcx - pw / 2, py0, gcx + pw / 2, py0 + ph), fill="white", outline=NAVY, r=16, width=3)
    yy = py0 + 22
    for (t, s, st, col), h in zip(items, hs):
        c.text(gcx, yy, t, s, st, col, anchor="c", maxw=pw - 24)
        yy += h + 10

    # ---- middle column
    mx0, mx1 = M[0] + 24, M[2] - 24
    mw = mx1 - mx0

    def gate_card(y0, y1, fill, border, accent, icon, title, sub, items):
        c.card((mx0, y0, mx1, y1), fill=fill, outline=border, r=16, width=2)
        icon(mx0 + 44, y0 + 46)
        c.text(mx0 + 84, y0 + 16, title, 27, "b", INK)
        c.text(mx0 + 84, y0 + 54, sub, 21, "e", MUTED)
        end = c.bullets(mx0 + 24, y0 + 100, items, 24, "l", INK, maxw=mw - 44, gap=10,
                        dot=accent)
        if end > y1 - 8:
            c.warn(f"gate card overflow: {title}")

    def icon_diamond(x, y):
        c.diamond(x, y, 25, fill=AMBER)
        c.diamond(x, y, 11, fill="white")

    def icon_lock(x, y):
        c.line([(x - 11, y - 2), (x - 11, y - 12)], fill=TEAL, width=5)
        c.line([(x + 11, y - 2), (x + 11, y - 12)], fill=TEAL, width=5)
        if not c._dry:
            c.d.arc(c._b((x - 11, y - 25, x + 11, y + 1)), 180, 360, fill=TEAL, width=5 * S)
        c.rrect((x - 19, y - 3, x + 19, y + 24), 5, fill=TEAL)
        c.ellipse(x, y + 10, 4, fill="white")

    def icon_radar(x, y):
        for r_, col in ((25, INDIGO_B), (17, "#A5B4FC"), (9, "#6366F1")):
            c.ellipse(x, y, r_, fill=col)
        c.line([(x, y), (x + 20, y - 15)], fill="white", width=3)

    gate_card(252, 520, AMBER_L, AMBER_B, AMBER, icon_diamond,
              "(a) 來源驗證鑽石閘門", "Provenance Diamond Gate",
              ["缺結束時間 → **阻擋寫入**並反問 `needs_info`",
               "防止 AI 擅自補齊；使用者於確認卡確認後才寫入"])
    gate_card(542, 790, TEAL_L, TEAL_B, TEAL, icon_lock,
              "(b) 隱私零外洩投影", "Privacy Zero-Leak",
              ["`free_busy` 與儀表板僅輸出**時段與分類**",
               "事件標題完全隔離，對外僅顯示「忙」"])
    gate_card(812, bot - 24, INDIGO_L, INDIGO_B, "#4F46E5", icon_radar,
              "(c) 多維情境感知編譯器", "Context-Aware Constraint Compiler",
              ["天氣：降雨 **≥ 70%** 自動加 **10m** 緩衝",
               "交通：Google Routes 即時延遲",
               "生理：睡眠/體力 → `E(t) ∈ {1,2,3}`",
               "習慣：工期倍數 `0.8–1.8` 校準",
               "缺資料：`unknown` 安全降級（不臆測）"])

    # ---- gap middle -> right
    hx0, hx1 = M[2], R[0]
    c.arrow([(hx0 + 6, 520), (hx1 - 6, 520)], fill=NAVY, width=6, head=20)
    c.text((hx0 + hx1) / 2, 508, "編譯後\n約束模型", 21, "l", MUTED, anchor="c", valign="b")

    # ---- right column
    rx0, rx1 = R[0] + 24, R[2] - 24
    c.card((rx0, 252, rx1, 770), fill=NAVY, outline=None, r=18, width=0)
    c.text(rx0 + 28, 272, "Google OR-Tools CP-SAT", 34, "b", "white")
    c.text(rx0 + 28, 322, "＋ CPM 關鍵路徑求解器", 29, "b", "#FDE68A")
    # mini DAG
    dg = (rx0 + 24, 384, rx1 - 24, 540)
    c.rrect(dg, 12, fill="#18406B")
    c.text(dg[2] - 14, dg[1] + 10, "多前置 DAG · 關鍵路徑（示意）", 19, "l", "#BFDBFE", anchor="r")
    nodes = {"需求": (1760, 470), "設計": (1925, 438), "硬體": (1925, 506),
             "整合測試": (2092, 470), "簡報": (2242, 470)}
    crit = {("需求", "硬體"), ("硬體", "整合測試"), ("整合測試", "簡報")}
    edges = [("需求", "設計"), ("需求", "硬體"), ("設計", "整合測試"), ("硬體", "整合測試"),
             ("整合測試", "簡報")]
    nw = {k: (c.measure(k, 20, "b")[0] + 22) for k in nodes}
    for a, b in edges:
        (ax, ay), (bx, by) = nodes[a], nodes[b]
        col = "#FBBF24" if (a, b) in crit else "#93C5FD"
        c.arrow([(ax + nw[a] / 2, ay), (bx - nw[b] / 2 - 2, by)], fill=col, width=3, head=11)
    for k, (x, yv) in nodes.items():
        oncrit = any(k in e for e in crit)
        c.rrect((x - nw[k] / 2, yv - 18, x + nw[k] / 2, yv + 18), 9,
                fill="#FEF3C7" if oncrit else "#DBEAFE")
        c.text(x, yv, k, 20, "b", NAVY, anchor="c", valign="m")
    c.bullets(rx0 + 28, 566,
              ["`project_task_dep` 多前置匯流 DAG",
               "拓撲貪婪 Warm-Start 初始解",
               "自適應決定性預算（<=30: `0.20s`；>30: `0.015n`）"],
              25, "l", "white", maxw=rx1 - rx0 - 50, gap=12, dot="#FBBF24",
              code_color="#93C5FD")
    c.arrow([(1995, 774), (1995, 810)], fill=NAVY, width=5, head=15)
    c.text(2012, 792, "四大保證模組", 21, "b", MUTED, valign="m")

    mods = [("Guard 零刪除守門員", "0 刪除／不動釘選／守工時", GREEN, GREEN_L, GREEN_B, "1"),
            ("DARC 連鎖風險診斷", "`downstream_impacted` 連鎖影響與處置建議", RED, RED_L, RED_B, "2"),
            ("v2 雙向原子快照撤銷", "行程＋專案狀態快照\n支援一鍵雙向 undo 還原", PURPLE, PURPLE_L, PURPLE_B, "3"),
            ("CJK 本機記憶＋.ics 同步", "CJK BM25（100% 召回）\n＋ RFC 5545 雙向同步", TEAL, TEAL_L, TEAL_B, "4")]
    cw = (rx1 - rx0 - 16) / 2
    for i, (t, body, col, fill, border, num) in enumerate(mods):
        cx0 = rx0 + (i % 2) * (cw + 16)
        cy0 = 818 + (i // 2) * (226 + 14)
        cy1 = cy0 + 222
        c.card((cx0, cy0, cx0 + cw, cy1), fill=fill, outline=border, r=14, width=2)
        c.rrect((cx0, cy0, cx0 + cw, cy0 + 8), 4, fill=col, corners=(True, True, False, False))
        c.ellipse(cx0 + 36, cy0 + 50, 18, fill=col)
        c.text(cx0 + 36, cy0 + 50, num, 22, "e", "white", anchor="c", valign="m")
        _, th = c.text(cx0 + 66, cy0 + 30, t, 25, "b", INK, maxw=cw - 80)
        _, bh = c.text(cx0 + 22, cy0 + 40 + max(th, 40) + 12, body, 23, "l", INK, maxw=cw - 40,
                       code_color=col)
        if cy0 + 40 + max(th, 40) + 12 + bh > cy1 - 6:
            c.warn(f"module overflow: {t}")

    # ---- feedback loop
    fy = 1338
    c.line([(1995, bot + 2), (1995, fy), (340, fy)], fill=GRAY, width=4)
    c.arrow([(340, fy), (340, bot + 4)], fill=GRAY, width=4, head=16)
    msg = "排程結果、DARC 預警與快照編號回傳宿主 AI，以自然語言回覆使用者"
    w, h = c.measure(msg, 22, "b")
    c.rrect((1167 - w / 2 - 18, fy - h / 2 - 6, 1167 + w / 2 + 18, fy + h / 2 + 6), 16,
            fill="white", outline=GRAY, width=2)
    c.text(1167, fy, msg, 22, "b", MUTED, anchor="c", valign="m")
    footer(c, FOOT_STACK)
    return c.save()


# ================================================================ FIG 2
RUNS = [
    ("run_00", "基線", 81.16, 80.32, 81.86),
    ("run_01", "精力查表", 89.34, 88.68, 89.30),
    ("run_02", "CPM+DARC", 95.69, 95.02, 95.38),
    ("run_03", "零位移護欄", 96.00, 95.60, 95.17),
    ("run_04", "多前置+定稿", 98.39, 98.00, 98.78),
]
DIMS = [
    ("D1 硬約束安全閘門（7/7 PASS）", 25.00, 25.0, "Hard Safety Gate = PASS（7 項硬約束全數通過）", GREEN),
    ("D2 RCPSP 排程品質", 24.26, 25.0, "準時率 0.96｜關鍵路徑保真 1.0", BLUE),
    ("D3 擾動穩定與生理適配", 19.13, 20.0, "穩定度 1.0｜低位移 0.968", TEAL),
    ("D4 診斷粒度與亂序不變", 15.00, 15.0, "順序不變 1.0｜DARC F1=1.0", PURPLE),
    ("D5 效能延遲與泛化一致", 15.00, 15.0, "Overall P95=80ms｜Held-out P95=239ms", AMBER),
]
DEV_C = "#3B82F6"
HO_C = "#14B8A6"
OVR_C = "#F59E0B"


def fig2():
    W, H = 2400, 1350
    c = Canvas(W, H, "fig2_internal_benchmark.png")
    header(c, "內部 24 情境論文基準五輪迭代演進與多維實測（12 Dev + 12 Held-out）",
           "103 項 pytest 全過｜滿分 100 = D1 25 + D2 25 + D3 20 + D4 15 + D5 15｜run_04 連續 3 次重跑 SHA256 全一致")
    LP = (50, 160, 1170, 1270)
    RP = (1230, 160, 2350, 1270)
    plain_panel(c, LP, "五輪迭代分數演進（Overall／Dev／Held-out）",
                legend=[("Overall", OVR_C, "line"), ("Dev 12", DEV_C, "bar"),
                        ("Held-out 12", HO_C, "bar")])
    plain_panel(c, RP, "D1–D5 維度得分率（run_04 定稿）與延遲指標")

    # badge
    badge = "+17.23 分總提升｜泛化落差 -0.78｜3 次獨立重跑 Diff = 0 (SHA256 全一致)"
    w, h = c.measure(badge, 25, "b")
    bx = (LP[0] + LP[2]) / 2
    c.rrect((bx - w / 2 - 22, 226, bx + w / 2 + 22, 226 + h + 16), 24, fill=GREEN_L,
            outline=GREEN, width=2.5)
    c.text(bx, 226 + 8, badge, 25, "b", "#047857", anchor="c")

    px0, px1, py0, py1 = 150, 1130, 320, 1080
    ymin, ymax = 70.0, 102.0

    def Y(v):
        return py1 - (v - ymin) / (ymax - ymin) * (py1 - py0)

    for v in range(70, 101, 5):
        c.line([(px0, Y(v)), (px1, Y(v))], fill=GRID, width=1.5)
        c.text(px0 - 14, Y(v), f"{v}", 22, "e", MUTED, anchor="r", valign="m")
    c.line([(px0, py0 - 6), (px0, py1)], fill=GRAY, width=2)
    c.line([(px0, py1), (px1, py1)], fill=GRAY, width=2)
    c.text(px0 - 14, py0 - 30, "分數", 21, "b", MUTED, anchor="r", valign="m")
    gw = (px1 - px0) / len(RUNS)
    pts = []
    for i, (rid, name, ov, dev, ho) in enumerate(RUNS):
        cx = px0 + gw * (i + 0.5)
        for (x0, x1, v, col) in ((cx - 74, cx - 8, dev, DEV_C), (cx + 8, cx + 74, ho, HO_C)):
            c.rrect((x0, Y(v), x1, py1), 6, fill=col, corners=(True, True, False, False))
            c.text((x0 + x1) / 2, Y(v) + 26, f"{v:.2f}", 20, "e", "white", anchor="c")
        c.text(cx, py1 + 12, rid, 22, "m", MUTED, anchor="c")
        c.text(cx, py1 + 44, name, 24, "b", INK, anchor="c")
        pts.append((cx, Y(ov), ov))
    c.line([(x, y) for x, y, _ in pts], fill=OVR_C, width=5)
    for x, y, ov in pts:
        c.ellipse(x, y, 11, fill="white", outline=OVR_C, width=4.5)
        c.chip(x - 16, y - 16, f"{ov:.2f}", 24, AMBER_D, "white", border=OVR_C, anchor="r",
               valign="t", padx=10, pady=3) if False else None
        w, h = c.measure(f"{ov:.2f}", 24, "b", lh=1.25)
        bw, bh = w + 20, h + 6
        c.rrect((x - 16 - bw, y - 16 - bh, x - 16, y - 16), bh / 2, fill="white",
                outline=OVR_C, width=2.5)
        c.text(x - 16 - bw + 10, y - 16 - bh + 3, f"{ov:.2f}", 24, "b", AMBER_D, lh=1.25)
    # deltas along the x axis band
    for i in range(1, len(RUNS)):
        d = RUNS[i][2] - RUNS[i - 1][2]
        xm = px0 + gw * i
        c.chip(xm, py1 + 92, f"+{d:.2f}", 20, GREEN, GREEN_L, anchor="c", style="b", padx=9, pady=2)
    c.text(px0, py1 + 96, "Overall 增幅", 20, "b", MUTED, anchor="r")

    # ---- right: dimension bars
    rx0, rx1 = RP[0] + 30, RP[2] - 30
    y = 240
    for label, got, full, sub, col in DIMS:
        pct = got / full * 100
        c.text(rx0, y, label, 26, "b", INK)
        c.text(rx1, y, f"{got:.2f} / {full:.1f} ({pct:.1f}%)", 26, "b", col, anchor="r")
        ty0, ty1 = y + 46, y + 80
        c.rrect((rx0, ty0, rx1, ty1), 17, fill=TRACK)
        c.rrect((rx0, ty0, rx0 + (rx1 - rx0) * pct / 100, ty1), 17, fill=col)
        c.text(rx0 + 16, y + 92, sub, 23, "l", MUTED)
        y += 150
    # metric cards
    cards = [("80 ms", "Overall P95 延遲", BLUE),
             ("239 ms", "Held-out P95 延遲", TEAL),
             ("0", "3 次重跑排程差異\n(SHA256 全一致)", GREEN)]
    cw = (rx1 - rx0 - 2 * 20) / 3
    for i, (big, lab, col) in enumerate(cards):
        x0 = rx0 + i * (cw + 20)
        c.card((x0, 1032, x0 + cw, 1240), fill="white", outline=LINE, r=16, width=2)
        c.rrect((x0, 1032, x0 + 9, 1240), 4, fill=col)
        c.text(x0 + cw / 2 + 4, 1060, big, 52, "e", col, anchor="c")
        c.text(x0 + cw / 2 + 4, 1150, lab, 22, "b", MUTED, anchor="c", maxw=cw - 30)
    footer(c, "資料來源：benchmarks/results/（run_00 – run_04、run_04_arch_repro.json、repro_3run_summary.json）")
    return c.save()


# ================================================================ FIG 3
NP_METRICS = [
    ("合法可行率", "(Hard Feasibility)", 100.0, "1000/1000", 59.9),
    ("偏好滿足率", "(Pref. Satisfaction)", 100.0, "1000/1000", 58.2),
    ("官方解答吻合", "(Exact Golden Match)", 92.1, "921/1000", 48.9),
]
NP_PEOPLE = ["2人(500)", "3人(100)", "4人(100)", "5人(100)", "6人(100)", "7人(100)"]
NP_TA = [100.0, 100.0, 100.0, 100.0, 100.0, 100.0]
NP_GEM = [68.6, 74.0, 51.0, 47.0, 41.0, 43.0]
TA_C = BLUE
GEM_C = "#94A3B8"


def metric_rows(c, x0, x1, y, rows, gap=92):
    for label, pct, frac, col in rows:
        pct_str = f"{pct:.1f}" if abs(pct - round(pct, 1)) < 1e-6 else f"{pct:.2f}"
        c.text(x0, y, label, 24, "b", INK)
        c.text(x1, y, f"{pct_str}% ({frac})", 24, "b", col, anchor="r")
        c.rrect((x0, y + 40, x1, y + 64), 12, fill=TRACK)
        c.rrect((x0, y + 40, x0 + (x1 - x0) * pct / 100, y + 64), 12, fill=col)
        y += gap
    return y


def fig3():
    W, H = 2400, 1350
    c = Canvas(W, H, "fig3_public_benchmarks.png")
    header(c, "國際公開論文資料集 100% 全量實測與真實 LLM 端到端對照",
           "NATURAL PLAN (1,000/1,000)、PSPLIB (960/960)、SCHEDBench (400/400) 與 Mistral Small 4 真實 LLM E2E (n=60)")
    LT = (50, 160, 1170, 715)
    LB = (50, 735, 1170, 1270)
    RT = (1230, 160, 2350, 715)
    RB = (1230, 735, 2350, 1270)
    plain_panel(c, LT, "Google DeepMind NATURAL PLAN arXiv:2406.04520, n=1,000", size=24)
    # second-row legend cleanly separated from panel title
    leg_x = LT[2] - 28
    for label, color in (("Gemini-1.5-Pro 5-shot", GEM_C), ("TimeAgent (CP-SAT)", TA_C)):
        lw, _ = c.measure(label, 21, "b")
        c.text(leg_x, 232, label, 21, "b", INK, anchor="r", valign="m")
        leg_x -= lw + 10
        c.rrect((leg_x - 24, 222, leg_x, 242), 4, fill=color)
        leg_x -= 48
    # grouped bars
    px0, px1, py0, py1 = 150, 1140, 342, 610

    def Y(v):
        return py1 - v / 100 * (py1 - py0)

    for v in (0, 25, 50, 75, 100):
        c.line([(px0, Y(v)), (px1, Y(v))], fill=GRID, width=1.5)
        c.text(px0 - 12, Y(v), f"{v}%", 20, "e", MUTED, anchor="r", valign="m")
    c.line([(px0, py1), (px1, py1)], fill=GRAY, width=2)
    gw = (px1 - px0) / 3
    for i, (zh, en, ta, frac, gem) in enumerate(NP_METRICS):
        cx = px0 + gw * (i + 0.5)
        c.rrect((cx - 112, Y(ta), cx - 8, py1), 6, fill=TA_C, corners=(True, True, False, False))
        c.rrect((cx + 8, Y(gem), cx + 112, py1), 6, fill=GEM_C, corners=(True, True, False, False))
        c.text(cx - 60, Y(ta) - 4, f"{ta:.1f}%", 24, "b", TA_C, anchor="c", valign="b")
        c.text(cx - 60, Y(ta) + 10, frac, 19, "e", "white", anchor="c")
        c.text(cx + 60, Y(gem) - 4, f"{gem:.1f}%", 24, "b", "#475569", anchor="c", valign="b")
        c.text(cx, py1 + 10, zh, 24, "b", INK, anchor="c")
        c.text(cx, py1 + 44, en, 20, "e", MUTED, anchor="c")

    # ---- left bottom: scaling line chart
    legend2 = [("TimeAgent (CP-SAT)", TA_C, "line"), ("Gemini-1.5-Pro 5-shot", GEM_C, "dash")]
    plain_panel(c, LB, "多人會議擴展趨勢：2～7 人可行率 (%)", size=25, legend=legend2)
    px0, px1, py0, py1 = 150, 1130, 840, 1075

    def Y2(v):
        return py1 - v / 100 * (py1 - py0)

    for v in (0, 25, 50, 75, 100):
        c.line([(px0, Y2(v)), (px1, Y2(v))], fill=GRID, width=1.5)
        c.text(px0 - 12, Y2(v), f"{v}%", 20, "e", MUTED, anchor="r", valign="m")
    c.line([(px0, py1), (px1, py1)], fill=GRAY, width=2)
    step = (px1 - px0) / len(NP_PEOPLE)
    xs = [px0 + step * (i + 0.5) for i in range(len(NP_PEOPLE))]
    for x, lab in zip(xs, NP_PEOPLE):
        c.text(x, py1 + 10, lab, 22, "b", INK, anchor="c")
    gp = [(x, Y2(v)) for x, v in zip(xs, NP_GEM)]
    c.line(gp, fill=GEM_C, width=4, dash=(12, 8))
    for (x, y), v in zip(gp, NP_GEM):
        c.ellipse(x, y, 8, fill=GEM_C)
        c.text(x, y + 14, f"{v:.1f}", 21, "b", "#475569", anchor="c")
    tp = [(x, Y2(v)) for x, v in zip(xs, NP_TA)]
    c.line(tp, fill=TA_C, width=5)
    for (x, y), v in zip(tp, NP_TA):
        c.ellipse(x, y, 9, fill="white", outline=TA_C, width=4)
        c.text(x, y - 14, f"{v:.1f}", 20, "b", TA_C, anchor="c", valign="b")
    c.text(78, 1142, "*7.9% 差異均為無最早限制下依生理精力曲線擇優之合法解；--exhaustive 求解 P50=1.0ms / P95=3.0ms",
           20.5, "l", MUTED, maxw=1064)
    c.rrect((78, 1184, 1142, 1246), 12, fill=GREEN_L, outline=GREEN_B, width=2)
    c.text(610, 1215,
           "Live Mistral Small 4 (n=60)：TimeAgent 83.3% / Exact 73.3% vs 純直排 48.3% / 33.3%（可行 +35.0%）",
           19.5, "b", "#047857", anchor="c", valign="m", maxw=1036)

    # ---- right top: PSPLIB j30 + j60 (100% exhaustive = 960/960)
    plain_panel(c, RT, "PSPLIB j30 + j60 100% 全量 RCPSP DAG (960/960, 1,920次)", size=24)
    rx0, rx1 = RT[0] + 30, RT[2] - 30
    y = metric_rows(c, rx0, rx1, 236, [
        ("480 j30 + 480 j60 全數排入", 100.0, "960/960", BLUE),
        ("全前驅 DAG 邊嚴格滿足", 100.0, "960/960", BLUE),
        ("零重疊暨 Guard 通過", 100.0, "960/960", GREEN),
        ("雙次重跑位元完全一致", 100.0, "960/960", PURPLE),
    ], gap=90)
    x = rx0
    for t, fg, bg, bd in (("j30/j60 P50 = 547 / 2,280ms", BLUE, BLUE_L, BLUE_B),
                          ("15/15 .dat 交叉驗證", BLUE, BLUE_L, BLUE_B),
                          ("單人 capacity=1（無 R1–R4）", MUTED, "#F8FAFC", LINE)):
        bw, _ = c.chip(x, y + 4, t, 20, fg, bg, border=bd, padx=12, pady=5)
        x += bw + 10

    # ---- right bottom: SCHEDBench (100% exhaustive = 400/400)
    plain_panel(c, RB, "SCHEDBench RCPSP-SM 100% 全量 (400/400, 1,200次)", size=24)
    y = metric_rows(c, rx0, rx1, 811, [
        ("400 筆 RCPSP-SM 句型全解析", 100.0, "400/400", BLUE),
        ("j60/j90/j120 全排入（自適應預算）", 100.0, "300/300", GREEN),
        ("總全排入率（含 j30 0.20s 85/100）", 96.25, "385/400", AMBER),
        ("雙次決定性 100%｜Canonical Relabel", 98.0, "392/400", PURPLE),
    ], gap=90)
    c.text(rx0, y + 4, "誠實揭露：j30 (0.20s 預算) 為 85/100；>30 任務啟用自適應預算 min(2.40, 0.015n) 後 j60–j120 全達 100/100。",
           20.5, "l", AMBER_D, maxw=rx1 - rx0, code_color=AMBER_D)
    footer(c, "資料來源：public_benchmarks_full_100pct.json ＋ public_llm_e2e_27b.json（Mistral Small 4 非中資模型實測）")
    return c.save()


# ================================================================ FIG 4
def fig4():
    W, H = 2400, 1350
    c = Canvas(W, H, "fig4_workflow_demo.png")
    header(c, "TimeAgent 實戰流程：鑽石確認卡閘門、WBS DAG 聯合求解與連鎖預警",
           "宿主 AI 解析自然語言語意欄位 → Serverless-Stdio MCP 確定性工具執行 → 回傳可驗證結果（實際工具呼叫序列）")
    top, bot = 160, 1270
    cols = [(50, 770), (840, 1560), (1630, 2350)]
    steps = [("步驟一", "鑽石防線攔截與隱私隔離", AMBER),
             ("步驟二", "生理精力與 WBS 多前置 DAG 編譯", PURPLE),
             ("步驟三", "80ms 零刪除重排、DARC 因果診斷與同步", BLUE)]
    for (x0, x1), (no, title, col) in zip(cols, steps):
        c.card((x0, top, x1, bot), fill="#F8FAFC", outline=LINE, r=20, width=2)
        c.rrect((x0, top, x1, top + 92), 20, fill=col, corners=(True, True, False, False))
        c.ellipse(x0 + 52, top + 46, 30, fill="white")
        c.text(x0 + 52, top + 46, no[-1], 30, "b", col, anchor="c", valign="m")
        c.text(x0 + 98, top + 14, no, 21, "b", "#FFFFFFCC" if False else "white")
        c.text(x0 + 98, top + 42, title, 28, "b", "white", maxw=x1 - x0 - 120)
    for (a0, a1), (b0, b1) in zip(cols, cols[1:]):
        c.arrow([(a1 + 8, 715), (b0 - 8, 715)], fill=NAVY, width=7, head=22)

    def tool_card(x0, x1, y, name, chip, chip_fg, chip_bg, lines, accent, size=23):
        inner = x1 - x0 - 44
        with c.dry():
            hs = [c.text(0, 0, ln, size, "l", maxw=inner, code_color=CODE)[1] for ln in lines]
        h = 64 + sum(hs) + 6 * (len(hs) - 1) + 18
        c.card((x0, y, x1, y + h), fill="white", outline=LINE, r=14, width=2)
        c.rrect((x0, y, x0 + 8, y + h), 4, fill=accent)
        c.chip(x0 + 22, y + 14, "MCP", 18, "white", NAVY, padx=8, pady=3, r=6)
        c.text(x0 + 88, y + 14, f"`{name}`", 24, "m", INK, code_color=NAVY)
        if chip:
            c.chip(x1 - 18, y + 12, chip, 20, chip_fg, chip_bg, anchor="r", padx=12, pady=4)
        yy = y + 62
        for ln, hh in zip(lines, hs):
            c.text(x0 + 24, yy, ln, size, "l", INK, maxw=inner, code_color=CODE)
            yy += hh + 6
        return y + h

    def bubble(x1, y, s, who="使用者", maxw=470):
        w, h = c.measure(s, 25, "b", maxw=maxw)
        c.text(x1, y, who, 19, "b", MUTED, anchor="r")
        y += 28
        c.rrect((x1 - w - 36, y, x1, y + h + 24), 20, fill=BLUE)
        c.polygon([(x1 - 22, y + h + 22), (x1 - 4, y + h + 36), (x1 - 40, y + h + 22)], fill=BLUE)
        c.text(x1 - w - 18, y + 12, s, 25, "b", "white", maxw=maxw)
        return y + h + 24

    # ---------- step 1
    x0, x1 = cols[0][0] + 24, cols[0][1] - 24
    y = top + 112
    y = bubble(x1, y, "「週四下午兩點半討論專題進度」") + 22
    y = tool_card(x0, x1, y, "stage_event_draft", "needs_info", AMBER_D, AMBER_L,
                  ["偵測 `end_time_explicit=False` → **阻擋寫入**",
                   "反問：「請問預計幾點結束？」\n（拒絕 AI 預設編造結束時間）"], AMBER, size=22) + 18
    y = bubble(x1, y, "「大約 90 分鐘」") + 20
    # confirmation card
    ch = 138
    c.card((x0, y, x1, y + ch), fill=AMBER_L, outline=AMBER, r=14, width=2.5)
    c.diamond(x0 + 40, y + 40, 18, fill=AMBER)
    c.diamond(x0 + 40, y + 40, 7, fill="white")
    c.text(x0 + 72, y + 22, "確認卡｜討論專題進度", 25, "b", INK)
    c.text(x0 + 72, y + 62, "週四 14:30 – 16:00（90 分鐘）", 24, "l", INK)
    c.chip(x1 - 20, y + ch - 50, "修改", 21, MUTED, "white", border=LINE, anchor="r", padx=14, pady=4)
    c.chip(x1 - 112, y + ch - 50, "確認寫入", 21, "white", AMBER, anchor="r", padx=14, pady=4)
    y += ch + 18
    y = tool_card(x0, x1, y, "confirm_event_draft", "已寫入", GREEN, GREEN_L,
                  ["使用者確認後才落地寫入 SQLite WAL"], AMBER) + 18
    # free_busy projection
    fh = 156
    c.card((x0, y, x1, y + fh), fill=TEAL_L, outline=TEAL_B, r=14, width=2)
    c.text(x0 + 22, y + 14, "`free_busy` 對外投影（隱私零外洩）", 23, "b", INK, code_color=TEAL)
    tx0, tx1 = x0 + 22, x1 - 22
    ty = y + 66
    c.rrect((tx0, ty, tx1, ty + 44), 8, fill="white", outline=TEAL_B, width=1.5)
    # timeline 13:00 - 18:00
    def TX(hh):
        return tx0 + (hh - 13) / 5 * (tx1 - tx0)
    c.rrect((TX(14.5), ty + 4, TX(16), ty + 40), 6, fill=TEAL)
    c.text((TX(14.5) + TX(16)) / 2, ty + 22, "14:30–16:00 忙", 21, "b", "white", anchor="c", valign="m")
    for hh in (13, 14, 15, 16, 17, 18):
        c.text(TX(hh) if 13 < hh < 18 else (tx0 + 4 if hh == 13 else tx1 - 4), ty + 52, f"{hh}:00",
               17, "e", MUTED, anchor="c" if 13 < hh < 18 else ("l" if hh == 13 else "r"))
    c.text(tx1, y + 18, "標題已隔離", 19, "b", TEAL, anchor="r")
    y += fh
    if y > bot - 14:
        c.warn(f"step1 overflow y={y}")

    # ---------- step 2
    x0, x1 = cols[1][0] + 24, cols[1][1] - 24
    y = top + 112
    c.card((x0, y, x1, y + 168), fill="white", outline=LINE, r=14, width=2)
    c.rrect((x0, y, x0 + 8, y + 168), 4, fill=PURPLE)
    c.text(x0 + 24, y + 14, "情境輸入（健康捷徑＋天氣）", 23, "b", INK)
    cx = x0 + 24
    bw, _ = c.chip(cx, y + 58, "`sleep_hours = 5.0`", 23, PURPLE, PURPLE_L, border=PURPLE_B, style="l",
                   padx=14, pady=6)
    c.chip(cx + bw + 14, y + 58, "降雨機率 80% → +10m 緩衝", 23, "#0369A1", "#F0F9FF",
           border="#BAE6FD", padx=14, pady=6)
    c.text(x0 + 24, y + 116, "→ 睡眠/體力編譯為精力等級 `E(t) ∈ {1,2,3}`；降雨 ≥ 70% 自動加緩衝",
           22, "l", MUTED, maxw=x1 - x0 - 44, code_color=PURPLE)
    y += 168 + 18
    # WBS tool card with DAG
    dag_h = 330
    c.card((x0, y, x1, y + dag_h), fill="white", outline=LINE, r=14, width=2)
    c.rrect((x0, y, x0 + 8, y + dag_h), 4, fill=PURPLE)
    c.chip(x0 + 22, y + 14, "MCP", 18, "white", NAVY, padx=8, pady=3, r=6)
    c.text(x0 + 88, y + 14, "`create_project_wbs`", 24, "m", INK, code_color=NAVY)
    c.chip(x1 - 18, y + 12, "拓撲檢查 通過", 20, GREEN, GREEN_L, anchor="r", padx=12, pady=4)
    c.text(x0 + 24, y + 60, "依拓撲檢查建立 WBS 子任務（需求→設計/硬體雙分支→匯流整合測試→簡報）",
           22, "l", INK, maxw=x1 - x0 - 44)
    gy = y + 186
    span = x1 - x0 - 48
    colx = [x0 + 24 + span * f for f in (0.09, 0.36, 0.64, 0.90)]
    nd = {"需求": (colx[0], gy), "設計": (colx[1], gy - 46), "硬體": (colx[1], gy + 46),
          "整合測試": (colx[2], gy), "簡報": (colx[3], gy)}
    nwd = {k: c.measure(k, 22, "b")[0] + 30 for k in nd}
    for a, b in [("需求", "設計"), ("需求", "硬體"), ("設計", "整合測試"), ("硬體", "整合測試"),
                 ("整合測試", "簡報")]:
        (ax, ay), (bx, by) = nd[a], nd[b]
        c.arrow([(ax + nwd[a] / 2, ay), (bx - nwd[b] / 2 - 2, by)], fill=PURPLE, width=3.5, head=13)
    for k, (nx, ny) in nd.items():
        hl = k == "整合測試"
        c.rrect((nx - nwd[k] / 2, ny - 22, nx + nwd[k] / 2, ny + 22), 11,
                fill=PURPLE if hl else PURPLE_L, outline=PURPLE, width=2)
        c.text(nx, ny, k, 22, "b", "white" if hl else PURPLE, anchor="c", valign="m")
    c.text(colx[2], gy + 34, "多前置匯流", 18, "b", PURPLE, anchor="c")
    c.text(x0 + 24, y + dag_h - 48, "→ 依賴邊存入 `project_task_dep`（多前置 DAG）", 22, "l", MUTED,
           code_color=PURPLE)
    y += dag_h + 18
    # habits calibration
    hb = 176
    c.card((x0, y, x1, y + hb), fill="white", outline=LINE, r=14, width=2)
    c.rrect((x0, y, x0 + 8, y + hb), 4, fill=PURPLE)
    c.text(x0 + 24, y + 14, "`habits.py` 工期校準", 24, "b", INK, code_color=NAVY)
    c.text(x0 + 24, y + 54, "依歷史實際耗時學得之習慣倍數校準各子任務工期", 22, "l", INK, maxw=x1 - x0 - 44)
    gx0, gx1, gyy = x0 + 92, x1 - 92, y + 124
    c.rrect((gx0, gyy - 8, gx1, gyy + 8), 8, fill=TRACK)
    c.rrect((gx0, gyy - 8, gx1, gyy + 8), 8, fill=None, outline=PURPLE_B, width=1.5)
    for v, lab in ((0.8, "0.8×"), (1.0, "1.0×"), (1.8, "1.8×")):
        xv = gx0 + (v - 0.8) / 1.0 * (gx1 - gx0)
        c.ellipse(xv, gyy, 10, fill=PURPLE if v != 1.0 else "white", outline=PURPLE, width=3)
        c.text(xv, gyy + 16, lab, 19, "e", MUTED, anchor="c")
    c.text(gx0 - 22, gyy, "快", 19, "b", MUTED, anchor="r", valign="m")
    c.text(gx1 + 22, gyy, "慢", 19, "b", MUTED, valign="m")
    y += hb + 18
    # outcome
    oh = bot - 24 - y
    c.card((x0, y, x1, bot - 24), fill=PURPLE_L, outline=PURPLE_B, r=14, width=2)
    c.text(x0 + 24, y + oh / 2, "輸出：帶依賴、工期與精力需求的約束模型 → 交付步驟三 CP-SAT 聯合求解",
           22, "b", PURPLE, valign="m", maxw=x1 - x0 - 44)
    if oh < 70:
        c.warn(f"step2 outcome too small {oh}")

    # ---------- step 3
    x0, x1 = cols[2][0] + 24, cols[2][1] - 24
    y = top + 112
    c.card((x0, y, x1, y + 82), fill=RED_L, outline=RED_B, r=14, width=2)
    c.polygon([(x0 + 44, y + 16), (x0 + 28, y + 46), (x0 + 42, y + 46), (x0 + 34, y + 68),
               (x0 + 56, y + 36), (x0 + 42, y + 36), (x0 + 52, y + 16)], fill=RED)
    c.text(x0 + 76, y + 41, "突發插單：臨時會議擠壓既有排程", 25, "b", RED, valign="m")
    y += 82 + 18
    y = tool_card(x0, x1, y, "solve_schedule_cpsat", "80 ms", BLUE, BLUE_L,
                  ["CP-SAT 聯合求解：零刪除重排 + 精力適配"], BLUE) + 18
    # guard
    gh = 120
    c.card((x0, y, x1, y + gh), fill=GREEN_L, outline=GREEN_B, r=14, width=2)
    c.text(x0 + 24, y + 14, "Guard 零刪除守門員", 24, "b", GREEN)
    gx = x0 + 24
    for t in ("0 刪除", "固定課表不動", "守工時"):
        c.check(gx + 14, y + 82, 13)
        w, _ = c.text(gx + 36, y + 82, t, 23, "b", INK, valign="m")
        gx += w + 72
    y += gh + 18
    # DARC
    dh = 176
    c.card((x0, y, x1, y + dh), fill="white", outline=RED_B, r=14, width=2)
    c.rrect((x0, y, x0 + 8, y + dh), 4, fill=RED)
    c.text(x0 + 24, y + 14, "DARC 連鎖風險診斷", 24, "b", INK)
    c.chip(x1 - 18, y + 12, "自動回報", 20, RED, RED_L, anchor="r", padx=12, pady=4)
    c.text(x0 + 24, y + 58, "`downstream_impacted`：整合測試 → 簡報", 23, "l", INK, code_color=RED)
    c.text(x0 + 24, y + 98, "附處置建議（量化瓶頸：關鍵路徑需求、可用空檔、浮時缺口）", 22, "l", MUTED,
           maxw=x1 - x0 - 44)
    y += dh + 18
    # energy pairing
    eh = 150
    c.card((x0, y, x1, y + eh), fill=AMBER_L, outline=AMBER_B, r=14, width=2)
    c.text(x0 + 24, y + 14, "精力配對：重負擔任務 → 週五晨間高峰 `E(t)=3`", 23, "b", INK,
           code_color=AMBER_D, maxw=x1 - x0 - 44)
    bx = x0 + 40
    for lvl, lab in ((1, "E=1"), (2, "E=2"), (3, "E=3")):
        bh_ = 18 * lvl
        col = AMBER if lvl == 3 else "#FCD9A0"
        c.rrect((bx, y + 126 - bh_, bx + 46, y + 126), 5, fill=col)
        c.text(bx + 23, y + 128, lab, 16, "e", MUTED, anchor="c")
        bx += 62
    c.arrow([(bx + 10, y + 100), (bx + 70, y + 100)], fill=AMBER, width=4, head=14)
    c.chip(bx + 82, y + 82, "週五 晨間高峰時段", 21, "white", AMBER, padx=14, pady=5)
    y += eh + 18
    # sync
    sh_ = bot - 24 - y
    c.card((x0, y, x1, bot - 24), fill=PURPLE_L, outline=PURPLE_B, r=14, width=2)
    c.text(x0 + 24, y + 14, "同步與可撤銷", 24, "b", INK)
    c.chip(x0 + 24, y + 56, "v2 原子快照 #18（行程＋專案可 undo）", 21, PURPLE, "white", border=PURPLE_B,
           padx=12, pady=4)
    c.text(x0 + 24, y + 106, "更新 `~/.timeagent/calendar.ics` → Apple / Google 日曆", 20.5, "l", INK,
           code_color=PURPLE, maxw=x1 - x0 - 44)
    if sh_ < 150:
        c.warn(f"step3 sync too small {sh_}")
    footer(c, "工具名稱均為 TimeAgent 實際 MCP 工具；80 ms 為內部基準 Overall P95 求解延遲（run_04）。")
    return c.save()


def main():
    outs = [fig1(), fig2(), fig3(), fig4()]
    for p in outs:
        with Image.open(p) as im:
            print(f"  {p.name}: {im.size[0]}x{im.size[1]} dpi={im.info.get('dpi')}")


if __name__ == "__main__":
    main()
