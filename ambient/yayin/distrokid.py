"""regotty-ambient -> DistroKid: an album package (distrokid_paket.py) typed into DistroKid's own upload form, then sent.

The same idea as routenote.py, for a form that works differently:
- DistroKid keeps no draft: the whole form (distrokid.com/new/) is filled in one go and sent. A run that stops starts
  the form again, so before every fill, and after every send, "My Music" is read: an album already there is never
  sent twice, and a send whose outcome is unclear is only looked up again, not repeated;
- a NORMAL Chrome window with its own profile (.gecici/distrokid_chrome) that you log into yourself (codes and any
  CAPTCHA are yours); nothing is faked or hidden; when DistroKid refuses or a page has changed, it stops and says why;
- NOTHING THAT COSTS MONEY: every "extras" box (Leave a Legacy, Store Maximizer, Social Media Pack, ...) is off, and
  checked to be off right before sending; a checkout / upgrade page stops the run;
- the statements at the foot of the form ("areyousure...") are yours, not this script's: a box is ticked only when you
  have read and approved exactly that text (the DistroKid tab); a new or reworded one stops the run and is shown to you;
- the artist must be one your plan has; an existing Spotify profile only when it is certain, a new one only when asked;
- an original instrumental release, declared as it is: not a cover, instrumental, the songwriter your legal name, AI "No"
  (rule-based composition on recorded instruments and synthesis: ambient_paket.ai_aciklama);
- after filling, the whole form is read back and compared with the package; one difference and it is not sent.

The field names come from two independent readings of the live form in October 2026 (github.com/atomantic/PortOS issue
10337 and github.com/Dmorok/distrokid-auto-filler); `oku` checks them on your own account without sending anything.

    python ambient/yayin/distrokid.py baslat                       Chrome on DistroKid (log in, leave it open)
    python ambient/yayin/distrokid.py durum                        GIRIS VAR / GIRIS YOK / CHROME YOK
    python ambient/yayin/distrokid.py oku --sanatci "AD" --cikis f.json   the form read on your account, nothing sent
    python ambient/yayin/distrokid.py yayinla <package>            the form filled, checked and sent
    python ambient/yayin/distrokid.py kontrol <package>            is this album in My Music? GONDERILDI / YOK
Output lines: ADIM i n ad | BILGI ... | BEYAN {json} | DUR ... (exit 3) | BELIRSIZ ... (exit 4) | TASLAK <url> |
GONDERILDI <url> | YOK (exit 0) | HATA ... (exit 1)
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from routenote import Dur, ad_soyad, chrome_yolu, dosya_ver, sayfa_kaydet, yaz, yuklen  # noqa: E402

KOK = Path(__file__).resolve().parents[2]
PORT = 9335                                                     # RouteNote's window is 9334, YuE_Studio's 9333
PROFIL = KOK / ".gecici" / "distrokid_chrome"
B = "https://distrokid.com"
YENI, MUZIGIM = f"{B}/new/", f"{B}/mymusic/"
DURUM_DOSYA = "distrokid_durum.json"
YUKLEME_SINIRI = 3 * 3600                                       # 10-15 FLACs (~700 MB) on a slow line


class Belirsiz(Exception):
    """"Done" was pressed and it is not known whether the release went out: looked up later, never sent again"""


# ------------------------------------------------------------------ the form's fields (all selectors live here)
ADET = "#howManySongsOnThisAlbum"
MAGAZA = "input.distroStore, input[name='store']"
ONCEKI = "input[name^='previouslyReleased_'][value='0']"
SANATCI = "#artistName, [name='bandname']"
OZEL_HARF = "#checkboxPreserveNonStandardCaps"
PROFILLER = {"Spotify": "spotifyArtistID", "Apple Music": "appleArtistID", "YouTube Music": "googleArtistID",
             "Instagram": "instagramProfileArtistID", "Facebook": "facebookProfileArtistID"}
ETIKET = "#recordLabelLabel"
DIL, TUR1, TUR2, ALT1, ALT2 = "#language", "#genrePrimary", "#genreSecondary", "#subGenrePrimary", "#subGenreSecondary"
KAPAK = "#artwork, input[type='file'][name='artwork']"
ALBUM_ADI = "#albumTitleInput, [name='albumtitle']"
EKSTRA = "input[name='extras'], input.extras, input[extra]"          # "shazam" stands among the stores and costs money a year
TUTAR = "#extrasAmount"
PROFIL_MAGAZA = {"Apple Music": ("applemusic", "itunes"), "YouTube Music": ("google",), "Instagram": (), "Facebook": ("facebook",)}
BEYAN = "input.areyousure[type='checkbox'], input[type='checkbox'][id^='areyousure']"
TARIH = "#release-date-dp"
GONDER = "#doneButton"
APPLE = "#requirementsComponentapplemusic"
TABLO = "[id^='js-track-table-']"


def iz(n):
    """track n's fields; the first group must be there, the second is answered when the form asks it"""
    t = f"#js-track-table-{n}"
    return {
        "ad": f".uploadFileTitle.track_{n}, {t} input[name^='title_']",
        "ses": f"#js-track-upload-{n}",
        "ozgun": f"#not_coversong_radio_button_{n}",
        "ad1": f"{t} [name='songwriter_real_name_first{n}'], [name='songwriter_real_name_first{n}']",
        "ad2": f"{t} [name='songwriter_real_name_last{n}'], [name='songwriter_real_name_last{n}']",
        "temiz": f"#js-not-explicit-radio-button-{n}",
        "enstrumantal": f"#js-instrumental-radio-button-{n}",
        "ai_hayir": f"{t} .distroAiGate[value='0'], {t} input[name^='ai_gate_'][value='0']",
    }, {
        "feat_yok": f"#js-no-feat-{n}",
        "surum_yok": f"#track-{n}-version-no",
        "radyo_yok": f"#js-not-cleaned-radio-button-{n}",
        "dolby_yok": f"[name='dolby_{n}'][value='0']",
    }


def rol_secici(n):
    return f"#js-track-table-{n} .songwriter_real_name_role"


def besteci_secici(n):
    return f".composer_{n}, #js-track-table-{n} input[name^='composer_']"


# what each choice should be, best first, by the option's own text (a plan or a redesign can rename them)
# (DistroKid shows its form in your language: the names on an English and on a Turkish account, December 2026)
DILLER = ("Instrumental", "No linguistic content", "Zxx", "English", "İngilizce")
TURLER1 = ("Ambient", "Electronic", "Elektronik", "New Age")
TURLER2 = ("New Age", "Electronic", "Elektronik", "Instrumental")
ALT_TURLER = ("Ambient", "Electronica / Downtempo", "Chill Out")
SOZ_ROLU = ("Music", "Müzik", "Composer", "Besteci", "Music and lyrics", "Müzik ve sözler")
ICRACI = ("Synthesizer", "Keyboard", "Piano")                   # Apple's roles: by value, English on every account
YAPIMCI = ("Producer", "Music Producer", "Co-Producer")
HAK_SORAN = ("snap", "roblox")                                  # stores that ask for a rights statement of their own: left off


# ------------------------------------------------------------------ browser
def chrome_ac():
    yol = chrome_yolu()
    if yol is None:
        raise Dur("Chrome bulunamadı (Program Files\\Google\\Chrome). Chrome'u kur ya da yolunu düzelt.")
    PROFIL.mkdir(parents=True, exist_ok=True)
    subprocess.Popen([str(yol), f"--remote-debugging-port={PORT}", f"--user-data-dir={PROFIL}", "--no-first-run",
                      "--no-default-browser-check", YENI])


def baglan(p, ac=True):
    """the DistroKid window (opened if it is not, when `ac`) -> its page"""
    for deneme in range(30):
        try:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
            break
        except Exception:
            if not ac:
                raise Dur("DistroKid Chrome penceresi açık değil. DistroKid sekmesinde 'DistroKid penceresini aç'a bas, "
                          "giriş yap, pencereyi açık bırak.")
            if deneme == 0:
                chrome_ac()
                yaz("BILGI DistroKid Chrome penceresi açıldı")
            time.sleep(1)
    else:
        raise Dur("DistroKid Chrome penceresine bağlanılamadı")
    ctx = br.contexts[0]
    return next((s for s in ctx.pages if "distrokid.com" in s.url), None) or (ctx.pages[0] if ctx.pages else ctx.new_page())


class Iletiler(list):
    """the page's own message boxes: an alert is closed and kept, a question is answered No; leaving a filled form is
    allowed (nothing is kept on DistroKid's side until it is sent)"""

    def __init__(self, s):
        super().__init__()
        s.on("dialog", self._al)

    def _al(self, d):
        try:
            if d.type == "beforeunload":
                d.accept()
                return
            self.append(" ".join(str(d.message).split()))
            d.accept() if d.type == "alert" else d.dismiss()
        except Exception:
            pass


def giris_iste():
    raise Dur("DistroKid'e giriş yapılmamış. Açılan Chrome penceresinde giriş yap (kod ve CAPTCHA senin), pencereyi açık "
              "bırak; bir sonraki çalışmada devam eder.")


def git(s, url, deneme=3, sure=60_000):
    """a page opened; DistroKid is slow at times, so it is asked for again before giving up"""
    for i in range(deneme):
        try:
            s.goto(url, wait_until="domcontentloaded", timeout=sure)
            return
        except Exception as e:
            yaz(f"BILGI DistroKid sayfası açılmadı ({i + 1}/{deneme}): {str(e).splitlines()[0][:120]}")
            if i + 1 < deneme:
                s.wait_for_timeout(5000)
    raise Dur(f"DistroKid'in sayfası {deneme} denemede de açılmadı ({url}); site yavaş ya da internet kopuk. Sonra yeniden dene.")


def form_ac(s):
    """a fresh upload form; stops when you are not logged in"""
    git(s, YENI)
    yuklen(s, 600)
    try:
        s.wait_for_selector(ADET, state="attached", timeout=15_000)
    except Exception:
        if re.search(r"sign-?in|log-?in|/vip", s.url, re.I) or s.locator("input[type='password']").count():
            giris_iste()
        engel(s)
        raise Dur(f"DistroKid'in yükleme formu açılmadı ({s.url}). Pencerede kendin bak: giriş düşmüş, plan bitmiş ya da "
                  "sayfa değişmiş olabilir.")


ENGEL_JS = """() => {
  const gor = e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    return r.width > 40 && r.height > 40 && c.visibility !== 'hidden' && c.display !== 'none' && Number(c.opacity) > 0.05; };
  const pencere = [...document.querySelectorAll('.swal2-popup, .sweet-alert.visible, .swal-modal, [role=dialog], .modal.show, .modal.in')]
    .filter(e => gor(e) && !e.closest('[class*=osano]')).map(e => e.innerText.replace(/\\s+/g, ' ').trim()).filter(Boolean);
  const captcha = [...document.querySelectorAll('iframe')].some(e => gor(e) && e.getBoundingClientRect().height > 250 &&
    /recaptcha.*bframe|hcaptcha.*challenge|challenges\\.cloudflare|arkose|funcaptcha/i.test(e.src || ''));
  return {pencere, captcha}; }"""


def pencereler(s):
    try:
        return s.evaluate(ENGEL_JS)
    except Exception:                                           # the page is on its way somewhere else
        return {"pencere": [], "captcha": False}


def engel(s, iletiler=()):
    """a message box or a CAPTCHA on the page stops the run: both are yours to answer"""
    e = pencereler(s)
    if e["captcha"]:
        raise Dur("DistroKid CAPTCHA istiyor: pencerede sen çöz, sonra 'Yeniden dene'.")
    if e["pencere"] or iletiler:
        raise Dur("DistroKid bir uyarı gösteriyor: " + " / ".join([*iletiler, *e["pencere"]])[:400])


def gorunen(s, secici):
    for el in s.locator(secici).all():
        try:
            if el.is_visible():
                return el
        except Exception:
            continue
    return None


def bul(s, secici, ad, zorunlu=True):
    """the visible element, or the only one there is (a styled radio button hides the real one)"""
    el = gorunen(s, secici)
    if el is None and s.locator(secici).count():
        el = s.locator(secici).first
    if el is None and zorunlu:
        raise Dur(f"DistroKid formunda '{ad}' alanı yok ({secici}); sayfa değişmiş olabilir. DistroKid sekmesinde 'Formu oku' ile bak.")
    return el


def tik(s, el, acik=True, ad=""):
    """a box / radio brought to `acik`; pressed only when it is not there yet, and checked afterwards"""
    if el.is_checked() == acik:
        return
    try:
        if not el.is_visible():
            raise ValueError
        el.click(timeout=4000)
    except Exception:
        el.evaluate("e => e.click()")
    s.wait_for_timeout(60)
    if el.is_checked() != acik:
        raise Dur(f"DistroKid formunda '{ad}' {'işaretlenemedi' if acik else 'kapatılamadı'}.")


def yazi(s, el, deger, ad):
    if el.input_value() != deger:
        el.fill(deger)
        el.press("Tab")                                          # DistroKid looks at a field when it is left
        s.wait_for_timeout(40)
    if el.input_value().strip() != deger.strip():
        raise Dur(f"DistroKid '{ad}' alanını değiştirdi: '{el.input_value()}', beklenen '{deger}'.")


def secenekler(el):
    return el.evaluate("e => [...e.options].filter(o => !o.disabled).map(o => [o.value, o.text.replace(/\\s+/g, ' ').trim()])")


def secim(tercih, liste):
    """the first preference among the options [(value, text)] -> (value, text) or None (whole text or value, any case)"""
    for t in tercih:
        for v, m in liste:
            if v != "" and t.casefold() in (m.casefold(), v.casefold()):
                return v, m
    return None


def listeden(s, el, tercih, ad, zorunlu=True):
    """an option picked by its text -> the text (None: not there, when not `zorunlu`)"""
    x = secim(tercih, secenekler(el))
    if x is None:
        if zorunlu:
            raise Dur(f"DistroKid'in '{ad}' listesinde {' / '.join(tercih)} yok. Listede: "
                      + ", ".join(m for v, m in secenekler(el) if v)[:300])
        return None
    if el.input_value() != x[0]:
        el.select_option(value=x[0])
        s.wait_for_timeout(120)
    return x[1]


# ------------------------------------------------------------------ the package
class Paket:
    """distrokid_paket.py's folder: distrokid.json, the FLACs, kapak.jpg; the state of the send in distrokid_durum.json"""

    def __init__(self, klasor):
        self.k = Path(klasor)
        self.f = json.loads((self.k / "distrokid.json").read_text(encoding="utf-8"))
        self.D = self.k / "sayfalar"
        self.durum_f = self.k / DURUM_DOSYA
        self.durum = json.loads(self.durum_f.read_text(encoding="utf-8")) if self.durum_f.is_file() else {}

    @property
    def y(self):
        return self.f["yayin"]

    @property
    def oto(self):
        return self.f.get("otomatik") or {}

    @property
    def parcalar(self):
        return self.f["parcalar"]

    def kaydet(self, **alan):
        self.durum.update(alan)
        self.durum_f.write_text(json.dumps(self.durum, ensure_ascii=False, indent=1), encoding="utf-8")


def paket_sorunlari(P):
    """what would make DistroKid refuse the package, before its form is opened -> list of problems"""
    out = []
    b = str(P.f.get("besteci") or "").strip()
    if len(b.split()) < 2 or b.upper().startswith("DOLDUR"):
        out.append("besteci (yasal ad ve soyad) yok")
    if not 1 <= len(P.parcalar) <= 35:
        out.append(f"parça sayısı {len(P.parcalar)}")
    adlar = [p["ad"].casefold() for p in P.parcalar]
    if len(set(adlar)) != len(adlar):
        out.append("aynı adda iki parça var")
    out += [f"{p['dosya']} yok" for p in P.parcalar if not (P.k / p["dosya"]).is_file()]
    if not (P.k / "kapak.jpg").is_file():
        out.append("kapak.jpg yok")
    return out


# ------------------------------------------------------------------ My Music
def _norm(m):
    return re.sub(r"\s+", " ", str(m or "")).strip().casefold()


def listede_mi(metin, ad):
    """is an album of exactly this name a line of the page's text"""
    return _norm(ad) in {_norm(x) for x in re.split(r"[\n\t]", metin or "")}


# the releases' own rows, also those folded away behind "show all releases"
YAYINLAR_JS = """() => [...document.querySelectorAll('a[href*="dashboard/album"]')].flatMap(a => [a, ...a.querySelectorAll('*')]
  .map(e => [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ')).filter(x => x.trim()))"""


def muzigimde(s, ad, deneme=1):
    """My Music in a tab of its own (an upload on the form's page is not disturbed): is the album there?"""
    t = s.context.new_page()
    try:
        for i in range(deneme):
            if i:
                t.wait_for_timeout(10_000)
            git(t, MUZIGIM)
            yuklen(t, 2500)
            if "/mymusic" not in t.url:
                if re.search(r"sign-?in|log-?in", t.url, re.I):
                    giris_iste()
                raise Dur(f"DistroKid'in My Music sayfası açılmadı ({t.url}); albüm daha önce gitmiş mi bakılamadı.")
            if listede_mi(t.locator("body").inner_text(), ad) or _norm(ad) in {_norm(x) for x in t.evaluate(YAYINLAR_JS)}:
                return True
        return False
    finally:
        t.close()


# ------------------------------------------------------------------ filling
def adet(s, n):
    """first of all: the number of songs builds the track sections"""
    el = bul(s, ADET, "Number of songs")
    deger = next((v for v, m in secenekler(el) if v == str(n) or re.match(rf"{n}\b", m)), None)
    if deger is None:
        raise Dur(f"DistroKid'in parça sayısı listesinde {n} yok.")
    el.select_option(value=deger)
    for _ in range(60):
        if s.locator(TABLO).count() == n:
            s.wait_for_timeout(400)
            return
        s.wait_for_timeout(250)
    raise Dur(f"{n} parça seçildi ama formda {s.locator(TABLO).count()} parça bölümü var.")


def ucretli(el):
    return bool(el.get_attribute("extra") or "extras" in (el.get_attribute("class") or "").split())


def magazalar(s, kapali=()):
    """every store DistroKid offers for this account, but those that want a rights statement of their own (HAK_SORAN);
    a paid extra that stands among them (Shazam, YouTube Content ID) is never ticked; `kapali`: the stores you left out"""
    hepsi = [el for el in s.locator(MAGAZA).all() if el.is_enabled() and not ucretli(el) and el.get_attribute("value") not in HAK_SORAN]
    for el in hepsi:
        if el.get_attribute("value") in kapali:
            tik(s, el, False, f"mağaza {el.get_attribute('value')}")
    hepsi = [el for el in hepsi if el.get_attribute("value") not in kapali]
    kutular = [el for el in hepsi if el.is_visible()] or hepsi
    if not kutular:
        raise Dur("DistroKid formunda mağaza kutuları bulunamadı; sayfa değişmiş olabilir.")
    for el in kutular:
        tik(s, el, True, f"mağaza {el.get_attribute('value') or ''}")
    return len(kutular)


def duz_harf(ad):
    """each word with one capital at most and starting with it ("ArTist", "faded nights" are not)"""
    return all(k == k.capitalize() or not k[:1].isalpha() for k in re.split(r"[\s&-]+", ad) if k)


def sanatci(s, ad):
    """the artist, as your plan has it: an option of the list, or the name typed where DistroKid lets it be"""
    el = bul(s, SANATCI, "Artist")
    if el.evaluate("e => e.tagName") == "SELECT":
        x = next(((v, m) for v, m in secenekler(el) if m == ad), None) or secim((ad,), secenekler(el))
        if not x:
            raise Dur(f"DistroKid hesabında '{ad}' adlı sanatçı yok. Listede: "
                      + ", ".join(m for v, m in secenekler(el) if v)[:300] + ". Sanatçıyı DistroKid'de sen ekle ya da sekmedeki adı düzelt.")
        el.select_option(value=x[0])
    elif el.is_editable():
        yazi(s, el, ad, "Artist")
    elif el.input_value().strip().casefold() != ad.casefold():
        raise Dur(f"DistroKid planındaki sanatçı '{el.input_value()}', sekmedeki '{ad}'. Plan başka ad kabul etmiyor.")
    s.wait_for_timeout(2500)                                     # the stores' artist pages are looked up by the name
    h = gorunen(s, OZEL_HARF)
    if h and not duz_harf(ad):
        tik(s, h, True, "preserve non-standard capitalization")


PROFIL_JS = """ad => [...document.querySelectorAll(`input[type=radio][name="${ad}"]`)].map((e, i) => {
  const gor = x => { const r = x.getBoundingClientRect(), c = getComputedStyle(x); return r.width > 0 && r.height > 0 && c.visibility !== 'hidden'; };
  const et = e.closest('label') || (e.id && document.querySelector(`label[for="${CSS.escape(e.id)}"]`)) || e.closest('tr, li, div');
  return {i, deger: e.value, secili: e.checked, gorunur: gor(e) || (!!et && gor(et)),
          metin: (et ? et.innerText : '').replace(/\\s+/g, ' ').trim().slice(0, 200)}; })"""


def profil_sec(adaylar, ad, yeni, kimlik="", kesin=False):
    """which of a store's artist-page choices -> (index, why) or (None, problem). `kesin`: Spotify, where an existing
    page must be certain; elsewhere, no page of that name means a new one"""
    g = [x for x in adaylar if x["gorunur"]]
    if not g:
        return None, ""                                          # not asked (DistroKid remembers the artist)
    yeniler = [x for x in g if x["deger"] == "new"]
    if kimlik:
        x = next((x for x in g if kimlik in x["deger"]), None)
        return (x["i"], "senin verdiğin profil") if x else (None, f"verdiğin profil ({kimlik}) seçenekler arasında yok")
    if yeni:
        return (yeniler[0]["i"], "yeni profil") if yeniler else (None, "'yeni profil' seçeneği yok")
    ayni = [x for x in g if x["deger"] not in ("", "new") and
            re.match(rf"{re.escape(ad.casefold())}(?!\w)", x["metin"].casefold())]
    if len(ayni) == 1:
        return ayni[0]["i"], f"var olan profil ({ayni[0]['metin'][:60]})"
    if len(ayni) > 1:
        return None, f"'{ad}' adında {len(ayni)} profil var; hangisi senin belirsiz"
    if kesin:
        return None, f"'{ad}' adında var olan bir profil görünmüyor"
    return (yeniler[0]["i"], "bu adda profil yok, yeni") if yeniler else (None, "ne var olan ne de yeni profil seçeneği var")


def profiller(s, ad, yeni, secilen=None):
    """`secilen`: your answer for a store, {"Apple Music": "new", the page's id, or "yok": not to this store}"""
    for magaza, alan in PROFILLER.items():
        if (secilen or {}).get(magaza) == "yok":
            yaz(f"BILGI {magaza}: bu albüm oraya gitmiyor (ayarın)")
            continue
        spotify = magaza == "Spotify"
        adaylar = s.evaluate(PROFIL_JS, alan)
        k = (secilen or {}).get(magaza) or ""
        i, neden = profil_sec(adaylar, ad, yeni or k == "new", "" if k == "new" else k, spotify)
        if i is None and neden:
            raise Dur(f"{magaza} sanatçı profili: {neden}. Yanlış sanatçıya gitmesin diye durdum. Hangisinin senin olduğunu "
                      "sekmedeki ayarlarda seç (ya da 'yeni profil').")
        if i is not None:
            tik(s, s.locator(f"input[type='radio'][name='{alan}']").nth(i), True, f"{magaza} profili")
            yaz(f"BILGI {magaza}: {neden}")


def bilgiler(s, y):
    """label (when the plan allows it), language, genres, the album's title -> the choices made"""
    out = {}
    el = gorunen(s, ETIKET)                                      # a plan without the choice keeps it in a hidden field
    if el and y.get("etiket") and el.is_editable():
        yazi(s, el, y["etiket"], "Record label")
        out["etiket"] = y["etiket"]
    elif not el or not el.is_editable():
        yaz("BILGI plak şirketi adı bu planda değiştirilemiyor; DistroKid'inki kalıyor")
    out["dil"] = listeden(s, bul(s, DIL, "Language"), DILLER, "Language")
    out["tur1"] = listeden(s, bul(s, TUR1, "Primary genre"), TURLER1, "Primary genre")
    el = bul(s, TUR2, "Secondary genre", zorunlu=False)
    if el:
        out["tur2"] = listeden(s, el, [t for t in TURLER2 if t != out["tur1"]], "Secondary genre", zorunlu=False)
    for k, sec in (("alt1", ALT1), ("alt2", ALT2)):
        el = gorunen(s, sec)
        if el and len(secenekler(el)) > 1:
            x = listeden(s, el, ALT_TURLER, "Sub-genre", zorunlu=False)
            if x:
                out[k] = x
    el = gorunen(s, TARIH)                                       # plans that choose the day; the others always mean "today"
    if el:
        gun = max(time.strftime("%Y-%m-%d"), el.get_attribute("min") or "")
        el.fill(gun)                                             # as soon as possible: the first day the form allows
        if el.input_value() != gun:
            raise Dur(f"DistroKid yayın tarihini ({gun}) kabul etmedi: '{el.input_value()}'.")
        out["tarih"] = gun
    if y.get("ad") is not None:
        yazi(s, bul(s, ALBUM_ADI, "Album title"), y["ad"], "Album title")
    return out


def kapak(s, yol):
    el = s.locator(KAPAK).first
    if not el.count():
        raise Dur("DistroKid formunda kapak alanı yok; sayfa değişmiş olabilir.")
    el.set_input_files(str(yol), timeout=120_000)
    s.wait_for_timeout(2500)


def parca_bilgi(s, n, ad, besteci):
    """track n: title, original, instrumental, not explicit, no AI, the songwriter's legal name (music)"""
    sart, istege = iz(n)
    yazi(s, bul(s, sart["ad"], f"{n}. parça adı"), ad, f"{n}. parça adı")
    for k in ("ozgun", "temiz", "enstrumantal", "ai_hayir"):
        tik(s, bul(s, sart[k], f"{n}. parça {k}"), True, f"{n}. parça {k}")
    for k, sec in istege.items():
        el = bul(s, sec, k, zorunlu=False)
        if el:
            tik(s, el, True, f"{n}. parça {k}")
    ilk, son = ad_soyad(besteci)
    yazi(s, bul(s, sart["ad1"], f"{n}. parça söz / beste adı"), ilk, "Songwriter first name")
    yazi(s, bul(s, sart["ad2"], f"{n}. parça söz / beste soyadı"), son, "Songwriter last name")
    el = gorunen(s, rol_secici(n))
    if el:
        listeden(s, el, SOZ_ROLU, "Songwriter role")
    el = gorunen(s, besteci_secici(n))
    if el and el.is_editable():
        yazi(s, el, besteci, "Composer")


# a value put in as the page's own widgets do it: the section is folded, its lists are hidden behind a search box
KOY_JS = """(e, v) => { const p = e.tagName === 'SELECT' ? HTMLSelectElement : HTMLInputElement;
  Object.getOwnPropertyDescriptor(p.prototype, 'value').set.call(e, v);
  for (const t of ['input', 'change', 'blur', 'focusout']) e.dispatchEvent(new Event(t, {bubbles: t !== 'blur'})); }"""


def apple(s, n, ad):
    """Apple Music's required credits: the artist as the performer and the producer of each of the n tracks"""
    if not gorunen(s, APPLE):
        return                                                   # not asked
    for i in range(1, n + 1):
        for tur, roller in (("performer", ICRACI), ("producer", YAPIMCI)):
            rol, kisi = s.locator(f"#track-{i}-{tur}-1-role"), s.locator(f"#track-{i}-{tur}-1-name")
            if not rol.count() or not kisi.count():
                raise Dur(f"Apple Music'in istediği {i}. parça {tur} alanı formda yok; sayfa değişmiş olabilir.")
            x = secim(roller, secenekler(rol.first))
            if x is None:
                raise Dur(f"Apple Music {tur} listesinde {' / '.join(roller)} yok.")
            rol.first.evaluate(KOY_JS, x[0])
            kisi.first.evaluate(KOY_JS, ad)
            if rol.first.input_value() != x[0] or kisi.first.input_value() != ad:
                raise Dur(f"Apple Music {i}. parça {tur} bilgisi yazılamadı.")
    s.wait_for_timeout(500)
    if s.locator(f"{APPLE} .status.not-complete").count():
        raise Dur("Apple Music'in istediği katkı bilgileri yazıldı ama DistroKid bölümü hâlâ eksik gösteriyor.")


def ekstra_kapat(s):
    """no paid extra, ever"""
    for el in s.locator(EKSTRA).all():
        if el.is_checked():
            tik(s, el, False, f"ücretli ek {el.get_attribute('value') or ''}")
            yaz(f"BILGI ücretli ek kapatıldı: {el.get_attribute('value')}")


BEYAN_JS = """sec => [...document.querySelectorAll(sec)].map(e => {
  const gor = x => { const r = x.getBoundingClientRect(), c = getComputedStyle(x); return r.width > 0 && r.height > 0 && c.visibility !== 'hidden'; };
  let et = (e.id && document.querySelector(`label[for="${CSS.escape(e.id)}"]`)) || e.closest('label');
  if (!et || !et.innerText.trim()) et = e.closest('tr, li, p, div');
  return {id: e.id, secili: e.checked, gorunur: gor(e) || (!!et && gor(et)), metin: (et ? et.innerText : '').replace(/\\s+/g, ' ').trim()}; })"""


def beyan_oku(s):
    """the statements the form asks for right now -> [{"id", "metin"}]"""
    return [{"id": b["id"], "metin": b["metin"]} for b in s.evaluate(BEYAN_JS, BEYAN) if b["gorunur"] and b["id"]]


def onaysiz(beyanlar, onayli):
    """the statements you have not approved, word for word"""
    return [b for b in beyanlar if not b["metin"] or _norm(onayli.get(b["id"])) != _norm(b["metin"])]


def beyanlar(s, onayli):
    b = beyan_oku(s)
    if not b:
        raise Dur("DistroKid formunun sonundaki beyan kutuları bulunamadı; sayfa değişmiş olabilir.")
    eksik = onaysiz(b, onayli)
    if eksik:
        for x in eksik:
            yaz("BEYAN " + json.dumps(x, ensure_ascii=False))
        raise Dur(f"DistroKid senin adına {len(eksik)} beyan istiyor ve bunları henüz onaylamadın. DistroKid sekmesinde oku ve "
                  "doğruysa onayla; sistem onaylamadığın hiçbir kutuyu işaretlemez.")
    for x in b:
        tik(s, s.locator(f"[id='{x['id']}']").first, True, x["metin"][:60])
    yaz(f"BILGI onayladığın {len(b)} beyan işaretlendi")


# ------------------------------------------------------------------ the form read back
OKU_JS = """p => {
  const d = (q, k = document) => k.querySelector(q);
  const deger = q => { const e = d(q); return !e ? null : e.tagName === 'SELECT' ? (e.selectedOptions[0] || {text: ''}).text.replace(/\\s+/g, ' ').trim() : e.value; };
  const sec = q => [...document.querySelectorAll(q)].some(e => e.checked);
  const dosya = q => { const e = d(q); return e && e.files && e.files[0] ? e.files[0].name : ''; };
  const t = d(p.tarih);
  return {tarih: t && t.offsetParent ? t.value : null, album: deger(p.album), sanatci: deger(p.sanatci), kapak: dosya(p.kapak),
    ekstra: [...document.querySelectorAll(p.ekstra)].filter(e => e.checked).map(e => e.value),
    tutar: [...document.querySelectorAll(p.tutar)].map(e => e.textContent.trim()).join(' '),
    parcalar: p.izler.map(x => ({ad: deger(x.ad), ses: dosya(x.ses), ad1: deger(x.ad1), ad2: deger(x.ad2),
      ozgun: sec(x.ozgun), temiz: sec(x.temiz), enstrumantal: sec(x.enstrumantal), ai_hayir: sec(x.ai_hayir)}))}; }"""


def form_oku(s, n):
    return s.evaluate(OKU_JS, {"album": ALBUM_ADI, "sanatci": SANATCI, "kapak": KAPAK, "tarih": TARIH, "ekstra": EKSTRA, "tutar": TUTAR,
                               "izler": [iz(i)[0] for i in range(1, n + 1)]})


def form_sorunlari(o, f):
    """the form as it stands against the package -> list of differences (empty: it may be sent)"""
    out, y = [], f["yayin"]
    ilk, son = ad_soyad(f["besteci"])
    if _norm(o["album"]) != _norm(y["ad"]):
        out.append(f"albüm adı '{o['album']}'")
    if _norm(o["sanatci"]) != _norm(y["sanatci"]):
        out.append(f"sanatçı '{o['sanatci']}'")
    if o.get("tarih") == "":
        out.append("yayın tarihi boş")
    if not o["kapak"]:
        out.append("kapak eklenmemiş")
    if o["ekstra"]:
        out.append("ücretli ek açık: " + ", ".join(o["ekstra"]))
    if re.search(r"[1-9]", o.get("tutar") or ""):
        out.append(f"formda ödenecek tutar görünüyor ({o['tutar']})")
    if len(o["parcalar"]) != len(f["parcalar"]):
        out.append(f"formda {len(o['parcalar'])} parça, pakette {len(f['parcalar'])}")
    for i, (a, b) in enumerate(zip(o["parcalar"], f["parcalar"]), 1):
        if a["ad"] != b["ad"]:
            out.append(f"{i}. parça adı '{a['ad']}', beklenen '{b['ad']}'")
        if a["ses"] != Path(b["dosya"]).name:
            out.append(f"{i}. parçanın sesi '{a['ses']}', beklenen '{b['dosya']}'")
        if (a["ad1"], a["ad2"]) != (ilk, son):
            out.append(f"{i}. parçanın bestecisi '{a['ad1']} {a['ad2']}'")
        out += [f"{i}. parça: {m} işaretli değil" for k, m in (("ozgun", "özgün (cover değil)"), ("temiz", "explicit değil"),
                                                              ("enstrumantal", "enstrümantal"), ("ai_hayir", "AI: hayır")) if not a[k]]
    return out


# ------------------------------------------------------------------ sending
ODEME = re.compile(r"/(checkout|payment|pay|upgrade|billing|cart|plans?|pricing)\b", re.I)
BITTI = re.compile(r"congrat|your (album|music|release|song|upload)s? (is|are|has|have|was|were) (now )?(been )?(uploaded|received|on (its|the) way|being)"
                   r"|upload(ed)? (is )?(complete|successful)|we('|’| ha)ve (got|received)|you('|’)re all set|all done"
                   r"|tebrikler|yükleme(n|niz)? (tamamlandı|bitti|başarılı)|(albümün|yayının|müziğin)(üz|ız|iz)? (yüklendi|alındı|yolda)", re.I)


YUZDE = re.compile(r"%\s?(\d{1,3})\b|\b(\d{1,3})\s?%")        # "34%", in Turkish "%34"
CUBUK_JS = """() => [...document.querySelectorAll('[role=progressbar][aria-valuenow]')].map(e => Math.round(Number(e.getAttribute('aria-valuenow'))) || 0)"""
BAK_ARALIK = 300


def yol_al(url):
    """the path inside distrokid.com, without a last slash: "/new" """
    return url.split("distrokid.com", 1)[-1].split("?")[0].split("#")[0].rstrip("/") or "/"


def yuzdeler(metin):
    return [a or b for a, b in YUZDE.findall(metin)]


def bitti_sozleri(metin):
    return {m.group(0).casefold() for m in BITTI.finditer(metin)}


def gorunuyor(s, ad, deneme=1):
    """My Music after Done: a look that fails says nothing, it is not "the album is not there" and never ends the run"""
    try:
        return muzigimde(s, ad, deneme)
    except Exception as e:  # noqa: BLE001
        yaz(f"BILGI My Music'e bakılamadı: {str(e).splitlines()[0][:150]}")
        return False


def gonder(s, P, iletiler):
    """Done, then the uploads watched to the end -> True when the album is in My Music"""
    el = gorunen(s, GONDER)
    if el is None:
        el = s.locator(GONDER).first if s.locator(GONDER).count() else None
        if el is None:
            raise Dur("DistroKid formunda gönderme düğmesi (Done) yok; sayfa değişmiş olabilir. Hiçbir şey gönderilmedi.")
    iletiler.clear()
    try:                                                         # what the page says before: "keep 100%" is no progress
        once = s.locator("body").inner_text(timeout=10_000)
    except Exception:
        once = ""
    once_yuzde, once_bitti, basta = yuzdeler(once), bitti_sozleri(once), yol_al(s.url)
    P.kaydet(gonderim="basladi", basildi=time.strftime("%Y-%m-%dT%H:%M:%S"))
    try:
        el.click(no_wait_after=True, timeout=8000)
    except Exception as e:
        P.kaydet(gonderim=None)
        raise Dur(f"DistroKid'in Done düğmesine basılamadı ({str(e).splitlines()[0][:150]}). Hiçbir şey gönderilmedi.")
    yaz("BILGI Done'a basıldı; DistroKid parçaları yüklüyor (pencereyi kapatma)")
    t0, son, yuzde, ilerledi = time.time(), 0.0, once_yuzde, False
    hareket = time.time()                                        # when something last changed on the page
    while time.time() - t0 < YUKLEME_SINIRI:
        s.wait_for_timeout(1500)
        yol = yol_al(s.url)
        if ODEME.search(yol):
            sayfa_kaydet(s, P.D, "dk_odeme")
            P.kaydet(gonderim=None)
            raise Dur(f"DistroKid bir ödeme / plan yükseltme sayfası açtı ({s.url}). Hiçbir şey ödenmedi; pencerede kendin bak.")
        try:
            metin = s.locator("body").inner_text(timeout=3000)
        except Exception:                                        # between two pages
            continue
        m = yuzdeler(metin) if yol.startswith("/new") else []
        try:                                                     # DistroKid's own bars, which carry no text
            m += [str(x) for x in s.evaluate(CUBUK_JS)] if yol.startswith("/new") else []
        except Exception:
            pass
        if m != yuzde and m != once_yuzde:
            yuzde, ilerledi, hareket = m, True, time.time()
            if time.time() - son > 30:
                son = time.time()
                yaz("BILGI yükleme: " + " ".join(f"%{x}" for x in m[:15]))
        suren = m != once_yuzde and any(int(x) < 100 for x in m)
        if yol != basta or bitti_sozleri(metin) - once_bitti and not suren:
            break
        if time.time() - hareket > BAK_ARALIK:                   # a page that ends without a word: look in My Music
            hareket = time.time()
            if gorunuyor(s, P.y["ad"]):
                break
        e = pencereler(s)
        if e["captcha"] and time.time() - son > 60:
            son = time.time()
            yaz("BILGI DistroKid CAPTCHA istiyor: pencerede sen çöz, bekliyorum")
        if (e["pencere"] or iletiler) and not ilerledi and time.time() - t0 > 4:
            sayfa_kaydet(s, P.D, "dk_uyari")
            if not muzigimde(s, P.y["ad"]):
                P.kaydet(gonderim=None)
                raise Dur("DistroKid formu kabul etmedi: " + " / ".join([*iletiler, *e["pencere"]])[:400])
            break
    sayfa_kaydet(s, P.D, "dk_gonder_sonra")
    if gorunuyor(s, P.y["ad"], deneme=6):
        P.kaydet(gonderim="bitti", gonderildi=time.strftime("%Y-%m-%dT%H:%M:%S"))
        return True
    raise Belirsiz("Done'a basıldı ama albüm My Music'te görünmüyor. Yeniden göndermiyorum (iki kez çıkmasın); sonraki "
                   "çalışmalarda yalnızca tekrar bakarım. Gitmediğinden eminsen sekmede 'Gitmemiş, yeniden gönder'e bas.")


def doldur(s, P):
    """the whole form -> the number of steps; every step prints its line"""
    y, n = P.y, len(P.parcalar)
    kapali = [v for m, k in (P.oto.get("profiller") or {}).items() if k == "yok" for v in PROFIL_MAGAZA.get(m, ())]
    adimlar = [
        ("parça sayısı", lambda: adet(s, n)),
        ("mağazalar", lambda: yaz(f"BILGI {magazalar(s, kapali)} mağaza açık")),
        ("sanatçı", lambda: (tik(s, bul(s, ONCEKI, "Previously released"), True, "daha önce yayınlanmadı"), sanatci(s, y["sanatci"]),
                             engel(s), profiller(s, y["sanatci"], bool(P.oto.get("yeni_profil")),
                                                  {"Spotify": P.oto.get("spotify_id") or "", **(P.oto.get("profiller") or {})}))),
        ("bilgiler", lambda: yaz("BILGI " + ", ".join(f"{k}: {v}" for k, v in bilgiler(s, y).items() if v))),
        ("kapak", lambda: kapak(s, P.k / "kapak.jpg")),
        ("parçalar", lambda: [parca_bilgi(s, i, p["ad"], P.f["besteci"]) for i, p in enumerate(P.parcalar, 1)]),
        ("sesler", lambda: [(dosya_ver(s, iz(i)[0]["ses"], P.k / p["dosya"]), s.wait_for_timeout(300)) for i, p in enumerate(P.parcalar, 1)]),
        ("Apple Music bilgileri", lambda: apple(s, n, y["sanatci"])),
        ("beyanlar", lambda: (ekstra_kapat(s), beyanlar(s, P.oto.get("beyanlar") or {}))),
    ]
    for i, (ad, fn) in enumerate(adimlar, 1):
        yaz(f"ADIM {i} {len(adimlar) + 2} {ad}")
        fn()
        engel(s)
    return len(adimlar)


def yayinla(s, P):
    """-> the output line's kind: "GONDERILDI" or "TASLAK" (filled, Done left to you)"""
    sorun = paket_sorunlari(P)
    if sorun:
        raise Dur("Paket hazır değil: " + "; ".join(sorun[:5]))
    iletiler = Iletiler(s)
    if P.durum.get("gonderildi"):
        return "GONDERILDI"
    if muzigimde(s, P.y["ad"]):                                  # a tab of its own: an upload still running goes on
        if P.durum.get("gonderim") or P.durum.get("dolduruldu"):  # a send of ours that went through after all
            P.kaydet(gonderim="bitti", gonderildi=time.strftime("%Y-%m-%dT%H:%M:%S"))
            return "GONDERILDI"
        raise Dur(f"DistroKid hesabında '{P.y['ad']}' adlı bir yayın zaten var; ikinci kez göndermiyorum.")
    if P.durum.get("gonderim"):
        raise Belirsiz("Bu albüm için Done'a daha önce basılmıştı ve My Music'te hâlâ görünmüyor. Yeniden göndermiyorum; "
                       "gitmediğinden eminsen sekmede 'Gitmemiş, yeniden gönder'e bas.")
    form_ac(s)
    n = doldur(s, P) + 2
    yaz(f"ADIM {n - 1} {n} kontrol")
    sayfa_kaydet(s, P.D, "dk_dolu")
    sorun = form_sorunlari(form_oku(s, len(P.parcalar)), P.f)
    if sorun:
        raise Dur("Form paketle eşleşmiyor: " + "; ".join(sorun[:6]) + ". Göndermedim.")
    yaz(f"BILGI form geri okundu: {len(P.parcalar)} parça, adlar, sesler, besteci ve beyanlar pakettekiyle aynı; ücretli ek yok")
    if not P.oto.get("gonder"):
        P.kaydet(dolduruldu=time.strftime("%Y-%m-%dT%H:%M:%S"))
        return "TASLAK"
    yaz(f"ADIM {n} {n} gonder")
    gonder(s, P, iletiler)
    return "GONDERILDI"


# ------------------------------------------------------------------ the form read on your account, nothing sent
def oku(s, ad, n=12, yeni=False):
    """the form as your account sees it: which fields are missing, what the plan allows, the artists, the statements.
    Only the page in front of you is touched (a song count, the artist's name); it is left without sending"""
    Iletiler(s)
    form_ac(s)
    r = {"tarih": time.strftime("%Y-%m-%dT%H:%M:%S"), "eksik": [], "notlar": [], "beyanlar": [], "sanatcilar": []}
    adet(s, n)

    def dene(etiket, fn):
        try:
            return fn()
        except Dur as d:
            r["eksik"].append(f"{etiket}: {d}")
        except Exception as e:  # noqa: BLE001
            r["eksik"].append(f"{etiket}: {type(e).__name__} {str(e).splitlines()[0][:150]}")
        return None

    r["magaza"] = dene("Mağazalar", lambda: magazalar(s))
    dene("Daha önce yayınlandı mı", lambda: bul(s, ONCEKI, "Previously released"))
    el = dene("Sanatçı", lambda: bul(s, SANATCI, "Artist"))
    if el is not None:
        liste = el.evaluate("e => e.tagName") == "SELECT"
        r["sanatcilar"] = [m for v, m in secenekler(el) if v] if liste else [el.input_value()] if el.input_value() else []
        if ad:
            dene("Sanatçı adı", lambda: sanatci(s, ad))
            r["profiller"] = {}
            for magaza, alan in PROFILLER.items():
                adaylar = s.evaluate(PROFIL_JS, alan)
                i, neden = profil_sec(adaylar, ad, yeni, kesin=magaza == "Spotify")
                if neden:
                    r["notlar"].append(f"{magaza}: {neden}")
                if i is None and neden:                          # yours to choose, in the DistroKid tab
                    r["profiller"][magaza] = [{"deger": x["deger"], "metin": x["metin"]} for x in adaylar
                                              if x["gorunur"] and x["deger"] not in ("", "notListed")]
    b = dene("Albüm bilgileri", lambda: bilgiler(s, {"ad": "Form Check"}))
    if b:
        r["bilgi"] = b
    el = gorunen(s, ETIKET)
    r["etiket_serbest"] = bool(el and el.is_editable())
    dene("Apple Music bilgileri", lambda: apple(s, n, ad or "Form Check"))
    if not s.locator(KAPAK).count():
        r["eksik"].append("Kapak alanı")
    for i in range(1, n + 1):
        yok = [k for k, sec in iz(i)[0].items() if not s.locator(sec).count()]
        if yok:
            r["eksik"].append(f"{i}. parça: " + ", ".join(yok))
            break
    r["ekstra"] = sorted({e.get_attribute("value") or "?" for e in s.locator(EKSTRA).all()})
    if not r["ekstra"]:
        r["notlar"].append("ücretli ek kutusu görünmedi")
    r["beyanlar"] = beyan_oku(s)
    if not r["beyanlar"]:
        r["eksik"].append("Beyan kutuları")
    if not s.locator(GONDER).count():
        r["eksik"].append("Done düğmesi")
    uyari = pencereler(s)["pencere"]
    if uyari:
        r["notlar"].append("DistroKid uyarısı: " + " / ".join(uyari)[:300])
    r["tamam"] = not r["eksik"]
    return r


def durum():
    """GIRIS VAR / GIRIS YOK / CHROME YOK; asked from the open page, which is not moved (you may be typing a code)"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
        except Exception:
            return "CHROME YOK"
        for s in br.contexts[0].pages:
            if "distrokid.com" not in s.url:
                continue
            try:
                if s.locator(ADET).count() or s.evaluate(
                        "() => fetch('/new/', {credentials: 'include'}).then(r => r.text()).then(t => t.includes('howManySongsOnThisAlbum'))"):
                    return "GIRIS VAR"
            except Exception:
                continue
        return "GIRIS YOK"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("komut", choices=["baslat", "durum", "oku", "yayinla", "kontrol"])
    ap.add_argument("paket", nargs="?")
    ap.add_argument("--sanatci", default="")
    ap.add_argument("--yeni", action="store_true", help="oku: the artist has no page in the stores yet")
    ap.add_argument("--adet", type=int, default=12)
    ap.add_argument("--cikis", help="oku: the result (json)")
    a = ap.parse_args(argv)
    try:
        if a.komut == "baslat":
            chrome_ac()
            yaz("BILGI Chrome açıldı: DistroKid'e giriş yap, pencereyi açık bırak")
            return 0
        if a.komut == "durum":
            yaz(durum())
            return 0
        from playwright.sync_api import sync_playwright
        if a.komut != "oku" and not a.paket:
            raise Dur("paket klasörü gerekli")
        with sync_playwright() as p:
            s = baglan(p)
            s.bring_to_front()
            if a.komut == "oku":
                r = oku(s, a.sanatci, a.adet, a.yeni)
                if a.cikis:
                    Path(a.cikis).parent.mkdir(parents=True, exist_ok=True)
                    sayfa_kaydet(s, Path(a.cikis).parent, Path(a.cikis).stem)
                    Path(a.cikis).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
                s.goto(MUZIGIM, wait_until="domcontentloaded")    # the half-typed form is left behind
                yaz("FORM TAMAM" if r["tamam"] else "FORM EKSIK " + " | ".join(r["eksik"])[:500])
                return 0
            P = Paket(a.paket)
            if a.komut == "kontrol":
                if P.durum.get("gonderildi") or muzigimde(s, P.y["ad"]):
                    if not P.durum.get("gonderildi"):
                        P.kaydet(gonderim="bitti", gonderildi=time.strftime("%Y-%m-%dT%H:%M:%S"))
                    yaz(f"GONDERILDI {MUZIGIM}")
                else:
                    yaz("YOK")
                return 0
            yaz(f"{yayinla(s, P)} {YENI if not P.durum.get('gonderildi') else MUZIGIM}")
            return 0
    except Belirsiz as d:
        yaz(f"BELIRSIZ {d}")
        return 4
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
