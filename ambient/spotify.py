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
Nothing here streams, plays, follows or likes anything: it only builds your own playlists.
"""
import base64
import hashlib
import json
import os
import secrets
import threading
import time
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
    """a valid access token: the stored one, refreshed a minute before it runs out"""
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
    other errors -> SpotifyHata with Turkish text"""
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
            "album": al.get("name"), "sure_ms": t.get("duration_ms"),
            "gorsel": (next((g for g in gorsel if (g.get("width") or 0) >= 60), gorsel[-1]) if gorsel else {}).get("url"),
            "link": (t.get("external_urls") or {}).get("spotify")}


def ara(sorgu, limit=10):
    sorgu = str(sorgu or "").strip()
    if not sorgu:
        return []
    j = istek("GET", "/search", params={"q": sorgu[:200], "type": "track", "limit": max(1, min(10, int(limit)))})
    return [parca_ozet(t) for t in (j.get("tracks") or {}).get("items") or [] if t]


def coz(link):
    """a pasted track link / URI -> the track"""
    import liste
    tid = liste.uri_id(link)
    if not tid:
        raise SpotifyHata("Geçerli bir Spotify parça linki değil (open.spotify.com/track/... ya da spotify:track:...)", 400)
    return parca_ozet(istek("GET", f"/tracks/{tid}"))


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
