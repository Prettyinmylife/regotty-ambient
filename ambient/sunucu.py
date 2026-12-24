"""The Ambient Atölye in a browser: the page from web/dist served from this machine, no login, nothing leaves it.
    python -m ambient arayuz [--port 8765] [--adres 127.0.0.1] [--tarayici-acma]
The page calls:
  GET  /api/ambient/isler            the last jobs and the running one's stage
  POST /api/ambient/baslat           {tarz, dakika, ton, doga, baslik, tohum} -> a new piece (one at a time: CPU work)
  POST /api/ambient/durdur/<id>      stop the running one
  GET  /api/ambient/teslimler        the finished pieces in the output folder (from their recipes)
  DELETE /api/ambient/teslim/<no>    a piece's wav, mp3 and recipe deleted
  POST /api/ambient/paket            {no, sanatciAdi} -> a release package (prepared, never sent)
  GET  /ambient-teslim/<file>        the pieces themselves (with byte ranges, so the player can seek)
  GET  /api/ambient/dalga/<file>      a piece's waveform (peaks, for the player's preview; cached in .gecici/dalga)
  GET  /api/ambient/durum             the machine: library, output folder, plugins, Vital, FL drums, ffmpeg
Playlist Studio (liste.py, spotify.py; sandwich, names and cover work without Spotify):
  GET  /api/ambient/spotify/durum     connected? which account, the Client ID, the redirect URI to register
  POST /api/ambient/spotify/clientid  {clientId} -> ayarlar.json (not a secret: PKCE has none)
  GET  /api/ambient/spotify/giris     -> Spotify's sign-in page (PKCE; ?json=1 -> {url})
  GET  /spotify/callback              Spotify sends the browser back here (the redirect URI)
  POST /api/ambient/spotify/cikis     the stored token deleted
  POST /api/ambient/spotify/ara       {q} -> tracks (at most 10)
  POST /api/ambient/spotify/coz       {link} -> the track a pasted link / URI points to
  GET  /api/ambient/liste/kendi       your own tracks that are out on Spotify (state "yayinda" with a URI), and the sent
                                      ones without a link yet ("bekleyen")
  POST /api/ambient/liste/kendi/bul   the sent albums' tracks looked up on Spotify now -> the same, and how many were found
  POST /api/ambient/liste/sandwich    {kendi, taninmis, oran, uzunluk, minAralik, basKoru, sonKoru, tohum, kilitli} -> the order
  POST /api/ambient/liste/denetle     {sira, ...} -> the rules checked on an order dragged by hand
  POST /api/ambient/liste/isim        {tema, tohum, ...} -> names and a description; {ad, aciklama} -> what is wrong
  POST /api/ambient/liste/olustur     {ad, aciklama, uris, kapak} -> the playlist in your account (403: URI list instead)
  POST /api/ambient/liste/otomatik    {kaynak: arama|havuz, tema, adet, mevcut, listeler} -> well-known tracks to add
  POST /api/ambient/liste/populer     {tema} -> popular playlists for the theme, most followed first (to copy from)
  GET  /api/ambient/liste/gecmis      the playlists built so far (none of their tracks is used again
                                      ones last) and the artists you blocked
  POST /api/ambient/liste/engelle     {sanatci, kaldir} -> the auto fill never picks that artist (or does again)
  POST /api/ambient/liste/kaydet      {ad, tema, uris} -> a playlist you made by hand from the copied list, remembered
  GET  /api/ambient/liste/kapak       ?ad=&tohum=&yazi=&stil=film|ikon|manzara&tema= -> the cover (640x640 JPEG)
  GET  /api/ambient/yayin             each piece's release state (<output>/_yayin.json) and this week's uploads
  POST /api/ambient/yayin             {no, durum?, spotify?} -> a state set / a Spotify link pasted
  GET  /api/ambient/otoyayin          the automatic release: settings, profiles, albums, the next days, the scheduler
  POST /api/ambient/otoyayin/ayar     {besteci, etiket, aralik, saat, gonder, profiller} -> saved (ayarlar.json)
  POST /api/ambient/otoyayin/baslat   {profil?} -> a run in the background (with a profile: its album now)
  POST /api/ambient/otoyayin/yeniden  {id} -> an album that stopped three times tried again
  POST /api/ambient/otoyayin/routenote {islem: ac|durum} -> RouteNote's Chrome window opened / logged in?
  POST /api/ambient/otoyayin/zamanlayici {acik} -> the hourly Windows task made / removed
  GET  /api/ambient/otoyayin/log      ?id= -> the end of an album's log
  GET  /api/ambient/distrokid          the DistroKid line (distrokid_yayin.py): settings, what is missing, the form as read
                                      on your account, its statements, albums, the next days, its scheduler
  POST /api/ambient/distrokid/ayar     the settings -> saved (ayarlar.json)
  POST /api/ambient/distrokid/pencere  {islem: ac|durum|oku} -> DistroKid's Chrome window opened / logged in? / form read
  POST /api/ambient/distrokid/beyan    {onay: {id: text}} approved | {geri: true} -> all approvals taken back
  POST /api/ambient/distrokid/baslat   {simdi} -> a run in the background (simdi: an album now)
  POST /api/ambient/distrokid/yeniden  {id, bastan} -> a stopped album tried again (bastan: it did not go out, send again)
  POST /api/ambient/distrokid/vazgec   {id} -> an album given up, the line goes on
  POST /api/ambient/distrokid/zamanlayici {acik} -> its hourly Windows task made / removed
Jobs are kept in .gecici/isler/isler.json; a job's stage is the last line of its log.
"""
import json
import mimetypes
import os
import re
import signal
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

import ayarlar
import liste
import distrokid_yayin
import otoyayin
import profil
import spotify

WEB = ayarlar.KOK / "web" / "dist"
ISLER_DIR = ayarlar.GECICI / "isler"
ISLER_FILE = ISLER_DIR / "isler.json"
TARZLAR = ["piyano", "solo", "uyku", "uzay", "doga", "sinema", "kristal", "meditasyon", "lofi", "kayip", "ruya",
           "ruya_yavas", "uyku_ninni", "uyku_faz", "gece_arpi", "akan_piyano", "gurultu"]
TONLAR = ["otomatik", "C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
DOGALAR = ["varsayilan", "yok", "okyanus", "yagmur", "ruzgar", "beyaz", "pembe", "kahve", "fan"]
ASAMALAR = [(re.compile(r"=== bitti"), "Bitti", 6), (re.compile(r"^kontrol"), "Kontrol: AI izi ve kalite", 5),
            (re.compile(r"^master"), "Mastering", 4), (re.compile(r"^miks"), "Miks: efektler ve mekanlar", 3),
            (re.compile(r"^calma: (\S+)"), "Enstrümanlar çalınıyor", 2), (re.compile(r"^beste"), "Beste yazılıyor", 1)]
DOSYA = re.compile(r"^(\d+)\s*-\s*(.+)\.(wav|mp3|json)$", re.I)

_kilit = threading.Lock()
_surec = {}                                                                     # job id -> Popen (this server's own)


def _oku():
    try:
        return json.loads(ISLER_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


ISLER = _oku()


def _kaydet():
    ISLER_DIR.mkdir(parents=True, exist_ok=True)
    ISLER_FILE.write_text(json.dumps(ISLER[-50:], ensure_ascii=False, indent=1), encoding="utf-8")


def _log_metni(j):
    try:
        return Path(j["log"]).read_text(encoding="utf-8", errors="replace").rstrip()
    except OSError:
        return ""


def _yerlestir():
    """a job with no live process of ours: its log decides (a server restart loses the process handle)"""
    degisti = False
    for j in ISLER:
        if j["durum"] != "calisiyor":
            continue
        p = _surec.get(j["id"])
        if p is not None and p.poll() is None:
            continue
        bitti = "=== bitti" in _log_metni(j)
        j["durum"] = "bitti" if bitti else ("hata" if p is None or p.returncode != 0 else "bitti")
        j["bitis"] = j.get("bitis") or int(time.time() * 1000)
        degisti = True
    if degisti:
        _kaydet()


def _asama(j):
    metin = _log_metni(j)
    satir = re.sub(r"^\[\d\d:\d\d:\d\d\]\s*", "", metin[metin.rfind("\n") + 1:]).strip()
    bolum = ""
    b = re.findall(r"=== bolum (\d+)/(\d+)", metin)
    if b and not re.search(r"master: -?\d", satir) and not re.match(r"^kontrol|=== bitti", satir):
        bolum = f"Bölüm {b[-1][0]}/{b[-1][1]} · "
    for rx, etiket, adim in ASAMALAR:
        m = rx.search(satir)
        if m:
            return bolum + (f"{etiket} ({m.group(1)})" if m.groups() and adim == 2 else etiket), adim, satir
    return bolum + "Başlıyor", 0, satir


def _gorunum(j):
    etiket, adim, satir = _asama(j)
    out = {k: v for k, v in j.items() if k not in ("log", "pid")}
    out.update({"asama": "Bitti" if j["durum"] == "bitti" else etiket, "adim": 6 if j["durum"] == "bitti" else adim,
                "satir": satir})
    if j["durum"] == "hata":
        out["hata"] = "\n".join(_log_metni(j).split("\n")[-6:])
    return out


def _teslimler():
    satirlar = {}
    klasor = ayarlar.CIKTI
    if not klasor.exists():
        return []
    for f in klasor.iterdir():
        m = DOSYA.match(f.name)
        if not m:
            continue
        no = int(m.group(1))
        r = satirlar.setdefault(no, {"no": no, "baslik": m.group(2), "tarih": 0})
        r["tarih"] = max(r["tarih"], int(f.stat().st_mtime * 1000))
        uz = m.group(3).lower()
        if uz == "json":
            try:
                t = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            k = t.get("kontrol", {})
            r.update({"tarz": t.get("tarz_adi"), "ton": t.get("beste", {}).get("ton"), "bpm": t.get("beste", {}).get("bpm"),
                      "sure": t.get("olcum", {}).get("sure_sn"), "lufs": t.get("olcum", {}).get("lufs"),
                      "tohum": t.get("tohum"), "doga": t.get("doga"), "aiIzi": t.get("ai_izi_sonuc"),
                      "aiZ": k.get("ai_izi", {}).get("fourier_z"), "kalite": k.get("audiobox", {}).get("PQ"),
                      "keyif": k.get("audiobox", {}).get("CE"),
                      "yedek": sorted(a for a, v in t.get("eklentiler", {}).items() if v == "yedek")})
        else:
            r[uz] = f.name
    return sorted((r for r in satirlar.values() if r.get("wav") or r.get("mp3")), key=lambda r: -r["no"])


def _baslat(g):
    tarz = str(g.get("tarz", "piyano"))
    try:
        dakika = float(g.get("dakika", 5))
    except (TypeError, ValueError):
        dakika = -1
    ton, doga = str(g.get("ton", "otomatik")), str(g.get("doga", "varsayilan"))
    baslik = re.sub(r'[\\/:*?"<>|]', "", str(g.get("baslik", "") or "")).strip()[:60]
    tohum = g.get("tohum")
    if tarz not in TARZLAR:
        return 400, {"error": "Bilinmeyen tarz"}
    if not 1 <= dakika <= 60:
        return 400, {"error": "Süre 1-60 dakika olmalı"}
    if tarz == "gurultu" and dakika < 2:
        return 400, {"error": "Gürültü parçası en az 2 dakika olmalı (Spotify daha kısa gürültüyü ödemiyor)"}
    if tarz == "gurultu" and doga == "yok":
        return 400, {"error": "Gürültü parçası için bir tür seç (beyaz, pembe, kahverengi, fan, yağmur, okyanus, rüzgâr)"}
    if ton not in TONLAR or doga not in DOGALAR:
        return 400, {"error": "Geçersiz ton ya da doğa sesi"}
    if tohum not in (None, ""):
        try:
            tohum = int(tohum)
            assert tohum > 0
        except (TypeError, ValueError, AssertionError):
            return 400, {"error": "Tohum pozitif bir tam sayı olmalı"}
    else:
        tohum = None
    with _kilit:
        _yerlestir()
        calisan = next((j for j in ISLER if j["durum"] == "calisiyor"), None)
        if calisan:
            return 409, {"error": "Şu an bir ambient parça yapılıyor", "is": _gorunum(calisan)}
        ISLER_DIR.mkdir(parents=True, exist_ok=True)
        jid = format(int(time.time() * 1000), "x")
        log = ISLER_DIR / f"{jid}.log"
        arg = [sys.executable, "-m", "ambient", "uret", "--tarz", tarz, "--dakika", f"{dakika:g}", "--ton", ton,
               "--cikis", str(ayarlar.CIKTI)]
        if doga != "varsayilan":
            arg += ["--doga", doga]
        if baslik:
            arg += ["--baslik", baslik]
        if tohum is not None:
            arg += ["--tohum", str(tohum)]
        ek = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else {"start_new_session": True}
        cikis = open(log, "a", encoding="utf-8")
        p = subprocess.Popen(arg, cwd=str(ayarlar.KOK), stdout=cikis, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}, **ek)
        j = {"id": jid, "tarz": tarz, "dakika": dakika, "ton": ton, "doga": doga, "baslik": baslik, "durum": "calisiyor",
             "baslangic": int(time.time() * 1000), "pid": p.pid, "log": str(log)}
        _surec[jid] = p
        ISLER.append(j)
        _kaydet()

    def bekle():
        kod = p.wait()
        cikis.close()
        with _kilit:
            if j["durum"] == "calisiyor":
                j["durum"] = "bitti" if kod == 0 else "hata"
            j["bitis"] = int(time.time() * 1000)
            _kaydet()
    threading.Thread(target=bekle, daemon=True).start()
    return 200, {"is": _gorunum(j)}


def _durdur(jid):
    with _kilit:
        j = next((x for x in ISLER if x["id"] == jid), None)
        if not j or j["durum"] != "calisiyor":
            return 404, {"error": "Çalışan iş yok"}
        pid = j.get("pid")
        if pid:
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
            else:
                try:
                    os.killpg(pid, signal.SIGTERM)
                except OSError:
                    pass
        j["durum"] = "durduruldu"
        j["bitis"] = int(time.time() * 1000)
        _kaydet()
        return 200, {"is": _gorunum(j)}


def _sil(no):
    silinen = 0
    if ayarlar.CIKTI.exists():
        for f in ayarlar.CIKTI.iterdir():
            m = DOSYA.match(f.name)
            if m and int(m.group(1)) == no:
                f.unlink()
                silinen += 1
    return (200, {"silinen": silinen}) if silinen else (404, {"error": f"{no} numaralı parça yok"})


def _paket(g):
    try:
        no = int(g.get("no"))
    except (TypeError, ValueError):
        no = None
    ad = str(g.get("sanatciAdi", "") or "").strip()
    if no is None or not ad:
        return 400, {"error": "Numara ve yayın sanatçı adı gerekli"}
    p = subprocess.run([sys.executable, "-m", "ambient", "paket", "--no", str(no), "--sanatci-adi", ad], cwd=str(ayarlar.KOK),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                       env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    mesaj = "\n".join(f"{p.stdout}{p.stderr}".strip().split("\n")[-4:])
    if p.returncode != 0:
        return 422, {"error": mesaj or "Paket hazırlanamadı"}
    r = liste.yayin_oku()["parcalar"].get(str(no), {})
    liste.yayin_guncelle(no, durum=None if r.get("durum") in liste.DURUMLAR[1:] else "paketlendi", sanatci=ad)
    return 200, {"mesaj": mesaj}


# ---- the machine, the waveforms -------------------------------------------------------------------------------------
def _sistem():
    import shutil
    import eklenti
    import sentez
    kut = ayarlar.KUTUPHANE
    setler = sorted(p.name for p in kut.iterdir() if p.is_dir() and not p.name.startswith("_")) if kut.exists() else []
    try:
        vital = any(sentez.vital_preset(k) for k in sentez.PADLER)
    except Exception:                                                           # noqa: BLE001
        vital = False
    fl = ayarlar.fl_davul()
    return 200, {"kutuphane": {"yol": str(kut), "hazir": (kut / "indeks.json").exists() and "salamander" in setler,
                               "setler": setler},
                 "cikti": str(ayarlar.CIKTI), "paket": str(ayarlar.PAKET),
                 "eklentiler": [{"ad": a, "yol": y} for a, y in eklenti.durum().items()],
                 "vital": {"yol": str(ayarlar.VITAL_PRESET), "var": vital},
                 "flDavul": str(fl) if fl else None, "ffmpeg": shutil.which("ffmpeg"), "eklentisiz": ayarlar.EKLENTISIZ}


DALGA_DIR = ayarlar.GECICI / "dalga"


def _dalga(ad, n=240):
    """a piece's waveform: the peak of each of n slices (0..1, the loudest slice = 1), from the wav (or the mp3)"""
    if "/" in ad or "\\" in ad or ad.startswith(".") or not DOSYA.match(ad):
        return 404, {"error": "Yok"}
    f = ayarlar.CIKTI / ad
    wav = f.with_suffix(".wav")
    kaynak = wav if wav.exists() else f
    if not kaynak.exists():
        return 404, {"error": "Yok"}
    onbellek = DALGA_DIR / f"{kaynak.stem}.{int(kaynak.stat().st_mtime)}.json"
    if onbellek.exists():
        try:
            return 200, json.loads(onbellek.read_text(encoding="utf-8"))
        except ValueError:
            pass
    import numpy as np
    import soundfile as sf
    try:
        bilgi = sf.info(str(kaynak))
    except RuntimeError:
        return 422, {"error": "Okunamadı"}
    toplam = bilgi.frames
    adim = max(1, toplam // n)
    tepe = np.zeros(n, np.float32)
    with sf.SoundFile(str(kaynak)) as d:
        for i in range(n):
            blok = d.read(min(adim, max(0, toplam - i * adim)), dtype="float32", always_2d=True)
            if blok.size:
                tepe[i] = float(np.abs(blok).max())
    tepe = tepe / (tepe.max() + 1e-9)
    v = {"tepeler": [round(float(x), 3) for x in tepe], "sure": round(toplam / bilgi.samplerate, 1)}
    DALGA_DIR.mkdir(parents=True, exist_ok=True)
    for eski in DALGA_DIR.glob(f"{kaynak.stem}.*.json"):
        eski.unlink(missing_ok=True)
    onbellek.write_text(json.dumps(v), encoding="utf-8")
    return 200, v


# ---- Playlist Studio ----------------------------------------------------------------------------------------------
def _spotify(fn, *a, **kw):
    """a Spotify call -> (status, body): its errors as Turkish messages, a sign-in needed as 401"""
    try:
        return 200, fn(*a, **kw)
    except spotify.GirisGerekli as e:
        return 401, {"error": e.mesaj, "girisGerekli": True}
    except spotify.SpotifyHata as e:
        kod = e.durum if e.durum in (400, 403, 404, 429) else 502
        return kod, {"error": e.mesaj, **({"limit": True} if e.durum == 403 else {})}


def _kurallar(g):
    def sayi(ad, varsayilan, lo, hi):
        try:
            return min(max(int(g.get(ad, varsayilan)), lo), hi)
        except (TypeError, ValueError):
            return varsayilan
    return {"min_aralik": sayi("minAralik", 5, 1, 50), "bas_koru": sayi("basKoru", 3, 0, 50),
            "son_koru": sayi("sonKoru", 2, 0, 50)}


def _parcalar(v, sinir=5000):
    return [p for p in (v if isinstance(v, list) else [])[:sinir] if isinstance(p, dict)]


def _sandwich(g):
    try:
        oran = float(g.get("oran", 0.12))
    except (TypeError, ValueError):
        return 400, {"error": "Oran bir sayı olmalı"}
    tohum = g.get("tohum")
    try:
        tohum = None if tohum in (None, "") else int(tohum)
    except (TypeError, ValueError):
        return 400, {"error": "Tohum bir tam sayı olmalı"}
    uzunluk = g.get("uzunluk")
    try:
        uzunluk = None if uzunluk in (None, "") else int(uzunluk)
    except (TypeError, ValueError):
        return 400, {"error": "Uzunluk bir tam sayı olmalı"}
    return 200, liste.sandwich(_parcalar(g.get("kendi")), _parcalar(g.get("taninmis")), oran=oran, tohum=tohum,
                               kilitli=g.get("kilitli") or (), uzunluk=uzunluk, **_kurallar(g))


def _denetle(g):
    sira = _parcalar(g.get("sira"))
    try:
        oran = float(g.get("oran")) if g.get("oran") is not None else None
    except (TypeError, ValueError):
        oran = None
    return 200, {"ihlaller": liste.denetle(sira, **_kurallar(g)), "istatistik": liste.istatistik(sira, oran)}


def _kendi_sanatcilar(teslimler):
    """every artist name you released under (the auto fill never picks them as well-known)"""
    out = set()
    for t in liste.yayin_birlestir(teslimler):
        out.update(a for a in (t.get("sanatcilar") or []) if isinstance(a, str))
        if isinstance(t.get("sanatci"), str):
            out.add(t["sanatci"])
    return out


def _kendi():
    t, kullanilan = _teslimler(), liste.kullanilmis_kendi()
    kendi = [{**p, "tema": liste.parca_tema(p), "kullanildi": kullanilan.get(p["uri"], [])} for p in liste.kendi_yayinda(t)]
    return {"kendi": kendi, "tema": liste.tema_tahmin(kendi),
            "bekleyen": [{**p, "tema": liste.parca_tema(p)} for p in liste.kendi_bekleyen(t)]}


def _kendi_bul():
    if not spotify.durum()["bagli"]:
        return 401, {"error": "Önce Ayarlar'dan Spotify'a bağlan", "girisGerekli": True}
    kod, v = _spotify(otoyayin.spotify_bul, 60, 0)
    return (200, {"bulunan": v, **_kendi()}) if kod == 200 else (kod, v)


def _otomatik(g):
    """the auto fill: well-known tracks for the theme -- from Spotify's search, from a pool pasted from popular
    playlists (more playlists, then nearer the top, first), or along a chain of related artists from one you name
    ("zincir": a few tracks of each, a new walk every time) -- none of yours, none already on the list"""
    kaynak = g.get("kaynak", "arama")
    tema = str(g.get("tema", "uyku"))
    if tema not in liste.OTOMATIK:
        return 400, {"error": "Bilinmeyen tema"}
    if kaynak not in ("arama", "havuz", "zincir"):
        return 400, {"error": "Kaynak 'arama', 'havuz' ya da 'zincir' olmalı"}
    baslangic = re.sub(r"\s+", " ", str(g.get("baslangic") or "")).strip()[:200]
    if kaynak == "zincir" and not baslangic:
        return 400, {"error": "Zincir için bir başlangıç sanatçısı yaz (ad ya da Spotify sanatçı linki)"}
    try:
        adet = min(max(int(g.get("adet") or 0), 1), 200)
        sinir = min(max(int(g.get("sanatciSinir") or 2), 1), 10)
        her_sanatci = min(max(int(g.get("herSanatci") or 4), 1), 10)       # the chain: tracks taken from each artist
        if kaynak == "zincir":
            sinir = her_sanatci
        kalan_sure = min(max(int(g.get("kalanSureMs") or 0), 0), 48 * 3_600_000)   # the time the picks should add up to
    except (TypeError, ValueError):
        return 400, {"error": "Adet ve süre sayı olmalı"}
    teslimler = _teslimler()
    st = liste.studio_oku()
    diger = [u for u in (g.get("digerTaslaklar") or [])[:5000] if isinstance(u, str)]   # your other drafts
    secim = liste.Secim(adet, kendi=liste.kendi_yayinda(teslimler), kendi_sanatcilar=_kendi_sanatcilar(teslimler),
                        mevcut=_parcalar(g.get("mevcut")), sanatci_sinir=sinir, engelli=st["engelli"],
                        kullanilmis=list(liste.kullanilmis_uriler()) + diger, kalan_sure_ms=kalan_sure,
                        tema_disi=liste.TEMA_DISI.get(tema))
    notlar = []
    if kaynak == "zincir":
        engelli = {a.casefold() for a in st["engelli"]} | set(liste.BILINEN_SOZLU) | \
            {a.casefold() for a in _kendi_sanatcilar(teslimler)}
        disi = liste.TEMA_DISI.get(tema)

        def uygun(ad):                     # the chain never walks into a singer, a blocked artist, another type, you
            return ad.casefold() not in engelli and not (disi and disi.search(ad))
        tohum = g.get("tohum")
        tohum = int(tohum) if str(tohum or "").isdigit() else int(time.time() * 1000)
        kod, v = _spotify(spotify.otomatik_zincir, baslangic, secim, tohum, her_sanatci, 80, uygun)
        if kod != 200 and not (kod in (429, 502) and (secim.secilen or secim.yedek)):
            return kod, v
        if kod != 200:
            notlar.append(v["error"] + "; bulunanlar eklendi")
        else:
            yol = v
            notlar.append(f"Zincir ({len(yol)} sanatçı): " + " → ".join(yol[:12]) + (" → …" if len(yol) > 12 else ""))
    elif kaynak == "havuz":
        listeler = [x for x in (g.get("listeler") or [])[:50] if isinstance(x, (list, str))]
        havuz = liste.havuz_sirala(listeler)
        if not havuz:
            return 400, {"error": "Havuzda geçerli parça linki yok: popüler bir listeyi Spotify'da açıp parçalarını yapıştır"}
        notlar.append(f"Havuzda {len(havuz)} parça; {sum(h['kac'] > 1 for h in havuz)} tanesi birden çok listede")
        if spotify.durum()["bagli"]:
            kod, v = _spotify(spotify.otomatik_havuz, havuz, secim)
            if kod != 200 and not (kod in (429, 502) and (secim.secilen or secim.yedek)):
                return kod, v
            if kod != 200:                                         # a limit or a hiccup halfway: keep what was found
                notlar.append(v["error"] + "; bulunanlar eklendi")
        else:
            for h in havuz:
                if secim.dolu:
                    break
                secim.dene({"uri": h["uri"], "kac": h["kac"]})
            notlar.append("Spotify bağlı değil: adlar ve sanatçılar bilinmiyor, sanatçı sınırı uygulanamadı")
    else:
        kod, v = _spotify(spotify.otomatik_arama, liste.OTOMATIK[tema]["parca"], secim)
        if kod != 200 and not (kod in (429, 502) and (secim.secilen or secim.yedek)):
            return kod, v
        if kod != 200:
            notlar.append(v["error"] + "; bulunanlar eklendi")
    if not secim.dolu:
        secim.yedekten_doldur(tekrar=False)                    # a track of one of your playlists: never again
    if not secim.dolu:
        notlar.append(f"{adet} parça istendi, {len(secim.secilen)} uygun parça bulundu"
                      + ("; havuza başka bir liste ekle" if kaynak == "havuz" else
                         "; başka bir başlangıç sanatçısı dene" if kaynak == "zincir" else
                         "; başka bir tema dene ya da havuzdan doldur"))
    return 200, {"parcalar": secim.secilen, "notlar": notlar + secim.notlar(), "kaynak": kaynak}


_POPULER = {}                                                                      # theme -> (time, playlists)


def _populer(g):
    tema = str(g.get("tema", "uyku"))
    if tema not in liste.OTOMATIK:
        return 400, {"error": "Bilinmeyen tema"}
    onceki = _POPULER.get(tema)
    if onceki and time.time() - onceki[0] < 600:
        return 200, onceki[1]
    kod, v = _spotify(spotify.populer_listeler, liste.OTOMATIK[tema]["liste"])
    if kod != 200:
        return kod, v
    _POPULER[tema] = (time.time(), v)
    return 200, v


def _sanatci_adlari(g):
    return [str(a) for a in (g.get("sanatcilar") or []) if isinstance(a, str)][:2000]


def _isim(g):
    sanatcilar = _sanatci_adlari(g)
    if "ad" in g or "aciklama" in g:                                            # a name typed by hand: checked
        return 200, {"ad": liste.ad_denetle(g.get("ad", ""), sanatcilar),
                     "aciklama": liste.ad_denetle(g.get("aciklama", ""), sanatcilar, liste.ACIKLAMA_SINIR)
                     if str(g.get("aciklama", "")).strip() else []}
    tema = str(g.get("tema", "uyku"))
    if tema not in liste.TEMALAR:
        return 400, {"error": "Bilinmeyen tema"}
    tohum = g.get("tohum")
    try:
        parca = int(g.get("parcaSayisi") or 0) or None
        sure = float(g.get("sureDk") or 0) or None
    except (TypeError, ValueError):
        parca, sure = None, None
    return 200, {"adlar": liste.isim_onerileri(tema, tohum, 5, sanatcilar),
                 "aciklama": liste.aciklama_uret(tema, tohum, parca, sure, sanatcilar),
                 "temalar": {k: v["ad"] for k, v in liste.TEMALAR.items()}}


_kapaklar = {}


def _kapak(ad, tohum, yazi, stil=None, tema=None):
    try:
        tohum = int(tohum) if tohum not in (None, "") else None
    except (TypeError, ValueError):
        tohum = None
    stil = stil if stil in liste.KAPAK_STILLERI else "manzara"
    tema = tema if stil in ("film", "ikon") and tema in liste.TEMALAR else None
    anahtar = (str(ad)[:liste.AD_SINIR], tohum, bool(yazi), stil, tema)
    with _kilit:
        if anahtar in _kapaklar:
            return _kapaklar[anahtar]
    veri, _ = liste.kapak_jpeg(anahtar[0], tohum, anahtar[2], stil=stil, tema=tema)
    with _kilit:
        if len(_kapaklar) > 16:
            _kapaklar.pop(next(iter(_kapaklar)))
        _kapaklar[anahtar] = veri
    return veri


def _olustur(g):
    ad, aciklama = str(g.get("ad", "")).strip(), str(g.get("aciklama", "")).strip()
    uris = [str(u) for u in (g.get("uris") or []) if isinstance(u, str)]
    sanatcilar = _sanatci_adlari(g)
    sorun = liste.ad_denetle(ad, sanatcilar) + (liste.ad_denetle(aciklama, sanatcilar, liste.ACIKLAMA_SINIR)
                                                 if aciklama else [])
    if sorun:
        return 400, {"error": "Ad / açıklama: " + "; ".join(sorun)}
    if not uris or len(uris) > 10000:
        return 400, {"error": "Listede parça yok"}
    if any(liste.uri_normalize(u) is None for u in uris):
        return 400, {"error": "Listede geçersiz parça var"}
    if len(set(uris)) != len(uris):
        return 400, {"error": "Aynı parça listede iki kez var"}
    kullanilan = set(liste.kullanilmis_uriler()) | set(liste.kullanilmis_kendi())
    tekrar = [u for u in uris if liste.uri_normalize(u) in kullanilan]
    if tekrar:                                           # a track used once is not used again
        return 409, {"error": f"{len(tekrar)} şarkı daha önce bir listende kullanıldı; sayfayı yenile, taslaktan çıkarılır",
                     "kullanilmis": tekrar[:500]}
    kapak = g.get("kapak")
    jpeg = None
    if isinstance(kapak, dict):
        jpeg = _kapak(ad, kapak.get("tohum"), kapak.get("yazi"), kapak.get("stil"), kapak.get("tema") or g.get("tema"))
    kod, v = _spotify(spotify.liste_olustur, ad, aciklama, uris, bool(g.get("herkeseAcik")), jpeg)
    if kod == 403:
        v["uriListesi"] = "\n".join(liste.uri_normalize(u) for u in uris)
    if kod == 200:                                       # its well-known tracks: kept out of the next playlists
        _kaydet(v.get("id") or f"liste:{ad}", ad, g.get("tema"), v.get("link"), uris)
    return kod, v


def _kaydet(kimlik, ad, tema, link, uris):
    kendi = {p["uri"] for p in liste.kendi_yayinda(_teslimler())}
    uris = [u for u in (liste.uri_normalize(x) for x in uris) if u]
    return liste.liste_kaydet(kimlik, ad, str(tema or ""), link, [u for u in uris if u not in kendi],
                              [u for u in uris if u in kendi])


def _elle_kaydet(g):
    """a playlist made by hand from the copied URI list: remembered like one sent from here"""
    ad, tema = str(g.get("ad", "")).strip() or "Adsız liste", str(g.get("tema", ""))
    uris = [u for u in (g.get("uris") or [])[:10000] if isinstance(u, str) and liste.uri_normalize(u)]
    if not uris:
        return 400, {"error": "Listede parça yok"}
    _kaydet(f"elle:{tema}:{ad}", ad, tema, None, uris)
    return _gecmis()


# ---- the automatic release ----------------------------------------------------------------------------------------
_oto_surec = {}


def _oto_gorunum():
    a = otoyayin.ayar_oku()
    v = otoyayin.durum_oku()
    bugun = __import__("datetime").date.today()
    return 200, {
        "ayar": a,
        "profiller": {k: {"ad": p["ad"], "tema": p["tema"], "tur": list(p["tur"]), "dakika": list(p["dakika"]),
                          "tarzlar": [profil.TARZ_AD.get(t, t) for t in p["tarzlar"]],
                          "dogalar": [profil.DOGA_AD.get(d, d) for d in p.get("dogalar") or []], "eksik": otoyayin.eksikler(a, k)}
                      for k, p in profil.PROFILLER.items()},
        "albumler": [{k: x.get(k) for k in ("id", "profil", "ad", "sanatci", "tarih", "durum", "mesaj", "link", "deneme",
                                            "gonderildi", "guncelleme")}
                     | {"parcalar": [{"no": p.get("no"), "baslik": p.get("baslik"), "tarz": p["tarz"], "doga": p.get("doga"),
                                      "dakika": p["dakika"]} for p in x.get("plan", [])]}
                     for x in reversed(otoyayin.rn_albumleri(v)[-30:])],
        "siradaki": [{"tarih": d, "profil": k} for d, k in
                     profil.sonraki_tarihler(otoyayin.rn_albumleri(v), otoyayin.aktifler(a), bugun, a["aralik"])],
        "calisiyor": bool(otoyayin.calisiyor()),
        "zamanlayici": otoyayin.zamanlayici_durum(),
        "parcaSayisi": profil.PARCA_SAYISI,
    }


def _oto_ayar(g):
    a, hata = otoyayin.ayar_dogrula(g if isinstance(g, dict) else {})
    if hata:
        return 400, {"error": "; ".join(hata)}
    try:
        otoyayin.ayar_yaz(a)
    except ValueError as e:
        return 400, {"error": str(e)}
    return _oto_gorunum()


def _oto_baslat(g):
    k = g.get("profil")
    if k is not None and k not in profil.PROFILLER:
        return 400, {"error": "Bilinmeyen profil"}
    if otoyayin.calisiyor():
        return 409, {"error": "Otomatik yayın şu an çalışıyor"}
    if k:
        eksik = otoyayin.eksikler(otoyayin.ayar_oku(), k)
        if eksik:
            return 400, {"error": f"{profil.PROFILLER[k]['ad']}: " + ", ".join(eksik)}
    return _arkada(["otomatik"] + (["--profil", k, "--simdi"] if k else []), "otoyayin_son.log")


def _arkada(komut, log):
    """`python -m ambient <komut>` on its own, beside the page's server -> the answer"""
    arg = [sys.executable, "-m", "ambient", *komut]
    ayarlar.GECICI.mkdir(parents=True, exist_ok=True)
    cikis = open(ayarlar.GECICI / log, "w", encoding="utf-8")
    ek = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" \
        else {"start_new_session": True}
    p = subprocess.Popen(arg, cwd=str(ayarlar.KOK), stdout=cikis, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}, **ek)
    _oto_surec["son"] = p
    threading.Thread(target=lambda: (p.wait(), cikis.close()), daemon=True).start()
    return 200, {"basladi": True}


def _oto_yeniden(g):
    v = otoyayin.durum_oku()
    x = next((a for a in v["albumler"] if a["id"] == g.get("id")), None)
    if not x:
        return 404, {"error": "Albüm yok"}
    x["deneme"] = 0
    otoyayin.durum_yaz(v)
    return _oto_baslat({})


def _oto_routenote(g):
    islem = g.get("islem")
    yol = str(ayarlar.KOK / "ambient" / "yayin" / "routenote.py")
    if islem not in ("ac", "durum"):
        return 400, {"error": "islem: ac ya da durum"}
    p = subprocess.run([sys.executable, yol, "baslat" if islem == "ac" else "durum"], cwd=str(ayarlar.KOK),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
                       env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    son = (p.stdout.strip().splitlines() or [""])[-1]
    if islem == "ac":
        return (200, {"durum": "acildi"}) if p.returncode == 0 else (502, {"error": son or "Chrome açılamadı"})
    return 200, {"durum": son if son in ("GIRIS VAR", "GIRIS YOK", "CHROME YOK") else "BILINMIYOR", "ayrinti": son}


def _oto_zamanlayici(g):
    try:
        return 200, (otoyayin.zamanlayici_kur() if g.get("acik") else otoyayin.zamanlayici_kaldir())
    except RuntimeError as e:
        return 400, {"error": str(e)}


def _oto_log(kimlik):
    if not re.fullmatch(r"[\w-]{1,60}", kimlik or ""):
        return 400, {"error": "Geçersiz albüm"}
    f = otoyayin.log_dir() / f"{kimlik}.log"
    if not f.exists():
        return 200, {"satirlar": []}
    return 200, {"satirlar": f.read_text(encoding="utf-8", errors="replace").splitlines()[-200:]}


# ---- the DistroKid line ---------------------------------------------------------------------------------------------
def _dk_gorunum():
    a, form = distrokid_yayin.ayar_oku(), distrokid_yayin.form_durumu()
    p = profil.PROFILLER[distrokid_yayin.PROFIL]
    bekleyen = {b["id"] for b in distrokid_yayin.bekleyen_beyanlar(a, form)}
    return 200, {
        "ayar": {k: v for k, v in a.items() if k != "beyanlar"},
        "eksik": distrokid_yayin.eksikler(a, form),
        "form": {k: form.get(k) for k in ("tarih", "tamam", "eksik", "notlar", "sanatcilar", "bilgi", "etiket_serbest", "ekstra", "magaza", "profiller")}
                if form.get("tarih") else None,
        "beyanlar": [{**b, "onayli": b["id"] not in bekleyen} for b in form.get("beyanlar") or []],
        "tarzlar": [profil.TARZ_AD.get(t, t) for t in p["tarzlar"]], "dakika": list(p["dakika"]),
        "albumler": [{k: x.get(k) for k in ("id", "ad", "sanatci", "tarih", "durum", "mesaj", "link", "deneme", "belirsiz",
                                            "paket", "gonderildi", "guncelleme")}
                     | {"parcalar": [{"no": q.get("no"), "baslik": q.get("baslik"), "tarz": profil.TARZ_AD.get(q["tarz"], q["tarz"]),
                                      "dakika": q["dakika"]} for q in x.get("plan", [])]}
                     for x in reversed(distrokid_yayin.albumler()[-30:])],
        "siradaki": distrokid_yayin.sonraki_tarihler(__import__("datetime").date.today(), a),
        "calisiyor": bool(otoyayin.calisiyor()),
        "zamanlayici": otoyayin.zamanlayici_durum(distrokid_yayin.GOREV),
    }


def _dk_ayar(g):
    a, hata = distrokid_yayin.ayar_dogrula(g)
    if hata:
        return 400, {"error": "; ".join(hata)}
    try:
        distrokid_yayin.ayar_yaz(a)
    except ValueError as e:
        return 400, {"error": str(e)}
    return _dk_gorunum()


def _dk_pencere(g):
    islem = g.get("islem")
    if islem not in ("ac", "durum", "oku"):
        return 400, {"error": "islem: ac, durum ya da oku"}
    try:
        if islem == "ac":
            kod, son = distrokid_yayin.surucu("baslat", zaman=60)
            return (200, {"durum": "acildi"}) if kod == 0 else (502, {"error": son or "Chrome açılamadı"})
        if islem == "durum":
            _, son = distrokid_yayin.surucu("durum", zaman=90)
            return 200, {"durum": son if son in ("GIRIS VAR", "GIRIS YOK", "CHROME YOK") else "BILINMIYOR", "ayrinti": son}
        ok, son = distrokid_yayin.form_oku()
    except RuntimeError as e:                                                   # a run is at work in the window
        return 409, {"error": str(e)}
    except subprocess.TimeoutExpired:
        return 504, {"error": "DistroKid penceresi cevap vermedi"}
    return _dk_gorunum() if ok else (502, {"error": re.sub(r"^(DUR|HATA) ", "", son)})


def _dk_beyan(g):
    if g.get("geri"):
        distrokid_yayin.beyan_geri_al()
        return _dk_gorunum()
    onay = g.get("onay")
    if not isinstance(onay, dict):
        return 400, {"error": "onay: {id: metin}"}
    hata = distrokid_yayin.beyan_onayla(onay)
    return (400, {"error": hata}) if hata else _dk_gorunum()


def _dk_baslat(g):
    if otoyayin.calisiyor():
        return 409, {"error": "Otomatik yayın şu an çalışıyor"}
    simdi = bool(g.get("simdi"))
    eksik = [e for e in distrokid_yayin.eksikler() if not (simdi and e == "kapalı")]
    if eksik:
        return 400, {"error": "DistroKid: " + ", ".join(eksik)}
    return _arkada(["distrokid"] + (["--simdi"] if simdi else []), "distrokid_son.log")


def _dk_yeniden(g):
    if otoyayin.calisiyor():
        return 409, {"error": "Otomatik yayın şu an çalışıyor"}
    hata = distrokid_yayin.yeniden(g.get("id"), bool(g.get("bastan")))
    return (404, {"error": hata}) if hata else _dk_baslat({"simdi": True})


def _dk_vazgec(g):
    if otoyayin.calisiyor():
        return 409, {"error": "Otomatik yayın şu an çalışıyor"}
    hata = distrokid_yayin.vazgec(g.get("id"))
    return (404, {"error": hata}) if hata else _dk_gorunum()


def _dk_zamanlayici(g):
    try:
        return 200, (otoyayin.zamanlayici_kur(distrokid_yayin.GOREV, "distrokid", 35) if g.get("acik")
                     else otoyayin.zamanlayici_kaldir(distrokid_yayin.GOREV))
    except RuntimeError as e:
        return 400, {"error": str(e)}


DK_UCLAR = {"ayar": _dk_ayar, "pencere": _dk_pencere, "beyan": _dk_beyan, "baslat": _dk_baslat, "yeniden": _dk_yeniden,
            "vazgec": _dk_vazgec, "zamanlayici": _dk_zamanlayici}


def _gecmis():
    st = liste.studio_oku()
    ozet = [{**{k: x.get(k) for k in ("id", "ad", "tema", "link", "tarih")}, "parca": len(x.get("taninmis") or [])}
            for x in st["listeler"]]
    kullanilan = liste.kullanilmis_uriler()
    return 200, {"listeler": ozet, "kullanilan": len(kullanilan), "kullanilanUriler": sorted(kullanilan),
                 "kendiKullanilan": len(liste.kullanilmis_kendi()), "engelli": st["engelli"],
                 "sozluSanatcilar": sorted(liste.BILINEN_SOZLU)}             # the page cleans drafts of them


def _engelle(g):
    ad = str(g.get("sanatci", "")).strip()
    if not ad:
        return 400, {"error": "Sanatçı adı gerekli"}
    return 200, {"engelli": liste.engelle(ad, kaldir=bool(g.get("kaldir")))}


def _yayin_al():
    t = _teslimler()
    return 200, {"parcalar": liste.yayin_birlestir(t), "haftalik": liste.haftalik_yukleme(t),
                 "durumlar": [{"k": k, "ad": liste.DURUM_AD[k]} for k in liste.DURUMLAR]}


def _yayin_yaz(g):
    try:
        no = int(g.get("no"))
    except (TypeError, ValueError):
        return 400, {"error": "Parça numarası gerekli"}
    if not any(t["no"] == no for t in _teslimler()):
        return 404, {"error": f"{no} numaralı parça yok"}
    spot = g.get("spotify")
    ek = {}
    if spot not in (None, "") and liste.uri_normalize(spot) and spotify.durum()["bagli"]:
        try:                                                                    # what Spotify calls it, when we can ask
            p = spotify.coz(spot)
            ek = {"ad": p.get("ad"), "sanatcilar": p.get("sanatcilar")}
        except spotify.SpotifyHata:
            pass
    r, hata = liste.yayin_guncelle(no, durum=g.get("durum"), spotify=spot, **ek)
    if hata:
        return 400, {"error": hata}
    return _yayin_al()


class Isleyici(BaseHTTPRequestHandler):
    server_version = "AmbientAtolye/1.0"

    def log_message(self, *a):                                                  # quiet console
        pass

    def _json(self, kod, veri):
        b = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _bayt(self, veri, tur):
        self.send_response(200)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(veri)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(veri)

    def _yonlendir(self, url):
        self.send_response(302)
        self.send_header("Location", url)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _govde(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def _dosya(self, yol, indir=False):
        if not yol.is_file():
            self.send_error(404)
            return
        boyut = yol.stat().st_size
        tur = mimetypes.guess_type(yol.name)[0] or "application/octet-stream"
        aralik = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        bas, son = 0, boyut - 1
        if aralik and (aralik.group(1) or aralik.group(2)):
            if aralik.group(1):
                bas = int(aralik.group(1))
                son = int(aralik.group(2)) if aralik.group(2) else boyut - 1
            else:
                bas = max(0, boyut - int(aralik.group(2)))
            son = min(son, boyut - 1)
            if bas > son:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{boyut}")
                self.end_headers()
                return
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {bas}-{son}/{boyut}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", tur)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(son - bas + 1))
        if indir:
            self.send_header("Content-Disposition", "attachment")
        self.end_headers()
        with open(yol, "rb") as f:
            f.seek(bas)
            kalan = son - bas + 1
            while kalan > 0:
                parca = f.read(min(1 << 20, kalan))
                if not parca:
                    break
                try:
                    self.wfile.write(parca)
                except (BrokenPipeError, ConnectionResetError):
                    return
                kalan -= len(parca)

    def do_GET(self):
        yol = unquote(urlparse(self.path).path)
        if yol == "/api/ambient/isler":
            with _kilit:
                _yerlestir()
                return self._json(200, {"isler": [_gorunum(j) for j in reversed(ISLER)][:10]})
        if yol == "/api/ambient/teslimler":
            return self._json(200, {"teslimler": _teslimler()})
        if yol.startswith("/ambient-teslim/"):
            ad = yol[len("/ambient-teslim/"):]
            if "/" in ad or "\\" in ad or ad.startswith(".") or not DOSYA.match(ad):
                return self.send_error(404)
            return self._dosya(ayarlar.CIKTI / ad)
        q = parse_qs(urlparse(self.path).query)
        port = self.server.server_address[1]
        if yol.startswith("/api/ambient/dalga/"):
            return self._json(*_dalga(yol[len("/api/ambient/dalga/"):]))
        if yol == "/api/ambient/durum":
            return self._json(*_sistem())
        if yol == "/api/ambient/spotify/durum":
            return self._json(200, spotify.durum(port))
        if yol == "/api/ambient/spotify/giris":
            try:
                url = spotify.giris_adresi(port)
            except spotify.SpotifyHata as e:
                if q.get("json"):
                    return self._json(400, {"error": e.mesaj})
                return self._yonlendir("/#/ayarlar?spotify=hata&mesaj=" + quote(e.mesaj))
            return self._json(200, {"url": url}) if q.get("json") else self._yonlendir(url)
        if yol == spotify.REDIRECT_YOL:
            try:
                spotify.geri_donus((q.get("code") or [""])[0], (q.get("state") or [""])[0], (q.get("error") or [None])[0])
            except spotify.SpotifyHata as e:
                return self._yonlendir("/#/ayarlar?spotify=hata&mesaj=" + quote(e.mesaj))
            return self._yonlendir("/#/ayarlar?spotify=bagli")
        if yol == "/api/ambient/liste/kendi":
            return self._json(200, _kendi())
        if yol == "/api/ambient/liste/gecmis":
            return self._json(*_gecmis())
        if yol == "/api/ambient/liste/kapak":
            try:
                veri = _kapak((q.get("ad") or [""])[0], (q.get("tohum") or [None])[0], (q.get("yazi") or ["0"])[0] == "1",
                              (q.get("stil") or [None])[0], (q.get("tema") or [None])[0])
            except Exception as e:                                              # noqa: BLE001
                return self._json(500, {"error": f"Kapak çizilemedi: {e}"})
            return self._bayt(veri, "image/jpeg")
        if yol == "/api/ambient/yayin":
            return self._json(*_yayin_al())
        if yol == "/api/ambient/otoyayin":
            return self._json(*_oto_gorunum())
        if yol == "/api/ambient/otoyayin/log":
            return self._json(*_oto_log((q.get("id") or [""])[0]))
        if yol == "/api/ambient/distrokid":
            return self._json(*_dk_gorunum())
        if yol.startswith("/api/"):
            return self._json(404, {"error": "Yok"})
        hedef = (WEB / yol.lstrip("/")).resolve()
        if yol in ("", "/") or not str(hedef).startswith(str(WEB.resolve())) or not hedef.is_file():
            hedef = WEB / "index.html"
        if not hedef.exists():
            return self._json(500, {"error": "web/dist yok: cd web && npm install && npm run build"})
        return self._dosya(hedef)

    def do_POST(self):
        yol = urlparse(self.path).path
        if yol == "/api/ambient/baslat":
            return self._json(*_baslat(self._govde()))
        m = re.fullmatch(r"/api/ambient/durdur/([0-9a-z]+)", yol)
        if m:
            return self._json(*_durdur(m.group(1)))
        if yol == "/api/ambient/paket":
            return self._json(*_paket(self._govde()))
        if yol == "/api/ambient/spotify/cikis":
            spotify.cikis()
            return self._json(200, spotify.durum(self.server.server_address[1]))
        if yol == "/api/ambient/spotify/clientid":
            kod, v = _spotify(spotify.client_id_kaydet, self._govde().get("clientId", ""))
            if kod == 200:
                spotify.cikis()                                                 # a new app: sign in again
                v = spotify.durum(self.server.server_address[1])
            return self._json(kod, v)
        if yol == "/api/ambient/spotify/ara":
            kod, v = _spotify(spotify.ara, self._govde().get("q", ""))
            return self._json(kod, {"parcalar": v} if kod == 200 else v)
        if yol == "/api/ambient/spotify/coz":
            kod, v = _spotify(spotify.coz, self._govde().get("link", ""))
            return self._json(kod, {"parca": v} if kod == 200 else v)
        if yol == "/api/ambient/liste/kendi/bul":
            return self._json(*_kendi_bul())
        if yol == "/api/ambient/liste/sandwich":
            return self._json(*_sandwich(self._govde()))
        if yol == "/api/ambient/liste/denetle":
            return self._json(*_denetle(self._govde()))
        if yol == "/api/ambient/liste/isim":
            return self._json(*_isim(self._govde()))
        if yol == "/api/ambient/liste/olustur":
            return self._json(*_olustur(self._govde()))
        if yol == "/api/ambient/liste/otomatik":
            return self._json(*_otomatik(self._govde()))
        if yol == "/api/ambient/liste/populer":
            return self._json(*_populer(self._govde()))
        if yol == "/api/ambient/liste/engelle":
            return self._json(*_engelle(self._govde()))
        if yol == "/api/ambient/liste/kaydet":
            return self._json(*_elle_kaydet(self._govde()))
        if yol == "/api/ambient/yayin":
            return self._json(*_yayin_yaz(self._govde()))
        if yol == "/api/ambient/otoyayin/ayar":
            return self._json(*_oto_ayar(self._govde()))
        if yol == "/api/ambient/otoyayin/baslat":
            return self._json(*_oto_baslat(self._govde()))
        if yol == "/api/ambient/otoyayin/yeniden":
            return self._json(*_oto_yeniden(self._govde()))
        if yol == "/api/ambient/otoyayin/routenote":
            return self._json(*_oto_routenote(self._govde()))
        if yol == "/api/ambient/otoyayin/zamanlayici":
            return self._json(*_oto_zamanlayici(self._govde()))
        m = re.fullmatch(r"/api/ambient/distrokid/(\w+)", yol)
        if m and m.group(1) in DK_UCLAR:
            g = self._govde()
            return self._json(*DK_UCLAR[m.group(1)](g if isinstance(g, dict) else {}))
        return self._json(404, {"error": "Yok"})

    def do_DELETE(self):
        m = re.fullmatch(r"/api/ambient/teslim/(\d+)", urlparse(self.path).path)
        if m:
            return self._json(*_sil(int(m.group(1))))
        return self._json(404, {"error": "Yok"})


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--adres", default="127.0.0.1", help="127.0.0.1 = only this computer")
    ap.add_argument("--tarayici-acma", action="store_true")
    a = ap.parse_args(argv)
    ayarlar.CIKTI.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer((a.adres, a.port), Isleyici)
    # 127.0.0.1, not localhost: Spotify sends the sign-in back to the IP, and the page's own settings live per address
    url = f"http://{'127.0.0.1' if a.adres in ('127.0.0.1', '0.0.0.0') else a.adres}:{a.port}"
    print(f"Ambient Atölye: {url}  (durdurmak için Ctrl+C)\nParçalar: {ayarlar.CIKTI}", flush=True)
    if not a.tarayici_acma:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
