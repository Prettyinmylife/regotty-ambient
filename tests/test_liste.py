"""Playlist Studio, without Spotify (liste.py): the sandwich rules on random lists, the same seed -> the same order,
locks, honest names, the cover, the release states.
    python tests/test_liste.py        (or: python tests/hepsi.py)"""
import base64
import datetime
import random
import sys
import tempfile
from pathlib import Path
from unittest import mock

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "ambient"))

import liste  # noqa: E402

ID = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def uri(r):
    return "spotify:track:" + "".join(r.choice(ID) for _ in range(22))


def rastgele_girdi(r):
    """well-known tracks from 6-30 artists (none on more than a quarter of them: the artist rule can always be kept),
    your tracks by your own name"""
    sanatcilar = [f"Artist {i}" for i in range(r.randint(6, 30))]
    F = r.choice([0, 1, 3, 5, 8, 12, 20, 35, 50, 80, 120, 200])
    tan = []
    sayac = {}
    for i in range(F):
        while True:
            a = r.choice(sanatcilar)
            if sayac.get(a, 0) < max(1, F // 4):
                break
        sayac[a] = sayac.get(a, 0) + 1
        s = [a] + ([r.choice(sanatcilar)] if r.random() < 0.15 else [])
        tan.append({"uri": uri(r), "ad": f"Track {i}", "sanatcilar": list(dict.fromkeys(s)), "sure_ms": r.randint(90, 400) * 1000})
    kendi = [{"uri": uri(r), "ad": f"Own {i}", "sanatcilar": ["My Name"], "sure_ms": 180000} for i in range(r.randint(0, 30))]
    kural = {"oran": r.uniform(0.05, 0.25), "min_aralik": r.randint(1, 8), "bas_koru": r.randint(0, 4),
             "son_koru": r.randint(0, 4)}
    return kendi, tan, kural


def bagimsiz_denetim(sonuc, kendi, tan, kural, kilit=None):
    """the rules checked here again, not with liste.denetle"""
    sira = sonuc["sira"]
    N = len(sira)
    k_konum = [i for i, p in enumerate(sira) if p["tur"] == "kendi"]
    # every well-known track once, each of yours at most once, nothing else
    assert sorted(p["uri"] for p in sira if p["tur"] == "taninmis") == sorted(p["uri"] for p in tan)
    ku = [p["uri"] for p in sira if p["tur"] == "kendi"]
    assert len(ku) == len(set(ku)) and set(ku) <= {p["uri"] for p in kendi}
    if not kilit:
        for i in k_konum:
            assert i >= kural["bas_koru"] and i <= N - 1 - kural["son_koru"], (i, N, kural)
        for a, b in zip(k_konum, k_konum[1:]):
            assert b - a - 1 >= kural["min_aralik"], (a, b, kural)
    for i in range(1, N):
        assert not ({x.casefold() for x in sira[i - 1]["sanatcilar"]} & {x.casefold() for x in sira[i]["sanatcilar"]}), i
    if kilit:
        for c, u in kilit.items():
            assert sira[c]["uri"] == u, (c, u)


def test_ozellikler():
    """random lists: the rules always hold, the count of yours is what the ratio, the list and the spacing allow"""
    r = random.Random(20261207)
    for deneme in range(400):
        kendi, tan, kural = rastgele_girdi(r)
        tohum = r.randint(1, 10 ** 6)
        s = liste.sandwich(kendi, tan, tohum=tohum, **kural)
        assert s["ihlaller"] == [], (deneme, s["ihlaller"])
        bagimsiz_denetim(s, kendi, tan, kural)
        F = len(tan)
        hedef = int(kural["oran"] * F / (1 - kural["oran"]) + 0.5)
        sigar = liste.kendi_sigar(F, kural["min_aralik"], kural["bas_koru"], kural["son_koru"])
        assert s["istatistik"]["kendi"] == min(hedef, len(kendi), sigar), (deneme, s["istatistik"])
        assert s["istatistik"]["toplam"] == F + s["istatistik"]["kendi"]
        if s["istatistik"]["tasma"]:                                               # always said why
            assert any("sığmadı" in u or "gerekli" in u for u in s["uyarilar"]), s["uyarilar"]


def test_ayni_tohum_ayni_sira():
    r = random.Random(7)
    for _ in range(60):
        kendi, tan, kural = rastgele_girdi(r)
        a = liste.sandwich(kendi, tan, tohum=42, **kural)
        b = liste.sandwich(kendi, tan, tohum=42, **kural)
        assert [p["uri"] for p in a["sira"]] == [p["uri"] for p in b["sira"]]
        c = liste.sandwich(kendi, tan, **kural)                                    # no seed: one from the tracks
        d = liste.sandwich(kendi, tan, **kural)
        assert [p["uri"] for p in c["sira"]] == [p["uri"] for p in d["sira"]] and c["tohum"] == d["tohum"]


def test_tohum_degisince_degisir():
    r = random.Random(3)
    kendi = [{"uri": uri(r), "ad": f"Own {i}", "sanatcilar": ["Me"]} for i in range(12)]
    tan = [{"uri": uri(r), "ad": f"T{i}", "sanatcilar": [f"A{i % 9}"]} for i in range(90)]
    siralar = {tuple(p["uri"] for p in liste.sandwich(kendi, tan, tohum=t)["sira"]) for t in range(1, 21)}
    assert len(siralar) >= 15


def test_esit_aralik():
    """no locks and room to spare: each of your tracks sits within +-1 (and the rounding) of the even grid -- the
    well-known tracks shared out equally over the k + 1 gaps"""
    r = random.Random(11)
    sinandi = 0
    for _ in range(300):
        kendi, tan, kural = rastgele_girdi(r)
        s = liste.sandwich(kendi, tan, tohum=r.randint(1, 999), **kural)
        k_konum = [i for i, p in enumerate(s["sira"]) if p["tur"] == "kendi"]
        k, F = len(k_konum), len(tan)
        if k < 2:
            continue
        g = F / (k + 1)
        if g < kural["min_aralik"] + 3 or g < kural["bas_koru"] + 2 or g < kural["son_koru"] + 2:
            continue                                                               # the rules bend the grid there
        for i, c in enumerate(k_konum):
            assert abs(c - ((i + 1) * g + i)) <= 1.5, (i, c, (i + 1) * g + i, kural)
        araliklar = [b - a - 1 for a, b in zip(k_konum, k_konum[1:])]
        assert max(araliklar) - min(araliklar) <= 5, araliklar
        sinandi += 1
    assert sinandi >= 30, sinandi


def test_kilitler():
    """tracks locked where an earlier order put them stay there through a reshuffle; the rules still hold"""
    r = random.Random(5)
    for _ in range(150):
        kendi, tan, kural = rastgele_girdi(r)
        s = liste.sandwich(kendi, tan, tohum=1, **kural)
        if len(s["sira"]) < 2:
            continue
        konumlar = r.sample(range(len(s["sira"])), r.randint(1, min(6, len(s["sira"]))))
        kilit = {c: s["sira"][c]["uri"] for c in konumlar}
        t = liste.sandwich(kendi, tan, tohum=2, kilitli=[{"konum": c, "uri": u} for c, u in kilit.items()], **kural)
        bagimsiz_denetim(t, kendi, tan, kural, kilit)
        assert t["ihlaller"] == [], t["ihlaller"]
        assert all(t["sira"][c]["kilitli"] for c in kilit)


def test_kilit_kural_disi():
    """a lock that breaks a rule wins, and the check says so"""
    r = random.Random(9)
    kendi = [{"uri": uri(r), "ad": "Own", "sanatcilar": ["Me"]}]
    tan = [{"uri": uri(r), "ad": f"T{i}", "sanatcilar": [f"A{i}"]} for i in range(20)]
    s = liste.sandwich(kendi, tan, kilitli={0: kendi[0]["uri"]})
    assert s["sira"][0]["uri"] == kendi[0]["uri"]
    assert any(i["kural"] == "bas" for i in s["ihlaller"])


def test_tasma_ve_eksik():
    r = random.Random(1)
    kendi = [{"uri": uri(r), "sanatcilar": ["Me"]} for _ in range(10)]
    tan = [{"uri": uri(r), "sanatcilar": [f"A{i}"]} for i in range(12)]
    s = liste.sandwich(kendi, tan, oran=0.25)                                     # wants 4, room for 2
    assert s["istatistik"]["kendi"] == 2 and s["istatistik"]["tasma"] == 2
    s = liste.sandwich(kendi[:1], tan * 1 + [{"uri": uri(r), "sanatcilar": [f"B{i}"]} for i in range(60)], oran=0.2)
    assert s["istatistik"]["eksik"] > 0 and any("gerekiyor" in u for u in s["uyarilar"])
    s = liste.sandwich(kendi, tan[:3])                                            # too few well-known ones
    assert s["istatistik"]["kendi"] == 0 and s["uyarilar"]
    s = liste.sandwich(kendi, tan, oran=0.9)
    assert s["istatistik"]["hedef_oran"] == 0.25 and any("arasında olmalı" in u for u in s["uyarilar"])


def test_temizleme():
    r = random.Random(2)
    u = uri(r)
    tan = [{"uri": u, "sanatcilar": ["A"]}, {"uri": u, "sanatcilar": ["A"]}, {"uri": "bozuk", "sanatcilar": ["B"]}]
    s = liste.sandwich([], tan)
    assert len(s["sira"]) == 1 and len(s["uyarilar"]) == 2


def test_uri_normalize():
    i = "4uLU6hMCjMI75M1A2tKUQC"
    for g in (f"spotify:track:{i}", f"https://open.spotify.com/track/{i}", f"https://open.spotify.com/track/{i}?si=abc123",
              f"open.spotify.com/intl-tr/track/{i}", f" <https://open.spotify.com/embed/track/{i}> ",
              f"http://open.spotify.com/intl-pt-br/track/{i}#x"):
        assert liste.uri_normalize(g) == f"spotify:track:{i}", g
    for g in ("", None, f"https://open.spotify.com/album/{i}", f"spotify:playlist:{i}", "https://spotify.link/abc",
              f"spotify:track:{i}x", "https://evil.example/track/" + i):
        assert liste.uri_normalize(g) is None, g


def test_isimler_durust():
    for tema in liste.TEMALAR:
        for t in range(60):
            ad = liste.isim_uret(tema, t)
            assert 0 < len(ad) <= liste.AD_SINIR and not liste.ad_denetle(ad), (tema, ad)
            ac = liste.aciklama_uret(tema, t, 48, 190)
            assert 0 < len(ac) <= liste.ACIKLAMA_SINIR and not liste.ad_denetle(ac, sinir=liste.ACIKLAMA_SINIR), ac
        oneriler = liste.isim_onerileri(tema, 1)
        assert len(oneriler) == 5 and len(set(oneriler)) == 5
    assert liste.isim_uret("uyku", 5) == liste.isim_uret("uyku", 5)
    assert len({liste.isim_uret("uyku", t) for t in range(40)}) >= 10


def test_kara_liste():
    kotu = ["Spotify Sleep Mix", "Official Deep Sleep", "Peaceful Piano", "deep focus", "This Is Sleep",
            "Sleep · Proven to cure insomnia", "Discover Weekly Calm", "Resmi Uyku Listesi", "Top 50 Sleep", "#1 Sleep",
            "Sleep Music (Apple Music)", "x" * 81, "   "]
    for ad in kotu:
        assert liste.ad_denetle(ad), ad
    assert liste.ad_denetle("Sleep like Ludovico Einaudi", ["Ludovico Einaudi"])
    assert liste.ad_denetle("Max Richter Sleep Hours", ["Max Richter"])
    assert not liste.ad_denetle("Rainy Night · Soft Piano", ["Rain"])                # an artist called "Rain": our word
    assert not liste.ad_denetle("Deep Sleep · Soft Piano & Rain")
    assert not liste.ad_denetle("Sleep · Warm Pads", ["Somebody Else"])


def test_kapak():
    veri, info = liste.kapak_jpeg("Deep Sleep · Soft Piano & Rain", 3, yazi=True)
    assert veri[:3] == b"\xff\xd8\xff" and len(base64.b64encode(veri)) <= 256 * 1024
    from PIL import Image
    import io
    assert Image.open(io.BytesIO(veri)).size == (640, 640) and info["boyut"] == 640
    assert liste.kapak_jpeg("Deep Sleep", 3)[0] == liste.kapak_jpeg("Deep Sleep", 3)[0]


def test_ikonlu_kapak():
    from PIL import Image
    import io
    gorulen = set()
    for tema in liste.TEMALAR:
        veri, info = liste.kapak_jpeg("Slow Night · Soft Piano", 7, yazi=True, stil="ikon", tema=tema)
        assert veri[:3] == b"\xff\xd8\xff" and len(base64.b64encode(veri)) <= 256 * 1024, tema
        img = Image.open(io.BytesIO(veri))
        assert img.size == (640, 640) and info["stil"] == "ikon" and info["tema"] == tema
        assert img.convert("L").resize((1, 1), Image.BOX).getpixel((0, 0)) > 20     # not blank
        gorulen.add(info["ikon"])
    assert len(gorulen) == len(liste.TEMALAR)                                         # one glyph per type
    a = liste.kapak_jpeg("Rainy Night", 5, yazi=True, stil="ikon", tema="yagmur")[0]
    assert a == liste.kapak_jpeg("Rainy Night", 5, yazi=True, stil="ikon", tema="yagmur")[0]   # same seed, same cover
    assert a != liste.kapak_jpeg("Rainy Night", 5, yazi=False, stil="ikon", tema="yagmur")[0]
    assert a != liste.kapak_jpeg("Rainy Night", 6, yazi=True, stil="ikon", tema="yagmur")[0]
    assert liste.kapak_jpeg("X", 1, stil="ikon", tema="yok")[1]["tema"] == "ambient"  # an unknown type: ambient
    assert liste.kapak_jpeg("X", 1, stil="ikon")[0] != liste.kapak_jpeg("X", 1)[0]      # the landscape stays default


def test_album_kapagi():
    import album_kapak
    import numpy as np
    goruntu = {}
    for duzen, kagit in (("baski", "krem"), ("baski", "siyah"), ("tam", None)):
        img, info = album_kapak.ciz_album_kapagi("Moonlit Shadows & Dreams", "Artist", "uyku", 7, n=600, duzen=duzen, kagit=kagit)
        assert img.size == (600, 600) and img.mode == "RGB" and info["stil"] == "g" and info["duzen"] == duzen
        a = np.asarray(img, np.float32)
        if duzen == "baski":                                        # the paper round the print, in its own colour
            kenar = a[:20, :20].mean(axis=(0, 1)) / 255
            assert np.allclose(kenar, album_kapak.fk._hx(album_kapak.KAGITLAR[kagit][0]), atol=0.12), (kagit, kenar)
        goruntu[(duzen, kagit)] = a
    assert not np.array_equal(goruntu[("baski", "krem")], goruntu[("baski", "siyah")])
    a1 = np.asarray(album_kapak.ciz_album_kapagi("X Y", "Z", "ambient", 3, n=400)[0])
    assert np.array_equal(a1, np.asarray(album_kapak.ciz_album_kapagi("X Y", "Z", "ambient", 3, n=400)[0]))  # same seed
    assert album_kapak.ciz_album_kapagi("X Y", "Z", "yok", 3, n=300)[1]["tema"] == "ambient"


def test_film_kapak():
    from PIL import Image
    import io
    import numpy as np
    import film_kapak
    veri, info = liste.kapak_jpeg("Slow Night · Soft Piano", 31, yazi=True, stil="film", tema="uyku")
    assert veri[:3] == b"\xff\xd8\xff" and len(base64.b64encode(veri)) <= 256 * 1024
    assert Image.open(io.BytesIO(veri)).size == (640, 640) and info["stil"] == "film" and info["tema"] == "uyku"
    assert info["sahne"] in film_kapak.SAHNE_CIZ and info["ozne"] in film_kapak.OZNELER and info["duzen"]
    assert veri == liste.kapak_jpeg("Slow Night · Soft Piano", 31, yazi=True, stil="film", tema="uyku")[0]  # same seed
    img, info = film_kapak.ciz_film_kapak("Deep Work", "odak", 32, n=320, yazi=False)          # smaller, no words
    assert img.size == (320, 320) and info["duzen"] is None and info["sahne"] in film_kapak.SAHNELER["odak"]
    for sahne in film_kapak.SAHNE_CIZ:                                                  # each scene, each figure
        a, ufuk, isik = film_kapak.SAHNE_CIZ[sahne](160, np.random.default_rng(3), "mavi", "yakin")
        assert a.shape == (160, 160, 3) and 0 < ufuk < 160
        for ozne in ("yakin", "uzak"):
            m = film_kapak._figur(160, np.random.default_rng(4), ozne, ufuk, isik)
            assert m.shape == (160, 160) and 0.002 < m.mean() < 0.35, (sahne, ozne)


def test_yayin_durumu():
    with tempfile.TemporaryDirectory() as d, mock.patch.object(liste.ayarlar, "CIKTI", Path(d)), \
            mock.patch.object(liste.ayarlar, "PAKET", Path(d) / "paket"):
        teslim = [{"no": 1, "baslik": "Quiet Harbor", "tarz": "Sakin Piyano", "sure": 180},
                  {"no": 2, "baslik": "Brown Noise for Sleep", "tarz": "Sadece Gürültü / Doğa", "sure": 600},
                  {"no": 3, "baslik": "Hushed Moon", "tarz": "Uyku · Ninni", "sure": 240}]
        b = {t["no"]: t for t in liste.yayin_birlestir(teslim)}
        assert all(t["durum"] == "uretildi" for t in b.values()) and liste.kendi_yayinda(teslim) == []
        (Path(d) / "paket" / "3 - Hushed Moon (Ambient)").mkdir(parents=True)
        assert {t["no"]: t["durum"] for t in liste.yayin_birlestir(teslim)}[3] == "paketlendi"
        _, h = liste.yayin_guncelle(1, durum="yayinda")
        assert h and "Spotify linkini" in h
        _, h = liste.yayin_guncelle(1, spotify="https://open.spotify.com/album/4uLU6hMCjMI75M1A2tKUQC")
        assert h
        r, h = liste.yayin_guncelle(1, spotify="https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC?si=x")
        assert h is None and r["durum"] == "yayinda" and r["spotify_uri"] == "spotify:track:4uLU6hMCjMI75M1A2tKUQC"
        liste.yayin_guncelle(2, durum="dagitimciya_yuklendi")
        k = liste.kendi_yayinda(teslim)
        assert [p["no"] for p in k] == [1] and k[0]["uri"] == "spotify:track:4uLU6hMCjMI75M1A2tKUQC"
        h = liste.haftalik_yukleme(teslim)
        assert h["yuklenen"] == 1 and h["gurultu"] == 1
        sonra = datetime.datetime.now().astimezone() + datetime.timedelta(days=8)
        assert liste.haftalik_yukleme(teslim, simdi=sonra)["yuklenen"] == 0
        r, _ = liste.yayin_guncelle(1, spotify="")
        assert r["durum"] == "dagitimciya_yuklendi" and liste.kendi_yayinda(teslim) == []
        assert (Path(d) / "_yayin.json").exists()


# ---- auto fill ----------------------------------------------------------------------------------------------------
def _u(i):
    return f"spotify:track:{i:022d}"


def test_hedef_taninmis():
    assert liste.hedef_taninmis(4, 0.12) == 29 and liste.hedef_taninmis(0) == 30
    assert liste.hedef_taninmis(6, 0.25) == 30                                     # the rules want more than the ratio
    assert liste.hedef_taninmis(500, 0.05) == 200                                  # capped
    for k in range(1, 11):
        for oran in (0.05, 0.08, 0.12, 0.18, 0.25):
            F = liste.hedef_taninmis(k, oran)
            kendi = [{"uri": _u(10_000 + i), "sanatcilar": ["Ben"]} for i in range(k)]
            tan = [{"uri": _u(i), "sanatcilar": [f"S{i}"]} for i in range(F)]
            r = liste.sandwich(kendi, tan, oran=oran, tohum=k)
            ist = r["istatistik"]
            assert ist["yerlesen_kendi"] == k and ist["hedef_taninmis"] == F and r["ihlaller"] == [], (k, oran, F)
            if F > 3 + 2 + (k - 1) * 5:                                            # the ratio decided: none nearer
                assert all(abs(k / (F + k) - oran) <= abs(k / (f + k) - oran) + 1e-12 for f in (F - 1, F + 1)), (k, oran)


def test_havuz_sirala():
    a = [f"https://open.spotify.com/track/{i:022d}?si=x" for i in range(5)]
    b = [_u(3), _u(9), "https://open.spotify.com/album/" + "1" * 22, _u(9), "çöp", _u(0)]
    h = liste.havuz_sirala([a, "\n".join(b)])
    assert [x["uri"] for x in h] == [_u(0), _u(3), _u(1), _u(9), _u(2), _u(4)]  # in both first, then nearer a top
    assert [x["kac"] for x in h] == [2, 2, 1, 1, 1, 1] and h[1]["sira"] == 0
    assert liste.havuz_sirala([]) == [] and liste.havuz_sirala([["çöp"]]) == []


def test_secim():
    kendi = [{"uri": _u(100), "sanatcilar": ["Moonlit Example"]}]
    mevcut = [{"uri": _u(1), "ad": "Weightless", "sanatcilar": ["Band A"]}]
    s = liste.Secim(4, kendi=kendi, kendi_sanatcilar=["Takma Ad"], mevcut=mevcut, sanatci_sinir=2)
    assert s.elenir(_u(100)) and s.elenir(_u(1)) and s.elenir("çöp") and not s.elenir(_u(50))
    adaylar = [
        {"uri": _u(1), "ad": "x", "sanatcilar": ["Z"]},                            # already on the list
        {"uri": _u(100), "ad": "mine", "sanatcilar": ["Q"]},                       # my own track
        {"uri": _u(2), "ad": "Song", "sanatcilar": ["moonlit example"]},           # my artist (case ignored)
        {"uri": _u(3), "ad": "Other", "sanatcilar": ["Takma Ad"]},                 # my other artist name
        {"uri": _u(4), "ad": "Weightless ", "sanatcilar": ["Band A"]},             # the same recording, another release
        {"uri": _u(5), "ad": "Short", "sanatcilar": ["B"], "sure_ms": 30_000},     # under a minute
        {"uri": _u(6), "ad": "A2", "sanatcilar": ["Band A"], "sure_ms": 200_000},  # Band A's 2nd: fine
        {"uri": _u(7), "ad": "A3", "sanatcilar": ["Band A"]},                      # Band A's 3rd: over the limit
        {"uri": _u(8), "ad": "C1", "sanatcilar": ["C"]},
        {"uri": f"https://open.spotify.com/track/{9:022d}", "ad": "D1", "sanatcilar": ["D"]},
        {"uri": _u(10), "ad": "E1", "sanatcilar": ["E"]},
        {"uri": _u(11), "ad": "F1", "sanatcilar": ["F"]},                          # full by then
    ]
    assert [s.dene(p) for p in adaylar] == [False] * 6 + [True, False, True, True, True, False]
    assert s.dolu and [p["uri"] for p in s.secilen] == [_u(6), _u(8), _u(9), _u(10)]
    assert all(p["tur"] == "taninmis" and not p["kilitli"] for p in s.secilen)
    assert dict(s.atlanan) == {"tekrar": 2, "kendi": 3, "kisa": 1, "sanatci": 1}
    assert any("sanatçı başına 2" in n for n in s.notlar())


def test_tema_tahmin():
    assert liste.tema_tahmin([]) is None and set(liste.OTOMATIK) == set(liste.TEMALAR)
    g = {"tarz": "Sadece Gürültü / Doğa"}
    assert liste.tema_tahmin([g, g, {"tarz": "Uyku · Ninni"}]) == "gurultu"
    assert liste.tema_tahmin([{"tarz": "Gece Arpı (Euclid)"}]) == "uyku"
    assert liste.tema_tahmin([{"tarz": "Akan Piyano (Markov)"}]) == "piyano"
    assert liste.tema_tahmin([{"tarz": "Uzay / Dron"}]) == "ambient"


def test_uzunluk():
    for L in (10, 23, 50, 99, 150, 200):
        for k in (0, 1, 4, 30):
            for oran in (0.05, 0.12, 0.25):
                F, kk = liste.uzunluk_plani(L, k, oran)
                assert F + kk in (L, L - 1) and kk <= k, (L, k, oran, F, kk)
                kendi = [{"uri": _u(10_000 + i), "sanatcilar": ["Ben"]} for i in range(k)]
                tan = [{"uri": _u(i), "sanatcilar": [f"S{i % 9}"]} for i in range(F + 20)]   # more than needed
                r = liste.sandwich(kendi, tan, oran=oran, tohum=L + k, uzunluk=L)
                assert len(r["sira"]) == F + kk and r["ihlaller"] == [], (L, k, oran)
                assert r["istatistik"]["hedef_taninmis"] == F and r["istatistik"]["kesilen_taninmis"] == 20
    assert liste.uzunluk_plani(200, 4) == (196, 4)


def test_uzunluk_kesme_sirasi_ve_kilit():
    tan = [{"uri": _u(i), "sanatcilar": [f"S{i % 11}"]} for i in range(250)]
    kendi = [{"uri": _u(10_000 + i), "sanatcilar": ["Ben"]} for i in range(4)]
    r = liste.sandwich(kendi, tan, uzunluk=100, tohum=1, kilitli=[{"konum": 10, "uri": _u(240)}])
    sira = r["sira"]
    assert len(sira) == 100 and sira[10]["uri"] == _u(240) and sira[10]["kilitli"]
    tutulan = {p["uri"] for p in sira if p["tur"] == "taninmis"}
    assert tutulan == {_u(i) for i in range(95)} | {_u(240)}                     # the first ones, and the locked one
    assert any("154 tanınmış parça listeye girmedi" in u for u in r["uyarilar"])
    az = liste.sandwich(kendi, tan[:30], uzunluk=200, tohum=1)                    # too few: all of them, none cut
    assert len(az["sira"]) == 34 and az["istatistik"]["hedef_taninmis"] == 196 and az["istatistik"]["kesilen_taninmis"] == 0
    assert liste.sandwich(kendi, tan, uzunluk=5000)["istatistik"]["uzunluk"] == 200


def test_sozlu_ve_liste_adi():
    for ad in ("Song (feat. Drake)", "X ft. Y", "Night (with Z)", "Sleepwalker - Slowed", "Hit - Sped Up",
               "no guarantees - commentary"):
        assert liste.sozlu_mu({"ad": ad}), ad
    assert liste.sozlu_mu({"ad": "Weightless", "explicit": True})
    assert liste.sozlu_mu({"ad": "Hold On, We're Going Home", "sanatcilar": ["Drake", "Majid Jordan"]})  # not explicit
    assert liste.sozlu_mu({"ad": "Lullaby", "sanatcilar": ["the weeknd"]})                # case ignored
    assert not liste.sozlu_mu({"ad": "Sleeping Lotus", "sanatcilar": ["Joep Beving"]})
    s = liste.Secim(2)
    assert not s.dene({"uri": _u(40), "ad": "Sacrifices", "sanatcilar": ["Drake", "2 Chainz"], "sure_ms": 200_000})
    assert s.dene({"uri": _u(41), "ad": "Le Onde", "sanatcilar": ["Martin Jacoby"], "sure_ms": 200_000})
    assert dict(s.atlanan) == {"sozlu": 1}
    for ad in ("Weightless", "Rain on the Window", "Deep Sleep 528 Hz", "Craft"):
        assert not liste.sozlu_mu({"ad": ad}), ad
    for ad in ("sad songs to sleep", "Calm songs to sleep to", "Sleep Rap", "Pop Hits", "slowed + reverb"):
        assert not liste.liste_uygun(ad), ad
    for ad in ("Deep Sleep Music 528 Hz", "Popular Sleep Music", "classical music to study or sleep to", "White Noise"):
        assert liste.liste_uygun(ad), ad
    assert all("genre:" in q for t in liste.OTOMATIK.values() for q in t["parca"])     # plain words bring sung songs


def test_secim_engelli_ve_kullanilmis():
    s = liste.Secim(3, engelli=["drake"], kullanilmis=[_u(1), _u(2)])
    adaylar = [{"uri": _u(1), "ad": "A", "sanatcilar": ["S1"]},                      # used elsewhere: put aside
               {"uri": _u(9), "ad": "Hotline", "sanatcilar": ["Drake"]},             # blocked (case ignored)
               {"uri": _u(8), "ad": "B (feat. X)", "sanatcilar": ["S8"]},            # sung
               {"uri": _u(3), "ad": "C", "sanatcilar": ["S3"]},
               {"uri": _u(2), "ad": "D", "sanatcilar": ["S2"]}]                      # used elsewhere: put aside
    assert [s.dene(p) for p in adaylar] == [False, False, False, True, False]
    assert dict(s.atlanan) == {"kullanildi": 2, "engelli": 1, "sozlu": 1} and s.kullanilmis_mi(_u(1))
    s.yedekten_doldur()                                                               # nothing new left: reused
    assert [p["uri"] for p in s.secilen] == [_u(3), _u(1), _u(2)] and s.yeniden == 2
    assert any("yeniden kullanıldı" in n for n in s.notlar()) and any("engellediğin" in n for n in s.notlar())


def test_secim_sure_hedefi_ve_gevsetme():
    def p(i, ad, sanatci, sn):
        return {"uri": _u(i), "ad": ad, "sanatcilar": [sanatci], "sure_ms": sn * 1000}
    s = liste.Secim(6, kalan_sure_ms=6 * 180_000, sanatci_gevsek=3, kullanilmis=[_u(7)])
    adaylar = [p(1, "A1", "A", 100),     # shorter than the 3 min each slot still needs: put aside
               p(2, "B1", "B", 240), p(3, "B2", "B", 240),
               p(4, "B3", "B", 240),     # B's 3rd: put aside (cap 2), allowed up to 3 later
               p(5, "C1", "C", 160),     # 160 s >= (18 min - 8 min) / 4 slots
               p(6, "D1", "D", 120),     # under the 147 s then still needed: put aside
               p(7, "E1", "E", 300),     # in another playlist of yours: put aside
               p(6, "D1", "D", 120)]     # found twice while aside
    assert [s.dene(x) for x in adaylar] == [False, True, True, False, True, False, False, False]
    assert dict(s.atlanan) == {"kisa_hedef": 2, "sanatci": 1, "kullanildi": 1, "tekrar": 1}
    s.yedekten_doldur()                  # artist cap eased: B3 in; then D1 is long enough; then the length: A1
    assert [x["ad"] for x in s.secilen] == ["B1", "B2", "C1", "B3", "D1", "A1"] and s.dolu
    assert sum(x["sure_ms"] for x in s.secilen) >= 6 * 180_000 and s.yeniden == 0
    assert s.gevsetilen["sanatci"] == 1 and dict(s.atlanan) == {"kullanildi": 1, "tekrar": 1}
    notlar = s.notlar()
    assert any("2 yerine en çok 3" in n for n in notlar) and not any("Süre hedefine" in n for n in notlar)

    kisa = liste.Secim(2, kalan_sure_ms=20 * 60_000)                                  # too short to reach it
    assert not kisa.dene(p(1, "T1", "X", 180)) and not kisa.dene(p(2, "T2", "Y", 180))
    kisa.yedekten_doldur()
    assert [x["ad"] for x in kisa.secilen] == ["T1", "T2"] and kisa.gevsetilen["kisa_hedef"] == 2
    assert any("Süre hedefine 0 sa 14 dk eksik" in n for n in kisa.notlar())
    assert liste.Secim(200).sanatci_gevsek == 5 and liste.Secim(30).sanatci_gevsek == 2


def test_studio_kaydi():
    with tempfile.TemporaryDirectory() as d, mock.patch.object(liste.ayarlar, "CIKTI", Path(d)):
        assert liste.studio_oku() == {"listeler": [], "engelli": []} and not liste.kullanilmis_uriler()
        liste.liste_kaydet("P1", "Deep Sleep · Soft Piano", "uyku", "L1", [_u(1), _u(2), "çöp"])
        liste.liste_kaydet("P2", "White Noise · Fan Sound", "gurultu", "L2", [_u(2), _u(3)])
        liste.liste_kaydet("P1", "Deep Sleep · Soft Piano", "uyku", "L1", [_u(1), _u(4)])   # the same one again
        k = liste.kullanilmis_uriler()
        assert k == {_u(1): 1, _u(4): 1, _u(2): 1, _u(3): 1} and len(liste.studio_oku()["listeler"]) == 2
        assert not liste.kullanilmis_kendi()
        liste.liste_kaydet("P3", "Floating", "ambient", "L3", [_u(5)], kendi=[_u(8), _u(9), "çöp"])
        assert liste.kullanilmis_kendi() == {_u(8): ["Floating"], _u(9): ["Floating"]}
        assert liste.engelle("Drake") == ["Drake"] and liste.engelle("drake") == ["drake"]
        assert liste.engelle("DRAKE", kaldir=True) == [] and liste.engelle("  ") == []
        assert (Path(d) / "_studio.json").exists()


if __name__ == "__main__":
    for ad, f in sorted(globals().items()):
        if ad.startswith("test_") and callable(f):
            f(); print("ok", ad)
