"""spotify.py with requests mocked -- not one real call to Spotify: the PKCE sign-in, the token refresh, a 429 waited
out, a 403 explained, a playlist built 100 tracks at a time with its cover.
    python tests/test_spotify.py        (or: python tests/hepsi.py)"""
import base64
import json
import os
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "ambient"))

import spotify  # noqa: E402

CID = "0123456789abcdef0123456789abcdef"


class Yanit:
    def __init__(self, durum=200, veri=None, basliklar=None):
        self.status_code = durum
        self._veri = veri
        self.headers = basliklar or {}
        self.content = b"" if veri is None else json.dumps(veri).encode()
        self.text = self.content.decode()

    def json(self):
        if self._veri is None:
            raise ValueError("bos")
        return self._veri


class Sahte:
    """requests.post / requests.request: answers from a list, every call recorded; an unexpected call fails"""

    def __init__(self):
        self.cagrilar, self.yanitlar = [], []
        self._kilit = threading.Lock()                                             # the auto fill looks up in threads

    def ekle(self, yontem, url_parca, yanit):
        self.yanitlar.append((yontem, url_parca, yanit))

    def __call__(self, yontem, url, **kw):
        with self._kilit:
            self.cagrilar.append((yontem, url, kw))
            for i, (y, u, r) in enumerate(self.yanitlar):
                if y == yontem and u in url:
                    self.yanitlar.pop(i)
                    return r
        raise AssertionError(f"beklenmeyen istek: {yontem} {url}")

    def post(self, url, **kw):
        return self("POST", url, **kw)


@contextmanager
def ortam(token=None, cid=CID):
    """a temp token / settings file, the Client ID in the environment, requests replaced"""
    with tempfile.TemporaryDirectory() as d:
        s = Sahte()
        env = {k: v for k, v in os.environ.items() if k != "SPOTIFY_CLIENT_ID"}
        if cid:
            env["SPOTIFY_CLIENT_ID"] = cid
        with mock.patch.object(spotify, "TOKEN_DOSYA", Path(d) / "spotify.json"), \
                mock.patch.object(spotify, "AYAR_DOSYA", Path(d) / "ayarlar.json"), \
                mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(spotify.requests, "request", s), \
                mock.patch.object(spotify.requests, "post", s.post), \
                mock.patch.object(spotify.requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("get"))):
            spotify._bekleyen.clear()
            spotify._parcalar.clear()
            if token:
                (Path(d) / "spotify.json").write_text(json.dumps(token), encoding="utf-8")
            yield s, Path(d)


def gecerli_token(**ek):
    return {"access_token": "AT1", "refresh_token": "RT1", "expires_at": int(time.time()) + 3000, "client_id": CID,
            "scope": spotify.SCOPES, **ek}


def test_pkce_rfc7636():
    """RFC 7636 appendix B: this verifier has this S256 challenge"""
    assert spotify.challenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk") == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
    v, c = spotify.pkce_cifti()
    assert 43 <= len(v) <= 128 and c == spotify.challenge(v) and "=" not in c
    assert spotify.pkce_cifti()[0] != v


def test_giris_adresi():
    with ortam():
        url = spotify.giris_adresi(8765)
        u = urlparse(url)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        assert f"{u.scheme}://{u.netloc}{u.path}" == spotify.AUTH_URL
        assert q["response_type"] == "code" and q["client_id"] == CID and q["code_challenge_method"] == "S256"
        assert q["redirect_uri"] == "http://127.0.0.1:8765/spotify/callback"
        assert set(q["scope"].split()) == {"playlist-modify-public", "playlist-modify-private", "ugc-image-upload"}
        verifier = spotify._bekleyen[q["state"]][0]
        assert q["code_challenge"] == spotify.challenge(verifier)
        assert "client_secret" not in url and "localhost" not in url
    with ortam(cid=""):
        try:
            spotify.giris_adresi()
            assert False
        except spotify.SpotifyHata as e:
            assert "Client ID" in e.mesaj


def test_geri_donus_ve_token():
    with ortam() as (s, d):
        url = spotify.giris_adresi(8765)
        state = parse_qs(urlparse(url).query)["state"][0]
        verifier = spotify._bekleyen[state][0]
        try:                                                                       # a forged state is refused
            spotify.geri_donus("KOD", "baska")
            assert False
        except spotify.SpotifyHata:
            pass
        s.ekle("POST", "accounts.spotify.com/api/token",
               Yanit(200, {"access_token": "AT1", "refresh_token": "RT1", "expires_in": 3600, "scope": spotify.SCOPES}))
        s.ekle("GET", "/v1/me", Yanit(200, {"id": "kullanici1", "display_name": "Deneme"}))
        t = spotify.geri_donus("KOD", state)
        yontem, url_, kw = s.cagrilar[-2]
        veri = kw["data"]
        assert veri == {"grant_type": "authorization_code", "code": "KOD", "redirect_uri": "http://127.0.0.1:8765/spotify/callback",
                        "client_id": CID, "code_verifier": verifier}
        assert "client_secret" not in veri and "Authorization" not in kw.get("headers", {})
        assert s.cagrilar[-1][2]["headers"]["Authorization"] == "Bearer AT1"
        kayit = json.loads((d / "spotify.json").read_text(encoding="utf-8"))
        assert kayit["refresh_token"] == "RT1" and kayit["kullanici"]["ad"] == "Deneme" and t["access_token"] == "AT1"
        try:                                                                       # a state is used once
            spotify.geri_donus("KOD", state)
            assert False
        except spotify.SpotifyHata:
            pass
        assert spotify.durum()["bagli"] and spotify.durum()["kullanici"]["ad"] == "Deneme"
        spotify.cikis()
        assert not spotify.durum()["bagli"]


def test_iptal():
    with ortam():
        try:
            spotify.geri_donus("", "x", "access_denied")
            assert False
        except spotify.SpotifyHata as e:
            assert "iptal" in e.mesaj


def test_yenileme():
    """a token about to run out is refreshed (client_id, no secret); a refresh without a new refresh token keeps the
    old one"""
    with ortam(gecerli_token(expires_at=int(time.time()) + 10)) as (s, d):
        s.ekle("POST", "/api/token", Yanit(200, {"access_token": "AT2", "expires_in": 3600}))
        s.ekle("GET", "/v1/me", Yanit(200, {"id": "u"}))
        spotify.istek("GET", "/me")
        assert s.cagrilar[0][2]["data"] == {"grant_type": "refresh_token", "refresh_token": "RT1", "client_id": CID}
        assert s.cagrilar[1][2]["headers"]["Authorization"] == "Bearer AT2"
        kayit = json.loads((d / "spotify.json").read_text(encoding="utf-8"))
        assert kayit["access_token"] == "AT2" and kayit["refresh_token"] == "RT1"


def test_yenileme_reddedilirse_cikis():
    with ortam(gecerli_token(expires_at=0)) as (s, d):
        s.ekle("POST", "/api/token", Yanit(400, {"error": "invalid_grant"}))
        try:
            spotify.istek("GET", "/me")
            assert False
        except spotify.GirisGerekli:
            pass
        assert not (d / "spotify.json").exists()


def test_401_bir_kez_yenilenir():
    with ortam(gecerli_token()) as (s, _):
        s.ekle("GET", "/v1/me", Yanit(401, {"error": {"status": 401, "message": "The access token expired"}}))
        s.ekle("POST", "/api/token", Yanit(200, {"access_token": "AT3", "expires_in": 3600}))
        s.ekle("GET", "/v1/me", Yanit(200, {"id": "u"}))
        assert spotify.istek("GET", "/me") == {"id": "u"}
        assert s.cagrilar[-1][2]["headers"]["Authorization"] == "Bearer AT3"


def test_429_retry_after():
    with ortam(gecerli_token()) as (s, _), mock.patch.object(spotify.time, "sleep") as uyu:
        s.ekle("GET", "/v1/search", Yanit(429, {"error": {"status": 429, "message": "Too many requests"}}, {"Retry-After": "2"}))
        s.ekle("GET", "/v1/search", Yanit(200, {"tracks": {"items": []}}))
        assert spotify.ara("rain piano") == []
        uyu.assert_called_once_with(2.0)
    with ortam(gecerli_token()) as (s, _), mock.patch.object(spotify.time, "sleep") as uyu:
        s.ekle("GET", "/v1/search", Yanit(429, {"error": {"status": 429, "message": "Too many requests",
                                                          "reason": "QUOTA_EXCEEDED"}}, {"Retry-After": "3600"}))
        try:
            spotify.ara("rain")
            assert False
        except spotify.SpotifyHata as e:
            assert e.durum == 429 and "3600" in e.mesaj and "kota" in e.mesaj
        uyu.assert_not_called()
    with ortam(gecerli_token()) as (s, _), mock.patch.object(spotify.time, "sleep") as uyu:
        for _ in range(spotify.RETRY_DENEME + 1):
            s.ekle("GET", "/v1/search", Yanit(429, {}, {"Retry-After": "1"}))
        try:
            spotify.ara("rain")
            assert False
        except spotify.SpotifyHata as e:
            assert e.durum == 429
        assert uyu.call_count == spotify.RETRY_DENEME


def test_arama():
    iz = {"uri": "spotify:track:4uLU6hMCjMI75M1A2tKUQC", "name": "Song", "duration_ms": 200000,
          "artists": [{"name": "A"}, {"name": "B"}], "album": {"name": "Al", "images": [{"url": "big", "width": 640},
                                                                                       {"url": "small", "width": 64}]},
          "external_urls": {"spotify": "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC"}}
    with ortam(gecerli_token()) as (s, _):
        s.ekle("GET", "/v1/search", Yanit(200, {"tracks": {"items": [iz, None]}}))
        r = spotify.ara("  quiet piano ", limit=50)
        p = s.cagrilar[-1][2]["params"]
        assert p == {"q": "quiet piano", "type": "track", "limit": 10, "offset": 0}
        assert r == [{"uri": iz["uri"], "ad": "Song", "sanatcilar": ["A", "B"], "album": "Al", "sure_ms": 200000,
                      "explicit": False, "gorsel": "small", "link": iz["external_urls"]["spotify"]}]
        s.ekle("GET", "/v1/tracks/4uLU6hMCjMI75M1A2tKUQC", Yanit(200, iz))
        assert spotify.coz("https://open.spotify.com/intl-tr/track/4uLU6hMCjMI75M1A2tKUQC?si=1")["ad"] == "Song"
        try:
            spotify.coz("https://open.spotify.com/album/4uLU6hMCjMI75M1A2tKUQC")
            assert False
        except spotify.SpotifyHata:
            pass
        assert spotify.ara("   ") == []


def test_liste_olustur():
    uris = [f"spotify:track:{i:022d}" for i in range(250)]
    jpeg = b"\xff\xd8\xff\xe0" + b"x" * 1000
    with ortam(gecerli_token()) as (s, _):
        s.ekle("POST", "/v1/me/playlists", Yanit(201, {"id": "PL1", "external_urls": {"spotify": "https://open.spotify.com/playlist/PL1"}}))
        for _ in range(3):
            s.ekle("POST", "/v1/playlists/PL1/items", Yanit(201, {"snapshot_id": "s"}))
        s.ekle("PUT", "/v1/playlists/PL1/images", Yanit(202))
        r = spotify.liste_olustur("Deep Sleep · Soft Piano", "Calm.", uris, False, jpeg)
        assert r == {"id": "PL1", "link": "https://open.spotify.com/playlist/PL1", "eklenen": 250, "kapak": "yuklendi"}
        c = s.cagrilar
        assert c[0][0] == "POST" and c[0][1].endswith("/me/playlists")
        assert c[0][2]["json"] == {"name": "Deep Sleep · Soft Piano", "description": "Calm.", "public": False}
        parcalar = [x[2]["json"]["uris"] for x in c[1:4]]
        assert [len(p) for p in parcalar] == [100, 100, 50] and sum(parcalar, []) == uris        # in order
        assert all(x[1].endswith("/playlists/PL1/items") for x in c[1:4])
        assert c[4][2]["headers"]["Content-Type"] == "image/jpeg" and base64.b64decode(c[4][2]["data"]) == jpeg
        assert not any("/users/" in x[1] or x[1].endswith("/tracks") for x in c)              # the removed endpoints


def test_403_gelistirme_modu():
    with ortam(gecerli_token()) as (s, _):
        s.ekle("POST", "/v1/me/playlists", Yanit(403, {"error": {"status": 403, "message": "Forbidden"}}))
        try:
            spotify.liste_olustur("Sleep · Piano", "", ["spotify:track:4uLU6hMCjMI75M1A2tKUQC"])
            assert False
        except spotify.SpotifyHata as e:
            assert e.durum == 403 and "Geliştirme Modu" in e.mesaj and "URI listesini kopyala" in e.mesaj
        assert len(s.cagrilar) == 1                                                # nothing added after it


def test_kapak_hatasi_listeyi_bozmaz():
    with ortam(gecerli_token()) as (s, _):
        s.ekle("POST", "/v1/me/playlists", Yanit(201, {"id": "PL2"}))
        s.ekle("POST", "/v1/playlists/PL2/items", Yanit(201, {"snapshot_id": "s"}))
        s.ekle("PUT", "/v1/playlists/PL2/images", Yanit(400, {"error": {"status": 400, "message": "Bad image"}}))
        r = spotify.liste_olustur("Sleep · Piano", "", ["spotify:track:4uLU6hMCjMI75M1A2tKUQC"], kapak_jpeg=b"\xff\xd8")
        assert r["eklenen"] == 1 and r["kapak"].startswith("yüklenemedi") and r["link"].endswith("/PL2")


def test_baglanmadan():
    with ortam():
        try:
            spotify.ara("x")
            assert False
        except spotify.GirisGerekli:
            pass


def test_client_id_kaydet():
    with ortam(cid="") as (_, d):
        (d / "ayarlar.json").write_text(json.dumps({"AMBIENT_CIKTI": "~/x"}), encoding="utf-8")
        spotify.client_id_kaydet(CID)
        v = json.loads((d / "ayarlar.json").read_text(encoding="utf-8"))
        assert v == {"AMBIENT_CIKTI": "~/x", "SPOTIFY_CLIENT_ID": CID} and spotify.client_id() == CID
        try:
            spotify.client_id_kaydet("not-an-id")
            assert False
        except spotify.SpotifyHata:
            pass
        spotify.client_id_kaydet("")
        assert spotify.client_id() == ""


# ---- auto fill ----------------------------------------------------------------------------------------------------
def _t(i, sanatci, sure=200_000):
    return {"uri": f"spotify:track:{i:022d}", "name": f"T{i}", "artists": [{"name": sanatci}], "duration_ms": sure,
            "album": {"name": "A", "images": []}, "external_urls": {"spotify": f"https://open.spotify.com/track/{i:022d}"}}


def test_populer_listeler():
    def pl(pid):
        return {"id": pid, "name": f"Sleep {pid}", "owner": {"display_name": "Curator"}, "items": {"total": 120},
                "external_urls": {"spotify": f"https://open.spotify.com/playlist/{pid}"}, "images": []}
    with ortam(gecerli_token()) as (s, _):
        sozlu = {**pl("Z"), "name": "sad songs to sleep"}                         # sung songs: not offered
        s.ekle("GET", "/search", Yanit(200, {"playlists": {"items": [pl("A"), None, sozlu, pl("B")]}}))
        s.ekle("GET", "/search", Yanit(200, {"playlists": {"items": [pl("B"), pl("C")]}}))
        s.ekle("GET", "/playlists/A", Yanit(200, {"followers": {"total": 500}}))
        s.ekle("GET", "/playlists/B", Yanit(404, {"error": {"status": 404, "message": "Not found"}}))
        s.ekle("GET", "/playlists/C", Yanit(200, {"followers": {"total": 90000}}))
        v = spotify.populer_listeler(["sleep", "deep sleep"])
        out = v["listeler"]
        assert v["gizlenen"] == 1 and [o["id"] for o in out] == ["C", "A", "B"] and out[2]["takipci"] is None and out[0]["parca_sayisi"] == 120
        ara = [kw["params"] for _, u, kw in s.cagrilar if "/search" in u]
        assert [p["type"] for p in ara] == ["playlist", "playlist"] and all(p["limit"] <= 10 for p in ara)
        assert s.yanitlar == []


def test_otomatik_arama():
    import liste
    with ortam(gecerli_token()) as (s, _):
        s.ekle("GET", "/search", Yanit(200, {"tracks": {"items": [_t(i, "Ayni") for i in range(10)]}}))
        s.ekle("GET", "/search", Yanit(200, {"tracks": {"items": [_t(20, "B"), None, _t(21, "C", sure=20_000)]}}))
        s.ekle("GET", "/search", Yanit(200, {"tracks": {"items": [_t(30 + i, f"D{i}") for i in range(10)]}}))
        secim = liste.Secim(5, sanatci_sinir=2)
        assert spotify.otomatik_arama(["q1", "q2"], secim) == 3 and secim.dolu
        assert [p["uri"] for p in secim.secilen] == [f"spotify:track:{i:022d}" for i in (0, 1, 20, 30, 31)]
        ara = [kw["params"] for _, u, kw in s.cagrilar if "/search" in u]
        assert [(p["q"], p["offset"], p["limit"], p["type"]) for p in ara] == [("q1", 0, 10, "track"), ("q2", 0, 10, "track"),
                                                                               ("q1", 10, 10, "track")]
        assert secim.atlanan["sanatci"] == 8 and secim.atlanan["kisa"] == 1


def test_otomatik_havuz():
    import liste
    def u(i):
        return f"spotify:track:{i:022d}"
    with ortam(gecerli_token()) as (s, _):
        havuz = liste.havuz_sirala([[u(1), u(2), u(3), u(4), u(5)], [u(2)]])
        s.ekle("GET", f"/tracks/{2:022d}", Yanit(200, _t(2, "X")))
        s.ekle("GET", f"/tracks/{1:022d}", Yanit(200, _t(1, "X")))
        s.ekle("GET", f"/tracks/{4:022d}", Yanit(404, {"error": {"status": 404, "message": "gone"}}))
        s.ekle("GET", f"/tracks/{5:022d}", Yanit(200, _t(5, "Y")))
        secim = liste.Secim(3, kendi=[{"uri": u(3), "sanatcilar": ["Ben"]}], sanatci_sinir=2)
        assert spotify.otomatik_havuz(havuz, secim) == 4                           # u(3) is mine: never looked up
        assert [p["uri"] for p in secim.secilen] == [u(2), u(1), u(5)] and secim.secilen[0]["kac"] == 2
        assert s.yanitlar == [] and secim.atlanan["kendi"] == 1
        secim2 = liste.Secim(2)
        spotify.otomatik_havuz(havuz, secim2)                                      # looked up already: no new call
        assert len(secim2.secilen) == 2 and len(s.cagrilar) == 4


def test_5xx_okumada_yeniden():
    with ortam(gecerli_token()) as (s, _), mock.patch.object(spotify.time, "sleep") as uyu:
        s.ekle("GET", "/v1/search", Yanit(503, {"error": {"status": 503, "message": "Service unavailable"}}))
        s.ekle("GET", "/v1/search", Yanit(200, {"tracks": {"items": []}}))
        assert spotify.ara("rain piano") == [] and uyu.call_count == 1                # a read: asked again
    with ortam(gecerli_token()) as (s, _), mock.patch.object(spotify.time, "sleep") as uyu:
        s.ekle("POST", "/v1/me/playlists", Yanit(500, {"error": {"status": 500, "message": "Server error"}}))
        try:
            spotify.istek("POST", "/me/playlists", json_govde={"name": "x"})
            assert False
        except spotify.SpotifyHata as e:                                             # a write: never twice
            assert e.durum == 500 and len(s.cagrilar) == 1
        uyu.assert_not_called()


def test_otomatik_havuz_paralel_ve_429():
    import liste
    def u(i):
        return f"spotify:track:{i:022d}"
    with ortam(gecerli_token()) as (s, _):
        havuz = liste.havuz_sirala([[u(i) for i in range(1, 41)]])
        for i in range(1, 41):
            s.ekle("GET", f"/tracks/{i:022d}", Yanit(200, _t(i, f"S{i}")))
        secim = liste.Secim(30)
        spotify.otomatik_havuz(havuz, secim)                                       # several at once, the order kept
        assert [p["uri"] for p in secim.secilen] == [u(i) for i in range(1, 31)]
        assert len(s.cagrilar) <= 30 + 2 * spotify.BAKIS_ISCI
    with ortam(gecerli_token()) as (s, _), mock.patch.object(spotify.time, "sleep"):
        havuz = liste.havuz_sirala([[u(i) for i in range(1, 9)]])
        for i in range(1, 9):                                                      # the 5th one: the limit, for long
            s.ekle("GET", f"/tracks/{i:022d}", Yanit(429, {}, {"Retry-After": "3600"}) if i == 5 else Yanit(200, _t(i, f"S{i}")))
        secim = liste.Secim(8)
        try:
            spotify.otomatik_havuz(havuz, secim)
            assert False
        except spotify.SpotifyHata as e:
            assert e.durum == 429
        assert [p["uri"] for p in secim.secilen] == [u(i) for i in range(1, 5)]   # the ones before it are kept


def test_sanatci_zinciri():
    import liste
    # a small catalogue: labels join artists (L1: A, B, C; L2: C, D, E), C makes a track with F, Drake is on L1 too
    etiket = {"A": "L1", "B": "L1", "C": "L2", "D": "L2", "E": "L2", "F": "L3", "Drake": "L1"}
    uyeler = {"L1": ["A", "B", "C", "Drake"], "L2": ["C", "D", "E"], "L3": ["F"]}

    def parca(s, i, ortak=None):
        return {"uri": f"spotify:track:{s}{i:021d}"[:36], "name": f"{s} piece {i}", "duration_ms": 200_000, "explicit": False,
                "artists": [{"id": s, "name": s}] + ([{"id": ortak, "name": ortak}] if ortak else [])}

    def album_(aid):
        s = aid[:-1]
        return {"name": f"{s} album", "label": etiket[s], "images": [],
                "tracks": {"items": [parca(s, i, "F" if s == "C" and i == 0 else None) for i in range(6)]}}
    with mock.patch.object(spotify, "sanatci_bul", lambda ad: {"id": ad, "ad": ad}), \
            mock.patch.object(spotify, "sanatci_albumleri", lambda sid: [{"id": sid + "1", "ad": "x"}]), \
            mock.patch.object(spotify, "album", album_), \
            mock.patch.object(spotify, "etiket_sanatcilari", lambda e, rng: [{"id": a, "ad": a} for a in uyeler.get(e, [])]):
        yollar = set()
        for tohum in range(6):
            s = liste.Secim(12, sanatci_sinir=3)
            yol = spotify.otomatik_zincir("A", s, tohum, 3, 80, lambda ad: ad != "Drake")
            assert yol[0] == "A" and len(set(yol)) == len(yol) and "Drake" not in yol, yol   # never twice, never Drake
            say = {}
            for p in s.secilen:
                say[p["sanatcilar"][0]] = say.get(p["sanatcilar"][0], 0) + 1
            assert max(say.values()) <= 3 and len(s.secilen) == 12, say                     # a few of each
            assert yol == spotify.otomatik_zincir("A", liste.Secim(12, sanatci_sinir=3), tohum, 3, 80,
                                                   lambda ad: ad != "Drake")                 # the same seed, the same walk
            yollar.add(tuple(yol))
        assert len(yollar) > 1                                                                # another seed, another chain
        s = liste.Secim(100, sanatci_sinir=3)
        yol = spotify.otomatik_zincir("A", s, 1, 3, 80, lambda ad: ad != "Drake")
        assert sorted(yol) == ["A", "B", "C", "D", "E", "F"]                                  # dead ends: on from what was seen


def test_otomatik_sozlu_ve_kullanilmis():
    import liste
    def u(i):
        return f"spotify:track:{i:022d}"
    with ortam(gecerli_token()) as (s, _):
        sozlu = {**_t(2, "Drake"), "explicit": True}
        feat = {**_t(3, "Y"), "name": "Song (feat. Z)"}
        s.ekle("GET", "/search", Yanit(200, {"tracks": {"items": [_t(1, "A"), sozlu, feat, _t(4, "B")]}}))
        secim = liste.Secim(2)
        spotify.otomatik_arama(['genre:"sleep"'], secim)
        assert [p["uri"] for p in secim.secilen] == [u(1), u(4)] and secim.atlanan["sozlu"] == 2
    with ortam(gecerli_token()) as (s, _):
        havuz = liste.havuz_sirala([[u(1), u(2), u(3), u(4)]])
        for i in (3, 4):                                                           # the new ones; a used one never
            s.ekle("GET", f"/tracks/{i:022d}", Yanit(200, _t(i, f"S{i}")))
        secim = liste.Secim(3, kullanilmis=[u(1), u(2)])
        spotify.otomatik_havuz(havuz, secim)
        assert [p["uri"] for p in secim.secilen] == [u(3), u(4)] and secim.yeniden == 0 and s.yanitlar == []
        assert secim.atlanan["kullanildi"] == 2


if __name__ == "__main__":
    for ad, f in sorted(globals().items()):
        if ad.startswith("test_") and callable(f):
            f(); print("ok", ad)
