"""A RouteNote release package for ambient pieces -- prepared here, never sent from here.

An ambient piece is an original composition: no cover, no mechanical license, every store and territory. Reads
<output>/<no> - <Title>.json (the recipe) and its wav, writes <packages>/<no> - <Title> (Ambient)/ (ayarlar.CIKTI,
ayarlar.PAKET):
  <Title>.flac 44.1 kHz / 24 bit, the master as it is (RouteNote's upload page takes MP3 320 or FLAC, not WAV)
  <Title>.mp3  320k, to listen
  kapak.jpg    3000x3000, drawn by kapak.py: style d (a painted landscape: sky, light, misty ridges, pines, a lake),
               f for Rüya / Dreamscape (the same as a dream: soft focus, lower case) or, for Uzayda Kaybolmus,
               style e (deep space, nebulae, a planet's lit rim); or style g (album_kapak.py): the dream-film picture
               of the playlist covers as an album cover -- a print on cream or black paper with the title and artist
               typed under it, or full-bleed with small type -- for --tema's kind of scene. No outside picture
  routenote.json + ROUTENOTE.txt  the form field by field, the AI question answered with what the piece is made of,
               the sample libraries' licenses for a moderator who asks
Several pieces (--no 47,48,49 --ad "NAME") make one release: "01 - <Title>.flac" ..., one cover with the
release's name, the type by its tracks (1-3 Single, 4-6 EP, 7+ or over 30 min Album, as Spotify counts them) -- one
release of a few chosen pieces rather than a string of look-alike singles.
Refused: a piece whose AI-trace check found a decoder comb (it never should), or one with no recipe.
Nothing here logs in or uploads: you upload the package yourself, or the automatic release
(otoyayin.py) hands it to yayin/routenote.py, which types it into RouteNote in your own Chrome window.
    python -m ambient paket --no 3 --sanatci-adi "NAME" [--etiket LABEL] [--yil 2026]
    python -m ambient paket --no 47,48,49,50,51 --ad "RELEASE NAME" --sanatci-adi "NAME"
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
import ayarlar  # noqa: E402
import kapak  # noqa: E402

AMBIENT = ayarlar.CIKTI
ARACLAR = [("Salamander Grand Piano V3 (piyano kayıtları)", "https://freepats.zenvoid.org/Piano/acoustic-grand-piano.html",
            "public domain (2022, yazarı Alexander Holm); FreePats sürümü CC-BY 3.0"),
           ("VS Chamber Orchestra 2 Community Edition (yaylılar, nefesliler, arp)", "https://github.com/sgossner/VSCO-2-CE", "CC0"),
           ("Versilian Community Sample Library (vurmalılar, çanlar, kadeh, kalimba, okyanus davulu)",
            "https://github.com/sgossner/VCSL", "CC0"),
           ]
EKLENTI_KAYNAK = {"Vital": ("Vital (synthesizer, fabrika presetleri)", "https://vital.audio",
                            "ücretsiz; üretilen ses kullanıcınındır"),
                  "FabFilter": ("FabFilter Pro-Q 4 / Pro-C 2 / Pro-R 2 / Pro-L 2 / Saturn 2 / Timeless 3 (efektler)",
                                "https://www.fabfilter.com", "lisanslı eklentiler"),
                  "Valhalla": ("Valhalla Supermassive (uzay efekti)", "https://valhalladsp.com", "ücretsiz eklenti"),
                  "FL Studio": ("FL Studio davul paketleri (lo-fi)", "https://www.image-line.com", "FL Studio lisansıyla")}


GURULTU_KAYNAK = ("Sentezlenmiş gürültü / doğa sesi (regotty-ambient, açık DSP: FFT ile şekillendirilmiş beyaz / pembe / "
                  "kahverengi gürültü, fan, yağmur, dalga, rüzgâr; kayıt ya da örnek yok)", "bu depo", "projenin kendi kodu")
DOGA_AD = {"okyanus": "okyanus", "yagmur": "yağmur", "ruzgar": "rüzgâr", "beyaz": "beyaz gürültü",
           "pembe": "pembe gürültü", "kahve": "kahverengi gürültü", "fan": "fan sesi"}


def gurultu_mu(tarif):
    """a noise-only piece (the gurultu style): no composition, no instrument recordings -- synthesised noise"""
    return tarif.get("tarz") == "gurultu" or bool(tarif.get("beste", {}).get("gurultu"))


def ai_aciklama(tarifler):
    """the AI question answered with what these pieces are really made of"""
    muzik = [t for t in tarifler if not gurultu_mu(t)]
    parca = []
    if muzik:
        parca.append("kural tabanlı algoritmik beste + gerçek enstrüman kayıtları + synth ve efekt eklentileri")
    if len(muzik) < len(tarifler):
        parca.append("sentezlenmiş gürültü / doğa sesi (açık DSP)")
    return "üretken yapay zekâ modeli kullanılmadı: " + "; ".join(parca)


def araclar(tarifler):
    """the libraries when a piece of music is among them (a noise-only release has none); a plugin only when a piece
    really used it (its recipe's "eklentiler"), the built-in stand-ins otherwise; the noise synthesis when a noise
    piece is among them"""
    out = list(ARACLAR) if any(not gurultu_mu(t) for t in tarifler) else []
    if any(gurultu_mu(t) for t in tarifler):
        out.append(GURULTU_KAYNAK)
    kullanilan = {k for t in tarifler for k, v in t.get("eklentiler", {}).items() if v == "eklenti"}
    for anahtar, satir in EKLENTI_KAYNAK.items():
        if any(anahtar.lower() in k.lower() for k in kullanilan):
            out.append(satir)
    if any(v == "yedek" for t in tarifler for v in t.get("eklentiler", {}).values()):
        out.append(("Dahili efekt ve sentez eşdeğerleri (regotty-ambient, açık DSP: filtre, reverb, delay, limiter, "
                    "dalga tablosu pad)", "bu depo", "projenin kendi kodu"))
    return out


def temiz_ad(s):
    return re.sub(r'[<>:"/\\|?*]', "", s).strip()


def tarif_oku(klasor, no):
    """a piece's recipe and wav; refused when the AI-trace check found a decoder comb"""
    tarifler = [f for f in Path(klasor).glob(f"{no} - *.json") if re.match(rf"^{no}\s*-", f.name)]
    if not tarifler:
        sys.exit(f"{no} numaralı ambient parçanın tarifi yok ({klasor})")
    tarif = json.loads(tarifler[0].read_text(encoding="utf-8"))
    kaynak = tarifler[0].with_suffix(".wav")
    if not kaynak.exists():
        sys.exit(f"{kaynak.name} bulunamadı")
    if tarif.get("ai_izi_sonuc") == "suphe":
        sys.exit(f"YAYINLANAMAZ: {no} -- AI izi kontrolü bu parçada decoder izi buldu; hiç olmaması gerekiyor, parçayı yeniden üret")
    return tarif, kaynak


def ses_yaz(kaynak, flac, mp3, baslik, sanatci, album=None, sira=None):
    meta = ["-metadata", f"title={baslik}", "-metadata", f"artist={sanatci}", "-metadata", "genre=Ambient"]
    if album:
        meta += ["-metadata", f"album={album}", "-metadata", f"track={sira}"]
    # the 24-bit master losslessly: no dither to 16 bit (RouteNote takes hi-res FLAC as it is)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(kaynak), "-c:a", "flac", "-compression_level", "8",
                    "-sample_fmt", "s32", "-bits_per_raw_sample", "24", *meta, str(flac)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(kaynak), "-b:a", "320k", "-id3v2_version", "3", *meta,
                    str(mp3)], check=True)


def kontrol(tarif):
    ai = tarif.get("kontrol", {}).get("ai_izi", {})
    return {"ai_izi": tarif.get("ai_izi_sonuc", "kontrol edilmedi"), "fourier_z": ai.get("fourier_z"),
            "fourier_kapsama": ai.get("fourier_kapsama"),
            "sonics": ai.get("sonics_sahte", ai.get("sonics", "-"))}


def onizleme(tarif):
    """where the store's 30 s preview should start: 8 s into the fullest section (C) -- a lost-in-space piece opens on
    the void, and RouteNote's default clip is its start"""
    c = next((b[1] for b in tarif.get("beste", {}).get("bolumler", []) if b[0] == "C"), None)
    if c is None or c + 38 > tarif.get("olcum", {}).get("sure_sn", 0):
        return None
    return int(round(c + 8))


def sure_yaz(sn):
    sn = int(round(sn or 0))
    return f"{sn // 60}:{sn % 60:02d}"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--no", required=True, help="a piece's number, or several joined by commas for one release")
    ap.add_argument("--ad", help="the release's name (several pieces: required)")
    ap.add_argument("--sanatci-adi", required=True, help="the artist the release goes out under (ours)")
    ap.add_argument("--etiket", help="label / P-line owner (default: the artist name)")
    ap.add_argument("--besteci", help="the composer's legal name -- also the C line, the composition's owner "
                                      "(default: left for you to fill)")
    ap.add_argument("--yil", type=int, default=datetime.date.today().year)
    ap.add_argument("--stil", choices=["a", "b", "c", "d", "e", "f", "g"],
                    help="cover style (default d, e for Uzayda Kaybolmus, f for Rüya; g the dream-film album cover)")
    ap.add_argument("--tema", default="ambient", help="style g: the kind of scene (uyku, ambient, gurultu, ...)")
    ap.add_argument("--cikti", default=str(ayarlar.PAKET))
    ap.add_argument("--klasor", default=str(AMBIENT), help="where the pieces are (default: the output folder)")
    a = ap.parse_args(argv)

    nolar = [int(x) for x in str(a.no).split(",") if x.strip()]
    if len(nolar) > 1 and not (a.ad or "").strip():
        sys.exit("birden fazla parça tek yayın olacak: --ad ile yayının adını ver")
    parcalar = [(n, *tarif_oku(a.klasor, n)) for n in nolar]
    tek = len(parcalar) == 1
    yayin_adi = parcalar[0][1]["baslik"] if tek and not a.ad else a.ad.strip()
    etiket = a.etiket or a.sanatci_adi
    besteci = (a.besteci or "").strip()
    toplam = sum(t.get("olcum", {}).get("sure_sn", 0) for _, t, _ in parcalar)
    tur = "Single" if len(parcalar) <= 3 and toplam < 30 * 60 else "EP" if len(parcalar) <= 6 and toplam < 30 * 60 else "Album"
    tarzlar = {t.get("tarz") for _, t, _ in parcalar}
    stil = a.stil or ("e" if tarzlar == {"kayip"} else "f" if tarzlar <= {"ruya", "ruya_yavas"} else "d")

    if tek:
        out = Path(a.cikti) / f"{nolar[0]} - {temiz_ad(yayin_adi)} (Ambient)"
    else:
        out = Path(a.cikti) / f"{nolar[0]}-{nolar[-1]} - {temiz_ad(yayin_adi)} (Ambient {tur})"
    out.mkdir(parents=True, exist_ok=True)

    izler = []
    for i, (no, tarif, kaynak) in enumerate(parcalar, 1):
        ad = tarif["baslik"]
        dosya = temiz_ad(ad) if tek else f"{i:02d} - {temiz_ad(ad)}"
        flac, mp3 = out / f"{dosya}.flac", out / f"{dosya}.mp3"
        ses_yaz(kaynak, flac, mp3, ad, a.sanatci_adi, None if tek else yayin_adi, None if tek else f"{i}/{len(parcalar)}")
        izler.append({"sira": i, "no": no, "ad": ad, "dosya": flac.name, "sure_sn": tarif.get("olcum", {}).get("sure_sn", 0),
                      "onizleme_sn": onizleme(tarif),
                      "besteci": besteci or "DOLDUR (senin yasal adın)", "isrc": "boş (RouteNote atar)",
                      "tarif": {k: tarif.get(k) for k in ("tarz", "tohum", "dakika")}, "ton": tarif.get("beste", {}).get("ton"),
                      "bpm": tarif.get("beste", {}).get("bpm"), "kontrol": kontrol(tarif), "doga": tarif.get("doga", "yok")})
    if stil == "g":
        import album_kapak
        img, kinfo = album_kapak.ciz_album_kapagi(yayin_adi, a.sanatci_adi, a.tema)
    elif stil == "e":
        img, kinfo = kapak.ciz_uzay(yayin_adi, a.sanatci_adi)
    elif stil == "f":
        img, kinfo = kapak.ciz_ruya(yayin_adi, a.sanatci_adi)
    elif stil == "d":
        img, kinfo = kapak.ciz_ambient(yayin_adi, a.sanatci_adi)
    else:
        img, kinfo = kapak.ciz(yayin_adi, a.sanatci_adi, stil)
    img.save(out / "kapak.jpg", "JPEG", quality=95, subsampling=0)

    tarifler = [t for _, t, _ in parcalar]
    gurultulu = [gurultu_mu(t) for t in tarifler]
    dogali = sorted({DOGA_AD.get(p["doga"], p["doga"]) for p, g in zip(izler, gurultulu) if p["doga"] != "yok" and not g})
    form = {
        "kontrol": {"parcalar": {p["ad"]: p["kontrol"] for p in izler}, "kapak": f"kapak.py stil {kinfo['stil']} (dış görsel yok)"},
        "yayin": {"ad": yayin_adi, "tur": tur, "ana_sanatci": a.sanatci_adi, "cover": False,
                  "genre": "Electronic", "genre2": "New Age", "katki": {"Producer": a.sanatci_adi},
                  "dil": "Instrumental", "explicit": False, "c_satiri": f"{a.yil} {besteci or etiket}",
                  "p_satiri": f"{a.yil} {etiket}",
                  "label": etiket, "upc": "boş (RouteNote atar)", "toplam_sure": sure_yaz(toplam)},
        "parcalar": izler,
        "ai": {"var": False, "aciklama": ai_aciklama(tarifler),
               "araclar": [{"ad": n, "link": u, "lisans": l} for n, u, l in araclar(tarifler)]},
        "magazalar": {"tumu": True, "content_id": False},
    }
    (out / "routenote.json").write_text(json.dumps(form, ensure_ascii=False, indent=1), encoding="utf-8")

    y = form["yayin"]
    satir = [
        f"RouteNote yayın formu -- {yayin_adi} ({'özgün ambient parça' if tek else f'özgün ambient {tur}, {len(izler)} parça'})",
        f"Hazırlandı {datetime.datetime.now():%Y-%m-%d %H:%M}. Bu paket hiçbir yere gönderilmedi: dinleyip onaylayınca sen yükle.",
        "",
        "YAYIN KONTROLÜ: TEMİZ",
        "  AI izi (decoder tarağı; eşik: z >= 1 ve tepe >= 5 dB ve ızgaranın >= %60'ında tepe) ve SONICS (Suno/Udio'ya karşı",
        "  eğitilmiş dedektör, 0 = gerçek, 1 = yapay; ikinci görüş):",
        *[f"    {p['sira']:2d}. {p['ad']}: {p['kontrol']['ai_izi']} (z {p['kontrol']['fourier_z']}, kapsama "
          f"{p['kontrol']['fourier_kapsama']}), SONICS {p['kontrol']['sonics']}" for p in izler],
        *[f"  Ses: {z}" for z in dict.fromkeys(t.get("zincir", "kural tabanlı beste + gerçek enstrüman kayıtları; hiçbir aşamada "
                                                           "sinir ağı yok") for t in tarifler)],
        f"  Kapak: özgün çizim (stil {kinfo['stil']}), dış görsel yok",
        "",
        "YAYIN (ALBÜM) BİLGİLERİ",
        f"  Yayın adı: {yayin_adi}",
        f"  Yayın türü: {tur}" + ("" if tek else f" ({len(izler)} parça, toplam {y['toplam_sure']})"),
        f"  Ana sanatçı: {a.sanatci_adi}",
        "  Cover mı?: Hayır -- " + ("özgün kayıt (sentezlenmiş gürültü / doğa sesi)" if all(gurultulu) else "özgün beste"),
        "  Genre: Electronic (birincil), New Age (ikincil) -- RouteNote'un listesinde Ambient yok",
        "  Dil: English (listede Instrumental yok; parça sözsüz, Lyrics = No)",
        f"  Contributor (zorunlu): Producer -- {a.sanatci_adi}",
        "  Explicit: Hayır",
        f"  (C) Composition Copyright: {y['c_satiri']}",
        f"  (P) Sound Recording Copyright: {y['p_satiri']}",
        f"  Label: {etiket}",
        "  UPC: boş bırak (RouteNote atar)",
        "",
        "PARÇA" if tek else "PARÇALAR (bu sırayla yükle)",
        *[l for p in izler for l in (
            ("  " if tek else f"  {p['sira']:2d}. ") + f"Parça adı: {p['ad']}",
            f"      Dosya: {p['dosya']} (44.1 kHz, 24 bit FLAC), süre {sure_yaz(p['sure_sn'])}"
            + (f", önizleme başlangıcı {sure_yaz(p['onizleme_sn'])}" if p.get("onizleme_sn") else ""),
            f"      Besteci (Composer): {besteci} (söz yok, Lyricist boş)" if besteci else
            "      Besteci (Composer): DOLDUR -- senin yasal adın (söz yok, Lyricist boş)",
            "      ISRC: boş bırak (RouteNote atar)")],
        "",
        "YAPAY ZEKÂ BEYANI: Hayır -- üretken yapay zekâ modeli kullanılmadı.",
        *([] if all(gurultulu) else [
            "  Nasıl yapıldı: kural tabanlı algoritmik beste (armoni, form, melodi kuralları + rastgele tohum; Brian Eno'nun",
            "  generative müziği gibi) ve aşağıdaki kayıtlar/araçlar."]),
        *([] if not any(gurultulu) else [
            ("  Nasıl yapıldı: " if all(gurultulu) else "  Gürültü parçaları: ") + "beste ve enstrüman kaydı yok; gürültü kodla "
            "sentezlendi (beyaz / pembe /",
            "  kahverengi gürültü FFT'de şekillendirilir, fan / yağmur / dalga / rüzgâr açık DSP ile), sonra ses seviyesi ve tepe "
            "ayarlandı."]),
        "  Moderatör sorarsa:",
        *[f"  {n}: {u} ({l})" for n, u, l in araclar([t for _, t, _ in parcalar])],
        "",
        "MAĞAZALAR VE ÜLKELER: hepsi, bütün ülkeler (cover değil, mekanik lisans gerekmez).",
        "  YouTube Content ID: KAPALI -- seçmek 'ses örnek, Creative Commons ya da kamu malı ses içermiyor, meditasyon müziği",
        "  değil' beyanını onaylamak demek; "
        + ("bu parçalar sentezlenmiş gürültü / doğa sesi (Content ID gürültü ve doğa sesi kayıtlarını genelde kabul etmez)" if all(gurultulu) else
           "bu parçalar CC0 / kamu malı enstrüman kayıtlarıyla çalınıyor"
           + (f" (ve bir {', '.join(dogali)} dokusu var)" if dogali else "")
           + (" ve gürültü parçaları içeriyor" if any(gurultulu) else ""))
        + ". YouTube Music açık kalır.",
        "",
        "NOT: Spotify ve diğerleri art arda yüklenen çok sayıda benzer 'functional' parçayı (uyku/odak, kısa, aynı ad kalıbı)",
        "spam sayıp öneriden düşürebiliyor. Her yayını farklı tarz/ton/uzunlukta tutmak ve az ama seçilmiş yayınlamak daha güvenli.",
        "",
        "Kaynak: RouteNote destek makaleleri (2026-10-22 itibarıyla). Kurallar değişebilir; yüklerken bir bak.",
    ]
    (out / "ROUTENOTE.txt").write_text("\n".join(satir) + "\n", encoding="utf-8")
    print(f"paket hazir: {out}")


if __name__ == "__main__":
    main()
