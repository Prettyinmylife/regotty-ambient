"""The automatic release, without making a sound or touching RouteNote: the album plans and names, whose turn it is,
the settings, and a whole run with the child processes (making a piece, the package, RouteNote) played by stand-ins."""
import datetime
import json
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "ambient"))
sys.path.insert(0, str(KOK / "ambient" / "yayin"))

import ayarlar  # noqa: E402
import liste  # noqa: E402
import otoyayin  # noqa: E402
import profil  # noqa: E402
import routenote  # noqa: E402
import spotify  # noqa: E402

D0 = datetime.date(2026, 12, 8)


def test_album_plani():
    for k, p in profil.PROFILLER.items():
        plan = profil.album_plani(k, 11)
        assert len(plan) == profil.PARCA_SAYISI == 10 and plan == profil.album_plani(k, 11)
        assert plan != profil.album_plani(k, 12)
        lo, hi = p["dakika"]
        for i, x in enumerate(plan):
            assert x["tarz"] in p["tarzlar"] and x["tarz"] not in profil.YASAK_TARZ, (k, x)
            assert lo <= x["dakika"] <= hi and x["dakika"] * 2 == int(x["dakika"] * 2) and x["tohum"] > 0
            if i:
                assert (x.get("doga"), x["tarz"]) != (plan[i - 1].get("doga"), plan[i - 1]["tarz"]) or k == "gurultu" and x["doga"] != plan[i - 1]["doga"]
        if p.get("dogalar"):                                                    # noise: every kind before one repeats
            turler = [x["doga"] for x in plan]
            assert set(turler[:len(p["dogalar"])]) == set(p["dogalar"]) and all(a != b for a, b in zip(turler, turler[1:]))
            assert all(x["dakika"] >= 2 for x in plan)                          # Spotify pays no noise under 2 min
        else:
            say = {t: [x["tarz"] for x in plan].count(t) for t in p["tarzlar"]}
            assert max(say.values()) <= 3 and all(a["tarz"] != b["tarz"] for a, b in zip(plan, plan[1:]))
    uyku = {t for s in range(30) for t in (x["tarz"] for x in profil.album_plani("uyku", s))}
    ambient = {t for s in range(30) for t in (x["tarz"] for x in profil.album_plani("ambient", s))}
    assert not uyku & ambient and not {"uyku", "uyku_ninni", "uyku_faz"} & ambient   # sleep never on an ambient album


def test_album_adi():
    for k in profil.PROFILLER:
        ad = profil.album_adi(k, 5, denetle=lambda s: liste.ad_denetle(s, ()))
        assert ad == profil.album_adi(k, 5) and not liste.ad_denetle(ad, ())
        ikinci = profil.album_adi(k, 5, mevcut=[ad.upper()])                   # taken (any case): another one
        assert ikinci != ad
    assert len({profil.album_adi("uyku", s) for s in range(40)}) > 25


def test_vadesi_gelen():
    hepsi = list(profil.PROFILLER)
    assert profil.vadesi_gelen([], hepsi, D0) == "uyku"                        # never released: in order
    assert profil.vadesi_gelen([], ["gurultu"], D0) == "gurultu" and profil.vadesi_gelen([], [], D0) is None
    plan = profil.sonraki_tarihler([], hepsi, D0, aralik=3, gun=7)
    assert [k for _, k in plan] == ["uyku", "ambient", "gurultu", "uyku", "ambient", "gurultu", "uyku"]
    albumler = [{"profil": "uyku", "tarih": D0.isoformat()}]
    assert profil.vadesi_gelen(albumler, hepsi, D0) is None                    # one album a day at most
    assert profil.vadesi_gelen(albumler, ["uyku"], D0 + datetime.timedelta(days=2)) is None
    assert profil.vadesi_gelen(albumler, ["uyku"], D0 + datetime.timedelta(days=3)) == "uyku"
    gec = [{"profil": "uyku", "tarih": "2026-11-01"}, {"profil": "ambient", "tarih": "2026-11-20"},
           {"profil": "gurultu", "tarih": "2026-10-01"}]
    assert profil.vadesi_gelen(gec, hepsi, D0) == "gurultu"                    # the one waiting longest first


@contextmanager
def ortam():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "cikti").mkdir()
        (d / "ayarlar.json").write_text(json.dumps({"SPOTIFY_CLIENT_ID": "x" * 32}), encoding="utf-8")
        with mock.patch.object(ayarlar, "CIKTI", d / "cikti"), mock.patch.object(ayarlar, "GECICI", d / "gecici"), \
                mock.patch.object(ayarlar, "PAKET", d / "paket"), mock.patch.object(otoyayin, "AYAR_DOSYA", d / "ayarlar.json"):
            yield d


def test_ayarlar():
    with ortam() as d:
        a = otoyayin.ayar_oku()
        assert a["aralik"] == 3 and a["gonder"] is True and otoyayin.aktifler(a) == []
        assert set(otoyayin.eksikler(a, "uyku")) == {"kapalı", "sanatçı adı yok", "besteci (yasal ad) yok"}
        _, hata = otoyayin.ayar_dogrula({"besteci": "Tek", "profiller": {"uyku": {"sanatci": "Night Owl"},
                                                                        "ambient": {"sanatci": "night owl"}}})
        assert any("ad ve soyad" in h for h in hata) and any("aynı sanatçı" in h for h in hata)
        _, hata = otoyayin.ayar_dogrula({"profiller": {"gurultu": {"sanatci": "Spotify Noise"}}})
        assert any("Kullanılamaz" in h for h in hata)                          # no brand in an artist name
        a, hata = otoyayin.ayar_dogrula({"besteci": "Ada  Lovelace", "aralik": 99, "saat": "7",
                                         "profiller": {"uyku": {"aktif": True, "sanatci": " Night Owl "}, "yok": {}}})
        assert not hata and a["besteci"] == "Ada Lovelace" and a["aralik"] == 30 and a["saat"] == 7
        otoyayin.ayar_yaz(a)
        v = json.loads((d / "ayarlar.json").read_text(encoding="utf-8"))
        assert v["SPOTIFY_CLIENT_ID"] == "x" * 32 and v["OTOYAYIN"]["profiller"]["uyku"]["sanatci"] == "Night Owl"
        assert otoyayin.aktifler(otoyayin.ayar_oku()) == ["uyku"]


class Sahte:
    """the child processes: a piece (its recipe and a wav; the very first one with a decoder comb), the package,
    RouteNote (its answers in order)"""

    def __init__(self, d, routenote_cevap=("GONDERILDI https://www.routenote.com/rn/edit_album/123",)):
        self.d, self.cagrilar, self.cevap, self.suphe_verildi = d, [], list(routenote_cevap), False

    def __call__(self, album, arg, zaman=None):
        self.cagrilar.append(list(arg))
        cikti = ayarlar.CIKTI
        if "uret" in arg:
            no = int(arg[arg.index("--no") + 1])
            suphe = not self.suphe_verildi
            self.suphe_verildi = True
            ad = f"Piece {no}"
            (cikti / f"{no} - {ad}.json").write_text(json.dumps({"no": no, "baslik": ad, "tarz": arg[arg.index("--tarz") + 1],
                                                                 "ai_izi_sonuc": "suphe" if suphe else "temiz"}), encoding="utf-8")
            (cikti / f"{no} - {ad}.wav").write_bytes(b"RIFF")
            return 0, [f"=== bitti: {no} - {ad}"]
        if "paket" in arg:
            out = self.d / "paket" / arg[arg.index("--ad") + 1]
            out.mkdir(parents=True, exist_ok=True)
            nolar = arg[arg.index("--no") + 1].split(",")
            (out / "routenote.json").write_text(json.dumps({"yayin": {"ad": arg[arg.index("--ad") + 1]},
                                                            "parcalar": [{"no": int(n)} for n in nolar]}), encoding="utf-8")
            return 0, [f"paket hazir: {out}"]
        assert "yayinla" in arg and Path(arg[-1]).is_dir()
        c = self.cevap.pop(0) if len(self.cevap) > 1 else self.cevap[0]       # the last answer stays
        return (0 if c.startswith(("GONDERILDI", "TASLAK")) else 3), ["ADIM 1 13 yeni", c]


def _hazirla(**profiller):
    a, hata = otoyayin.ayar_dogrula({"besteci": "Ada Lovelace", "profiller": profiller})
    assert not hata, hata
    otoyayin.ayar_yaz(a)


def test_bir_calisma():
    with ortam() as d:
        _hazirla(uyku={"aktif": True, "sanatci": "Night Owl", "yeni_profil": True},
                 ambient={"aktif": True, "sanatci": "Far Field"}, gurultu={"aktif": True, "sanatci": "Even Hum"})
        sahte = Sahte(d)
        with mock.patch.object(otoyayin, "_calistir", sahte), mock.patch.object(spotify, "durum", return_value={"bagli": False}):
            rapor = otoyayin.calistir(bugun=D0)
            v = otoyayin.durum_oku()
            album = v["albumler"][0]
            assert album["profil"] == "uyku" and album["durum"] == "gonderildi" and "gönderildi" in rapor
            assert album["link"].endswith("/edit_album/123")
            uret = [c for c in sahte.cagrilar if "uret" in c]
            assert len(uret) == 11                                             # the decoder comb: made again
            nolar = [x["no"] for x in album["plan"]]
            assert len(set(nolar)) == 10                                       # no 1 made again (its number freed)
            assert json.loads((ayarlar.CIKTI / "1 - Piece 1.json").read_text(encoding="utf-8"))["ai_izi_sonuc"] == "temiz"
            y = liste.yayin_oku()["parcalar"]
            assert all(y[str(n)]["durum"] == "dagitimciya_yuklendi" and y[str(n)]["profil"] == "uyku"
                       and y[str(n)]["sanatci"] == "Night Owl" for n in nolar)
            form = json.loads((Path(album["paket"]) / "routenote.json").read_text(encoding="utf-8"))
            assert form["otomatik"] == {"gonder": True, "yeni_profil": True, "genre": "New Age", "genre2": "Easy Listening",
                                        "profil": "uyku", "album": album["id"]}
            paket = next(c for c in sahte.cagrilar if "paket" in c)
            assert paket[paket.index("--besteci") + 1] == "Ada Lovelace" and paket[paket.index("--sanatci-adi") + 1] == "Night Owl"
            assert paket[paket.index("--stil") + 1] == "g" and paket[paket.index("--tema") + 1] == "uyku"   # the album cover
            assert otoyayin.ayar_oku()["profiller"]["uyku"]["yeni_profil"] is False   # the profile exists now

            n = len(sahte.cagrilar)
            assert otoyayin.calistir(bugun=D0) == "bugün yapılacak bir şey yok" and len(sahte.cagrilar) == n
            otoyayin.calistir(bugun=D0 + datetime.timedelta(days=1))
            assert otoyayin.durum_oku()["albumler"][-1]["profil"] == "ambient"
            assert "sırası gelmedi" in otoyayin.calistir(profil_adi="uyku", bugun=D0 + datetime.timedelta(days=2))


def test_durup_devam():
    with ortam() as d:
        _hazirla(gurultu={"aktif": True, "sanatci": "Even Hum"})
        sahte = Sahte(d, ["DUR RouteNote'a giriş yapılmamış.", "GONDERILDI https://www.routenote.com/rn/edit_album/9"])
        with mock.patch.object(otoyayin, "_calistir", sahte), mock.patch.object(spotify, "durum", return_value={"bagli": False}):
            otoyayin.calistir(bugun=D0)
            album = otoyayin.durum_oku()["albumler"][0]
            assert album["durum"] == "durdu" and "giriş" in album["mesaj"]
            uret = len([c for c in sahte.cagrilar if "uret" in c])
            otoyayin.calistir(bugun=D0)                                        # the same day: carried on, not redone
            album = otoyayin.durum_oku()["albumler"][0]
            assert album["durum"] == "gonderildi" and len([c for c in sahte.cagrilar if "uret" in c]) == uret
            assert len([c for c in sahte.cagrilar if "paket" in c]) == 1 and len(otoyayin.durum_oku()["albumler"]) == 1


def test_spotify_bul_ve_playlist_turu():
    with ortam() as d:
        _hazirla(gurultu={"aktif": True, "sanatci": "Even Hum"})
        with mock.patch.object(otoyayin, "_calistir", Sahte(d)), mock.patch.object(spotify, "durum", return_value={"bagli": False}):
            otoyayin.calistir(bugun=D0)
        album = otoyayin.durum_oku()["albumler"][0]

        def ara(q, limit=10):
            ad = q.split('track:"')[1].split('"')[0]
            return [{"uri": "spotify:track:" + "8" * 22, "ad": ad, "sanatcilar": ["Even Hum"], "album": "A Namesake's Album"},
                    {"uri": f"spotify:track:{int(ad.split()[-1]):022d}", "ad": ad, "sanatcilar": ["Even Hum"], "album": album["ad"].upper()},
                    {"uri": "spotify:track:" + "9" * 22, "ad": ad, "sanatcilar": ["Someone Else"]}]
        with mock.patch.object(spotify, "durum", return_value={"bagli": True}), mock.patch.object(spotify, "ara", side_effect=ara):
            assert otoyayin.spotify_bul(simdi=datetime.datetime.fromisoformat(album["gonderildi"])) == 0   # not a day yet
            sonra = datetime.datetime.fromisoformat(album["gonderildi"]) + datetime.timedelta(days=2)
            teslim = [{"no": x["no"], "baslik": x["baslik"], "tarz": "Sadece Gürültü / Doğa"} for x in album["plan"]]
            bekleyen = liste.kendi_bekleyen(teslim)
            assert len(bekleyen) == 10 and bekleyen[0]["sanatcilar"] == ["Even Hum"] and liste.kendi_yayinda(teslim) == []
            assert otoyayin.spotify_bul(simdi=sonra) == 10
        kendi = liste.kendi_yayinda(teslim)
        assert liste.kendi_bekleyen(teslim) == [] and not any("8" * 22 in p["uri"] for p in kendi)     # a namesake's is not yours
        assert len(kendi) == 10 and all(p["profil"] == "gurultu" and liste.parca_tema(p) == "gurultu" for p in kendi)
        assert liste.parca_tema({"tarz": "Derin Uyku", "profil": "ambient"}) == "ambient"   # the profile wins
        assert liste.parca_tema({"tarz": "Derin Uyku"}) == "uyku"


def test_spotify_bul_sanatci_sayfasindan():
    """a new album the search does not show yet is taken from the artist's page"""
    with ortam() as d:
        _hazirla(gurultu={"aktif": True, "sanatci": "Even Hum"})
        with mock.patch.object(otoyayin, "_calistir", Sahte(d)), mock.patch.object(spotify, "durum", return_value={"bagli": False}):
            otoyayin.calistir(bugun=D0)
        album = otoyayin.durum_oku()["albumler"][0]
        ilk = album["plan"][0]
        liste.yayin_guncelle(ilk["no"], spotify="spotify:track:" + "1" * 22, ad=ilk["baslik"], sanatcilar=["Even Hum"])

        def istek(yontem, yol, params=None, **k):
            if yol.startswith("/tracks/"):
                return {"artists": [{"id": "S1", "name": "Even Hum"}]}
            if yol == "/artists/S1/albums":
                return {"items": [{"id": "X", "name": "Other"}, {"id": "A1", "name": album["ad"]}]}
            assert yol == "/albums/A1", yol
            return {"name": album["ad"], "tracks": {"items": [
                {"uri": f"spotify:track:{i + 2:022d}", "name": x["baslik"], "artists": [{"name": "Even Hum"}]}
                for i, x in enumerate(album["plan"])]}}
        sonra = datetime.datetime.fromisoformat(album["gonderildi"]) + datetime.timedelta(days=2)
        with mock.patch.object(spotify, "durum", return_value={"bagli": True}), mock.patch.object(spotify, "ara", return_value=[]), \
                mock.patch.object(spotify, "istek", side_effect=istek):
            assert otoyayin.spotify_bul(simdi=sonra) == len(album["plan"]) - 1
        y = liste.yayin_oku()["parcalar"]
        assert all(y[str(x["no"])].get("spotify_uri") for x in album["plan"])


def test_tema_disi():
    s = liste.Secim(5, tema_disi=liste.TEMA_DISI["ambient"])
    adaylar = [{"uri": f"spotify:track:{i:022d}", "ad": ad, "sanatcilar": [sanatci], "sure_ms": 200_000}
               for i, (ad, sanatci) in enumerate([("Deep Sleep Piano", "A"), ("Weightless", "Sleep Fruits Music"),
                                                   ("Brown Noise 1", "B"), ("Glass Horizon", "C")], 1)]
    assert [s.dene(p) for p in adaylar] == [False, False, False, True] and s.atlanan["tema_disi"] == 3
    u = liste.Secim(5, tema_disi=liste.TEMA_DISI["uyku"])
    assert not u.dene(adaylar[2]) and u.dene(adaylar[0])                      # sleep takes sleep, not noise
    for ad in ("Focus Flow", "Studying", "Deep Concentration", "Morning Energy"):  # ... and no focus / study track
        assert liste.TEMA_DISI["uyku"].search(ad), ad
    assert not liste.TEMA_DISI["uyku"].search("Drift Into Your Dreams")
    assert liste.TEMA_DISI.get("gurultu") is None


def test_routenote_paket():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "routenote.json").write_text(json.dumps({
            "yayin": {"ad": "Quiet Hours", "ana_sanatci": "Night Owl", "c_satiri": "2026 Ada Lovelace", "p_satiri": "2026 Owl Records",
                      "label": "Owl Records"},
            "parcalar": [{"dosya": "01 - A.flac", "ad": "A", "besteci": "DOLDUR (senin yasal adın)"}],
            "otomatik": {"gonder": True, "genre": "New Age"}}), encoding="utf-8")
        P = routenote.Paket(d)
        assert P.oto["gonder"] and P.album is None and routenote.sahip(P.y["c_satiri"]) == "Ada Lovelace"
        try:
            routenote.besteci(P)
            assert False
        except routenote.Dur as e:
            assert "yasal" in str(e)
        P.parcalar[0]["besteci"] = "Ada Lovelace"
        assert routenote.besteci(P) == "Ada Lovelace" and routenote.ad_soyad("Ada King Lovelace") == ("Ada King", "Lovelace")
        P.kaydet(album="77", bitti=["yeni", "bilgi"])
        assert routenote.Paket(d).album == "77"
        assert routenote.yarim_gruplar(["yeni", "bilgi", "bilgi_tamamla"]) == ["yeni"]     # a group half done: again
        assert routenote.yarim_gruplar(["yeni", "bilgi", "bilgi_tamamla", "bilgi_kaydet"])[-1] == "bilgi_kaydet"
        assert routenote.ciddi_bayraklar(P, {"1": {"copyright": ["x"], "sound": []}}) == ["A"]
        assert routenote.ciddi_bayraklar(P, {"1": {"sound": ["instrumental"]}}) == []
    # the track details page as RouteNote gave it on 08.12: titles in the rows' order, audio in the order uploads ended
    parcalar = [{"ad": a, "sure_sn": s} for a, s in (("Evening Snow", 428.1), ("Sleepy Tide", 310.5), ("Slumber", 248.6))]
    satirlar = [{"i": 0, "src": "x/030-0Slumber_9.flac", "sure": "4:09", "ad": "Evening Snow", "no": "1"},
                {"i": 1, "src": "x/010-0Evening0Snow_9.flac", "sure": "7:08", "ad": "Sleepy Tide", "no": "2"},
                {"i": 2, "src": "x/020-0Sleepy0Tide_9.flac", "sure": "5:10", "ad": "Slumber", "no": "3"}]
    es = routenote.satir_eslesmesi(satirlar, parcalar)
    assert es == {0: 2, 1: 0, 2: 1}                                                       # each row by its own audio
    assert len(routenote.eslesmeyenler(satirlar, es, parcalar)) == 3                      # -> stopped, never "fixed"
    duzgun = [dict(satirlar[1], i=0, ad="Evening Snow", no="1"), dict(satirlar[2], i=1, ad="Sleepy Tide", no="2"),
              dict(satirlar[0], i=2, ad="Slumber", no="3")]
    assert routenote.eslesmeyenler(duzgun, routenote.satir_eslesmesi(duzgun, parcalar), parcalar) == []
    for bozuk in ([dict(satirlar[0], sure="6:00")] + satirlar[1:],                        # a length that is not its own
                  satirlar[:2],                                                           # a track missing
                  [dict(satirlar[0], src="x/010-0Evening0Snow_1.flac")] + satirlar[1:],   # one audio twice
                  [dict(satirlar[0], src="x/garip.flac")] + satirlar[1:]):                 # a name it cannot read
        try:
            routenote.satir_eslesmesi(bozuk, parcalar)
            assert False, bozuk
        except routenote.Dur:
            pass
    # the overview page's track list (08.12): right, then the scrambled draft of that day
    satir = "Track No.{} {} Track Title: Not Explicit {} Artist Primary XXABC26{:05d} View Track Details Edit Track Details"
    dogru = " ".join(satir.format(i, z, a, i) for i, (z, a) in enumerate((("7.08", "Evening Snow"), ("5.10", "Sleepy Tide"),
                                                                        ("4.09", "Slumber")), 1))
    assert routenote.ozet_sorunlari("Track Data " + dogru + " Learn more", parcalar, "Artist") == []
    karisik = " ".join(satir.format(i, z, a, i) for i, (z, a) in enumerate((("4.09", "Evening Snow"), ("7.08", "Sleepy Tide"),
                                                                          ("5.10", "Slumber")), 1))
    assert len(routenote.ozet_sorunlari(karisik, parcalar, "Artist")) == 3          # every length wrong -> no Distribute
    assert routenote.ozet_sorunlari(dogru.split(" Track No.3")[0], parcalar, "Artist") == ["özet sayfasında 2 parça var, pakette 3"]
    assert routenote.ozet_sorunlari(dogru, parcalar, "Someone")                      # the artist must follow the title
    assert routenote.GONDER_METIN.match("Distribute") and routenote.GONDER_METIN.match(" Submit Release ")
    assert not routenote.GONDER_METIN.match("Distribute later") and routenote.PORT != 9333


if __name__ == "__main__":
    for ad, f in sorted(globals().items()):
        if ad.startswith("test_") and callable(f):
            f()
            print("ok", ad)
