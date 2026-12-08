"""The three release profiles of the automatic release (otoyayin.py): sleep, ambient and white noise. Each goes out
under its own RouteNote artist, with its own styles, its own album names and its own playlist type (Playlist Studio's
tab), so the three never mix: no sleep piece on an ambient album, no noise on a sleep one.

Everything here is pure (no files, no network): which styles an album is made of, its name, and which profile is due.
An album is ten different pieces -- never a slowed / sped-up copy of another (the "slowed + reverb" style is not in any
profile) -- each a style of the profile, a length, and for noise a kind of noise.
"""
import datetime
import re

import numpy as np

PARCA_SAYISI = 10
ARALIK_GUN = 3                                  # a profile's albums are this many days apart (one album a day at most)

# per profile: the styles it draws from (weights), the piece lengths (min), RouteNote's genres, the release cover style
# (kapak.py: d landscape, e deep space, f the landscape as a dream, a / b / c graphic), and its playlist type
PROFILLER = {
    "uyku": {"ad": "Uyku (Sleep)", "tema": "uyku", "dakika": (4.0, 8.0), "tur": ("New Age", "Easy Listening"),
             "kapak": ("f", "d"),
             "tarzlar": {"uyku": 3, "uyku_ninni": 2, "uyku_faz": 2, "gece_arpi": 1, "piyano": 2, "solo": 1,
                         "meditasyon": 1}},
    "ambient": {"ad": "Ambient", "tema": "ambient", "dakika": (4.0, 7.0), "tur": ("Electronic", "New Age"),
                "kapak": ("e", "d"),
                "tarzlar": {"uzay": 3, "kayip": 2, "kristal": 2, "sinema": 1, "doga": 2, "ruya": 1, "akan_piyano": 1}},
    "gurultu": {"ad": "Beyaz gürültü (White Noise)", "tema": "gurultu", "dakika": (5.0, 12.0), "tur": ("New Age", "Electronic"),
                "kapak": ("a", "b", "c"),
                "tarzlar": {"gurultu": 1},
                "dogalar": ["beyaz", "pembe", "kahve", "fan", "yagmur", "okyanus", "ruzgar"]},
}
YASAK_TARZ = {"ruya_yavas", "lofi"}             # a slowed copy, and drums: never on these albums
TARZ_AD = {"uyku": "Derin Uyku", "uyku_ninni": "Uyku · Ninni", "uyku_faz": "Uyku · Faz Döngüleri",
           "gece_arpi": "Gece Arpı", "piyano": "Sakin Piyano", "solo": "Solo Piyano", "meditasyon": "Meditasyon",
           "uzay": "Uzay / Dron", "kayip": "Uzayda Kaybolmuş", "kristal": "Kristal / Kış", "sinema": "Sinematik Ambient",
           "doga": "Doğa & Meditasyon", "ruya": "Rüya / Dreamscape", "akan_piyano": "Akan Piyano",
           "gurultu": "Sadece Gürültü / Doğa"}
DOGA_AD = {"beyaz": "beyaz gürültü", "pembe": "pembe gürültü", "kahve": "kahverengi gürültü", "fan": "fan",
           "yagmur": "yağmur", "okyanus": "okyanus", "ruzgar": "rüzgâr"}

# album names: words of each profile, put together as "Adjective Noun", "Noun of X", "Noun & Noun"
AD_KELIMELERI = {
    "uyku": {"sifat": ["Quiet", "Soft", "Slow", "Still", "Gentle", "Hushed", "Velvet", "Moonlit", "Drowsy", "Late",
                       "Silver", "Low", "Tender", "Calm", "Dim"],
             "isim": ["Hours", "Dreams", "Slumber", "Lullabies", "Rest", "Pillows", "Midnights", "Evenings", "Blankets",
                      "Lanterns", "Nights", "Breaths", "Shadows", "Embers"],
             "kalip": ["{sifat} {isim}", "{isim} of the {yer}", "{sifat} {isim} & {isim2}"],
             "yer": ["Night", "Moon", "Quiet Hours", "Small Hours", "Dark", "Late Evening"]},
    "ambient": {"sifat": ["Distant", "Floating", "Weightless", "Glass", "Northern", "Hollow", "Endless", "Pale", "Vast",
                          "Drifting", "Faint", "Open", "Silent", "Lunar", "Polar"],
                "isim": ["Horizons", "Orbits", "Tides", "Fields", "Echoes", "Signals", "Currents", "Skies", "Coasts",
                         "Satellites", "Lights", "Waters", "Shores", "Spaces"],
                "kalip": ["{sifat} {isim}", "{isim} of the {yer}", "{sifat} {isim} & {isim2}"],
                "yer": ["Far Side", "Deep Field", "Upper Air", "Cold Sea", "Long Dark", "Outer Rim"]},
    "gurultu": {"sifat": ["Steady", "Deep", "Soft", "Even", "Warm", "Endless", "Smooth", "Constant", "Low", "Still",
                          "Calm", "Gentle", "Thick", "Heavy", "Wide"],
                "isim": ["Static", "Hum", "Noise", "Air", "Rain", "Waves", "Wind", "Fans", "Drones", "Rooms",
                         "Textures", "Layers", "Beds", "Washes"],
                "kalip": ["{sifat} {isim}", "{isim} for the {yer}", "{sifat} {isim} & {isim2}"],
                "yer": ["Night", "Long Night", "Quiet Room", "Small Hours", "Deep Rest", "Whole Night"]},
}


def _norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().casefold()


def album_plani(profil, tohum, n=PARCA_SAYISI):
    """an album's pieces -> [{"tarz", "dakika", "doga"?, "tohum"}], n of them, all different: a style at most three
    times and never twice in a row; noise: every kind before one repeats; lengths in the profile's range (half
    minutes). The same profile and seed give the same plan"""
    p = PROFILLER[profil]
    rng = np.random.default_rng(int(tohum) % (2 ** 32))
    lo, hi = p["dakika"]
    plan = []
    if p.get("dogalar"):
        turler = []
        while len(turler) < n:
            tur = list(p["dogalar"])
            rng.shuffle(tur)
            if turler and tur[0] == turler[-1]:                                  # no kind twice in a row
                tur = tur[1:] + tur[:1]
            turler += tur
        for tur in turler[:n]:
            plan.append({"tarz": "gurultu", "doga": tur})
    else:
        adlar = list(p["tarzlar"])
        w = np.array([p["tarzlar"][a] for a in adlar], float)
        say = {a: 0 for a in adlar}
        for _ in range(n):
            izin = np.array([say[a] < 3 and (not plan or plan[-1]["tarz"] != a) for a in adlar])
            q = w * izin
            a = adlar[int(rng.choice(len(adlar), p=q / q.sum()))]
            say[a] += 1
            plan.append({"tarz": a})
    for x in plan:
        x["dakika"] = float(np.round(rng.uniform(lo, hi) * 2) / 2)
        x["tohum"] = int(rng.integers(1, 2 ** 31 - 1))
    return plan


def album_adi(profil, tohum, mevcut=(), denetle=None):
    """an album's name from the profile's words, not one already used (`mevcut`: names, any case) and clean for
    `denetle` (a function name -> list of problems, e.g. liste.ad_denetle)"""
    k = AD_KELIMELERI[profil]
    rng = np.random.default_rng((int(tohum) + 7) % (2 ** 32))
    kullanilmis = {_norm(x) for x in mevcut}
    for _ in range(400):
        sifat, isim, isim2 = rng.choice(k["sifat"]), rng.choice(k["isim"]), rng.choice(k["isim"])
        if isim2 == isim:
            continue
        ad = str(rng.choice(k["kalip"])).format(sifat=sifat, isim=isim, isim2=isim2, yer=rng.choice(k["yer"]))
        if _norm(ad) in kullanilmis or (denetle and denetle(ad)):
            continue
        return ad
    raise ValueError(f"{profil}: yeni bir albüm adı bulunamadı")


def _tarih(s):
    try:
        return datetime.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def vadesi_gelen(albumler, aktifler, bugun, aralik=ARALIK_GUN):
    """which profile's album is due today -> its key or None. One album a day at most (any profile); each profile
    `aralik` days after its last; the one waiting longest first (never released: first of all, in PROFILLER's
    order). `albumler`: the state's albums ({"profil", "tarih"}), `aktifler`: the profiles switched on and set up"""
    if any(_tarih(a.get("tarih")) == bugun for a in albumler):
        return None
    son = {}
    for a in albumler:
        t = _tarih(a.get("tarih"))
        if t and a.get("profil") in PROFILLER:
            son[a["profil"]] = max(son.get(a["profil"], t), t)
    adaylar = []
    for i, k in enumerate(p for p in PROFILLER if p in aktifler):
        if k not in son:
            adaylar.append((datetime.date.min, i, k))
        elif (bugun - son[k]).days >= aralik:
            adaylar.append((son[k], i, k))
    return min(adaylar)[2] if adaylar else None


def sonraki_tarihler(albumler, aktifler, bugun, aralik=ARALIK_GUN, gun=9):
    """the next `gun` days and which profile goes out on each (as vadesi_gelen would pick) -> [(date, profile)]"""
    sanal = [dict(a) for a in albumler]
    out = []
    for i in range(gun):
        d = bugun + datetime.timedelta(days=i)
        k = vadesi_gelen(sanal, aktifler, d, aralik)
        if k:
            sanal.append({"profil": k, "tarih": d.isoformat()})
            out.append((d.isoformat(), k))
    return out
