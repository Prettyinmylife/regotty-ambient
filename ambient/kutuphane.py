"""The ambient generator's instruments: real recorded instruments only, every one free for commercial use, downloaded
once into the library folder (ayarlar.KUTUPHANE, default ./kutuphane; about 2 GB).
  piano    Salamander Grand Piano V3 (Yamaha C5, 16 velocity layers, 48 kHz / 24 bit, FreePats SFZ+FLAC build) -- its
           author made it public domain in 2022 (rytmenpinne.wordpress.com; the FreePats readme still says CC-BY 3.0,
           so credit "Salamander Grand Piano by Alexander Holm" costs nothing)
  VSCO 2 CE and VCSL (Versilian Studios, CC0): string sections, flute, clarinet, French horn, harp, vibraphone (struck
           and bowed), glockenspiel, hand chimes, wine glasses, bowed psaltery, kalimba, mark trees, ocean drum
Nothing here is generated: every sound is a microphone recording of a real instrument.
    python -m ambient kutuphane [--sadece ad,ad]
"""
import argparse, json, tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import requests

import ayarlar

KUT = ayarlar.KUTUPHANE
SALAMANDER = ("https://freepats.zenvoid.org/Piano/SalamanderGrandPiano/"
              "SalamanderGrandPiano-SFZ+FLAC-V3+20200602.tar.gz")
VSCO, VCSL = "sgossner/VSCO-2-CE", "sgossner/VCSL"
# name -> (repo, folder)
SETLER = {
    "keman": (VSCO, "Strings/Violin Section/susVib"),
    "viyola": (VSCO, "Strings/Viola Section/susvib"),
    "cello": (VSCO, "Strings/Cello Section/susvib"),
    "kontrbas": (VSCO, "Strings/Solo Contrabass/SusNV"),
    "flut": (VSCO, "Woodwinds/Flute/susNV"),
    "klarnet": (VSCO, "Woodwinds/Clarinet/susLong"),
    "korno": (VSCO, "Brass/F Horn/sus"),
    "arp": (VCSL, "Chordophones/Composite Chordophones/Concert Harp"),
    "vibrafon": (VCSL, "Idiophones/Struck Idiophones/Vibraphone/Soft Mallets"),
    "vibrafon_yay": (VCSL, "Idiophones/Struck Idiophones/Vibraphone/Bowed"),
    "glokenspil": (VCSL, "Idiophones/Struck Idiophones/Glockenspiel"),
    "el_cani": (VCSL, "Idiophones/Struck Idiophones/Hand Chimes"),
    "kadeh": (VCSL, "Idiophones/Friction Idiophones/Wine Glasses/Sustains/Slow"),
    "psalteri": (VCSL, "Chordophones/Zithers/Psaltery, Bowed and Plucked/LongBow"),
    "kalimba": (VCSL, "Idiophones/Plucked Idiophones/Kalimba, Kenya"),
    "ruzgar_cani": (VCSL, "Idiophones/Struck Idiophones/Mark Trees/Legacy"),
    "okyanus": (VCSL, "Membranophones/Other Membranophones/Ocean Drum"),
}
LISANS = """Ambient kutuphanesi -- kaynaklar ve lisanslar
Salamander Grand Piano V3 (Alexander Holm, FreePats SFZ+FLAC): public domain since 2022 per its author
  (https://rytmenpinne.wordpress.com/sounds-and-such/salamander-grandpiano/); FreePats readme: CC-BY 3.0.
VS Chamber Orchestra 2 Community Edition (Versilian Studios): CC0 1.0 -- https://github.com/sgossner/VSCO-2-CE
Versilian Community Sample Library (Versilian Studios): CC0 1.0 -- https://github.com/sgossner/VCSL
"""


def log(m):
    print(m, flush=True)


def agac(repo):
    r = requests.get(f"https://api.github.com/repos/{repo}/git/trees/master?recursive=1", timeout=60)
    r.raise_for_status()
    return [e for e in r.json()["tree"] if e["type"] == "blob"]


def indir(url, dst, size=None):
    if dst.exists() and (size is None or dst.stat().st_size == size):
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    if size is not None and tmp.stat().st_size != size:
        tmp.unlink()
        raise IOError(f"{dst.name}: {size} bayt bekleniyordu")
    tmp.replace(dst)
    return True


def salamander():
    hedef = KUT / "salamander"
    if list(hedef.glob("*/samples/*.flac")):
        return
    arsiv = ayarlar.INDIR / "salamander.tar.gz"
    log("piyano: Salamander Grand Piano indiriliyor (~740 MB)")
    indir(SALAMANDER, arsiv)
    hedef.mkdir(parents=True, exist_ok=True)
    with tarfile.open(arsiv) as t:
        t.extractall(hedef, filter="data")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sadece", default="", help="virgulle ayrilmis set adlari")
    a = ap.parse_args(argv)
    istek = [s for s in a.sadece.split(",") if s] or list(SETLER)
    KUT.mkdir(parents=True, exist_ok=True)
    (KUT / "LISANS.txt").write_text(LISANS, encoding="utf-8")
    salamander()
    agaclar = {repo: agac(repo) for repo in {SETLER[s][0] for s in istek}}
    isler = []
    for ad in istek:
        repo, klasor = SETLER[ad]
        for e in agaclar[repo]:
            p = e["path"]
            if p.startswith(klasor + "/") and p.lower().endswith((".wav", ".flac")) and "/" not in p[len(klasor) + 1:]:
                url = f"https://raw.githubusercontent.com/{repo}/master/{quote(p)}"
                isler.append((ad, url, KUT / ad / Path(p).name, e.get("size")))
    log(f"{len(isler)} ornek, {sum(x[3] or 0 for x in isler) / 1e6:.0f} MB")
    with ThreadPoolExecutor(8) as ex:
        yeni = list(ex.map(lambda x: indir(x[1], x[2], x[3]), isler))
    log(f"indirildi: {sum(yeni)} yeni, {len(yeni) - sum(yeni)} zaten vardi")
    sayim = {ad: len(list((KUT / ad).glob("*.wav"))) for ad in istek}
    log(json.dumps(sayim, ensure_ascii=False))
    import enstruman                                                            # every sample's root and level, once
    enstruman.indeks_kur()
    log("kutuphane hazir")


if __name__ == "__main__":
    main()
