"""The automatic release: three profiles (sleep, ambient, white noise, profil.py), each its own RouteNote artist.
On its turn (one album a day at most, a profile every `aralik` days) a profile gets ten new pieces made, packed as one
album under its artist (ambient_paket.py: FLACs, an original 3000x3000 cover, the form) and typed into RouteNote and
sent (yayin/routenote.py) -- then, once the album is on Spotify, its tracks are found there and go into the playlists
of their own type only (Playlist Studio: sleep with sleep, ambient with ambient, noise with noise).

Run by Windows' Task Scheduler every hour (`zamanlayici_kur`; a run before the set hour, or on a day that already has
its album, does nothing), or by hand: `python -m ambient otomatik [--profil uyku --simdi] [--plan]`.
Every step is written down (<output>/_otoyayin.json, a log per album in <output>/_otoyayin/), so a run stopped
anywhere -- no RouteNote login, a closed window, a crash -- carries on from there the next time.

What it never does: buy, stream, follow or like anything; touch another account; send a piece whose AI-trace check
found a decoder comb (it is made again); put a slowed / sped-up copy on an album; wave a copyright flag on.
"""
import argparse
import contextlib
import datetime
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import ayarlar
import liste
import profil

AYAR_DOSYA = ayarlar.KOK / "ayarlar.json"


def durum_dosyasi():
    return ayarlar.CIKTI / "_otoyayin.json"


def log_dir():
    return ayarlar.CIKTI / "_otoyayin"


def kilit_dosyasi():
    return ayarlar.GECICI / "otoyayin.kilit"
AYAR_ANAHTAR = "OTOYAYIN"
GOREV = "regotty-ambient Otomatik Yayin"
DENEME_SINIRI = 3                                 # an album that failed this many runs waits for you ("Yeniden dene")
BITMIS = ("gonderildi", "taslak", "iptal")


def _simdi():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


# ---- settings (ayarlar.json, not in git: your legal name is there) -----------------------------------------------
def varsayilan_ayar():
    return {"besteci": "", "etiket": "", "aralik": profil.ARALIK_GUN, "gonder": True, "saat": 10,
            "profiller": {k: {"aktif": False, "sanatci": "", "yeni_profil": False} for k in profil.PROFILLER}}


def ayar_oku():
    try:
        v = json.loads(AYAR_DOSYA.read_text(encoding="utf-8")).get(AYAR_ANAHTAR) or {}
    except (OSError, ValueError):
        v = {}
    a = varsayilan_ayar()
    for k in ("besteci", "etiket", "aralik", "gonder", "saat"):
        if k in v:
            a[k] = v[k]
    for k, p in (v.get("profiller") or {}).items():
        if k in a["profiller"] and isinstance(p, dict):
            a["profiller"][k].update({x: p[x] for x in ("aktif", "sanatci", "yeni_profil") if x in p})
    return a


def ayar_dogrula(g):
    """a settings form -> (settings, errors)"""
    a, hata = ayar_oku(), []
    temiz = lambda x, n=100: re.sub(r"\s+", " ", str(x or "")).strip()[:n]  # noqa: E731
    if "besteci" in g:
        a["besteci"] = temiz(g["besteci"])
        if a["besteci"] and len(a["besteci"].split()) < 2:
            hata.append("Besteci: ad ve soyad (RouteNote ikisini ayrı ister)")
    if "etiket" in g:
        a["etiket"] = temiz(g["etiket"])
    if "aralik" in g:
        try:
            a["aralik"] = min(max(int(g["aralik"]), 1), 30)
        except (TypeError, ValueError):
            hata.append("Aralık 1-30 gün olmalı")
    if "saat" in g:
        try:
            a["saat"] = min(max(int(g["saat"]), 0), 23)
        except (TypeError, ValueError):
            hata.append("Saat 0-23 olmalı")
    if "gonder" in g:
        a["gonder"] = bool(g["gonder"])
    sanatcilar = {}
    for k, p in (g.get("profiller") or {}).items():
        if k not in a["profiller"] or not isinstance(p, dict):
            continue
        if "sanatci" in p:
            a["profiller"][k]["sanatci"] = temiz(p["sanatci"])
        for x in ("aktif", "yeni_profil"):
            if x in p:
                a["profiller"][k][x] = bool(p[x])
    for k, p in a["profiller"].items():
        s = p["sanatci"].casefold()
        if s:
            if s in sanatcilar:
                hata.append(f"{profil.PROFILLER[k]['ad']} ve {profil.PROFILLER[sanatcilar[s]]['ad']} aynı sanatçı: her profil ayrı bir sanatçı olmalı")
            sanatcilar[s] = k
            sorun = liste.ad_denetle(p["sanatci"], (), 100)
            if sorun:
                hata.append(f"{profil.PROFILLER[k]['ad']} sanatçı adı: " + "; ".join(sorun))
    return a, hata


def ayar_yaz(a):
    try:
        v = json.loads(AYAR_DOSYA.read_text(encoding="utf-8")) if AYAR_DOSYA.exists() else {}
    except ValueError:
        raise ValueError("ayarlar.json okunamadı (bozuk JSON); elle düzelt")
    v[AYAR_ANAHTAR] = a
    AYAR_DOSYA.write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def eksikler(a, k):
    """what a profile still needs before it can go out (empty: ready)"""
    p, out = a["profiller"][k], []
    if not p["aktif"]:
        out.append("kapalı")
    if not p["sanatci"]:
        out.append("sanatçı adı yok")
    if not a["besteci"]:
        out.append("besteci (yasal ad) yok")
    return out


def aktifler(a):
    return [k for k in profil.PROFILLER if not eksikler(a, k)]


# ---- state ---------------------------------------------------------------------------------------------------------
def durum_oku():
    try:
        v = json.loads(durum_dosyasi().read_text(encoding="utf-8"))
        return v if isinstance(v, dict) and isinstance(v.get("albumler"), list) else {"albumler": []}
    except (OSError, ValueError):
        return {"albumler": []}


def rn_albumleri(v=None):
    """RouteNote's albums; the DistroKid line's (distrokid_yayin.py, "hat") are in the same file but not its concern"""
    return [x for x in (v or durum_oku())["albumler"] if not x.get("hat")]


def durum_yaz(v):
    f = durum_dosyasi()
    f.parent.mkdir(parents=True, exist_ok=True)
    gecici = f.with_suffix(".json.tmp")
    gecici.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
    gecici.replace(f)


def album_guncelle(album, **alan):
    v = durum_oku()
    for i, a in enumerate(v["albumler"]):
        if a["id"] == album["id"]:
            v["albumler"][i] = album
            break
    else:
        v["albumler"].append(album)
    album.update(alan, guncelleme=_simdi())
    durum_yaz(v)
    return album


@contextlib.contextmanager
def kilit():
    """one run at a time (a stale lock -- its process gone -- is taken over)"""
    k = kilit_dosyasi()
    k.parent.mkdir(parents=True, exist_ok=True)
    if k.exists():
        try:
            pid = int(k.read_text().strip())
        except ValueError:
            pid = 0
        if pid and pid != os.getpid() and _yasiyor(pid):
            raise RuntimeError(f"otomatik yayın zaten çalışıyor (süreç {pid})")
    k.write_text(str(os.getpid()))
    try:
        yield
    finally:
        k.unlink(missing_ok=True)


def _yasiyor(pid):
    if sys.platform == "win32":
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in r.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def calisiyor():
    k = kilit_dosyasi()
    if not k.exists():
        return None
    try:
        pid = int(k.read_text().strip())
    except ValueError:
        return None
    return pid if _yasiyor(pid) else None


# ---- one album -----------------------------------------------------------------------------------------------------
def yeni_album(a, k, bugun, tohum=None):
    v = durum_oku()
    tohum = int(tohum if tohum is not None else time.time() * 1000) % (2 ** 31)
    mevcut = [x.get("ad", "") for x in v["albumler"]]
    sanatcilar = [p["sanatci"] for p in a["profiller"].values() if p["sanatci"]]
    ad = profil.album_adi(k, tohum, mevcut, lambda s: liste.ad_denetle(s, ()))
    album = {"id": f"{k}-{bugun:%Y%m%d}-{tohum % 10000:04d}", "profil": k, "ad": ad,
             "sanatci": a["profiller"][k]["sanatci"], "tarih": bugun.isoformat(), "baslangic": _simdi(),
             "tohum": tohum, "plan": profil.album_plani(k, tohum), "durum": "uretiliyor", "deneme": 0,
             "mesaj": "", "sanatcilar_diger": [s for s in sanatcilar if s != a["profiller"][k]["sanatci"]]}
    return album_guncelle(album)


def _log(album):
    d = log_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{album['id']}.log"


def _yaz(album, satir):
    with open(_log(album), "a", encoding="utf-8") as f:
        f.write(f"[{datetime.datetime.now():%H:%M:%S}] {satir}\n")


def _python():
    """python.exe beside this interpreter (the hourly task runs pythonw, which has no output to pipe on)"""
    p = Path(sys.executable)
    q = p.with_name("python.exe") if p.name.lower() == "pythonw.exe" else p
    return str(q if q.exists() else p)


def _calistir(album, arg, zaman=None):
    """a child process (python.exe, no window), its lines into the album's log -> (exit code, its lines)"""
    arg = [_python()] + list(arg[1:]) if arg and arg[0] == sys.executable else list(arg)
    satirlar = []
    with open(_log(album), "a", encoding="utf-8") as f:
        p = subprocess.Popen(arg, cwd=str(ayarlar.KOK), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                             env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
                             **({"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}))
        t0 = time.time()
        for satir in p.stdout:
            satirlar.append(satir.rstrip())
            f.write(satir)
            f.flush()
            if zaman and time.time() - t0 > zaman:
                p.kill()
                break
        return p.wait(), satirlar


def sonraki_no(klasor):
    m = 0
    for f in Path(klasor).glob("*"):
        r = re.match(r"^(\d+)\s*-", f.name)
        if r:
            m = max(m, int(r.group(1)))
    return m + 1


def _tarif(no):
    f = next((x for x in ayarlar.CIKTI.glob(f"{no} - *.json") if re.match(rf"^{no}\s*-", x.name)), None)
    return json.loads(f.read_text(encoding="utf-8")) if f else None


def _sil(no):
    for f in ayarlar.CIKTI.glob(f"{no} - *"):
        if re.match(rf"^{no}\s*-", f.name):
            f.unlink(missing_ok=True)


def uret(album):
    """the pieces not made yet, one after another (each in its own process); a piece whose AI-trace check found a
    decoder comb is made again with another seed (twice at most)"""
    for i, x in enumerate(album["plan"]):
        if x.get("no") and _tarif(x["no"]):
            continue
        for deneme in range(3):
            no = sonraki_no(ayarlar.CIKTI)
            tohum = int(x["tohum"]) + 7919 * deneme
            arg = [sys.executable, "-m", "ambient", "uret", "--tarz", x["tarz"], "--dakika", f"{x['dakika']:g}",
                   "--tohum", str(tohum), "--no", str(no), "--cikis", str(ayarlar.CIKTI)]
            if x.get("doga"):
                arg += ["--doga", x["doga"]]
            _yaz(album, f"parça {i + 1}/{len(album['plan'])}: {x['tarz']} {x['dakika']:g} dk" + (f" ({x['doga']})" if x.get("doga") else ""))
            kod, _ = _calistir(album, arg, zaman=3600)
            t = _tarif(no)
            if kod != 0 or not t:
                _sil(no)
                raise RuntimeError(f"{i + 1}. parça üretilemedi (çıkış {kod}); ayrıntı günlükte")
            if t.get("ai_izi_sonuc") == "suphe":
                _yaz(album, f"{no} - {t['baslik']}: AI izi kontrolü decoder tarağı buldu -> silinip yeniden yapılıyor")
                _sil(no)
                continue
            x.update(no=no, baslik=t["baslik"], tohum_kullanilan=tohum)
            liste.yayin_guncelle(no, sanatci=album["sanatci"], profil=album["profil"])
            album_guncelle(album, mesaj=f"{i + 1}/{len(album['plan'])} parça hazır")
            break
        else:
            raise RuntimeError(f"{i + 1}. parça üç denemede de AI izi kontrolünden geçmedi")


def paketle(album, a):
    """the album's package (FLACs, the cover, the form) and what the RouteNote script needs on top"""
    p = profil.PROFILLER[album["profil"]]
    import numpy as np
    stil = str(np.random.default_rng(album["tohum"]).choice(p["kapak"]))
    nolar = ",".join(str(x["no"]) for x in album["plan"])
    arg = [sys.executable, "-m", "ambient", "paket", "--no", nolar, "--ad", album["ad"], "--sanatci-adi", album["sanatci"],
           "--besteci", a["besteci"], "--etiket", a["etiket"] or album["sanatci"], "--stil", stil, "--tema", p["tema"]]
    kod, satirlar = _calistir(album, arg, zaman=1800)
    yol = next((s.split("paket hazir:", 1)[1].strip() for s in satirlar if "paket hazir:" in s), None)
    if kod != 0 or not yol:
        raise RuntimeError("paket hazırlanamadı: " + (satirlar[-1] if satirlar else f"çıkış {kod}"))
    f = Path(yol) / "routenote.json"
    form = json.loads(f.read_text(encoding="utf-8"))
    form["otomatik"] = {"gonder": bool(a["gonder"]), "yeni_profil": bool(a["profiller"][album["profil"]]["yeni_profil"]),
                        "genre": p["tur"][0], "genre2": p["tur"][1], "profil": album["profil"], "album": album["id"]}
    f.write_text(json.dumps(form, ensure_ascii=False, indent=1), encoding="utf-8")
    for x in album["plan"]:
        liste.yayin_guncelle(x["no"], durum="paketlendi")
    album_guncelle(album, paket=yol, durum="paketlendi", mesaj="paket hazır")


def yukle(album, a):
    """RouteNote, every step (resumed where the last run stopped) -> the album's new state"""
    album_guncelle(album, durum="yukleniyor", mesaj="RouteNote'a yükleniyor")
    arg = [sys.executable, str(ayarlar.KOK / "ambient" / "yayin" / "routenote.py"), "yayinla", album["paket"]]
    kod, satirlar = _calistir(album, arg, zaman=4 * 3600)
    son = next((s for s in reversed(satirlar) if re.match(r"^(GONDERILDI|TASLAK|DUR|HATA) ", s)), f"HATA çıkış {kod}")
    tur, _, metin = son.partition(" ")
    if tur == "GONDERILDI":
        for x in album["plan"]:
            liste.yayin_guncelle(x["no"], durum="dagitimciya_yuklendi")
        if a["profiller"][album["profil"]]["yeni_profil"]:                     # its profile exists now
            a["profiller"][album["profil"]]["yeni_profil"] = False
            ayar_yaz(a)
        return album_guncelle(album, durum="gonderildi", link=metin.strip(), gonderildi=_simdi(),
                              mesaj="RouteNote'a gönderildi (Distribute)")
    if tur == "TASLAK":
        return album_guncelle(album, durum="taslak", link=metin.strip(), mesaj="RouteNote'ta taslak: Distribute'a sen bas")
    return album_guncelle(album, durum="durdu" if tur == "DUR" else "hata", mesaj=metin.strip()[:500])


def ilerlet(album, a):
    """the album from where it stands to sent (or to where it stops)"""
    try:
        if album["durum"] in ("uretiliyor", "hata", "durdu") and not all(x.get("no") and _tarif(x["no"]) for x in album["plan"]):
            album_guncelle(album, durum="uretiliyor")
            uret(album)
        if not album.get("paket") or not (Path(album["paket"]) / "routenote.json").exists():
            paketle(album, a)
        return yukle(album, a)
    except Exception as e:  # noqa: BLE001
        _yaz(album, f"HATA {type(e).__name__}: {e}")
        return album_guncelle(album, durum="hata", mesaj=str(e)[:500], deneme=album.get("deneme", 0) + 1)


def acik_album(v=None):
    """the album started and not finished (carried on before a new one), if any"""
    return next((x for x in rn_albumleri(v) if x["durum"] not in BITMIS), None)


def calistir(profil_adi=None, simdi=False, zamanli=False, bugun=None):
    """one run -> a short Turkish report. `zamanli`: the hourly task (nothing before the set hour); `profil_adi` with
    `simdi`: a new album for that profile now (even off its turn)"""
    bugun = bugun or datetime.date.today()
    with kilit():
        a = ayar_oku()
        if zamanli and datetime.datetime.now().hour < int(a["saat"]):
            return "saat daha gelmedi"
        rapor = []
        album = acik_album()
        if album and album.get("deneme", 0) >= DENEME_SINIRI and not simdi:
            album = None
            rapor.append("yarım albüm üç kez durdu: 'Yeniden dene' bekliyor")
        elif album:
            if eksikler(a, album["profil"]) and not simdi:
                return f"yarım albüm ({album['ad']}) bekliyor: {', '.join(eksikler(a, album['profil']))}"
        if album is None and not acik_album():
            if profil_adi:
                if eksikler(a, profil_adi):
                    return f"{profil.PROFILLER[profil_adi]['ad']}: " + ", ".join(eksikler(a, profil_adi))
                if not simdi and profil.vadesi_gelen(rn_albumleri(), [profil_adi], bugun, a["aralik"]) is None:
                    return f"{profil.PROFILLER[profil_adi]['ad']}: sırası gelmedi"
                album = yeni_album(a, profil_adi, bugun)
            else:
                k = profil.vadesi_gelen(rn_albumleri(), aktifler(a), bugun, a["aralik"])
                if k:
                    album = yeni_album(a, k, bugun)
        if album:
            album = ilerlet(album, a)
            rapor.append(f"{album['ad']} ({profil.PROFILLER[album['profil']]['ad']}): {album['durum']} -- {album.get('mesaj', '')}")
        try:
            bulunan = spotify_bul()
            if bulunan:
                rapor.append(f"Spotify'da bulunan parça: {bulunan}")
        except Exception as e:  # noqa: BLE001
            rapor.append(f"Spotify'da arama yapılamadı: {e}")
        return "; ".join(rapor) or "bugün yapılacak bir şey yok"


# ---- the tracks on Spotify -> the playlists of their type ---------------------------------------------------------
def spotify_bul(en_cok=30, gun=1, simdi=None):
    """the sent albums' tracks looked up on Spotify (a day after sending, read-only search by title and artist); a
    track found is marked out, with its link -- Playlist Studio then puts it in its profile's playlists only. Several
    artists can share a name: a result from another album is not yours"""
    import spotify
    if not spotify.durum()["bagli"]:
        return 0
    simdi = simdi or datetime.datetime.now().astimezone()
    yayin = liste.yayin_oku()["parcalar"]
    bulunan, sorulan = 0, 0
    for album in durum_oku()["albumler"]:
        if album["durum"] != "gonderildi":
            continue
        try:
            if (simdi - datetime.datetime.fromisoformat(album["gonderildi"])).total_seconds() < gun * 86400:
                continue
        except (KeyError, ValueError):
            continue
        eksik = []
        for x in album["plan"]:
            r = yayin.get(str(x.get("no")), {})
            if not x.get("no") or r.get("spotify_uri") or sorulan >= en_cok:
                continue
            sorulan += 1
            ad = x.get("baslik") or ""
            for p in spotify.ara(f'track:"{ad}" artist:"{album["sanatci"]}"', limit=5):
                if (p.get("ad") or "").casefold() == ad.casefold() and \
                        album["sanatci"].casefold() in {s.casefold() for s in p.get("sanatcilar") or []} and \
                        (p.get("album") or album["ad"]).casefold() == album["ad"].casefold():
                    liste.yayin_guncelle(x["no"], spotify=p["uri"], ad=p["ad"], sanatcilar=p["sanatcilar"])
                    bulunan += 1
                    break
            else:
                eksik.append(x)
        if eksik:                       # Spotify's search lags behind a new release by days: the artist's page has it
            bulunan += _sanatci_sayfasindan(spotify, album, eksik, yayin)
    return bulunan


def _sanatci_sayfasindan(spotify, album, eksik, yayin):
    """the tracks the search did not find, taken from the album on the artist's own Spotify page -- the artist known
    from one of your tracks already found (never a namesake picked by name)"""
    sanatci = album["sanatci"].casefold()
    bilinen = [r["spotify_uri"] for r in yayin.values() if r.get("spotify_uri")
               and sanatci in {s.casefold() for s in r.get("sanatcilar") or []}]
    if not bilinen:
        return 0
    try:
        t = spotify.istek("GET", f"/tracks/{bilinen[-1].rsplit(':', 1)[-1]}")
        sid = next((a["id"] for a in t.get("artists") or [] if (a.get("name") or "").casefold() == sanatci), None)
        if not sid:
            return 0
        j = spotify.istek("GET", f"/artists/{sid}/albums", params={"include_groups": "album,single", "limit": 10})
        aid = next((a["id"] for a in j.get("items") or [] if (a.get("name") or "").casefold() == album["ad"].casefold()), None)
        if not aid:
            return 0
        parcalar = {(p.get("ad") or "").casefold(): p for p in spotify.album_parcalari(spotify.istek("GET", f"/albums/{aid}"))}
    except spotify.SpotifyHata:
        return 0
    bulunan = 0
    for x in eksik:
        p = parcalar.get((x.get("baslik") or "").casefold())
        if p:
            liste.yayin_guncelle(x["no"], spotify=p["uri"], ad=p["ad"], sanatcilar=p["sanatcilar"])
            bulunan += 1
    return bulunan


# ---- Windows' Task Scheduler ----------------------------------------------------------------------------------------
def _pythonw():
    p = Path(sys.executable)
    w = p.with_name("pythonw.exe")
    return w if w.exists() else p


def zamanlayici_kur(gorev=GOREV, komut_adi="otomatik", dakika=5):
    """every hour, no window (pythonw); each run does nothing before the set hour or once the day's album is done"""
    if sys.platform != "win32":
        raise RuntimeError("zamanlayıcı yalnızca Windows'ta (Görev Zamanlayıcı)")
    komut = f'"{_pythonw()}" "{ayarlar.KOK / "ambient" / "__main__.py"}" {komut_adi} --zamanli'
    r = subprocess.run(["schtasks", "/Create", "/F", "/SC", "HOURLY", "/MO", "1", "/ST", f"00:{dakika:02d}", "/TN", gorev, "/TR", komut],
                       capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip() or "görev oluşturulamadı")
    return zamanlayici_durum(gorev)


def zamanlayici_kaldir(gorev=GOREV):
    if sys.platform == "win32":
        subprocess.run(["schtasks", "/Delete", "/F", "/TN", gorev], capture_output=True, text=True)
    return zamanlayici_durum(gorev)


def zamanlayici_durum(gorev=GOREV):
    if sys.platform != "win32":
        return {"var": False, "destek": False}
    r = subprocess.run(["schtasks", "/Query", "/TN", gorev, "/FO", "LIST", "/V"], capture_output=True, text=True,
                       errors="replace")
    if r.returncode != 0:
        return {"var": False, "destek": True}
    alan = {}
    for satir in r.stdout.splitlines():
        k, _, v = satir.partition(":")
        if v:
            alan[k.strip()] = v.strip()
    return {"var": True, "destek": True, "sonraki": alan.get("Next Run Time") or alan.get("Sonraki Çalışma Zamanı"),
            "son": alan.get("Last Run Time") or alan.get("Son Çalışma Zamanı"),
            "durum": alan.get("Status") or alan.get("Durum")}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m ambient otomatik")
    ap.add_argument("--profil", choices=list(profil.PROFILLER))
    ap.add_argument("--simdi", action="store_true", help="a new album for --profil now, off its turn")
    ap.add_argument("--zamanli", action="store_true", help="the hourly task: nothing before the set hour")
    ap.add_argument("--plan", action="store_true", help="only show which profile goes out on which day")
    a = ap.parse_args(argv)
    if a.plan:
        ay = ayar_oku()
        for gun, k in profil.sonraki_tarihler(rn_albumleri(), aktifler(ay), datetime.date.today(), ay["aralik"]):
            print(gun, profil.PROFILLER[k]["ad"], ay["profiller"][k]["sanatci"])
        return 0
    try:
        print(calistir(a.profil, a.simdi, a.zamanli), flush=True)
        return 0
    except RuntimeError as e:
        print(f"DUR {e}", flush=True)
        return 3


if __name__ == "__main__":
    sys.exit(main())
