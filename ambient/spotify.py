"""Spotify, for Playlist Studio: sign in to your own account, search / look up tracks, and make a playlist in it.

Authorization Code with PKCE (RFC 7636): no client secret anywhere -- only the app's Client ID, which is not a secret
(ayarlar.json "SPOTIFY_CLIENT_ID" or the environment variable of that name). The token is kept in .gecici/spotify.json
on this computer (git ignores .gecici). Scopes: playlist-modify-public playlist-modify-private ugc-image-upload.

The Web API as it is since the February 2026 changes (developer.spotify.com, changelog checked 2026-12):
  POST /me/playlists                  a playlist in the signed-in account (POST /users/{id}/playlists was removed)
  POST /playlists/{id}/items          tracks added, at most 100 a call (/tracks was removed)
  PUT  /playlists/{id}/images         the cover, a base64 JPEG of at most 256 KB
  GET  /search?type=track             limit at most 10 (default 5)
  GET  /tracks/{id}, GET /me          still there
Other people's playlists cannot be read (GET /playlists/{id}/items: owner / collaborator only), so well-known tracks
come in by search or by a pasted track link. Development Mode: the app owner needs Premium and at most 5 users, each
added in the dashboard -- a 403 on creating a playlist usually means that.

Rate limits: a 429 is waited out for its Retry-After (at most RETRY_SINIR s per wait, a few times), then reported.
A 5xx from Spotify on a read is asked again a few times; a write (making a playlist) never is, so nothing is made twice.
Nothing here streams, plays, follows or likes anything: it only builds your own playlists.
"""
import base64
import hashlib
import json
import math
import os
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

import requests

import ayarlar

AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API = "https://api.spotify.com/v1"
SCOPES = "playlist-modify-public playlist-modify-private ugc-image-upload"
REDIRECT_YOL = "/spotify/callback"
TOKEN_DOSYA = ayarlar.GECICI / "spotify.json"
AYAR_DOSYA = ayarlar.KOK / "ayarlar.json"
ZAMAN_ASIMI = 20
RETRY_SINIR = 30.0                                                                 # s: a longer wait is reported instead
RETRY_DENEME = 3
EKLE_PARCA = 100

_kilit = threading.Lock()
_token_kilit = threading.Lock()                                                    # one refresh at a time
BAKIS_ISCI = 4                                                                     # track look-ups at once (auto fill)
_bekleyen = {}                                                                     # state -> (verifier, redirect, time)


class SpotifyHata(Exception):
    """an error with a Turkish message for the page and the HTTP status Spotify gave (0: none)"""

    def __init__(self, mesaj, durum=0, neden=None):
        super().__init__(mesaj)
        self.mesaj, self.durum, self.neden = mesaj, durum, neden


class GirisGerekli(SpotifyHata):
    pass


# ---- the Client ID ----------------------------------------------------------------------------------------------
def client_id():
    v = os.environ.get("SPOTIFY_CLIENT_ID")
    if v:
        return v.strip()
    try:
        return str(json.loads(AYAR_DOSYA.read_text(encoding="utf-8")).get("SPOTIFY_CLIENT_ID", "") or "").strip()
    except (OSError, ValueError):
        return ""


def client_id_kaydet(deger):
    """the Client ID written into ayarlar.json (kept with the other settings; not a secret). An environment variable
    of the same name still wins"""
    deger = str(deger or "").strip()
    if deger and not (len(deger) == 32 and all(c in "0123456789abcdefABCDEF" for c in deger)):
        raise SpotifyHata("Client ID 32 karakterlik bir onaltılık sayı olmalı (developer.spotify.com > Dashboard > uygulaman)", 400)
    try:
        v = json.loads(AYAR_DOSYA.read_text(encoding="utf-8")) if AYAR_DOSYA.exists() else {}
    except ValueError:
        raise SpotifyHata("ayarlar.json okunamadı (bozuk JSON); elle düzelt", 400)
    if deger:
        v["SPOTIFY_CLIENT_ID"] = deger
    else:
        v.pop("SPOTIFY_CLIENT_ID", None)
    AYAR_DOSYA.write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return deger


# ---- PKCE -------------------------------------------------------------------------------------------------------
def pkce_cifti():
    """(code_verifier, code_challenge): 64 random URL-safe characters and their SHA-256, base64url without padding"""
    v = secrets.token_urlsafe(48)[:64]
    return v, challenge(v)


def challenge(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")


def redirect_uri(port=8765):
    """the loopback address Spotify wants: the IP, never "localhost" (register exactly this in the dashboard)"""
    return f"http://127.0.0.1:{int(port)}{REDIRECT_YOL}"


def giris_adresi(port=8765):
    """the URL to send the browser to; remembers the verifier under a fresh state for ten minutes"""
    cid = client_id()
    if not cid:
        raise SpotifyHata("Önce Ayarlar'da Spotify Client ID'yi gir", 400)
    verifier, ch = pkce_cifti()
    state = secrets.token_urlsafe(16)
    ru = redirect_uri(port)
    with _kilit:
        simdi = time.time()
        for k in [k for k, v in _bekleyen.items() if simdi - v[2] > 600]:
            _bekleyen.pop(k, None)
        _bekleyen[state] = (verifier, ru, simdi)
    q = {"response_type": "code", "client_id": cid, "scope": SCOPES, "redirect_uri": ru, "state": state,
         "code_challenge_method": "S256", "code_challenge": ch}
    return f"{AUTH_URL}?{urlencode(q)}"


def _token_yaz(t):
    TOKEN_DOSYA.parent.mkdir(parents=True, exist_ok=True)
    gecici = TOKEN_DOSYA.with_suffix(".tmp")
    gecici.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        os.chmod(gecici, 0o600)
    except OSError:
        pass
    gecici.replace(TOKEN_DOSYA)


def _token_oku():
    try:
        return json.loads(TOKEN_DOSYA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _token_istegi(veri):
    try:
        r = requests.post(TOKEN_URL, data=veri, headers={"Content-Type": "application/x-www-form-urlencoded"},
                          timeout=ZAMAN_ASIMI)
    except requests.RequestException as e:
        raise SpotifyHata(f"Spotify'a ulaşılamadı: {e.__class__.__name__}")
    try:
        j = r.json()
    except ValueError:
        j = {}
    if r.status_code != 200:
        hata = j.get("error", "")
        if hata == "invalid_grant":
            raise GirisGerekli("Spotify oturumu geçersiz ya da süresi doldu; yeniden bağlan", r.status_code, hata)
        if hata == "invalid_client":
            raise SpotifyHata("Spotify bu Client ID'yi tanımadı; Ayarlar'daki Client ID'yi kontrol et", r.status_code, hata)
        raise SpotifyHata(f"Spotify girişi başarısız ({r.status_code} {hata or ''})".strip(), r.status_code, hata)
    return j


def _token_sakla(j, eski=None):
    t = {"access_token": j["access_token"], "token_type": j.get("token_type", "Bearer"),
         "scope": j.get("scope", (eski or {}).get("scope", SCOPES)),
         "expires_at": int(time.time()) + int(j.get("expires_in", 3600)),
         # a refresh may or may not bring a new refresh token: keep the old one when it does not
         "refresh_token": j.get("refresh_token") or (eski or {}).get("refresh_token"),
         "client_id": client_id(), "kullanici": (eski or {}).get("kullanici")}
    _token_yaz(t)
    return t


def geri_donus(code, state, hata=None):
    """the redirect back from Spotify: the state checked, the code exchanged for a token (with the verifier, no
    secret), the account's name fetched -> the stored token"""
    if hata:
        raise SpotifyHata("Spotify girişi iptal edildi" if hata == "access_denied" else f"Spotify girişi başarısız: {hata}")
    with _kilit:
        b = _bekleyen.pop(state or "", None)
    if not b or not code:
        raise SpotifyHata("Giriş isteği tanınmadı ya da süresi doldu (10 dk); Ayarlar'dan yeniden bağlan")
    verifier, ru, _ = b
    j = _token_istegi({"grant_type": "authorization_code", "code": code, "redirect_uri": ru, "client_id": client_id(),
                       "code_verifier": verifier})
    t = _token_sakla(j)
    try:
        me = istek("GET", "/me")
        t["kullanici"] = {"id": me.get("id"), "ad": me.get("display_name") or me.get("id")}
        _token_yaz(t)
    except SpotifyHata:
        pass
    return t


def token(zorla_yenile=False):
    """a valid access token: the stored one, refreshed a minute before it runs out (one thread at a time)"""
    with _token_kilit:
        return _token(zorla_yenile)


def _token(zorla_yenile):
    t = _token_oku()
    if not t or not t.get("access_token"):
        raise GirisGerekli("Spotify'a bağlı değilsin: Ayarlar > Spotify'a bağlan")
    if t.get("client_id") and client_id() and t["client_id"] != client_id():
        raise GirisGerekli("Client ID değişti; Spotify'a yeniden bağlan")
    if zorla_yenile or time.time() > t.get("expires_at", 0) - 60:
        if not t.get("refresh_token"):
            raise GirisGerekli("Spotify oturumunun süresi doldu; yeniden bağlan")
        try:
            j = _token_istegi({"grant_type": "refresh_token", "refresh_token": t["refresh_token"],
                               "client_id": t.get("client_id") or client_id()})
        except GirisGerekli:
            cikis()
            raise
        t = _token_sakla(j, t)
    return t["access_token"]


def cikis():
    try:
        TOKEN_DOSYA.unlink()
    except OSError:
        pass


def durum(port=8765):
    t = _token_oku()
    return {"clientId": client_id(), "bagli": bool(t and t.get("access_token")),
            "kullanici": (t or {}).get("kullanici"), "redirectUri": redirect_uri(port), "kapsamlar": SCOPES}


# ---- requests ---------------------------------------------------------------------------------------------------
def _hata_metni(r):
    try:
        e = r.json().get("error", {})
        return (e.get("message") if isinstance(e, dict) else str(e)) or "", (e.get("reason") if isinstance(e, dict) else None)
    except ValueError:
        return (r.text or "")[:200], None


def istek(yontem, yol, json_govde=None, params=None, veri=None, basliklar=None):
    """one Web API call: 401 -> one refresh and again; 429 -> wait Retry-After and again (a few times, short waits);
    a 5xx on a read (GET) -> again after a second or two, a few times; other errors -> SpotifyHata with Turkish text"""
    url = yol if yol.startswith("http") else API + yol
    yenilendi = False
    for deneme in range(RETRY_DENEME + 1):
        h = {"Authorization": f"Bearer {token()}"}
        if basliklar:
            h.update(basliklar)
        try:
            r = requests.request(yontem, url, json=json_govde, params=params, data=veri, headers=h, timeout=ZAMAN_ASIMI)
        except requests.RequestException as e:
            raise SpotifyHata(f"Spotify'a ulaşılamadı: {e.__class__.__name__}")
        if r.status_code == 401 and not yenilendi:
            yenilendi = True
            token(zorla_yenile=True)
            continue
        if r.status_code == 429:
            try:
                bekle = float(r.headers.get("Retry-After", "1"))
            except ValueError:
                bekle = 1.0
            metin, neden = _hata_metni(r)
            if bekle > RETRY_SINIR or deneme == RETRY_DENEME:
                raise SpotifyHata(f"Spotify istek sınırı doldu; {int(bekle)} sn sonra yeniden dene"
                                  + (" (geliştirici kotası)" if neden == "QUOTA_EXCEEDED" else ""), 429, neden)
            time.sleep(max(0.0, bekle))
            continue
        if r.status_code >= 500 and yontem == "GET" and deneme < RETRY_DENEME:     # Spotify's own hiccup: a read
            time.sleep(1.0 + deneme)                                                # is safe to ask again
            continue
        if r.status_code >= 400:
            metin, neden = _hata_metni(r)
            if r.status_code == 401:
                raise GirisGerekli("Spotify oturumu geçersiz; yeniden bağlan", 401, neden)
            raise SpotifyHata(f"Spotify {r.status_code}: {metin}".strip().rstrip(":"), r.status_code, neden)
        if r.status_code == 204 or not r.content:
            return {}
        try:
            return r.json()
        except ValueError:
            return {}
    raise SpotifyHata("Spotify yanıt vermedi")


def parca_ozet(t):
    """a track object -> what the page shows"""
    al = t.get("album") or {}
    gorsel = sorted(al.get("images") or [], key=lambda g: g.get("width") or 0)
    return {"uri": t.get("uri"), "ad": t.get("name"), "sanatcilar": [a.get("name") for a in t.get("artists") or []],
            "album": al.get("name"), "sure_ms": t.get("duration_ms"), "explicit": bool(t.get("explicit")),
            "gorsel": (next((g for g in gorsel if (g.get("width") or 0) >= 60), gorsel[-1]) if gorsel else {}).get("url"),
            "link": (t.get("external_urls") or {}).get("spotify")}


ARAMA_SAYFA = 10                                                                   # Spotify's search: at most 10 a call
_parcalar = {}                                                                     # track id -> summary, for the session


def _sakla(ozet):
    if ozet.get("uri"):
        _parcalar[ozet["uri"].split(":")[-1]] = ozet
    return ozet


def ara_sayfa(sorgu, tur="track", offset=0, limit=ARAMA_SAYFA):
    """one page of search results, raw (Spotify can put a null among them: left out)"""
    j = istek("GET", "/search", params={"q": str(sorgu)[:200], "type": tur, "limit": max(1, min(ARAMA_SAYFA, int(limit))),
                                        "offset": max(0, min(1000, int(offset)))})
    return [x for x in (j.get(tur + "s") or {}).get("items") or [] if x]


def ara(sorgu, limit=10):
    sorgu = str(sorgu or "").strip()
    if not sorgu:
        return []
    return [_sakla(parca_ozet(t)) for t in ara_sayfa(sorgu, limit=limit)]


def coz(link):
    """a pasted track link / URI -> the track (looked up once a session)"""
    import liste
    tid = liste.uri_id(link)
    if not tid:
        raise SpotifyHata("Geçerli bir Spotify parça linki değil (open.spotify.com/track/... ya da spotify:track:...)", 400)
    if tid not in _parcalar:
        _parcalar[tid] = parca_ozet(istek("GET", f"/tracks/{tid}"))
    return _parcalar[tid]


# ---- auto fill ---------------------------------------------------------------------------------------------------
def populer_listeler(sorgular, n=12):
    """playlists for a theme, most followed first: searched, then each one's follower count (Get Playlist still gives
    the name, owner and followers of a playlist you don't own -- not its tracks; those you copy in the Spotify app).
    One whose name says it holds sung songs ("sad songs", "rap", ...) is left out. A playlist Spotify will not show
    (its own editorial ones, for a new app) keeps its place with followers unknown -> {"listeler", "gizlenen"}"""
    import liste
    out, gorulen, gizlenen = [], set(), 0
    for q in sorgular:
        for pl in ara_sayfa(q, tur="playlist"):
            pid = pl.get("id")
            if not pid or pid in gorulen:
                continue
            gorulen.add(pid)
            if not liste.liste_uygun(pl.get("name")):
                gizlenen += 1
                continue
            sahip = pl.get("owner") or {}
            gorsel = sorted(pl.get("images") or [], key=lambda g: g.get("width") or 0)
            out.append({"id": pid, "ad": pl.get("name"), "sahip": sahip.get("display_name") or sahip.get("id"),
                        "parca_sayisi": (pl.get("items") or pl.get("tracks") or {}).get("total"),
                        "link": (pl.get("external_urls") or {}).get("spotify") or f"https://open.spotify.com/playlist/{pid}",
                        "gorsel": (gorsel[0] if gorsel else {}).get("url"), "takipci": None})
        if len(out) >= n:
            break
    out = out[:n]
    for o in out:
        try:
            o["takipci"] = (istek("GET", f"/playlists/{o['id']}", params={"fields": "followers.total"}).get("followers")
                            or {}).get("total")
        except SpotifyHata as e:
            if e.durum in (401, 429) or isinstance(e, GirisGerekli):
                raise
    out.sort(key=lambda o: (o["takipci"] is None, -(o["takipci"] or 0)))
    return {"listeler": out, "gizlenen": gizlenen}


def otomatik_arama(sorgular, secim, sayfa_sinir=None):
    """fills `secim` (liste.Secim) from Spotify's search: a page of each of the theme's queries in turn, then the next
    page of each, until it is full -> the number of calls. Pages: enough for the count asked (about two tracks taken
    from a page of ten), at most 40 a query"""
    if sayfa_sinir is None:
        sayfa_sinir = min(40, max(6, math.ceil(secim.adet / (2 * max(1, len(sorgular)))) + 2))
    cagri, biten = 0, set()
    for sayfa in range(sayfa_sinir):
        for q in sorgular:
            if secim.dolu:
                return cagri
            if q in biten:
                continue
            ogeler = ara_sayfa(q, offset=sayfa * ARAMA_SAYFA)
            cagri += 1
            if len(ogeler) < ARAMA_SAYFA:
                biten.add(q)
            for t in ogeler:
                secim.dene(_sakla(parca_ozet(t)))
        if len(biten) == len(sorgular):
            break
    return cagri


def _bak(uri):
    try:
        return coz(uri), None
    except SpotifyHata as e:
        return None, e


def otomatik_havuz(havuz, secim, bakis_siniri=None, isci=BAKIS_ISCI):
    """fills `secim` from a pool, best first (liste.havuz_sirala): each track looked up (its artist and length; once a
    session; a few at once, there being no call for many tracks any more) and tried in the pool's order until it is
    full; the tracks already in your other playlists only when the new ones run out -> the number looked at.
    A sign-in or rate-limit error stops it after the ones before it are tried"""
    sinir = bakis_siniri or secim.adet * 2 + 40
    yeni = [h for h in havuz if not secim.kullanilmis_mi(h["uri"])]
    eski = [h for h in havuz if secim.kullanilmis_mi(h["uri"])]
    bakilan = _havuz_gecis(yeni, secim, sinir, isci)
    if not secim.dolu:
        secim.yedekten_doldur(tekrar=False)                    # the artist cap and the length eased first: no calls
    if not secim.dolu and eski:
        secim.tekrar_serbest = True
        bakilan += _havuz_gecis(eski, secim, max(0, sinir - bakilan) + len(eski), isci)
    return bakilan


def _havuz_gecis(havuz, secim, sinir, isci):
    bakilan, i = 0, 0
    with ThreadPoolExecutor(max_workers=max(1, isci)) as ex:
        while i < len(havuz) and not secim.dolu and bakilan < sinir:
            parti = []                                     # the next few to look up, in order; no more than still wanted
            istenen = max(1, min(max(1, isci) * 2, secim.adet - len(secim.secilen)))
            while i < len(havuz) and len(parti) < istenen and bakilan + len(parti) < sinir:
                h = havuz[i]
                i += 1
                if secim.elenir(h["uri"]):
                    secim.dene({"uri": h["uri"]})                                 # counted as left out
                else:
                    parti.append(h)
            sonuclar = list(ex.map(lambda h: _bak(h["uri"]), parti))
            bakilan += len(parti)
            for h, (p, hata) in zip(parti, sonuclar):
                if hata is not None:
                    if hata.durum in (401, 429) or isinstance(hata, GirisGerekli):
                        raise hata
                    continue                                                       # gone from Spotify: skipped
                secim.dene({**p, "kac": h.get("kac")})
    return bakilan


# ---- the artist chain: an artist's tracks, then a related artist's, then one related to that, and on ---------------
# Spotify gives apps made after Nov 2024 no related artists ("Fans also like": 403), no top tracks (403) and no
# recommendations (404). What it does give: an artist's albums, an album (its tracks and its LABEL), and search by
# label. So "related" here is what can be seen: artists on the same label (a functional-music label keeps one sound:
# Ambie -> Calmly, Brainy, Elizabeth Mor, ...) and the artists an artist makes tracks with.
ZINCIR_ETIKET_YOK = {"", "independent", "self-released", "self released", "none"}
_albumler, _sanatci_albumleri = {}, {}


def sanatci_bul(ad_ya_da_link):
    """an artist from a name, an open.spotify.com/artist link or a spotify:artist URI -> {"id", "ad"}"""
    import re as _re
    s = str(ad_ya_da_link or "").strip()
    m = _re.search(r"(?:open\.spotify\.com/(?:intl-[a-z-]+/)?artist/|spotify:artist:)([0-9A-Za-z]{22})", s)
    if m:
        a = istek("GET", f"/artists/{m.group(1)}")
        return {"id": a["id"], "ad": a.get("name") or s}
    if not s:
        raise SpotifyHata("Başlangıç sanatçısı gerekli (ad ya da Spotify sanatçı linki)", 400)
    adaylar = ara_sayfa(f'artist:"{s}"', tur="artist", limit=10) or ara_sayfa(s, tur="artist", limit=10)
    if not adaylar:
        raise SpotifyHata(f"Spotify'da '{s}' adlı sanatçı bulunamadı", 404)
    a = next((x for x in adaylar if (x.get("name") or "").casefold() == s.casefold()), adaylar[0])
    return {"id": a["id"], "ad": a.get("name") or s}


def sanatci_albumleri(sid):
    """an artist's own albums and singles (the first page, once a session) -> [{"id", "ad"}]"""
    if sid not in _sanatci_albumleri:
        j = istek("GET", f"/artists/{sid}/albums", params={"include_groups": "album,single", "limit": 10})
        _sanatci_albumleri[sid] = [{"id": a["id"], "ad": a.get("name")} for a in j.get("items") or [] if a and a.get("id")]
    return _sanatci_albumleri[sid]


def album(aid):
    """an album with its tracks and its label (once a session)"""
    if aid not in _albumler:
        _albumler[aid] = istek("GET", f"/albums/{aid}")
    return _albumler[aid]


def album_parcalari(a):
    """an album's tracks as the page shows tracks (with the album's name and picture)"""
    out = []
    for t in (a.get("tracks") or {}).get("items") or []:
        if t and t.get("uri"):
            out.append(_sakla(parca_ozet({**t, "album": {"name": a.get("name"), "images": a.get("images") or []}})))
    return out


def etiket_sanatcilari(etiket, rng):
    """artists with albums on a label: a page of a label search, at a random place in it -> [{"id", "ad"}]"""
    if str(etiket or "").strip().casefold() in ZINCIR_ETIKET_YOK:
        return []
    ilk = istek("GET", "/search", params={"q": f'label:"{etiket}"', "type": "album", "limit": ARAMA_SAYFA, "offset": 0})
    toplam = min(int((ilk.get("albums") or {}).get("total") or 0), 1000)
    j = ilk
    if toplam > ARAMA_SAYFA:
        j = istek("GET", "/search", params={"q": f'label:"{etiket}"', "type": "album", "limit": ARAMA_SAYFA,
                                            "offset": int(rng.integers(0, toplam - ARAMA_SAYFA + 1))})
    out = {}
    for a in (j.get("albums") or {}).get("items") or []:
        for x in (a or {}).get("artists") or []:
            if x.get("id") and x.get("name") and x["name"].casefold() != "various artists":
                out[x["id"]] = {"id": x["id"], "ad": x["name"]}
    return list(out.values())


def otomatik_zincir(baslangic, secim, tohum, her_sanatci=4, en_cok_sanatci=80, uygun=None):
    """fills `secim` (liste.Secim) along a chain of artists: from `baslangic`, `her_sanatci` tracks of each (from one
    or two of its albums, picked at random), then on to an artist on the same label or one it makes tracks with --
    never one already visited; when an artist leads nowhere new, on from any artist seen but not visited yet.
    `uygun(name)` -> False keeps an artist out of the chain (sung, blocked, another type). The seed picks the walk:
    another seed, another chain -> the path (artist names)"""
    import numpy as _np
    rng = _np.random.default_rng(int(tohum) % (2 ** 32))
    uygun = uygun or (lambda ad: True)
    bas = sanatci_bul(baslangic)
    yol, gorulen, bekleyen = [], {bas["id"]}, []
    simdi = bas
    while simdi and not secim.dolu and len(yol) < en_cok_sanatci:
        yol.append(simdi["ad"])
        albumler = sanatci_albumleri(simdi["id"])
        secilen = [albumler[i] for i in rng.permutation(len(albumler))[:2]] if albumler else []
        parcalar, etiketler, ortaklar = [], set(), {}
        for a in secilen:
            d = album(a["id"])
            parcalar += album_parcalari(d)
            if d.get("label"):
                etiketler.add(d["label"])
            for t in (d.get("tracks") or {}).get("items") or []:
                for x in (t or {}).get("artists") or []:
                    if x.get("id") and x["id"] != simdi["id"]:
                        ortaklar[x["id"]] = {"id": x["id"], "ad": x.get("name") or ""}
        alinan = 0
        for i in rng.permutation(len(parcalar)):
            if alinan >= her_sanatci or secim.dolu:
                break
            p = parcalar[int(i)]
            if simdi["ad"].casefold() in {s.casefold() for s in p.get("sanatcilar") or []} and secim.dene(p):
                alinan += 1
        komsu = list(ortaklar.values())
        for e in etiketler:
            komsu += etiket_sanatcilari(e, rng)
        yeni = []
        for k in komsu:
            if k["id"] not in gorulen and uygun(k["ad"]):
                gorulen.add(k["id"])
                yeni.append(k)
        bekleyen += yeni
        if yeni:
            simdi = yeni[int(rng.integers(len(yeni)))]
            bekleyen.remove(simdi)
        elif bekleyen:
            simdi = bekleyen.pop(int(rng.integers(len(bekleyen))))
        else:
            simdi = None
    return yol


LIMIT_403 = ("Spotify playlist oluşturmayı reddetti (403). Uygulaman Geliştirme Modu'nda: uygulama sahibinin Premium "
             "hesabı olmalı ve hesabın Dashboard > User Management'ta ekli olmalı (en çok 5 kullanıcı). Bu arada "
             "\"URI listesini kopyala\" ile sırayı Spotify masaüstü uygulamasında yeni bir listeye yapıştırabilirsin.")


def liste_olustur(ad, aciklama, uris, herkese_acik=False, kapak_jpeg=None):
    """a playlist in the signed-in account, the tracks in order (100 a call), the cover if given -> summary.
    A 403 when creating it -> SpotifyHata(LIMIT_403) (the page then offers the URI list to paste)"""
    import liste
    uris = [liste.uri_normalize(u) for u in uris]
    if not uris or any(u is None for u in uris):
        raise SpotifyHata("Listede geçersiz parça var", 400)
    try:
        p = istek("POST", "/me/playlists", json_govde={"name": ad, "description": aciklama, "public": bool(herkese_acik)})
    except SpotifyHata as e:
        if e.durum == 403:
            raise SpotifyHata(LIMIT_403, 403, e.neden)
        raise
    pid = p.get("id")
    if not pid:
        raise SpotifyHata("Spotify playlist kimliği döndürmedi")
    eklenen = 0
    try:
        for i in range(0, len(uris), EKLE_PARCA):
            istek("POST", f"/playlists/{pid}/items", json_govde={"uris": uris[i:i + EKLE_PARCA]})
            eklenen += len(uris[i:i + EKLE_PARCA])
    except SpotifyHata as e:
        raise SpotifyHata(f"Liste oluşturuldu ama parçaların {eklenen}/{len(uris)} kadarı eklenebildi: {e.mesaj}", e.durum)
    kapak = None
    if kapak_jpeg:
        try:
            istek("PUT", f"/playlists/{pid}/images", veri=base64.b64encode(kapak_jpeg), basliklar={"Content-Type": "image/jpeg"})
            kapak = "yuklendi"
        except SpotifyHata as e:
            kapak = f"yüklenemedi: {e.mesaj}"
    return {"id": pid, "link": (p.get("external_urls") or {}).get("spotify") or f"https://open.spotify.com/playlist/{pid}",
            "eklenen": eklenen, "kapak": kapak}
