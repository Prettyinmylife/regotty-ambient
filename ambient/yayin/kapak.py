"""An original 3000x3000 cover for a release: drawn here, no outside image.

Store art must be yours to use -- pictures found online belong to their makers, so the release package draws its own:
a seed taken from the title and the artist picks everything, so the same release always gets the same cover. Styles
a-c are graphic (a palette, simple geometry, print grain); d is a painted landscape (sky, light, misty ridges, pines,
sometimes a lake), f the same as a dream (for Rüya pieces), e deep space. The only words on it are the release title
and the artist name, exactly as in the metadata (the stores reject other text, logos, URLs).
    python ambient/yayin/kapak.py --baslik "TITLE" --sanatci "ARTIST" --cikti kapak.jpg [--stil a|b|c|d|e|f]
Fonts: Bahnschrift / Segoe UI on Windows; on other systems the nearest found (Helvetica / Arial / DejaVu / Liberation),
else Pillow's own.
"""
import sys
import argparse
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import gaussian_filter

N = 3000
FONT_KLASORLERI = [Path("C:/Windows/Fonts"), Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
                   Path("/System/Library/Fonts"), Path("/System/Library/Fonts/Supplemental"), Path("/Library/Fonts"),
                   Path.home() / "Library/Fonts", Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
                   Path.home() / ".fonts", Path.home() / ".local/share/fonts"]
# each Windows font this cover uses and what stands in for it elsewhere (the first one found wins)
YERINE = {"bahnschrift.ttf": ["bahnschrift.ttf", "HelveticaNeue.ttc", "Helvetica.ttc", "Arial Bold.ttf", "arialbd.ttf",
                              "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
          "seguisb.ttf": ["seguisb.ttf", "HelveticaNeue.ttc", "Helvetica.ttc", "Arial.ttf", "arial.ttf", "DejaVuSans.ttf",
                          "LiberationSans-Regular.ttf"],
          "segoeuil.ttf": ["segoeuil.ttf", "HelveticaNeue.ttc", "Helvetica.ttc", "Arial.ttf", "arial.ttf",
                           "DejaVuSans-ExtraLight.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"],
          "segoeuisl.ttf": ["segoeuisl.ttf", "segoeuil.ttf", "HelveticaNeue.ttc", "Helvetica.ttc", "Arial.ttf",
                            "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"]}
_BULUNAN = {}


def font_yolu(name):
    if name not in _BULUNAN:
        _BULUNAN[name] = None
        for aday in YERINE.get(name, [name]):
            for kok in FONT_KLASORLERI:
                if not kok.exists():
                    continue
                q = kok / aday
                if not q.exists():
                    q = next(iter(kok.rglob(aday)), None)
                if q is not None:
                    _BULUNAN[name] = q
                    break
            if _BULUNAN[name] is not None:
                break
    return _BULUNAN[name]
# (background 1, background 2, accent, text) -- tested for contrast at thumbnail size
PALETLER = [("#0E1A2B", "#1F3A5F", "#F2A65A", "#F4F1EA"), ("#111111", "#2B2B2B", "#C6F432", "#F5F5F5"),
            ("#F1E9DA", "#E3D5BE", "#D9480F", "#1A1A1A"), ("#2A0F2E", "#5A1E5F", "#FF6F91", "#FCEFF2"),
            ("#0B2E2B", "#145C55", "#E9C46A", "#F1FAEE"), ("#1B1B3A", "#3A2E6E", "#7BDFF2", "#EFF7F6"),
            ("#3B0A0A", "#7A1C1C", "#F4D35E", "#FFF8E7"), ("#E8EEF2", "#C9D6DF", "#1E3D59", "#1E3D59")]


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def font(name, size, variation=None):
    yol = font_yolu(name)
    if yol is None:
        try:
            return ImageFont.load_default(size=size)
        except TypeError:                                                      # Pillow < 10.1
            print("kapak: font bulunamadi, Pillow'un kucuk yazi tipi kullaniliyor", file=sys.stderr)
            return ImageFont.load_default()
    f = ImageFont.truetype(str(yol), size)
    if variation:
        for v in (variation, variation.encode()):
            try:
                f.set_variation_by_name(v)
                break
            except Exception:
                continue
    return f


def baslik_satirlari(text, max_w, draw, start=560, min_size=150, max_lines=3):
    """the title in the largest size that fits max_w in up to max_lines lines -> (font, lines)"""
    words = text.split()
    for size in range(start, min_size - 1, -10):
        f = font("bahnschrift.ttf", size, "Bold")
        lines, cur = [], ""
        for w in words:
            t = f"{cur} {w}".strip()
            if draw.textlength(t, font=f) <= max_w:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
        lines.append(cur)
        if len(lines) <= max_lines and all(draw.textlength(l, font=f) <= max_w for l in lines):
            return f, lines
    return font("bahnschrift.ttf", min_size, "Bold"), [text]


def gren(img, rng, sigma=7.0):
    a = np.asarray(img).astype(np.float32)
    a += rng.normal(0, sigma, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def gradyan(c1, c2, aci):
    y, x = np.mgrid[0:N, 0:N] / (N - 1)
    t = np.clip(np.cos(aci) * x + np.sin(aci) * y, 0, None)
    t = (t - t.min()) / (t.max() - t.min() + 1e-9)
    a, b = np.array(rgb(c1), np.float32), np.array(rgb(c2), np.float32)
    return Image.fromarray((a + (b - a) * t[..., None]).astype(np.uint8))


def ciz(baslik, sanatci, stil=None, tohum=None):
    h = int(hashlib.sha256(f"{baslik}|{sanatci}".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(h if tohum is None else tohum)
    bg1, bg2, acc, txt = PALETLER[int(rng.integers(len(PALETLER)))]
    stil = stil or "abc"[int(rng.integers(3))]
    margin = 230
    if stil == "a":                                   # gradient, a soft accent glow, the title low
        img = gradyan(bg1, bg2, rng.uniform(0.3, 1.2))
        glow = Image.new("L", (N, N), 0)
        cx, cy, r = int(rng.uniform(1500, 2300)), int(rng.uniform(700, 1400)), int(rng.uniform(650, 950))
        ImageDraw.Draw(glow).ellipse((cx - r, cy - r, cx + r, cy + r), fill=235)
        glow = glow.filter(ImageFilter.GaussianBlur(260))
        img = Image.composite(Image.new("RGB", (N, N), rgb(acc)), img, glow)
    elif stil == "b":                                 # flat ground, one big disc and a ring
        img = Image.new("RGB", (N, N), rgb(bg1))
        d = ImageDraw.Draw(img)
        # kept above the title block (its top sits at ~1700 for two lines): white words on the accent did not read
        cx, cy, r = int(rng.uniform(1750, 2250)), int(rng.uniform(780, 920)), int(rng.uniform(600, 740))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rgb(acc))
        r2 = r + 140
        d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), outline=rgb(bg2), width=26)
    else:                                             # a type poster: bands of the palette, the title carries it
        img = Image.new("RGB", (N, N), rgb(bg2))
        d = ImageDraw.Draw(img)
        y0 = int(rng.uniform(380, 700))
        for i in range(6):
            d.rectangle((0, y0 + i * 150, N, y0 + i * 150 + 22), fill=rgb(acc if i % 2 == 0 else bg1))
    img = gren(img, rng)
    d = ImageDraw.Draw(img)
    f, lines = baslik_satirlari(baslik, N - 2 * margin, d)          # as spelled in the metadata, no case change
    asc, desc = f.getmetrics()
    lh = int((asc + desc) * 0.92)
    y = N - margin - lh * len(lines)
    for line in lines:
        d.text((margin, y), line, font=f, fill=rgb(txt))
        y += lh
    fa = font("seguisb.ttf", 112)
    x = margin
    for ch in sanatci.upper():                        # tracked letters, not inserted spaces: the name still reads as one word
        d.text((x, margin), ch, font=fa, fill=rgb(txt))
        x += d.textlength(ch, font=fa) + 40
    d.rectangle((margin, margin + 175, margin + 420, margin + 175 + 14), fill=rgb(acc if stil != "b" else txt))
    return img.convert("RGB"), {"stil": stil, "palet": [bg1, bg2, acc, txt]}


# ambient: style d, a painted landscape -- a sky in several tones with a glow on the horizon under the light, thin
# clouds lit from it, stars at night, a sun or a moon with a bloom in three widths, ridges as fractal noise fading into
# the haze (each further one lighter, mist in their valleys, the crests lit from behind), pines on the near ones,
# sometimes a lake mirroring it all with a glitter path, shafts from a low sun; then bloom, a fog bank, a vignette, a
# toning, film grain, and the words over a soft shadow. Style f is the same scene as a dream (Rüya pieces): soft focus,
# lifted blacks, a light leak, the words lower case.
# zenith, mid sky, horizon, glow, the light itself, haze, nearest ground, text, night?
MANZARA_PALETLER = {
    "gece_mavi": ("#060a19", "#15214a", "#3c4a7c", "#9db3ea", "#f4f1e6", "#4f5f92", "#05070f", "#eef2ff", True),
    "gece_mor": ("#0f0920", "#2b1d4c", "#6a4b7d", "#e6b6c6", "#fbe5d2", "#6f5487", "#0b0714", "#f7eef6", True),
    "gece_deniz": ("#03111a", "#0c3140", "#2d6c72", "#9fe1d6", "#ecfbf7", "#3a7a7c", "#021015", "#e9fbf8", True),
    "alaca": ("#171633", "#58386a", "#f0886a", "#ffc298", "#fff1dc", "#b9737f", "#150c1d", "#fff6ee", False),
    "altin": ("#241a35", "#8a4955", "#f2a65a", "#ffd08a", "#fff4da", "#c9806a", "#1d0f16", "#fff7ec", False),
    "safak": ("#5e78ad", "#a5b6d8", "#f5cdb6", "#ffe2c6", "#fff7ea", "#c9b6c8", "#2e2a44", "#ffffff", False),
    "sis": ("#1f3036", "#4b676b", "#a7bcb4", "#e5ede5", "#f6f8f3", "#93aaa3", "#101b1a", "#f2f5f1", False),
    "kis": ("#0c1c31", "#2b4c6e", "#9bc0da", "#dbeeff", "#ffffff", "#7ea2bf", "#09141f", "#f2f8ff", True),
}


def _hx(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255.0


def _ss(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def _bul(a, s):
    """a gaussian blur of a float field, wide ones done small and scaled back (the same look, a fraction of the time)"""
    if s < 0.5:
        return a
    if a.ndim == 3:
        return np.stack([_bul(a[..., c], s) for c in range(a.shape[2])], -1)
    h, w = a.shape
    f = max(1, int(s // 5))
    if f == 1:
        return gaussian_filter(a, s, truncate=3.0)
    k = Image.fromarray(a.astype(np.float32), "F").resize((max(1, w // f), max(1, h // f)), Image.BOX)
    k = gaussian_filter(np.asarray(k), s / f, truncate=3.0)
    return np.asarray(Image.fromarray(k.astype(np.float32), "F").resize((w, h), Image.BICUBIC))


def _fbm2(rng, n, olcek=(3, 6, 12, 24, 48), agirlik=None, en=1.0):
    """2D fractal noise 0..1; `en` > 1 stretches it sideways (clouds lie flat)"""
    agirlik = agirlik or [0.5 ** i for i in range(len(olcek))]
    f = np.zeros((n, n), np.float32)
    for k, w in zip(olcek, agirlik):
        g = rng.standard_normal((k + 2, int(k / en) + 3)).astype(np.float32)
        f += w * np.asarray(Image.fromarray(g, "F").resize((n, n), Image.BICUBIC))
    return (f - f.min()) / (f.max() - f.min() + 1e-9)


def _fbm1(rng, n, taban=2.5, oktav=7, puruz=0.55, yumusak=False):
    """a ridge line -1..1: octaves of random points, straight between them (peaks) or smoothed (rolling hills)"""
    x = np.linspace(0, 1, n)
    y = np.zeros(n)
    amp = 1.0
    for o in range(oktav):
        k = int(taban * 2 ** o) + 2
        v = np.interp(x * (k - 1), np.arange(k), rng.standard_normal(k))
        y += amp * v
        amp *= puruz
    if yumusak:
        y = gaussian_filter(y, n / 160)
    return y / (np.abs(y).max() + 1e-9)


def _cam(d, x0, taban, boy, rng):
    """a pine: tiers narrowing upward on a short trunk (filled polygon, for a mask)"""
    kat = int(rng.integers(4, 7))
    gen = boy * rng.uniform(0.26, 0.36)
    pts_l, pts_r = [], []
    for i in range(kat + 1):
        y = taban - boy * (0.12 + 0.88 * i / kat)
        w = gen * (1 - i / kat) ** 0.9
        pts_l.append((x0 - w, y + boy * 0.05)); pts_l.append((x0 - w * 0.45, y))
        pts_r.append((x0 + w, y + boy * 0.05)); pts_r.append((x0 + w * 0.45, y))
    tepe = (x0, taban - boy)
    d.polygon([(x0 - boy * 0.03, taban)] + pts_l + [tepe] + pts_r[::-1] + [(x0 + boy * 0.03, taban)], fill=255)


def _metin(img, n, baslik, sanatci, txt, ruya, rng):
    """the words: the title large and light with a soft shadow under it, the artist small, tracked, over a hairline"""
    W = img.size[0]
    s = W / 3000
    golge = Image.new("L", img.size, 0); gd = ImageDraw.Draw(golge)
    yazi = Image.new("L", img.size, 0); yd = ImageDraw.Draw(yazi)
    margin = int(230 * s)
    if ruya:                                                                      # lower case, centred, quiet
        f = font("segoeuil.ttf", int(190 * s))
        bas = baslik
        iz = f.size * 0.06
        while _gen(yd, bas, f, iz) > W - 2 * margin and f.size > 90 * s:
            f = font("segoeuil.ttf", f.size - int(8 * s)); iz = f.size * 0.06
        w = _gen(yd, bas, f, iz)
        y = int(W - margin - f.size * 1.1)
        _yaz(yd, ((W - w) / 2, y), bas, f, iz); _yaz(gd, ((W - w) / 2, y), bas, f, iz)
        fa = font("segoeuil.ttf", int(70 * s))
        ad = sanatci.lower(); iza = fa.size * 0.5
        wa = _gen(yd, ad, fa, iza)
        _yaz(yd, ((W - wa) / 2, margin * 0.9), ad, fa, iza); _yaz(gd, ((W - wa) / 2, margin * 0.9), ad, fa, iza)
    else:
        f = font("segoeuisl.ttf", int(250 * s))
        while yd.textlength(baslik, font=f) > W - 2 * margin and f.size > 150 * s:
            f = font("segoeuisl.ttf", f.size - int(8 * s))
        satirlar = [baslik]
        if yd.textlength(baslik, font=f) > W - 2 * margin:                     # two lines, split near the middle
            k = baslik.split(); m = max(1, len(k) // 2)
            satirlar = [" ".join(k[:m]), " ".join(k[m:])]
            while max(yd.textlength(x, font=f) for x in satirlar) > W - 2 * margin and f.size > 90 * s:
                f = font("segoeuisl.ttf", f.size - int(8 * s))
        asc, desc = f.getmetrics(); lh = int((asc + desc) * 0.98)
        y = W - margin - lh * len(satirlar)
        for sat in satirlar:
            yd.text((margin, y), sat, font=f, fill=255); gd.text((margin, y), sat, font=f, fill=255); y += lh
        fa = font("seguisb.ttf", int(78 * s))
        ad = sanatci.upper(); iza = fa.size * 0.42
        _yaz(yd, (margin, margin), ad, fa, iza); _yaz(gd, (margin, margin), ad, fa, iza)
        cy = int(margin + fa.size * 1.55)
        yd.rectangle((margin, cy, margin + int(220 * s), cy + max(2, int(5 * s))), fill=150)
    a = np.asarray(img).astype(np.float32) / 255.0
    g = _bul(np.asarray(golge).astype(np.float32) / 255.0, 16 * s) * 0.5
    a = a * (1 - g[..., None] * 0.85)
    t = np.asarray(yazi).astype(np.float32) / 255.0 * 0.95
    a = a * (1 - t[..., None]) + _hx(txt) * t[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def _gen(d, s, f, iz):
    return sum(d.textlength(ch, font=f) for ch in s) + iz * max(0, len(s) - 1)


def _yaz(d, xy, s, f, iz):
    x, y = xy
    for ch in s:
        d.text((x, y), ch, font=f, fill=255)
        x += d.textlength(ch, font=f) + iz


def ciz_manzara(baslik, sanatci, tohum=None, ruya=False, n=3000, palet=None, sahne=None, metin=True):
    h = int(hashlib.sha256(f"{baslik}|{sanatci}|manzara".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(h if tohum is None else tohum)
    if isinstance(palet, (tuple, list)):                                         # a palette of its own (film covers)
        ad, deger = "ozel", tuple(palet)
    else:
        ad = palet or list(MANZARA_PALETLER)[int(rng.integers(len(MANZARA_PALETLER)))]
        deger = MANZARA_PALETLER[ad]
    zen, ort, ufk, isil, isik, pus, yakin, txt, gece = deger
    zen, ort, ufk, isil, isik, pus, yakin = map(_hx, (zen, ort, ufk, isil, isik, pus, yakin))
    sahne = sahne or ["dag", "dag", "gol", "orman"][int(rng.integers(4))]
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    yh = n * rng.uniform(0.56, 0.64)                                              # the horizon
    lx, ly = n * rng.uniform(0.3, 0.7), yh - n * rng.uniform(0.12, 0.3)          # the light
    r = n * rng.uniform(0.045, 0.07)

    # the sky: zenith -> mid -> horizon, warmer and brighter under the light
    t = np.clip(yy / yh, 0, 1)
    gok = zen + (ort - zen) * _ss(0.0, 0.6, t)[..., None]
    gok = gok + (ufk - gok) * (_ss(0.35, 1.0, t) ** 1.4)[..., None]
    ust = np.exp(-((xx - lx) / (0.33 * n)) ** 2) * _ss(0.25, 1.0, t)
    gok = gok + (isil - gok) * (0.42 * ust)[..., None]
    a = gok

    # stars (night): many faint, a few bright, thinning toward the horizon and near the moon
    if gece:
        k = int(6500 * (n / 3000) ** 2)
        sy, sx = rng.integers(0, int(yh), k), rng.integers(0, n, k)
        keep = rng.random(k) < (1 - sy / yh) ** 1.3
        dmoon = np.hypot(sx - lx, sy - ly) / (r * 6)
        keep &= rng.random(k) < np.clip(dmoon - 0.3, 0, 1)
        sy, sx = sy[keep], sx[keep]
        br = np.clip(rng.pareto(2.6, len(sy)) * 0.22 + 0.12, 0, 1)
        yil = np.zeros((n, n), np.float32); yil[sy, sx] = br
        yil = np.maximum(yil, _bul(yil, 1.0) * 3.0)
        top = np.argsort(br)[-12:]
        for i in top:
            yil[max(0, sy[i] - 1):sy[i] + 2, max(0, sx[i] - 1):sx[i] + 2] = np.maximum(yil[max(0, sy[i] - 1):sy[i] + 2, max(0, sx[i] - 1):sx[i] + 2], br[i])
        yil = np.maximum(yil, _bul(yil, 6 * n / 3000) * 6)
        a = a + (1 - a) * np.clip(yil, 0, 1)[..., None] * 0.9

    # clouds: flat fractal wisps in a band or two, lit on the side toward the light
    bulut = _fbm2(rng, n, (2, 4, 8, 16, 32, 64), en=rng.uniform(3.0, 5.0))
    kat = np.zeros((n, n), np.float32)
    for _ in range(int(rng.integers(1, 3))):
        by, bw = n * rng.uniform(0.1, 0.45), n * rng.uniform(0.07, 0.14)
        kat = np.maximum(kat, np.exp(-((yy - by) / bw) ** 2))
    yog = _ss(0.46, 0.8, bulut) * kat * rng.uniform(0.4, 0.7)
    yak = np.exp(-np.hypot(xx - lx, yy - ly) / (0.45 * n))
    bc = gok * 0.85 + isil * 0.15
    bc = bc + (isil - bc) * (0.65 * yak)[..., None]
    a = a + (bc - a) * yog[..., None]

    # the light: a disc (the moon with a faint mottling, the sun darker at its rim), a bloom in three widths
    d = np.hypot(xx - lx, yy - ly)
    disk = np.clip((r - d) / 2.0 + 0.5, 0, 1)
    if gece:
        doku = 1 - 0.1 * _ss(0.4, 0.8, _fbm2(rng, n, (24, 48, 96)))
        renk = isik[None, None] * doku[..., None]
    else:
        kenar = np.clip(1 - (d / r) ** 2, 0, 1) ** 0.25
        renk = isik[None, None] * (0.85 + 0.15 * kenar)[..., None]
    ds = np.clip(d - r, 0, None)
    hale = 0.55 * np.exp(-ds / (0.9 * r)) + 0.22 * np.exp(-ds / (3.2 * r)) + 0.1 * np.exp(-ds / (9 * r))
    a = a + (isil - a) * np.clip(hale, 0, 1)[..., None] * (0.8 if gece else 0.6)
    a = a * (1 - disk[..., None]) + renk * disk[..., None]
    a = a * (1 - yog[..., None] * 0.55 * disk[..., None]) + bc * (yog * 0.55 * disk)[..., None]   # a cloud across it

    # the ridges, far to near
    L = int(rng.integers(5, 7))
    su = sahne == "gol"
    yw = yh + n * rng.uniform(0.07, 0.11)                                        # the lake's shore, if there is one
    sol = rng.random() < 0.5
    kapsama = np.zeros((n, n), np.float32)
    for k in range(L):
        u = k / (L - 1)
        if su and k == L - 2:                                                    # the water, in front of the far ridges
            a = _gol(a, rng, n, yy, xx, yw, lx, r, isil, pus, yakin)
        if su and k >= L - 2:
            # the nearest two frame the lake: a low headland at one side each, curving down under the water
            xs = np.arange(n) / n
            e = xs if (k == L - 1) == sol else 1 - xs                          # distance from that side's edge
            H, w = (n * rng.uniform(0.2, 0.3), rng.uniform(0.35, 0.55)) if k == L - 1 else                    (n * rng.uniform(0.1, 0.16), rng.uniform(0.25, 0.4))
            f = (1 - _ss(0.0, w, e)) ** 0.8
            ust_y = n * 1.02 - H * f + _fbm1(rng, n, 4.0, 6, 0.5, yumusak=True) * n * 0.012 * f
        else:
            jag = 1 - u
            prof = _fbm1(rng, n, rng.uniform(1.6, 3.2), 8, 0.52 + 0.08 * jag, yumusak=(u > 0.7))
            base = yh - n * 0.05 + u * (n * (0.24 if not su else 0.1))
            amp = n * (0.11 * jag + 0.035)
            ust_y = base - amp * (0.5 + 0.5 * prof)
        renk_k = pus + (yakin - pus) * (u ** 0.85)
        renk_k = renk_k + (isil - renk_k) * 0.06 * (1 - u)
        ust_y = ust_y.astype(np.float32)
        maske = np.clip(yy - ust_y[None, :] + 0.5, 0, 1)
        if (sahne == "orman" and k >= L - 2) or (su and k >= L - 2) or (sahne == "dag" and k == L - 1 and rng.random() < 0.5):
            m2 = Image.new("L", (n * 2, n * 2), 0); md = ImageDraw.Draw(m2)
            x = rng.uniform(0, 8)
            while x < n:
                yi = int(min(n - 1, max(0, x)))
                boy = n * rng.uniform(0.018, 0.05) * (0.6 + 0.6 * u)
                if ust_y[yi] < n:
                    _cam(md, x * 2, (ust_y[yi] + boy * 0.25) * 2, boy * 2, rng)
                x += boy * rng.uniform(0.18, 0.55)
            agac = np.asarray(m2.resize((n, n), Image.LANCZOS)).astype(np.float32) / 255.0
            maske = np.maximum(maske, agac)
        derin = n * (0.05 + 0.06 * (1 - u))
        sisli = _ss(0.0, 1.0, (yy - ust_y[None, :]) / derin) * (0.45 * (1 - u) + 0.08)
        dolgu = renk_k + (pus - renk_k) * sisli[..., None]
        kenar_i = np.exp(-np.clip(yy - ust_y[None, :], 0, None) / (2.5 * n / 3000)) * maske
        isikli = (np.exp(-((xx - lx) / (0.38 * n)) ** 2) * (0.55 - 0.35 * u)) * kenar_i
        dolgu = dolgu + (isil - dolgu) * np.clip(isikli, 0, 1)[..., None]
        a = a * (1 - maske[..., None]) + dolgu * maske[..., None]
        kapsama = np.maximum(kapsama, maske)
        if k < L - 1:                                                            # a mist bank behind the next one
            sis_y = ust_y.mean() + n * 0.03
            sis = np.exp(-((yy - sis_y) / (n * 0.035)) ** 2) * 0.22 * (1 - u)
            a = a + (pus - a) * sis[..., None]

    if su:
        kapsama = np.maximum(kapsama, (yy >= yw).astype(np.float32))
    if not gece:                                                                  # shafts of light from a low sun
        a = _huzme(a, kapsama, lx, ly, n, guc=0.35 * _ss(0.3, 0.05, (yh - ly) / n) + 0.12)

    # post: bloom, a fog bank on the horizon, a vignette, the toning, grain
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    esik = max(0.62, float(np.percentile(lum, 97)))
    parlak = np.clip(lum - esik, 0, None)[..., None] * a
    a = a + _bul(parlak, n * 0.012) * 0.55 + _bul(parlak, n * 0.04) * 0.35
    sis = np.exp(-((yy - (yh + n * 0.02)) / (n * 0.05)) ** 2) * 0.12
    a = a + (pus - a) * sis[..., None]
    if ruya:                                                                      # a dream: soft focus, lifted blacks, a light leak
        a = a * 0.55 + _bul(a, n * 0.006) * 0.45
        a = a * 0.9 + 0.06
        sizinti = np.exp(-(((xx - n * rng.choice([0.05, 0.95])) / (n * 0.35)) ** 2 + ((yy - n * 0.2) / (n * 0.5)) ** 2))
        a = a + (isil - a) * (0.22 * sizinti)[..., None]
    rr = np.hypot((xx - n / 2) / (n / 2), (yy - n / 2) / (n / 2))
    a = a * (1 - 0.32 * _ss(0.55, 1.35, rr) ** 1.2)[..., None]
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    a = a + (yakin * 1.6 - a) * (0.05 * (1 - lum))[..., None] + (isil - a) * (0.04 * lum)[..., None]
    gr = rng.normal(0, 1, (n, n)).astype(np.float32)
    gr = gr * 0.022 * (0.4 + 0.8 * np.sqrt(np.clip(lum, 0, 1))) + _bul(rng.normal(0, 1, (n, n)).astype(np.float32), 1.2) * 0.02
    a = a + gr[..., None]
    img = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    if metin:                                                                    # a playlist cover leaves the words out
        img = _metin(img, n, baslik, sanatci, txt, ruya, rng)
    return img, {"stil": "f" if ruya else "d", "palet": ad, "sahne": sahne, "yazi_rengi": txt}


def _huzme(a, kapsama, lx, ly, n, guc=0.3):
    """crepuscular rays: the open sky near the sun smeared toward it (a zoom blur about the light, done at a quarter
    size), added back -- shafts where the ridges break the light"""
    m = n // 4
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    kaynak = a * ((1 - kapsama) * np.exp(-np.hypot(xx - lx, yy - ly) / (0.22 * n)))[..., None]
    k = Image.fromarray((np.clip(kaynak, 0, 1) * 255).astype(np.uint8)).resize((m, m), Image.BILINEAR)
    cx, cy = lx / 4, ly / 4
    top = np.zeros((m, m, 3), np.float32)
    olcekler = np.linspace(1.0, 0.55, 28)
    for s_ in olcekler:                                                          # sample p at c + (p - c) * s
        t = k.transform((m, m), Image.AFFINE, (s_, 0, cx * (1 - s_), 0, s_, cy * (1 - s_)), Image.BILINEAR)
        top += np.asarray(t).astype(np.float32) / 255.0
    top /= len(olcekler)
    top = np.asarray(Image.fromarray((np.clip(top, 0, 1) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)).astype(np.float32) / 255.0
    return a + (1 - a) * np.clip(top * guc * 2.2, 0, 1)


def _gol(a, rng, n, yy, xx, yw, lx, r, isil, pus, yakin):
    """a still lake from the shore down: the scene above mirrored, rippled sideways (more toward the viewer), darker
    and softer, tinted by the ground; a glitter path under the light; a pale line where the water meets the land"""
    dalga = np.clip((yy - yw) / n, 0, None)
    sy = np.clip(2 * yw - yy, 0, n - 1).astype(int)
    ripple = n * 0.003 * np.sin(yy * (0.35 + 0.5 * dalga) + 5 * _fbm2(rng, n, (6, 12, 24))) * (0.3 + 6 * dalga)
    sx = np.clip(xx + ripple, 0, n - 1).astype(int)
    yans = _bul(a[sy, sx], 1.2 * n / 3000)
    fres = (0.8 - 0.42 * _ss(0.0, 0.3, dalga))[..., None]                         # less reflection toward the viewer
    yans = yans * fres + yakin * (1 - fres) * 0.9
    gen = r * (0.7 + 5 * dalga)
    yol = np.exp(-((xx - lx) / gen) ** 2) * (1 - 0.8 * _ss(0.1, 0.28, dalga))     # fades before the title
    parilti = _ss(0.6, 0.75, _fbm2(rng, n, (60, 220, 500), en=10.0)) * yol
    yans = yans + (isil - yans) * np.clip(parilti * 0.85 + yol * 0.12, 0, 1)[..., None]
    su_m = np.clip(yy - yw + 0.5, 0, 1)[..., None]
    a = a * (1 - su_m) + yans * su_m
    kiyi = np.exp(-np.abs(yy - yw) / (2.0 * n / 3000))[..., None] * 0.45
    return a + (pus - a) * kiyi


def ciz_ambient(baslik, sanatci, tohum=None):
    """style d, for an ambient piece: a painted landscape (ciz_manzara)"""
    return ciz_manzara(baslik, sanatci, tohum)


def ciz_liste_kapagi(ad, tohum=None, n=640, yazi=False):
    """a playlist's cover (Playlist Studio): the painted landscape of style d with no artist line -- the playlist is
    not a release of anyone's. Drawn at twice the size and scaled down (a 640 px landscape keeps its detail); the
    playlist's name, small and centred low, only when `yazi` (Spotify shows the name beside the cover anyway)"""
    img, info = ciz_manzara(ad or "liste", "", tohum, n=2 * n, metin=False)
    if yazi and str(ad or "").strip():
        rng = np.random.default_rng(0)
        img = _metin(img, 2 * n, str(ad).strip(), "", info["yazi_rengi"], True, rng)
    return img.resize((n, n), Image.LANCZOS), {**info, "stil": "liste"}


def ciz_ruya(baslik, sanatci, tohum=None):
    """style f, for a Rüya / Dreamscape piece: the landscape as a dream"""
    return ciz_manzara(baslik, sanatci, tohum, ruya=True)


# lost in space (2026-10-25): (space top, space bottom, nebula 1, nebula 2, the atmosphere's glow, text)
UZAY_PALETLER = [("#04050D", "#11183A", "#5B3F8C", "#1F6F8B", "#8FD3FF", "#EAF0FF"),
                 ("#02070A", "#0C2830", "#2E7D7A", "#7A4F96", "#9BF2E4", "#E8F6F5"),
                 ("#08040E", "#261033", "#A8466B", "#43398A", "#FFB3C8", "#F8EEF4"),
                 ("#030609", "#18212C", "#B08D57", "#35587A", "#FFD9A0", "#F1EDE4")]


def _bulut(rng, olcekler=(6, 14, 34, 80), agirlik=(1.0, 0.6, 0.35, 0.2)):
    """a cloudy field in 0..1 at N x N: random noise at a few scales, each upsampled smooth and summed (cheap fBm)"""
    f = np.zeros((N, N), np.float32)
    for k, w in zip(olcekler, agirlik):
        z = Image.fromarray(((rng.standard_normal((k, k)) * 40) + 128).clip(0, 255).astype(np.uint8))
        z = z.resize((N, N), Image.BICUBIC).filter(ImageFilter.GaussianBlur(N / k * 0.45))   # no blocks of the grid
        f += w * (np.asarray(z).astype(np.float32) / 255.0 - 0.5)
    f = (f - f.min()) / (f.max() - f.min() + 1e-9)
    return f


def ciz_uzay(baslik, sanatci, tohum=None):
    """style e, for a lost-in-space piece: deep space darkening upward, two nebula colours drifting through it, a field
    of stars (a few bright ones with a soft glow), and a planet's dark rim low in the frame with its atmosphere lit
    along the curve; the title sits on the planet's night side, the artist small at the top"""
    h = int(hashlib.sha256(f"{baslik}|{sanatci}|uzay".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(h if tohum is None else tohum)
    top, bot, n1, n2, atm, txt = UZAY_PALETLER[int(rng.integers(len(UZAY_PALETLER)))]
    a = np.asarray(gradyan(top, bot, np.pi / 2 + rng.uniform(-0.25, 0.25))).astype(np.float32)
    for c, guc in ((n1, 0.55), (n2, 0.45)):                                      # nebulae: soft clouds, mostly thin
        m = np.clip((_bulut(rng) - rng.uniform(0.45, 0.6)) * 2.2, 0, 1) ** 1.6 * guc
        a = a * (1 - m[..., None]) + np.array(rgb(c), np.float32) * m[..., None]
    k = 5200                                                                     # stars: many faint, few bright
    ys, xs = rng.integers(0, N, k), rng.integers(0, N, k)
    br = np.clip(rng.pareto(2.2, k) * 0.25 + 0.15, 0, 1)
    yildiz = np.zeros((N, N), np.float32)
    yildiz[ys, xs] = br
    yildiz = np.maximum(yildiz, np.asarray(Image.fromarray((yildiz * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) / 255.0 * 0.6)
    parlak = np.argsort(br)[-14:]                                                # the brightest get a glow
    hale = Image.new("L", (N, N), 0); dh = ImageDraw.Draw(hale)
    for i in parlak:
        r = int(6 + 10 * br[i]); dh.ellipse((xs[i] - r, ys[i] - r, xs[i] + r, ys[i] + r), fill=int(200 * br[i]))
    yildiz = np.maximum(yildiz, np.asarray(hale.filter(ImageFilter.GaussianBlur(14))) / 255.0)
    a = a + (255 - a) * yildiz[..., None] * 0.95
    # the planet: a huge disc whose top edge crosses the lower third, its rim lit by the atmosphere -- flat and high
    # enough that the title sits wholly on its night side (a rim through the words did not read)
    R = rng.uniform(3600, 5200); cx = N / 2 + rng.uniform(-500, 500); cy = N + R - rng.uniform(980, 1150)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) - R                               # < 0 inside the planet
    ic = np.clip(-d / 6.0, 0, 1)
    gece = np.array(rgb(top), np.float32) * 0.55
    doku = (_bulut(rng, (10, 40, 120), (1.0, 0.5, 0.3)) - 0.5) * 18            # a hint of cloud bands on the night side
    a = a * (1 - ic[..., None]) + (gece + doku[..., None]) * ic[..., None]
    isik = np.exp(-np.abs(d) / 9.0) * 0.9 + np.exp(-np.clip(d, 0, None) / 90.0) * 0.35 * (d >= 0)
    isik *= np.clip(1.0 - (yy - (cy - R)) / 900.0, 0.15, 1.0)                    # brightest at the top of the curve
    a = a + (np.array(rgb(atm), np.float32) - a) * np.clip(isik, 0, 1)[..., None]
    img = gren(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), rng, sigma=4.0)
    d2 = ImageDraw.Draw(img)
    margin = 230
    ft = font("segoeuil.ttf", 280)
    while d2.textlength(baslik, font=ft) > N - 2 * margin and ft.size > 120:
        ft = font("segoeuil.ttf", ft.size - 10)
    lines = [baslik] if d2.textlength(baslik, font=ft) <= N - 2 * margin else baslik_satirlari(baslik, N - 2 * margin, d2, 260, 120, 2)[1]
    asc, desc = ft.getmetrics(); lh = int((asc + desc) * 0.95)
    y = N - margin - lh * len(lines)
    for line in lines:
        d2.text((margin, y), line, font=ft, fill=rgb(txt))
        y += lh
    fa = font("seguisb.ttf", 92)
    x = margin
    for ch in sanatci.upper():
        d2.text((x, margin), ch, font=fa, fill=rgb(txt))
        x += d2.textlength(ch, font=fa) + 34
    return img.convert("RGB"), {"stil": "e", "palet": [top, bot, n1, n2, atm, txt]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baslik", required=True); ap.add_argument("--sanatci", required=True)
    ap.add_argument("--cikti", required=True); ap.add_argument("--stil", choices=["a", "b", "c", "d", "e", "f"])
    ap.add_argument("--tohum", type=int)
    a = ap.parse_args()
    cizer = {"d": ciz_ambient, "e": ciz_uzay, "f": ciz_ruya}.get(a.stil)
    img, info = cizer(a.baslik, a.sanatci, a.tohum) if cizer else ciz(a.baslik, a.sanatci, a.stil, a.tohum)
    Path(a.cikti).parent.mkdir(parents=True, exist_ok=True)
    img.save(a.cikti, "JPEG", quality=95, subsampling=0)
    print(f"{a.cikti} 3000x3000 stil {info['stil']} palet {info['palet']}")


if __name__ == "__main__":
    main()
