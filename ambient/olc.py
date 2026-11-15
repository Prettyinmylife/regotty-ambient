"""Measurements for the ambient generator: what a calm, professionally produced instrumental measures
as, and how far a render is from it.
  bantlar   long-term average spectrum in 1/3 octaves (25 Hz - 16 kHz), dB re the whole spectrum's mean in 200 Hz -
            2 kHz -- the tonal balance, independent of level
  genislik  side / mid energy (dB) in four bands: how wide, and is the low end centred
  dinamik   integrated LUFS, loudness range (LRA, EBU R128 short-term 10-95 %), true peak, PLR
The reference is the median of 14 calm / ambient / neoclassical tracks by Scott Buckley (CC-BY 4.0, measured only,
never mixed in): data/referans.json, made by
    python ambient/olc.py --referans <folder of reference tracks>
and a render is compared with
    python ambient/olc.py dosya.wav [...]
"""
import argparse, json
from pathlib import Path

import librosa, numpy as np, pyloudnorm, soundfile as sf
from scipy.signal import welch

HERE = Path(__file__).resolve().parent
REF = HERE / "data/referans.json"
MERKEZ = [25 * 2 ** (i / 3) for i in range(0, 28)]                             # 25 Hz .. 16 kHz


def oku(path, sr=44100):
    try:
        y, s = sf.read(str(path), dtype="float32", always_2d=True)
        y = y.T
    except Exception:                                                           # mp3: librosa / audioread
        y, s = librosa.load(str(path), sr=None, mono=False)
        y = np.atleast_2d(y)
    if y.shape[0] == 1:
        y = np.vstack([y, y])
    if s != sr:
        y = librosa.resample(y, orig_sr=s, target_sr=sr)
    return y.astype(np.float32), sr


def bantlar(y, sr):
    m = y.mean(0)
    f, P = welch(m, fs=sr, nperseg=8192, noverlap=4096)
    out = []
    for c in MERKEZ:
        lo, hi = c / 2 ** (1 / 6), c * 2 ** (1 / 6)
        sel = (f >= lo) & (f < hi)
        out.append(float(np.sum(P[sel])) if sel.any() else 1e-20)
    out = 10 * np.log10(np.array(out) + 1e-20)
    ref = np.mean([v for c, v in zip(MERKEZ, out) if 200 <= c <= 2000])
    return (out - ref).round(2).tolist()


def genislik(y, sr):
    mid, side = (y[0] + y[1]) / 2, (y[0] - y[1]) / 2
    f, Pm = welch(mid, fs=sr, nperseg=4096); _, Ps = welch(side, fs=sr, nperseg=4096)
    out = {}
    for ad, lo, hi in (("alt", 20, 150), ("alt_orta", 150, 1000), ("orta", 1000, 5000), ("ust", 5000, 16000)):
        sel = (f >= lo) & (f < hi)
        out[ad] = round(float(10 * np.log10(Ps[sel].sum() / (Pm[sel].sum() + 1e-20) + 1e-20)), 2)
    return out


def dinamik(y, sr):
    meter = pyloudnorm.Meter(sr)
    L = float(meter.integrated_loudness(y.T.astype(np.float64)))
    # short-term (3 s windows, 1 s hop) for the loudness range
    w, h = 3 * sr, sr; st = []
    for i in range(0, y.shape[1] - w, h):
        v = meter.integrated_loudness(y[:, i:i + w].T.astype(np.float64)) if np.abs(y[:, i:i + w]).max() > 1e-5 else -120
        if np.isfinite(v) and v > -70:
            st.append(v)
    st = np.array(st)
    st = st[st > L - 20] if len(st) else st
    lra = float(np.percentile(st, 95) - np.percentile(st, 10)) if len(st) > 5 else 0.0
    import soxr
    tp = float(20 * np.log10(np.abs(soxr.resample(y.T, sr, sr * 4)).max() + 1e-12))
    return {"lufs": round(L, 2), "lra": round(lra, 2), "tepe_dbtp": round(tp, 2), "plr": round(tp - L, 2)}


def olc(path):
    y, sr = oku(path)
    return {"bantlar": bantlar(y, sr), "genislik": genislik(y, sr), **dinamik(y, sr)}


def fark(o, ref):
    """the render's 1/3-octave balance minus the reference median, and the summary numbers side by side"""
    d = np.array(o["bantlar"]) - np.array(ref["bantlar"])
    return {"bant_farki": {f"{int(c)}": round(float(v), 1) for c, v in zip(MERKEZ, d)},
            "alt_150": round(float(np.mean(d[:9])), 1), "orta": round(float(np.mean(d[9:20])), 1),
            "ust_4k": round(float(np.mean(d[22:])), 1),
            "genislik": {k: (o["genislik"][k], ref["genislik"][k]) for k in o["genislik"]},
            "lra": (o["lra"], ref["lra"]), "lufs": (o["lufs"], ref["lufs"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--referans", default=None)
    ap.add_argument("dosyalar", nargs="*")
    a = ap.parse_args()
    if a.referans:
        rows = {}
        for f in sorted(Path(a.referans).glob("*.mp3")) + sorted(Path(a.referans).glob("*.wav")):
            rows[f.stem] = olc(f); print(f.stem, rows[f.stem]["lufs"], rows[f.stem]["lra"], flush=True)
        B = np.array([r["bantlar"] for r in rows.values()])
        ref = {"bantlar": np.median(B, 0).round(2).tolist(), "bant_iqr": (np.percentile(B, 75, 0) - np.percentile(B, 25, 0)).round(2).tolist(),
               "genislik": {k: round(float(np.median([r["genislik"][k] for r in rows.values()])), 2) for k in rows[next(iter(rows))]["genislik"]},
               "lufs": round(float(np.median([r["lufs"] for r in rows.values()])), 2),
               "lra": round(float(np.median([r["lra"] for r in rows.values()])), 2),
               "plr": round(float(np.median([r["plr"] for r in rows.values()])), 2),
               "kaynak": "Scott Buckley, CC-BY 4.0: " + ", ".join(rows), "parcalar": rows}
        REF.parent.mkdir(parents=True, exist_ok=True)
        REF.write_text(json.dumps(ref, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in ref.items() if k not in ("parcalar",)}, indent=1))
        return
    ref = json.loads(REF.read_text(encoding="utf-8"))
    for f in a.dosyalar:
        o = olc(f)
        print(json.dumps({"dosya": Path(f).name, **fark(o, ref)}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
