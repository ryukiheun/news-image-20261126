#!/usr/bin/env python3
"""news-image-20261126: draw a 1024x1024 newspaper front page summing
up Thursday 26 November 2026, and write it to /output/entry.png.

Standard library only, no network, fully deterministic: the same
bytes come out on every run. Run with:
    mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py

Design: broadsheet masthead, red subhead with the 3 top stories,
region colour bar, UTC timeline, 3 big vector-scene cards, 10 mid
cards, a 24-line ALSO ON list, a world map with numbered pins, a
DATE CHECK box and a source/tag legend. Every story carries a
number, a region colour, a verification tag and a source code.
Text is rendered with a 5x7 bitmap font defined below (uppercase
only; all copy is uppercased before drawing).
"""

import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 243, 232)   # warm newsprint
INK = (20, 20, 20)
RED = (176, 30, 30)
BLUE = (31, 58, 110)
GRAY = (107, 107, 107)
CARD = (255, 255, 255)
RULE = (201, 194, 176)
SKY = (191, 217, 232)
SEA = (46, 107, 138)
LEAF = (62, 122, 62)
DARK = (34, 34, 34)
GOLD = (176, 132, 24)
SAND = (222, 205, 160)

# region colours: Africa, Middle East, Europe, East Asia, South Asia,
# North America, South America, Oceania, World
REGION = {
    "AFRICA": (190, 110, 20),
    "MIDEAST": (0, 120, 110),
    "EUROPE": (40, 80, 160),
    "E ASIA": (180, 40, 40),
    "S ASIA": (40, 130, 60),
    "N AMER": (30, 50, 110),
    "S AMER": (120, 60, 140),
    "OCEANIA": (170, 130, 20),
    "WORLD": (100, 100, 100),
}
REGION_ORDER = ["AFRICA", "MIDEAST", "EUROPE", "E ASIA", "S ASIA",
                "N AMER", "S AMER", "OCEANIA", "WORLD"]
# Short labels for the region bar (full names do not fit with a 10 px gap).
REGION_SHORT = {"AFRICA": "AFR", "MIDEAST": "M EAST", "EUROPE": "EUR",
                "E ASIA": "E ASIA", "S ASIA": "S ASIA", "N AMER": "N AM",
                "S AMER": "S AM", "OCEANIA": "OCE", "WORLD": "WORLD"}

# ---------------------------------------------------------------- 5x7 font
# Each glyph is 35 chars: 7 rows of 5 bits, row-major, "1" = ink.
FONT = {
    "A": "01110100011000111111100011000110001",
    "B": "11110100011000111110100011000111110",
    "C": "01110100011000010000100001000101110",
    "D": "11110100011000110001100011000111110",
    "E": "11111100001000011110100001000011111",
    "F": "11111100001000011110100001000010000",
    "G": "01110100011000010111100011000101111",
    "H": "10001100011000111111100011000110001",
    "I": "01110001000010000100001000010001110",
    "J": "00111000100001000010000101001001100",
    "K": "10001100101010011000101001001010001",
    "L": "10000100001000010000100001000011111",
    "M": "10001110111010110101100011000110001",
    "N": "10001110011010110011100011000110001",
    "O": "01110100011000110001100011000101110",
    "P": "11110100011000111110100001000010000",
    "Q": "01110100011000110001101011001001101",
    "R": "11110100011000111110101001001010001",
    "S": "01111100001000001110000010000111110",
    "T": "11111001000010000100001000010000100",
    "U": "10001100011000110001100011000101110",
    "V": "10001100011000110001100010101000100",
    "W": "10001100011000110101101011101110001",
    "X": "10001100010101000100010101000110001",
    "Y": "10001100010101000100001000010000100",
    "Z": "11111000010001000100010001000011111",
    "0": "01110100011001110101110011000101110",
    "1": "00100011000010000100001000010001110",
    "2": "01110100010000100110010001000011111",
    "3": "11111000100010000010000011000101110",
    "4": "00010001100101010010111110001000010",
    "5": "11111100001111000001000011000101110",
    "6": "00110010001000011110100011000101110",
    "7": "11111000010001000100010001000010000",
    "8": "01110100011000101110100011000101110",
    "9": "01110100011000101111000010001001100",
    ".": "00000000000000000000000000110001100",
    ",": "00000000000000000000011000010001000",
    ":": "00000011000110000000011000110000000",
    ";": "00000011000110000000011000010001000",
    "-": "00000000000000001110000000000000000",
    "'": "00100001000100000000000000000000000",
    "(": "00010001000100001000010000010000010",
    ")": "01000001000001000010000100010001000",
    "/": "00001000100001000100010001000010000",
    "%": "11001110100001000100010000101110011",
    "=": "00000000000111000000011100000000000",
    "+": "00000001000010011111001000010000000",
    "&": "01100100101010001000101011001001101",
    "!": "00100001000010000100001000000000100",
    "?": "01110100010000100110001000000000100",
    "~": "00000000000100110110000000000000000",
    "$": "00100011111010001110001011111000100",
    '"': "01010010100000000000000000000000000",
    "—": "00000000000000011111000000000000000",
    "·": "00000000000000001100011000000000000",
    " ": "00000000000000000000000000000000000",
}

# Normalise copy to the glyphs above before drawing.
NORMALISE = {"’": "'", "‘": "'", "–": "-", "—": "—", "…": "..."}


def norm(text):
    out = []
    for ch in text.upper():
        out.append(NORMALISE.get(ch, ch))
    return "".join(out)


def text_w(text, scale):
    """Pixel width of text at the given scale (6 px advance per glyph)."""
    return len(norm(text)) * 6 * scale - scale


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bg * (w * h))

    def put(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            self.px[base:(base + (x1 - x0) * 3)] = bytes(c) * (x1 - x0)

    def hline(self, x, y, w, c):
        self.rect(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        self.rect(x, y, 1, h, c)

    def line(self, x0, y0, x1, y1, c):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.put(x0, y0, c)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, c, fill=True):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = (xx - cx) * (xx - cx) + (yy - cy) * (yy - cy)
                if fill:
                    if d <= r * r:
                        self.put(xx, yy, c)
                else:
                    if r * r - 2 * r <= d <= r * r:
                        self.put(xx, yy, c)

    def poly(self, pts, c):
        """Scanline fill of a polygon given as [(x, y), ...]."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.rect(int(xs[i]), y, max(1, int(xs[i + 1]) - int(xs[i])), 1, c)

    def text(self, x, y, s, scale, c):
        s = norm(s)
        cx = x
        for ch in s:
            g = FONT.get(ch)
            if g is None:
                raise ValueError("no glyph for %r in %r" % (ch, s))
            for row in range(7):
                bits = g[row * 5:(row + 1) * 5]
                for col in range(5):
                    if bits[col] == "1":
                        self.rect(cx + col * scale, y + row * scale,
                                  scale, scale, c)
            cx += 6 * scale

    def text_c(self, cx, y, s, scale, c):
        """Centred text."""
        self.text(cx - text_w(s, scale) // 2, y, s, scale, c)

    def text_r(self, x, y, s, scale, c):
        """Right-aligned text ending at x."""
        self.text(x - text_w(s, scale), y, s, scale, c)


def wrap(text, width_chars):
    """Greedy word wrap; returns a list of lines, each <= width_chars."""
    words = norm(text).split(" ")
    lines = []
    cur = ""
    for wd in words:
        if cur == "":
            nxt = wd
        else:
            nxt = cur + " " + wd
        if len(nxt) <= width_chars:
            cur = nxt
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- PNG out
def write_png(cv, path):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)  # filter: none
        raw += cv.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

# ---------------------------------------------------------------- stories
# tag: C = CONFIRMED (2+ wires), O = OFFICIAL (court/govt record),
#      R = REPORTED (1 source). src is decoded in the footer legend.
BIG = [
    {
        "n": 1, "region": "AFRICA", "tag": "C", "src": "AFP",
        "place": "BISSAU", "head": "COUP IN GUINEA-BISSAU",
        "deck": "COUP IN BISSAU WED 25 NOV. PRESIDENT HELD, "
                "BORDERS SHUT.",
        "scene": "coup",
    },
    {
        "n": 2, "region": "N AMER", "tag": "C", "src": "REU",
        "place": "WASHINGTON", "head": "TRUMP FIRES NEW TARIFF SALVO",
        "deck": "14 PARTNERS IN TARIFF PLAN WED 25 NOV. CHINA "
                "20% OR 40% IF NO TRUCE.",
        "scene": "tariffs",
    },
    {
        "n": 3, "region": "N AMER", "tag": "C", "src": "AP",
        "place": "NEW YORK", "head": "PARADE POSTPONED, 1ST IN 100 YEARS",
        "deck": "DECIDED WED 25 NOV. PARADE SAT 28 NOV. 550K+ "
                "WITHOUT POWER THU 26 NOV.",
        "scene": "storm",
    },
]

MID = [
    {"n": 4, "region": "AFRICA", "tag": "C", "src": "AP",
     "place": "CAIRO", "head": "CAIRO TANKER FIRE KILLS 31",
     "deck": "TANKER FIRE WED 25 NOV. 31 DEAD, 21 HURT. TOLL "
           "MAY RISE.", "scene": "cairo"},
    {"n": 5, "region": "EUROPE", "tag": "R", "src": "REC",
     "place": "FRANKFURT", "head": "EUROPE RALLIES, ASIA UP",
     "deck": "STOXX +1.8%, DAX +2.1%, NIKKEI +0.86% THU 26 NOV. "
           "US CLOSED.",
     "scene": "markets"},
    {"n": 6, "region": "AFRICA", "tag": "C", "src": "REU",
     "place": "DAMAZIN", "head": "SUDAN DRONES KILL 19",
     "deck": "RSF STRIKES HIT DAMAZIN, ROSEIRES TUE 24 NOV. "
           "19 DEAD.", "scene": "sudan"},
    {"n": 7, "region": "MIDEAST", "tag": "C", "src": "REU",
     "place": "GAZA", "head": "HAMAS SECURITY CHIEF KILLED",
     "deck": "HAMAS SECURITY CHIEF, WIFE, 2 DAUGHTERS DEAD. "
           "WED 25 NOV.", "scene": "gaza"},
    {"n": 8, "region": "AFRICA", "tag": "O", "src": "CTZ",
     "place": "CAPE TOWN", "head": "RAMAPHOSA WINS CASE",
     "deck": "COURT VOIDS 2022 REPORT WED 25 NOV. NOT AN "
           "ACQUITTAL.", "scene": "court"},
    {"n": 9, "region": "S ASIA", "tag": "R", "src": "AFP",
     "place": "DHAKA", "head": "BANGLADESH WAGE +36%",
     "deck": "WAGE TO 17,000 TAKA WED 25 NOV. WORKERS WANTED "
           "30,000.", "scene": "factory"},
    {"n": 10, "region": "E ASIA", "tag": "C", "src": "REU",
     "place": "SEOUL", "head": "BOK HIKES +25BP TO 3.25%",
     "deck": "RATE TO 3.25%, 5-2 VOTE THU 26 NOV. 2026 GROWTH 3.9%.",
     "scene": "bok"},
    {"n": 11, "region": "OCEANIA", "tag": "R", "src": "AFP",
     "place": "CANBERRA", "head": "CANBERRA SIGNS SOLOMONS PACT",
     "deck": "SECURITY TREATY SIGNED WED 25 NOV. SEEN AS CHECK "
           "ON CHINA.", "scene": "pact"},
    {"n": 12, "region": "EUROPE", "tag": "R", "src": "AP",
     "place": "EL HIERRO", "head": "RECORD DAY IN THE CANARIES",
     "deck": "NEARLY 2,000 MIGRANTS LAND TUE 24 NOV. MOST IN A "
           "SINGLE DAY.", "scene": "canary"},
    {"n": 13, "region": "N AMER", "tag": "C", "src": "AP",
     "place": "WASHINGTON", "head": "VANCE DEFENDS HUANG",
     "deck": "NVIDIA CEO HUANG: NO PARDON, NO CHARGE. WED 25 NOV.",
     "scene": "chip"},
]

# ALSO ON: (text, region) — numbers 14..37 continue from MID.
ALSO = [
    ("CHINA, CAMBODIA STAGE JOINT DRILLS, 25 NOV (AFP R)", "E ASIA"),
    ("COLOMBIA FREES ~30 HOSTAGES, 24 NOV (AFP R)", "S AMER"),
    ("HOUTHIS VOW PAYBACK AFTER SANAA STRIKE, 24 NOV (AFP R)", "MIDEAST"),
    ("KUALA LUMPUR SUES GOOGLE OVER BAD CONTENT, $146M (MT R)", "E ASIA"),
    ("THOMAS MARKLE SR. INDICTED ON CHILD PORN CHARGES (AFP R)", "N AMER"),
    ("MEN WHO BROKE INTO PRINCE WILLIAM'S HOME CHARGED (AP R)", "EUROPE"),
    ("CHINA PROBES POLITBURO MEMBER CHEN JINING, 25 NOV (AP R)", "E ASIA"),
    ("PIA FLIES OWN 777S TO UK FROM 26 NOV (REU R)", "S ASIA"),
    ("BABCOCK WINS GBP8.7BN SUB DEAL, 26 NOV (REU C)", "EUROPE"),
    ("S&P PUTS NVIDIA RATING ON DOWNGRADE WATCH, 25 NOV (REU R)", "N AMER"),
    ("SEN. BOOKER DEMANDS NVIDIA ANSWERS, 25 NOV (REU R)", "N AMER"),
    ("IRGC: TANKERS HIT BY MINES OFF HORMUZ, 26 NOV (REU R)", "MIDEAST"),
    ("UNICREDIT GETS FINAL NOD FOR COMMERZBANK, 26 NOV (REU C)", "EUROPE"),
    ("WORLD HIV FIGHT UNDER PRESSURE - UN, 25 NOV (AFP R)", "WORLD"),
    ("SOORYAVANSHI, 15, HITS 204 OFF 53 BALLS, 24 NOV (MYK C)", "S ASIA"),
    ("GUKESH DRAWS GAME 1 VS SINDAROV, 24 NOV (MYK C)", "EUROPE"),
    ("PLZEN STUN BENFICA 4-0, 26 NOV (SPR R)", "EUROPE"),
    ("SENEGAL AFCON TITLE RESTORED BY CAS, 25 NOV (MYK R)", "AFRICA"),
    ("UK NET MIGRATION 77,000, LOWEST EX-COVID SINCE 1997, 26 NOV (REU C)", "EUROPE"),
    ("IPL 2027 AUCTION: 1,220 PLAYERS IN (NDTV R)", "S ASIA"),
    ("FLIPKART CEO TO STEP DOWN IN DEC (NDTV R)", "S ASIA"),
    ("HOUTHI DRONE HITS RIYADH TOWER, 11 HURT, 25 NOV (REU R)", "MIDEAST"),
    ("OCT PCE INFLATION 3.8%, Q3 GDP 4.3%, 25 NOV (REC R)", "N AMER"),
    ("TSA TO SCREEN 17.6M FLYERS THIS WEEK, 25 NOV (REU R)", "N AMER"),
]

TIMELINE = [
    ("25 NOV 13:00", "BISSAU GUNFIRE"),
    ("25 NOV 15:13", "RAMAPHOSA WINS"),
    ("25 NOV 21:09", "COUP: TOTAL CONTROL"),
    ("25 NOV 23:14", "CAIRO TOLL 31"),
    ("26 NOV", "THANKSGIVING STORM HITS EAST COAST"),
    ("26 NOV", "PIA FLIES OWN 777S TO UK"),
    ("26 NOV", "EUROPE CLOSES +1.8%, DAX +2.1%"),
    ("26 NOV", "PLZEN STUN BENFICA 4-0"),
]

DATE_LEFT_OUT = ["COP31 COLLAPSE 22 NOV",
                   "HUANG RETURN 23 NOV - ONLY WED FOLLOW-UP",
                   "HUAWEI VERDICT 24 NOV", "ZSCALER DEAL 23 NOV",
                   "CODE RED 24 NOV", "GIULIANI MEDAL 24 NOV",
                   "GUKESH GAME 2 25 NOV, UNVERIFIED"]
DATE_NOT_YET = ["EUROPA 21:00 CET FINALS",
                "NFL NO FINAL SCORE",
                "BISSAU LEADER 27 NOV",
                "INDIA-NZ TEST 27 NOV"]

SRC_LEGEND_1 = ("AFP=FRANCE-PRESSE  AP=ASSOC. PRESS  REU=REUTERS  "
                "MT=MANILA TIMES  NDTV=NDTV")
SRC_LEGEND_2 = ("CTZ=THE CITIZEN  REC=TWO MARKET RECAPS  MYK=MYKHEL  "
                "SPR=SPORTRADAR")
TAG_LEGEND = ("C=CONFIRMED (2+ WIRES)  O=OFFICIAL (COURT/GOVT RECORD)  "
              "R=REPORTED (1 SOURCE)  -  LEAD SOURCE: CENSUS STUDIO, "
              "YOUTUBE")


# ---------------------------------------------------------------- scenes
def scene_coup(cv, x, y, w, h):
    cv.rect(x, y, w, h, (58, 68, 92))
    cv.rect(x, y + h - 22, w, 22, (70, 60, 44))
    cv.rect(x + w // 2 - 52, y + 34, 104, h - 56, (214, 200, 160))
    cv.poly([(x + w // 2 - 62, y + 34), (x + w // 2 + 62, y + 34),
             (x + w // 2, y + 12)], (150, 40, 40))
    for i in range(3):
        cx = x + w // 2 - 36 + i * 36
        cv.rect(cx, y + 44, 8, h - 66, (120, 105, 70))
    cv.rect(x + w // 2 - 60, y + h - 30, 120, 8, (120, 105, 70))
    # barrier + two soldiers in front of the palace
    cv.rect(x + 24, y + h - 16, w - 48, 6, (240, 240, 230))
    for bx in (x + 40, x + w // 2 - 4, x + w - 64):
        cv.rect(bx, y + h - 16, 8, 6, (200, 30, 30))
    for sx in (x + 34, x + w - 46):
        cv.rect(sx, y + h - 40, 10, 24, INK)
        cv.circle(sx + 5, y + h - 44, 5, (220, 180, 140))
    cv.vline(x + w - 34, y + 8, 36, INK)
    # Guinea-Bissau flag: red vertical band at the hoist with a
    # black star, yellow over green on the fly (not a horizontal
    # tricolour — round-2 fix)
    cv.rect(x + w - 34, y + 8, 10, 36, (200, 30, 30))
    cv.rect(x + w - 24, y + 8, 20, 18, (240, 200, 0))
    cv.rect(x + w - 24, y + 26, 20, 18, (0, 120, 60))
    cv.circle(x + w - 29, y + 26, 3, INK)
    for sx, sy in ((x + 18, y + 16), (x + 44, y + 26)):
        cv.poly([(sx, sy - 8), (sx + 2, sy - 2), (sx + 8, sy),
                 (sx + 2, sy + 2), (sx, sy + 8), (sx - 2, sy + 2),
                 (sx - 8, sy), (sx - 2, sy - 2)], (240, 200, 0))


def scene_tariffs(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY)
    cv.rect(x, y + h - 26, w, 26, SEA)
    cv.poly([(x + 20, y + h - 26), (x + w - 20, y + h - 26),
             (x + w - 44, y + h - 8), (x + 44, y + h - 8)], (90, 40, 40))
    cols = [(200, 40, 40), (40, 90, 160), (220, 160, 20), (40, 130, 60)]
    for r in range(2):
        for i in range(5):
            cv.rect(x + 52 + i * 42, y + h - 44 - r * 20, 38, 18,
                    cols[(i + r) % 4])
            cv.rect(x + 52 + i * 42, y + h - 44 - r * 20, 38, 18, INK)
            cv.rect(x + 54 + i * 42, y + h - 42 - r * 20, 34, 14,
                    cols[(i + r) % 4])
    cv.line(x + w - 60, y + 6, x + w - 60, y + h - 30, INK)
    cv.line(x + w - 60, y + 6, x + w - 22, y + 18, INK)
    cv.line(x + w - 44, y + 12, x + w - 44, y + 30, INK)
    cv.rect(x + w - 48, y + 30, 8, 8, GOLD)
    # tariff ticket in the sky area (the old lightning bolt pierced
    # a container and read as storm lightning — round-2 fix)
    cv.rect(x + 34, y + 8, 36, 20, GOLD)
    cv.text(x + 42, y + 11, "%", 2, RED)


def scene_storm(cv, x, y, w, h):
    cv.rect(x, y, w, h, (70, 80, 100))
    for cx, cy, r in ((x + 60, y + 26, 22), (x + 92, y + 26, 18),
                      (x + 126, y + 28, 20), (x + 220, y + 26, 22),
                      (x + 252, y + 30, 18)):
        cv.circle(cx, cy, r, (160, 160, 175))
    cv.poly([(x + 150, y + 40), (x + 138, y + 62), (x + 152, y + 62),
             (x + 140, y + 86), (x + 164, y + 58), (x + 150, y + 58)],
            (240, 200, 0))
    for i in range(9):
        rx = x + 24 + i * 32
        cv.line(rx, y + 52, rx - 8, y + 74, (191, 217, 232))
        cv.line(rx, y + 76, rx - 8, y + 94, (191, 217, 232))
    # parade postponed: gold banner + balloon grounded on the ground line
    cv.rect(x, y, w, 14, GOLD)
    cv.text_c(x + w // 2, y + 3, "PARADE TO SAT 08:30 ET", 1, RED)
    cv.rect(x + w - 96, y + h - 4, 88, 2, INK)
    cv.circle(x + w - 52, y + h - 24, 16, (200, 40, 40))
    cv.rect(x + w - 58, y + h - 12, 12, 8, (120, 90, 40))
    cv.line(x + w - 66, y + h - 24, x + w - 58, y + h - 12, INK)
    cv.line(x + w - 38, y + h - 24, x + w - 46, y + h - 12, INK)


def scene_cairo(cv, x, y, w, h):
    cv.rect(x, y, w, h, (232, 190, 130))
    cv.rect(x, y + h - 12, w, 12, (90, 80, 70))
    cv.rect(x + 16, y + h - 26, 96, 14, (200, 200, 200))
    cv.circle(x + 64, y + h - 26, 12, (200, 200, 200))
    cv.rect(x + 112, y + h - 26, 26, 14, (40, 90, 160))
    cv.circle(x + 30, y + h - 12, 5, INK)
    cv.circle(x + 96, y + h - 12, 5, INK)
    cv.circle(x + 126, y + h - 12, 5, INK)
    # smoke first, flames in front (smoke used to paint over the
    # fire — round-2 fix)
    for cx, cy, r in ((x + 148, y + 16, 9), (x + 166, y + 12, 10),
                      (x + 180, y + 16, 8)):
        cv.circle(cx, cy, r, (80, 80, 80))
    cv.poly([(x + 148, y + h - 14), (x + 158, y + h - 36),
             (x + 168, y + h - 14)], (230, 120, 20))
    cv.poly([(x + 162, y + h - 14), (x + 172, y + h - 40),
             (x + 182, y + h - 14)], (240, 200, 0))


def scene_markets(cv, x, y, w, h):
    cv.rect(x, y, w, h, CARD)
    cv.rect(x, y, w, h, INK)
    cv.rect(x + 1, y + 1, w - 2, h - 2, CARD)
    cv.line(x + 12, y + 8, x + 12, y + h - 10, INK)
    cv.line(x + 12, y + h - 10, x + w - 8, y + h - 10, INK)
    pts = [(x + 30, y + h - 14), (x + 48, y + h - 16), (x + 80, y + 26),
           (x + 112, y + 20), (x + 144, y + 12), (x + 176, y + 10)]
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], LEAF)
        cv.line(a[0], a[1] + 1, b[0], b[1] + 1, LEAF)
    for px, py in pts:
        cv.circle(px, py, 2, LEAF)
    cv.poly([(x + w - 26, y + 18), (x + w - 10, y + 18),
             (x + w - 18, y + 6)], LEAF)


def scene_sudan(cv, x, y, w, h):
    cv.rect(x, y, w, h, (120, 160, 200))
    cv.rect(x, y + h - 12, w, 12, (70, 55, 35))
    cv.rect(x + 14, y + h - 24, 22, 12, (200, 180, 140))
    cv.rect(x + 44, y + h - 28, 18, 16, (180, 160, 120))
    cx, cy = x + w // 2 + 30, y + 16
    cv.rect(cx - 20, cy - 5, 40, 10, INK)
    for dx, dy in ((-30, -9), (30, -9), (-30, 9), (30, 9)):
        cv.line(cx, cy, cx + dx, cy + dy, INK)
        cv.circle(cx + dx, cy + dy, 6, INK, fill=False)
        cv.hline(cx + dx - 9, cy + dy, 19, INK)
    cv.circle(cx, cy, 3, RED)


def scene_gaza(cv, x, y, w, h):
    cv.rect(x, y, w, h, (200, 200, 190))
    cv.rect(x + 12, y + 12, 34, h - 24, (120, 120, 115))
    cv.rect(x + 52, y + 20, 30, h - 32, (140, 140, 135))
    cv.rect(x + 88, y + 8, 34, h - 20, (110, 110, 105))
    for bx in (12, 52, 88):
        for wy in range(16, h - 16, 10):
            cv.rect(x + bx + 6, y + wy, 8, 5, (60, 60, 60))
    cx, cy = x + w - 42, y + 14
    cv.poly([(cx, cy - 10), (cx + 3, cy - 3), (cx + 10, cy),
             (cx + 3, cy + 3), (cx, cy + 10), (cx - 3, cy + 3),
             (cx - 10, cy), (cx - 3, cy - 3)], (240, 180, 0))
    for sx, sy, r in ((x + w - 60, y + 26, 6), (x + w - 28, y + 30, 5)):
        cv.circle(sx, sy, r, (90, 90, 90))


def scene_court(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY)
    cv.poly([(x + w // 2 - 60, y + 12), (x + w // 2 + 60, y + 12),
             (x + w // 2, y + 2)], (200, 190, 160))
    cv.rect(x + w // 2 - 60, y + 12, 120, 4, (120, 105, 70))
    for i in range(4):
        cx = x + w // 2 - 48 + i * 32
        cv.rect(cx, y + 16, 8, h - 28, (240, 235, 220))
    cv.rect(x + w // 2 - 62, y + h - 12, 124, 4, (120, 105, 70))
    cv.rect(x + w // 2 - 66, y + h - 8, 132, 4, (100, 88, 60))


def scene_factory(cv, x, y, w, h):
    cv.rect(x, y, w, h, (210, 210, 200))
    cv.rect(x + 108, y + 16, 8, 16, (120, 60, 60))
    cv.circle(x + 112, y + 12, 5, (120, 120, 120))
    cv.circle(x + 112, y + 6, 4, (120, 120, 120))
    cv.poly([(x + 24, y + 20), (x + 44, y + 8), (x + 64, y + 20),
             (x + 84, y + 8), (x + 104, y + 20), (x + 104, y + h - 8),
             (x + 24, y + h - 8)], (150, 80, 60))
    for wx in (34, 60, 86):
        cv.rect(x + wx, y + 24, 10, 8, (240, 230, 180))
    # 3 stacked gold coins = the wage cue
    for cx, cy in ((x + 140, y + 13), (x + 128, y + 25), (x + 152, y + 25)):
        cv.circle(cx, cy, 8, GOLD)
        cv.circle(cx, cy, 8, INK, fill=False)
        cv.circle(cx, cy, 4, INK, fill=False)


def scene_bok(cv, x, y, w, h):
    # Bank of Korea hike: bank pediment + columns, rising arrow, "%"
    cv.rect(x, y, w, h, (210, 220, 235))
    cv.poly([(x + 12, y + 14), (x + 76, y + 14), (x + 44, y + 4)],
            (150, 40, 40))
    cv.rect(x + 12, y + 14, 64, 3, (120, 105, 70))
    for cx in (x + 18, x + 34, x + 50, x + 64):
        cv.rect(cx, y + 17, 6, 14, (240, 235, 220))
    cv.rect(x + 12, y + 31, 64, 4, (120, 105, 70))
    cv.line(x + 96, y + 30, x + 158, y + 10, LEAF)
    cv.line(x + 96, y + 31, x + 158, y + 11, LEAF)
    cv.poly([(x + 158, y + 10), (x + 150, y + 18), (x + 147, y + 8)],
            LEAF)
    cv.text(x + 166, y + 6, "%", 2, RED)


def scene_pyongyang(cv, x, y, w, h):
    cv.rect(x, y, w, h, (210, 220, 235))
    cv.vline(x + 30, y + 6, h - 14, INK)
    for i, c in enumerate(((30, 90, 180), (255, 255, 255),
                           (200, 30, 30), (255, 255, 255),
                           (30, 90, 180))):
        cv.rect(x + 32, y + 6 + i * 4, 46, 4, c)
    cv.circle(x + 55, y + 16, 3, (200, 30, 30))
    cv.rect(x + 110, y + 10, 60, h - 22, (150, 40, 40))
    for i in range(4):
        cv.vline(x + 120 + i * 14, y + 14, h - 30, (240, 220, 180))
    cv.rect(x + 106, y + 8, 68, 4, (120, 30, 30))


def scene_pact(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY)
    cv.circle(x + w - 26, y + 14, 10, (240, 200, 0))
    cv.rect(x, y + h - 18, w, 18, SEA)
    cv.poly([(x + 14, y + h - 18), (x + 60, y + h - 18),
             (x + 52, y + h - 34), (x + 26, y + h - 34)], (60, 140, 70))
    cv.poly([(x + 120, y + h - 18), (x + 176, y + h - 18),
             (x + 164, y + h - 30), (x + 134, y + h - 30)], (60, 140, 70))
    cv.rect(x + 34, y + h - 40, 4, 10, (120, 90, 50))
    cv.rect(x + 140, y + h - 40, 4, 10, (120, 90, 50))
    for wy in (y + h - 12, y + h - 6):
        for wx in range(x + 8, x + w - 8, 24):
            cv.line(wx, wy, wx + 12, wy, (255, 255, 255))


def scene_canary(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY)
    cv.rect(x, y + h - 16, w, 16, SEA)
    cv.poly([(x + 30, y + h - 16), (x + 150, y + h - 16),
             (x + 138, y + h - 4), (x + 44, y + h - 4)], (120, 60, 30))
    cv.line(x + 90, y + 6, x + 90, y + h - 16, INK)
    cv.poly([(x + 92, y + 8), (x + 92, y + h - 20),
             (x + 128, y + h - 20)], (240, 240, 230))
    for i in range(7):
        cv.circle(x + 44 + i * 14, y + h - 22, 3, INK)
    for wy in (y + h - 10, y + h - 4):
        for wx in range(x + 6, x + w - 6, 20):
            cv.line(wx, wy, wx + 10, wy, (255, 255, 255))


def scene_chip(cv, x, y, w, h):
    cv.rect(x, y, w, h, (30, 50, 110))
    cx = x + w // 2
    cv.rect(cx - 55, y + 5, 110, 26, (20, 20, 20))
    cv.rect(cx - 48, y + 10, 96, 16, (40, 130, 60))
    for i in range(12):
        px = cx - 52 + i * 9
        cv.vline(px, y + 2, 3, GOLD)
        cv.vline(px, y + 31, 3, GOLD)


SCENES = {
    "coup": scene_coup, "tariffs": scene_tariffs, "storm": scene_storm,
    "cairo": scene_cairo, "markets": scene_markets, "sudan": scene_sudan,
    "gaza": scene_gaza, "court": scene_court, "factory": scene_factory,
    "pyongyang": scene_pyongyang, "bok": scene_bok, "pact": scene_pact,
    "canary": scene_canary, "chip": scene_chip,
}

# ---------------------------------------------------------------- layout
MX = 12                 # left margin; content is 1000 px wide
CW = 1000

# Map pins: (story n, lon, lat, label or None, label dx, label dy)
PINS = [
    (1, -15.5, 11.9, "BISSAU", 10, -10),
    (2, -77.0, 38.9, "WASHINGTON", -70, -10),
    (4, 29.0, 32.0, "CAIRO", -46, 0),
    (7, 37.5, 34.0, "GAZA", 10, -10),
    (8, 18.4, -33.9, "CAPE TOWN", -64, 0),
    (9, 90.4, 23.8, "DHAKA", 10, -10),
    (10, 127.0, 37.5, "SEOUL", 10, -10),
    (11, 149.1, -35.3, "CANBERRA", -58, 0),
    (12, -18.5, 30.5, "EL HIERRO", -66, -12),
    (15, -75.5, 10.4, "CARTAGENA", 10, -10),
    (17, 101.7, 3.1, "KUALA LUMPUR", 10, 8),
    (30, 13.4, 49.75, "PLZEN", 10, -10),
    (28, 53.5, 22.0, "DOHA", 10, 8),
    (35, 46.7, 24.6, "RIYADH", 10, -16),
]

CONTINENTS = [
    [(-168, 66), (-150, 70), (-130, 71), (-110, 73), (-95, 80), (-85, 76),
     (-75, 72), (-65, 60), (-55, 47), (-60, 45), (-70, 42), (-75, 35),
     (-80, 32), (-85, 30), (-97, 26), (-105, 20), (-97, 16), (-92, 14),
     (-86, 12), (-83, 9), (-90, 14), (-95, 17), (-105, 20), (-112, 28),
     (-120, 34), (-125, 42), (-125, 49), (-135, 58), (-150, 60),
     (-165, 60), (-168, 66)],
    [(-79, 9), (-72, 11), (-62, 10), (-52, 5), (-50, 0), (-44, -3),
     (-35, -8), (-38, -15), (-40, -22), (-48, -27), (-55, -33),
     (-62, -40), (-68, -50), (-70, -54), (-73, -44), (-73, -32),
     (-72, -20), (-77, -12), (-80, -4), (-81, 2), (-79, 9)],
    [(-17, 15), (-16, 21), (-10, 31), (-5, 35), (0, 36), (10, 37),
     (15, 32), (20, 32), (25, 31), (30, 31), (33, 28), (36, 22),
     (39, 18), (43, 12), (48, 11), (51, 10), (48, 2), (41, -4),
     (40, -12), (36, -18), (33, -26), (28, -33), (20, -35), (16, -29),
     (12, -18), (12, -8), (9, 4), (4, 6), (-8, 5), (-13, 8), (-17, 15)],
    [(-10, 36), (-9, 38), (-9, 43), (-4, 44), (-2, 47), (-1, 49),
     (2, 51), (4, 53), (8, 57), (10, 59), (13, 56), (18, 56), (21, 55),
     (24, 58), (28, 60), (30, 65), (35, 68), (40, 68), (44, 64),
     (44, 58), (40, 52), (38, 47), (35, 44), (30, 46), (28, 44),
     (23, 40), (22, 37), (19, 42), (15, 44), (12, 44), (8, 44),
     (6, 43), (3, 42), (0, 38), (-2, 37), (-6, 36), (-10, 36)],
    [(40, 68), (50, 69), (60, 69), (70, 72), (80, 73), (90, 75),
     (100, 76), (110, 74), (120, 73), (130, 72), (140, 72), (150, 70),
     (160, 69), (170, 67), (178, 65), (175, 62), (170, 60), (162, 56),
     (158, 52), (150, 59), (142, 50), (140, 40), (135, 35), (130, 33),
     (127, 35), (122, 31), (120, 28), (115, 23), (110, 20), (108, 12),
     (105, 9), (103, 7), (100, 8), (98, 10), (97, 16), (94, 17),
     (92, 21), (89, 22), (86, 20), (82, 16), (80, 13), (77, 8),
     (75, 10), (73, 16), (72, 20), (70, 21), (67, 25), (63, 25),
     (60, 25), (57, 26), (55, 26), (53, 27), (50, 29), (48, 30),
     (45, 29), (43, 25), (42, 20), (40, 15), (39, 21), (38, 28),
     (36, 36), (36, 42), (40, 46), (44, 48), (44, 52), (48, 55),
     (48, 60), (44, 64), (40, 68)],
    [(114, -22), (114, -30), (115, -34), (118, -35), (124, -33),
     (129, -32), (132, -32), (136, -35), (140, -38), (145, -38),
     (150, -37), (153, -32), (153, -27), (150, -22), (146, -19),
     (142, -15), (142, -11), (137, -12), (135, -12), (132, -12),
     (130, -13), (126, -14), (122, -17), (118, -20), (114, -22)],
    [(-5, 50), (-3, 53), (-5, 56), (-2, 58), (0, 53), (-1, 51), (-5, 50)],
    [(130, 31), (132, 33), (135, 34), (138, 35), (140, 37), (141, 39),
     (142, 42), (143, 44), (141, 45), (139, 41), (137, 38), (134, 35),
     (131, 33), (130, 31)],
    [(167, -45), (170, -42), (174, -40), (177, -38), (175, -40),
     (172, -43), (167, -45)],
]

MAP_Y0 = 818
MAP_Y1 = 928
FOOTER_Y = 1012  # y of the last footer legend line (7 px tall)


def map_x(lon):
    return MX + int((lon + 170) / 360 * CW)


def map_y(lat):
    return MAP_Y0 + int((75 - lat) / 130 * (MAP_Y1 - MAP_Y0))


def region_counts():
    counts = {r: 0 for r in REGION_ORDER}
    for s in BIG + MID:
        counts[s["region"]] += 1
    for _, r in ALSO:
        counts[r] += 1
    return counts


def check_scenes():
    """Every scene must paint only inside its own rect (round-2
    structural M1: the pact trunk spilled 4 px above its card)."""
    for name, fn in SCENES.items():
        h = 100 if name in ("coup", "tariffs", "storm") else 40
        w = 322 if h == 100 else 190
        cv = Canvas(w + 4, h + 4, (1, 2, 3))
        fn(cv, 2, 2, w, h)
        for yy in range(h + 4):
            for xx in range(w + 4):
                if xx < 2 or xx >= w + 2 or yy < 2 or yy >= h + 2:
                    i = (yy * cv.w + xx) * 3
                    assert cv.px[i:i + 3] == bytes((1, 2, 3)), \
                        "scene %s spills at (%d,%d)" % (name, xx - 2, yy - 2)


def check_layout():
    check_scenes()
    total = len(BIG) + len(MID) + len(ALSO)
    assert total == 37, "story total %d != 37" % total
    counts = region_counts()
    assert sum(1 for v in counts.values() if v > 0) == 9, counts
    assert sum(counts.values()) == 37, counts
    assert text_w("THURSDAY 26 NOVEMBER 2026", 5) <= CW, "title too wide"
    sub = "COUP IN GUINEA-BISSAU - TRUMP TARIFF SALVO - THANKSGIVING STORM"
    assert text_w(sub, 2) <= CW, "subhead too wide"
    assert (text_w("THE WORLD IN ONE DAY", 2)
            + text_w("37 STORIES - 9 REGIONS", 2) <= CW), "masthead overlap"
    bar = 0
    for i, r in enumerate(REGION_ORDER):
        bar += 8 + 4 + text_w("%s %d" % (REGION_SHORT[r], counts[r]), 2)
        if i < len(REGION_ORDER) - 1:
            bar += 25
    assert bar <= CW, "region bar %d wide" % bar
    for s in BIG:
        hl = wrap(s["head"], 17)
        assert len(hl) <= 2, "big head %d: %r" % (s["n"], hl)
        for ln in hl:
            assert text_w(ln, 3) <= 308, "big head wide: %r" % ln
        dl = wrap(s["deck"], 25)
        assert len(dl) <= 3, "big deck %d: %r" % (s["n"], dl)
        for ln in dl:
            assert text_w(ln, 2) <= 308, "big deck wide: %r" % ln
        assert text_w("%d - %s - %s %s" % (s["n"], s["place"], s["src"],
                         s["tag"]), 1) <= 308, "big kicker %d" % s["n"]
        assert 170 + (len(dl) - 1) * 16 + 14 < 227, "big deck %d" % s["n"]
    for s in MID:
        hl = wrap(s["head"], 15)
        assert len(hl) <= 2, "mid head %d: %r" % (s["n"], hl)
        for ln in hl:
            assert text_w(ln, 2) <= 180, "mid head wide: %r" % ln
        dl = wrap(s["deck"], 30)
        assert len(dl) <= 2, "mid deck %d: %r" % (s["n"], dl)
        for ln in dl:
            assert text_w(ln, 1) <= 180, "mid deck wide: %r" % ln
        assert text_w("%d - %s - %s %s" % (s["n"], s["place"], s["src"],
                         s["tag"]), 1) <= 180, "mid kicker %d" % s["n"]
        assert 90 + (len(dl) - 1) * 9 + 7 < 108, "mid deck %d" % s["n"]
    for i, (t, _) in enumerate(ALSO):
        line = "%d. %s" % (14 + i, t)
        assert len(line) <= 81, "also %d too long: %r" % (14 + i, line)
        assert text_w(line, 1) <= 488, "also %d too wide" % (14 + i)
    for (t, label) in TIMELINE:
        assert text_w(t, 1) + 6 + text_w(label, 1) <= 250, "timeline %r" % label
    left, right = date_check_lines()
    assert len(wrap(left, 100)) <= 2, wrap(left, 100)
    assert len(wrap(right, 100)) <= 1, wrap(right, 100)
    assert 948 + (len(wrap(left, 100)) - 1) * 9 + 7 < 978, "date left"
    assert 978 + (len(wrap(right, 100)) - 1) * 9 + 7 <= 988, "date right"
    assert FOOTER_Y + 7 <= H, "footer runs off page"
    # pins: centres at least 17 px apart, labels clear of every disc
    pins_xy = [(map_x(lon), map_y(lat)) for _, lon, lat, _, _, _ in PINS]
    for i in range(len(pins_xy)):
        for j in range(i + 1, len(pins_xy)):
            dx = pins_xy[i][0] - pins_xy[j][0]
            dy = pins_xy[i][1] - pins_xy[j][1]
            assert dx * dx + dy * dy >= 17 * 17, \
                "pins %d/%d too close" % (PINS[i][0], PINS[j][0])
    for n, lon, lat, label, dx, dy in PINS:
        if not label:
            continue
        px, py = map_x(lon), map_y(lat)
        lx, ly = px + dx, py + dy
        lw, lh = text_w(label, 1), 7
        for m, mlon, mlat, _, _, _ in PINS:
            mx, my = map_x(mlon), map_y(mlat)
            overlap = not (lx + lw <= mx - 8 or mx + 8 <= lx
                           or ly + lh <= my - 8 or my + 8 <= ly)
            assert not overlap, "label %s hits pin %d" % (label, m)
    # font coverage: every drawn character must have a glyph
    strings = [
        "THE WORLD IN ONE DAY", "37 STORIES - 9 REGIONS",
        "THURSDAY 26 NOVEMBER 2026", sub,
        "UTC: WHEN STORIES BROKE", "ALSO ON",
        "NUMBERS 14-37 - SOURCE + TAG AT EACH LINE'S END",
        "WHERE IT HAPPENED - NUMBERS ARE STORY NUMBERS",
        "DATE CHECK - LEFT OUT AS OLDER NEWS / NOT YET",
        SRC_LEGEND_1, SRC_LEGEND_2, TAG_LEGEND, left, right,
    ]
    for r in REGION_ORDER:
        strings.append("%s %d" % (REGION_SHORT[r], counts[r]))
    for t, label in TIMELINE:
        strings += [t, label]
    for s in BIG + MID:
        strings += [s["head"], s["deck"],
                    "%d - %s - %s %s" % (s["n"], s["place"], s["src"],
                                        s["tag"])]
    for i, (t, _) in enumerate(ALSO):
        strings.append("%d. %s" % (14 + i, t))
    for _, _, _, label, _, _ in PINS:
        if label:
            strings.append(label)
    for s in strings:
        for ch in norm(s):
            assert ch in FONT, "no glyph for %r in %r" % (ch, s)
    for n, lon, lat, label, dx, dy in PINS:
        px, py = map_x(lon), map_y(lat)
        assert MX <= px <= MX + CW and MAP_Y0 <= py <= MAP_Y1, "pin %d off map" % n
        if label:
            lx, ly = px + dx, py + dy
            assert MX <= lx and lx + text_w(label, 1) <= MX + CW, "label %s" % label
            assert MAP_Y0 <= ly and ly + 7 <= MAP_Y1, "label %s" % label
    for ln in (SRC_LEGEND_1, SRC_LEGEND_2, TAG_LEGEND):
        assert text_w(ln, 1) <= CW, "legend too wide: %r" % ln[:20]


def badge(cv, x, y, r, n, fill):
    cv.circle(x, y, r + 1, CARD)
    cv.circle(x, y, r, fill)
    cv.text_c(x, y - 4 if r > 8 else y - 3, str(n), 2 if r > 8 else 1, CARD)


def draw_big(cv, s, x, y):
    w = 324
    cv.rect(x, y, w, 232, RULE)
    cv.rect(x + 1, y + 1, w - 2, 230, CARD)
    SCENES[s["scene"]](cv, x + 1, y + 1, w - 2, 100)
    badge(cv, x + 16, y + 16, 11, s["n"], RED)
    cv.text(x + 8, y + 106, "%d - %s - %s %s" % (s["n"], s["place"],
            s["src"], s["tag"]), 1, INK)
    hl = wrap(s["head"], 17)
    for i, ln in enumerate(hl):
        cv.text(x + 8, y + 118 + i * 24, ln, 3, INK)
    dl = wrap(s["deck"], 25)
    for i, ln in enumerate(dl):
        cv.text(x + 8, y + 170 + i * 16, ln, 2, DARK)
    cv.rect(x + 1, y + 227, w - 2, 4, REGION[s["region"]])


def draw_mid(cv, s, x, y):
    w = 192
    cv.rect(x, y, w, 112, RULE)
    cv.rect(x + 1, y + 1, w - 2, 110, CARD)
    SCENES[s["scene"]](cv, x + 1, y + 1, w - 2, 40)
    badge(cv, x + 12, y + 12, 8, s["n"], REGION[s["region"]])
    cv.text(x + 6, y + 44, "%d - %s - %s %s" % (s["n"], s["place"],
            s["src"], s["tag"]), 1, INK)
    hl = wrap(s["head"], 15)
    for i, ln in enumerate(hl):
        cv.text(x + 6, y + 56 + i * 16, ln, 2, INK)
    dl = wrap(s["deck"], 30)
    for i, ln in enumerate(dl):
        cv.text(x + 6, y + 90 + i * 9, ln, 1, DARK)
    cv.rect(x + 1, y + 108, w - 2, 3, REGION[s["region"]])


def date_check_lines():
    left = "LEFT OUT: " + ", ".join(DATE_LEFT_OUT)
    right = "NOT YET: " + ", ".join(DATE_NOT_YET)
    return left, right


def draw():
    check_layout()
    cv = Canvas(W, H, PAPER)
    counts = region_counts()

    # Masthead
    cv.text(MX, 16, "THE WORLD IN ONE DAY", 2, RED)
    cv.text_r(MX + CW, 16, "37 STORIES - 9 REGIONS", 2, INK)
    cv.text(MX, 36, "THURSDAY 26 NOVEMBER 2026", 5, INK)
    cv.rect(MX, 80, CW, 2, INK)
    cv.text_c(MX + CW // 2, 88,
              "COUP IN GUINEA-BISSAU - TRUMP TARIFF SALVO - THANKSGIVING STORM",
              2, RED)

    # Region bar
    bx = MX
    for i, r in enumerate(REGION_ORDER):
        cv.rect(bx, 110, 8, 8, REGION[r])
        cv.text(bx + 12, 110, "%s %d" % (REGION_SHORT[r], counts[r]), 2, INK)
        bx += 8 + 4 + text_w("%s %d" % (REGION_SHORT[r], counts[r]), 2)
        if i < len(REGION_ORDER) - 1:
            bx += 25
    cv.rect(MX, 126, CW, 1, RULE)

    # Timeline
    cv.text(MX, 132, "UTC: WHEN STORIES BROKE", 1, RED)
    cv.rect(MX, 141, CW, 1, RULE)
    for i, (t, label) in enumerate(TIMELINE):
        col = i % 4
        row = i // 4
        ex = MX + col * 250
        ey = 144 + row * 12
        cv.text(ex, ey, t, 1, RED)
        cv.text(ex + text_w(t, 1) + 6, ey, label, 1, INK)
    cv.rect(MX, 166, CW, 1, RULE)

    # Big cards
    for i, s in enumerate(BIG):
        draw_big(cv, s, MX + i * 338, 170)

    # Mid cards, 2 rows x 5
    for i, s in enumerate(MID):
        col = i % 5
        row = i // 5
        draw_mid(cv, s, MX + col * 198, 408 + row * 118)

    # ALSO ON
    cv.text(MX, 644, "ALSO ON", 2, INK)
    cv.text_r(MX + CW, 644, "NUMBERS 14-37 - SOURCE + TAG AT EACH LINE'S END",
              1, GRAY)
    cv.rect(MX, 660, CW, 1, INK)
    for i, (t, r) in enumerate(ALSO):
        col = i // 12
        row = i % 12
        lx = MX + col * 500
        ly = 664 + row * 12
        cv.text(lx, ly, "%d." % (14 + i), 1, REGION[r])
        cv.text(lx + 24, ly, t, 1, INK)

    # Map
    cv.rect(MX, 806, CW, 1, RULE)
    cv.text(MX, 810, "WHERE IT HAPPENED - NUMBERS ARE STORY NUMBERS", 1, RED)
    cv.rect(MX, MAP_Y0, CW, MAP_Y1 - MAP_Y0, (200, 220, 235))
    for poly in CONTINENTS:
        cv.poly([(map_x(lon), map_y(lat)) for lon, lat in poly], SAND)
    # sea gaps so Africa/Asia/Europe do not merge into one blob
    cv.rect(map_x(35), map_y(22), map_x(43) - map_x(35),
            map_y(12) - map_y(22), (200, 220, 235))
    cv.rect(map_x(-5), map_y(40), map_x(35) - map_x(-5),
            map_y(36) - map_y(40), (200, 220, 235))
    for n, lon, lat, label, dx, dy in PINS:
        px, py = map_x(lon), map_y(lat)
        region = None
        for s in BIG + MID:
            if s["n"] == n:
                region = s["region"]
        if region is None:
            region = ALSO[n - 14][1]
        cv.circle(px, py, 8, INK)
        cv.circle(px, py, 7, REGION[region])
        cv.text_c(px, py - 3, str(n), 1,
                  CARD if region != "OCEANIA" else INK)
        if label:
            cv.text(px + dx, py + dy, label, 1, INK)

    # DATE CHECK
    cv.rect(MX, 932, CW, 58, RED)
    cv.rect(MX + 2, 934, CW - 4, 54, (255, 240, 235))
    cv.text(MX + 8, 936, "DATE CHECK - LEFT OUT AS OLDER NEWS / NOT YET",
            1, RED)
    left, right = date_check_lines()
    for i, ln in enumerate(wrap(left, 100)):
        cv.text(MX + 8, 948 + i * 9, ln, 1, INK)
    for i, ln in enumerate(wrap(right, 100)):
        cv.text(MX + 8, 978 + i * 9, ln, 1, INK)

    # Footer legends
    cv.text(MX, FOOTER_Y - 18, SRC_LEGEND_1, 1, DARK)
    cv.text(MX, FOOTER_Y - 9, SRC_LEGEND_2, 1, DARK)
    cv.text(MX, FOOTER_Y, TAG_LEGEND, 1, DARK)
    return cv


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    cv = draw()
    size = write_png(cv, path)
    import hashlib
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print("wrote %s %d bytes sha256=%s" % (path, size, digest))


if __name__ == "__main__":
    main()
