"""The ambient generator's real instruments: the recordings of the library (ayarlar.KUTUPHANE) played note by note.
  index     every sample's root is MEASURED (pyin over its steady part) and only the octave / pitch class of its file
            name is trusted where the measurement agrees -- VSCO names middle C "C3", VCSL "C4", and a bell's name may
            be its written note; each sample's level is measured too, so one velocity sounds alike across the range
  note      the nearest recorded pitch resampled to the note (Salamander: at most a semitone; the others: the nearest
            of their roots), the velocity layer picked by the note's dynamics, round robins alternated; a note longer
            than its recording keeps sounding from overlapping windows of the recording's own steady part, each one
            aligned to the last (WSOLA), so a held string chord can last a minute without a loop point
  piano     Salamander Grand from its SFZ: 16 layers, the string-resonance release samples at note off
Nothing is synthesised here: every sound is a microphone recording.
"""
import json, re
from functools import lru_cache
from pathlib import Path

import librosa, numpy as np, soundfile as sf, soxr

import ayarlar

KUT = ayarlar.KUTUPHANE
INDEKS = KUT / "indeks.json"
SR = 44100
NOTE = re.compile(r"(?<![A-Za-z])([A-G])(#|b)?(-?\d)(?![0-9])")
PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
DIN = {"ppp": 0, "pp": 1, "p": 2, "soft": 2, "mp": 3, "medium": 4, "mf": 4, "f": 6, "loud": 7, "hard": 7, "ff": 8}
PERDESIZ = {"okyanus", "ruzgar_cani"}


def isim_notasi(name):
    m = NOTE.search(name)
    if not m:
        return None
    return 12 * (int(m.group(3)) + 1) + PC[m.group(1)] + {"#": 1, "b": -1}.get(m.group(2), 0)


def katman(name):
    """the dynamics token of a file name -> a sortable number (bigger = louder)"""
    toks = re.split(r"[_\s\-.]+", Path(name).stem.lower())
    for t in toks:
        m = re.fullmatch(r"v[l]?(\d+)", t)
        if m:
            return int(m.group(1))
        if t in DIN:
            return DIN[t]
        m = re.fullmatch(r"(pp|p|mp|mf|f|ff)(\d)", t)
        if m:
            return DIN[m.group(1)]
    return 0


def tur(name):
    """the round robin of a file name"""
    m = re.search(r"(?:rr|r)(\d+)", Path(name).stem.lower())
    return int(m.group(1)) if m else 1


@lru_cache(maxsize=None)
def yukle(path):
    y, sr = sf.read(str(path), dtype="float32", always_2d=True)
    y = y.T
    if y.shape[0] == 1:
        y = np.vstack([y, y])
    if sr != SR:
        y = soxr.resample(y.T, sr, SR, quality="VHQ").T
    return np.ascontiguousarray(y, dtype=np.float32)


@lru_cache(maxsize=None)
def fl_oku(path):
    """an FL Studio pack sample: its WAV holds an Ogg Vorbis stream (format tag 0x674F, which neither libsndfile nor
    ffmpeg reads from a WAV) -- the data chunk decoded as Ogg; any other file read as usual. Stereo, 44.1 kHz"""
    import io, struct
    b = Path(path).read_bytes(); i, tag = 12, None
    y = None
    while i < len(b) - 8:
        cid = b[i:i + 4]; sz = struct.unpack("<I", b[i + 4:i + 8])[0]
        if cid == b"fmt ":
            tag = struct.unpack("<H", b[i + 8:i + 10])[0]
        if cid == b"data" and tag == 0x674F:
            y, sr = sf.read(io.BytesIO(b[i + 8:i + 8 + sz]), dtype="float32", always_2d=True)
            break
        i += 8 + sz + (sz & 1)
    if y is None:
        y, sr = sf.read(str(path), dtype="float32", always_2d=True)
    y = y.T
    if y.shape[0] == 1:
        y = np.vstack([y, y])
    if sr != SR:
        y = soxr.resample(y.T, sr, SR, quality="VHQ").T
    return np.ascontiguousarray(y, dtype=np.float32)


def olc_perde(y):
    """median f0 (MIDI, float) over the loud steady part of a sample, or None"""
    m = librosa.to_mono(y)
    a = int(0.25 * SR); seg = m[a:a + int(3.0 * SR)]
    if len(seg) < SR // 2:
        seg = m[:int(3.0 * SR)]
    seg = librosa.resample(seg, orig_sr=SR, target_sr=22050)
    f0 = librosa.yin(seg, fmin=25.0, fmax=4200.0, sr=22050, frame_length=4096, hop_length=1024)
    rms = librosa.feature.rms(y=seg, frame_length=4096, hop_length=1024)[0][:len(f0)]
    f0 = f0[:len(rms)][rms > 0.3 * rms.max()]
    if len(f0) < 5:
        return None
    m = librosa.hz_to_midi(f0)
    med = float(np.median(m))
    if np.mean(np.abs(m - med) < 0.5) < 0.6:                                   # no steady pitch (a bell's partials)
        return None
    return float(np.median(m[np.abs(m - med) < 0.5]))


def seviye(y):
    """dB of the sample's loudest 1.5 s (its attack and early body)"""
    m = librosa.to_mono(y).astype(np.float64) ** 2; w = int(1.5 * SR)
    if len(m) <= w:
        return float(10 * np.log10(np.mean(m) + 1e-12))
    c = np.cumsum(np.concatenate([[0.0], m]))
    return float(10 * np.log10((c[w:] - c[:-w]).max() / w + 1e-12))


def indeks_kur():
    """measure every sample once: root (MIDI float), layer, round robin, level -> <library>/indeks.json"""
    out = json.loads(INDEKS.read_text(encoding="utf-8")) if INDEKS.exists() else {}
    for d in sorted(p for p in KUT.iterdir() if p.is_dir() and p.name != "salamander"):
        fs = sorted(d.glob("*.wav"))
        if not fs or (d.name in out and len(out[d.name]) == len(fs)):
            continue
        rows = []
        for f in fs:
            y = yukle(f); nm = isim_notasi(f.name)
            row = {"dosya": f.name, "katman": katman(f.name), "tur": tur(f.name), "db": round(seviye(y), 2),
                   "sure": round(y.shape[1] / SR, 2), "isim": nm, "olcum": None, "kok": None}
            if d.name not in PERDESIZ:
                row["olcum"] = olc_perde(y)
            rows.append(row)
        # the octave the library's names are off by: the majority over the samples whose measured pitch class agrees
        offs = []
        for r in rows:
            if r["isim"] is not None and r["olcum"] is not None:
                k = round((r["olcum"] - r["isim"]) / 12)
                if abs(r["olcum"] - (r["isim"] + 12 * k)) < 0.5:
                    offs.append(k)
        off = max(set(offs), key=offs.count) if offs else 0
        for r in rows:
            if r["isim"] is None:
                continue
            want = r["isim"] + 12 * off; o = r["olcum"]
            if o is None:
                r["kok"] = float(want)                                         # a bell / no steady pitch: the name
            elif abs(o - want) < 0.5:
                r["kok"] = round(o, 3)                                         # the name's note, the measured tuning
            elif abs(o - want) <= 2.2 and abs(o - round(o)) < 0.2 and o < 100:
                r["kok"] = round(o, 3)                                         # a misnamed file: a clean note measured
            elif abs((o - want + 6) % 12 - 6) < 0.5:
                r["kok"] = round(want + o - round(o), 3)                       # the tracker's octave error: the name's
            else:                                                               # octave, the measured tuning
                r["kok"] = float(want)
        out[d.name] = rows
        print(f"indeks {d.name}: {len(rows)} ornek, isim oktavi {off:+d}", flush=True)
    INDEKS.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    return out


# ---- playing ------------------------------------------------------------------------------------------------------
def kaydir(y, oran):
    """resample by `oran` (>1 = higher): the recording played faster, as a sampler does"""
    if abs(oran - 1.0) < 1e-4:
        return y
    return np.ascontiguousarray(soxr.resample(y.T, SR * oran, SR, quality="VHQ").T, dtype=np.float32)


def zarf(n, attack, release, kalan):
    """gain: a raised-cosine attack, flat, an exponential release over the last `kalan` samples"""
    g = np.ones(n, np.float32)
    a = min(n, int(attack * SR))
    if a > 1:
        g[:a] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a))
    if kalan > 0:
        t = np.arange(kalan) / SR
        g[n - kalan:] *= np.exp(-t / max(release / 4.6, 1e-3))                 # -40 dB at `release`
    return g


def uzat(y, hedef, bas=0.35, rng=None):
    """a sustain longer than its recording: the recording up to its steady part, then windows of that steady part,
    each placed where it best continues the last (cross-correlation over +-25 ms), cross-faded"""
    n = y.shape[1]
    if n >= hedef:
        return y[:, :hedef]
    rng = rng or np.random.default_rng(0)
    m = librosa.to_mono(y)
    env = np.sqrt(np.convolve(m ** 2, np.ones(2048) / 2048, mode="same") + 1e-12)
    a = int(bas * SR)
    steady = env[a:] > 0.5 * np.median(env[a:int(0.8 * n)])
    b = a + int(np.nonzero(steady)[0].max()) if steady.any() else int(0.8 * n)
    b = min(b, n - int(0.3 * SR))
    if b - a < int(1.0 * SR):
        a, b = int(0.1 * n), int(0.85 * n)
    G = int(min(1.6, (b - a) / SR / 2) * SR); H = G // 2; S = int(0.025 * SR)
    win_out = np.cos(np.linspace(0, np.pi / 2, H)) ** 2; win_in = 1 - win_out
    out = np.zeros((2, hedef + G), np.float32)
    pos = min(b - G, max(a, int(0.6 * (a + b) / 2)))
    L = pos + G
    out[:, :L] = y[:, :L]
    while L < hedef:
        tail = librosa.to_mono(out[:, L - H:L])
        cand = int(rng.integers(a, max(a + 1, b - G - S)))
        lo, hi = max(a, cand - S), min(b - G, cand + S)
        best, bc = cand, -2.0
        for c in range(lo, hi, 16):                                             # coarse search, 16-sample steps
            seg = m[c:c + H]
            cc = float(np.dot(tail, seg) / (np.linalg.norm(tail) * np.linalg.norm(seg) + 1e-9))
            if cc > bc:
                bc, best = cc, c
        g = y[:, best:best + G]
        out[:, L - H:L] = out[:, L - H:L] * win_out + g[:, :H] * win_in
        out[:, L:L + G - H] = g[:, H:]
        L += G - H
    return out[:, :hedef]


class Set:
    """one sampled instrument from the index: notes in, stereo audio out"""

    def __init__(self, ad, attack=0.0, release=0.6, uzun=True):
        self.ad = ad; self.attack = attack; self.release = release; self.uzun = uzun
        rows = indeks_kur()[ad]
        self.rows = [r for r in rows if r["kok"] is not None] or rows
        self.katmanlar = sorted({r["katman"] for r in self.rows})
        ref = np.median([r["db"] for r in self.rows])
        self.ref = ref; self._rr = {}; self.rng = np.random.default_rng(len(ad))

    def sec(self, midi, vel):
        """the sample for a note: nearest root, then the layer for `vel` (0-1), then the next round robin"""
        dist = min(abs(r["kok"] - midi) for r in self.rows)
        near = [r for r in self.rows if abs(r["kok"] - midi) <= dist + 0.6]
        ks = sorted({r["katman"] for r in near})
        k = ks[min(len(ks) - 1, int(vel * len(ks)))]
        pool = [r for r in near if r["katman"] == k]
        key = (round(pool[0]["kok"]), k); i = self._rr.get(key, 0); self._rr[key] = i + 1
        return pool[i % len(pool)]

    def nota(self, midi, vel, sure, attack=None, release=None, detune_cent=0.0):
        r = self.sec(midi, vel)
        y = yukle(KUT / self.ad / r["dosya"])
        y = kaydir(y, 2 ** ((midi - r["kok"] + detune_cent / 100) / 12))
        rel = self.release if release is None else release
        n = int((sure + rel) * SR)
        if self.uzun:
            y = uzat(y, n, rng=self.rng)
        else:
            y = y[:, :n]
        # one velocity sounds alike across the range: the sample's level against the set's median, then the dynamics
        g = 10 ** ((self.ref - r["db"]) / 20) * (0.18 + 0.82 * vel ** 1.6)
        kalan = min(y.shape[1], int(rel * SR)) if y.shape[1] >= int(sure * SR) else 0
        env = zarf(y.shape[1], self.attack if attack is None else attack, rel, kalan)
        return y * (g * env)

    def cal(self, notalar, n, legato=0.45, **kw):
        """notes [(t, midi, vel, sure)] -> a stereo track of n samples. A sustained note that starts while the part
        is still sounding (a chord change) speaks in `legato` s; one that starts out of silence swells in slowly"""
        out = np.zeros((2, n), np.float32); spans = []
        verilen = kw.pop("attack", None)
        for t, p, v, d in sorted(notalar):
            t = max(0.0, t)                                                     # a humanised first note may lean early
            i = int(t * SR)
            if i >= n:
                continue
            att = verilen
            if self.uzun and att is None and any(s < t - 0.05 and e > t + 0.05 for s, e in spans):
                att = min(self.attack, legato)
            y = self.nota(p, v, d, attack=att, **kw)
            spans.append((t, t + d))
            L = min(y.shape[1], n - i); out[:, i:i + L] += y[:, :L]
        return out


# ---- the piano ----------------------------------------------------------------------------------------------------
def sfz_bolgeler(path):
    """<region>s of an SFZ with their <group> opcodes merged in"""
    grp, regs = {}, []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.split("//")[0].strip()
        if not line:
            continue
        if line.startswith("<group>"):
            grp = dict(kv.split("=", 1) for kv in line[7:].split() if "=" in kv)
        elif line.startswith("<region>"):
            r = dict(grp); r.update(kv.split("=", 1) for kv in line[8:].split() if "=" in kv)
            regs.append(r)
    return regs


class Piyano:
    """Salamander Grand: the note samples by key and velocity, a string-resonance release sample at note off"""

    def __init__(self, release=0.9, rezonans_db=-14.0):
        sfz = next((KUT / "salamander").glob("*/SalamanderGrandPiano-V3+*.sfz"))
        self.kok = sfz.parent; self.release = release; self.rez = rezonans_db
        self.notes, self.rel = [], []
        for r in sfz_bolgeler(sfz):
            row = {"s": r["sample"], "lo": int(r.get("lokey", 0)), "hi": int(r.get("hikey", 127)),
                   "lv": int(r.get("lovel", 1)), "hv": int(r.get("hivel", 127)),
                   "kc": int(r.get("pitch_keycenter", r.get("lokey", 60))), "vol": float(r.get("volume", 0))}
            (self.rel if r.get("trigger") == "release" else self.notes).append(row)

    def _bul(self, rows, midi, v127):
        c = [r for r in rows if r["lo"] <= midi <= r["hi"] and r["lv"] <= v127 <= r["hv"]]
        return c[0] if c else None

    def nota(self, midi, vel, sure, release=None):
        v127 = int(np.clip(1 + 126 * vel, 1, 127))
        r = self._bul(self.notes, midi, v127)
        if r is None:
            return np.zeros((2, 1), np.float32)
        y = kaydir(yukle(self.kok / r["s"]), 2 ** ((midi - r["kc"]) / 12))
        rel = self.release if release is None else release
        n = min(y.shape[1], int((sure + rel) * SR))
        y = y[:, :n].copy()
        kalan = min(n, int(rel * SR)) if n >= int(sure * SR) else 0
        y *= zarf(n, 0.0, rel, kalan)
        # amp_veltrack 73 % as the SFZ: the layers carry most of the dynamics, the gain the rest
        y *= 0.27 + 0.73 * (v127 / 127) ** 2
        rr = self._bul(self.rel, midi, v127)
        if rr is not None and self.rez > -60 and sure < 30:
            z = kaydir(yukle(self.kok / rr["s"]), 2 ** ((midi - rr["kc"]) / 12)) * 10 ** ((self.rez + rr["vol"]) / 20)
            i = int(sure * SR); L = min(z.shape[1], y.shape[1] - i)
            if L > 0:
                y[:, i:i + L] += z[:, :L] * (0.27 + 0.73 * (v127 / 127) ** 2)
        return y

    def cal(self, notalar, n, **kw):
        out = np.zeros((2, n), np.float32)
        for t, p, v, d in notalar:
            i = max(0, int(t * SR))                                             # never a negative index (it would wrap)
            if i >= n:
                continue
            y = self.nota(p, v, d, **kw)
            L = min(y.shape[1], n - i); out[:, i:i + L] += y[:, :L]
        return out

    def pedal(self, zamanlar, n, rng, db=-20.0):
        """the sustain pedal's own sound at each change: up just before the new chord, down just after it -- the
        recorded mechanism (pedalU / pedalD, two of each) at the SFZ's -20 dB, on the notes' scale"""
        out = np.zeros((2, n), np.float32); g = 10 ** (db / 20)
        for t in zamanlar:
            for ad, dt in (("pedalU", -0.07), ("pedalD", 0.05)):
                y = yukle(self.kok / "samples" / f"{ad}{int(rng.integers(1, 3))}.flac")
                i = int((t + dt + rng.normal(0, 0.01)) * SR)
                if 0 <= i < n:
                    L = min(y.shape[1], n - i); out[:, i:i + L] += y[:, :L] * g
        return out


if __name__ == "__main__":
    idx = indeks_kur()
    for ad, rows in idx.items():
        ks = [r["kok"] for r in rows if r["kok"] is not None]
        bad = [r["dosya"] for r in rows if r["olcum"] is not None and r["kok"] is not None and abs(r["olcum"] - r["kok"]) > 0.5]
        print(f"{ad:13s} {len(rows):3d}  kok {min(ks) if ks else '-'}..{max(ks) if ks else '-'}  katman {sorted({r['katman'] for r in rows})}"
              f"  olcumle uyusmayan {len(bad)} {bad[:3]}")
