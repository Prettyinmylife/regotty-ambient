"""regotty-ambient -> RouteNote: an album package from ambient_paket.py typed into RouteNote's own pages, then sent.

Ported from regotty-main (server/scripts/yayin/routenote_doldur.py: the original ambient releases, Oct-Nov 2026) and
YuE_Studio (ayna/routenote_yayin.py: steps resumed after the last finished one, uploads side by side, "Keep Title",
and the final Distribute as verified on a live overview page on 01.12). The same rules:
- a NORMAL Chrome window with its own profile (.gecici/routenote_chrome) that you log into yourself (any CAPTCHA is
  yours); the page's own scripts run, nothing is faked or hidden; when RouteNote refuses, or a page has changed, it
  stops and says why -- the draft stays on RouteNote and the next run carries on from that step;
- an original release, declared as it is: cover versions No, lyrics No (instrumental), the composer your legal name,
  Producer the artist, every store, YouTube Content ID off (the pieces are played on CC0 / public-domain recordings or
  are synthesised noise: the Content ID statement would not be true);
- the artist: the RouteNote / Spotify profile of exactly that name, or a NEW profile only when the package asks for it
  (a profile's first release) -- three artists must never land on one profile;
- Smart Review: a copyright or cover flag stops; sound-type remarks (instrumental, ambient) are expected;
- the final Distribute ("Complete Release") only when the package says otomatik.gonder (the automatic release, as you
  asked on 2026-12-08); otherwise the release is left as a draft for you.

    python ambient/yayin/routenote.py baslat              Chrome on RouteNote's login page (log in, leave it open)
    python ambient/yayin/routenote.py durum               GIRIS VAR / GIRIS YOK / CHROME YOK
    python ambient/yayin/routenote.py yayinla <package>   every step, resuming after the last finished one
Output lines: ADIM i n ad | BILGI ... | BAYRAK ... | DUR ... (exit 3) | TASLAK <url> | GONDERILDI <url> (exit 0) |
HATA ... (exit 1)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
PORT = 9334                                                     # not YuE_Studio's 9333: both can be open at once
PROFIL = KOK / ".gecici" / "routenote_chrome"
B = "https://www.routenote.com"
DURUM_DOSYA = "routenote_durum.json"

for _akis in (sys.stdout, sys.stderr):                          # the Turkish console code page cannot print every sign
    try:
        _akis.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def yaz(*a):
    try:
        print(*a, flush=True)
    except Exception:
        pass


class Dur(Exception):
    """a stop that is yours to resolve (log in, an artist profile, a copyright flag, a page that changed)"""


def chrome_yolu():
    adaylar = [Path(os.environ.get(k, "")) / "Google/Chrome/Application/chrome.exe"
               for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    adaylar += [Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
                Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")]
    return next((p for p in adaylar if p.is_file()), None)


def chrome_ac():
    """Chrome with this tool's own profile on RouteNote's login page; your own Chrome is not touched"""
    yol = chrome_yolu()
    if yol is None:
        raise Dur("Chrome bulunamadı (Program Files\\Google\\Chrome). Chrome'u kur ya da yolunu düzelt.")
    PROFIL.mkdir(parents=True, exist_ok=True)
    subprocess.Popen([str(yol), f"--remote-debugging-port={PORT}", f"--user-data-dir={PROFIL}", "--no-first-run",
                      "--no-default-browser-check", f"{B}/rn/login"])


# ------------------------------------------------------------------ browser
def baglan(p, ac=True):
    """the RouteNote window (opened if it is not, when `ac`) -> (browser, page)"""
    for deneme in range(30):
        try:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
            break
        except Exception:
            if not ac:
                raise Dur("RouteNote Chrome penceresi açık değil. Otomatik yayın sekmesinde 'RouteNote penceresini aç'a bas, "
                          "giriş yap, pencereyi açık bırak.")
            if deneme == 0:
                chrome_ac()
                yaz("BILGI RouteNote Chrome penceresi açıldı")
            time.sleep(1)
    else:
        raise Dur("RouteNote Chrome penceresine bağlanılamadı")
    ctx = br.contexts[0]
    sayfa = next((s for s in ctx.pages if "routenote.com" in s.url), None) or (ctx.pages[0] if ctx.pages else ctx.new_page())
    return br, sayfa


def yuklen(s, ek=400):
    try:
        s.wait_for_load_state("load", timeout=15_000)
    except Exception:
        pass
    s.wait_for_timeout(ek)


def git(s, yol, bekle=500):
    s.goto(f"{B}{yol}", wait_until="domcontentloaded")
    yuklen(s, bekle)


def girisli(s):
    git(s, "/rn/create_album", 1500)
    return "/login" not in s.url and s.locator("input[name='edit_album_info_release']").count() > 0


def gorunen(s, secici):
    for el in s.locator(secici).all():
        try:
            if el.is_visible():
                return el
        except Exception:
            continue
    return None


def tikla(s, secici, zorunlu=True):
    """a visible element by a real click; RouteNote's hidden list items by their own click handler"""
    el = s.locator(secici).first
    if el.count() == 0:
        if zorunlu:
            raise Dur(f"RouteNote sayfasında beklenen alan yok ({secici}); sayfa değişmiş olabilir.")
        return False
    if el.is_visible():
        el.click()
    else:
        el.dispatch_event("click")
    s.wait_for_timeout(300)
    return True


def isaretle(s, secici, zorunlu=True):
    """a check box ticked once: pressed only when it is not ticked yet (pressing a ticked one would undo it, and a step
    is run again after a stop)"""
    el = s.locator(secici).first
    if el.count() == 0:
        if zorunlu:
            raise Dur(f"RouteNote sayfasında beklenen kutu yok ({secici}); sayfa değişmiş olabilir.")
        return False
    try:
        if el.is_checked():
            return True
    except Exception:
        pass
    return tikla(s, secici, zorunlu)


def bas(el):
    """a save button pressed; the next page is waited for by the caller (RouteNote can take over a minute to save a
    10-track page, longer than Playwright's own 30 s wait after a click -- 08.12, the track details)"""
    el.click(no_wait_after=True)


def doldur(s, secici, deger):
    if s.locator(secici).count() == 0:
        raise Dur(f"RouteNote sayfasında beklenen alan yok ({secici}); sayfa değişmiş olabilir.")
    s.fill(secici, deger)


KEEP_TITLE = ("#title_exists_modal button:has-text('Keep Title')", "#track_title_exists_modal button:has-text('Keep Title')",
              "button:has-text('Keep Title')")


def ayni_ad_penceresi(s) -> bool:
    """RouteNote's "a release / track with this title already exists" (a new name recommended, "although this is not
    required"): Keep Title -- the cover carries the name"""
    for secici in KEEP_TITLE:
        el = gorunen(s, secici)
        if el:
            try:
                el.click()
            except Exception:
                el.dispatch_event("click")
            s.wait_for_timeout(1200)
            yaz("BILGI RouteNote: aynı adda başka bir yayın / parça var -> 'Keep Title'")
            return True
    return False


def kaydet_bekle(s, once, sure=90.0):
    t0 = time.time()
    while time.time() - t0 < sure:
        if ayni_ad_penceresi(s):
            t0 = time.time()
            continue
        if s.url != once:
            break
        s.wait_for_timeout(500)


def sayfa_kaydet(s, D, ad):
    """the page's html, to look at later (and to fix this script if RouteNote changed a page)"""
    try:
        D.mkdir(parents=True, exist_ok=True)
        (D / f"{ad}.html").write_text(s.content(), encoding="utf-8")
    except Exception:
        pass


def ad_soyad(tam):
    ilk, _, son = str(tam).strip().rpartition(" ")
    return (ilk, son) if ilk else (son, "")


def dosya_ver(s, secici, yol):
    """a file to a file field; over ~45 MB a Chrome Playwright did not launch is handed the path through DevTools"""
    if Path(yol).stat().st_size < 45e6:
        s.set_input_files(secici, str(yol), timeout=900_000)
        return
    cdp = s.context.new_cdp_session(s)
    try:
        kok = cdp.send("DOM.getDocument", {"depth": 0})["root"]["nodeId"]
        nid = cdp.send("DOM.querySelector", {"nodeId": kok, "selector": secici})["nodeId"]
        cdp.send("DOM.setFileInputFiles", {"files": [str(Path(yol).resolve())], "nodeId": nid})
    finally:
        cdp.detach()


# ------------------------------------------------------------------ the package
class Paket:
    """an ambient_paket.py folder: routenote.json (+ "otomatik": {"gonder", "yeni_profil", "genre", "genre2"}),
    the FLACs, kapak.jpg; this script's progress in routenote_durum.json, the pages it saw in sayfalar/"""

    def __init__(self, klasor):
        self.k = Path(klasor)
        self.f = json.loads((self.k / "routenote.json").read_text(encoding="utf-8"))
        self.D = self.k / "sayfalar"
        self.durum_f = self.k / DURUM_DOSYA
        self.durum = json.loads(self.durum_f.read_text(encoding="utf-8")) if self.durum_f.is_file() else {"bitti": []}

    @property
    def y(self):
        return self.f["yayin"]

    @property
    def oto(self):
        return self.f.get("otomatik") or {}

    @property
    def parcalar(self):
        return self.f["parcalar"]

    @property
    def album(self):
        return self.durum.get("album")

    def kaydet(self, **alan):
        self.durum.update(alan)
        self.durum_f.write_text(json.dumps(self.durum, ensure_ascii=False, indent=1), encoding="utf-8")


def sahip(satir):
    """"2026 Name" -> "Name" (the (C) / (P) line's owner)"""
    return str(satir).split(" ", 1)[1].strip() if " " in str(satir) else str(satir).strip()


def besteci(P):
    b = str(P.parcalar[0].get("besteci") or "").strip()
    if not b or b.upper().startswith("DOLDUR"):
        raise Dur("Besteci (senin yasal adın) pakette yok: Otomatik yayın sekmesinde 'Besteci (yasal ad)' alanını doldur.")
    return b


# ------------------------------------------------------------------ steps
def yeni(s, P):
    if P.album:
        return
    if not girisli(s):
        raise Dur("RouteNote'a giriş yapılmamış. Açılan Chrome penceresinde giriş yap (CAPTCHA'yı sen işaretle); "
                  "bir sonraki çalışmada kaldığı yerden devam eder.")
    sayfa_kaydet(s, P.D, "yeni_once")
    doldur(s, "input[name='edit_album_info_release']", P.y["ad"])
    bas(s.locator("[name='album_save']").first)
    for _ in range(80):
        if re.search(r"edit_?album/\d+", s.url):
            break
        ayni_ad_penceresi(s)
        s.wait_for_timeout(500)
    s.wait_for_url(re.compile(r"edit_?album/\d+"), timeout=60_000)
    no = re.search(r"edit_?album/(\d+)", s.url).group(1)
    P.kaydet(album=no)
    sayfa_kaydet(s, P.D, "yeni_sonra")
    yaz(f"BILGI taslak açıldı: {no}")


def bilgi(s, P):
    """release details: cover versions No, lyrics No, the genres, the composer, (C) / (P), label, Not Explicit,
    today's date, the artist typed into its picker"""
    y = P.y
    git(s, f"/rn/editalbum/{P.album}", 1500)
    isaretle(s, "#No3")                                                           # cover versions: No
    isaretle(s, "#No1", zorunlu=False)                                            # lyrics: No (instrumental)
    tikla(s, f"div.genere_app[id='{P.oto.get('genre') or y.get('genre') or 'Electronic'}']")
    tikla(s, f"div.genere_apps[id='{P.oto.get('genre2') or y.get('genre2') or 'New Age'}']", zorunlu=False)
    ilk, son = ad_soyad(besteci(P))
    doldur(s, "#edit_album_first_composer", ilk); doldur(s, "#edit_album_last_composer", son)
    s.locator("#edit_album_last_composer").press("Tab")
    s.wait_for_timeout(400)
    doldur(s, "#cpy_name", sahip(y["c_satiri"]))
    doldur(s, "#edit_album_info_pcopyname", sahip(y["p_satiri"]))
    doldur(s, "#edit_album_info_label", y["label"])
    tikla(s, "div.explicit[id='Not Explicit']")
    if s.locator("#edit_album_info_org_date").get_attribute("readonly") is None:
        doldur(s, "#edit_album_info_org_date", time.strftime("%Y/%m/%d"))
    art = s.locator("#edit_album_info_artist")
    if not art.input_value():
        art.click(); s.wait_for_timeout(800)
        art.press_sequentially(y["ana_sanatci"], delay=60)
        try:
            s.wait_for_selector("div.autocomplete-suggestion", state="attached", timeout=6000)
        except Exception:
            pass
        s.wait_for_timeout(900)
    sayfa_kaydet(s, P.D, "bilgi_dolu")


def oneriler(s):
    return s.evaluate("""() => [...document.querySelectorAll('div.autocomplete-suggestion')].map(e =>
        [e.dataset.langname || '', e.dataset.langfollowers || '', e.dataset.langartisturi || ''])""")


def bilgi_tamamla(s, P):
    """the artist: the profile of exactly that name (RouteNote's "Use my existing profile" only when its text names
    this artist); a NEW Spotify artist page only when the package asks for it (the profile's first release)"""
    ad = P.y["ana_sanatci"].strip().casefold()
    if P.oto.get("yeni_profil"):
        el = gorunen(s, "text=Create a new profile")
        if el:
            el.click(); s.wait_for_timeout(1500)
        ok = gorunen(s, "#rn_btn_new_close")
        if ok:
            ok.click(); s.wait_for_timeout(800)
        yaz("BILGI yeni Spotify sanatçı profili istendi (bu profilin ilk yayını)")
    else:
        secildi = False
        for i, (isim, takip, uri) in enumerate(oneriler(s)):
            if isim.strip().casefold() == ad and uri and uri != "undefined":
                el = s.locator("div.autocomplete-suggestion").nth(i)
                (el.click() if el.is_visible() else el.dispatch_event("click")); s.wait_for_timeout(1500)
                yaz(f"BILGI var olan sanatçı profili seçildi: {isim} ({takip} takipçi)"); secildi = True
                break
        mevcut = gorunen(s, "#rn_btn_exist")
        if mevcut:
            metin = " ".join((s.locator("#exist_terms").inner_text() if s.locator("#exist_terms").count() else "").split())
            if secildi or ad in metin.casefold():
                mevcut.click(); s.wait_for_timeout(1200); secildi = True
                yaz("BILGI RouteNote: 'Use my existing profile'")
            else:
                sayfa_kaydet(s, P.D, "bilgi_profil_belirsiz")
                raise Dur(f"RouteNote 'Use my existing profile' önerdi ama hangi profil olduğu '{P.y['ana_sanatci']}' değil "
                          f"({metin[:160]}). Yanlış sanatçıya gitmesin diye durdum; RouteNote'ta kontrol et.")
        if not secildi:
            sayfa_kaydet(s, P.D, "bilgi_profil_yok")
            liste = ", ".join(f"{i} ({t})" for i, t, _ in oneriler(s)[:6]) or "öneri yok"
            raise Dur(f"'{P.y['ana_sanatci']}' için var olan sanatçı profili bulunamadı (RouteNote'un önerileri: {liste}). "
                      "Bu sanatçının ilk yayınıysa Otomatik yayın sekmesinde 'RouteNote'ta profili yok, ilk yayında aç' "
                      "kutusunu işaretle.")
    if not s.locator("#edit_album_info_org_date").input_value():
        s.locator("#button2").click(); s.wait_for_timeout(1000)
        bugun = gorunen(s, "td.today") or gorunen(s, "td.selected")
        if bugun:
            bugun.click(); s.wait_for_timeout(800)
    sayfa_kaydet(s, P.D, "bilgi_tamam")


def bilgi_kaydet(s, P):
    ok = gorunen(s, "#contrib_terms button")
    if ok:
        ok.click(); s.wait_for_timeout(500)
    if s.locator("#contributors_name").count() and not s.locator("#contributors_name").input_value():
        doldur(s, "#edit_album_first_contributor", P.y["ana_sanatci"])              # Producer: the artist
        s.locator("#edit_album_first_contributor").press("Tab"); s.wait_for_timeout(500)
    once = s.url
    bas(s.locator("input[name='album_save']").first)
    kaydet_bekle(s, once)
    yuklen(s)
    ayni_ad_penceresi(s)
    sayfa_kaydet(s, P.D, "bilgi_sonra")
    hata = [e.inner_text().strip() for e in s.locator(".error, .messages.error").all() if e.is_visible()]
    if hata and "editalbum" in s.url.replace("_", ""):
        raise Dur("RouteNote bilgileri kaydetmedi: " + " / ".join(hata)[:300])


def yuklendi(s, i, ad, t0, sinir=3600):
    durum = "statusuptxt1" if i == 1 else f"status{i}"
    hatalar = [f"#statuserror{i}", f"#bitmsg{i}", f"#duperr{i}", f"#choserr{i}", f"#empterrmsg{i}"] if i > 1 else \
        ["#statuserrmsg1", "#bit1msg", "#duperr1", "#choseerr1", "#empterr"]
    while time.time() - t0 < sinir:
        metin = s.evaluate(f"() => (document.getElementById('{durum}') || {{}}).innerText || ''").strip()
        if metin.startswith("100%"):
            yaz(f"BILGI {i}. {ad}: yüklendi ({time.time() - t0:.0f} sn)")
            return
        for h in hatalar:
            el = gorunen(s, h)
            if el and el.inner_text().strip():
                raise Dur(f"{i}. {ad}: RouteNote yüklemeyi kabul etmedi -- {el.inner_text().strip()}")
        s.wait_for_timeout(1000)
    raise Dur(f"{i}. {ad}: yükleme {sinir} sn'de bitmedi")


def _ekle_dugmesi(s, i):
    return next(filter(None, (gorunen(s, x) for x in ["#rn_track"] + [f"#rn_add{j}" for j in range(i - 1, 0, -1)])), None)


def parcalar(s, P):
    """one row after another: its file, its title, then wait until the page has it all before the next row. Side by
    side (as YuE_Studio does) RouteNote stored the files in the order their uploads FINISHED while the titles kept
    the rows' order -- on 08.12 "Evening Snow" carried Slumber's audio (caught on the track details page)"""
    git(s, f"/rn/addaudiomp3/form/{P.album}", 800)
    for i, p in enumerate(P.parcalar, 1):
        flac = P.k / p["dosya"]
        if not flac.is_file():
            raise Dur(f"{flac.name} pakette yok")
        if s.locator(f"#edit-Origin{i}").count() == 0:
            btn = _ekle_dugmesi(s, i)
            if btn is None:
                raise Dur(f"{i}. parça için RouteNote'ta 'Add Track' bulunamadı")
            btn.click(); s.wait_for_timeout(600)
        t0 = time.time()
        ekli = s.evaluate(f"() => (document.getElementById('edit-Origin{i}').files[0] || {{}}).name || ''")
        if ekli != flac.name:
            dosya_ver(s, f"#edit-Origin{i}", flac)
        if s.locator(f"#edit-tracknio{i}").input_value() != p["ad"]:
            doldur(s, f"#edit-tracknio{i}", p["ad"])
        yuklendi(s, i, p["ad"], t0)
    sayfa_kaydet(s, P.D, "parcalar_dolu")


CIDDI = ("copyright", "cover")                     # Smart Review flags never waved on for an original release


def smart_review_acik(s):
    try:
        return s.evaluate("() => String(window.smartReviewEnabled ?? '1')") not in ("0", "false")
    except Exception:
        return True


def smart_review(s, n, bekle=120):
    t0, a = time.time(), {}
    if not smart_review_acik(s):
        return {i: None for i in range(1, n + 1)}
    while time.time() - t0 < bekle:
        a = s.evaluate("() => window.smartReviewAnalysis ? JSON.parse(JSON.stringify(window.smartReviewAnalysis)) : {}") or {}
        if all(str(i) in a for i in range(1, n + 1)):
            break
        s.wait_for_timeout(1000)
    return {i: ({kat: sorted(k for k, v in d.items() if v) for kat, d in a[str(i)].items()} if str(i) in a else None)
            for i in range(1, n + 1)}


def ciddi_bayraklar(P, sr):
    return [P.parcalar[int(i) - 1]["ad"] for i, r in (sr or {}).items() if r and any(r.get(k) for k in CIDDI)]


def incele(s, P):
    if f"addaudiomp3/form/{P.album}" not in s.url:
        git(s, f"/rn/addaudiomp3/form/{P.album}")
    if not smart_review_acik(s):
        yaz("BILGI RouteNote Smart Review bu hesapta kapalı; beklenmeden devam ediliyor")
        P.kaydet(smart_review={})
        return
    sr = smart_review(s, len(P.parcalar))
    for i, p in enumerate(P.parcalar, 1):
        r = sr[i]
        yaz("BAYRAK " + json.dumps({"parca": p["ad"], "sonuc": {k: v for k, v in (r or {}).items() if v} if r else None},
                                   ensure_ascii=False))
    P.kaydet(smart_review=sr)


def parcalar_kaydet(s, P):
    if f"addaudiomp3/form/{P.album}" not in s.url:
        git(s, f"/rn/addaudiomp3/form/{P.album}")
    once = s.url
    bas(s.locator("#edit-submit").first)
    for _ in range(120):
        s.wait_for_timeout(1000)
        if s.url != once:
            break
        if ayni_ad_penceresi(s):
            continue
        devam = gorunen(s, "button:has-text('Continue Anyway')")
        if devam:
            ciddi = ciddi_bayraklar(P, P.durum.get("smart_review"))
            if ciddi:
                sayfa_kaydet(s, P.D, "parcalar_smart_review")
                raise Dur("Smart Review telif / cover uyarısı verdi (" + ", ".join(ciddi) + "). Taslak RouteNote'ta duruyor; "
                          "uyarıya kendin bak.")
            yaz("BILGI Smart Review: yalnızca ses türü notları -> Continue Anyway")
            devam.click()
    yuklen(s)
    sayfa_kaydet(s, P.D, "parcalar_sonra")


# each row of the track details page: its audio (RouteNote keeps the uploaded file's name: "05 - Slumber.flac" ->
# .../050-0Slumber_<n>.flac), its length (m:ss), its title and track number as the page holds them
JS_SATIRLAR = """() => [...document.querySelectorAll('audio.modalAudio')].map(a => { const i = a.dataset.index;
    const v = id => (document.getElementById(id) || {}).value || '';
    return {i: Number(i), src: a.getAttribute('src') || '', sure: v('playtime' + i),
            ad: v('edit-audio-tags' + i + '-title'), no: v('edit-audio-tags' + i + '-trackno')}; })"""


def _sn(mmss):
    try:
        dk, sn = str(mmss).split(":")
        return int(dk) * 60 + int(sn)
    except ValueError:
        return None


def satir_eslesmesi(satirlar, parcalar):
    """the page's rows -> {row: the package's track index}, each by the file its audio came from; its length must be
    that track's (a second or two either way)"""
    out = {}
    for r in satirlar:
        dosya = str(r.get("src") or "").rsplit("/", 1)[-1]
        m = re.match(r"(\d{2})0-0", dosya)
        if not m:
            raise Dur(f"Parça ayrıntıları sayfasında {r.get('i')}. satırın sesi tanınamadı ({dosya[:60]}); sayfa değişmiş olabilir.")
        k = int(m.group(1)) - 1
        if not 0 <= k < len(parcalar) or k in out.values():
            raise Dur(f"Parça ayrıntıları sayfasında {dosya[:60]} beklenmeyen ya da iki kez var.")
        sure = _sn(r.get("sure"))
        if sure is not None and parcalar[k].get("sure_sn") and abs(sure - float(parcalar[k]["sure_sn"])) > 2.5:
            raise Dur(f"{parcalar[k]['ad']}: RouteNote'taki ses {r.get('sure')} sürüyor, pakettekinden farklı; durdum.")
        out[int(r["i"])] = k
    if len(out) != len(parcalar):
        raise Dur(f"Parça ayrıntıları sayfasında {len(out)} parça var, pakette {len(parcalar)}.")
    return out


# the overview page (/rn/edit_album/<id>), as on 08.12: "Track No.1 7.08 Track Title: Not Explicit Evening Snow
# Artist Primary XXABC2600001 View Track Details ..." -- the tracks the release really holds
OZET_PARCA = re.compile(r"Track No\.(\d+) (\d+)\.(\d{2}) Track Title: (?:Not Explicit |Explicit |Cleaned Version )?(.*?)"
                        r"(?= Track No\.\d+ |$)")


def ozet_sorunlari(metin, parcalar, sanatci):
    """what is wrong with the overview's track list against the package -> list of problems (empty: all right): the
    count, and for each number its title (followed by the artist) and its length (two seconds either way)"""
    bulunan = [(int(m.group(1)), int(m.group(2)) * 60 + int(m.group(3)), m.group(4)) for m in OZET_PARCA.finditer(metin)]
    out = []
    if len(bulunan) != len(parcalar):
        out.append(f"özet sayfasında {len(bulunan)} parça var, pakette {len(parcalar)}")
    for no, sure, geri in bulunan:
        if not 1 <= no <= len(parcalar):
            out.append(f"beklenmeyen parça numarası {no}")
            continue
        p = parcalar[no - 1]
        if not geri.startswith(f"{p['ad']} {sanatci}"):
            out.append(f"{no}. parça '{geri[:40]}', beklenen '{p['ad']}'")
        if p.get("sure_sn") and abs(sure - float(p["sure_sn"])) > 2.5:
            out.append(f"{no}. {p['ad']}: süre {sure // 60}:{sure % 60:02d}, pakette {int(p['sure_sn']) // 60}:{int(p['sure_sn']) % 60:02d}")
    return out


def ozet_kontrol(s, P, git_=True):
    """the overview page read; stops (no Distribute) when its tracks are not the package's"""
    if git_:
        git(s, f"/rn/edit_album/{P.album}", 1500)
    metin = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", " ", s.content(),
                                                    flags=re.S)).split())
    sorun = ozet_sorunlari(metin, P.parcalar, P.y["ana_sanatci"])
    if sorun:
        sayfa_kaydet(s, P.D, "ozet_sorun")
        raise Dur("RouteNote'taki parçalar paketle eşleşmiyor: " + "; ".join(sorun[:5]) + ". Distribute'a gitmedim.")
    yaz(f"BILGI özet kontrolü: {len(P.parcalar)} parça doğru sırada, adları ve süreleri paketteki gibi")


def eslesmeyenler(satirlar, es, parcalar):
    """the rows whose title or track number is not those of the audio they play"""
    return [f"{r['ad']} ({r['no']}) çalan: {parcalar[es[r['i']]]['ad']}" for r in satirlar
            if r["ad"] != parcalar[es[r["i"]]]["ad"] or r["no"] != str(es[r["i"]] + 1)]


def meta(s, P):
    """track details, row by row as the page lists them, each row from the track its audio IS: not a cover, the
    composer where empty, the preview from the fullest part of that piece. A row's title and number are never changed
    here -- on 08.12 that turned the draft's ten tracks into new records without audio -- so a row whose audio is not
    its title's stops the release (uploads go one by one to keep them together)"""
    git(s, f"/rn/?q=trackmetadata/form/{P.album}", 1500)                          # a fresh page: no window left open
    ilk, son = ad_soyad(besteci(P))
    satirlar = s.evaluate(JS_SATIRLAR)
    if satirlar and all(not r["src"] and not r["sure"] for r in satirlar):
        # once the details are saved, this page shows a blank form (new numbers and ISRCs, no audio) that must never
        # be saved; the release's own tracks are on the overview page
        yaz("BILGI parça ayrıntıları daha önce kaydedilmiş; özet sayfasından kontrol ediliyor")
        P.kaydet(meta_kayitli=True)
        return
    P.kaydet(meta_kayitli=False)
    es = satir_eslesmesi(satirlar, P.parcalar)
    yanlis = eslesmeyenler(satirlar, es, P.parcalar)
    if yanlis:
        sayfa_kaydet(s, P.D, "meta_eslesmiyor")
        raise Dur("RouteNote'ta parça adı ile sesi eşleşmiyor (" + "; ".join(yanlis) + "). Taslak gönderilmedi; "
                  "bu taslağı RouteNote'ta sil, paket yeni bir taslakla yeniden yüklenir.")
    for r in sorted(satirlar, key=lambda x: x["i"]):
        i, k = r["i"], es[r["i"]]
        p = P.parcalar[k]
        isaretle(s, f"#No{i}", zorunlu=False)                                     # this track is not a cover version
        for sec, deger in ((f"#edit_album_first_composer{i}", ilk), (f"#edit_album_last_composer{i}", son)):
            if s.locator(sec).count() and not s.locator(sec).input_value():
                doldur(s, sec, deger)
        if p.get("onizleme_sn") and s.locator(f"#numOnly{i}").count():
            t = int(p["onizleme_sn"])
            doldur(s, f"#numOnly{i}", f"{t // 60:02d}"); doldur(s, f"#numOnlysec{i}", f"{t % 60:02d}")
            s.locator(f"#numOnlysec{i}").press("Tab")
    yaz(f"BILGI {len(satirlar)} parçanın adı, numarası ve sesi eşleşiyor; önizlemeler girildi")
    sayfa_kaydet(s, P.D, "meta_dolu")


def meta_kaydet(s, P):
    if P.durum.get("meta_kayitli"):
        ozet_kontrol(s, P)
        return
    once = s.url
    bas(gorunen(s, "#edit-submit") or s.locator("#edit-submit").first)
    for _ in range(240):
        s.wait_for_timeout(1000)
        if s.url != once:
            break
        if ayni_ad_penceresi(s):
            continue
        if gorunen(s, "#Preview_Start_Time_length"):                              # "preview longer than the track"
            sayfa_kaydet(s, P.D, "meta_onizleme")
            tikla(s, "#rn_btn_var121", zorunlu=False)
            raise Dur("RouteNote önizleme başlangıcını kabul etmedi (parçadan uzun). Taslak RouteNote'ta; günlükte hangi parça.")
        m = gorunen(s, "#smrtTrackModal button:has-text('Continue Anyway')") or gorunen(s, "button:has-text('Continue Anyway')")
        if m:
            ciddi = ciddi_bayraklar(P, P.durum.get("smart_review"))
            if ciddi:
                sayfa_kaydet(s, P.D, "meta_smart_review")
                raise Dur("Smart Review telif / cover uyarısı (" + ", ".join(ciddi) + "): taslak RouteNote'ta, karar senin.")
            yaz("BILGI RouteNote: destek belgesi istenmedi / beklenen notlar -> Continue Anyway")
            m.click()
    yuklen(s)
    sayfa_kaydet(s, P.D, "meta_sonra")
    if "trackmetadata" in s.url:
        raise Dur("RouteNote parça ayrıntılarını kaydetmedi (sayfada eksik alan olabilir). Taslağı RouteNote'ta aç ve kontrol et.")
    P.kaydet(meta_kayitli=True)
    ozet_kontrol(s, P)                       # the tracks as RouteNote holds them (never the details page again)


def onay(s, P):
    if "confirm_upload" not in s.url:
        git(s, f"/rn/confirm_upload/form/{P.album}")
    once = s.url
    bas(gorunen(s, "#edit-Im-Finished") or s.locator("#edit-Im-Finished").first)
    kaydet_bekle(s, once)
    yuklen(s)
    sayfa_kaydet(s, P.D, "onay_sonra")


def kapak(s, P):
    git(s, f"/rn/addart/form/{P.album}")
    alanlar = s.evaluate("""() => [...document.querySelectorAll('input[type=file]')].filter(e => {
        let p = e; while (p) { const cs = getComputedStyle(p); if (cs.display === 'none' || cs.visibility === 'hidden') return false;
        p = p.parentElement; } return true; }).map(e => e.id)""")
    if not alanlar:
        raise Dur("Kapak sayfasında yükleme alanı bulunamadı")
    s.set_input_files(f"#{alanlar[0]}", str(P.k / "kapak.jpg"))
    for _ in range(20):
        if gorunen(s, "#addart_savbtn") or any(gorunen(s, x) for x in ("#rn_error_bx", "#error_bx", "#err_bx", "#ero_bx")):
            break
        s.wait_for_timeout(500)
    s.wait_for_timeout(500)
    hata = [e.inner_text().strip() for e in (gorunen(s, x) for x in ("#rn_error_bx", "#error_bx", "#err_bx", "#ero_bx")) if e]
    if any(hata):
        raise Dur("RouteNote kapağı kabul etmedi: " + " ".join(hata))
    sayfa_kaydet(s, P.D, "kapak_dolu")
    once = s.url
    bas(gorunen(s, "#addart_savbtn") or s.locator("#addart_savbtn").first)
    kaydet_bekle(s, once)
    yuklen(s)
    sayfa_kaydet(s, P.D, "kapak_sonra")


def magaza(s, P):
    """every store on, every territory; YouTube Content ID off (its statement -- no samples, no Creative Commons or
    public-domain audio -- is not true for these pieces)"""
    git(s, f"/rn/addstore/form/{P.album}")
    cid = s.locator("#edit-did22")
    if cid.count() and cid.is_checked():
        cid.click(); s.wait_for_timeout(500)
    yaz("BILGI YouTube Content ID kapalı; bütün mağazalar ve ülkeler açık")
    sayfa_kaydet(s, P.D, "magaza_dolu")
    once = s.url
    bas(s.locator("#album_save").first)
    kaydet_bekle(s, once)
    yuklen(s)
    sayfa_kaydet(s, P.D, "magaza_sonra")


# The overview page, as verified live on 01.12 (YuE_Studio, sayfalar/ozet.html): one "Distribute" input, the terms box
# (#submit_chk), then "Release with Premium Distribution ... no further changes" (#agree_terms1) whose "Complete
# Release" (#rn_btn_ok1) submits the release.
GONDER_METIN = re.compile(r"^\s*(distribute( release| now)?|submit( release| for distribution)?|send (to|for) distribution)\s*$",
                          re.I)


def gonder_adaylari(s):
    out = []
    for el in s.locator("button, a, input[type=submit], input[type=button]").all():
        try:
            if not el.is_visible():
                continue
            t = el.get_attribute("value") if el.evaluate("e => e.tagName") == "INPUT" else el.inner_text()
        except Exception:
            continue
        if t and GONDER_METIN.match(t.strip()):
            out.append((el, t.strip()))
    return out


def gonder(s, P):
    """the final Distribute -> True when the release went out"""
    git(s, f"/rn/edit_album/{P.album}")
    sayfa_kaydet(s, P.D, "ozet")
    if "/release_details/" not in s.url:
        ozet_kontrol(s, P, git_=False)                                             # the last look before sending
    adaylar = gonder_adaylari(s)
    yaz("BILGI özet sayfasındaki gönderim düğmeleri: " + (", ".join(t for _, t in adaylar) or "yok"))
    if not adaylar and "/release_details/" in s.url:
        yaz(f"BILGI yayın zaten tamamlanmış: {s.url}")
        P.kaydet(gonderildi=time.strftime("%Y-%m-%dT%H:%M:%S"))
        return True
    if len(adaylar) != 1:
        raise Dur(f"Distribute düğmesi tek ve net bulunamadı ({len(adaylar)} aday). Taslak hazır; Distribute'a sen bas.")
    chk = s.locator("#submit_chk")
    if chk.count() and not chk.first.is_checked():
        chk.first.check()
        yaz("BILGI 'Agree to Terms and Conditions' işaretlendi")
    adaylar[0][0].click()
    tamam = s.locator("#rn_btn_ok1").first
    for _ in range(20):
        s.wait_for_timeout(500)
        for m in ("#dt_validation", "#mechanical_license_hub", "#sec_artirole", "#sec_artirole_single",
                  "#track_prmy_artrole", "#featwith_name", "#agree_terms2"):
            el = s.locator(m)
            if el.count() and el.first.is_visible():
                sayfa_kaydet(s, P.D, "gonder_engel")
                raise Dur("RouteNote Distribute'u durdurdu: " + " ".join(el.first.inner_text().split())[:300])
        if tamam.count() and tamam.is_visible():
            break
    else:
        sayfa_kaydet(s, P.D, "gonder_engel")
        raise Dur("Distribute'tan sonra beklenen onay penceresi açılmadı. Taslak hazır; RouteNote penceresinde kontrol et.")
    yaz("BILGI RouteNote onayı: " + " ".join(s.locator("#agree_terms1").first.inner_text().split())[:200])
    tamam.click(no_wait_after=True)
    for _ in range(45):
        s.wait_for_timeout(2000)
        if "/edit_album/" not in s.url:
            break
    try:
        s.wait_for_load_state("load", timeout=60000)
    except Exception:
        pass
    sayfa_kaydet(s, P.D, "gonder_sonra")
    git(s, f"/rn/edit_album/{P.album}")
    if gonder_adaylari(s) and "/edit_album/" in s.url:
        raise Dur("Complete Release'e basıldı ama yayın hâlâ tamamlanmamış görünüyor; RouteNote penceresinde kontrol et.")
    P.kaydet(gonderildi=time.strftime("%Y-%m-%dT%H:%M:%S"))
    return True


ADIMLAR = [("yeni", yeni), ("bilgi", bilgi), ("bilgi_tamamla", bilgi_tamamla), ("bilgi_kaydet", bilgi_kaydet),
           ("parcalar", parcalar), ("incele", incele), ("parcalar_kaydet", parcalar_kaydet), ("meta", meta),
           ("meta_kaydet", meta_kaydet), ("onay", onay), ("kapak", kapak), ("magaza", magaza)]
# a step that only fills a page is done again with the save after it (a fresh page forgets what was typed)
BIRLIKTE = {"bilgi": ("bilgi", "bilgi_tamamla", "bilgi_kaydet"), "meta": ("meta", "meta_kaydet")}


def yarim_gruplar(bitti):
    """the steps done, less any group done only in part (it is done again from its first step)"""
    bitti = list(bitti)
    for uyeler in BIRLIKTE.values():
        if any(u in bitti for u in uyeler) and not all(u in bitti for u in uyeler):
            bitti = [b for b in bitti if b not in uyeler]
    return bitti


def yayinla(klasor):
    from playwright.sync_api import sync_playwright
    P = Paket(klasor)
    if P.durum.get("gonderildi"):
        yaz(f"GONDERILDI {B}/rn/edit_album/{P.album}")
        return
    with sync_playwright() as p:
        br, s = baglan(p)
        s.bring_to_front()
        bitti = yarim_gruplar(P.durum.get("bitti", []))
        for n, (ad, fn) in enumerate(ADIMLAR, 1):
            if ad in bitti:
                continue
            yaz(f"ADIM {n} {len(ADIMLAR) + 1} {ad}")
            fn(s, P)
            bitti.append(ad)
            P.kaydet(bitti=bitti)
        if P.oto.get("gonder"):
            yaz(f"ADIM {len(ADIMLAR) + 1} {len(ADIMLAR) + 1} gonder")
            if gonder(s, P):
                yaz(f"GONDERILDI {B}/rn/edit_album/{P.album}")
                return
        git(s, f"/rn/edit_album/{P.album}")
        sayfa_kaydet(s, P.D, "ozet")
        yaz(f"TASLAK {B}/rn/edit_album/{P.album}")


def durum():
    """GIRIS VAR / GIRIS YOK / CHROME YOK (the window is not opened for this)"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
        except Exception:
            return "CHROME YOK"
        ctx = br.contexts[0]
        s = next((x for x in ctx.pages if "routenote.com" in x.url), None) or (ctx.pages[0] if ctx.pages else ctx.new_page())
        if "/login" in s.url:
            return "GIRIS YOK"
        if "routenote.com/rn/" in s.url:                                          # inside the member pages: stay
            return "GIRIS VAR"
        return "GIRIS VAR" if girisli(s) else "GIRIS YOK"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("komut", choices=["baslat", "durum", "yayinla"])
    ap.add_argument("paket", nargs="?")
    a = ap.parse_args(argv)
    try:
        if a.komut == "baslat":
            chrome_ac()
            yaz("BILGI Chrome açıldı: RouteNote'a giriş yap, pencereyi açık bırak")
        elif a.komut == "durum":
            yaz(durum())
        else:
            if not a.paket:
                raise Dur("paket klasörü gerekli")
            yayinla(Path(a.paket))
        return 0
    except Dur as d:
        yaz(f"DUR {d}")
        return 3
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        yaz(f"HATA {type(e).__name__}: {str(e)[:400]}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
