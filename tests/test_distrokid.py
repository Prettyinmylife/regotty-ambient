"""The DistroKid line without DistroKid: settings, whose turn it is, the package, a whole run with the child processes
played by stand-ins; and the driver itself in a real (headless) Chrome against tests/distrokid_sahte.html, a stand-in
form served in place of distrokid.com -- every request is answered here, nothing reaches the network."""
import contextlib
import datetime
import io
import json
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

KOK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KOK / "ambient"), str(KOK / "ambient" / "yayin")]

import ayarlar  # noqa: E402
import distrokid  # noqa: E402
import distrokid_paket  # noqa: E402
import distrokid_yayin as dk  # noqa: E402
import liste  # noqa: E402
import otoyayin  # noqa: E402
import profil  # noqa: E402
import spotify  # noqa: E402

D0 = datetime.date(2026, 12, 17)
BEYANLAR = {"areyousurepromoservices": "I will not use any service that guarantees streams or playlist placement.",
            "areyousurerecorded": "I recorded this music and am authorized to sell it.",
            "areyousuretandc": "I agree to the Distribution Agreement.",
            "areyousurenonstandardscaps": "The capitalization is on purpose."}


@contextmanager
def ortam():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "cikti").mkdir()
        (d / "ayarlar.json").write_text(json.dumps({"SPOTIFY_CLIENT_ID": "x" * 32, "OTOYAYIN": {"besteci": "Ada Lovelace"}}), encoding="utf-8")
        with mock.patch.object(ayarlar, "CIKTI", d / "cikti"), mock.patch.object(ayarlar, "GECICI", d / "gecici"), \
                mock.patch.object(ayarlar, "PAKET", d / "paket"), mock.patch.object(otoyayin, "AYAR_DOSYA", d / "ayarlar.json"), \
                mock.patch.object(spotify, "durum", return_value={"bagli": False}):
            yield d


def form_yaz(**ek):
    dk.form_dosyasi().parent.mkdir(parents=True, exist_ok=True)
    dk.form_dosyasi().write_text(json.dumps({"tarih": "2026-12-17T10:00:00", "tamam": True, "eksik": [],
                                             "beyanlar": [{"id": k, "metin": m} for k, m in BEYANLAR.items()], **ek}), encoding="utf-8")


def hazirla(onay=True, **g):
    a, hata = dk.ayar_dogrula({"aktif": True, "sanatci": "Far Field", **g})
    assert not hata, hata
    dk.ayar_yaz(a)
    form_yaz()
    if onay:
        assert dk.beyan_onayla(BEYANLAR) is None


def test_ayarlar():
    with ortam() as d:
        a = dk.ayar_oku()
        assert a["besteci"] == "Ada Lovelace" and not a["aktif"] and (a["parca_min"], a["parca_max"]) == (10, 15)
        assert set(dk.eksikler(a)) == {"kapalı", "sanatçı adı yok", "form henüz okunmadı"}
        _, hata = dk.ayar_dogrula({"besteci": "Tek", "parca_min": 14, "parca_max": 11, "spotify_id": "x", "yeni_profil": True})
        assert len(hata) == 3, hata
        _, hata = dk.ayar_dogrula({"spotify_id": "https://open.spotify.com/artist/" + "a" * 22, "yeni_profil": True})
        assert any("birini seç" in h for h in hata)
        a, hata = dk.ayar_dogrula({"sanatci": " Far  Field ", "parca_min": 3, "parca_max": 99, "aralik": 0,
                                   "spotify_id": "https://open.spotify.com/artist/" + "a" * 22 + "?si=zz"})
        assert not hata and a["sanatci"] == "Far Field" and (a["parca_min"], a["parca_max"], a["aralik"]) == (10, 15, 1)
        assert a["spotify_id"] == "a" * 22
        assert dk.ayar_dogrula({"profiller": {"Apple Music": "yok", "YouTube Music": "new", "Facebook": ""}})[0]["profiller"] == {"Apple Music": "yok", "YouTube Music": "new"}
        assert dk.ayar_dogrula({"profiller": {"Deezer": "new"}})[1] and dk.ayar_dogrula({"profiller": {"Apple Music": "x y"}})[1]
        dk.ayar_yaz(a)
        v = json.loads((d / "ayarlar.json").read_text(encoding="utf-8"))
        assert v["SPOTIFY_CLIENT_ID"] == "x" * 32 and v["OTOYAYIN"] == {"besteci": "Ada Lovelace"}     # RouteNote's untouched


def test_beyanlar():
    with ortam():
        hazirla(onay=False)
        assert dk.eksikler() == ["onaylanmamış beyan var"] and len(dk.bekleyen_beyanlar()) == 4
        assert dk.beyan_onayla({"areyousuretandc": "something else"}) and dk.beyan_onayla({"yok": "x"}) and dk.beyan_onayla({})
        assert dk.beyan_onayla({k: BEYANLAR[k] for k in list(BEYANLAR)[:3]}) is None and len(dk.bekleyen_beyanlar()) == 1
        assert dk.beyan_onayla(BEYANLAR) is None and dk.eksikler() == []
        dk._beyan_ekle([{"id": "areyousuretandc", "metin": "I agree to the NEW Distribution Agreement."}])   # reworded: asked again
        assert [b["id"] for b in dk.bekleyen_beyanlar()] == ["areyousuretandc"]
        dk.beyan_geri_al()
        assert len(dk.bekleyen_beyanlar()) == 4


def test_parca_sayisi_ve_sira():
    with ortam():
        a = dk.ayar_oku()
        sayilar = {dk.parca_sayisi(a, s) for s in range(200)}
        assert sayilar == set(range(10, 16))
        for s in range(60):
            plan = profil.album_plani("ambient", s, dk.parca_sayisi(a, s))
            assert 10 <= len(plan) <= 15 and all(x["tarz"] != y["tarz"] for x, y in zip(plan, plan[1:]))
            assert max([x["tarz"] for x in plan].count(t) for t in {x["tarz"] for x in plan}) <= 3
        assert dk.sirada(D0, a) and dk.sonraki_tarihler(D0, a)[:2] == ["2026-12-17", "2026-12-20"]
        # RouteNote's stuck album neither blocks this line nor counts as its turn -- and the other way round
        otoyayin.album_guncelle({"id": "uyku-1", "profil": "uyku", "durum": "durdu", "tarih": D0.isoformat(), "ad": "X", "plan": []})
        assert dk.acik_album() is None and dk.sirada(D0, a)
        album = dk.yeni_album(a, D0, tohum=5)
        assert dk.acik_album()["id"] == album["id"] and not dk.sirada(D0, a) and dk.sirada(D0 + datetime.timedelta(days=3), a)
        assert otoyayin.acik_album()["id"] == "uyku-1" and [x["id"] for x in otoyayin.rn_albumleri()] == ["uyku-1"]


def rn_form(n=3, ad="Distant Shores"):
    return {"yayin": {"ad": ad, "tur": "Album", "ana_sanatci": "Far Field", "label": "Far Field", "toplam_sure": "15:00"},
            "parcalar": [{"sira": i, "no": i, "ad": ad_, "dosya": f"{i:02d} - {ad_}.flac", "sure_sn": 300, "onizleme_sn": 60}
                         for i, ad_ in enumerate(["faded nights", "Glass Coast", "Moon over the Sea", *[f"Orbit {j}" for j in range(4, 16)]][:n], 1)],
            "ai": {"var": False, "aciklama": "model yok", "araclar": [{"ad": "VSCO", "link": "u", "lisans": "CC0"}]}}


def test_paket():
    assert distrokid_paket.baslik_harf("faded nights of the sea") == "Faded Nights of the Sea"
    assert distrokid_paket.baslik_harf("Glass Coast") == "Glass Coast" and distrokid_paket.baslik_harf("till dawn") == "Till Dawn"
    assert distrokid.duz_harf("Far Field") and not distrokid.duz_harf("ArTist") and not distrokid.duz_harf("faded nights")
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "routenote.json").write_text(json.dumps(rn_form()), encoding="utf-8")
        (d / "ROUTENOTE.txt").write_text("x", encoding="utf-8")
        distrokid_paket.donustur(d, "Ada Lovelace")
        f = json.loads((d / "distrokid.json").read_text(encoding="utf-8"))
        assert f["parcalar"][0]["ad"] == "Faded Nights" and f["parcalar"][0]["dosya"] == "01 - faded nights.flac"
        assert f["yayin"]["sanatci"] == "Far Field" and sorted(p.name for p in d.iterdir()) == ["DISTROKID.txt", "distrokid.json"]
        assert "EXTRAS: hiçbiri" in (d / "DISTROKID.txt").read_text(encoding="utf-8")


class Sahte:
    """the child processes: a piece, the package, the driver (its answers in order; the last one stays)"""

    def __init__(self, d, *cevap):
        self.d, self.cagrilar, self.cevap = d, [], list(cevap)

    def __call__(self, album, arg, zaman=None):
        self.cagrilar.append(list(arg))
        if "uret" in arg:
            no = int(arg[arg.index("--no") + 1])
            (ayarlar.CIKTI / f"{no} - piece {no}.json").write_text(json.dumps({"no": no, "baslik": f"piece {no}", "ai_izi_sonuc": "temiz"}), encoding="utf-8")
            return 0, []
        if "paket" in arg:
            out = self.d / "paket" / arg[arg.index("--ad") + 1]
            out.mkdir(parents=True)
            nolar = arg[arg.index("--no") + 1].split(",")
            f = rn_form()
            f["parcalar"] = [{"sira": i, "no": int(n), "ad": f"piece {n}", "dosya": f"{n}.flac", "sure_sn": 300} for i, n in enumerate(nolar, 1)]
            (out / "routenote.json").write_text(json.dumps(f), encoding="utf-8")
            return 0, [f"paket hazir: {out}"]
        c = self.cevap.pop(0) if len(self.cevap) > 1 else self.cevap[0]
        return 0, c.split("\n")

    def komutlar(self):
        return [c[-2] for c in self.cagrilar if c[-2] in ("yayinla", "kontrol")]


def test_bir_calisma():
    with ortam() as d:
        hazirla(yeni_profil=True)
        sahte = Sahte(d, "DUR DistroKid'e giriş yapılmamış.", "ADIM 1 11 x\nGONDERILDI https://distrokid.com/mymusic/")
        with mock.patch.object(otoyayin, "_calistir", sahte):
            assert "durdu" in dk.calistir(bugun=D0)
            album = dk.albumler()[0]
            assert album["deneme"] == 1 and 10 <= len(album["plan"]) <= 15 and album["plan"][0]["baslik"].startswith("Piece")
            dk.ayar_yaz({**dk.ayar_oku(), "gonder": False})                    # today's settings, not the packing day's
            assert "gonderildi" in dk.calistir(bugun=D0)
            album = dk.albumler()[0]
            f = json.loads((Path(album["paket"]) / "distrokid.json").read_text(encoding="utf-8"))
            assert f["otomatik"]["gonder"] is False and f["otomatik"]["yeni_profil"] is True and f["otomatik"]["beyanlar"] == BEYANLAR
            assert len([c for c in sahte.cagrilar if "paket" in c]) == 1 and len([c for c in sahte.cagrilar if "uret" in c]) == len(album["plan"])
            assert dk.ayar_oku()["yeni_profil"] is False                       # its profile exists now
            y = liste.yayin_oku()["parcalar"]
            assert all(y[str(x["no"])]["durum"] == "dagitimciya_yuklendi" and y[str(x["no"])]["profil"] == "ambient" for x in album["plan"])
            assert "yapılacak bir şey yok" in dk.calistir(bugun=D0 + datetime.timedelta(days=2))
            dk.calistir(bugun=D0 + datetime.timedelta(days=3))
            assert len(dk.albumler()) == 2


def test_durma_belirsiz_taslak():
    with ortam() as d:
        hazirla()
        sahte = Sahte(d, "DUR sayfa değişmiş")
        with mock.patch.object(otoyayin, "_calistir", sahte):
            for _ in range(6):
                dk.calistir(bugun=D0)
            assert sahte.komutlar() == ["yayinla"] * 3                         # three times, then it waits for you
            kimlik = dk.albumler()[0]["id"]
            assert dk.yeniden(kimlik) is None and dk.yeniden("yok")
            sahte.cevap = ["BELIRSIZ Done'a basıldı ama görünmüyor"]
            dk.calistir(bugun=D0)
            sahte.cevap = ["YOK"]
            for _ in range(4):
                dk.calistir(bugun=D0)
            assert sahte.komutlar()[3:] == ["yayinla"] + ["kontrol"] * 4       # never sent again on its own, only looked up
            assert dk.albumler()[0]["belirsiz"] and dk.yeniden(kimlik, bastan=True) is None
            sahte.cevap = ["TASLAK https://distrokid.com/new/"]
            dk.calistir(bugun=D0)
            assert dk.albumler()[0]["durum"] == "taslak" and sahte.komutlar()[-1] == "yayinla"
            sahte.cevap = ["GONDERILDI https://distrokid.com/mymusic/"]
            dk.calistir(bugun=D0)                                              # you pressed Done: found in My Music
            assert dk.albumler()[0]["durum"] == "gonderildi" and sahte.komutlar()[-1] == "kontrol"
            assert dk.vazgec(kimlik)
        dk.ayar_yaz({**dk.ayar_oku(), "beyanlar": {}})
        assert dk.calistir(simdi=True, bugun=D0) == "DistroKid: onaylanmamış beyan var"


# ---- the driver in a real Chrome ---------------------------------------------------------------------------------------
@contextmanager
def tarayici(ayar=None, muzigim=()):
    """a page whose distrokid.com is the stand-in -> (page, what was sent, My Music's titles)"""
    from playwright.sync_api import sync_playwright
    html = (KOK / "tests" / "distrokid_sahte.html").read_text(encoding="utf-8").replace(
        "<head>", f"<head><script>window.AYAR = {json.dumps(ayar or {})};</script>", 1)
    giden, liste_ = [], list(muzigim)

    def cevap(route):
        yol = route.request.url.split("distrokid.com", 1)[-1].split("?")[0]
        if "distrokid.com" not in route.request.url:
            return route.abort()
        if yol == "/sahte-kayit":
            giden.append(json.loads(route.request.post_data))
            if not (ayar or {}).get("kayip"):
                liste_.append(giden[-1]["album"])
            return route.fulfill(status=200, body="ok")
        if yol == "/new/" and not (ayar or {}).get("girissiz"):
            govde = html
        elif yol == "/new/":
            govde = "<title>Sign in</title><input type=password>"
        elif yol == "/mymusic/":
            govde = "<h1>My Music</h1>" + "".join(f"<div>{x}</div>" for x in liste_)
        else:
            govde = "<h1>Congratulations</h1>"
        return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=govde)

    with sync_playwright() as p:
        br = p.chromium.launch(channel="chrome", headless=True)
        ctx = br.new_context()
        ctx.route("**/*", cevap)
        try:
            yield ctx.new_page(), giden, liste_
        finally:
            br.close()


def paket_yap(d, n=3, buyuk=False, **oto):
    d = Path(d)
    (d / "routenote.json").write_text(json.dumps(rn_form(n)), encoding="utf-8")
    distrokid_paket.donustur(d, "Ada King Lovelace")
    f = json.loads((d / "distrokid.json").read_text(encoding="utf-8"))
    f["otomatik"] = {"gonder": True, "yeni_profil": True, "beyanlar": BEYANLAR, **oto}
    (d / "distrokid.json").write_text(json.dumps(f), encoding="utf-8")
    for i, p in enumerate(f["parcalar"]):
        with open(d / p["dosya"], "wb") as dosya:
            dosya.truncate(46_000_000 if buyuk and i == 0 else 1000 + i)       # over 45 MB: the DevTools way
    (d / "kapak.jpg").write_bytes(b"\xff\xd8\xff")
    return distrokid.Paket(d)


def dener(s, P):
    """yayinla -> (result or the exception, the printed lines)"""
    cikti = io.StringIO()
    with contextlib.redirect_stdout(cikti):
        try:
            r = distrokid.yayinla(s, P)
        except (distrokid.Dur, distrokid.Belirsiz) as e:
            r = e
    return r, cikti.getvalue()


distrokid.YUKLEME_SINIRI = 60                                                  # a test never waits for hours


def test_surucu_gonderir():
    with tempfile.TemporaryDirectory() as d, tarayici() as (s, giden, muzigim):
        P = paket_yap(d, 12, buyuk=True)
        r, cikti = dener(s, P)
        assert r == "GONDERILDI", (r, cikti)
        g = giden[0]
        assert len(giden) == 1 and g["album"] == "Distant Shores" and g["sanatci"] == "Far Field" and g["ekstra"] == []
        assert g["magaza"] == 3 and g["alt"] == "51" and g["plak"] == "Far Field" and g["profil"] == ["new", "new"] and not g["harf"]
        assert [p["ad"] for p in g["parcalar"]] == [p["ad"] for p in P.parcalar] and g["parcalar"][0]["ad"] == "Faded Nights"
        assert [p["ses"] for p in g["parcalar"]] == [p["dosya"] for p in P.parcalar] and g["parcalar"][0]["boyut"] == 46_000_000
        assert not g["roblox"] and g["apple"] == "|".join(["Synthesizer|Far Field|Producer|Far Field"] * 12) and g["tur"] == ["5", "9"]
        assert all(p["rol"] == "Music" and p["ai"] == "0" and p["enst"] == "1" for p in g["parcalar"])
        assert g["beyan"] == ["areyousurepromoservices", "areyousurerecorded", "areyousuretandc"]   # the hidden one stays off
        assert "ücretli ek kapatıldı: socialmediapack" in cikti and g["tarih"] >= datetime.date.today().isoformat()
        assert dener(s, distrokid.Paket(d))[0] == "GONDERILDI" and len(giden) == 1                  # never twice


def dur(ayar=None, muzigim=(), n=3, **oto):
    with tempfile.TemporaryDirectory() as d, tarayici(ayar, muzigim) as (s, giden, _):
        P = paket_yap(d, n, **oto)
        r, cikti = dener(s, P)
        return r, cikti, giden, distrokid.Paket(d).durum


def test_surucu_durur():
    r, _, giden, _ = dur({"girissiz": True})
    assert "giriş yapılmamış" in str(r) and not giden
    r, cikti, giden, _ = dur(beyanlar={k: v for k, v in BEYANLAR.items() if k != "areyousurepromoservices"})
    assert "1 beyan" in str(r) and 'BEYAN {"id": "areyousurepromoservices"' in cikti and not giden   # not approved: not ticked
    r, _, giden, _ = dur(muzigim=["Distant Shores"])
    assert "zaten var" in str(r) and not giden
    r, _, giden, _ = dur({"ai_yok": True})
    assert "ai_hayir" in str(r) and not giden                                  # the AI question gone: not guessed
    r, _, giden, _ = dur({"liste": ["Someone Else"]})
    assert "Someone Else" in str(r) and not giden                              # not an artist of this account
    iki = {"profil": [["1aaa", "Far Field - 12 listeners"], ["2bbb", "Far Field - 900 listeners"]]}
    r, _, giden, _ = dur(iki, yeni_profil=False)
    assert "2 profil var" in str(r) and not giden                              # two of that name: yours to say


def test_surucu_durur_odeme_apple():
    r, _, giden, _ = dur({"tutar": "$14.85 USD"})
    assert "$14.85" in str(r) and not giden                                    # something to pay: never sent
    r, _, giden, _ = dur({"apple_bozuk": True})
    assert "Apple Music" in str(r) and not giden
    r, _, giden, durum = dur({"odeme": True})
    assert "ödeme" in str(r) and not giden and not durum["gonderim"]
    r, _, giden, durum = dur({"ret": "Artwork must be square"})
    assert "Artwork must be square" in str(r) and not durum["gonderim"]        # refused: may be tried again


def test_surucu_secimler():
    iki = {"profil": [["1aaa", "Far Field - 12 listeners"], ["2bbb", "Far Fields - 900 listeners"]], "liste": ["Other", "Far Field"], "plak": True}
    with tempfile.TemporaryDirectory() as d, tarayici(iki) as (s, giden, _):
        r, cikti = dener(s, paket_yap(d, yeni_profil=False))
        assert r == "GONDERILDI", (r, cikti)
        assert giden[0]["profil"] == ["1aaa", "1aaa"] and giden[0]["sanatci"] == "a1" and giden[0]["plak"] == "DistroKid.com"
    ayni = {"profil": [["1aaa", "Far Field - 12 listeners"], ["2bbb", "Far Field - 900 listeners"]]}
    with tempfile.TemporaryDirectory() as d, tarayici(ayni) as (s, giden, _):  # two of that name, and your answer for each store
        r, cikti = dener(s, paket_yap(d, yeni_profil=False, spotify_id="2bbb", profiller={"Apple Music": "new", "YouTube Music": "1aaa"}))
        assert r == "GONDERILDI" and giden[0]["profil"] == ["2bbb", "new"], (r, cikti)
        assert giden[0]["magazalar"] == ["spotify", "applemusic", "tiktok"]    # not Roblox, not the paid Shazam
    with tempfile.TemporaryDirectory() as d, tarayici(ayni) as (s, giden, _):
        r, cikti = dener(s, paket_yap(d, yeni_profil=False, spotify_id="2bbb", profiller={"Apple Music": "yok", "YouTube Music": "new"}))
        assert r == "GONDERILDI" and giden[0]["magazalar"] == ["spotify", "tiktok"], (r, cikti)
    with tempfile.TemporaryDirectory() as d, tarayici() as (s, giden, muzigim):
        P = paket_yap(d, gonder=False)
        assert dener(s, P)[0] == "TASLAK" and not giden                        # filled, Done left to you
        assert s.locator("#albumTitleInput").input_value() == "Distant Shores"
        muzigim.append("Distant Shores")
        assert dener(s, distrokid.Paket(d))[0] == "GONDERILDI"
    with tempfile.TemporaryDirectory() as d, tarayici({"kayip": True}) as (s, giden, muzigim), \
            mock.patch.object(distrokid, "muzigimde", lambda s, ad, deneme=1: ad in muzigim):
        r, _ = dener(s, paket_yap(d))
        assert isinstance(r, distrokid.Belirsiz) and len(giden) == 1
        r, _ = dener(s, distrokid.Paket(d))
        assert isinstance(r, distrokid.Belirsiz) and len(giden) == 1           # unclear: not sent a second time
        muzigim.append("Distant Shores")
        assert dener(s, distrokid.Paket(d))[0] == "GONDERILDI" and len(giden) == 1


def test_sozler():
    assert distrokid.yuzdeler("Yükleniyor %34, 1 of 3: 7% ve % 100; 250 şarkı") == ["34", "7", "100"]
    assert distrokid.bitti_sozleri("Tebrikler! Albümünüz yüklendi") and not distrokid.bitti_sozleri("Telif ücretlerinin %100'ü sende")
    tr = [("", "Bir tür seç"), ("9", "Elektronik"), ("23", "New Age"), ("24", "Pop")]
    assert distrokid.secim(distrokid.TURLER1, tr)[0] == "9" and distrokid.secim(distrokid.TURLER2, tr)[0] == "23"
    assert distrokid.secim(distrokid.SOZ_ROLU, [("126", "Şarkı Sözleri"), ("197", "Müzik ve sözler"), ("125", "Müzik")])[0] == "125"
    assert distrokid.secim(distrokid.ICRACI, [("unselected", "Bir rol seç"), ("Keyboard", "Klavye"), ("Synthesizer", "Synthesizer")])[0] == "Synthesizer"


def test_yavas_sayfa():
    class Sayfa:
        def __init__(self, kotu):
            self.kotu, self.n = kotu, 0

        def goto(self, url, **k):
            self.n += 1
            if self.n <= self.kotu:
                raise TimeoutError("Page.goto: Timeout")

        def wait_for_timeout(self, ms):
            pass
    with contextlib.redirect_stdout(io.StringIO()):
        s = Sayfa(2)
        distrokid.git(s, "u")
        assert s.n == 3
        try:
            distrokid.git(Sayfa(9), "u")
            raise AssertionError("durmadi")
        except distrokid.Dur as e:
            assert "3 denemede" in str(e)
        with mock.patch.object(distrokid, "muzigimde", side_effect=distrokid.Dur("x")):
            assert distrokid.gorunuyor(None, "A") is False                     # after Done: unknown, not an end


def test_surucu_oku():
    with tarayici({"plak": True}) as (s, giden, _):
        r = distrokid.oku(s, "ArTist", 15, yeni=True)
        assert r["tamam"], r["eksik"]
        assert {b["id"]: b["metin"] for b in r["beyanlar"]} == BEYANLAR and not r["etiket_serbest"]   # its capitals: one more
        assert "Apple" not in str(r["eksik"]) and r["ekstra"] == ["legacy", "shazam", "socialmediapack"] and r["bilgi"]["alt1"] == "Ambient" and not giden
    with tarayici({"ai_yok": True}) as (s, giden, _):
        r = distrokid.oku(s, "Far Field", 10)
        assert not r["tamam"] and any("ai_hayir" in e for e in r["eksik"])


if __name__ == "__main__":
    for ad, f in sorted(globals().items()):
        if ad.startswith("test_") and callable(f):
            f()
            print("ok", ad)
