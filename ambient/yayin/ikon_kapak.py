"""A playlist cover in the "icon" style (Playlist Studio): drawn here, no outside image, no logo, no one's name.

A bold gradient in the playlist type's colours, one big white glyph for the type -- a moon and sparkles for sleep, a
cloud with rain, a waveform for noise, piano keys, a lotus for meditation, headphones for focus, waves for ambient --
with a soft shadow and a glow behind it, a faint pattern, and the playlist's name large and low over a dark fade.
The glyphs are plain geometry drawn with Pillow (no icon set, no font icons). Drawn at three times the size and
scaled down, so the edges are smooth. The seed picks the palette, the badge, the pattern and the small variations:
the same name, type and seed always give the same cover.
    python ambient/yayin/ikon_kapak.py --ad "Slow Night · Soft Piano" --tema uyku --tohum 7 --cikti kapak.jpg
"""
import argparse
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kapak import font, gren, rgb  # noqa: E402

KAT = 3                                                                            # drawn at 3x, then scaled down
# per type: (one corner, the other corner, the glow) -- white words and glyphs read on all of them (a dark fade sits
# under the name)
IKON_PALETLER = {
    "uyku": [("#140f3c", "#5b3cc4", "#a58bff"), ("#0a1834", "#2f6db5", "#94cbff"), ("#240c36", "#b04a78", "#ffb3c7")],
    "ambient": [("#0f2c3f", "#2f9aa3", "#a8f0e0"), ("#1e0f45", "#7b3fe4", "#e0b0ff"), ("#14213d", "#d9663f", "#ffd6a5")],
    "gurultu": [("#2e2019", "#a8714a", "#f2d0a4"), ("#232536", "#7d8aa3", "#e8eef6"), ("#3d1835", "#cf6b88", "#ffd1dc")],
    "piyano": [("#161616", "#4a4e69", "#d8c3bd"), ("#33242a", "#9a5f63", "#f1dabf"), ("#0b3158", "#3a78ad", "#f4d35e")],
    "yagmur": [("#081d38", "#24548f", "#9cc3e6"), ("#13303f", "#2f8aa3", "#b8e1ef"), ("#1f2940", "#566f9f", "#cfe0ff")],
    "meditasyon": [("#093532", "#24907f", "#e9c46a"), ("#33183f", "#a8707f", "#ffcdb2"), ("#18304f", "#3f7396", "#a8dadc")],
    "odak": [("#0c3327", "#25855f", "#c7f9cc"), ("#1c1a33", "#4a3c66", "#e9a6a6"), ("#0e213c", "#d95f4f", "#ffd3c4")],
}
IKONLAR = {"uyku": "ay", "ambient": "dalga", "gurultu": "ses", "piyano": "piyano", "yagmur": "yagmur",
           "meditasyon": "lotus", "odak": "kulaklik"}
BEYAZ = (255, 252, 247)


def _bb(x, y, r):
    return (x - r, y - r, x + r, y + r)


def _parilti(d, x, y, s):
    """a four-pointed sparkle (concave sides)"""
    t = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    c, si = np.cos(t), np.sin(t)
    px = x + s * np.sign(c) * np.abs(c) ** 2.4
    py = y + s * np.sign(si) * np.abs(si) ** 2.4
    d.polygon(list(zip(px.tolist(), py.tolist())), fill=255)


def _ikon_ay(d, cx, cy, B, rng):
    ox, oy, r = cx - 0.06 * B, cy + 0.04 * B, 0.36 * B
    d.ellipse(_bb(ox, oy, r), fill=255)
    d.ellipse(_bb(ox + 0.2 * B, oy - 0.15 * B, 0.3 * B), fill=0)                       # the bite: a crescent
    for sx, sy, s in ((0.3, -0.3, 0.11), (0.42, -0.06, 0.06), (0.15, -0.44, 0.045)):
        _parilti(d, cx + sx * B, cy + sy * B, s * B * float(rng.uniform(0.9, 1.1)))


def _damla(d, x, y, a, b):
    t = np.linspace(0, 2 * np.pi, 80)
    px = x + a * np.sin(t) * np.abs(np.sin(t / 2)) ** 1.3
    py = y - b * np.cos(t)
    d.polygon(list(zip(px.tolist(), py.tolist())), fill=255)


def _ikon_yagmur(d, cx, cy, B, rng):
    y0 = cy - 0.1 * B
    for x, y, r in ((-0.2, 0.02, 0.17), (0.02, -0.1, 0.24), (0.23, 0.03, 0.16)):
        d.ellipse(_bb(cx + x * B, y0 + y * B, r * B), fill=255)
    d.rounded_rectangle((cx - 0.37 * B, y0, cx + 0.39 * B, y0 + 0.19 * B), radius=0.095 * B, fill=255)
    for x, y in ((-0.19, 0.4), (0.02, 0.47), (0.23, 0.4)):
        _damla(d, cx + x * B, y0 + y * B, 0.06 * B, 0.1 * B)


def _ikon_ses(d, cx, cy, B, rng):
    """a waveform: rounded bars, the louder ones in the middle, a little different with each seed"""
    taban = [0.2, 0.38, 0.62, 0.44, 0.84, 0.58, 0.96, 0.52, 0.8, 0.4, 0.64, 0.34, 0.2]
    w, g = 0.052 * B, 0.026 * B
    genis = len(taban) * w + (len(taban) - 1) * g
    x = cx - genis / 2
    for h in taban:
        h = min(1.0, max(0.12, h + float(rng.uniform(-0.08, 0.08)))) * 0.84 * B
        d.rounded_rectangle((x, cy - h / 2, x + w, cy + h / 2), radius=w / 2, fill=255)
        x += w + g


def _ikon_piyano(d, cx, cy, B, rng):
    W, H = 0.86 * B, 0.6 * B
    x0, y0 = cx - W / 2, cy - H / 2
    d.rounded_rectangle((x0, y0, x0 + W, y0 + H), radius=0.07 * B, fill=255)
    ust = y0 + 0.16 * H                                                                # the frame above the keys
    kw, g = W / 7, 0.02 * B
    for i in range(1, 7):                                                              # gaps between white keys
        d.rectangle((x0 + i * kw - g / 2, ust, x0 + i * kw + g / 2, y0 + H), fill=0)
    d.rectangle((x0, ust - g / 2, x0 + W, ust + g / 2), fill=0)
    for i in (1, 2, 4, 5, 6):                                                          # black keys: cut out
        bw = kw * 0.58
        d.rounded_rectangle((x0 + i * kw - bw / 2, ust, x0 + i * kw + bw / 2, ust + 0.52 * (y0 + H - ust)),
                            radius=0.018 * B, fill=0)


def _yaprak(ox, oy, h, w, aci):
    """a petal: base at (ox, oy), pointing up, turned by `aci` (radians, clockwise)"""
    t = np.linspace(0, 1, 40)[:, None]
    p0, c1, c2, p3 = map(np.array, ((0, 0), (-w, -0.22 * h), (-0.85 * w, -0.78 * h), (0, -h)))
    sol = (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * c1 + 3 * (1 - t) * t ** 2 * c2 + t ** 3 * p3
    sag = sol[::-1] * np.array([-1, 1])
    p = np.vstack([sol, sag])
    ca, sa = math.cos(aci), math.sin(aci)
    x = ox + p[:, 0] * ca - p[:, 1] * sa
    y = oy + p[:, 0] * sa + p[:, 1] * ca
    return list(zip(x.tolist(), y.tolist()))


def _ikon_lotus(d, cx, cy, B, rng):
    ox, oy = cx, cy + 0.24 * B
    cizgi = max(2, int(0.022 * B))
    for h, w, aci in ((0.42, 0.21, 1.12), (0.42, 0.21, -1.12), (0.56, 0.25, 0.6), (0.56, 0.25, -0.6), (0.68, 0.27, 0.0)):
        pts = _yaprak(ox, oy, h * B, w * B, aci)
        d.polygon(pts, fill=255)
        d.line(pts + pts[:1], fill=0, width=cizgi, joint="curve")                       # the edge parts the petals
    d.rounded_rectangle((cx - 0.3 * B, oy + 0.07 * B, cx + 0.3 * B, oy + 0.115 * B), radius=0.03 * B, fill=255)


def _ikon_kulaklik(d, cx, cy, B, rng):
    R, w = 0.36 * B, 0.075 * B
    yc = cy - 0.06 * B
    d.arc((cx - R, yc - R, cx + R, yc + R), 180, 360, fill=255, width=int(w))           # the band
    cw, ch = 0.19 * B, 0.4 * B
    for xd in (cx - R, cx + R - w):                                                    # coming down each side
        d.rectangle((xd, yc - 1, xd + w, yc + 0.12 * B), fill=255)
    for x0 in (cx - R - 0.03 * B, cx + R + 0.03 * B - cw):                             # the ear cups
        d.rounded_rectangle((x0, yc + 0.06 * B, x0 + cw, yc + 0.06 * B + ch), radius=0.07 * B, fill=255)


def _ikon_dalga(d, cx, cy, B, rng):
    w = 0.062 * B
    faz0 = float(rng.uniform(0, 2 * np.pi))
    for i, (yy, amp) in enumerate(((-0.22, 0.07), (0.0, 0.095), (0.22, 0.07))):
        x = np.linspace(-0.4, 0.4, 700)                       # a round pen stamped along it: smooth, round ends
        y = yy + amp * np.sin(2 * np.pi * 1.5 * (x + 0.4) / 0.8 + faz0 + i * 1.1)
        for px, py in zip((cx + x * B).tolist(), (cy + y * B).tolist()):
            d.ellipse(_bb(px, py, w / 2), fill=255)


CIZICI = {"ay": _ikon_ay, "yagmur": _ikon_yagmur, "ses": _ikon_ses, "piyano": _ikon_piyano, "lotus": _ikon_lotus,
          "kulaklik": _ikon_kulaklik, "dalga": _ikon_dalga}


def _gradyan(S, c1, c2, aci):
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    t = math.cos(aci) * x + math.sin(aci) * y
    t = (t - t.min()) / (t.max() - t.min() + 1e-9)
    t = t * t * (3 - 2 * t)                                                            # eased: a richer middle
    a, b = np.array(rgb(c1), np.float32), np.array(rgb(c2), np.float32)
    return a + (b - a) * t[..., None]


def _isik(S, x, y, r, guc):
    """a soft round light: drawn small and blown up (smooth and quick) -> alpha 0..1 at S x S"""
    k = 96
    m = Image.new("L", (k, k), 0)
    ImageDraw.Draw(m).ellipse(_bb(x / S * k, y / S * k, r / S * k), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(k * 0.09)).resize((S, S), Image.BICUBIC)
    return np.asarray(m, np.float32)[..., None] / 255.0 * guc


def _desen(tema, S, rng, cx, cy, B):
    """a faint pattern for the type, as an alpha layer (0..255)"""
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    if tema == "uyku":                                                                 # stars
        for _ in range(70):
            x, y = rng.uniform(0, S, 2)
            d.ellipse(_bb(x, y, float(rng.uniform(0.0015, 0.004)) * S), fill=int(rng.integers(60, 150)))
    elif tema == "yagmur":                                                             # rain streaks
        for _ in range(90):
            x, y = rng.uniform(-0.1 * S, S, 2)
            L = float(rng.uniform(0.03, 0.07)) * S
            d.line((x, y, x + 0.25 * L, y + L), fill=int(rng.integers(30, 70)), width=max(2, int(0.0025 * S)))
    elif tema in ("gurultu", "odak"):                                                  # a fine dot grid
        a = 0.045 * S
        for i in range(int(S / a) + 1):
            for j in range(int(S / a) + 1):
                d.ellipse(_bb(i * a + a / 2, j * a + a / 2, 0.0028 * S), fill=34)
    elif tema in ("meditasyon", "ambient"):                                            # ripples round the glyph
        for k in range(1, 9):
            r = 0.36 * B + k * 0.07 * S
            d.ellipse(_bb(cx, cy, r), outline=max(8, 46 - k * 4), width=max(2, int(0.003 * S)))
    else:                                                                              # piano: thin bars
        for i in range(14):
            x = i * S / 14 + S / 28
            d.rectangle((x, 0, x + 0.004 * S, S), fill=18)
    return m


def _satirlar(metin, max_w, d, buyuk, kucuk, en_cok=3):
    """the name in the largest size that fits: split at its " · " parts if it can, else word by word"""
    parcalar = [p.strip() for p in metin.split("·") if p.strip()]
    kelimeler = metin.split()

    def sar(f):
        satir, cur = [], ""
        for w in kelimeler:
            t = f"{cur} {w}".strip()
            if d.textlength(t, font=f) <= max_w or not cur:
                cur = t
            else:
                satir.append(cur)
                cur = w
        return satir + ([cur] if cur else [])
    f = None
    for boy in range(buyuk, kucuk - 1, -6):
        f = font("bahnschrift.ttf", boy, "Bold")
        if 1 < len(parcalar) <= en_cok and all(d.textlength(p, font=f) <= max_w for p in parcalar):
            return f, parcalar
        s = sar(f)
        if len(s) <= en_cok and all(d.textlength(x, font=f) <= max_w for x in s):
            return f, s
    return f, sar(f)[:en_cok]


def ciz_ikonlu_kapak(ad, tema="ambient", tohum=None, n=640, yazi=True):
    """the cover -> (an n x n RGB image, info)"""
    tema = tema if tema in IKONLAR else "ambient"
    rng = np.random.default_rng(int(tohum or 0) % (2 ** 32))
    c1, c2, isik = IKON_PALETLER[tema][int(rng.integers(len(IKON_PALETLER[tema])))]
    rozet = int(rng.integers(3))                                                       # none, a disc, a ring
    S = n * KAT
    ad = " ".join(str(ad or "").split())
    yazili = bool(yazi and ad)
    B = (0.44 if yazili else 0.54) * S
    cx, cy = S / 2, (0.4 if yazili else 0.5) * S

    a = _gradyan(S, c1, c2, float(rng.uniform(0.35, 1.25)) + (math.pi if rng.random() < 0.5 else 0.0))
    a += (np.array(rgb(isik), np.float32) - a) * _isik(S, cx, cy, 0.62 * B, 0.55)      # the glow behind the glyph
    kose = [(0.12, 0.1), (0.9, 0.12), (0.1, 0.88), (0.9, 0.9)][int(rng.integers(4))]
    a += (255 - a) * _isik(S, kose[0] * S, kose[1] * S, 0.38 * S, 0.12)
    desen = np.asarray(_desen(tema, S, rng, cx, cy, B), np.float32)[..., None] / 255.0
    a += (255 - a) * desen
    if yazili:                                                                         # a dark fade under the name
        y = np.linspace(0, 1, S, dtype=np.float32)
        a *= (1 - 0.55 * np.clip((y - 0.55) / 0.45, 0, 1) ** 1.4)[:, None, None]
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

    katman = Image.new("L", (S, S), 0)                                                 # the badge, behind the glyph
    if rozet == 1:
        ImageDraw.Draw(katman).ellipse(_bb(cx, cy, 0.66 * B), fill=34)
    elif rozet == 2:
        ImageDraw.Draw(katman).ellipse(_bb(cx, cy, 0.68 * B), outline=90, width=int(0.014 * S))
    img = Image.composite(Image.new("RGB", (S, S), BEYAZ), img, katman)

    maske = Image.new("L", (S, S), 0)
    CIZICI[IKONLAR[tema]](ImageDraw.Draw(maske), cx, cy, B, rng)
    golge = maske.filter(ImageFilter.GaussianBlur(0.014 * S)).point(lambda v: int(v * 0.42))
    golge = Image.fromarray(np.roll(np.asarray(golge), int(0.012 * S), axis=0))
    img = Image.composite(Image.new("RGB", (S, S), (0, 0, 0)), img, golge)
    img = Image.composite(Image.new("RGB", (S, S), BEYAZ), img, maske)

    if yazili:
        d = ImageDraw.Draw(img)
        kenar = 0.075 * S
        f, satirlar = _satirlar(ad, S - 2 * kenar, d, int(0.13 * S), int(0.05 * S))
        asc, desc = f.getmetrics()
        lh = (asc + desc) * 0.94
        y = S - kenar - lh * len(satirlar) + desc * 0.5
        yazi_m = Image.new("L", (S, S), 0)
        dm = ImageDraw.Draw(yazi_m)
        for i, s in enumerate(satirlar):
            dm.text((kenar, y + i * lh), s, font=f, fill=255)
        golge = yazi_m.filter(ImageFilter.GaussianBlur(0.008 * S)).point(lambda v: int(v * 0.5))
        img = Image.composite(Image.new("RGB", (S, S), (0, 0, 0)), img, golge)
        img = Image.composite(Image.new("RGB", (S, S), BEYAZ), img, yazi_m)
        cubuk = y - 0.045 * S                                                          # a short bar in the glow colour
        ImageDraw.Draw(img).rounded_rectangle((kenar, cubuk, kenar + 0.11 * S, cubuk + 0.014 * S),
                                              radius=0.007 * S, fill=rgb(isik))

    img = img.resize((n, n), Image.LANCZOS)
    img = gren(img, rng, sigma=2.5)
    return img, {"stil": "ikon", "tema": tema, "ikon": IKONLAR[tema], "palet": [c1, c2, isik], "rozet": rozet}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", default=""); ap.add_argument("--tema", default="ambient", choices=sorted(IKONLAR))
    ap.add_argument("--tohum", type=int, default=1); ap.add_argument("--yazisiz", action="store_true")
    ap.add_argument("--boyut", type=int, default=640); ap.add_argument("--cikti", required=True)
    a = ap.parse_args()
    img, info = ciz_ikonlu_kapak(a.ad, a.tema, a.tohum, a.boyut, not a.yazisiz)
    Path(a.cikti).parent.mkdir(parents=True, exist_ok=True)
    img.save(a.cikti, "JPEG", quality=92)
    print(f"{a.cikti} {a.boyut}x{a.boyut} {info}")


if __name__ == "__main__":
    main()
