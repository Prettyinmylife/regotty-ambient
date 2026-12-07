"""Synthesis for the ambient generator: the layers that are not one recorded note -- all classic DSP, no model anywhere:
  vital      Vital pads (factory presets picked by ear-proxy: Analog Pad, Strings Section, Abbysun, Salomon, Night in
             Kalyan) with their own reverb / delay off -- the space comes from the mix's sends. Without Vital (or a
             preset) pad_sentez() plays the same part: band-limited wavetables, detuned voices, slow envelopes
  davul      lo-fi one-shots synthesised (kick, rim, hat) where FL Studio's own drum packs are not installed
  paul       Paulstretch (Nasca Octavian Paul): windowed FFT frames with their phases randomised, overlap-added at a
             fraction of the hop -- a piano chord becomes a slowly breathing halo of the same notes
  okyanus    waves from VCSL's ocean drum (beads rolled over a drum head): its recordings cross-faded -- kept, but
             Audiobox gives the recording PQ 5.5 alone; "okyanus" is dalga() now
  dalga      surf synthesised: swelling roar, the break's foam, the wash back, a far-surf bed (PQ 6.8 alone)
  yagmur     rain: a band-passed pink-noise bed that drifts, thousands of tiny resonant drops, a few close ones
  ruzgar     wind: pink noise through five fixed bands, each with its own slow gusts
  bant       tape: wow (0.3-0.5 Hz) and flutter as a modulated fractional delay of a few cents. No hiss: added before
             the master's gain it rose to ~-50 dBFS in the quiet passages (Audiobox PQ 7.69 -> 7.04, CE 7.14 -> 6.79)
"""
from functools import lru_cache

import numpy as np
from mido import Message
from pedalboard import load_plugin
from scipy.signal import butter, sosfilt, sosfiltfilt

import ayarlar
import eklenti
from vital_state import load_vital

SR = 44100
PADLER = {                                                                      # Vital's factory / bundled presets
    "analog": "Analog Pad.vital",
    "yayli": "Strings Section.vital",
    "derin": "Abbysun.vital",
    "salomon": "Salomon.vital",
    "kalyan": "A Night in Kalyan.vital",
    "keystation": "Keystation.vital",                                           # mellow keys (lo-fi's Rhodes)
    "korno": "Damped Horn.vital",                                               # a dark swelling horn (dreamscape's body)
}


@lru_cache(maxsize=None)
def vital_preset(ad):
    """a preset file by name anywhere under Vital's preset folder, or None"""
    if not ayarlar.VITAL_PRESET.exists():
        return None
    return next(iter(ayarlar.VITAL_PRESET.rglob(PADLER[ad])), None)


def vital_cal(preset, notalar, n, bpm=60.0, **params):
    """notes [(t, midi, vel, dur)] on a Vital preset -> stereo, n samples; its reverb and delay off. Without Vital or
    the preset: pad_sentez() with the same envelope"""
    yol, pre = eklenti.bul("Vital.vst3"), vital_preset(preset)
    if yol is None or pre is None:
        if eklenti.KULLANIM.get("Vital") != "eklenti":
            eklenti.KULLANIM["Vital"] = "yedek"
        return pad_sentez(preset, notalar, n, attack=params.get("envelope_1_attack", 2.2),
                          release=params.get("envelope_1_release", 4.0))
    eklenti.KULLANIM["Vital"] = "eklenti"
    V = load_plugin(str(yol))
    load_vital(V, pre)
    for k, v in {"reverb_switch": False, "delay_switch": False, "polyphony": "32 voices",
                 "beats_per_minute": float(bpm), **params}.items():
        try:
            setattr(V, k, v)
        except ValueError:
            vals = list(V.parameters[k].valid_values)
            num = lambda s: float(str(s).split()[0])
            setattr(V, k, min(vals, key=lambda s: abs(num(s) - float(v))))
    msgs = []
    for t, p, v, d in notalar:
        msgs.append(Message("note_on", note=int(p), velocity=int(np.clip(10 + 117 * v, 1, 127)), time=float(t)))
        msgs.append(Message("note_off", note=int(p), velocity=0, time=float(t + d)))
    msgs.sort(key=lambda m: (m.time, m.type == "note_on"))
    V.reset()
    y = np.asarray(V(msgs, duration=n / SR, sample_rate=SR, buffer_size=1024), dtype=np.float32)[:, :n]
    if y.shape[1] < n:                                                          # the duration rounds down a sample now
        y = np.pad(y, ((0, 0), (0, n - y.shape[1])))                            # and then (8 min Derin Uyku: n - 1)
    return y


def sub(notalar, n, attack=1.5, release=3.0, rng=None):
    """the floor under the harmony: a sine on each chord's root (+ its octave at -12 dB, so small speakers hear the
    pitch), slow in and out, mono -- what a producer adds under pads and strings that stop at 60 Hz"""
    rng = rng or np.random.default_rng(0)
    y = np.zeros(n, np.float32)
    for t, p, v, d in notalar:
        f = 440.0 * 2 ** ((p - 69) / 12)
        i0 = int(t * SR); i1 = min(n, i0 + int((d + release) * SR))
        if i1 <= i0:
            continue
        tt = np.arange(i1 - i0) / SR
        env = np.minimum(1.0, tt / attack) ** 2
        rel = tt > d
        env[rel] *= np.exp(-(tt[rel] - d) / (release / 4.6))
        ph = 2 * np.pi * f * tt + rng.uniform(0, 2 * np.pi)
        y[i0:i1] += (v * env * (np.sin(ph) + 0.25 * np.sin(2 * ph))).astype(np.float32)
    return np.stack([y, y])


# a struck singing bowl: its modes' frequency ratios, relative levels and decay times (s) -- measured bowls cluster
# near these (the 2nd mode at ~2.7x the fundamental, not 2x: a bowl is a shell, not a string)
KASE = [(1.0, 1.0, 22.0), (2.76, 0.65, 12.0), (5.40, 0.35, 7.0), (8.93, 0.18, 4.0), (13.34, 0.08, 2.5)]


def kase(notalar, n, rng):
    """singing bowls, synthesised: each strike the bowl's inharmonic modes (KASE), each mode a doublet a few tenths of
    a hertz apart -- no bowl is perfectly round, and that slow beating is what makes one "sing" -- the upper modes
    dying first, a felt mallet's soft thump at the onset, each mode panned on its own"""
    out = np.zeros((2, n), np.float32)
    for t, p, v, d in notalar:
        i = int(max(0.0, t) * SR); L = min(n - i, int(30 * SR))
        if L <= 0:
            continue
        f0 = 440.0 * 2 ** ((p - 69) / 12); tt = np.arange(L) / SR
        y = np.zeros((2, L), np.float32)
        for k, (r, a, tau) in enumerate(KASE):
            f = f0 * r
            if f > 15000:
                break
            split = rng.uniform(0.3, 1.6) * (1 + 0.3 * k)
            env = np.exp(-tt / tau) * np.minimum(1.0, tt / 0.004)
            s = (np.sin(2 * np.pi * (f - split / 2) * tt + rng.uniform(0, 6.28))
                 + np.sin(2 * np.pi * (f + split / 2) * tt + rng.uniform(0, 6.28)))
            c = (0.5 * v * a * env * s).astype(np.float32)
            pan = rng.uniform(-0.5, 0.5)
            y[0] += c * np.sqrt((1 - pan) / 2); y[1] += c * np.sqrt((1 + pan) / 2)
        m = int(0.03 * SR)
        thump = lp(rng.standard_normal(m).astype(np.float32), 1200.0) * np.exp(-np.arange(m) / SR / 0.008) * v * 0.15
        y[:, :m] += thump
        out[:, i:i + L] += y
    return out


def parilti(r, rng, oran=2.0):
    """shimmer (Eno / Lanois): a reverb's tail an octave up -- a phase-vocoder pitch shift, band-limited to the
    sparkle band -- to be fed into the space again"""
    import librosa
    y = np.stack([librosa.effects.pitch_shift(c, sr=SR, n_steps=12 * np.log2(oran)) for c in r]).astype(np.float32)
    return bp(y, 900.0, 9000.0)


def paul(x, oran, pencere=0.35, rng=None):
    """Paulstretch: x (2, n) stretched `oran` times; each channel its own random phases (a natural width)"""
    rng = rng or np.random.default_rng(0)
    W = int(pencere * SR) // 2 * 2; H = W // 2
    w = (1 - np.linspace(-1, 1, W) ** 2) ** 1.25
    n_out = int(x.shape[1] * oran) + W
    out = np.zeros((2, n_out), np.float32)
    for c in range(2):
        src = np.concatenate([x[c], np.zeros(W, np.float32)])
        pin, pout = 0.0, 0
        while int(pin) + W <= len(src) and pout + W <= n_out:
            seg = src[int(pin):int(pin) + W] * w
            mag = np.abs(np.fft.rfft(seg))
            ph = rng.uniform(0, 2 * np.pi, len(mag))
            y = np.fft.irfft(mag * np.exp(1j * ph), n=W) * w
            out[c, pout:pout + W] += y.astype(np.float32)
            pin += H / oran; pout += H
    pk = np.abs(out).max()
    return out / pk if pk > 0 else out


def bp(x, lo, hi, order=2):
    sos = butter(order, (lo, hi), "bandpass", fs=SR, output="sos")
    return sosfilt(sos, x, axis=-1).astype(np.float32)


def lp(x, f, order=2):
    return sosfilt(butter(order, f, "lowpass", fs=SR, output="sos"), x, axis=-1).astype(np.float32)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, "highpass", fs=SR, output="sos"), x, axis=-1).astype(np.float32)


def pembe(n, rng):
    """pink noise (Voss-McCartney by FFT shaping), unit RMS"""
    w = rng.standard_normal(n + 1)
    S = np.fft.rfft(w); f = np.fft.rfftfreq(len(w), 1 / SR); f[0] = f[1]
    y = np.fft.irfft(S / np.sqrt(f), n=len(w))[:n]
    return (y / (np.std(y) + 1e-12)).astype(np.float32)


def yavas(n, rng, hz=0.05, derinlik=1.0):
    """a smooth random curve around 1 (a slow LFO with no period): low-passed noise"""
    k = max(4, int(n / SR * hz * 4) + 4)
    pts = rng.standard_normal(k)
    t = np.linspace(0, k - 1, n)
    c = np.interp(t, np.arange(k), pts)
    c = sosfiltfilt(butter(1, max(1e-4, hz * 2 / SR * 50), output="sos"), c) if n > 100 else c
    c = (c - c.mean()) / (c.std() + 1e-9)
    return (1.0 + derinlik * 0.5 * c).astype(np.float32)


def okyanus(n, rng, ornekler):
    """surf from the ocean drum's recordings: windows of 9-16 s, re-pitched within a semitone, cross-faded over 4 s"""
    import soxr
    out = np.zeros((2, n), np.float32); t = 0; F = int(4.0 * SR)
    while t < n:
        y = ornekler[int(rng.integers(len(ornekler)))]
        L = int(rng.uniform(9, 16) * SR)
        if y.shape[1] <= L + SR:
            L = y.shape[1] - SR
        a = int(rng.integers(0, max(1, y.shape[1] - L)))
        seg = y[:, a:a + L]
        r = 2 ** (rng.uniform(-1, 1) / 12)
        seg = soxr.resample(seg.T, SR * r, SR).T.astype(np.float32)
        L = seg.shape[1]
        env = np.ones(L, np.float32); f = min(F, L // 2)
        env[:f] = np.sin(np.linspace(0, np.pi / 2, f)) ** 2; env[-f:] = np.cos(np.linspace(0, np.pi / 2, f)) ** 2
        if rng.random() < 0.5:
            seg = seg[::-1]                                                     # left / right swapped: another shore
        e = min(n, t + L); out[:, t:e] += (seg * env)[:, :e - t]
        t += L - f
    return lp(hp(out, 60.0), 9000.0)


def yagmur(n, rng, yogunluk=1.0):
    """rain: a drifting pink bed (400 Hz-7 kHz), small drops as decaying resonant blips (1.5-7 kHz) at a few hundred
    per second, a few close drops lower and louder; every drop panned on its own"""
    bed = np.stack([pembe(n, rng), pembe(n, rng)])
    bed = bp(bed, 400.0, 7000.0) * yavas(n, rng, 0.03, 0.4) * 0.18
    out = bed.astype(np.float32)
    secs = n / SR
    for rate, f_lo, f_hi, amp, dec in ((260 * yogunluk, 1500, 7000, 0.05, 0.004), (5 * yogunluk, 700, 2200, 0.16, 0.012)):
        k = int(rate * secs)
        L = int(dec * 6 * SR); tt = np.arange(L) / SR
        ts = rng.integers(0, n - L - 1, k)                                      # a whole drop fits before the end
        fs = np.exp(rng.uniform(np.log(f_lo), np.log(f_hi), k))
        amps = amp * np.minimum(rng.lognormal(0, 0.6, k), 2.5)                 # no single drop jumps out
        pans = rng.uniform(-0.9, 0.9, k)
        for t0, f, a, p in zip(ts, fs, amps, pans):
            blip = (a * np.sin(2 * np.pi * f * tt * (1 + 0.15 * np.exp(-tt / dec))) * np.exp(-tt / dec)).astype(np.float32)
            gl, gr = np.sqrt((1 - p) / 2), np.sqrt((1 + p) / 2)
            out[0, t0:t0 + L] += blip * gl; out[1, t0:t0 + L] += blip * gr
    return lp(hp(out, 150.0), 9500.0)


def dalga(n, rng):
    """surf, synthesised (the method of Farnell's Designing Sound): a wave every 6-13 s -- a low roar swelling and
    brightening to the break, the foam bursting there over a third of a second and fizzing back for seconds -- near
    and far waves panned apart, each side its own noise (width without a comb in mono), over a soft bed of far surf;
    nothing under 70 Hz (rumble would cloud the music). The ocean drum recording alone scored PQ 5.5, this 6.6"""
    out = np.zeros((2, n), np.float32)
    t = float(rng.uniform(0, 3))
    while int(t * SR) < n:
        T = rng.uniform(6.0, 13.0); amp = rng.uniform(0.45, 1.0); pan = rng.uniform(-0.6, 0.6)
        i0 = int(t * SR); L = min(int((T + 6.0) * SR), n - i0)
        tt = np.arange(L) / SR
        rise = T * rng.uniform(0.45, 0.65)
        dt = np.maximum(tt - rise, 0.0)
        env_r = np.where(tt < rise, (tt / rise) ** 2, np.exp(-dt / rng.uniform(1.5, 3.0))).astype(np.float32)
        tau = rng.uniform(2.5, 5.0)
        burst = 0.12 + 0.88 * (1 - np.exp(-dt / 0.12))                         # the break: ~0.35 s to full
        env_f = np.where(tt < rise, 0.12 * (tt / rise) ** 3, burst * np.exp(-dt / tau)).astype(np.float32)
        for c, g in ((0, np.sqrt((1 - pan) / 2)), (1, np.sqrt((1 + pan) / 2))):
            nl = pembe(L, rng); nh = rng.standard_normal(L).astype(np.float32)
            w = (lp(nl, 380.0) * env_r + bp(nl, 380.0, 1300.0) * env_r ** 2 * 0.6
                 + bp(nh, 1500.0, 9000.0) * env_f * 0.30) * amp
            out[c, i0:i0 + L] += w * g
        t += T * rng.uniform(0.75, 1.1)
    bed = np.stack([lp(pembe(n, rng), 700.0), lp(pembe(n, rng), 700.0)]) * yavas(n, rng, 0.03, 0.6) * 0.12
    out = hp(out + bed, 70.0, order=4)
    return (out / (np.abs(out).max() + 1e-9) * 0.5).astype(np.float32)


def ruzgar(n, rng):
    """wind: pink noise through a fixed bank of five bands (150 Hz - 2.4 kHz), each band's gain its own slow gusts --
    the moving colour of wind without switching filter coefficients (which zippered: PQ 6.1)"""
    bands = [((150, 300), 1.0), ((250, 500), 0.8), ((400, 800), 0.6), ((700, 1400), 0.35), ((1200, 2400), 0.2)]
    out = np.zeros((2, n), np.float32)
    for c in range(2):
        x = pembe(n, rng)
        for (lo, hi), w in bands:
            g = np.clip(yavas(n, rng, 0.05, 1.4), 0.0, None) ** 2
            out[c] += bp(x, lo, hi) * g * w
    return (out / (np.abs(out).max() + 1e-9) * 0.5).astype(np.float32)


def bant(x, rng, wow_cent=2.5, flutter_cent=0.6, hiss_db=-200.0):
    """tape: wow and flutter as a modulated fractional delay (both channels together, as one tape); hiss off unless asked"""
    n = x.shape[1]; t = np.arange(n) / SR
    f_w = rng.uniform(0.3, 0.5); f_f = rng.uniform(5.5, 7.5)
    # a pitch deviation of c cents at f Hz is a delay swing of c / 1200 * ln2 / (2 pi f) seconds
    dw = wow_cent / 1200 * np.log(2) / (2 * np.pi * f_w)
    df = flutter_cent / 1200 * np.log(2) / (2 * np.pi * f_f)
    d = dw * np.sin(2 * np.pi * f_w * t + rng.uniform(0, 6.28)) * yavas(n, rng, 0.02, 0.5) + \
        df * np.sin(2 * np.pi * f_f * t + rng.uniform(0, 6.28))
    idx = np.clip(np.arange(n) - (d + dw * 2) * SR, 0, n - 1)
    out = np.stack([np.interp(idx, np.arange(n), x[c]) for c in range(2)]).astype(np.float32)
    if hiss_db > -120:
        h = np.stack([pembe(n, rng), pembe(n, rng)])
        h = hp(lp(h, 12000.0), 1500.0)
        out += h / (np.sqrt(np.mean(h ** 2)) + 1e-12) * 10 ** (hiss_db / 20)
    return out


# ---- without Vital: the same parts on band-limited wavetables ---------------------------------------------------------
# preset -> (wave, brightness, detune in cents): a saw for the analog pad, a softer saw for strings, darker spectra for
# the deep / drone pads, a triangle for the gentle one
PAD_SES = {"analog": ("testere", 1.0, 9.0), "yayli": ("yumusak", 1.1, 7.0), "derin": ("koyu", 0.7, 6.0),
           "salomon": ("ucgen", 0.7, 5.0), "kalyan": ("koyu", 0.8, 5.0), "korno": ("koyu", 0.5, 4.0)}


@lru_cache(maxsize=None)
def _tablo(tur, K):
    """one cycle (4096 points) of a band-limited wave with K harmonics"""
    t = np.arange(4096) / 4096
    y = np.zeros(4096)
    for k in range(1, K + 1):
        a = {"testere": 1 / k, "yumusak": 1 / k ** 1.5, "koyu": 1 / k ** 2.2, "ucgen": (1 / k ** 2) if k % 2 else 0.0}[tur]
        y += a * np.sin(2 * np.pi * k * t)
    y /= np.abs(y).max() + 1e-12
    return np.concatenate([y, y[:1]]).astype(np.float32)


def _oku(tab, faz):
    return np.interp(faz * 4096.0, np.arange(4097), tab).astype(np.float32)


def pad_sentez(preset, notalar, n, attack=2.2, release=4.0, rng=None):
    """notes [(t, midi, vel, dur)] -> stereo, n samples: two detuned voices a side on a band-limited wavetable, slow in,
    slow out, a gentle low-pass -- a pad without a synth plugin"""
    if preset == "keystation":
        return tus_sentez(notalar, n, rng)
    rng = rng or np.random.default_rng(1)
    tur, parlak, detune = PAD_SES.get(preset, ("yumusak", 1.0, 6.0))
    out = np.zeros((2, n), np.float32)
    for t, p, v, d in notalar:
        f = 440.0 * 2 ** ((p - 69) / 12)
        i0 = int(max(0.0, t) * SR)
        L = min(n - i0, int((d + release) * SR))
        if L <= 0:
            continue
        tab = _tablo(tur, max(1, min(64, int(5500 * parlak / f))))
        tt = np.arange(L) / SR
        env = np.minimum(1.0, tt / max(attack, 0.01)) ** 1.5
        sonra = tt > d
        env[sonra] *= np.exp(-(tt[sonra] - d) / max(release / 4.6, 0.01))
        for c, (c1, c2) in enumerate(((-detune, detune / 3), (detune, -detune / 3))):
            sig = np.zeros(L, np.float32)
            for cent in (c1, c2):
                ff = f * 2 ** (cent / 1200)
                sig += _oku(tab, (rng.uniform() + ff * tt) % 1.0)
            out[c, i0:i0 + L] += (0.18 * v * env * sig).astype(np.float32)
    return lp(out, min(9000.0, 3200.0 * parlak + 1500.0))


def tus_sentez(notalar, n, rng=None):
    """mellow electric-piano keys (the lo-fi chords) by two-operator FM: the tine's bright attack fading into a round
    tone"""
    rng = rng or np.random.default_rng(2)
    out = np.zeros((2, n), np.float32)
    for t, p, v, d in notalar:
        f = 440.0 * 2 ** ((p - 69) / 12)
        i0 = int(max(0.0, t) * SR)
        L = min(n - i0, int((d + 0.6) * SR))
        if L <= 0:
            continue
        tt = np.arange(L) / SR
        indeks = (0.6 + 1.6 * v) * np.exp(-tt / 0.25)
        env = np.minimum(1.0, tt / 0.004) * np.exp(-tt / 1.4)
        sonra = tt > d
        env[sonra] *= np.exp(-(tt[sonra] - d) / 0.12)
        for c, cent in enumerate((-3.0, 3.0)):
            ff = f * 2 ** (cent / 1200)
            y = np.sin(2 * np.pi * ff * tt + indeks * np.sin(2 * np.pi * ff * tt) + rng.uniform(0, 6.28))
            out[c, i0:i0 + L] += (0.3 * v * env * y).astype(np.float32)
    return lp(out, 6000.0)


def davul_ornek(nota, rng):
    """a lo-fi one-shot (36 kick, 38 rim, 42 closed hat), synthesised: soft and round, a little different every hit"""
    if nota == 36:
        L = int(0.5 * SR); tt = np.arange(L) / SR
        f = 46.0 + 80.0 * np.exp(-tt / 0.035)
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.28)
        k = int(0.002 * SR)
        y[:k] += rng.standard_normal(k) * 0.08
        y = lp(y.astype(np.float32), 2500.0)
    elif nota == 38:
        L = int(0.25 * SR); tt = np.arange(L) / SR
        y = bp(rng.standard_normal(L).astype(np.float32), 900.0, 4500.0) * np.exp(-tt / 0.05) * 0.7
        y = y + np.sin(2 * np.pi * 330.0 * tt) * np.exp(-tt / 0.03) * 0.5
    else:
        L = int(0.12 * SR); tt = np.arange(L) / SR
        y = hp(rng.standard_normal(L).astype(np.float32), 6500.0) * np.exp(-tt / 0.03) * 0.45
    y = np.asarray(y, np.float32) / (np.abs(y).max() + 1e-9) * 0.7
    return np.stack([y, y])


# ---- 2026-12: coloured noise for sleep (white / pink / brown / fan) -------------------------------------------------
# Classic DSP, no model: noise shaped in the frequency domain to a power law (white f^0, pink f^-1, brown f^-2) with the
# corners a sleeper's ear and a phone's speaker want, in the same FFT (zero phase: a time-domain high-pass started on a
# wandering brown signal threw a 12-22 dBFS spike at sample 0, crest 30-40 dB). Each channel its own noise (the width of a
# room, no comb in mono) and a slow random swell of a fraction of a dB so it never sits dead still.
def renkli(n, rng, us, hp_hz=25.0, lp_hz=16000.0, hp_n=2, lp_n=2):
    """mono noise with power spectrum ~ f^-us between the corners (Butterworth magnitudes, zero phase), unit RMS"""
    w = rng.standard_normal(n + 1)
    S = np.fft.rfft(w)
    f = np.fft.rfftfreq(len(w), 1 / SR); f[0] = f[1]
    g = f ** (-us / 2.0) / np.sqrt(1.0 + (hp_hz / f) ** (2 * hp_n)) / np.sqrt(1.0 + (f / lp_hz) ** (2 * lp_n))
    y = np.fft.irfft(S * g, n=len(w))[:n]
    return (y / (np.std(y) + 1e-12)).astype(np.float32)


def _stereo(n, rng, us, ortak=0.0, **kw):
    """two channels (a share `ortak` of one common noise: 0 = fully apart)"""
    c = renkli(n, rng, us, **kw) if ortak > 0 else 0.0
    return np.stack([np.sqrt(1 - ortak) * renkli(n, rng, us, **kw) + np.sqrt(ortak) * c for _ in range(2)]).astype(np.float32)


def beyaz(n, rng):
    """white noise, softened: 30 Hz - 14 kHz (the ear's top is harsh at the level the rest of a sleep mix sits at)"""
    return _stereo(n, rng, 0.0, 0.15, hp_hz=30.0, lp_hz=14000.0) * yavas(n, rng, 0.02, 0.10)


def pembe_stereo(n, rng):
    """pink noise, 25 Hz - 16 kHz"""
    return _stereo(n, rng, 1.0, 0.15, hp_hz=25.0, lp_hz=16000.0) * yavas(n, rng, 0.02, 0.10)


def kahve(n, rng):
    """brown (red) noise: -6 dB/octave from 45 Hz (4th-order corner) to 8 kHz; the deep rumble of a waterfall / a far jet"""
    return _stereo(n, rng, 2.0, 0.25, hp_hz=45.0, lp_hz=8000.0, hp_n=4) * yavas(n, rng, 0.015, 0.10)


def fan(n, rng):
    """a fan / air conditioner: brown-pink air (70 Hz - 5 kHz) with a motor's low hum (a fundamental near 100-130 Hz
    and two overtones, drifting a few cents) and the blades' whoosh -- a faint 6-9 Hz beat in the level"""
    base = _stereo(n, rng, 1.5, 0.30, hp_hz=70.0, lp_hz=5000.0, hp_n=4)
    t = np.arange(n) / SR
    f0 = float(rng.uniform(100.0, 130.0))
    drift = 1.0 + 0.004 * yavas(n, rng, 0.02, 1.0)
    ph = 2 * np.pi * np.cumsum(f0 * drift) / SR
    hum = 0.05 * (np.sin(ph) + 0.5 * np.sin(2 * ph + 0.7) + 0.25 * np.sin(3 * ph + 1.9)).astype(np.float32)
    ruzgar_ = (1.0 + 0.035 * np.sin(2 * np.pi * float(rng.uniform(6.0, 9.0)) * t + rng.uniform(0, 6.28))).astype(np.float32)
    x = base * ruzgar_ + hum[None] * 0.5
    return (x * yavas(n, rng, 0.03, 0.14)).astype(np.float32)


GURULTULER = {"beyaz": beyaz, "pembe": pembe_stereo, "kahve": kahve, "fan": fan}
