"""Does a file carry the marks AI-music detectors look for? (2026-10-23) Two independent checks:
  fourier  the artefact Deezer's detector rests on (Afchar et al., "A Fourier Explanation of AI-music Artifacts",
           ISMIR 2025): a neural decoder's upsampling layers leave small peaks on multiples of (decode rate /
           stride). Welch spectrum at 1.5 Hz resolution, its local floor removed (sliding minimum); the best grid
           among the round spacings decoders use (48000/k, 44100/k, ... 0.9-12 kHz) against the best of as many
           grids at spacings none uses, in standard deviations.
           Calibrated 2026-10-23: 13 of 14 ACE-Step renders z 2.4-8.9 on the 6 or 8 kHz grid, peaks 5.6-12.7 dB;
           4 records, 2 CC ambient references, a Vital / sample beat, two Vital pads and our renders z -4.1..1.9
           with peaks 1.5-3.8 dB (a Vital pad's sparse top 9.9-20 dB, but z < 0). 2026-10-23 morning: a glockenspiel
           partial on one point of a 4-point grid gave z 3.8 at 3.6 dB, a very smooth lo-fi spectrum z 3.6 at 1.5 dB
           -> coverage, the share of the grid's points with a >= 4 dB peak: ACE 0.67-1.00, ours / records <= 0.50.
           A decoder's comb: z >= 1 AND >= 5 dB AND coverage >= 0.6 (12 of 12 ACE renders, none of ours)
  sonics   SONICS SpecTTTra (Rahman et al., ICLR 2025; MIT, trained on Suno / Udio vs real songs): 16 kHz mono,
           120 s windows at 1/4, 1/2, 3/4 of the file, std-normalised as its loader does; sigmoid(logit) = P(fake).
           A second opinion only: it called ACE-Step 0.09-0.24 and a real Rihanna record 0.81
The comb test needs only numpy / scipy / librosa; SONICS runs when torch and sonics are installed
(requirements-kontrol.txt) and is skipped otherwise.
    python -m ambient kontrol dosya.wav [...]       (or: python ambient/ai_izi.py [--sonics-yok] etiket=dosya.wav)
"""
import json, sys

import librosa, numpy as np, soundfile as sf
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import welch

_MODEL = None


def sonics(y, sr):
    global _MODEL
    import torch
    if _MODEL is None:
        from sonics import HFAudioClassifier
        _MODEL = HFAudioClassifier.from_pretrained("awsaf49/sonics-spectttra-alpha-120s").eval()
    m = librosa.to_mono(y) if y.ndim > 1 else y
    m = librosa.resample(m, orig_sr=sr, target_sr=16000)
    L = 120 * 16000; ps = []
    for frac in (0.25, 0.5, 0.75):
        if len(m) <= L:
            seg = np.pad(m, (0, L - len(m)))
        else:
            a = int((len(m) - L) * frac); seg = m[a:a + L]
        seg = seg / max(np.std(seg), 1e-6)
        with torch.no_grad():
            p = torch.sigmoid(_MODEL(torch.from_numpy(seg[None].astype(np.float32)))).item()
        ps.append(p)
        if len(m) <= L:
            break
    return float(np.mean(ps)), [round(p, 4) for p in ps]


# a decoder's upsampling layers run at the output rate divided by their strides: its peaks sit on multiples of
# sr0 / k for the sample rates generators decode at (ACE-Step's 48 kHz decoder: 2, 6, 12, 16, 18 kHz measured)
ADAY = sorted({round(s / k, 3) for s in (48000, 44100, 32000, 24000, 22050, 16000) for k in range(2, 49)
               if 900 <= s / k <= 12000})


def _izgara(f, r3, med, sp, lo, hi):
    """mean height (dB over the band's median) of the bins on the grid sp, 2sp, ... inside [lo, hi]"""
    k = np.arange(np.ceil(lo / sp), np.floor(hi / sp) + 1) * sp
    if len(k) < 2:
        return None
    idx = np.round((k - f[0]) / (f[1] - f[0])).astype(int)
    return float(np.mean(r3[idx])) - med


def fourier(y, sr):
    """(z, spacing, height dB): the round-frequency grid whose bins stand highest above the local floor, against the
    best of as many grids at spacings no decoder uses (the max of many is compared with the max of as many)"""
    m = librosa.to_mono(y) if y.ndim > 1 else y
    f, P = welch(m, fs=sr, nperseg=32768, noverlap=16384, window="hann")
    L = 10 * np.log10(P + 1e-20)
    res = L - uniform_filter1d(minimum_filter1d(L, 41), 41)                    # height over the local floor (~55 Hz)
    r3 = np.maximum(np.maximum(res, np.roll(res, 1)), np.roll(res, -1))         # a bin either side: rounding
    lo, hi = 3500.0, sr / 2 - 300.0
    med = float(np.median(res[(f >= lo) & (f <= hi)]))
    cands = [s for s in ADAY if s < hi / 2]
    vals = [(v, sp) for sp in cands if (v := _izgara(f, r3, med, sp, lo, hi)) is not None]
    best, sp = max(vals)
    rng = np.random.default_rng(0); null = []
    for _ in range(200):
        mx = -1e9; got = 0
        while got < len(vals):
            s = float(np.exp(rng.uniform(np.log(900), np.log(12000))))
            if s >= hi / 2 or min(abs(s - a) / a for a in ADAY) < 0.004:
                continue
            v = _izgara(f, r3, med, s, lo, hi)
            if v is not None:
                mx = max(mx, v); got += 1
        null.append(mx)
    z = (best - np.mean(null)) / (np.std(null) + 1e-9)
    # coverage: how many of the grid's points carry a peak (>= 4 dB over the floor) -- a decoder's comb peaks on all of
    # them; one loud partial landing on one point of a grid is a coincidence
    k = np.arange(np.ceil(lo / sp), np.floor(hi / sp) + 1) * sp
    idx = np.round((k - f[0]) / (f[1] - f[0])).astype(int)
    kapsama = float(np.mean(r3[idx] >= 4.0)) if len(idx) else 0.0
    return float(z), float(sp), round(best, 2), round(kapsama, 2)


def suphe(z, db, kapsama=1.0):
    return z >= 1.0 and db >= 5.0 and kapsama >= 0.6


def incele(path, sonics=True):
    """the comb test on a file (+ SONICS if installed and asked) -> a dict"""
    y, sr = sf.read(str(path), dtype="float32", always_2d=True)
    y = y.T
    z, sp, h, kap = fourier(y, sr)
    out = {"fourier_z": round(z, 2), "fourier_aralik_hz": round(sp, 1), "fourier_db": h, "fourier_kapsama": kap,
           "decoder_izi": suphe(z, h, kap)}
    if sonics:
        try:
            p, ps = globals()["sonics"](y, sr)
            out.update({"sonics_sahte": round(p, 4), "pencereler": ps})
        except ImportError:
            out["sonics"] = "kurulu degil"
        except Exception as e:                                                  # noqa: BLE001  (no model download etc.)
            out["sonics"] = f"atlandi: {e!r}"[:200]
    return out


def main():
    for arg in (a for a in sys.argv[1:] if "=" in a):
        label, path = arg.split("=", 1)
        y, sr = sf.read(path, dtype="float32", always_2d=True)
        y = y.T
        z, sp, h, kap = fourier(y, sr)
        out = {"etiket": label, "fourier_z": round(z, 2), "fourier_aralik_hz": round(sp, 1), "fourier_db": h,
               "fourier_kapsama": kap, "decoder_izi": suphe(z, h, kap)}
        if "--sonics-yok" not in sys.argv:
            p, ps = sonics(y, sr)
            out.update({"sonics_sahte": round(p, 4), "pencereler": ps})
        print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
