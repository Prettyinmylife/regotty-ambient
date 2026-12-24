"""The DistroKid line of the automatic release: ambient albums of 10-15 new pieces, one artist, its own turn and its own
settings ("DISTROKID" in ayarlar.json), typed into DistroKid and sent by yayin/distrokid.py. The making of the pieces,
the album state file, the logs and the search on Spotify are otoyayin.py's; its RouteNote profiles are not touched and
neither line waits for the other's unfinished album (only for the other's run: one run at a time).

    python -m ambient distrokid                  the album whose turn has come: made, packed, sent
    python -m ambient distrokid --simdi          a new album now (or the unfinished one carried on)
    python -m ambient distrokid --plan           on which days an album goes out
Windows' Task Scheduler runs it every hour once switched on (`zamanlayici`, a task of its own, beside RouteNote's).

Before anything is sent, three things are yours, once: logging in, having the form read on your account (`form_oku`), and
approving the statements DistroKid asks for in your name -- word for word; a changed text is asked again.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import ayarlar
import liste
import otoyayin
import profil

HAT = "distrokid"
PROFIL = "ambient"                                # its styles, names, cover and playlist type (profil.py)
AYAR_ANAHTAR = "DISTROKID"
GOREV = "regotty-ambient DistroKid"
PARCA_SINIR = (10, 15)
DENEME_SINIRI = 3                                 # stopped this many times: waits for "Yeniden dene"
BITMIS = ("gonderildi", "iptal")                  # "taslak" is not: the form is filled and waits for your Done
MAGAZA_PROFIL = ("Apple Music", "YouTube Music", "Instagram", "Facebook")
SURUCU = ayarlar.KOK / "ambient" / "yayin" / "distrokid.py"


def form_dosyasi():
    return ayarlar.GECICI / "distrokid_form.json"


# ---- settings ------------------------------------------------------------------------------------------------------
def varsayilan_ayar():
    return {"aktif": False, "sanatci": "", "yeni_profil": False, "spotify_id": "", "besteci": "", "etiket": "",
            "aralik": profil.ARALIK_GUN, "saat": 10, "gonder": True, "parca_min": PARCA_SINIR[0],
            "parca_max": PARCA_SINIR[1], "beyanlar": {}, "profiller": {}}


def ayar_oku():
    try:
        v = json.loads(otoyayin.AYAR_DOSYA.read_text(encoding="utf-8")).get(AYAR_ANAHTAR) or {}
    except (OSError, ValueError):
        v = {}
    a = varsayilan_ayar()
    a.update({k: x for k, x in v.items() if k in a})
    if not a["besteci"]:                                         # the composer given for RouteNote, until changed here
        a["besteci"] = otoyayin.ayar_oku()["besteci"]
    return a


def ayar_yaz(a):
    try:
        v = json.loads(otoyayin.AYAR_DOSYA.read_text(encoding="utf-8")) if otoyayin.AYAR_DOSYA.exists() else {}
    except ValueError:
        raise ValueError("ayarlar.json okunamadı (bozuk JSON); elle düzelt")
    v[AYAR_ANAHTAR] = a
    otoyayin.AYAR_DOSYA.write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ayar_dogrula(g):
    """a settings form -> (settings, errors); the approved statements are not part of it (`beyan_onayla`)"""
    a, hata = ayar_oku(), []
    temiz = lambda x, n=100: re.sub(r"\s+", " ", str(x or "")).strip()[:n]  # noqa: E731
    for k in ("sanatci", "besteci", "etiket"):
        if k in g:
            a[k] = temiz(g[k])
    if a["besteci"] and len(a["besteci"].split()) < 2:
        hata.append("Besteci: ad ve soyad gerekli (DistroKid ikisini ayrı ister)")
    if a["sanatci"]:
        sorun = liste.ad_denetle(a["sanatci"], (), 100)
        if sorun:
            hata.append("Sanatçı adı: " + "; ".join(sorun))
    for k, (lo, hi), ad in (("aralik", (1, 30), "Aralık"), ("saat", (0, 23), "Saat"), ("parca_min", PARCA_SINIR, "En az parça"),
                            ("parca_max", PARCA_SINIR, "En çok parça")):
        if k in g:
            try:
                a[k] = min(max(int(g[k]), lo), hi)
            except (TypeError, ValueError):
                hata.append(f"{ad} {lo}-{hi} olmalı")
    if a["parca_min"] > a["parca_max"]:
        hata.append("En az parça sayısı en çoktan büyük")
    for k in ("aktif", "gonder", "yeni_profil"):
        if k in g:
            a[k] = bool(g[k])
    if "spotify_id" in g:
        x = temiz(g["spotify_id"], 300)
        m = re.search(r"(?:artist[/:])?([A-Za-z0-9]{22})(?![A-Za-z0-9])", x)
        if x and not m:
            hata.append("Spotify sanatçı linki geçerli değil (open.spotify.com/artist/...)")
        a["spotify_id"] = m.group(1) if m else ""
    if "profiller" in g:                                         # a store with several artists of this name: which one is yours
        x = g["profiller"] if isinstance(g["profiller"], dict) else {}
        if any(k not in MAGAZA_PROFIL or not re.fullmatch(r"new|yok|[\w-]{5,40}|", str(v)) for k, v in x.items()):
            hata.append("Mağaza profili geçerli değil")
        else:
            a["profiller"] = {k: str(v) for k, v in x.items() if v}
    if a["spotify_id"] and a["yeni_profil"]:
        hata.append("Hem 'yeni profil' hem Spotify sanatçı linki olmaz: birini seç")
    return a, hata


# ---- the form on your account, and its statements --------------------------------------------------------------------
def form_durumu():
    """the last reading of the form (`form_oku`), {} when there is none"""
    try:
        v = json.loads(form_dosyasi().read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _norm(m):
    return re.sub(r"\s+", " ", str(m or "")).strip().casefold()


def bekleyen_beyanlar(a=None, form=None):
    """the statements the form asked for that you have not approved in these words"""
    a, form = a or ayar_oku(), form if form is not None else form_durumu()
    return [b for b in form.get("beyanlar") or [] if not b.get("metin") or _norm(a["beyanlar"].get(b["id"])) != _norm(b["metin"])]


def beyan_onayla(g):
    """{id: text as shown to you} approved; only a text the form really asked for, word for word -> error or None"""
    form = {b["id"]: b["metin"] for b in form_durumu().get("beyanlar") or [] if b.get("metin")}
    for k, m in g.items():
        if k not in form or _norm(form[k]) != _norm(m):
            return "Beyan metni formdakiyle aynı değil: sayfayı yenile"
    if not g:
        return "Beyan seçilmedi"
    a = ayar_oku()
    a["beyanlar"] = {**a["beyanlar"], **{k: form[k] for k in g}}
    ayar_yaz(a)
    return None


def beyan_geri_al():
    a = ayar_oku()
    a["beyanlar"] = {}
    ayar_yaz(a)


def _beyan_ekle(yeni):
    """statements met while sending -> shown with the others for your approval"""
    form = form_durumu()
    eski = {b["id"]: b for b in form.get("beyanlar") or []}
    eski.update({b["id"]: b for b in yeni if b.get("id")})
    form["beyanlar"] = list(eski.values())
    form_dosyasi().parent.mkdir(parents=True, exist_ok=True)
    form_dosyasi().write_text(json.dumps(form, ensure_ascii=False, indent=1), encoding="utf-8")


def surucu(*arg, zaman=240):
    """the driver run on its own (opening the window, asking for the login, reading the form) -> (exit code, last line)"""
    p = subprocess.run([otoyayin._python(), str(SURUCU), *arg], cwd=str(ayarlar.KOK), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=zaman, stdin=subprocess.DEVNULL,
                       env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
                       **({"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}))
    return p.returncode, (p.stdout.strip().splitlines() or [p.stderr.strip()[-300:]])[-1]


def form_oku():
    """the form read on your account, nothing sent -> (ok, last line)"""
    a = ayar_oku()
    with otoyayin.kilit():                                       # never over a form being filled
        kod, son = surucu("oku", "--sanatci", a["sanatci"], "--adet", str(a["parca_max"]), "--cikis", str(form_dosyasi()),
                          *(["--yeni"] if a["yeni_profil"] else []))
    return kod == 0, son


def eksikler(a=None, form=None):
    """what is still missing before an album may go out (empty: ready)"""
    a, form = a or ayar_oku(), form if form is not None else form_durumu()
    out = []
    if not a["aktif"]:
        out.append("kapalı")
    if not a["sanatci"]:
        out.append("sanatçı adı yok")
    if not a["besteci"]:
        out.append("besteci (yasal ad) yok")
    if not form.get("tarih"):
        out.append("form henüz okunmadı")
    elif not form.get("tamam"):
        out.append("formda bulunamayan alan var")
    if form.get("tarih") and bekleyen_beyanlar(a, form):
        out.append("onaylanmamış beyan var")
    return out


# ---- albums ----------------------------------------------------------------------------------------------------------
def albumler(v=None):
    return [x for x in (v or otoyayin.durum_oku())["albumler"] if x.get("hat") == HAT]


def acik_album(v=None):
    return next((x for x in albumler(v) if x["durum"] not in BITMIS), None)


def sirada(bugun, a):
    """is an album due today (none today, the last one `aralik` days ago or more)"""
    t = [d for d in (profil._tarih(x.get("tarih")) for x in albumler() if x["durum"] != "iptal") if d]
    return not t or (bugun - max(t)).days >= a["aralik"]


def sonraki_tarihler(bugun, a, gun=21, en_cok=6):
    t = [d for d in (profil._tarih(x.get("tarih")) for x in albumler() if x["durum"] != "iptal") if d]
    d = max(bugun, max(t) + datetime.timedelta(days=a["aralik"])) if t else bugun
    out = []
    while (d - bugun).days <= gun and len(out) < en_cok:
        out.append(d.isoformat())
        d += datetime.timedelta(days=a["aralik"])
    return out


def parca_sayisi(a, tohum):
    import numpy as np
    return int(np.random.default_rng((int(tohum) + 13) % (2 ** 32)).integers(a["parca_min"], a["parca_max"] + 1))


def yeni_album(a, bugun, tohum=None):
    """an album's plan: 10-15 pieces of the ambient profile, a name no album of either line has"""
    v = otoyayin.durum_oku()
    tohum = int(tohum if tohum is not None else time.time() * 1000) % (2 ** 31)
    ad = profil.album_adi(PROFIL, tohum, [x.get("ad", "") for x in v["albumler"]], lambda s: liste.ad_denetle(s, ()))
    return otoyayin.album_guncelle({
        "id": f"dk-{bugun:%Y%m%d}-{tohum % 10000:04d}", "hat": HAT, "profil": PROFIL, "ad": ad, "sanatci": a["sanatci"],
        "tarih": bugun.isoformat(), "baslangic": otoyayin._simdi(), "tohum": tohum,
        "plan": profil.album_plani(PROFIL, tohum, parca_sayisi(a, tohum)), "durum": "uretiliyor", "deneme": 0, "mesaj": "",
        "sanatcilar_diger": []})


def _form_yolu(album):
    return Path(album["paket"]) / "distrokid.json" if album.get("paket") else None


def paketle(album, a):
    """FLACs, the cover and the form (ambient_paket.py), then the form made DistroKid's"""
    sys.path.insert(0, str(ayarlar.KOK / "ambient" / "yayin"))
    import distrokid_paket
    import numpy as np
    p = profil.PROFILLER[PROFIL]
    stil = str(np.random.default_rng(album["tohum"]).choice(p["kapak"]))
    arg = [sys.executable, "-m", "ambient", "paket", "--no", ",".join(str(x["no"]) for x in album["plan"]), "--ad", album["ad"],
           "--sanatci-adi", album["sanatci"], "--besteci", a["besteci"], "--etiket", a["etiket"] or album["sanatci"],
           "--stil", stil, "--tema", p["tema"]]
    kod, satirlar = otoyayin._calistir(album, arg, zaman=3600)
    yol = next((s.split("paket hazir:", 1)[1].strip() for s in satirlar if "paket hazir:" in s), None)
    if kod != 0 or not yol:
        raise RuntimeError("paket hazırlanamadı: " + (satirlar[-1] if satirlar else f"çıkış {kod}"))
    distrokid_paket.donustur(yol, a["besteci"])
    for x in album["plan"]:
        x["baslik"] = distrokid_paket.baslik_harf(x["baslik"])   # as DistroKid (and Spotify) will have it
        liste.yayin_guncelle(x["no"], durum="paketlendi")
    otoyayin.album_guncelle(album, paket=yol, durum="paketlendi", mesaj="paket hazır")


def _gonderildi(album, a):
    for x in album["plan"]:
        liste.yayin_guncelle(x["no"], durum="dagitimciya_yuklendi")
    if a["yeni_profil"]:                                         # its profile exists now
        a = ayar_oku()
        a["yeni_profil"] = False
        ayar_yaz(a)
    return otoyayin.album_guncelle(album, durum="gonderildi", gonderildi=otoyayin._simdi(), belirsiz=False, deneme=0,
                                   link="https://distrokid.com/mymusic/", mesaj="DistroKid'e gönderildi (My Music'te görünüyor)")


def yukle(album, a, komut="yayinla"):
    """DistroKid: the form filled, checked and sent (or only looked up, "kontrol") -> the album's new state"""
    f = _form_yolu(album)
    form = json.loads(f.read_text(encoding="utf-8"))             # the settings of today, not of the day it was packed
    form["otomatik"] = {"gonder": bool(a["gonder"]), "yeni_profil": bool(a["yeni_profil"]), "spotify_id": a["spotify_id"],
                        "profiller": a["profiller"],
                        "beyanlar": a["beyanlar"], "album": album["id"]}
    f.write_text(json.dumps(form, ensure_ascii=False, indent=1), encoding="utf-8")
    eski = album["durum"]
    if komut == "yayinla":
        otoyayin.album_guncelle(album, durum="yukleniyor", mesaj="DistroKid formu dolduruluyor")
    kod, satirlar = otoyayin._calistir(album, [sys.executable, str(SURUCU), komut, album["paket"]], zaman=5 * 3600)
    beyan = [json.loads(s[6:]) for s in satirlar if s.startswith("BEYAN {")]
    if beyan:
        _beyan_ekle(beyan)
    son = next((s for s in reversed(satirlar) if re.match(r"^(GONDERILDI|TASLAK|DUR|HATA|BELIRSIZ|YOK)\b", s)), f"HATA çıkış {kod}")
    tur, _, metin = son.partition(" ")
    if tur == "GONDERILDI":
        return _gonderildi(album, a)
    if tur == "TASLAK":
        return otoyayin.album_guncelle(album, durum="taslak", link="https://distrokid.com/new/", belirsiz=False, deneme=0,
                                       mesaj="Form dolu, DistroKid penceresinde bekliyor: kontrol edip Done'a sen bas")
    if tur == "YOK":
        return otoyayin.album_guncelle(album, durum=eski)
    if tur == "BELIRSIZ":
        return otoyayin.album_guncelle(album, durum="durdu", belirsiz=True, mesaj=metin.strip()[:500])
    return otoyayin.album_guncelle(album, durum="durdu" if tur == "DUR" else "hata", mesaj=metin.strip()[:500],
                                   deneme=album.get("deneme", 0) + 1)


def ilerlet(album, a):
    """the album from where it stands to sent (or to where it stops)"""
    try:
        if not all(x.get("no") and otoyayin._tarif(x["no"]) for x in album["plan"]):
            otoyayin.album_guncelle(album, durum="uretiliyor")
            otoyayin.uret(album)
        if not _form_yolu(album) or not _form_yolu(album).exists():
            paketle(album, a)
        # Done pressed already (by us, or left to you): only looked up in My Music, never filled in again
        return yukle(album, a, "kontrol" if album["durum"] == "taslak" or album.get("belirsiz") else "yayinla")
    except Exception as e:  # noqa: BLE001
        otoyayin._yaz(album, f"HATA {type(e).__name__}: {e}")
        return otoyayin.album_guncelle(album, durum="hata", mesaj=str(e)[:500], deneme=album.get("deneme", 0) + 1)


def yeniden(kimlik, bastan=False):
    """"Yeniden dene"; `bastan`: you are sure the album did not go out (or closed the filled form) -> it is filled in and
    sent again -> error or None"""
    album = next((x for x in albumler() if x["id"] == kimlik), None)
    if album is None:
        return "Albüm yok"
    if album["durum"] in BITMIS:
        return "Bu albüm bitmiş"
    if bastan:
        if album.get("paket"):
            (Path(album["paket"]) / "distrokid_durum.json").unlink(missing_ok=True)
        album.update(belirsiz=False, durum="paketlendi" if album.get("paket") else "uretiliyor")
    otoyayin.album_guncelle(album, deneme=0)
    return None


def vazgec(kimlik):
    """an album given up: the line goes on with the next one (its pieces stay in the library) -> error or None"""
    album = next((x for x in albumler() if x["id"] == kimlik), None)
    if album is None or album["durum"] in BITMIS:
        return "Vazgeçilecek albüm yok"
    otoyayin.album_guncelle(album, durum="iptal", mesaj="vazgeçildi")
    return None


def calistir(simdi=False, zamanli=False, bugun=None):
    """one run -> a short Turkish report"""
    bugun = bugun or datetime.date.today()
    with otoyayin.kilit():
        a = ayar_oku()
        if zamanli and datetime.datetime.now().hour < int(a["saat"]):
            return "saat daha gelmedi"
        eksik = [e for e in eksikler(a) if not (simdi and e == "kapalı")]
        if eksik:
            return "DistroKid: " + ", ".join(eksik)
        album = acik_album()
        if album and album.get("deneme", 0) >= DENEME_SINIRI and not simdi:
            return f"{album['ad']}: üç kez durdu, 'Yeniden dene' bekliyor"
        if album is None:
            if not simdi and not sirada(bugun, a):
                rapor = "DistroKid: bugün yapılacak bir şey yok"
                return rapor + _spotify()
            if shutil.disk_usage(ayarlar.KOK).free < 5e9:
                return "DistroKid: diskte 5 GB'tan az yer var; yeni albüm yapılmadı"
            album = yeni_album(a, bugun)
        album = ilerlet(album, a)
        return f"{album['ad']} (DistroKid): {album['durum']} -- {album.get('mesaj', '')}" + _spotify()


def _spotify():
    try:
        n = otoyayin.spotify_bul()
        return f"; Spotify'da bulunan parça: {n}" if n else ""
    except Exception as e:  # noqa: BLE001
        return f"; Spotify'da arama yapılamadı: {e}"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m ambient distrokid")
    ap.add_argument("--simdi", action="store_true", help="a new album now, off its turn (or the unfinished one carried on)")
    ap.add_argument("--zamanli", action="store_true", help="the hourly task: nothing before the set hour")
    ap.add_argument("--plan", action="store_true", help="only show the days")
    a = ap.parse_args(argv)
    if a.plan:
        ay = ayar_oku()
        print("eksik: " + (", ".join(eksikler(ay)) or "yok"))
        for d in sonraki_tarihler(datetime.date.today(), ay):
            print(d, ay["sanatci"] or "-", f"{ay['parca_min']}-{ay['parca_max']} parça")
        return 0
    try:
        print(calistir(a.simdi, a.zamanli), flush=True)
        return 0
    except RuntimeError as e:
        print(f"DUR {e}", flush=True)
        return 3


if __name__ == "__main__":
    sys.exit(main())
