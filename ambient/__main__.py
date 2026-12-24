"""regotty-ambient

  python -m ambient kutuphane                 enstruman kayitlarini indir (bir kez, ~2 GB, 15-40 dk)
  python -m ambient arayuz [--port 8765]      tarayici arayuzu: Ambient Atolye (http://localhost:8765)
  python -m ambient uret --tarz uzay --dakika 5 [--tohum N] [--ton D] [--doga yagmur] [--baslik "Ad"]
  python -m ambient paket --no 3 --sanatci-adi "AD" [--ad "YAYIN ADI" --no 3,4,5]   yayin paketi (FLAC, MP3, kapak, form)
  python -m ambient kontrol dosya.wav [...]   AI izi kontrolu (decoder taragi)
  python -m ambient durum                     kutuphane hazir mi, hangi eklentiler bulundu
  python -m ambient otomatik [--profil uyku --simdi] [--plan]   otomatik yayin: sirasi gelen profile 10 parcalik
                                              album uret, paketle, RouteNote'a gonder (bkz. ambient/otoyayin.py)
  python -m ambient distrokid [--simdi] [--plan]   ayni sey DistroKid icin: 10-15 parcalik ambient album
                                              (bkz. ambient/distrokid_yayin.py)

Tarzlar: piyano (Sakin Piyano), solo (Solo Piyano), uyku (Derin Uyku), uzay (Uzay / Dron), doga (Doga & Meditasyon),
sinema (Sinematik), kristal (Kristal / Kis), meditasyon, lofi (Lo-fi Sakin), kayip (Uzayda Kaybolmus)
Ayrintilar: README.md
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "yayin")]


def durum():
    import ayarlar
    import eklenti
    kut = ayarlar.KUTUPHANE
    setler = sorted(p.name for p in kut.iterdir() if p.is_dir() and not p.name.startswith("_")) if kut.exists() else []
    print(f"kutuphane: {kut}  ({'hazir' if (kut / 'indeks.json').exists() and 'salamander' in setler else 'EKSIK: python -m ambient kutuphane'})")
    print(f"  setler: {', '.join(setler) or '-'}")
    print(f"cikti: {ayarlar.CIKTI}")
    print("eklentiler (yoksa dahili esdegeri kullanilir):")
    for ad, yol in eklenti.durum().items():
        print(f"  {ad:28s} {'VAR  ' + yol if yol else 'yok  -> dahili esdeger'}")
    import sentez
    print(f"Vital presetleri: {ayarlar.VITAL_PRESET} ({'var' if any(sentez.vital_preset(k) for k in sentez.PADLER) else 'yok -> dahili pad'})")
    fl = ayarlar.fl_davul()
    print(f"FL Studio davullari: {fl or 'yok -> sentezlenmis lo-fi davul'}")
    import shutil
    print(f"ffmpeg: {shutil.which('ffmpeg') or 'yok (mp3 ve yayin paketi icin gerekli; wav yine yazilir)'}")


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "yardim"):
        print(__doc__)
        return
    komut, arg = sys.argv[1], sys.argv[2:]
    if komut == "uret":
        import uretici
        uretici.main(arg)
    elif komut == "kutuphane":
        import kutuphane
        kutuphane.main(arg)
    elif komut == "arayuz":
        import sunucu
        sunucu.main(arg)
    elif komut == "paket":
        import ambient_paket
        ambient_paket.main(arg)
    elif komut == "kontrol":
        import ai_izi
        for f in arg:
            print(json.dumps({"dosya": f, **ai_izi.incele(f)}, ensure_ascii=False), flush=True)
    elif komut == "durum":
        durum()
    elif komut == "otomatik":
        import otoyayin
        sys.exit(otoyayin.main(arg))
    elif komut == "distrokid":
        import distrokid_yayin
        sys.exit(distrokid_yayin.main(arg))
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
