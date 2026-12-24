"""The page's server, end to end over HTTP on a free port, in temp folders (no real Spotify, no jobs started): release
states, Playlist Studio's sandwich / names / cover, the Spotify sign-in redirects, the waveform, the noise style's
limits.
    python tests/test_sunucu.py        (or: python tests/hepsi.py)"""
import http.client
import json
import os
import sys
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

import numpy as np

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "ambient"))

import ayarlar  # noqa: E402
import soundfile as sf  # noqa: E402
import spotify  # noqa: E402
import sunucu  # noqa: E402

CID = "0123456789abcdef0123456789abcdef"
LINK = "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC?si=abc"


@contextmanager
def sunucu_ac():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        cikti = d / "cikti"; cikti.mkdir()
        rng = np.random.default_rng(1)
        for no, ad, tarz in ((1, "Quiet Harbor", "Sakin Piyano"), (2, "Brown Noise for Sleep", "Sadece Gürültü / Doğa")):
            sf.write(cikti / f"{no} - {ad}.wav", (rng.standard_normal((44100 * 3, 2)) * 0.1).astype(np.float32), 44100)
            (cikti / f"{no} - {ad}.json").write_text(json.dumps({"tarz_adi": tarz, "olcum": {"sure_sn": 3.0, "lufs": -20},
                                                                  "tohum": no, "doga": "yok"}), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "SPOTIFY_CLIENT_ID"}
        env["SPOTIFY_CLIENT_ID"] = CID
        with mock.patch.object(ayarlar, "CIKTI", cikti), mock.patch.object(ayarlar, "PAKET", d / "paket"), \
                mock.patch.object(spotify, "TOKEN_DOSYA", d / "spotify.json"), \
                mock.patch.object(spotify, "AYAR_DOSYA", d / "ayarlar.json"), \
                mock.patch.object(sunucu, "DALGA_DIR", d / "dalga"), mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(spotify.requests, "request", side_effect=AssertionError("Spotify'a gerçek istek")), \
                mock.patch.object(spotify.requests, "post", side_effect=AssertionError("Spotify'a gerçek istek")):
            srv = sunucu.ThreadingHTTPServer(("127.0.0.1", 0), sunucu.Isleyici)
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                yield srv.server_address[1], d
            finally:
                srv.shutdown(); srv.server_close()


def iste(port, yontem, yol, govde=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    b = json.dumps(govde).encode() if govde is not None else None
    c.request(yontem, yol, body=b, headers={"Content-Type": "application/json"} if b else {})
    r = c.getresponse()
    veri = r.read()
    tur = r.getheader("Content-Type") or ""
    c.close()
    return r.status, (json.loads(veri) if "json" in tur else veri), dict(r.getheaders())


def test_yayin_ve_kendi_parcalar():
    with sunucu_ac() as (port, d):
        k, v, _ = iste(port, "GET", "/api/ambient/yayin")
        assert k == 200 and [p["durum"] for p in v["parcalar"]] == ["uretildi", "uretildi"]
        assert v["haftalik"]["yuklenen"] == 0 and [x["k"] for x in v["durumlar"]][-1] == "yayinda"
        k, v, _ = iste(port, "POST", "/api/ambient/yayin", {"no": 1, "spotify": "https://open.spotify.com/album/4uLU6hMCjMI75M1A2tKUQC"})
        assert k == 400
        k, v, _ = iste(port, "POST", "/api/ambient/yayin", {"no": 9, "durum": "paketlendi"})
        assert k == 404
        k, v, _ = iste(port, "POST", "/api/ambient/yayin", {"no": 1, "spotify": LINK})
        assert k == 200 and next(p for p in v["parcalar"] if p["no"] == 1)["durum"] == "yayinda"
        k, v, _ = iste(port, "POST", "/api/ambient/yayin", {"no": 2, "durum": "dagitimciya_yuklendi"})
        assert v["haftalik"] == {"gun": 7, "yuklenen": 1, "gurultu": 1}
        k, v, _ = iste(port, "GET", "/api/ambient/liste/kendi")
        assert k == 200 and [p["uri"] for p in v["kendi"]] == ["spotify:track:4uLU6hMCjMI75M1A2tKUQC"]
        assert [p["no"] for p in v["bekleyen"]] == [2]                              # sent, no link yet: shown as waiting
        with mock.patch.object(sunucu.spotify, "durum", return_value={"bagli": False}):
            assert iste(port, "POST", "/api/ambient/liste/kendi/bul", {})[0] == 401
        with mock.patch.object(sunucu.spotify, "durum", return_value={"bagli": True}), \
                mock.patch.object(sunucu.otoyayin, "spotify_bul", return_value=3) as bul:
            k, v, _ = iste(port, "POST", "/api/ambient/liste/kendi/bul", {})
            assert k == 200 and v["bulunan"] == 3 and len(v["kendi"]) == 1 and bul.call_args.args == (60, 0)
        assert (d / "cikti" / "_yayin.json").exists()
        k, v, _ = iste(port, "GET", "/api/ambient/teslimler")                       # the state file is not a piece
        assert k == 200 and len(v["teslimler"]) == 2


def test_sandwich_isim_kapak():
    with sunucu_ac() as (port, _):
        tan = [{"uri": f"spotify:track:{i:022d}", "ad": f"T{i}", "sanatcilar": [f"A{i % 7}"]} for i in range(40)]
        kendi = [{"uri": f"spotify:track:{'k' * 21}{i}", "ad": f"K{i}", "sanatcilar": ["Me"]} for i in range(5)]
        k, v, _ = iste(port, "POST", "/api/ambient/liste/sandwich", {"kendi": kendi, "taninmis": tan, "oran": 0.12, "tohum": 3})
        assert k == 200 and v["ihlaller"] == [] and v["istatistik"]["kendi"] == 5 and len(v["sira"]) == 45
        k, v2, _ = iste(port, "POST", "/api/ambient/liste/sandwich", {"kendi": kendi, "taninmis": tan, "oran": 0.12, "tohum": 3})
        assert [p["uri"] for p in v2["sira"]] == [p["uri"] for p in v["sira"]]
        k, _, _ = iste(port, "POST", "/api/ambient/liste/sandwich", {"kendi": [], "taninmis": [], "oran": "x"})
        assert k == 400
        sira = v["sira"]
        sira[0], sira[1] = sira[1], sira[0]
        ilk_kendi = next(i for i, p in enumerate(sira) if p["tur"] == "kendi")
        sira.insert(0, sira.pop(ilk_kendi))                                        # dragged to the top: a rule broken
        k, v, _ = iste(port, "POST", "/api/ambient/liste/denetle", {"sira": sira})
        assert k == 200 and any(i["kural"] == "bas" for i in v["ihlaller"]) and v["istatistik"]["kendi"] == 5
        k, v, _ = iste(port, "POST", "/api/ambient/liste/isim", {"tema": "uyku", "tohum": 4, "parcaSayisi": 45, "sureDk": 160})
        assert k == 200 and len(v["adlar"]) == 5 and v["aciklama"] and "uyku" in v["temalar"]
        k, v, _ = iste(port, "POST", "/api/ambient/liste/isim", {"ad": "Official Spotify Sleep", "aciklama": "ok"})
        assert k == 200 and len(v["ad"]) >= 2 and v["aciklama"] == []
        k, v, _ = iste(port, "POST", "/api/ambient/liste/isim", {"tema": "yok"})
        assert k == 400
        k, veri, h = iste(port, "GET", "/api/ambient/liste/kapak?ad=Deep%20Sleep&tohum=5&yazi=1")
        assert k == 200 and h["Content-Type"] == "image/jpeg" and veri[:3] == b"\xff\xd8\xff" and len(veri) < 192 * 1024
        k, ikon, h = iste(port, "GET", "/api/ambient/liste/kapak?ad=Deep%20Sleep&tohum=5&yazi=1&stil=ikon&tema=uyku")
        assert k == 200 and h["Content-Type"] == "image/jpeg" and ikon[:3] == b"\xff\xd8\xff" and ikon != veri
        k, baska, _ = iste(port, "GET", "/api/ambient/liste/kapak?ad=Deep%20Sleep&tohum=5&yazi=1&stil=ikon&tema=gurultu")
        assert k == 200 and baska != ikon                                             # the type's glyph and colours
        k, film, h = iste(port, "GET", "/api/ambient/liste/kapak?ad=Deep%20Sleep&tohum=5&yazi=1&stil=film&tema=uyku")
        assert k == 200 and h["Content-Type"] == "image/jpeg" and film[:3] == b"\xff\xd8\xff" and film not in (veri, ikon)
        k, bilinmez, _ = iste(port, "GET", "/api/ambient/liste/kapak?ad=Deep%20Sleep&tohum=5&yazi=1&stil=garip")
        assert k == 200 and bilinmez == veri                                          # an unknown style: the landscape


def test_olustur():
    with sunucu_ac() as (port, _):
        uris = [f"spotify:track:{i:022d}" for i in range(10)]
        k, v, _ = iste(port, "POST", "/api/ambient/liste/olustur", {"ad": "Sleep with Max Richter", "uris": uris,
                                                                    "sanatcilar": ["Max Richter"]})
        assert k == 400 and "Max Richter" in v["error"]
        k, v, _ = iste(port, "POST", "/api/ambient/liste/olustur", {"ad": "Deep Sleep · Soft Piano", "uris": uris + uris[:1]})
        assert k == 400
        k, v, _ = iste(port, "POST", "/api/ambient/liste/olustur", {"ad": "Deep Sleep · Soft Piano", "uris": uris})
        assert k == 401 and v["girisGerekli"]                                       # not signed in
        with mock.patch.object(spotify, "liste_olustur", side_effect=spotify.SpotifyHata(spotify.LIMIT_403, 403)):
            k, v, _ = iste(port, "POST", "/api/ambient/liste/olustur", {"ad": "Deep Sleep · Soft Piano", "uris": uris,
                                                                        "kapak": {"tohum": 2, "yazi": False}})
        assert k == 403 and v["limit"] and v["uriListesi"].split("\n") == uris and "Premium" in v["error"]
        with mock.patch.object(spotify, "liste_olustur", return_value={"id": "P", "link": "L", "eklenen": 10, "kapak": "yuklendi"}) as m:
            k, v, _ = iste(port, "POST", "/api/ambient/liste/olustur", {"ad": "Deep Sleep · Soft Piano", "aciklama": "Calm.",
                                                                        "uris": uris, "kapak": {"tohum": 2}})
        assert k == 200 and v["eklenen"] == 10
        a = m.call_args[0]
        assert a[0] == "Deep Sleep · Soft Piano" and a[2] == uris and a[4][:3] == b"\xff\xd8\xff"


def test_spotify_giris_yonlendirmeleri():
    with sunucu_ac() as (port, d):
        k, v, _ = iste(port, "GET", "/api/ambient/spotify/durum")
        assert k == 200 and not v["bagli"] and v["redirectUri"] == f"http://127.0.0.1:{port}/spotify/callback"
        k, v, _ = iste(port, "GET", "/api/ambient/spotify/giris?json=1")
        q = parse_qs(urlparse(v["url"]).query)
        assert k == 200 and q["redirect_uri"] == [f"http://127.0.0.1:{port}/spotify/callback"]
        k, _, h = iste(port, "GET", "/api/ambient/spotify/giris")
        assert k == 302 and h["Location"].startswith(spotify.AUTH_URL)
        k, _, h = iste(port, "GET", "/spotify/callback?code=x&state=sahte")
        assert k == 302 and h["Location"].startswith("/#/ayarlar?spotify=hata")
        k, _, h = iste(port, "GET", "/spotify/callback?error=access_denied&state=x")
        assert k == 302 and "spotify=hata" in h["Location"]
        k, v, _ = iste(port, "POST", "/api/ambient/spotify/ara", {"q": "rain"})
        assert k == 401
        k, v, _ = iste(port, "POST", "/api/ambient/spotify/clientid", {"clientId": "bozuk"})
        assert k == 400
        with mock.patch.dict(os.environ, {}, clear=True):
            k, v, _ = iste(port, "POST", "/api/ambient/spotify/clientid", {"clientId": CID})
            assert k == 200 and v["clientId"] == CID
            assert json.loads((d / "ayarlar.json").read_text(encoding="utf-8"))["SPOTIFY_CLIENT_ID"] == CID
        k, v, _ = iste(port, "POST", "/api/ambient/spotify/cikis", {})
        assert k == 200 and not v["bagli"]


def test_dalga_ve_durum():
    with sunucu_ac() as (port, d):
        k, v, _ = iste(port, "GET", "/api/ambient/dalga/1%20-%20Quiet%20Harbor.wav")
        assert k == 200 and len(v["tepeler"]) == 240 and max(v["tepeler"]) == 1.0 and v["sure"] == 3.0
        assert list((d / "dalga").glob("*.json"))
        k, v2, _ = iste(port, "GET", "/api/ambient/dalga/1%20-%20Quiet%20Harbor.mp3")    # no mp3: the wav's
        assert k == 200 and v2 == v
        for kotu in ("..%2Fx.wav", "_yayin.json", "1%20-%20Yok.wav"):
            k, _, _ = iste(port, "GET", f"/api/ambient/dalga/{kotu}")
            assert k == 404, kotu
        k, v, _ = iste(port, "GET", "/api/ambient/durum")
        assert k == 200 and {"kutuphane", "cikti", "eklentiler", "vital", "ffmpeg"} <= set(v)


def test_gurultu_sinirlari():
    with sunucu_ac() as (port, _), mock.patch.object(sunucu.subprocess, "Popen", side_effect=AssertionError("iş başlatıldı")):
        k, v, _ = iste(port, "POST", "/api/ambient/baslat", {"tarz": "gurultu", "dakika": 1, "doga": "kahve"})
        assert k == 400 and "2 dakika" in v["error"]
        k, v, _ = iste(port, "POST", "/api/ambient/baslat", {"tarz": "gurultu", "dakika": 5, "doga": "yok"})
        assert k == 400
        k, v, _ = iste(port, "POST", "/api/ambient/baslat", {"tarz": "uyku_ninni", "dakika": 5, "doga": "uzay"})
        assert k == 400


def test_otomatik_doldur():
    def u(i):
        return f"spotify:track:{i:022d}"
    with sunucu_ac() as (port, _):
        iste(port, "POST", "/api/ambient/yayin", {"no": 1, "spotify": LINK})        # one of mine is out
        k, v, _ = iste(port, "GET", "/api/ambient/liste/kendi")
        assert k == 200 and v["tema"] == "piyano"
        k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", {"kaynak": "arama", "tema": "uyku", "adet": 5})
        assert k == 401 and v["girisGerekli"]
        k, v, _ = iste(port, "POST", "/api/ambient/liste/populer", {"tema": "gurultu"})
        assert k == 401
        k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", {"kaynak": "havuz", "tema": "yok", "adet": 5})
        assert k == 400
        k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", {"kaynak": "havuz", "tema": "uyku", "adet": 5,
                                                                     "listeler": [["çöp"]]})
        assert k == 400
        govde = {"kaynak": "havuz", "tema": "uyku", "adet": 3, "mevcut": [{"uri": u(4)}],
                 "listeler": [[u(1), LINK, u(2), u(3)], "\n".join([u(3), u(4)])]}
        k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", govde)       # not signed in: bare links
        assert k == 200 and [p["uri"] for p in v["parcalar"]] == [u(3), u(1), u(2)]
        assert v["notlar"][0] == "Havuzda 5 parça; 1 tanesi birden çok listede" and any("bağlı değil" in n for n in v["notlar"])

        def yarim(havuz, secim):                                                   # Spotify's limit hit half way
            secim.dene({"uri": havuz[0]["uri"], "ad": "X", "sanatcilar": ["S"]})
            raise spotify.SpotifyHata("Spotify istek sınırı doldu; 30 sn sonra yeniden dene", 429)
        with mock.patch.object(spotify, "durum", return_value={"bagli": True}), \
                mock.patch.object(spotify, "otomatik_havuz", side_effect=yarim):
            k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", govde)
        assert k == 200 and [p["uri"] for p in v["parcalar"]] == [u(3)] and any("bulunanlar eklendi" in n for n in v["notlar"])

        def kesik(sorgular, secim):                                                # Spotify hiccups after a few
            for i, sn in ((11, 400), (12, 90), (13, 400)):
                secim.dene({"uri": u(i), "ad": f"N{i}", "sanatcilar": [f"S{i}"], "sure_ms": sn * 1000})
            raise spotify.SpotifyHata("Spotify 502: Bad gateway", 502)
        istek = {"kaynak": "arama", "tema": "gurultu", "adet": 3, "kalanSureMs": 15 * 60_000}
        with mock.patch.object(spotify, "otomatik_arama", side_effect=kesik):
            k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", istek)
            assert k == 200 and [p["ad"] for p in v["parcalar"]] == ["N11", "N13", "N12"]   # the long ones first
            assert any("bulunanlar eklendi" in n for n in v["notlar"])
            assert any("Süre hedefine 0 sa 1 dk eksik" in n for n in v["notlar"])
            k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", {**istek, "kalanSureMs": "x"})
            assert k == 400


def test_sandwich_uzunluk():
    with sunucu_ac() as (port, _):
        tan = [{"uri": f"spotify:track:{i:022d}", "ad": f"T{i}", "sanatcilar": [f"A{i % 7}"]} for i in range(230)]
        kendi = [{"uri": f"spotify:track:{'k' * 21}{i}", "ad": f"K{i}", "sanatcilar": ["Me"]} for i in range(4)]
        k, v, _ = iste(port, "POST", "/api/ambient/liste/sandwich", {"kendi": kendi, "taninmis": tan, "oran": 0.12,
                                                                     "uzunluk": 200, "tohum": 2})
        assert k == 200 and len(v["sira"]) == 200 and v["istatistik"]["kendi"] == 4 and v["ihlaller"] == []
        assert v["istatistik"]["hedef_taninmis"] == 196 and v["istatistik"]["kesilen_taninmis"] == 34
        k, v, _ = iste(port, "POST", "/api/ambient/liste/sandwich", {"kendi": kendi, "taninmis": tan, "uzunluk": "x"})
        assert k == 400


def test_kayit_engel_ve_tekrar():
    def u(i):
        return f"spotify:track:{i:022d}"
    with sunucu_ac() as (port, _):
        iste(port, "POST", "/api/ambient/yayin", {"no": 1, "spotify": LINK})
        k, v, _ = iste(port, "GET", "/api/ambient/liste/kendi")
        assert v["kendi"][0]["tema"] == "piyano"
        k, v, _ = iste(port, "GET", "/api/ambient/liste/gecmis")
        sozlu = v.pop("sozluSanatcilar")
        assert k == 200 and v == {"listeler": [], "kullanilan": 0, "kullanilanUriler": [], "kendiKullanilan": 0, "engelli": []}
        assert "drake" in sozlu and sozlu == sorted(sozlu)                           # the page cleans drafts of them
        k, v, _ = iste(port, "POST", "/api/ambient/liste/kaydet", {"ad": "Deep Sleep · Soft Piano", "tema": "uyku",
                                                                   "uris": [u(3), LINK]})       # mine is not counted
        assert k == 200 and v["kullanilan"] == 1 and v["listeler"][0]["parca"] == 1 and v["listeler"][0]["tema"] == "uyku"
        assert v["kullanilanUriler"] == [u(3)] and v["kendiKullanilan"] == 1
        k, v, _ = iste(port, "GET", "/api/ambient/liste/kendi")                      # mine leaves the list of unused ones
        assert v["kendi"][0]["kullanildi"] == ["Deep Sleep · Soft Piano"]
        k, v, _ = iste(port, "POST", "/api/ambient/liste/engelle", {"sanatci": "Drake"})
        assert k == 200 and v["engelli"] == ["Drake"]
        govde = {"kaynak": "havuz", "tema": "uyku", "adet": 3, "mevcut": [{"uri": u(4)}],
                 "listeler": [[u(1), LINK, u(2), u(3)], [u(3), u(4)]]}
        k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", govde)       # u(3): in another playlist, never again
        assert k == 200 and [p["uri"] for p in v["parcalar"]] == [u(1), u(2)]
        assert not any("yeniden kullanıldı" in n for n in v["notlar"]) and any("başka bir listende" in n for n in v["notlar"])
        govde["digerTaslaklar"] = [u(1)]                                           # and one in another draft
        k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", {**govde, "adet": 1})
        assert [p["uri"] for p in v["parcalar"]] == [u(2)]
        uris = [u(i) for i in range(10, 20)]
        with mock.patch.object(spotify, "liste_olustur", return_value={"id": "P9", "link": "L9", "eklenen": 10}):
            k, v, _ = iste(port, "POST", "/api/ambient/liste/olustur", {"ad": "White Noise · Fan Sound", "tema": "gurultu",
                                                                        "uris": uris})
        assert k == 200
        k, v, _ = iste(port, "GET", "/api/ambient/liste/gecmis")
        assert [x["id"] for x in v["listeler"]] == ["elle:uyku:Deep Sleep · Soft Piano", "P9"] and v["kullanilan"] == 11
        with mock.patch.object(spotify, "liste_olustur", return_value={"id": "P10", "link": "L10", "eklenen": 2}) as yap:
            k, v, _ = iste(port, "POST", "/api/ambient/liste/olustur", {"ad": "White Noise · Fan Hum", "tema": "gurultu",
                                                                        "uris": [u(30), u(12)]})
            assert k == 409 and v["kullanilmis"] == [u(12)] and not yap.called          # used once: refused
            k, v, _ = iste(port, "POST", "/api/ambient/liste/olustur", {"ad": "White Noise · Fan Hum", "tema": "gurultu",
                                                                        "uris": [u(30), LINK]})
            assert k == 409 and not yap.called                                         # so is your own used track
        k, v, _ = iste(port, "POST", "/api/ambient/liste/engelle", {"sanatci": "drake", "kaldir": True})
        assert v["engelli"] == []
        k, v, _ = iste(port, "POST", "/api/ambient/liste/engelle", {"sanatci": ""})
        assert k == 400


def test_zincirle_doldur():
    with sunucu_ac() as (port, _):
        govde = {"kaynak": "zincir", "tema": "uyku", "adet": 3}
        k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", govde)
        assert k == 400 and "başlangıç" in v["error"]

        def zincir(baslangic, secim, tohum, her, en_cok, uygun):
            assert baslangic == "Calmly" and her == 2 and secim.sanatci_sinir == 2
            assert not uygun("Drake") and not uygun("Brown Noise Lab") and uygun("Brainy")   # singers / noise kept out
            for i, s in enumerate(("Calmly", "Calmly", "Brainy")):
                secim.dene({"uri": f"spotify:track:{i:022d}", "ad": f"P{i}", "sanatcilar": [s], "sure_ms": 200_000})
            return ["Calmly", "Brainy"]
        with mock.patch.object(spotify, "otomatik_zincir", side_effect=zincir):
            k, v, _ = iste(port, "POST", "/api/ambient/liste/otomatik", {**govde, "baslangic": " Calmly ", "herSanatci": 2})
        assert k == 200 and len(v["parcalar"]) == 3 and any(n.startswith("Zincir (2 sanatçı): Calmly → Brainy") for n in v["notlar"])


def test_otoyayin_uclari():
    import otoyayin
    with sunucu_ac() as (port, d), mock.patch.object(otoyayin, "AYAR_DOSYA", d / "ayarlar.json"), \
            mock.patch.object(ayarlar, "GECICI", d / "gecici"):
        k, v, _ = iste(port, "GET", "/api/ambient/otoyayin")
        assert k == 200 and set(v["profiller"]) == {"uyku", "ambient", "gurultu"} and v["albumler"] == []
        assert v["parcaSayisi"] == 10 and v["siradaki"] == [] and not v["calisiyor"] and "Derin Uyku" in v["profiller"]["uyku"]["tarzlar"]
        assert "beyaz gürültü" in v["profiller"]["gurultu"]["dogalar"] and v["profiller"]["uyku"]["eksik"]
        k, v, _ = iste(port, "POST", "/api/ambient/otoyayin/ayar", {"profiller": {"uyku": {"sanatci": "A B"}, "ambient": {"sanatci": "a b"}}})
        assert k == 400 and "aynı sanatçı" in v["error"]
        k, v, _ = iste(port, "POST", "/api/ambient/otoyayin/ayar", {"besteci": "Ada Lovelace",
                                                                     "profiller": {"uyku": {"aktif": True, "sanatci": "Night Owl"}}})
        assert k == 200 and v["profiller"]["uyku"]["eksik"] == [] and v["siradaki"][0]["profil"] == "uyku"
        assert json.loads((d / "ayarlar.json").read_text(encoding="utf-8"))["OTOYAYIN"]["besteci"] == "Ada Lovelace"
        k, v, _ = iste(port, "POST", "/api/ambient/otoyayin/baslat", {"profil": "yok"})
        assert k == 400
        k, v, _ = iste(port, "POST", "/api/ambient/otoyayin/baslat", {"profil": "ambient"})   # not set up: refused
        assert k == 400 and "sanatçı adı yok" in v["error"]
        k, v, _ = iste(port, "POST", "/api/ambient/otoyayin/routenote", {"islem": "sil"})
        assert k == 400
        k, v, _ = iste(port, "GET", "/api/ambient/otoyayin/log?id=../../x")
        assert k == 400
        k, v, _ = iste(port, "GET", "/api/ambient/otoyayin/log?id=uyku-20261208-0001")
        assert k == 200 and v["satirlar"] == []
        k, v, _ = iste(port, "POST", "/api/ambient/otoyayin/yeniden", {"id": "yok"})
        assert k == 404


def test_distrokid_uclari():
    import distrokid_yayin as dk
    import otoyayin
    u = "/api/ambient/distrokid"
    with sunucu_ac() as (port, d), mock.patch.object(otoyayin, "AYAR_DOSYA", d / "ayarlar.json"), \
            mock.patch.object(ayarlar, "GECICI", d / "gecici"):
        k, v, _ = iste(port, "GET", u)
        assert k == 200 and v["albumler"] == [] and v["form"] is None and "kapalı" in v["eksik"] and "beyanlar" not in v["ayar"]
        k, v, _ = iste(port, "POST", u + "/ayar", {"besteci": "Tek"})
        assert k == 400 and "soyad" in v["error"]
        k, v, _ = iste(port, "POST", u + "/ayar", {"besteci": "Ada Lovelace", "sanatci": "Far Field", "aktif": True, "parca_min": 11})
        assert k == 200 and v["ayar"]["parca_min"] == 11 and v["eksik"] == ["form henüz okunmadı"]
        k, v, _ = iste(port, "POST", u + "/baslat", {"simdi": True})           # not ready: refused, nothing started
        assert k == 400 and "form" in v["error"]
        dk.form_dosyasi().parent.mkdir(parents=True, exist_ok=True)
        dk.form_dosyasi().write_text(json.dumps({"tarih": "x", "tamam": True, "beyanlar": [{"id": "areyousuretandc", "metin": "I agree."}]}), encoding="utf-8")
        k, v, _ = iste(port, "GET", u)
        assert v["beyanlar"] == [{"id": "areyousuretandc", "metin": "I agree.", "onayli": False}] and v["eksik"] == ["onaylanmamış beyan var"]
        k, v, _ = iste(port, "POST", u + "/beyan", {"onay": {"areyousuretandc": "I do not agree."}})
        assert k == 400
        k, v, _ = iste(port, "POST", u + "/beyan", {"onay": {"areyousuretandc": "I agree."}})
        assert k == 200 and v["beyanlar"][0]["onayli"] and v["eksik"] == []
        otoyayin.album_guncelle({"id": "dk-1", "hat": "distrokid", "profil": "ambient", "durum": "durdu", "tarih": "2026-12-17", "ad": "X",
                                 "sanatci": "Far Field", "plan": []})
        k, v, _ = iste(port, "GET", u)
        assert [x["id"] for x in v["albumler"]] == ["dk-1"]
        k, v, _ = iste(port, "GET", "/api/ambient/otoyayin")                   # not in RouteNote's tab
        assert v["albumler"] == []
        k, v, _ = iste(port, "POST", u + "/vazgec", {"id": "dk-1"})
        assert k == 200 and v["albumler"][0]["durum"] == "iptal"
        for uc, g, beklenen in (("pencere", {"islem": "sil"}, 400), ("yeniden", {"id": "yok"}, 404), ("vazgec", {"id": "dk-1"}, 404), ("yok", {}, 404)):
            assert iste(port, "POST", f"{u}/{uc}", g)[0] == beklenen, uc


if __name__ == "__main__":
    for ad, f in sorted(globals().items()):
        if ad.startswith("test_") and callable(f):
            f(); print("ok", ad)
