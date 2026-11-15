"""Effect plugins with a built-in stand-in for every one that is not installed.

The mix was made with FabFilter (Pro-Q 4, Pro-C 2, Pro-R 2, Pro-L 2, Saturn 2, Timeless 3) and Valhalla Supermassive.
`plug(name, **params)` loads the real VST3 when it is found (ayarlar.vst3_klasorleri()) and sets its parameters by name;
when it is not, it returns a stand-in that reads the same parameters and does the same job with open DSP:

  Pro-Q 4        each used band as a filter: Low / High Cut = Butterworth of the band's slope, Bell / shelves = RBJ biquads
  Pro-C 2        pedalboard.Compressor (threshold, ratio, attack, release)
  Pro-R 2        pedalboard.Reverb, room size from Space, damping from Brightness, pre-delay as a shift, wet only
  Pro-L 2        the gain, then a look-ahead peak limiter to the output level
  Saturn 2       tanh saturation by Drive, blended by Mix
  Timeless 3     a filtered feedback delay, ping-pong when asked, wet only
  Supermassive   a band-limited feedback delay into a large reverb, wet only

The pieces sound best with the real plugins; the stand-ins keep everything working without them. Which one each piece
used is written into its recipe (KULLANIM).
"""
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import pedalboard
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import butter, sosfilt

import ayarlar

SR = 44100
KULLANIM = {}                                                                   # short name -> "eklenti" | "yedek"


def kisa_ad(ad):
    return Path(ad).name.replace(".vst3", "")


@lru_cache(maxsize=None)
def bul(ad):
    """the VST3 for `ad` ("FabFilter/FabFilter Pro-Q 4.vst3", "ValhallaSupermassive.vst3" or a full path), or None"""
    p = Path(ad)
    if p.is_absolute():
        return p if p.exists() else None
    for kok in ayarlar.vst3_klasorleri():
        if (kok / ad).exists():
            return kok / ad
        for q in kok.rglob(p.name):
            return q
    return None


def plug(ad, **params):
    """a plugin with `params` set (numbers for a list-valued parameter go to the nearest listed value), or its stand-in"""
    yol = bul(ad)
    if yol is not None:
        try:
            p = pedalboard.load_plugin(str(yol))
            for k, v in params.items():
                try:
                    setattr(p, k, v)
                except ValueError:
                    vals = list(p.parameters[k].valid_values)
                    num = lambda s: float(re.findall(r"[-+]?\d+(?:\.\d+)?", str(s))[0])
                    setattr(p, k, min(vals, key=lambda s: abs(num(s) - float(v))))
            KULLANIM[kisa_ad(ad)] = "eklenti"
            return p
        except Exception as e:                                                  # noqa: BLE001
            print(f"eklenti yuklenemedi, yedegi kullaniliyor: {kisa_ad(ad)} ({e})", flush=True)
    KULLANIM.setdefault(kisa_ad(ad), "yedek")
    if KULLANIM[kisa_ad(ad)] != "eklenti":
        KULLANIM[kisa_ad(ad)] = "yedek"
    return Yedek(kisa_ad(ad), params)


def run(p, x):
    x = np.ascontiguousarray(x, dtype=np.float32)
    if isinstance(p, Yedek):
        return p.isle(x)
    return np.asarray(p(x, SR), dtype=np.float32)


def durum():
    """which of the mix's plugins this machine has"""
    adlar = ["FabFilter/FabFilter Pro-Q 4.vst3", "FabFilter/FabFilter Pro-C 2.vst3", "FabFilter/FabFilter Pro-R 2.vst3",
             "FabFilter/FabFilter Pro-L 2.vst3", "FabFilter/FabFilter Saturn 2.vst3", "FabFilter/FabFilter Timeless 3.vst3",
             "ValhallaSupermassive.vst3", "Vital.vst3"]
    return {kisa_ad(a): (str(bul(a)) if bul(a) else None) for a in adlar}


# ---- the stand-ins ---------------------------------------------------------------------------------------------------
def _sayi(v, varsayilan=0.0):
    if v is None:
        return varsayilan
    if isinstance(v, (int, float)):
        return float(v)
    m = re.findall(r"[-+]?\d+(?:\.\d+)?", str(v))
    return float(m[0]) if m else varsayilan


def _biquad(b, a):
    b = np.asarray(b, float) / a[0]
    a = np.asarray(a, float) / a[0]
    return np.array([[b[0], b[1], b[2], 1.0, a[1], a[2]]])


def _bell(f, g, q):
    A = 10 ** (g / 40); w = 2 * np.pi * f / SR; al = np.sin(w) / (2 * q); c = np.cos(w)
    return _biquad([1 + al * A, -2 * c, 1 - al * A], [1 + al / A, -2 * c, 1 - al / A])


def _raf(f, g, q, ust):
    A = 10 ** (g / 40); w = 2 * np.pi * f / SR; al = np.sin(w) / (2 * q); c = np.cos(w); s = 2 * np.sqrt(A) * al
    if ust:
        return _biquad([A * ((A + 1) + (A - 1) * c + s), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - s)],
                       [(A + 1) - (A - 1) * c + s, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - s])
    return _biquad([A * ((A + 1) - (A - 1) * c + s), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - s)],
                   [(A + 1) + (A - 1) * c + s, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - s])


def _egim(s):
    return max(1, min(8, int(round(_sayi(s, 12.0) / 6.0))))


def _filtre(x, sos):
    return sosfilt(sos, x, axis=-1).astype(np.float32)


def _gecikme(x, d):
    if d <= 0:
        return x
    return np.pad(x, ((0, 0), (d, 0)))[:, :x.shape[1]]


class Yedek:
    def __init__(self, ad, params):
        self.ad = ad
        self.p = params

    def isle(self, x):
        a = self.ad
        if "Pro-Q" in a:
            return self._eq(x)
        if "Pro-C" in a:
            return self._komp(x)
        if "Pro-R" in a:
            return self._salon(x)
        if "Pro-L" in a:
            return self._limit(x)
        if "Saturn" in a:
            return self._doygunluk(x)
        if "Timeless" in a:
            return self._eko(x)
        if "Supermassive" in a:
            return self._uzay(x)
        return x

    def _eq(self, x):
        p = self.p
        for i in range(1, 25):
            if p.get(f"band_{i}_used") != "Used":
                continue
            sekil = p.get(f"band_{i}_shape", "Bell")
            f = min(_sayi(p.get(f"band_{i}_frequency"), 1000.0), SR / 2 * 0.95)
            g = _sayi(p.get(f"band_{i}_gain"), 0.0)
            q = max(0.1, _sayi(p.get(f"band_{i}_q"), 1.0))
            if sekil == "Low Cut":
                x = _filtre(x, butter(_egim(p.get(f"band_{i}_slope")), f, "highpass", fs=SR, output="sos"))
            elif sekil == "High Cut":
                x = _filtre(x, butter(_egim(p.get(f"band_{i}_slope")), f, "lowpass", fs=SR, output="sos"))
            elif sekil == "High Shelf":
                x = _filtre(x, _raf(f, g, q, True))
            elif sekil == "Low Shelf":
                x = _filtre(x, _raf(f, g, q, False))
            elif abs(g) > 0.01:
                x = _filtre(x, _bell(f, g, q))
        return x

    def _komp(self, x):
        p = self.p
        k = pedalboard.Compressor(threshold_db=_sayi(p.get("threshold"), -20.0), ratio=max(1.0, _sayi(p.get("ratio"), 2.0)),
                                  attack_ms=max(0.1, _sayi(p.get("attack"), 10.0)),
                                  release_ms=max(1.0, _sayi(p.get("release"), 100.0)))
        return np.asarray(k(x, SR), dtype=np.float32)

    def _salon(self, x):
        p = self.p
        alan = _sayi(p.get("space"), 2.5)
        r = pedalboard.Reverb(room_size=float(np.clip(0.42 + 0.115 * alan, 0.45, 0.97)),
                              damping=float(np.clip(0.5 - _sayi(p.get("brightness"), 0.0) / 100, 0.1, 0.9)),
                              wet_level=1.0, dry_level=0.0,
                              width=float(np.clip(_sayi(p.get("stereo_width"), 100) / 100, 0, 1)) * 0.7)
        y = np.asarray(r(_gecikme(x, int(_sayi(p.get("predelay"), 0.0) / 1000 * SR)), SR), dtype=np.float32)
        return y * (_sayi(p.get("mix"), 100.0) / 100) + x * (1 - _sayi(p.get("mix"), 100.0) / 100)

    def _limit(self, x):
        p = self.p
        y = x * 10 ** (_sayi(p.get("gain"), 0.0) / 20)
        tavan = 10 ** (_sayi(p.get("output_level"), -1.0) / 20) * 0.98
        tepe = np.abs(y).max(axis=0)
        hedef = np.minimum(1.0, tavan / np.maximum(tepe, 1e-9))
        W = int(0.005 * SR)
        g = uniform_filter1d(minimum_filter1d(hedef, 2 * W + 1), W + 1)        # the dip opens before a peak, never late
        g = np.minimum(g, hedef)
        rel = int(0.12 * SR)                                                    # a slow release: no pumping
        g = np.minimum(g, uniform_filter1d(minimum_filter1d(g, rel), rel // 4))
        return np.clip(y * g, -tavan, tavan).astype(np.float32)

    def _doygunluk(self, x):
        p = self.p
        k = 1.0 + _sayi(p.get("band_1_drive"), 10.0) / 25.0
        m = float(np.clip(_sayi(p.get("mix"), 30.0) / 100, 0, 1))
        return ((1 - m) * x + m * np.tanh(k * x) / k).astype(np.float32)

    def _eko(self, x):
        p = self.p
        d = max(1, int(_sayi(p.get("delay_time"), 375.0) / 1000 * SR))
        fb = float(np.clip(_sayi(p.get("feedback"), 40.0) / 100, 0.0, 0.92))
        ping = "Ping" in str(p.get("ping_pong", ""))
        m = x.mean(axis=0)
        sos = butter(1, 5500.0, "lowpass", fs=SR, output="sos")
        out = np.zeros_like(x)
        cur = m.copy()
        for k in range(1, 40):
            if fb ** (k - 1) < 1e-3 or k * d >= x.shape[1]:
                break
            cur = sosfilt(sos, cur).astype(np.float32)
            sh = np.zeros_like(m)
            sh[k * d:] = cur[:len(m) - k * d] * fb ** (k - 1)
            if ping:
                out[(k - 1) % 2] += sh
            else:
                out += sh[None]
        mix = _sayi(p.get("mix"), 100.0) / 100
        return (out * mix + x * (1 - mix)).astype(np.float32)

    def _uzay(self, x):
        p = self.p
        lo = _sayi(p.get("lowcut"), 200.0)
        hi = min(_sayi(p.get("highcut"), 7000.0), SR / 2 * 0.9)
        x = _filtre(x, butter(2, (lo, hi), "bandpass", fs=SR, output="sos"))
        d = max(1, int(_sayi(p.get("delay_ms"), 240.0) / 1000 * SR))
        fb = float(np.clip(_sayi(p.get("feedback"), 80.0) / 100 * 0.8, 0, 0.85))
        yayil = x.copy()
        cur = x
        for k in range(1, 30):
            if fb ** k < 1e-3 or k * d >= x.shape[1]:
                break
            cur = _gecikme(cur, d) * fb
            yayil = yayil + (cur[::-1] if k % 2 else cur)                        # the repeats cross sides
        r = pedalboard.Reverb(room_size=0.96, damping=0.45, wet_level=1.0, dry_level=0.0, width=0.75)
        y = np.asarray(r(yayil.astype(np.float32), SR), dtype=np.float32)
        return y * (_sayi(p.get("mix"), 100.0) / 100)
