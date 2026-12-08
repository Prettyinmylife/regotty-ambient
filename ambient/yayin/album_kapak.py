"""A release cover in the dream-film look, made to read as an ALBUM cover (style g of the release package): drawn here
from numbers -- no outside image, no AI, no logo -- 3000x3000 as RouteNote asks.

The picture is the playlist covers' (film_kapak.py, used as it is, never changed): a lake at the blue hour, an alien
sky or the sea, often a figure seen from behind glowing like an overexposed print, then film grain and an old lens.
What makes it an album cover rather than a playlist tile is everything around the picture:
  - "baski" (most often): the photograph as a print on paper -- cream or matte black, with its own fine grain and a
    soft shadow under the print -- the album title and the artist typed below it like a caption;
  - "tam": the photograph to the edges, the artist small at the top, the title small at the bottom.
Only the album title and the artist's name are written (the stores take no other words on a cover), in fine type:
an italic serif (Sitka Banner) for the title, a light sans spaced wide for the artist. The picture is drawn at 1800
px, grained there (film grain a little coarser than a pixel) and enlarged; the paper, the shadow and the words are
drawn at the full 3000 px, so they stay sharp. The same title, artist, type and seed give the same cover.
    python ambient/yayin/album_kapak.py --baslik "Moonlit Shadows & Dreams" --sanatci "Artist" --tema uyku --cikti kapak.jpg
"""
import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import film_kapak as fk  # noqa: E402

N = 3000
SAHNE = 1800                                                       # the picture's own size before it is enlarged
# papers: (paper, its darker edge, title ink, artist ink, the shadow's strength)
KAGITLAR = {"krem": ("#ece6d9", "#d9d1c1", "#1d1f24", "#5f6068", 0.32),
            "siyah": ("#101114", "#08090b", "#ece8df", "#a6a29a", 0.6)}
DUZENLER = ("baski", "baski", "tam")


def _sahne(tema, rng, boyut):
    """the film picture (film_kapak's own scene, figure, lens and grain) -> RGB image boyut x boyut, info"""
    ton = fk.TEMA_TON[tema][int(rng.integers(len(fk.TEMA_TON[tema])))]
    sahne = fk.SAHNELER[tema][int(rng.integers(len(fk.SAHNELER[tema])))]
    ozne = fk.OZNELER[int(rng.integers(len(fk.OZNELER)))]
    W = min(SAHNE, boyut)                                          # 1800 for a 3000 cover; a small one smaller
    a, ufuk, isik = fk.SAHNE_CIZ[sahne](W, rng, ton, ozne)
    a, rr, yy, xx = fk._film(a, rng, W, ufuk, tema, ton, ozne)
    if ozne != "yok":
        a = fk._parlat(a, fk._figur(W, rng, ozne, ufuk, isik), fk._hx(fk.TONLAR[ton][2]), W)
    a = fk._tonla(a, rng, ton, rr, yy, xx, W)
    img = fk._toz(fk._u8(a), rng, W, 0.05)                         # grain and dust at the picture's own size
    if boyut != W:
        img = img.resize((boyut, boyut), Image.LANCZOS)
    return img, {"ton": ton, "sahne": sahne, "ozne": ozne}


def _kagit(S, renk, kenar, rng):
    """paper: its colour, a fine tooth, faint blotches, a little darker toward the edges"""
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S
    a = np.array(fk._hx(renk), np.float32)[None, None] * np.ones((S, S, 1), np.float32)
    kn = np.array(fk._hx(kenar), np.float32)
    rr = np.hypot(x - 0.5, y - 0.5) / 0.7
    a = a + (kn - a) * (np.clip(rr, 0, 1) ** 2.2 * 0.55)[..., None]
    k = 64                                                            # blotches: noise drawn small, blown up
    leke = np.asarray(Image.fromarray(((rng.standard_normal((k, k)) * 40) + 128).clip(0, 255).astype(np.uint8))
                      .resize((S, S), Image.BICUBIC).filter(ImageFilter.GaussianBlur(S / 50)), np.float32) / 255 - 0.5
    a = a * (1 + leke[..., None] * 0.05)
    dis = gaussian_filter(rng.standard_normal((S, S)).astype(np.float32), 0.8)
    a = a + (dis / (dis.std() + 1e-9) * 0.012)[..., None]
    return a


def _yaz(m, xy, s, f, iz=0.0, hiza="sol"):
    """text on a mask, tracked; `hiza` sol / sag / orta at x"""
    d = ImageDraw.Draw(m)
    w = fk._genislik(d, s, f, iz) if iz else d.textlength(s, font=f)
    x, y = xy
    x = x - w if hiza == "sag" else x - w / 2 if hiza == "orta" else x
    if iz:
        fk._aralikli(d, x, y, s, f, iz)
    else:
        d.text((x, y), s, font=f, fill=255)
    return w


def _sigdir(d, s, adaylar, boy, en, iz_orani=0.0, alt=0.5):
    """the largest size up to `boy` at which `s` fits `en` -> font"""
    f = fk._font(adaylar, int(boy))
    while (fk._genislik(d, s, f, iz_orani * f.size) if iz_orani else d.textlength(s, font=f)) > en and f.size > boy * alt:
        f = fk._font(adaylar, int(f.size * 0.95))
    return f


def ciz_album_kapagi(baslik, sanatci, tema="ambient", tohum=None, n=N, duzen=None, kagit=None):
    """the cover -> (an n x n RGB image, info). `duzen` baski / tam and `kagit` krem / siyah, else by the seed"""
    tema = tema if tema in fk.SAHNELER else "ambient"
    baslik, sanatci = " ".join(str(baslik).split()), " ".join(str(sanatci).split())
    h = int(hashlib.sha256(f"{baslik}|{sanatci}|album".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(h if tohum is None else int(tohum) % (2 ** 32))
    duzen = duzen or DUZENLER[int(rng.integers(len(DUZENLER)))]
    S = n
    if duzen == "baski":
        kagit = kagit or ("siyah" if rng.random() < 0.45 else "krem")
        renk, kenar, murekkep, ikincil, golge_guc = KAGITLAR[kagit]
        foto = int(round(S * 0.74))
        x0, y0 = (S - foto) // 2, int(round(S * 0.085))
        resim, info = _sahne(tema, rng, foto)
        a = _kagit(S, renk, kenar, rng)
        golge = np.zeros((S, S), np.float32)                          # the print lifts off the paper a little
        golge[y0 + int(S * 0.006):y0 + foto + int(S * 0.012), x0 + int(S * 0.002):x0 + foto + int(S * 0.004)] = 1
        golge = gaussian_filter(golge, S * 0.009) * golge_guc
        a = a * (1 - golge[..., None])
        a[y0:y0 + foto, x0:x0 + foto] = fk._f(resim)
        img = fk._u8(a)
        m = Image.new("L", (S, S), 0)
        d = ImageDraw.Draw(m)
        alt = y0 + foto + S * 0.045                                     # the caption under the print
        ft = _sigdir(d, baslik, fk.SERIF_ITALIK, S * 0.052, foto * 0.66)
        fs = _sigdir(d, sanatci.upper(), fk.YARI, S * 0.019, foto * 0.3, iz_orani=0.35)
        _yaz(m, (x0, alt), baslik, ft)
        asc, _ = ft.getmetrics()
        _yaz(m, (x0 + foto, alt + asc - fs.getmetrics()[0] - S * 0.004), sanatci.upper(), fs, 0.35 * fs.size, "sag")
        # two inks: the title's and the artist's
        ms = Image.new("L", (S, S), 0)
        _yaz(ms, (x0 + foto, alt + asc - fs.getmetrics()[0] - S * 0.004), sanatci.upper(), fs, 0.35 * fs.size, "sag")
        mt = np.asarray(m, np.float32) / 255 - np.asarray(ms, np.float32) / 255
        a = fk._f(img)
        for mask, ink in ((np.clip(mt, 0, 1), murekkep), (np.asarray(ms, np.float32) / 255, ikincil)):
            a = a * (1 - mask[..., None] * 0.95) + np.array(fk._hx(ink), np.float32) * (mask[..., None] * 0.95)
        img = fk._u8(a)
        info.update(kagit=kagit)
    else:
        img, info = _sahne(tema, rng, S)
        m = Image.new("L", (S, S), 0)
        d = ImageDraw.Draw(m)
        fs = _sigdir(d, sanatci.upper(), fk.YARI, S * 0.02, S * 0.7, iz_orani=0.45)
        ft = _sigdir(d, baslik, fk.SERIF_ITALIK, S * 0.055, S * 0.8)
        _yaz(m, (S / 2, S * 0.07), sanatci.upper(), fs, 0.45 * fs.size, "orta")
        asc, desc = ft.getmetrics()
        if info["ozne"] == "yakin":                                    # a close figure fills the bottom: both on top
            _yaz(m, (S / 2, S * 0.07 + fs.size * 2.2), baslik, ft, 0, "orta")
        else:
            _yaz(m, (S / 2, S * 0.92 - asc - desc), baslik, ft, 0, "orta")
        maske = np.asarray(m, np.float32) / 255
        a = fk._f(img)
        ust = float((a[: int(S * 0.13)] @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean())
        alt = float((a[int(S * 0.85):] @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean())
        for bolge, lum in ((slice(0, S // 2), ust), (slice(S // 2, S), alt)):
            mk = np.zeros_like(maske); mk[bolge] = maske[bolge]
            if lum > 0.6:
                ink = np.array(fk._hx("#11151f"), np.float32)
            else:
                ink = np.array(fk._hx("#f4f3ef"), np.float32)
                a = a * (1 - (gaussian_filter(mk, S * 0.004) * 0.35)[..., None])            # a faint shadow
                a = 1 - (1 - a) * (1 - (gaussian_filter(mk, S * 0.01) * 0.35)[..., None] * ink)   # a glow
            a = a * (1 - mk[..., None] * 0.95) + ink * (mk[..., None] * 0.95)
        img = fk._u8(a)
    return img.convert("RGB"), {"stil": "g", "duzen": duzen, "tema": tema, **info}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baslik", required=True); ap.add_argument("--sanatci", required=True)
    ap.add_argument("--tema", default="ambient", choices=sorted(fk.SAHNELER)); ap.add_argument("--tohum", type=int)
    ap.add_argument("--duzen", choices=["baski", "tam"]); ap.add_argument("--kagit", choices=sorted(KAGITLAR))
    ap.add_argument("--boyut", type=int, default=N); ap.add_argument("--cikti", required=True)
    a = ap.parse_args()
    img, info = ciz_album_kapagi(a.baslik, a.sanatci, a.tema, a.tohum, a.boyut, a.duzen, a.kagit)
    Path(a.cikti).parent.mkdir(parents=True, exist_ok=True)
    img.save(a.cikti, "JPEG", quality=95, subsampling=0)
    print(f"{a.cikti} {a.boyut}x{a.boyut} {info}")


if __name__ == "__main__":
    main()
