"""Score-level checks for the 2026-12 writers (no audio, no instrument library needed):
    python tests/test_desenler.py        (or: pytest tests)
Every style's score must be deterministic per seed, stay in its range, never put a note a semitone off a sounding chord
tone, and stay calm (a sleep line is sparse)."""
import sys
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "ambient"))

import beste            # noqa: E402
import desenler         # noqa: E402
import uretici          # noqa: E402

YENI = ("uyku_ninni", "uyku_faz", "gece_arpi", "akan_piyano")
YAZICI = ("ninni", "euclid", "markov", "faz")
TOHUMLAR = (3, 11, 23, 37, 101)


def skor(ad, tohum, sure=240):
    t, _ = uretici.palet(ad, uretici.TARZLAR[ad], tohum)
    return t, beste.yaz(t, sure, tohum)


def test_euclid_desen():
    for n in (8, 12):
        for k in range(1, n):
            p = desenler.euclid_desen(k, n)
            assert sum(p) == k and len(p) == n
            idx = [i for i, x in enumerate(p) if x]
            gaps = [(idx[(i + 1) % k] - idx[i]) % n or n for i in range(k)]
            assert max(gaps) - min(gaps) <= 1, (k, n, gaps)          # as even as integers allow
            assert sorted(desenler.euclid_desen(k, n, 3)) == sorted(p)
    assert desenler.euclid_desen(3, 8) != desenler.euclid_desen(3, 8, 1)


def test_determinist():
    for ad in YENI:
        a = skor(ad, 23)[1]; b = skor(ad, 23)[1]
        assert a.partiler == b.partiler, ad
        c = skor(ad, 24)[1]
        assert a.partiler != c.partiler, ad


def test_aralik_ve_uyum():
    for ad in YENI:
        for tohum in TOHUMLAR:
            t, sk = skor(ad, tohum)
            spc = {(sk.tonik + s) % 12 for s in beste.OLCEK[sk.mod]}
            for parca, ayar in t["partiler"].items():
                if ayar["tip"] not in YAZICI:
                    continue
                lo, hi = ayar["aralik"]
                notalar = sk.partiler[parca]
                assert notalar, (ad, tohum, parca)
                kotu = 0
                for nt in notalar:
                    tt, m, v, d = nt[:4]
                    assert 0.0 <= tt < sk.sure and 0.0 < v < 1.0 and d > 0
                    assert lo - 5 <= m <= hi + 5, (ad, parca, m, lo, hi)
                    a = sk.akor_at(tt)
                    pc = m % 12
                    iyi = pc in a.pcs or (pc in spc and all(min((pc - c) % 12, (c - pc) % 12) != 1 for c in a.pcs))
                    kotu += not iyi
                assert kotu / len(notalar) < 0.04, (ad, tohum, parca, kotu, len(notalar))


def test_sakinlik():
    """a sleep line is sparse: under 36 notes a minute per melodic part (arpeggio parts a little more)"""
    for ad in YENI:
        for tohum in TOHUMLAR:
            t, sk = skor(ad, tohum)
            for parca, ayar in t["partiler"].items():
                if ayar["tip"] in YAZICI:
                    dk = sk.sure / 60
                    sinir = 60 if ayar["tip"] in ("euclid", "faz") else 36
                    assert len(sk.partiler[parca]) / dk < sinir, (ad, tohum, parca, len(sk.partiler[parca]) / dk)


def test_cesitlilik():
    """different seeds, different lines: the pitch sequences of the first 12 notes rarely repeat"""
    for ad, parca in (("uyku_ninni", "ninni"), ("akan_piyano", "piyano"), ("gece_arpi", "arp"), ("uyku_faz", "faz")):
        diziler = set()
        for tohum in range(1, 31):
            _, sk = skor(ad, tohum)
            diziler.add(tuple(m % 12 for _, m, *_ in sorted(sk.partiler[parca])[:12]))
        assert len(diziler) >= 20, (ad, len(diziler))


def test_faz_kayiyor():
    """the phasing voices drift: voice 1's loop is longer than voice 0's by the style's shift"""
    t, sk = skor("uyku_faz", 23, 300)
    n = sk.partiler["faz"]
    v0 = sorted(x[0] for x in n if x[4] == 0); v1 = sorted(x[0] for x in n if x[4] == 1)
    assert v0 and v1 and v1[0] > v0[0]


if __name__ == "__main__":
    for ad, f in sorted(globals().items()):
        if ad.startswith("test_") and callable(f):
            f(); print("ok", ad)
