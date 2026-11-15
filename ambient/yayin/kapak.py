"""An original 3000x3000 cover for a release: drawn here, no outside image.

Store art must be yours to use -- pictures found online belong to their makers, so the release package draws its own: a palette, simple geometry and a print grain picked by a seed taken from the
title and the artist, so the same release always gets the same cover. The only words on it are the release title and
the artist name, exactly as in the metadata (the stores reject other text, logos, URLs).
    python ambient/yayin/kapak.py --baslik "TITLE" --sanatci "ARTIST" --cikti kapak.jpg [--stil a|b|c|d|e]
Fonts: Bahnschrift / Segoe UI on Windows; on other systems the nearest found (Helvetica / Arial / DejaVu / Liberation),
else Pillow's own.
"""
import sys
import argparse
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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
                           "DejaVuSans-ExtraLight.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"]}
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


# ambient (2026-10-23): (sky top, sky bottom / haze, glow, text) -- muted, calm; the last two are light grounds
AMBIENT_PALETLER = [("#0F1B2D", "#3B4E73", "#F3D9B1", "#EEF1F6"), ("#1D2B2A", "#4F6D68", "#E9E3C9", "#F2F2EC"),
                    ("#2B2238", "#7A5C7E", "#F6C9A9", "#F7F1F4"), ("#101418", "#2E3A44", "#BFD7EA", "#E8EEF2"),
                    ("#DCE3E8", "#A9B8C4", "#FFFFFF", "#22313F"), ("#F0E6D8", "#C9B49B", "#FFF8EE", "#3A2E25")]


def ciz_ambient(baslik, sanatci, tohum=None):
    """style d, for an ambient piece: a sky in two tones, a hazy glow (a low sun or a moon), three far ridges or swells
    fading into the haze (each further one lighter: air between them), print grain; a light title, the artist small"""
    h = int(hashlib.sha256(f"{baslik}|{sanatci}|ambient".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(h if tohum is None else tohum)
    top, bot, glow_c, txt = AMBIENT_PALETLER[int(rng.integers(len(AMBIENT_PALETLER)))]
    img = gradyan(top, bot, np.pi / 2 + rng.uniform(-0.15, 0.15))             # vertical: the sky darkens upward
    glow = Image.new("L", (N, N), 0)
    cx, cy, r = int(rng.uniform(900, 2100)), int(rng.uniform(900, 1400)), int(rng.uniform(260, 420))
    ImageDraw.Draw(glow).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    halo = glow.filter(ImageFilter.GaussianBlur(r * 0.9)).point(lambda v: int(v * 0.55))
    core = glow.filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.85))
    img = Image.composite(Image.new("RGB", (N, N), rgb(glow_c)), img, Image.fromarray(np.maximum(np.asarray(halo), np.asarray(core))))
    a, b = np.array(rgb(top), np.float32), np.array(rgb(bot), np.float32)
    x = np.arange(N) / N
    for k in range(3):                                                         # far to near: higher, lighter, softer
        base = 1750 + k * 260 + rng.uniform(-60, 60)
        amp = 70 + 55 * k
        prof = base + sum(amp / (j + 1) * np.sin(2 * np.pi * (j + 1) * (x * rng.uniform(0.6, 1.4)) + rng.uniform(0, 6.3))
                          for j in range(4))
        if np.mean(a) < 128:                                                   # a dark sky: nearer = darker (toward its top)
            c = (b + (a - b) * (0.25 + 0.25 * k)).clip(0, 255)
        else:                                                                   # a light, hazy one: nearer = toward the ink
            c = (b + (np.array(rgb(txt), np.float32) - b) * (0.06 + 0.11 * k)).clip(0, 255)
        mask = Image.new("L", (N, N), 0)
        poly = [(0, N)] + [(int(i * N / 300), int(prof[min(N - 1, int(i * N / 300))])) for i in range(301)] + [(N, N)]
        ImageDraw.Draw(mask).polygon(poly, fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(10 - 3 * k))
        img = Image.composite(Image.new("RGB", (N, N), tuple(int(v) for v in c)), img, mask)
    img = gren(img, rng, sigma=6.0)
    d = ImageDraw.Draw(img)
    margin = 230
    ft = font("segoeuil.ttf", 300)
    while d.textlength(baslik, font=ft) > N - 2 * margin and ft.size > 120:
        ft = font("segoeuil.ttf", ft.size - 10)
    lines = [baslik] if d.textlength(baslik, font=ft) <= N - 2 * margin else baslik_satirlari(baslik, N - 2 * margin, d, 260, 120, 2)[1]
    asc, desc = ft.getmetrics(); lh = int((asc + desc) * 0.95)
    y = N - margin - lh * len(lines)
    for line in lines:
        d.text((margin, y), line, font=ft, fill=rgb(txt))
        y += lh
    fa = font("seguisb.ttf", 92)
    xx = margin
    for ch in sanatci.upper():
        d.text((xx, margin), ch, font=fa, fill=rgb(txt))
        xx += d.textlength(ch, font=fa) + 34
    return img.convert("RGB"), {"stil": "d", "palet": [top, bot, glow_c, txt]}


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
    ap.add_argument("--cikti", required=True); ap.add_argument("--stil", choices=["a", "b", "c", "d", "e"])
    ap.add_argument("--tohum", type=int)
    a = ap.parse_args()
    img, info = ciz_ambient(a.baslik, a.sanatci, a.tohum) if a.stil == "d" else ciz_uzay(a.baslik, a.sanatci, a.tohum) \
        if a.stil == "e" else ciz(a.baslik, a.sanatci, a.stil, a.tohum)
    Path(a.cikti).parent.mkdir(parents=True, exist_ok=True)
    img.save(a.cikti, "JPEG", quality=95, subsampling=0)
    print(f"{a.cikti} 3000x3000 stil {info['stil']} palet {info['palet']}")


if __name__ == "__main__":
    main()
