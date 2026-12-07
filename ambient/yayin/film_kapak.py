"""A playlist cover in the "film" style (Playlist Studio): a dreamlike photograph that was never taken -- drawn here
from numbers, no outside image, no AI, no logo, no one's name.

The scene is one of: a lake between dark hills at the blue hour (kapak.ciz_manzara), an alien sky (a ringed planet,
a small moon, nebulae, stars) over a planet's dark rim, or the open sea under the moon. Often a figure seen from
behind, glowing white like an overexposed print, close or far. Then what film and an old lens do to a picture: a zoom
smear toward the edges, water smeared sideways, soft focus and halation, a cold split toning with lifted blacks, a
slight colour fringe, a vignette, sometimes a light leak; heavy grain, dust, a hair, a scratch line. The name is set in
fine type -- an italic serif (Sitka Banner) or a light sans spaced wide, in lower case -- drawn four times larger and
scaled down, with a soft glow; dark ink when it sits on a light sky.
The same name, type and seed always give the same cover.
    python ambient/yayin/film_kapak.py --ad "Slow Night · Soft Piano" --tema uyku --tohum 7 --cikti kapak.jpg
"""
import argparse
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import affine_transform, gaussian_filter, map_coordinates, uniform_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kapak  # noqa: E402
from kapak import MANZARA_PALETLER, _bul, _fbm2, _gol, _hx, _ss  # noqa: E402

KAT = 2                                                                            # the scene at 2x, the words at 4x
# which scenes a type leans to (one picked by the seed)
SAHNELER = {"uyku": ("gol", "uzay", "deniz", "gol"), "ambient": ("uzay", "uzay", "gol", "deniz"),
            "gurultu": ("deniz", "gol", "uzay"), "piyano": ("gol", "deniz", "gol", "uzay"), "yagmur": ("gol", "deniz"),
            "meditasyon": ("deniz", "gol", "uzay"), "odak": ("uzay", "gol", "deniz")}
# skies of its own, brighter than the release covers' nights -- the blue hour above all:
# zenith, mid sky, horizon, glow, the light itself, haze, nearest ground, text, night?
FILM_PALETLER = {
    "mavi_saat": ("#5f7fb8", "#9fb8e2", "#cad8f1", "#e8effc", "#fbfdff", "#4f6c9f", "#081120", "#ffffff", False),
    "mavi_gece": ("#16264f", "#36508a", "#7d9dd0", "#c4d6f5", "#f4f8ff", "#465f92", "#050a16", "#ffffff", True),
    "deniz_sis": ("#2a525d", "#5c8c90", "#a8cac4", "#e0f2ec", "#f7fffc", "#4c7a7c", "#061312", "#ffffff", False),
    "mor_saat": ("#2a2250", "#5b4d8a", "#b39bc8", "#eed8eb", "#fff6fb", "#69588d", "#0b0817", "#ffffff", False),
    "alaca_saat": ("#36366a", "#866c9b", "#eeb299", "#ffd7bc", "#fff3e6", "#977d96", "#140c17", "#ffffff", False),
}
# film toning: (shadows, highlights, the figure's glow) and the skies that go with it
TONLAR = {"mavi": ("#0a1530", "#dde8ff", "#e2ecff", ("mavi_saat", "mavi_saat", "mavi_gece", "kis")),
          "camgobegi": ("#05212a", "#dffcf4", "#dcfdf3", ("deniz_sis", "deniz_sis", "gece_deniz")),
          "mor": ("#160e2d", "#f0e4ff", "#f0e4ff", ("mor_saat", "mor_saat", "gece_mor")),
          "alaca": ("#1b1226", "#ffe8d4", "#ffebd9", ("alaca_saat", "alaca", "safak"))}
OZNELER = ("yakin",) * 11 + ("uzak",) * 4 + ("yok",) * 5          # a figure close by, far off, or none
TEMA_TON = {"uyku": ("mavi", "mavi", "mor", "camgobegi"), "ambient": ("mor", "mavi", "camgobegi", "alaca"),
            "gurultu": ("mavi", "camgobegi", "alaca"), "piyano": ("mavi", "alaca", "mor"),
            "yagmur": ("mavi", "camgobegi"), "meditasyon": ("camgobegi", "alaca", "mor"),
            "odak": ("camgobegi", "mavi", "mor")}
# space: (top, bottom, nebula 1, nebula 2, the atmosphere's glow), one per toning
UZAY = {"mavi": ("#03050d", "#101c40", "#4b3a8c", "#1f6f8b", "#9fd8ff"),
        "camgobegi": ("#02070a", "#0b2a33", "#2e7d7a", "#5b4b96", "#a6f5e8"),
        "mor": ("#07040e", "#21102f", "#a8466b", "#43398a", "#ffbcd0"),
        "alaca": ("#06050a", "#1d1a28", "#b07a57", "#35587a", "#ffd9a8")}

# fonts: an italic serif, a light sans, a semilight sans -- the first one found (Windows names, then macOS / Linux)
SERIF_ITALIK = [("SitkaI.ttc", "Sitka Banner"), ("georgiai.ttf", None), ("Georgia Italic.ttf", None), ("palai.ttf", None),
                ("DejaVuSerif-Italic.ttf", None), ("LiberationSerif-Italic.ttf", None)]
INCE = [("segoeuil.ttf", None), ("calibril.ttf", None), ("HelveticaNeue.ttc", None), ("Arial.ttf", None),
        ("arial.ttf", None), ("DejaVuSans-ExtraLight.ttf", None), ("LiberationSans-Regular.ttf", None)]
YARI = [("segoeuisl.ttf", None), ("segoeuil.ttf", None), ("calibril.ttf", None), ("HelveticaNeue.ttc", None),
        ("Arial.ttf", None), ("arial.ttf", None), ("DejaVuSans.ttf", None), ("LiberationSans-Regular.ttf", None)]
_YOL, _FONT = {}, {}


def _yol(dosya):
    if dosya not in _YOL:
        _YOL[dosya] = None
        for kok in kapak.FONT_KLASORLERI:
            if not kok.exists():
                continue
            q = kok / dosya
            if not q.exists():
                q = next(iter(kok.rglob(dosya)), None)
            if q is not None:
                _YOL[dosya] = q
                break
    return _YOL[dosya]


def _font(adaylar, boy):
    anahtar = (id(adaylar), boy)
    if anahtar in _FONT:
        return _FONT[anahtar]
    f = None
    for dosya, yuz in adaylar:
        p = _yol(dosya)
        if p is None:
            continue
        if yuz:                                                                    # a face inside a collection
            for i in range(16):
                try:
                    g = ImageFont.truetype(str(p), boy, index=i)
                except OSError:
                    break
                if g.getname()[0] == yuz:
                    f = g
                    break
        f = f or ImageFont.truetype(str(p), boy)
        break
    _FONT[anahtar] = f or kapak.font("segoeuil.ttf", boy)
    return _FONT[anahtar]


def _u8(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def _f(img):
    return np.asarray(img).astype(np.float32) / 255.0


# ---- scenes: float RGB 0..1 at W x W -> (picture, horizon y) ------------------------------------------------------
def _palet(rng, ton):
    ad = TONLAR[ton][3][int(rng.integers(len(TONLAR[ton][3])))]
    return FILM_PALETLER.get(ad) or MANZARA_PALETLER[ad]


def _sahne_gol(W, rng, ton, ozne=None):
    """the lake between hills at the blue hour: kapak.ciz_manzara's lake, its own seed"""
    t = int(rng.integers(2 ** 31))
    img, _ = kapak.ciz_manzara("film", "", t, n=W, palet=_palet(rng, ton), sahne="gol", metin=False)
    r2 = np.random.default_rng(t)                                              # its horizon and its light: its
    yh = W * r2.uniform(0.56, 0.64)                                            # first draws
    lx = W * r2.uniform(0.3, 0.7)
    ly = yh - W * r2.uniform(0.12, 0.3)
    return _f(img), yh + W * 0.08, (lx, ly)


def _gok(W, rng, p, yh, lx, ly, r, yy, xx):
    """a sky: zenith -> horizon, warmer under the light, thin clouds, stars at night, the light with its bloom"""
    zen, ort, ufk, isil, isik, pus, yakin = map(_hx, p[:7])
    t = np.clip(yy / yh, 0, 1)
    a = zen + (ort - zen) * _ss(0.0, 0.6, t)[..., None]
    a = a + (ufk - a) * (_ss(0.35, 1.0, t) ** 1.4)[..., None]
    a = a + (isil - a) * (0.42 * np.exp(-((xx - lx) / (0.33 * W)) ** 2) * _ss(0.25, 1.0, t))[..., None]
    if p[8]:
        k = int(2200 * (W / 1280) ** 2)
        sy, sx = rng.integers(0, int(yh), k), rng.integers(0, W, k)
        alan = np.zeros((W, W), np.float32)
        alan[sy, sx] = np.clip(rng.pareto(2.6, k) * 0.25 + 0.1, 0, 1) * (1 - sy / yh) ** 1.2
        alan = np.maximum(alan, _bul(alan, 1.2) * 4)
        a = a + (1 - a) * np.clip(alan, 0, 1)[..., None] * 0.85
    bulut = _fbm2(rng, W, (2, 4, 8, 16, 32), en=float(rng.uniform(3.0, 5.0)))
    by, bw = W * rng.uniform(0.12, 0.4), W * rng.uniform(0.08, 0.14)
    yog = _ss(0.45, 0.8, bulut) * np.exp(-((yy - by) / bw) ** 2) * rng.uniform(0.35, 0.6)
    bc = a * 0.85 + isil * 0.15
    a = a + (bc - a) * yog[..., None]
    d = np.hypot(xx - lx, yy - ly)
    ds = np.clip(d - r, 0, None)
    hale = 0.55 * np.exp(-ds / (0.9 * r)) + 0.22 * np.exp(-ds / (3.2 * r)) + 0.1 * np.exp(-ds / (9 * r))
    a = a + (isil - a) * np.clip(hale, 0, 1)[..., None] * 0.75
    disk = np.clip((r - d) / 2.0 + 0.5, 0, 1)[..., None]
    return a * (1 - disk) + isik * disk, (isil, pus, yakin)


def _sahne_deniz(W, rng, ton, ozne=None):
    """the open sea: a sky with the moon (or a low sun), mirrored in rippled water with a glitter path"""
    p = _palet(rng, ton)
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
    yh = W * rng.uniform(0.54, 0.62)
    lx, r = W * rng.uniform(0.38, 0.62), W * rng.uniform(0.03, 0.05)
    ly = max(yh - W * rng.uniform(0.1, 0.22), 0.3 * W)                         # clear of the words at the top
    if ozne == "yakin":                                       # a close head: the light right behind it, or well aside
        if rng.random() < 0.45:
            lx, ly, r = W * rng.uniform(0.47, 0.53), min(W * rng.uniform(0.47, 0.5), yh - 0.06 * W), W * 0.055
        else:
            lx = W * (0.5 + rng.choice([-1, 1]) * rng.uniform(0.21, 0.3))
    a, (isil, pus, yakin) = _gok(W, rng, p, yh, lx, ly, r, yy, xx)
    a = _gol(a, rng, W, yy, xx, yh, lx, r, isil, pus, yakin)
    a = a + (pus - a) * (np.exp(-((yy - yh) / (0.012 * W)) ** 2) * 0.35)[..., None]   # haze on the horizon
    return a, yh, (lx, ly)


def _sahne_uzay(W, rng, ton, ozne=None):
    """an alien sky: nebulae, stars, a big planet (often ringed), sometimes a small moon, over a planet's dark rim
    lit by its atmosphere"""
    top, bot, n1, n2, atm = map(_hx, UZAY[ton])
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
    a = top + (bot - top) * (yy / W)[..., None]
    for c, guc in ((n1, 0.6), (n2, 0.45)):
        m = np.clip((_fbm2(rng, W, (2, 4, 8, 16, 32)) - rng.uniform(0.45, 0.58)) * 2.2, 0, 1) ** 1.5 * guc
        a = a * (1 - m[..., None]) + c * m[..., None]
    k = int(3200 * (W / 1280) ** 2)
    sy, sx = rng.integers(0, W, k), rng.integers(0, W, k)
    alan = np.zeros((W, W), np.float32)
    alan[sy, sx] = np.clip(rng.pareto(2.2, k) * 0.25 + 0.12, 0, 1)
    alan = np.maximum(alan, _bul(alan, 1.0) * 3) + _bul(alan * (alan > 0.6), 4.0) * 6
    a = a + (1 - a) * np.clip(alan, 0, 1)[..., None] * 0.95

    # the planet in the sky: lit from one side, banded, its atmosphere glowing on the lit limb, often ringed
    R = W * rng.uniform(0.08, 0.15)
    px = W * (0.5 + rng.choice([-1, 1]) * rng.uniform(0.16, 0.3))
    py = W * rng.uniform(0.22 + R / W, 0.4)
    L = np.array([rng.choice([-1, 1]) * rng.uniform(0.5, 1.0), rng.uniform(-0.8, 0.1), 0.45])
    L = L / np.linalg.norm(L)
    dx, dy = (xx - px) / R, (yy - py) / R
    rr = np.sqrt(dx ** 2 + dy ** 2)
    nz = np.sqrt(np.clip(1 - rr ** 2, 0, 1))
    lam = np.clip(dx * L[0] + dy * L[1] + nz * L[2], 0, 1)
    serit = _fbm2(rng, W, (3, 6, 12, 24, 48), en=10.0)                             # bands along its latitude
    acik = n1 * 0.5 + atm * 0.5
    renk = acik * (0.8 + 0.4 * serit)[..., None]
    gezegen = renk * (0.02 + 1.0 * lam ** 0.7)[..., None] + top * 0.5
    ic = np.clip((1 - rr) * R / 1.2, 0, 1)[..., None]
    nx, ny = dx / np.maximum(rr, 1e-6), dy / np.maximum(rr, 1e-6)
    kenar_isik = np.clip(nx * L[0] + ny * L[1], 0, 1) ** 0.6                       # the lit side of the limb
    halka_var = rng.random() < 0.6
    if halka_var:
        th = rng.uniform(-0.4, 0.4)
        u, v = dx * math.cos(th) + dy * math.sin(th), -dx * math.sin(th) + dy * math.cos(th)
        q = np.sqrt(u ** 2 + (v / 0.24) ** 2)
        bant = _ss(1.32, 1.42, q) * (1 - _ss(1.95, 2.12, q))
        bant *= 0.72 + 0.28 * np.sin(q * 14 + 2.5 * serit)                         # soft gaps within it
        bant *= 0.9 - 0.25 * _ss(1.6, 1.7, q) * (1 - _ss(1.72, 1.8, q))            # one darker division
        bant = _bul(bant, 1.2)
        halka = atm * 0.7 + 0.3
        arka = bant * (v <= 0) * (1 - ic[..., 0])
        a = a + (halka - a) * (np.clip(arka, 0, 1) * 0.55)[..., None]
    a = a * (1 - ic) + gezegen * ic
    dis = np.clip((rr - 1) * R, 0, None)
    atmosfer = (np.exp(-dis / (0.045 * R)) * 0.75 + np.exp(-dis / (0.25 * R)) * 0.18) * (rr >= 0.985) * kenar_isik
    a = a + (atm - a) * np.clip(atmosfer, 0, 1)[..., None]
    if halka_var:
        on = bant * (v > 0)
        a = a + (halka - a) * (np.clip(on, 0, 1) * 0.6)[..., None]
    if rng.random() < 0.5:                                                         # a small moon
        mr = W * rng.uniform(0.018, 0.035)
        mx, my = W * rng.uniform(0.1, 0.9), W * rng.uniform(0.25, 0.45)
        mdx, mdy = (xx - mx) / mr, (yy - my) / mr
        mrr = np.sqrt(mdx ** 2 + mdy ** 2)
        mlam = np.clip(mdx * L[0] + mdy * L[1] + np.sqrt(np.clip(1 - mrr ** 2, 0, 1)) * L[2], 0, 1)   # the same sun
        kenar = np.clip((1 - mrr) * mr / 1.2, 0, 1)[..., None]
        a = a * (1 - kenar) + ((atm * 0.6 + 0.35) * (0.03 + mlam ** 0.7)[..., None] + top * 0.4) * kenar

    R2 = W * rng.uniform(2.2, 3.4)                                                 # the ground: a planet's rim
    ust = W * rng.uniform(0.7, 0.8)
    cx2, cy2 = W * rng.uniform(0.35, 0.65), ust + R2
    d2 = np.hypot(xx - cx2, yy - cy2) - R2
    ic2 = np.clip(-d2 / 1.5, 0, 1)[..., None]
    zemin = bot * 0.3 + ((_fbm2(rng, W, (8, 24, 64)) - 0.5) * 0.05)[..., None]
    a = a * (1 - ic2) + zemin * ic2
    isik = np.exp(-np.abs(d2) / (0.0045 * W)) * 0.85 + np.exp(-np.clip(d2, 0, None) / (0.06 * W)) * 0.32 * (d2 >= 0)
    a = a + (atm - a) * np.clip(isik, 0, 1)[..., None]
    return a, ust, None


SAHNE_CIZ = {"gol": _sahne_gol, "deniz": _sahne_deniz, "uzay": _sahne_uzay}


# ---- the figure --------------------------------------------------------------------------------------------------
def _egri(*p, adim=24):
    """a cubic Bezier through four points -> points"""
    t = np.linspace(0, 1, adim)[:, None]
    p0, p1, p2, p3 = (np.array(q, np.float64) for q in p)
    return ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3).tolist()


def _figur(W, rng, tur, ufuk, isik=None):
    """a person seen from behind, as a mask: close (head near the middle, under the light if there is one, cut by
    the bottom edge) or far (a small whole figure standing on the horizon)"""
    m = Image.new("L", (W, W), 0)
    d = ImageDraw.Draw(m)
    if tur == "yakin":
        U = W * rng.uniform(0.15, 0.18)                                            # half the shoulders' width
        hy = W * rng.uniform(0.49, 0.53)                                           # the head's middle
        if isik is None:
            cx = W * 0.5
        elif abs(isik[1] - hy) < 0.08 * W:                                         # the light behind the head: a halo
            cx = float(np.clip(isik[0], 0.34 * W, 0.66 * W))
        else:                                                    # never right under it (two balls stacked): aside
            yon = -1.0 if isik[0] > W / 2 else 1.0
            cx = float(np.clip(isik[0] + yon * W * rng.uniform(0.2, 0.26), 0.3 * W, 0.7 * W))
            if abs(cx - isik[0]) < 0.16 * W:
                cx = float(np.clip(isik[0] - yon * W * 0.22, 0.3 * W, 0.7 * W))
        cx += W * rng.uniform(-0.01, 0.01)
        hr = U * 0.36
        d.ellipse((cx - hr, hy - hr * 1.2, cx + hr, hy + hr * 1.12), fill=255)
        yan = []
        for s_ in (1, -1):                                                         # right, then left (a touch lower)
            e = 1 + rng.uniform(-0.04, 0.04)
            dy = 0.0 if s_ > 0 else U * rng.uniform(0.0, 0.05)

            def P(x, y):
                return (cx + s_ * x * U * e, hy + y * U + dy)
            kol = (_egri(P(0.2, 0.3), P(0.23, 0.7), P(0.55, 0.74), P(0.88, 0.98))          # neck to shoulder
                   + _egri(P(0.88, 0.98), P(1.02, 1.08), P(1.04, 1.3), P(1.03, 1.55))      # the shoulder's round
                   + _egri(P(1.03, 1.55), P(1.06, 2.0), P(1.02, 2.5), P(1.05, 3.4)))       # the arm down
            yan.append(kol)
        sag, sol = yan
        d.polygon(sag + [(sag[-1][0], W * 1.2), (sol[-1][0], W * 1.2)] + sol[::-1], fill=255)
    else:
        cx = W * rng.uniform(0.3, 0.7) if isik is None else float(np.clip(isik[0] + W * rng.uniform(-0.12, 0.12), 0.2 * W, 0.8 * W))
        h = W * rng.uniform(0.1, 0.15)
        ayak = ufuk + W * rng.uniform(0.0, 0.03)
        ust = ayak - h
        hr = h * 0.075
        d.ellipse((cx - hr, ust, cx + hr, ust + 2.15 * hr), fill=255)
        d.rounded_rectangle((cx - h * 0.115, ust + 2.3 * hr, cx + h * 0.115, ust + h * 0.56), radius=h * 0.06, fill=255)
        for s_ in (-1, 1):
            d.rounded_rectangle((cx + s_ * h * 0.02 - (h * 0.075 if s_ < 0 else 0), ust + h * 0.5,
                                 cx + s_ * h * 0.02 + (h * 0.075 if s_ > 0 else 0), ayak), radius=h * 0.035, fill=255)
            d.rounded_rectangle((cx + s_ * h * 0.125 - h * 0.03, ust + 2.6 * hr,
                                 cx + s_ * h * 0.125 + h * 0.03, ust + h * 0.52), radius=h * 0.03, fill=255)
    maske = np.asarray(m).astype(np.float32) / 255.0
    # an uneven outline (cloth, not a cut-out): the mask pushed about by a slow noise
    kay = W * 0.005
    oy = (_fbm2(rng, W, (4, 8, 16)) - 0.5) * 2 * kay
    ox = (_fbm2(rng, W, (4, 8, 16)) - 0.5) * 2 * kay
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
    return map_coordinates(maske, [yy + oy, xx + ox], order=1, mode="nearest").astype(np.float32)


def _parlat(a, maske, renk, W):
    """the figure as an overexposed print: a soft white core, halation spilling round it -- less of it on a bright
    ground (there it would wash the figure into the sky)"""
    arka = float((a @ np.array([0.2126, 0.7152, 0.0722], np.float32) * maske).sum() / (maske.sum() + 1e-6))
    cekirdek = _bul(maske, W * 0.0045)
    orta, genis = _bul(maske, W * 0.016), _bul(maske, W * 0.055)
    a = a * (1 - cekirdek[..., None]) + np.minimum(1.0, renk * 1.04) * cekirdek[..., None]
    hale = np.clip(orta * 0.45 + genis * 0.35, 0, 1)[..., None] * renk * float(np.clip(1.3 - arka, 0.35, 1.0))
    return 1 - (1 - a) * (1 - hale)


# ---- what film and an old lens do ----------------------------------------------------------------------------------
def _zoom(a, cx, cy, guc, adim=12):
    """a zoom smear about (cx, cy): the picture scaled toward that point in small steps, averaged"""
    W = a.shape[0]
    im = _u8(a)
    top = np.zeros_like(a)
    for s_ in np.linspace(1.0, 1.0 - guc, adim):
        t = im.transform((W, W), Image.AFFINE, (s_, 0, cx * (1 - s_), 0, s_, cy * (1 - s_)), Image.BILINEAR)
        top += _f(t)
    return top / adim


def _renk_kaymasi(a, guc):
    """red pushed out, blue pulled in, from the middle (a lens' colour fringe)"""
    W = a.shape[0]
    c = W / 2
    out = a.copy()
    for k, s_ in ((0, 1 - guc), (2, 1 + guc)):                                     # the edge pixels held, no empty rim
        out[..., k] = affine_transform(a[..., k], np.diag([s_, s_]), offset=[c * (1 - s_), c * (1 - s_)], order=1, mode="nearest")
    return out


def _film(a, rng, W, ufuk, tema, ton, odak):
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
    rr = np.hypot(xx - W / 2, yy - W * 0.52) / (0.72 * W)
    z = _zoom(a, W / 2, W * 0.52, float(rng.uniform(0.07, 0.13)), adim=16)         # streaks toward the edges
    m = _ss(0.12, 0.85, rr)[..., None]
    a = a * (1 - m) + z * m
    yatay = uniform_filter1d(a, size=max(3, int(W * rng.uniform(0.03, 0.06))), axis=1, mode="nearest")
    su = (_ss(ufuk - 0.01 * W, ufuk + 0.06 * W, yy) * 0.8)[..., None]             # water and ground smeared sideways
    a = a * (1 - su) + yatay * su
    if tema == "yagmur":                                                           # rain, as streaks in the light
        im = Image.new("L", (W, W), 0)
        d = ImageDraw.Draw(im)
        for _ in range(int(260 * (W / 1280) ** 2)):
            x, y = rng.uniform(-0.1 * W, W), rng.uniform(-0.1 * W, W)
            L = W * rng.uniform(0.03, 0.08)
            d.line((x, y, x + 0.18 * L, y + L), fill=int(rng.integers(40, 110)), width=max(1, int(W / 900)))
        yag = _bul(np.asarray(im).astype(np.float32) / 255.0, 0.8)
        a = 1 - (1 - a) * (1 - yag[..., None] * 0.5)
    return a, rr, yy, xx


def _tonla(a, rng, ton, rr, yy, xx, W):
    golge, vurgu = _hx(TONLAR[ton][0]), _hx(TONLAR[ton][1])
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    parlak = np.clip(lum - 0.72, 0, None)[..., None] * a                           # bloom
    a = a + _bul(parlak, W * 0.02) * 0.55 + _bul(parlak, W * 0.06) * 0.3
    a = a * 0.5 + _bul(a, W * 0.005) * 0.5                                         # soft focus
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    a = lum[..., None] + (a - lum[..., None]) * 0.82                               # a little less colour
    a = a + (golge - a) * (0.32 * (1 - lum) ** 2)[..., None] + (vurgu - a) * (0.16 * lum ** 2)[..., None]
    a = 0.045 + a * 0.93                                                           # lifted blacks, soft whites
    if rng.random() < 0.35:                                                        # a light leak at an edge
        ex = W * (rng.choice([-0.05, 1.05]))
        ey = W * rng.uniform(0.05, 0.6)
        sizinti = np.exp(-(((xx - ex) / (0.3 * W)) ** 2 + ((yy - ey) / (0.42 * W)) ** 2)) * rng.uniform(0.25, 0.45)
        renk = _hx(["#ff8a4c", "#ff5f7a", "#ffb35c"][int(rng.integers(3))])
        a = 1 - (1 - a) * (1 - sizinti[..., None] * renk)
    a = _renk_kaymasi(a, 0.0025)
    return a * (1 - 0.38 * _ss(0.55, 1.45, rr) ** 1.3)[..., None]                  # vignette


# ---- the words -----------------------------------------------------------------------------------------------------
def _aralikli(d, x, y, s, f, iz):
    for ch in s:
        d.text((x, y), ch, font=f, fill=255)
        x += d.textlength(ch, font=f) + iz


def _genislik(d, s, f, iz):
    return sum(d.textlength(ch, font=f) for ch in s) + iz * max(0, len(s) - 1)


def _yazi(img, ad, duzen, n, rng):
    """the name over the picture -> the picture. Drawn at 4x on a mask, scaled down, inked light or dark by what is
    under it, a soft glow round light ink"""
    parca = [p.strip() for p in ad.split("·") if p.strip()]
    baslik, alt = parca[0], " · ".join(parca[1:])
    K = 4
    S = n * K
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    en = 0.84 * S
    if duzen == "serif":                                                           # an italic serif, as written
        boy = int(0.12 * S)
        f = _font(SERIF_ITALIK, boy)
        while d.textlength(baslik, font=f) > en and boy > 0.05 * S:
            boy -= int(0.004 * S)
            f = _font(SERIF_ITALIK, boy)
        w = d.textlength(baslik, font=f)
        y0 = 0.085 * S
        d.text(((S - w) / 2, y0), baslik, font=f, fill=255)
        kutu = (0.08, 0.06, 0.92, 0.1 + boy / S + (0.06 if alt else 0))
        if alt:
            fa = _font(YARI, int(0.024 * S))
            iz = 0.3 * fa.size
            s = alt.upper()
            wa = _genislik(d, s, fa, iz)
            _aralikli(d, (S - wa) / 2, y0 + boy * 1.18, s, fa, iz)
    elif duzen == "ince":                                                          # a light sans, lower case, wide
        s = baslik.lower()
        boy = int(0.075 * S)
        f = _font(INCE, boy)
        while _genislik(d, s, f, 0.14 * boy) > en and boy > 0.035 * S:
            boy -= int(0.003 * S)
            f = _font(INCE, boy)
        w = _genislik(d, s, f, 0.14 * boy)
        y0 = 0.09 * S
        _aralikli(d, (S - w) / 2, y0, s, f, 0.14 * boy)
        kutu = (0.08, 0.07, 0.92, 0.1 + boy / S + (0.05 if alt else 0))
        if alt:
            fa = _font(INCE, int(0.03 * S))
            iz = 0.32 * fa.size
            sa = alt.lower()
            wa = _genislik(d, sa, fa, iz)
            _aralikli(d, (S - wa) / 2, y0 + boy * 1.45, sa, fa, iz)
    else:                                                                          # low on the left, small
        s = baslik.lower()
        boy = int(0.052 * S)
        f = _font(INCE, boy)
        while _genislik(d, s, f, 0.08 * boy) > 0.62 * S and boy > 0.03 * S:
            boy -= int(0.002 * S)
            f = _font(INCE, boy)
        x0, y0 = 0.07 * S, 0.86 * S - boy
        if alt:
            fa = _font(YARI, int(0.02 * S))
            iz = 0.3 * fa.size
            _aralikli(d, x0, y0 - fa.size * 1.9, alt.upper(), fa, iz)
        _aralikli(d, x0, y0, s, f, 0.08 * boy)
        kutu = (0.05, 0.86 - boy / S - 0.06, 0.7, 0.9)

    maske = np.asarray(m.resize((n, n), Image.LANCZOS)).astype(np.float32) / 255.0
    a = _f(img)
    x0, y0, x1, y1 = (int(v * n) for v in kutu)
    alt_lum = float((a[max(0, y0):y1, max(0, x0):x1] @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean())
    if alt_lum > 0.6:                                                              # a light sky: dark ink
        murekkep = _hx("#0e1729")
        a = a + (np.ones(3, np.float32) - a) * (gaussian_filter(maske, n * 0.012) * 0.25)[..., None]
    else:
        murekkep = _hx("#f6f7fb")
        a = a * (1 - (gaussian_filter(maske, n * 0.006) * 0.3)[..., None])            # a faint shadow
        a = 1 - (1 - a) * (1 - (gaussian_filter(maske, n * 0.014) * 0.45)[..., None] * murekkep)   # glow
    a = a * (1 - maske[..., None] * 0.94) + murekkep * (maske[..., None] * 0.94)
    return _u8(a)


def _toz(img, rng, n, siddet):
    """grain (luminance and a little colour, in clumps like film), dust, a hair, sometimes a scratch line"""
    a = _f(img)
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    g = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), 0.65)
    g /= g.std() + 1e-9
    orta = 4 * np.clip(lum, 0, 1) * (1 - np.clip(lum, 0, 1))                       # film grain shows most in midtones
    a = a + (g * siddet * (0.3 + 0.7 * orta))[..., None]
    a = a + gaussian_filter(rng.standard_normal((n, n, 3)).astype(np.float32), (0.8, 0.8, 0)) * 0.008
    img = _u8(a)
    K = 2
    m = Image.new("L", (n * K, n * K), 0)
    k = Image.new("L", (n * K, n * K), 0)
    dm, dk = ImageDraw.Draw(m), ImageDraw.Draw(k)
    for _ in range(int(rng.integers(12, 34))):                                    # light specks
        x, y, r = rng.uniform(0, n * K), rng.uniform(0, n * K), rng.uniform(0.5, 1.6) * K
        dm.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.integers(110, 230)))
    for _ in range(int(rng.integers(4, 12))):                                     # dark specks
        x, y, r = rng.uniform(0, n * K), rng.uniform(0, n * K), rng.uniform(0.5, 1.3) * K
        dk.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.integers(80, 170)))
    for _ in range(int(rng.integers(0, 3))):                                      # a hair
        x, y = rng.uniform(0, n * K), rng.uniform(0, n * K)
        L, aci = rng.uniform(0.02, 0.06) * n * K, rng.uniform(0, 2 * np.pi)
        b = rng.uniform(-0.4, 0.4)
        pts = [(x + L * t * math.cos(aci + b * t), y + L * t * math.sin(aci + b * t)) for t in np.linspace(0, 1, 20)]
        dm.line(pts, fill=int(rng.integers(70, 130)), width=K)
    if rng.random() < 0.45:                                                        # a broken scratch low in the frame
        y = rng.uniform(0.9, 0.965) * n * K
        x = rng.uniform(0, 0.5) * n * K
        for _ in range(int(rng.integers(2, 5))):
            L = rng.uniform(0.04, 0.16) * n * K
            dm.line((x, y, x + L, y), fill=int(rng.integers(35, 60)), width=1)
            x += L + rng.uniform(0.01, 0.06) * n * K
    acik = m.resize((n, n), Image.LANCZOS)
    koyu = k.resize((n, n), Image.LANCZOS)
    img = Image.composite(Image.new("RGB", (n, n), (236, 240, 248)), img, acik)
    return Image.composite(Image.new("RGB", (n, n), (8, 10, 16)), img, koyu)


def ciz_film_kapak(ad, tema="ambient", tohum=None, n=640, yazi=True):
    """the cover -> (an n x n RGB image, info)"""
    tema = tema if tema in SAHNELER else "ambient"
    rng = np.random.default_rng(int(tohum or 0) % (2 ** 32))
    ton = TEMA_TON[tema][int(rng.integers(len(TEMA_TON[tema])))]
    sahne = SAHNELER[tema][int(rng.integers(len(SAHNELER[tema])))]
    ozne = OZNELER[int(rng.integers(len(OZNELER)))]
    W = n * KAT
    a, ufuk, isik = SAHNE_CIZ[sahne](W, rng, ton, ozne)
    a, rr, yy, xx = _film(a, rng, W, ufuk, tema, ton, ozne)
    if ozne != "yok":
        a = _parlat(a, _figur(W, rng, ozne, ufuk, isik), _hx(TONLAR[ton][2]), W)
    a = _tonla(a, rng, ton, rr, yy, xx, W)
    img = _u8(a).resize((n, n), Image.LANCZOS)
    ad = " ".join(str(ad or "").split())
    duzen = None
    if yazi and ad:
        secenek = ["serif", "ince"] + ([] if ozne == "yakin" else ["alt"])
        duzen = secenek[int(rng.integers(len(secenek)))]
        img = _yazi(img, ad, duzen, n, rng)
    img = _toz(img, rng, n, 0.06 if tema == "gurultu" else 0.045)
    return img, {"stil": "film", "tema": tema, "sahne": sahne, "ton": ton, "ozne": ozne, "duzen": duzen}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", default=""); ap.add_argument("--tema", default="ambient", choices=sorted(SAHNELER))
    ap.add_argument("--tohum", type=int, default=1); ap.add_argument("--yazisiz", action="store_true")
    ap.add_argument("--boyut", type=int, default=640); ap.add_argument("--cikti", required=True)
    a = ap.parse_args()
    img, info = ciz_film_kapak(a.ad, a.tema, a.tohum, a.boyut, not a.yazisiz)
    Path(a.cikti).parent.mkdir(parents=True, exist_ok=True)
    img.save(a.cikti, "JPEG", quality=92)
    print(f"{a.cikti} {a.boyut}x{a.boyut} {info}")


if __name__ == "__main__":
    main()
