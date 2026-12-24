"""An ambient_paket.py package made ready for DistroKid: its routenote.json / ROUTENOTE.txt replaced by distrokid.json
(what distrokid.py types into the form) and DISTROKID.txt (the same, to read -- or to type in yourself). The FLACs and
the cover are used as they are: DistroKid takes 24-bit FLAC and a 3000x3000 JPG.

A title written all in lower case (the dream style's "faded nights") is capitalised: DistroKid changes such titles on its
own unless a special statement is signed, and the title sent must be the title read back."""
import json
import re
from pathlib import Path

KUCUK = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "till", "to", "with"}


def baslik_harf(ad):
    """"faded nights" -> "Faded Nights"; a title with a capital in it is left alone"""
    ad = re.sub(r"\s+", " ", str(ad)).strip()
    if ad != ad.lower():
        return ad
    k = ad.split(" ")
    return " ".join(w if 0 < i < len(k) - 1 and w in KUCUK else w[:1].upper() + w[1:] for i, w in enumerate(k))


def _sure(sn):
    return f"{int(round(sn or 0)) // 60}:{int(round(sn or 0)) % 60:02d}"


def form_yap(rn, besteci):
    """routenote.json's content -> distrokid.json's"""
    y = rn["yayin"]
    parcalar, gorulen = [], set()
    for p in rn["parcalar"]:
        ad = baslik_harf(p["ad"])
        if ad.casefold() in gorulen:
            raise ValueError(f"albümde iki '{ad}' var")
        gorulen.add(ad.casefold())
        parcalar.append({k: p.get(k) for k in ("sira", "no", "dosya", "sure_sn", "onizleme_sn", "ton", "bpm", "kontrol")} | {"ad": ad})
    return {"yayin": {"ad": y["ad"], "sanatci": y["ana_sanatci"], "etiket": y.get("label") or "", "tur": y.get("tur"),
                      "toplam_sure": y.get("toplam_sure")},
            "besteci": besteci, "parcalar": parcalar, "ai": rn.get("ai") or {"var": False, "aciklama": "", "araclar": []}}


def metin(f):
    """DISTROKID.txt"""
    y, ai = f["yayin"], f["ai"]
    return "\n".join([
        f"DistroKid yükleme formu -- {y['ad']} ({y['tur']}, {len(f['parcalar'])} parça, toplam {y['toplam_sure']})",
        "Otomatik gönderim bu alanları kendisi doldurur; elle yüklersen de aynısını gir (distrokid.com/new).",
        "",
        f"  Number of songs: {len(f['parcalar'])}",
        "  Stores: hepsi",
        "  Previously released: No",
        f"  Artist: {y['sanatci']}",
        f"  Record label: {y['etiket']} (planın izin veriyorsa)",
        "  Language: Instrumental varsa o, yoksa English",
        "  Primary genre: Ambient varsa o, yoksa Electronic (alt türü Ambient) -- Secondary: New Age",
        f"  Album title: {y['ad']}",
        "  Artwork: kapak.jpg (3000x3000)",
        "",
        "HER PARÇA: cover değil (original), explicit değil, instrumental, featured artist yok, normal sürüm, Dolby yok",
        f"  Songwriter (yasal ad): {f['besteci']} -- rol: Music",
        "  AI: No -- " + ai.get("aciklama", ""),
        f"  Apple Music performer / producer: {y['sanatci']}",
        "",
        *[f"  {p['sira']:2d}. {p['ad']}  ({_sure(p['sure_sn'])})  {p['dosya']}"
          + (f"  önizleme {_sure(p['onizleme_sn'])}" if p.get("onizleme_sn") else "") for p in f["parcalar"]],
        "",
        "EXTRAS: hiçbiri (Leave a Legacy, Store Maximizer, Social Media Pack / Content ID ...): hepsi ücretli. Content ID ayrıca",
        "  bu parçalara uymaz: CC0 / kamu malı enstrüman kayıtlarıyla çalınıyorlar.",
        "",
        "DistroKid sorarsa, parçalar neyle yapıldı:",
        *[f"  {a['ad']}: {a['link']} ({a['lisans']})" for a in ai.get("araclar", [])],
        ""])


def donustur(klasor, besteci):
    """the folder made a DistroKid package -> distrokid.json's path"""
    k = Path(klasor)
    f = form_yap(json.loads((k / "routenote.json").read_text(encoding="utf-8")), besteci)
    (k / "DISTROKID.txt").write_text(metin(f), encoding="utf-8")
    yol = k / "distrokid.json"
    yol.write_text(json.dumps(f, ensure_ascii=False, indent=1), encoding="utf-8")
    for x in ("routenote.json", "ROUTENOTE.txt"):                # the album goes to one distributor only
        (k / x).unlink(missing_ok=True)
    return yol
