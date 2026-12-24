"""Every test, no pytest needed:  python tests/hepsi.py
(test_desenler: the melody writers; test_liste: Playlist Studio without Spotify; test_spotify: the Spotify client with
requests mocked; test_sunucu: the page's server over HTTP in temp folders; test_distrokid: the DistroKid line, its driver
in a headless Chrome against a stand-in form). No real Spotify or DistroKid call, no audio library."""
import importlib
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "ambient"))

gecen, kalan = 0, []
for ad in ("test_desenler", "test_liste", "test_spotify", "test_sunucu", "test_otoyayin", "test_distrokid"):
    m = importlib.import_module(ad)
    for t in sorted(k for k in dir(m) if k.startswith("test_") and callable(getattr(m, k))):
        bas = time.time()
        try:
            getattr(m, t)()
            gecen += 1
            print(f"ok    {ad}.{t} ({time.time() - bas:.1f} sn)")
        except Exception:                                                       # noqa: BLE001
            kalan.append(f"{ad}.{t}")
            print(f"HATA  {ad}.{t}\n{traceback.format_exc()}")
print(f"\n{gecen} geçti, {len(kalan)} kaldı" + (": " + ", ".join(kalan) if kalan else ""))
sys.exit(1 if kalan else 0)
