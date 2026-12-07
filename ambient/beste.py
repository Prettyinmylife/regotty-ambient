"""The ambient composer (2026-10-23): a piece written by music-theory rules from a seed -- no model, no data, nothing
learned; the same seed writes the same piece.
  harmony   a progression from a hand-picked set per mode (Ionian, Lydian, Mixolydian, Dorian, Aeolian) with colour
            tones (add9, maj7, m9, 6/9, sus2); every voicing led from the last one (fewest semitones moved, common
            tones held), no second under C4, no minor second anywhere, the 3rd and a colour tone always in
  form      intro, A, B, A', C, outro scaled to the length (longer pieces cycle B / A' / C); an energy per section
            opens and closes the layers
  melody    phrases of 3-7 notes over a chord or two: steps mostly, a leap turns back, chord tones on the strong
            beats, a phrase ends long on the chord's 3rd / 5th / 9th; two motifs come back transposed and varied
  loops     Music for Airports: short bell figures on loops of incommensurate lengths so they never line up the
            same way twice, each note moved to the nearest tone that fits the chord sounding then
  beacon    (lost in space) one short figure called again and again into the silence, drifting a note at a time
  loop form (dreamscape) one 4-chord loop unbroken from the first second to the last, the sections whole turns of
            it; a pulse of eighths through the chords; a hook written once and heard on every turn
  time      a felt pulse (50-70 BPM) with rubato: a few ms early / late, phrase ends broadened
Output: a Skor (chords, sections, notes per part, gain automation per part) for uretici.py to play.
"""
import itertools
from dataclasses import dataclass, field

import numpy as np

KALIP = {  # chord qualities: intervals from the root
    "add9": (0, 4, 7, 14), "maj7": (0, 4, 7, 11), "maj9": (0, 4, 7, 11, 14), "69": (0, 4, 7, 9, 14),
    "maj7#11": (0, 4, 7, 11, 18), "sus2": (0, 2, 7), "sus4": (0, 5, 7), "maj": (0, 4, 7),
    "m7": (0, 3, 7, 10), "m9": (0, 3, 7, 10, 14), "madd9": (0, 3, 7, 14), "m11": (0, 3, 7, 10, 14, 17), "min": (0, 3, 7),
    "7sus4": (0, 5, 7, 10), "9": (0, 4, 7, 10, 14),                            # lo-fi's dominant colours
}
OLCEK = {
    "ionian": (0, 2, 4, 5, 7, 9, 11), "lydian": (0, 2, 4, 6, 7, 9, 11), "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10), "aeolian": (0, 2, 3, 5, 7, 8, 10),
}
PENTA = {"ionian": (0, 2, 4, 7, 9), "lydian": (0, 2, 4, 7, 11), "mixolydian": (0, 2, 4, 7, 9),
         "dorian": (0, 3, 5, 7, 10), "aeolian": (0, 3, 5, 7, 10)}
# progressions: (root above the tonic, quality); hand-picked for a calm, open sound
DIZI = {
    "ionian": [[(0, "add9"), (9, "m7"), (5, "maj7"), (0, "add9")],
               [(0, "maj9"), (5, "maj7#11"), (9, "m9"), (7, "sus2")],
               [(5, "maj9"), (0, "add9"), (7, "sus4"), (9, "m7")],
               [(0, "add9"), (4, "m7"), (5, "maj7"), (5, "maj7#11")],
               [(9, "m9"), (5, "maj7"), (0, "add9"), (7, "69")],
               [(0, "maj7"), (2, "m9"), (5, "maj9"), (0, "maj7")]],
    "lydian": [[(0, "maj7"), (2, "add9"), (0, "maj7"), (2, "add9")],
               [(0, "maj9"), (2, "maj"), (4, "m7"), (2, "add9")],
               [(0, "maj7#11"), (7, "add9"), (2, "add9"), (0, "maj9")],
               [(0, "69"), (11, "m7"), (2, "add9"), (0, "maj7")]],
    "mixolydian": [[(0, "add9"), (10, "add9"), (5, "add9"), (0, "add9")],
                   [(0, "sus2"), (10, "maj7"), (5, "add9"), (7, "m7")]],
    "dorian": [[(0, "m9"), (5, "add9"), (0, "m9"), (5, "add9")],
               [(0, "m7"), (3, "maj7"), (5, "add9"), (0, "m9")],
               [(0, "m11"), (10, "add9"), (5, "add9"), (0, "m9")]],
    "aeolian": [[(0, "m9"), (8, "maj7"), (3, "maj9"), (10, "add9")],
                [(0, "madd9"), (5, "m7"), (8, "maj7"), (10, "sus2")],
                [(8, "maj7"), (10, "add9"), (0, "m9"), (0, "m9")],
                [(0, "m9"), (8, "maj7#11"), (3, "add9"), (5, "m9")]],
}
# generated progressions: a walk over the mode's chords (root above the tonic -> next root: weight), common practice
# tilted toward the calm moves (plagal, deceptive, by thirds, the modal bVII / II), each chord a colour from RENK --
# every colour checked to stay in the mode (Aeolian v takes no 9th: it would be the scale's b9)
YURUYUS = {
    "ionian": {0: {5: 3, 9: 3, 7: 1.5, 2: 1.5, 4: 1}, 2: {7: 2, 5: 1.5, 9: 1, 0: 1}, 4: {9: 2.5, 5: 2, 0: 1},
               5: {0: 3, 7: 2, 9: 1.5, 2: 1}, 7: {9: 2.5, 0: 2, 5: 1.5}, 9: {5: 3, 2: 1.5, 7: 1.5, 4: 1, 0: 1}},
    "lydian": {0: {2: 3, 7: 2, 9: 1.5, 4: 1}, 2: {0: 3, 4: 1.5, 9: 1}, 4: {2: 2, 9: 1.5, 0: 1},
               7: {2: 2, 0: 2, 9: 1}, 9: {2: 2, 7: 1.5, 0: 1.5}, 11: {2: 2, 0: 1}},
    "mixolydian": {0: {10: 3, 5: 2.5, 7: 1.5, 2: 1}, 2: {10: 1.5, 5: 1.5, 0: 1}, 5: {0: 2.5, 10: 2, 7: 1},
                   7: {5: 2, 10: 1.5, 0: 1.5}, 10: {5: 2.5, 0: 2.5, 7: 1}},
    "dorian": {0: {5: 3, 10: 2.5, 3: 2, 7: 1}, 2: {5: 1.5, 0: 1.5}, 3: {5: 2.5, 10: 1.5, 0: 1.5},
               5: {0: 3, 3: 1.5, 10: 1.5, 2: 1}, 7: {0: 1.5, 3: 1.5, 5: 1}, 10: {0: 2.5, 5: 2, 3: 1}},
    "aeolian": {0: {8: 3, 3: 2, 5: 2, 10: 1.5}, 3: {8: 2, 10: 2, 5: 1.5, 0: 1}, 5: {8: 2, 0: 2, 10: 1.5, 7: 1},
                7: {0: 2, 8: 1.5}, 8: {10: 2.5, 3: 2, 5: 1.5, 0: 1.5}, 10: {0: 2.5, 8: 1.5, 3: 1.5}},
}
RENK = {
    "ionian": {0: ["add9", "maj7", "maj9", "69"], 2: ["m7", "m9"], 4: ["m7"], 5: ["maj7", "maj9", "maj7#11", "add9"],
               7: ["sus2", "sus4", "add9", "69"], 9: ["m7", "m9", "madd9", "m11"]},
    "lydian": {0: ["maj7", "maj9", "maj7#11", "69"], 2: ["add9", "maj"], 4: ["m7"], 7: ["add9", "maj7"],
               9: ["m7", "m9"], 11: ["m7"]},
    "mixolydian": {0: ["add9", "sus2"], 2: ["m7", "m9"], 5: ["add9", "maj7"], 7: ["m7", "m9"], 10: ["add9", "maj7"]},
    "dorian": {0: ["m9", "m7", "m11"], 2: ["m7"], 3: ["maj7", "add9"], 5: ["add9", "maj"], 7: ["m7", "m9"],
               10: ["add9", "maj7"]},
    "aeolian": {0: ["m9", "madd9", "m7"], 3: ["maj7", "maj9", "add9"], 5: ["m7", "m9"], 7: ["m7"],
                8: ["maj7", "maj7#11"], 10: ["add9", "sus2"]},
}


# how often a piece's progressions are walked rather than hand-picked: Sakin Piyano seeds 23 / 31 / 47, 3 min, all
# hand-picked vs all walked: PQ 7.69 vs 7.69, CE 7.07 vs 7.12 -- as good, and far more of them
URET = 0.5


def dizi_uret(rng, mod, n=4):
    """a 4-chord loop walked over YURUYUS: starts on the tonic most often, never repeats a chord next to itself,
    and its last chord leads back to its first"""
    G = YURUYUS[mod]
    for _ in range(100):
        roots = [0 if rng.random() < 0.6 else int(rng.choice(list(G)))]
        while len(roots) < n:
            nx = G[roots[-1]]
            ks = list(nx); w = np.array([nx[k] for k in ks], float)
            roots.append(int(rng.choice(ks, p=w / w.sum())))
        if roots[0] in G[roots[-1]] and len(set(roots)) >= 3:
            return [(r, str(rng.choice(RENK[mod][r]))) for r in roots]
    return DIZI[mod][0]


# lo-fi: jazz's turnarounds softened (ii-V-I-vi, IV-iii-ii-I, Dorian's i-IV9)
DIZI_LOFI = {
    "ionian": [[(2, "m9"), (7, "7sus4"), (0, "maj9"), (9, "m7")], [(5, "maj9"), (4, "m7"), (2, "m9"), (0, "maj9")],
               [(9, "m9"), (2, "m9"), (7, "7sus4"), (0, "maj7")], [(0, "maj9"), (5, "maj9"), (4, "m7"), (9, "m9")]],
    "dorian": [[(0, "m9"), (5, "9"), (0, "m9"), (5, "9")], [(0, "m9"), (3, "maj7"), (5, "9"), (10, "maj7")],
               [(5, "9"), (3, "maj7"), (0, "m9"), (10, "add9")]],
}


# lost in space: the home key drifts -- borrowed bVI / bIII and the Lydian II between the mode's own chords, no
# dominant anywhere (nothing pulls home); the borrowed chords' tones snap the melody and loops to them (uydur)
DIZI_KAYIP = {
    "lydian": [[(0, "maj7#11"), (8, "maj7"), (0, "maj9"), (8, "maj7#11")], [(0, "maj9"), (2, "add9"), (11, "m7"), (8, "maj7")],
               [(0, "69"), (4, "sus2"), (9, "m9"), (2, "add9")], [(0, "maj7"), (7, "add9"), (3, "maj7"), (2, "add9")]],
    "ionian": [[(0, "add9"), (8, "maj7"), (5, "maj9"), (0, "add9")], [(0, "maj9"), (3, "maj7"), (5, "add9"), (8, "maj7#11")],
               [(0, "maj7"), (4, "m7"), (8, "maj7"), (7, "sus2")], [(9, "m9"), (5, "maj7#11"), (0, "add9"), (8, "maj7")]],
    "aeolian": [[(0, "madd9"), (5, "m9"), (8, "maj7#11"), (0, "m9")], [(0, "m9"), (3, "maj9"), (8, "maj7#11"), (5, "add9")],
                [(0, "m11"), (10, "add9"), (8, "maj7"), (7, "sus4")]],
    "dorian": [[(0, "m9"), (5, "add9"), (3, "maj7#11"), (10, "add9")], [(0, "m11"), (8, "maj7"), (5, "add9"), (0, "m9")],
               [(0, "m9"), (2, "m7"), (3, "maj9"), (5, "add9")]],
}


# the last chords: a plagal close, borrowed iv in major (IV -> iv -> I), a Picardy third in minor
SON = {"ionian": [(5, "maj7"), (5, "madd9"), (0, "add9")], "lydian": [(2, "add9"), (0, "maj9")],
       "mixolydian": [(10, "add9"), (0, "add9")], "dorian": [(5, "add9"), (0, "m9")],
       "aeolian": [(8, "maj7"), (5, "m9"), (0, "madd9")]}
# lost in space closes from the borrowed bVI (or IV in Dorian): home is reached sideways
SON_KAYIP = {"ionian": [(8, "maj7"), (0, "maj9")], "lydian": [(8, "maj7"), (0, "maj7#11")],
             "aeolian": [(8, "maj7"), (0, "madd9")], "dorian": [(5, "add9"), (0, "m9")]}
# dreamscape (the emotional / nostalgic ambient of the YouTube channel dreamscape..): one 4-chord loop under the
# whole piece, minor-leaning -- 15 of that channel's tracks measured (medians in data/referans_ruya.json):
# the harmony repeats every 12-23 s (chroma self-similarity 0.89), a chord every ~5 s, 10 of 15 in minor
DIZI_RUYA = {
    "aeolian": [[(0, "m9"), (8, "maj7"), (3, "maj9"), (10, "add9")],           # i VI III VII
                [(8, "maj7"), (10, "add9"), (0, "m9"), (0, "m7")],             # VI VII i i
                [(0, "madd9"), (5, "m7"), (8, "maj7"), (10, "sus2")],          # i iv VI VII
                [(8, "maj9"), (3, "add9"), (10, "add9"), (0, "m9")],           # VI III VII i
                [(0, "m9"), (3, "maj7"), (8, "maj7#11"), (5, "m9")]],          # i III VI iv
    "dorian": [[(0, "m9"), (5, "add9"), (3, "maj7"), (10, "add9")],            # i IV III VII
               [(0, "m11"), (10, "add9"), (5, "add9"), (0, "m9")],
               [(3, "maj9"), (5, "add9"), (0, "m9"), (10, "add9")]],
    "ionian": [[(5, "maj7"), (0, "add9"), (7, "add9"), (9, "m7")],             # IV I V vi
               [(0, "add9"), (7, "sus2"), (9, "m9"), (5, "maj7")],             # I V vi IV
               [(9, "m9"), (5, "maj7"), (0, "add9"), (7, "sus4")]],            # vi IV I V
    "lydian": [[(0, "maj7"), (2, "add9"), (9, "m9"), (7, "add9")],
               [(0, "maj9"), (2, "add9"), (4, "m7"), (2, "add9")]],
}
# a style's own set of progressions and closing chords (TARZLAR's "dizi")
KUMELER = {"lofi": (DIZI_LOFI, None), "kayip": (DIZI_KAYIP, SON_KAYIP), "ruya": (DIZI_RUYA, None)}
NOTA = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
# a layer's gain at its threshold energy, re 1 at energy 1: how far the quiet sections step back (0.35 = -9 dB)
EGIM = 0.35


@dataclass
class Akor:
    t0: float; t1: float; kok: int; kalite: str
    pcs: tuple = ()
    ses: list = field(default_factory=list)     # the pad voicing (MIDI)
    bas: int = 36


@dataclass
class Bolum:
    ad: str; t0: float; t1: float; enerji: float


@dataclass
class Skor:
    tonik: int; mod: str; bpm: float; sure: float
    akorlar: list = field(default_factory=list)
    bolumler: list = field(default_factory=list)
    partiler: dict = field(default_factory=dict)  # part -> [(t, midi, vel, dur)]
    otomasyon: dict = field(default_factory=dict)  # part -> [(t, gain 0-1)]

    def akor_at(self, t):
        for a in self.akorlar:
            if a.t0 <= t < a.t1:
                return a
        return self.akorlar[-1]

    def enerji_at(self, t):
        for b in self.bolumler:
            if b.t0 <= t < b.t1:
                return b.enerji
        return 0.0

    def ozet(self):
        return {"ton": f"{NOTA[self.tonik]} {self.mod}", "bpm": round(self.bpm, 1), "sure": round(self.sure, 1),
                "bolumler": [(b.ad, round(b.t0, 1), round(b.t1, 1), b.enerji) for b in self.bolumler],
                "akorlar": [f"{NOTA[a.kok]}{a.kalite}" for a in self.akorlar],
                "notalar": {k: len(v) for k, v in self.partiler.items()}}


def pcs_of(kok, kalite):
    return tuple(sorted({(kok + i) % 12 for i in KALIP[kalite]}))


def ucuncu(kok, kalite):
    k = KALIP[kalite]
    return (kok + (4 if 4 in k else 3 if 3 in k else 2 if 2 in k else 5)) % 12


def ses_ver(pcs, kok, kalite, onceki, alt, ust, k):
    """k notes of the chord in [alt, ust], led from `onceki`: fewest semitones moved, common tones held; no minor
    second, no second or third under C4 too close (>= 3 semitones apart there, >= 5 under G3), the 3rd in, a colour
    tone in when the chord has one, at most one pitch class doubled"""
    adays = [m for m in range(alt, ust + 1) if m % 12 in pcs]
    third = ucuncu(kok, kalite)
    renk = {(kok + i) % 12 for i in KALIP[kalite] if i % 12 not in (0, 7) and (kok + i) % 12 != third}
    best, bs = None, 1e9
    for c in itertools.combinations(adays, k):
        pcl = [m % 12 for m in c]
        if len(set(pcl)) < k - 1 or third not in pcl or (renk and not renk & set(pcl)):
            continue
        ok = True
        for a, b in zip(c, c[1:]):
            d = b - a
            if d == 1 or (a < 60 and d < 3) or (a < 55 and d < 5) or d > 9:
                ok = False; break
        if not ok:
            continue
        if onceki:
            o = sorted(onceki)
            if len(o) == k:
                cost = sum(abs(x - y) for x, y in zip(c, o))
            else:
                cost = sum(min(abs(x - y) for y in o) for x in c)
            cost += 1.5 * max(0, abs(c[-1] - o[-1]) - 4)                       # the top voice sings: small steps
        else:
            cost = abs(np.mean(c) - (alt + ust) / 2) * 0.5
        cost += 0.3 * abs((c[-1] - c[0]) - 16) + (2.0 if pcl[-1] == kok % 12 else 0.0)
        if cost < bs:
            bs, best = cost, list(c)
    if best is None:                                                            # a relaxed fallback: chord tones spread
        best = sorted({min((m for m in adays if m % 12 == p), default=alt) for p in pcs})[:k]
    return best


def akorlari_yaz(rng, mod, tonik, plan, bar_s, p_uret=0.0, kume=None, son=None, tek=False):
    """chords over the sections: each section a progression (A the base, B / C a second one), chord lengths in bars;
    each of the two is a hand-picked one or, with probability p_uret, one walked by dizi_uret; `kume` another set of
    hand-picked ones (DIZI_LOFI), `son` other closing chords (SON_KAYIP); `tek` (the loop form): the base progression
    alone, unbroken from the first second to the last, the close included -- the loop fades, it never cadences"""
    diziler = (kume or DIZI)[mod]
    ana = diziler[int(rng.integers(len(diziler)))]
    ikinci = [d for d in diziler if d is not ana]
    ikinci = ikinci[int(rng.integers(len(ikinci)))] if ikinci else ana
    if rng.random() < p_uret:
        ana = dizi_uret(rng, mod)
    if rng.random() < p_uret:
        ikinci = dizi_uret(rng, mod)
    out = []
    if tek:
        t, i, son_t = 0.0, 0, plan[-1]["t1"]
        while t < son_t - 1e-6:
            t1 = min(son_t, t + plan[0]["akor_bar"] * bar_s)
            kok, kal = ana[i % len(ana)]
            out.append(Akor(t, t1, (tonik + kok) % 12, kal, pcs_of((tonik + kok) % 12, kal)))
            t, i = t1, i + 1
        plan = []
    for b in plan:
        if b["ad"] == "giris":
            seq = [ana[0]]
        elif b["ad"] == "kapanis":
            seq = (son or SON)[mod]
        elif b["ad"] in ("B", "C"):
            seq = ikinci
        else:
            seq = ana
        t, i = b["t0"], 0
        while t < b["t1"] - 1e-6:
            bars = b["akor_bar"]
            if b["ad"] == "kapanis" and i == len(seq) - 1:                     # the final chord rings to the end
                t1 = b["t1"]
            else:
                t1 = min(b["t1"], t + bars * bar_s)
            kok, kal = seq[i % len(seq)]
            out.append(Akor(t, t1, (tonik + kok) % 12, kal, pcs_of((tonik + kok) % 12, kal)))
            t, i = t1, i + 1
            if b["ad"] == "kapanis" and i >= len(seq):
                break
    # merge repeats of the same chord (an intro's single chord, a progression's last = next first)
    m = [out[0]]
    for a in out[1:]:
        if a.kok == m[-1].kok and a.kalite == m[-1].kalite:
            m[-1].t1 = a.t1
        else:
            m.append(a)
    return m


def plan_yap(sure, bar_s, tarz):
    """sections with energies, scaled to `sure` seconds; chords last 1-4 bars by style and section"""
    cb = tarz.get("akor_bar", 2)
    tpl = [("giris", 0.10, 0.20), ("A", 0.18, 0.45), ("B", 0.18, 0.65), ("A2", 0.14, 0.40), ("C", 0.20, 0.75),
           ("kapanis", 0.20, 0.25)]
    if sure < 10 * bar_s * cb:                                                  # under ten chords: one arc, faster chords
        cb = max(1, cb // 2)
        tpl = [("giris", 0.14, 0.20), ("A", 0.33, 0.50), ("C", 0.33, 0.72), ("kapanis", 0.20, 0.25)]
    if sure > 420:                                                              # long pieces cycle the middle
        n = max(1, int(round((sure - 180) / 240)))
        mid = [("A", 0.45), ("B", 0.62), ("A2", 0.40), ("C", 0.72)] * n
        w = (1.0 - 0.06 - 0.08) / len(mid)
        tpl = [("giris", 0.06, 0.20)] + [(a, w, e * (1.0 if j % 2 == 0 else 0.92)) for j, (a, e) in enumerate(mid)] + \
              [("kapanis", 0.08, 0.25)]
    tpl = [(a, w, e * tarz.get("enerji", 1.0)) for a, w, e in tpl]
    unit = bar_s * cb                                                           # sections end on a chord change
    # the close needs three chords whatever its share: set it aside first and spread the rest over the others (with
    # 38 s chords a 30-minute meditation came out 37.6 minutes when the close only took what was left)
    kapanis = max(tpl[-1][1] * sure, 3 * unit)
    wsum = sum(w for _, w, _ in tpl[:-1])
    plan, t, hedef = [], 0.0, 0.0
    for j, (ad, w, e) in enumerate(tpl):
        hedef += w / wsum * (sure - kapanis) if ad != "kapanis" else 0.0       # rounded cumulatively: the error
        L = max(unit, round(hedef / unit) * unit - t) if ad != "kapanis" else max(sure - t, 3 * unit)   # never adds up
        plan.append({"ad": ad, "t0": t, "t1": t + L, "enerji": round(min(1.0, e), 3),
                     "akor_bar": cb * (2 if ad in ("giris",) else 1)})
        t += L
    return plan


def plan_dongu(sure, bar_s, tarz, n_akor=4):
    """the loop form (dreamscape): the piece in whole turns of the loop (n_akor chords of akor_bar bars each) -- the
    intro one turn with the pads alone and closed, the body building A -> B -> (a breakdown, the pulse out) -> C, the
    close one turn fading out. Sections start on the loop's first chord, so the loop runs unbroken. The 15 measured
    tracks: 18 s to reach the body (6 LU under it before), a plateau, 13 s of fade; LRA 12"""
    cb = tarz.get("akor_bar", 2)
    L = n_akor * cb * bar_s
    n = max(4, int(round(sure / L)))
    m = n - 2
    C = max(1, int(round(m * 0.4)))
    A = max(1, int(round(m * 0.3)))
    kir = 1 if m - A - C >= 2 else 0
    B = m - A - C - kir
    # energies: a quiet intro, then a plateau (the references sit within 0.5 LU of their top through the middle
    # half), a breakdown before the climax, and a close that keeps the loop going while it fades
    seq = [("giris", 1, 0.15), ("A", A, 0.78)] + ([("B", B, 0.88)] if B > 0 else []) + \
          ([("A2", kir, 0.35)] if kir else []) + [("C", C, 1.0), ("kapanis", 1, 0.6)]
    plan, t = [], 0.0
    for ad, k, e in seq:
        plan.append({"ad": ad, "t0": t, "t1": t + k * L, "enerji": round(min(1.0, e * tarz.get("enerji", 1.0)), 3),
                     "akor_bar": cb})
        t += k * L
    return plan


def uydur(p, akor, olcek_pcs):
    """a melody / loop note moved to the nearest tone that fits the chord: a chord tone or a scale tone with no chord
    tone a semitone away"""
    def iyi(m):
        pc = m % 12
        if pc in akor.pcs:
            return True
        return pc in olcek_pcs and all(min((pc - c) % 12, (c - pc) % 12) != 1 for c in akor.pcs)
    for d in (0, 1, -1, 2, -2, 3, -3):
        if iyi(p + d):
            return p + d
    return p


def melodi(rng, skor, olcek, aralik, bolumler, yogunluk=1.0, motif_say=3, oktav=False):
    """the lead: phrases over the sections named in `bolumler`, density by the section's energy"""
    beat = 60.0 / skor.bpm
    lo, hi = aralik
    scale = [m for m in range(lo - 12, hi + 13) if (m - skor.tonik) % 12 in olcek]
    spc = {(skor.tonik + s) % 12 for s in olcek}
    notes, motifs, son = [], [], int(np.mean(aralik))
    for b in skor.bolumler:
        if b.ad not in bolumler:
            continue
        t = b.t0 + beat * float(rng.choice([0, 1, 2]))
        while t < b.t1 - 4 * beat:
            akor = skor.akor_at(t)
            # rest or play: the quieter the section, the longer the silences between phrases
            if rng.random() > (0.35 + 0.6 * b.enerji) * yogunluk:
                t += beat * float(rng.choice([4, 6, 8])); continue
            if motifs and rng.random() < 0.45:                                  # a motif comes back, varied
                iv, rit = motifs[int(rng.integers(len(motifs)))]
                iv = [x + int(rng.choice([0, 0, 0, 1, -1])) for x in iv]; rit = list(rit)
                r = rng.random()
                if r < 0.15:                                                    # its contour turned upside down
                    iv = [-x for x in iv]
                elif r < 0.45 and len(rit) >= 2:                                # a long note split by a passing step
                    k = int(rng.integers(len(rit) - 1))
                    if rit[k] >= 2:
                        h = rit[k] // 2; st = int(np.sign(iv[k])) or 1
                        rit = rit[:k] + [h, rit[k] - h] + rit[k + 1:]
                        iv = iv[:k] + [st, iv[k] - st] + iv[k + 1:]
            else:
                n = int(rng.integers(3, 8))
                iv, cur = [], 0
                for _ in range(n - 1):
                    st = int(rng.choice([1, -1, 1, -1, 2, -2, 3, -3, 4], p=[.2, .2, .13, .13, .1, .1, .05, .05, .04]))
                    if iv and abs(iv[-1]) >= 3:                                 # a leap turns back by step
                        st = -int(np.sign(iv[-1]))
                    iv.append(st); cur += st
                rit = list(rng.choice([1, 1, 2, 2, 3, 4], size=n))
                rit[-1] = int(rng.choice([4, 6, 8]))
                if len(motifs) < motif_say:
                    motifs.append((iv, rit))
            # the first note: a chord tone near where the last phrase ended
            cands = [m for m in scale if m % 12 in akor.pcs and lo <= m <= hi]
            p = min(cands, key=lambda m: abs(m - son) + 0.3 * rng.random()) if cands else son
            idx = scale.index(min(scale, key=lambda m: abs(m - p)))
            seq = [idx]
            for st in iv:
                nxt = int(np.clip(seq[-1] + st, 0, len(scale) - 1))
                if not lo <= scale[nxt] <= hi:
                    nxt = int(np.clip(seq[-1] - st, 0, len(scale) - 1))
                seq.append(nxt)
            tt = t; L = len(seq)
            for j, (si, r) in enumerate(zip(seq, rit)):
                a = skor.akor_at(tt)
                pm = scale[si]
                strong = abs((tt - b.t0) / beat - round((tt - b.t0) / beat)) < 1e-6 and round((tt - b.t0) / beat) % 2 == 0
                if strong or j == L - 1:                                        # chord tones on strong beats / the end
                    ct = [m for m in range(pm - 4, pm + 5) if m % 12 in a.pcs]
                    if ct:
                        pm = min(ct, key=lambda m: abs(m - pm))
                pm = uydur(pm, a, spc)
                arch = 1.0 - abs(j - (L - 1) / 2) / max(1, L)                   # the phrase rises then falls
                vel = float(np.clip(0.30 + 0.25 * b.enerji + 0.12 * arch + rng.normal(0, 0.03), 0.12, 0.85))
                dur = r * beat * (1.25 if j == L - 1 else 1.0)
                rub = rng.normal(0, 0.012) + 0.03 * (j / max(1, L - 1)) ** 2    # broadened phrase end
                notes.append((max(0.0, tt + rub), pm, vel, dur))
                if oktav and b.enerji >= 0.7 and pm - 12 >= 52:                 # the climax in octaves
                    notes.append((max(0.0, tt + rub + 0.012), pm - 12, vel * 0.62, dur))
                tt += r * beat
            son = notes[-1][1]
            t = tt + beat * float(rng.choice([2, 3, 4, 6]))
    return notes


def bagla(notes, ust=0.45):
    """held notes as a player holds them: a pitch the next chord keeps is tied over (one note, no new attack), and
    every other note lasts `ust` s into the next chord so the change is legato, not a dip between two envelopes"""
    acik = {}                                                                   # pitch -> index of the note holding it
    out = []
    for t, p, v, d in sorted(notes):
        i = acik.get(p)
        if i is not None and abs(out[i][0] + out[i][3] - t) < 0.12:             # the same pitch carries on
            a0, _, v0, d0 = out[i]
            out[i] = (a0, p, v0, t + d - a0)
            continue
        acik[p] = len(out)
        out.append((t, p, v, d))
    son = max((t + d for t, _, _, d in out), default=0.0)
    return [(t, p, v, d + (ust if t + d < son - 0.1 else 0.0)) for t, p, v, d in out]


def pad_notalari(skor, aralik, k, vel, rng=None):
    """the chord voicings held, led chord to chord, common tones tied"""
    out, onceki = [], None
    for a in skor.akorlar:
        ses = ses_ver(a.pcs, a.kok, a.kalite, onceki, aralik[0], aralik[1], k)
        onceki = ses
        for m in ses:
            out.append((a.t0, m, vel, a.t1 - a.t0))
    out = bagla(out)
    if rng is not None:                                                         # a section never moves as one bow
        out = [(t + abs(rng.normal(0, 0.03)), p, v, d) for t, p, v, d in out]
    return out


def karsi(rng, skor, aralik, bolumler, vel=0.4):
    """an inner voice in long notes under the melody: a chord's 3rd (or 7th / 9th / 5th, never the root) nearest the
    last note, held through the chord, now and then stepping to a passing tone halfway -- the line a horn or a cello
    section sings in a film score"""
    spc = {(skor.tonik + s) % 12 for s in OLCEK[skor.mod]}
    out, son = [], int(np.mean(aralik))
    for a in skor.akorlar:
        b = next((x for x in skor.bolumler if x.t0 <= a.t0 < x.t1), None)
        if b is None or b.ad not in bolumler:
            continue
        third = ucuncu(a.kok, a.kalite)
        cands = [m for m in range(aralik[0], aralik[1] + 1) if m % 12 in a.pcs and m % 12 != a.kok % 12]
        if not cands:
            continue
        p = min(cands, key=lambda m: abs(m - son) + (0.0 if m % 12 == third else 1.5) + 0.3 * rng.random())
        L = a.t1 - a.t0
        if L > 6 and rng.random() < 0.4:
            q = uydur(p + int(rng.choice([1, 2, -1, -2])), a, spc)
            out += [(a.t0, p, vel, L / 2), (a.t0 + L / 2, q, vel * 0.9, L / 2)]; son = q
        else:
            out.append((a.t0, p, vel, L)); son = p
    return bagla(out, ust=0.3)


def bas_notalari(skor, aralik, vel, besli=False):
    out = []
    for a in skor.akorlar:
        m = aralik[0] + (a.kok - aralik[0]) % 12
        out.append((a.t0, m, vel, a.t1 - a.t0))
        if besli and m + 7 <= aralik[1] + 7:
            out.append((a.t0 + 0.05, m + 7, vel * 0.7, a.t1 - a.t0))
    return bagla(out)


def sol_el(rng, skor, bolumler, vel=0.3):
    """the piano's left hand at each chord: the bass an octave low, then the voicing rolled or broken slowly"""
    beat = 60.0 / skor.bpm; out = []
    for a in skor.akorlar:
        b = next((x for x in skor.bolumler if x.t0 <= a.t0 < x.t1), None)
        if b is None or b.ad not in bolumler:
            continue
        bas = 36 + (a.kok - 36) % 12
        if bas > 43:
            bas -= 12
        L = a.t1 - a.t0
        out.append((a.t0, bas, vel * 0.9, L))
        ses = ses_ver(a.pcs, a.kok, a.kalite, None, 48, 67, 3)
        if rng.random() < 0.5:                                                  # rolled
            for j, m in enumerate(ses):
                out.append((a.t0 + 0.05 + 0.07 * j + abs(rng.normal(0, 0.01)), m, vel * (0.75 - 0.05 * j), L))
        else:                                                                   # broken: eighths / quarters up
            step = beat * float(rng.choice([0.5, 1.0]))
            for j, m in enumerate(ses):
                out.append((a.t0 + step * (j + 1) + rng.normal(0, 0.01), m, vel * 0.7, L - step * (j + 1)))
    return out


# the solo piano's left-hand figures, one bar each: indices into the spread chord low -> high (root, fifth, octave,
# tenth, twelfth or ninth), None a rest; the second number is the subdivisions of a beat (2 eighths, 3 triplets)
DESENLER = {
    "dalga": ([0, 1, 2, 3, 4, 3, 2, 1], 2),                                    # up and back down
    "acilan": ([0, 2, 1, 3, 2, 4, 3, 2], 2),                                   # a broken chord unfolding upward
    "yuruyen": ([0, 2, 1, 2, 3, 2, 1, 2], 2),                                  # the bass, then a rocking inner figure
    "seyrek": ([0, None, 2, 3, None, 4, 2, None], 2),                          # room between the notes
    "uclu": ([0, 1, 2, 3, 2, 1, 0, 1, 2, 4, 2, 1], 3),                         # triplets: a lilting twelve to the bar
}
# two-bar phrase rhythms in beats; the long notes close the phrase
RITIMLER = [[1, 1, 2, 2, 2], [1.5, 0.5, 1, 1, 4], [2, 1, 1, 3, 1], [1, 1, 1, 1, 4], [0.5, 0.5, 1, 2, 2, 2],
            [1, 0.5, 0.5, 2, 4], [3, 1, 2, 2], [1, 1, 2, 4]]


def sol_yayilim(rng, a):
    """the left hand's spread chord: the root low (C2-B2), its fifth (the 4th of a sus4), the octave, the tenth, and
    the twelfth or -- half the time, when the chord has one -- its ninth on top; never above F#4, under the melody"""
    kok = 36 + (a.kok - 36) % 12                                                # C2-B2: lower muddied the low mids
    pcs = set(a.pcs)
    besli = kok + (7 if (a.kok + 7) % 12 in pcs else 5 if (a.kok + 5) % 12 in pcs else 7)
    onlu = kok + 12 + (ucuncu(a.kok, a.kalite) - a.kok) % 12
    tepe = kok + 14 if (a.kok + 2) % 12 in pcs and rng.random() < 0.5 else besli + 12
    return [kok, besli, kok + 12, onlu, tepe]


def arpej(rng, skor, bolumler, vel=0.3, desen=None):
    """the solo piano's left hand: one figure for the piece (DESENLER) through every bar of every chord, each note
    ringing to the chord's end (the pedal held through it); the downbeat leans, the half bar a little; in a quiet
    section every other note drops out; the last chord is a single slow roll"""
    beat = 60.0 / skor.bpm
    fig, alt = DESENLER[desen or str(rng.choice(list(DESENLER)))]
    step = beat / alt
    out = []
    for i, a in enumerate(skor.akorlar):
        b = next((x for x in skor.bolumler if x.t0 <= a.t0 < x.t1), None)
        if b is None or b.ad not in bolumler:
            continue
        v = sol_yayilim(rng, a)
        if i == len(skor.akorlar) - 1:                                          # the close: one rolled chord
            for j, m in enumerate(v):
                out.append((a.t0 + 0.09 * j + abs(rng.normal(0, 0.01)), m, vel * (0.9 - 0.08 * j), a.t1 - a.t0))
            continue
        t_bar = a.t0
        while t_bar < a.t1 - 1e-3:
            for j, idx in enumerate(fig):
                t = t_bar + j * step
                if idx is None or t >= a.t1 - 1e-3:
                    continue
                if b.enerji < 0.3 and j % 2 == 1:
                    continue
                lean = 1.0 if j == 0 else 0.82 if j == len(fig) // 2 else 0.7
                vv = vel * lean * (0.85 + 0.3 * b.enerji) * (1 + rng.normal(0, 0.05))
                out.append((t + rng.normal(0, 0.008), v[idx], float(np.clip(vv, 0.05, 0.9)), a.t1 - t))
            t_bar += 4 * beat
    return out


def sarki(rng, skor, olcek, aralik, bolumler, oktav=True):
    """the solo piano's right hand, written like a song: two-bar phrases on the bar lines in the order A A' B A'' --
    a motif, its answer ending open (a 3rd / 5th), a contrasting phrase climbing to the high point, the motif again
    closing on the tonic; chord tones on the strong beats, steps between, a leap turned back; in a quiet section a
    phrase may stay out (breath), in the climax the melody doubles an octave down"""
    beat = 60.0 / skor.bpm; bar = 4 * beat
    lo, hi = aralik
    scale = [m for m in range(lo - 12, hi + 13) if (m - skor.tonik) % 12 in olcek]
    spc = {(skor.tonik + s) % 12 for s in olcek}
    out, son = [], int(np.mean(aralik))

    def kontur(n):
        iv = []
        for _ in range(n - 1):
            st = int(rng.choice([1, -1, 1, -1, 2, -2, 3, -3], p=[.22, .22, .14, .14, .1, .1, .04, .04]))
            if iv and abs(iv[-1]) >= 3:
                st = -int(np.sign(iv[-1]))
            iv.append(st)
        return iv

    for b in skor.bolumler:
        if b.ad not in bolumler:
            continue
        r1 = list(RITIMLER[int(rng.integers(len(RITIMLER)))]); c1 = kontur(len(r1))
        r2 = list(RITIMLER[int(rng.integers(len(RITIMLER)))]); c2 = [abs(x) if k < 2 else x for k, x in enumerate(kontur(len(r2)))]
        plan = [("A", r1, c1, "acik"), ("A2", r1, [x + int(rng.choice([0, 0, 1, -1])) for x in c1], "acik"),
                ("B", r2, c2, "acik"), ("A3", r1, c1, "kapali")]
        t, k = b.t0, 0
        while t + 2 * bar <= b.t1 + 1e-3:
            ad, rit, kon, kapanis = plan[k % 4]; k += 1
            if ad != "A" and rng.random() < (1 - b.enerji) * 0.35:
                t += 2 * bar; continue
            a0 = skor.akor_at(t + 0.01)
            hedef = son + (4 if ad == "B" else 0)
            cands = [m for m in scale if m % 12 in a0.pcs and lo <= m <= hi]
            p = min(cands, key=lambda m: abs(m - hedef) + 0.3 * rng.random()) if cands else son
            seq = [scale.index(min(scale, key=lambda m: abs(m - p)))]
            for st in kon:
                nx = int(np.clip(seq[-1] + st, 0, len(scale) - 1))
                if not lo <= scale[nx] <= hi:
                    nx = int(np.clip(seq[-1] - st, 0, len(scale) - 1))
                seq.append(nx)
            tt, L = t, len(seq)
            for j, (si, r) in enumerate(zip(seq, rit)):
                a = skor.akor_at(tt + 0.01)
                pm = scale[si]
                pos = (tt - t) / beat
                if j == L - 1:                                                  # the phrase's last note
                    if kapanis == "kapali":
                        want = [m for m in range(pm - 6, pm + 7) if m % 12 == skor.tonik % 12 and m % 12 in a.pcs] or \
                               [m for m in range(pm - 6, pm + 7) if m % 12 == a.kok % 12]
                    else:
                        want = [m for m in range(pm - 5, pm + 6) if m % 12 in a.pcs and m % 12 != a.kok % 12]
                    if want:
                        pm = min(want, key=lambda m: abs(m - pm))
                elif abs(pos - round(pos)) < 1e-6 and int(round(pos)) % 2 == 0:  # beats 1 and 3: a chord tone
                    ct = [m for m in range(pm - 4, pm + 5) if m % 12 in a.pcs]
                    if ct:
                        pm = min(ct, key=lambda m: abs(m - pm))
                pm = int(np.clip(uydur(pm, a, spc), lo, hi))
                arch = 1.0 - abs(j - (L - 1) / 2) / max(1, L)
                vel = 0.32 + 0.22 * b.enerji + 0.1 * arch + (0.06 if ad == "B" else 0.0) + rng.normal(0, 0.025)
                dur = r * beat * (1.4 if j == L - 1 else 1.05)
                rub = rng.normal(0, 0.01) + 0.04 * (j / max(1, L - 1)) ** 2   # the phrase end broadened
                out.append((max(0.0, tt + rub), pm, float(np.clip(vel, 0.12, 0.85)), dur))
                if oktav and b.enerji >= 0.7 and pm - 12 >= 55:
                    out.append((max(0.0, tt + rub + 0.012), pm - 12, float(np.clip(vel * 0.6, 0.1, 0.7)), dur))
                son = pm
                tt += r * beat
            t += 2 * bar
    return out


# drums for lo-fi, one bar on a grid of sixteenths: the kick figures of boom-bap, the backbeat on 2 and 4
KICKLER = [[0, 10], [0, 7, 10], [0, 3, 10], [0, 8, 11], [0, 10, 14], [0, 6, 10]]
KOMPLAR = [[(0, 2.0), (2.5, 1.5)], [(0, 1.5), (1.5, 0.5), (2, 2)], [(0, 3.5)], [(0, 1), (1.5, 1), (3, 1)]]


def davul(rng, skor, bolumler, swing=0.58):
    """lo-fi drums (GM numbers: 36 kick, 38 snare / rim, 42 closed hat): a kick figure per section (KICKLER), the
    backbeat with now and then a ghost note, eighth hats with the beats leaning, a sixteenth pickup here and there,
    every offbeat sixteenth late by the swing; the bar before a new section drops its kick (the turnaround); the
    kick times are kept on the score for the bass"""
    beat = 60.0 / skor.bpm; s16 = beat / 4; out, kick = [], []
    def zaman(t0, q):
        return t0 + q * s16 + ((2 * swing - 1) * s16 if q % 2 == 1 else 0.0) + rng.normal(0, 0.006)
    for b in skor.bolumler:
        if b.ad not in bolumler:
            continue
        kf = KICKLER[int(rng.integers(len(KICKLER)))]
        t0 = b.t0
        while t0 < b.t1 - 1e-3:
            son_bar = t0 + 4 * beat >= b.t1 - 1e-3
            for q in (kf if not son_bar else [0]):
                t = zaman(t0, q); kick.append(t)
                out.append((t, 36, float(np.clip((0.85 if q == 0 else 0.7) + rng.normal(0, 0.05), 0.3, 1.0)), 0.5))
            for q in (4, 12):
                out.append((zaman(t0, q), 38, float(np.clip(0.75 + rng.normal(0, 0.05), 0.3, 1.0)), 0.4))
            if rng.random() < 0.35:                                             # a ghost note
                out.append((zaman(t0, int(rng.choice([7, 9, 15]))), 38, 0.22 + 0.06 * rng.random(), 0.3))
            for q in range(0, 16, 2):
                v = 0.55 if q % 4 == 0 else 0.36
                out.append((zaman(t0, q), 42, float(np.clip(v + rng.normal(0, 0.04), 0.1, 0.8)), 0.2))
            if rng.random() < 0.25:
                out.append((zaman(t0, int(rng.choice([7, 11, 15]))), 42, 0.2, 0.15))
            t0 += 4 * beat
    skor.kick = sorted(kick)
    return out


def komp(rng, skor, bolumler, vel=0.42):
    """lo-fi keys comping: each bar's chord voiced close (led from the last), struck on a figure (KOMPLAR) that the
    section keeps; the offbeats swung late, now and then the next chord pushed in on the last eighth. A quiet
    section (no drums there: intro, breakdown, close) holds its chords instead -- staccato figures with nothing
    under them left gaps of near silence"""
    beat = 60.0 / skor.bpm; out, onceki = [], None
    for b in skor.bolumler:
        if b.ad not in bolumler:
            continue
        fig = KOMPLAR[int(rng.integers(len(KOMPLAR)))] if b.enerji >= 0.45 else [(0, 4.0)]
        for i, a in enumerate(skor.akorlar):
            if not (b.t0 <= a.t0 < b.t1):
                continue
            ses = ses_ver(a.pcs, a.kok, a.kalite, onceki, 53, 74, 4); onceki = ses
            nxt = skor.akorlar[i + 1] if i + 1 < len(skor.akorlar) else None
            t_bar = a.t0
            while t_bar < a.t1 - 1e-3:
                for j, (q, d) in enumerate(fig):
                    t = t_bar + q * beat + (0.1 * beat if (q * 2) % 2 == 1 else 0.0) + rng.normal(0, 0.008)
                    v = float(np.clip(vel * (1.0 if q == 0 else 0.85) + rng.normal(0, 0.04), 0.1, 0.9))
                    for m in ses:
                        out.append((t + abs(rng.normal(0, 0.006)), m, v, d * beat * 0.95))
                t_bar += 4 * beat
            if nxt is not None and rng.random() < 0.3:                           # the next chord pushed in early
                sn = ses_ver(nxt.pcs, nxt.kok, nxt.kalite, onceki, 53, 74, 4)
                for m in sn:
                    out.append((a.t1 - 0.5 * beat + 0.1 * beat, m, vel * 0.8, 0.5 * beat))
    return out


def bas_lofi(skor, aralik, vel=0.6):
    """the bass on the kick: the chord's root on every kick hit (davul() kept them), held to the next hit"""
    out = []
    ks = getattr(skor, "kick", [])
    for j, t in enumerate(ks):
        a = skor.akor_at(t + 0.02)
        m = aralik[0] + (a.kok - aralik[0]) % 12
        d = (ks[j + 1] - t) if j + 1 < len(ks) else 1.0
        out.append((t, m, vel, max(0.12, min(d, 2.0) * 0.9)))
    return out


def donguler(rng, skor, olcek, aralik, bolumler, n=4, periyot=(16.0, 33.0), dereceler=None):
    """Eno's loops: n short figures, each on its own loop length, snapped to the chord sounding; `dereceler` keeps
    them to those degrees above the tonic (singing bowls on the tonic and its fifth)"""
    pent = dereceler or PENTA[skor.mod]
    spc = {(skor.tonik + s) % 12 for s in OLCEK[skor.mod]}
    pool = [m for m in range(aralik[0], aralik[1] + 1) if (m - skor.tonik) % 12 in pent]
    lens = sorted(rng.uniform(*periyot, size=n))
    lens = [L + 0.37 * i for i, L in enumerate(lens)]                          # never a common multiple
    out = []
    act = [b for b in skor.bolumler if b.ad in bolumler]
    for i, L in enumerate(lens):
        k = int(rng.integers(1, 4))
        fig = [(float(rng.uniform(0, 2.5)), int(rng.choice(pool))) for _ in range(k)]
        t = float(rng.uniform(0, L))
        while t < skor.sure - 6:
            b = next((x for x in act if x.t0 <= t < x.t1), None)
            if b is not None:
                for dt, p in fig:
                    a = skor.akor_at(t + dt)
                    v = float(np.clip(0.2 + 0.35 * b.enerji + rng.normal(0, 0.04), 0.08, 0.7))
                    out.append((t + dt + rng.normal(0, 0.01), uydur(p, a, spc), v, 6.0, i))   # i: which loop
            t += L
    return sorted(out)


def sinyal(rng, skor, aralik, bolumler, bosluk=(1.5, 3.5)):
    """the beacon (lost in space): one short figure -- two to four notes of the mode's pentatonic, high and soft --
    called again and again with long silences between (`bosluk` bars, never on the grid), the way a lost probe keeps
    calling; each call snapped to the chord sounding, now and then one note moved for good (the call drifts as the
    harmony does), sometimes answered by one far ping an octave up; a quiet section (the close too) hears only its
    first note"""
    beat = 60.0 / skor.bpm; bar = 4 * beat
    spc = {(skor.tonik + s) % 12 for s in OLCEK[skor.mod]}
    pool = [m for m in range(aralik[0], aralik[1] + 1) if (m - skor.tonik) % 12 in PENTA[skor.mod]]
    k = int(rng.integers(2, 5))
    idx = [len(pool) // 2 + int(rng.integers(-2, 3))]
    for _ in range(k - 1):
        idx.append(int(np.clip(idx[-1] + int(rng.choice([-2, -1, 1, 2, 3])), 0, len(pool) - 1)))
    aralar = [float(rng.choice([0.5, 1.0, 1.5])) for _ in range(k - 1)]           # beats between its notes
    act = [b for b in skor.bolumler if b.ad in bolumler]
    out = []
    t = (act[0].t0 if act else 0.0) + bar * float(rng.uniform(1.0, 2.0))
    while t < skor.sure - 2 * bar:
        b = next((x for x in act if x.t0 <= t < x.t1), None)
        if b is None:
            t += bar; continue
        if rng.random() < 0.2:                                                  # one note moves for good
            j = int(rng.integers(k)); idx[j] = int(np.clip(idx[j] + int(rng.choice([-1, 1])), 0, len(pool) - 1))
        cagri = idx if b.enerji >= 0.3 else idx[:1]
        v0 = float(np.clip(0.2 + 0.3 * b.enerji + rng.normal(0, 0.03), 0.1, 0.6))
        tt = t
        for j, i in enumerate(cagri):
            out.append((tt + rng.normal(0, 0.01), uydur(pool[i], skor.akor_at(tt), spc), v0 * 0.88 ** j, 2.5 * beat))
            if j < len(aralar):
                tt += aralar[j] * beat
        if len(cagri) > 1 and rng.random() < 0.25:                              # a far ping answers, an octave up
            tt += beat * float(rng.choice([2.0, 3.0]))
            out.append((tt, uydur(pool[idx[-1]] + 12, skor.akor_at(tt), spc), v0 * 0.45, 2.0 * beat))
        t += bar * float(rng.uniform(*bosluk))
    return out


# the pulse figures (dreamscape): one bar of eighths, indices into the chord's 4-note voicing, low -> high
NABIZ = {"yukselen": [0, 1, 2, 3, 0, 1, 2, 3], "dalga": [0, 1, 2, 3, 2, 1, 2, 3], "acilan": [0, 2, 1, 3, 0, 2, 1, 3],
         "salinan": [3, 1, 2, 1, 3, 1, 2, 1], "inen": [3, 2, 1, 0, 3, 2, 1, 2]}


def nabiz(rng, skor, aralik, bolumler, vel=0.35, desen=None, alt=2):
    """the pulse (dreamscape): each chord's voicing broken into steady eighths (alt=2) or sixteenths (alt=4) on one
    figure for the whole piece (NABIZ), the voicing led chord to chord, the beat leaning a little, every note ringing
    over the next (a held pedal); a quiet section plays only every other step. The 15 measured tracks: a pulse of
    0.3-0.4 s under everything (onset autocorrelation), notes 0.12-0.27 s apart, ~3.5 onsets a second"""
    beat = 60.0 / skor.bpm; adim = beat / alt
    fig = NABIZ[desen or str(rng.choice(list(NABIZ)))]
    out, onceki = [], None
    for a in skor.akorlar:
        b = next((x for x in skor.bolumler if x.t0 <= a.t0 < x.t1), None)
        ses = ses_ver(a.pcs, a.kok, a.kalite, onceki, aralik[0], aralik[1], 4); onceki = ses
        if b is None or b.ad not in bolumler:
            continue
        t_bar = a.t0
        while t_bar < a.t1 - 1e-3:
            for j in range(4 * alt):
                t = t_bar + j * adim
                if t >= a.t1 - 1e-3:
                    break
                if b.enerji < 0.4 and j % 2 == 1:
                    continue
                lean = 1.0 if j % (2 * alt) == 0 else 0.8 if j % alt == 0 else 0.68
                v = float(np.clip(vel * lean * (0.8 + 0.4 * b.enerji) * (1 + rng.normal(0, 0.06)), 0.05, 0.9))
                out.append((t + rng.normal(0, 0.006), ses[fig[j % len(fig)] % len(ses)], v, 1.25 * beat))
            t_bar += 4 * beat
    return out


# the hook's two-chord phrase rhythms (beats; a chord lasts 8 beats in the loop form): the last note is the long one
KANCA_RITIM = [[2, 2, 4, 8], [1.5, 0.5, 2, 4, 8], [3, 1, 4, 8], [2, 1, 1, 4, 8], [4, 2, 2, 8], [1, 1, 2, 4, 8]]


def kanca(rng, skor, olcek, aralik, bolumler, oktav=True):
    """the hook (dreamscape): a motif written over the loop's first two chords and its answer over the last two,
    then played on every turn of the loop -- the same notes each time (the chords are the same), now and then one
    note left out; in the climax doubled an octave down. Chord tones on the chords' downbeats, steps between, the
    question ending open (3rd / 5th / 9th), the answer closing on the tonic or the chord's root"""
    beat = 60.0 / skor.bpm
    lo, hi = aralik
    scale = [m for m in range(lo - 12, hi + 13) if (m - skor.tonik) % 12 in olcek]
    spc = {(skor.tonik + s) % 12 for s in olcek}
    L = getattr(skor, "dongu_s", None) or skor.akorlar[min(3, len(skor.akorlar) - 1)].t1
    ilk = [a for a in skor.akorlar if a.t0 < L - 1e-6]
    if len(ilk) < 4:
        return []
    kat = (L / 4.0) / beat / 8.0                                                # the rhythms are for 8-beat chords
    ham, son = [], int(np.mean(aralik))
    for k, kapanis in ((0, False), (2, True)):                                  # question over 1-2, answer over 3-4
        rit = [r * kat for r in KANCA_RITIM[int(rng.integers(len(KANCA_RITIM)))]]
        t0 = ilk[k].t0
        a0 = ilk[k]
        cands = [m for m in scale if m % 12 in a0.pcs and lo <= m <= hi]
        p = min(cands, key=lambda m: abs(m - son - (2 if not kapanis else 0)) + 0.4 * rng.random()) if cands else son
        si = scale.index(min(scale, key=lambda m: abs(m - p)))
        tt = t0
        for j, r in enumerate(rit):
            a = skor.akor_at(tt + 0.01)
            pm = scale[int(np.clip(si, 0, len(scale) - 1))]
            ust = abs((tt - a.t0) / beat) < 1e-6                                 # a chord's downbeat
            if j == len(rit) - 1:
                if kapanis:
                    want = [m for m in range(pm - 6, pm + 7) if m % 12 in (skor.tonik % 12, a.kok % 12) and m % 12 in a.pcs]
                else:
                    want = [m for m in range(pm - 5, pm + 6) if m % 12 in a.pcs and m % 12 != a.kok % 12]
                if want:
                    pm = min(want, key=lambda m: abs(m - pm))
            elif ust or abs((tt - t0) / beat - round((tt - t0) / beat)) < 1e-6 and round((tt - t0) / beat) % 4 == 0:
                ct = [m for m in range(pm - 4, pm + 5) if m % 12 in a.pcs]
                if ct:
                    pm = min(ct, key=lambda m: abs(m - pm))
            pm = int(np.clip(uydur(pm, a, spc), lo, hi))
            ham.append((tt - ilk[0].t0, pm, 0.42 + 0.06 * (j == 0) + (0.04 if not kapanis else 0.0), r * beat * 1.1))
            son = pm
            st = int(rng.choice([1, -1, 1, -1, 2, -2, 3, -2], p=[.2, .2, .15, .15, .1, .1, .05, .05]))
            si = scale.index(min(scale, key=lambda m: abs(m - pm))) + st
            tt += r * beat
    out = []
    act = [b for b in skor.bolumler if b.ad in bolumler]
    t = ilk[0].t0
    while t < skor.sure - 1.0:
        b = next((x for x in act if x.t0 <= t + 0.01 < x.t1), None)
        if b is not None:
            for dt, p, v, d in ham:
                if b.enerji < 0.6 and rng.random() < 0.1:                          # a note left out, now and then
                    continue
                tt = t + dt + rng.normal(0, 0.01)
                vv = float(np.clip(v * (0.75 + 0.35 * b.enerji) + rng.normal(0, 0.025), 0.1, 0.8))
                out.append((max(0.0, tt), p, vv, d))
                if oktav and b.enerji >= 0.95 and p - 12 >= 52:
                    out.append((max(0.0, tt + 0.012), p - 12, vv * 0.6, d))
        t += L
    return out


def otomasyon(skor, esik, egim=0.6, gecis=None):
    """a layer's gain over time: 0 under the energy threshold `esik`, rising with the energy above it; changes ramp
    over a bar or two"""
    bar = 4 * 60.0 / skor.bpm; g = gecis or 1.5 * bar; pts = []
    for b in skor.bolumler:
        v = 0.0 if b.enerji < esik else min(1.0, egim + (1 - egim) * (b.enerji - esik) / max(1e-3, 1 - esik))
        pts.append((b.t0, v)); pts.append((max(b.t0, b.t1 - g), v))
    # the piece fades in from silence and out to silence
    pts[0] = (0.0, 0.0)
    pts.insert(1, (min(g * 2, skor.bolumler[0].t1), pts[1][1]))
    pts.append((skor.sure, 0.0))
    return pts


def yaz(tarz, sure, tohum, ton=None, mod=None, bpm=None):
    """the piece for a style (see ambient.TARZLAR): chords, sections, the parts' notes and gains"""
    rng = np.random.default_rng(tohum)
    mod = mod or str(rng.choice(tarz["modlar"]))
    tonik = ton if ton is not None else int(rng.choice(tarz.get("tonlar", [0, 2, 3, 5, 7, 8, 9, 10])))
    bpm = bpm or float(rng.uniform(*tarz["bpm"]))
    bar_s = 4 * 60.0 / bpm
    plan = plan_dongu(sure, bar_s, tarz) if tarz.get("dongu_form") else plan_yap(sure, bar_s, tarz)
    toplam = plan[-1]["t1"]
    skor = Skor(tonik, mod, bpm, toplam)
    skor.bolumler = [Bolum(p["ad"], p["t0"], p["t1"], p["enerji"]) for p in plan]
    if tarz.get("dongu_form"):
        skor.dongu_s = 4 * tarz.get("akor_bar", 2) * bar_s                      # one turn of the loop
    kume, son = KUMELER.get(tarz.get("dizi"), (None, None))
    skor.akorlar = akorlari_yaz(rng, mod, tonik, plan, bar_s, tarz.get("uret", 0.0 if kume else URET), kume, son,
                                tek=tarz.get("tek_dizi", False))
    olcek = OLCEK[mod]
    for parca, ayar in tarz["partiler"].items():
        tip = ayar["tip"]; bol = ayar.get("bolumler", ["giris", "A", "B", "A2", "C", "kapanis"])
        if tip == "pad":
            notes = pad_notalari(skor, ayar["aralik"], ayar.get("ses", 4), ayar.get("vel", 0.5), rng=rng)
        elif tip == "bas":
            notes = bas_notalari(skor, ayar["aralik"], ayar.get("vel", 0.5), ayar.get("besli", False))
        elif tip == "melodi":
            sc = PENTA[mod] if ayar.get("olcek") == "penta" else olcek
            notes = melodi(rng, skor, sc, ayar["aralik"], bol, ayar.get("yogunluk", 1.0), oktav=ayar.get("oktav", False))
        elif tip == "karsi":
            notes = karsi(rng, skor, ayar["aralik"], bol, ayar.get("vel", 0.4))
        elif tip == "sol_el":
            notes = sol_el(rng, skor, bol, ayar.get("vel", 0.3))
        elif tip == "davul":
            notes = davul(rng, skor, bol, ayar.get("swing", 0.58))
        elif tip == "komp":
            notes = komp(rng, skor, bol, ayar.get("vel", 0.42))
        elif tip == "bas_lofi":
            notes = bas_lofi(skor, ayar["aralik"], ayar.get("vel", 0.6))
        elif tip == "arpej":
            notes = arpej(rng, skor, bol, ayar.get("vel", 0.3), ayar.get("desen"))
        elif tip == "sarki":
            notes = sarki(rng, skor, olcek, ayar["aralik"], bol, ayar.get("oktav", True))
        elif tip == "dongu":
            notes = donguler(rng, skor, olcek, ayar["aralik"], bol, ayar.get("n", 4), ayar.get("periyot", (16.0, 33.0)),
                             ayar.get("dereceler"))
        elif tip == "sinyal":
            notes = sinyal(rng, skor, ayar["aralik"], bol, ayar.get("bosluk", (1.5, 3.5)))
        elif tip == "nabiz":
            notes = nabiz(rng, skor, ayar["aralik"], bol, ayar.get("vel", 0.35), ayar.get("desen"), ayar.get("alt", 2))
        elif tip == "kanca":
            notes = kanca(rng, skor, olcek, ayar["aralik"], bol, ayar.get("oktav", True))
        elif tip in ("ninni", "euclid", "markov", "faz"):                       # desenler.py: the 2026-12 writers
            import desenler
            notes = desenler.yaz(tip, rng, skor, ayar, bol)
        elif tip == "dron":
            r = ayar["aralik"][0] + (tonik - ayar["aralik"][0]) % 12
            notes = [(0.0, r, ayar.get("vel", 0.5), toplam), (0.0, r + 7, ayar.get("vel", 0.5) * 0.8, toplam)]
        else:
            notes = []
        if tip != "dron":
            keep = {b.ad for b in skor.bolumler if b.ad in bol}
            notes = [n for n in notes if any(b.t0 - 0.5 <= n[0] < b.t1 for b in skor.bolumler if b.ad in keep)]
        skor.partiler[parca] = notes
        skor.otomasyon[parca] = otomasyon(skor, ayar.get("esik", 0.0), ayar.get("egim", tarz.get("egim", EGIM)))
    return skor
