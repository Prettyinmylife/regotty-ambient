"""Where everything lives. Every path can be changed with an environment variable (or a line in ayarlar.json at the
repository root, same names), so the generator runs on any machine:

  AMBIENT_KUTUPHANE      the instrument recordings (python -m ambient kutuphane downloads them here)   default: ./kutuphane
  AMBIENT_CIKTI          finished pieces (<no> - <Title>.wav / .mp3 / .json)                            default: ./cikti
  AMBIENT_PAKET          release packages (FLAC, MP3, cover, form)                                     default: ./yayin_paketleri
  AMBIENT_VST3           an extra folder to look for VST3 plugins in (FabFilter, Valhalla, Vital)       default: the OS's VST3 folders
  AMBIENT_VITAL_PRESET   Vital's preset folder                                                          default: ~/Documents/Vital
  AMBIENT_FL_DAVUL       FL Studio's drum packs (lo-fi kits)                                            default: found if installed
  AMBIENT_EKLENTISIZ=1   use none of them: every plugin, Vital and the FL drums by their built-in equivalents

Nothing is required except the recordings: a missing plugin, Vital or FL Studio is replaced by a built-in equivalent
(see eklenti.py, sentez.pad_sentez, sentez.davul_ornek) and the piece's recipe says which one was used.
"""
import json
import os
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
_dosya = KOK / "ayarlar.json"
_ek = json.loads(_dosya.read_text(encoding="utf-8")) if _dosya.exists() else {}


def _al(ad, varsayilan):
    v = os.environ.get(ad) or _ek.get(ad)
    return Path(v).expanduser() if v else Path(varsayilan)


KUTUPHANE = _al("AMBIENT_KUTUPHANE", KOK / "kutuphane")
INDIR = KUTUPHANE / "_indir"
CIKTI = _al("AMBIENT_CIKTI", KOK / "cikti")
PAKET = _al("AMBIENT_PAKET", KOK / "yayin_paketleri")
GECICI = KOK / ".gecici"


EKLENTISIZ = (os.environ.get("AMBIENT_EKLENTISIZ") or str(_ek.get("AMBIENT_EKLENTISIZ", ""))) in ("1", "true", "evet")


def vst3_klasorleri():
    if EKLENTISIZ:
        return []
    out = []
    ek = os.environ.get("AMBIENT_VST3") or _ek.get("AMBIENT_VST3")
    if ek:
        out.append(Path(ek).expanduser())
    if sys.platform == "win32":
        out += [Path(os.environ.get("COMMONPROGRAMFILES", "C:/Program Files/Common Files")) / "VST3",
                Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))) / "Programs/Common/VST3"]
    elif sys.platform == "darwin":
        out += [Path.home() / "Library/Audio/Plug-Ins/VST3", Path("/Library/Audio/Plug-Ins/VST3")]
    else:
        out += [Path.home() / ".vst3", Path("/usr/lib/vst3"), Path("/usr/local/lib/vst3")]
    return [p for p in out if p.exists()]


VITAL_PRESET = _al("AMBIENT_VITAL_PRESET", Path.home() / "Documents" / "Vital")


def fl_davul():
    """FL Studio's drum packs, if FL Studio is installed (its factory samples, read in place, never copied)"""
    if EKLENTISIZ:
        return None
    ek = os.environ.get("AMBIENT_FL_DAVUL") or _ek.get("AMBIENT_FL_DAVUL")
    if ek:
        return Path(ek).expanduser()
    adaylar = []
    if sys.platform == "win32":
        for kok in (Path("C:/Program Files/Image-Line"), Path("C:/Program Files (x86)/Image-Line")):
            if kok.exists():
                adaylar += sorted(kok.glob("FL Studio*/Data/Patches/Packs/Drums"), reverse=True)
    elif sys.platform == "darwin":
        adaylar += sorted(Path("/Applications").glob("FL Studio*.app/Contents/Resources/FL/Data/Patches/Packs/Drums"),
                          reverse=True)
    return next((p for p in adaylar if p.exists()), None)
