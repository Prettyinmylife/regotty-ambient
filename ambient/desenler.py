"""New melodic patterns for sleep / ambient pieces (2026-12): four more ways to write a line over the chords, each by
rules from the seed (no model, nothing learned -- the same seed writes the same piece), each snapped to the chord that is
sounding (beste.uydur) so nothing clashes with the pads:
  ninni     a lullaby: a short cell in the pentatonic scale, asked, answered a step lower, asked again and closed on a
            chord tone; long rests between phrases (the rocking of a cradle). `kutu`: every note doubled an octave up,
            a little later and softer -- a music box
  euclid    a Euclidean rhythm (k pulses spread as evenly as they can be over n steps) played as an arpeggio of the
            chord's tones, up / down / centre-out / wandering; the pattern turns one step at every new section
  markov    a wandering line: each note chosen from the last by weights that favour steps and falling lines, a pull back
            toward the middle of the range, long notes, long rests -- it never states a hook
  faz       phasing: one short figure on two voices whose loops differ by a few percent, so the voices drift apart and
            back over minutes (Reich); each note moved to the chord sounding then
Each takes (rng, skor, aralik, bolumler, ...) like the writers in beste.py and returns [(t, midi, vel, dur)]
(faz: [(t, midi, vel, dur, voice)] so the player gives each voice its own instrument and seat).
"""
import numpy as np

import beste


def _spc(skor):
    return {(skor.tonik + s) % 12 for s in beste.OLCEK[skor.mod]}


def _penta_havuz(skor, aralik, penta=True):
    sc = beste.PENTA[skor.mod] if penta else beste.OLCEK[skor.mod]
    return [m for m in range(aralik[0], aralik[1] + 1) if (m - skor.tonik) % 12 in sc]


def _bolum_listesi(skor, bolumler):
    return [b for b in skor.bolumler if b.ad in bolumler]


def _akor_tonu(p, akor, lo, hi):
    """the chord tone nearest to p inside [lo, hi]"""
    ct = [m for m in range(lo, hi + 1) if m % 12 in akor.pcs]
    return min(ct, key=lambda m: abs(m - p)) if ct else p


# ---- ninni ------------------------------------------------------------------------------------------------------------
# a cell is steps in scale degrees (from its first note) with a rhythm in beats; hand-picked to rock: a long note on
# the last, the middle one short
NINNI_HUCRE = [([0, 1, -1], [1.5, 0.5, 2.0]), ([0, -1, 1], [1.0, 1.0, 2.0]), ([0, 2, 1, 0], [1.0, 0.5, 0.5, 2.0]),
               ([0, 1, 2, 1], [1.0, 1.0, 1.0, 2.0]), ([0, -1, -2], [1.5, 0.5, 2.0]), ([0, 0, 1], [1.0, 1.0, 2.0])]


def ninni(rng, skor, aralik, bolumler, yogunluk=0.8, kutu=False, vel=0.3):
    beat = 60.0 / skor.bpm
    lo, hi = aralik
    havuz = _penta_havuz(skor, (lo - 7, hi + 7))
    spc = _spc(skor)
    out = []
    ana = NINNI_HUCRE[int(rng.integers(len(NINNI_HUCRE)))]
    ikinci = NINNI_HUCRE[int(rng.integers(len(NINNI_HUCRE)))]
    for b in _bolum_listesi(skor, bolumler):
        t = b.t0 + beat * float(rng.choice([2, 3, 4]))
        while t < b.t1 - 10 * beat:
            if rng.random() > (0.30 + 0.7 * b.enerji) * yogunluk:               # a rest instead of a phrase
                t += beat * float(rng.choice([6, 8, 10])); continue
            akor = skor.akor_at(t)
            ort = [m for m in havuz if lo <= m <= hi and m % 12 in akor.pcs] or [m for m in havuz if lo <= m <= hi]
            bas = int(np.argmin([abs(m - (lo + hi) / 2 - float(rng.normal(0, 2.5))) for m in ort])) if ort else 0
            bas_p = ort[bas] if ort else (lo + hi) // 2
            i0 = min(range(len(havuz)), key=lambda i: abs(havuz[i] - bas_p))
            # ask, answer a degree lower, ask again, close
            fraz = [(ana, 0), (ana, -1), (ana, 0), (ikinci, -1)]
            tt = t
            for k, ((adim, rit), kayma) in enumerate(fraz):
                son_fraz = k == len(fraz) - 1
                cur = i0 + kayma
                for j, (st, r) in enumerate(zip(adim, rit)):
                    idx = int(np.clip(cur + st, 0, len(havuz) - 1))
                    pm = int(np.clip(havuz[idx], lo, hi))
                    rub = float(rng.normal(0, 0.012))
                    a = skor.akor_at(max(0.0, tt + rub))
                    if son_fraz and j == len(adim) - 1:                         # the close: a chord tone, held longer
                        pm = _akor_tonu(pm, a, lo, hi)
                        r = r * 1.6
                    else:
                        pm = beste.uydur(pm, a, spc)
                    v = float(np.clip(vel * (0.75 + 0.5 * b.enerji) * (1.0 if j == 0 else 0.86)
                                      * (1 + rng.normal(0, 0.05)), 0.08, 0.7))
                    out.append((max(0.0, tt + rub), pm, v, r * beat * 1.15))
                    if kutu and pm + 12 <= 100:                                  # the music box's echo
                        out.append((max(0.0, tt + rub + 0.04), pm + 12, v * 0.42, r * beat * 0.9))
                    tt += r * beat
                tt += beat * (0.5 if not son_fraz else 0.0)                     # a breath between the four
            t = tt + beat * float(rng.choice([4, 6, 8]))
    return out


# ---- euclid -----------------------------------------------------------------------------------------------------------
def euclid_desen(k, n, donus=0):
    """k pulses spread evenly over n steps (Bresenham form of Bjorklund's), turned by `donus` steps -> list of bools"""
    k = max(0, min(k, n))
    p = [int(np.floor((i + 1) * k / n) > np.floor(i * k / n)) for i in range(n)]
    d = donus % n
    return [bool(x) for x in (p[d:] + p[:d])]


def _arp_sirasi(rng, ton_sayisi, yon):
    """the order the chord's tones are visited in, one list of indices that is cycled"""
    idx = list(range(ton_sayisi))
    if yon == "asagi":
        return idx[::-1]
    if yon == "ic_dis":
        mid = ton_sayisi // 2
        out = [mid]
        for d in range(1, ton_sayisi):
            for s in ((mid + d), (mid - d)):
                if 0 <= s < ton_sayisi and s not in out:
                    out.append(s)
        return out
    if yon == "gezinti":                                                         # a walk by one tone, reflecting
        o, i, y = [], int(rng.integers(ton_sayisi)), 1
        for _ in range(16):
            o.append(i)
            if not 0 <= i + y < ton_sayisi:
                y = -y
            i += y if rng.random() < 0.8 else -y if 0 <= i - y < ton_sayisi else y
        return o
    return idx                                                                  # up


def euclid(rng, skor, aralik, bolumler, vel=0.3, adim=8, yon=None, adim_beat=1.0, yogunluk=1.0, ses_say=5):
    beat = 60.0 / skor.bpm
    step = beat * adim_beat
    lo, hi = aralik
    yon = yon or str(rng.choice(["yukari", "asagi", "ic_dis", "gezinti"]))
    vurus = int(rng.choice([3, 5] if adim <= 8 else [5, 7]))
    out = []
    for b in _bolum_listesi(skor, bolumler):
        donus = int(rng.integers(adim))                                          # each section turns the pattern
        pat = euclid_desen(vurus, adim, donus)
        akorlar = [a for a in skor.akorlar if a.t1 > b.t0 and a.t0 < b.t1]
        for a in akorlar:
            tonlar = sorted({m for m in range(lo, hi + 1) if m % 12 in a.pcs})
            if len(tonlar) < 3:
                continue
            if len(tonlar) > ses_say:                                           # a pool of the chord's tones, the middle
                bas = max(0, (len(tonlar) - ses_say) // 2)
                tonlar = tonlar[bas:bas + ses_say]
            sira = _arp_sirasi(rng, len(tonlar), yon)
            t = max(a.t0, b.t0)
            e = min(a.t1, b.t1)
            n_adim = 0
            while t < e - 0.2:
                pulse = pat[n_adim % adim]
                if pulse:
                    if b.enerji < 0.3 and (n_adim // adim + n_adim) % 2 == 1:    # a quiet section drops alternate pulses
                        pass
                    elif rng.random() <= yogunluk:
                        m = tonlar[sira[(n_adim) % len(sira)]]
                        lean = 1.0 if n_adim % adim == 0 else 0.78
                        v = float(np.clip(vel * lean * (0.7 + 0.5 * b.enerji) * (1 + rng.normal(0, 0.05)), 0.06, 0.75))
                        out.append((max(a.t0, t + float(rng.normal(0, 0.008))), m, v, min(3.5 * step, a.t1 - t + 0.6)))
                t += step
                n_adim += 1
    return out


# ---- markov -----------------------------------------------------------------------------------------------------------
def _gecis_agirliklari(asagi_egilim=0.56):
    """P(next step in scale degrees): steps mostly, a little falling bias"""
    adimlar = np.array([-3, -2, -1, 0, 1, 2, 3])
    taban = np.array([0.04, 0.13, 0.30, 0.04, 0.27, 0.12, 0.03])
    w = taban.copy()
    w[adimlar < 0] *= asagi_egilim / 0.5
    w[adimlar > 0] *= (1 - asagi_egilim) / 0.5
    return adimlar, w / w.sum()


def markov(rng, skor, aralik, bolumler, yogunluk=0.7, penta=True, vel=0.3, asagi_egilim=0.56):
    beat = 60.0 / skor.bpm
    lo, hi = aralik
    havuz = _penta_havuz(skor, (lo, hi), penta)
    if len(havuz) < 5:
        return []
    spc = _spc(skor)
    adimlar, agirlik = _gecis_agirliklari(asagi_egilim)
    merkez = (len(havuz) - 1) / 2
    out = []
    son = int(merkez)
    for b in _bolum_listesi(skor, bolumler):
        t = b.t0 + beat * float(rng.choice([2, 4, 6]))
        while t < b.t1 - 6 * beat:
            if rng.random() > (0.25 + 0.75 * b.enerji) * yogunluk:
                t += beat * float(rng.choice([4, 6, 8])); continue
            n = int(rng.integers(3, 7))
            tt = t
            for j in range(n):
                # weights: the step table, times a pull toward the middle of the range
                cand = np.clip(son + adimlar, 0, len(havuz) - 1)
                pull = np.exp(-np.abs(cand - merkez) / max(2.0, len(havuz) / 3))
                w = agirlik * pull
                nxt = int(cand[int(rng.choice(len(adimlar), p=w / w.sum()))])
                jit = float(rng.normal(0, 0.012))
                a = skor.akor_at(max(0.0, tt + jit))
                r = float(rng.choice([1.0, 1.5, 2.0, 3.0], p=[.22, .18, .38, .22]))
                pm = havuz[nxt]
                if j == n - 1 or r >= 2.0:                                       # the long ones rest on chord tones
                    pm = _akor_tonu(pm, a, lo, hi)
                else:
                    pm = beste.uydur(pm, a, spc)
                if j == n - 1:
                    r *= 1.4
                v = float(np.clip(vel * (0.72 + 0.5 * b.enerji) * (1 + rng.normal(0, 0.06)), 0.07, 0.7))
                out.append((max(0.0, tt + jit), pm, v, r * beat * 1.2))
                son = int(np.argmin([abs(m - pm) for m in havuz]))
                tt += r * beat
            t = tt + beat * float(rng.choice([2, 3, 4, 6]))
    return out


# ---- faz --------------------------------------------------------------------------------------------------------------
def faz(rng, skor, aralik, bolumler, vel=0.28, adim_beat=1.0, kayma=0.035, yogunluk=0.9, ses_say=2):
    """one figure on `ses_say` voices; voice i loops every P * (1 + i * kayma) s, so it slips a whole step against the
    first every 1 / kayma loops. Voice 0 begins at the section's start, the others come in two loops later"""
    beat = 60.0 / skor.bpm
    step = beat * adim_beat
    lo, hi = aralik
    havuz = _penta_havuz(skor, aralik)
    if len(havuz) < 4:
        return []
    spc = _spc(skor)
    n_not = int(rng.integers(4, 7))
    kimlik = sorted(rng.choice(len(havuz), size=n_not, replace=False).tolist())
    fig = [havuz[i] for i in kimlik]
    if rng.random() < 0.5:                                                       # a figure that sings, not a scale
        fig = fig[::2] + fig[1::2]
    ofs = [0.0 if rng.random() < 0.7 else step for _ in fig]                    # a few notes a step late: a lilt
    P = (len(fig) + 1) * step                                                    # the figure and a step's rest
    out = []
    for v_i in range(ses_say):
        L = P * (1.0 + v_i * kayma)
        for b in _bolum_listesi(skor, bolumler):
            t = b.t0 + (0.0 if v_i == 0 else 2 * P)
            while t < b.t1 - 4.0:
                for k, (m, o) in enumerate(zip(fig, ofs)):
                    if rng.random() > yogunluk:
                        continue
                    tn = t + k * step * (L / P) + o * 0.0
                    if tn >= b.t1 - 1.0:
                        break
                    tn = max(0.0, tn + float(rng.normal(0, 0.006)))
                    a = skor.akor_at(tn)
                    pm = beste.uydur(m + (12 if v_i % 2 == 1 and m + 12 <= hi else 0), a, spc)
                    v = float(np.clip(vel * (0.7 + 0.5 * b.enerji) * (1 if k == 0 else 0.84) * (1 + rng.normal(0, 0.05)),
                                      0.06, 0.65))
                    out.append((tn, pm, v, 2.6 * step, v_i))
                t += L
    return sorted(out)


TIPLER = {"ninni": ninni, "euclid": euclid, "markov": markov, "faz": faz}


_IZINLI = {"ninni": ("yogunluk", "kutu", "vel"), "euclid": ("vel", "adim", "yon", "adim_beat", "yogunluk", "ses_say"),
           "markov": ("yogunluk", "penta", "vel", "asagi_egilim"),
           "faz": ("vel", "adim_beat", "kayma", "yogunluk", "ses_say")}


def yaz(tip, rng, skor, ayar, bol):
    """the dispatcher beste.yaz calls: the style's part settings -> the writer's keyword arguments"""
    kw = {k: ayar[k] for k in _IZINLI[tip] if k in ayar}
    return TIPLER[tip](rng, skor, ayar["aralik"], bol, **kw)
