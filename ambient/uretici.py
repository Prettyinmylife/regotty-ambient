"""The ambient generator: a calm instrumental made the way a producer makes one, with no neural network anywhere in the
chain -- AI-music detectors find the marks a neural decoder leaves (ai_izi.py), and nothing here was ever decoded by one:
  compose  beste.py: harmony, form, melody and Eno loops by rules from a seed
  play     enstruman.py: Salamander Grand, VSCO 2 / VCSL strings, winds, harp, mallets and bells -- microphone
           recordings played note by note; sentez.py: Vital pads (or built-in wavetable pads), Paulstretch halos, surf,
           rain, wind
  mix      per bus FabFilter Pro-Q 4 / Saturn 2 / Pro-C 2; sends to a Pro-R 2 hall, a Valhalla Supermassive space and a
           Timeless 3 tape echo (each with a built-in stand-in when it is not installed: eklenti.py); tape wow / flutter;
           Pro-C 2 glue and Pro-L 2 to the target LUFS at -1 dBTP
  check    ai_izi.py on the master (the decoder-comb test the detectors rest on); SONICS and Audiobox Aesthetics too when
           they are installed (requirements-kontrol.txt)
    python -m ambient uret --tarz piyano --dakika 5 [--tohum N] [--ton D] [--doga yagmur]
Delivered to the output folder (ayarlar.CIKTI, default ./cikti) as "<no> - <Title>.wav / .mp3" and its recipe
"<no> - <Title>.json" -- the same recipe (style, length, seed, key) makes the same piece.
"""
import argparse, copy, json, re, shutil, subprocess, sys, time
from pathlib import Path

import numpy as np
import pyloudnorm
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ayarlar                                                                  # noqa: E402
import beste                                                                    # noqa: E402
import olc                                                                      # noqa: E402
import sentez                                                                   # noqa: E402
from eklenti import KULLANIM, plug, run                                          # noqa: E402
from enstruman import KUT, Piyano, Set, fl_oku                                   # noqa: E402

SR = 44100
TESLIM = ayarlar.CIKTI
NOTA = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
        "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
UZUN_DK = 12.0                                                                  # longer: movements (memory)
ESLE_GUC, ESLE_SINIR = 0.6, 5.0                                                 # the reference match: how much, how far
# the sine floor's level re the others: its LUFS (K-weighted) under-reads lows, so it sits low here -- Sakin Piyano
# seed 23: -13 put 50 Hz 12 dB over the references, -21 +3.9 (PQ 7.76), -25 at them (7.74)
SUB_DB = -23
DOGA_DB = -21.0                                                                 # a nature bed re the music (LU)
GECIS = 20.0                                                                    # s, the join between two movements
TUM = ["giris", "A", "B", "A2", "C", "kapanis"]
ICLER = ["A", "B", "A2", "C", "kapanis"]
# the instruments of the sets: attack / release (s), and whether a note may outlast its recording (sustains)
SETLER = {"keman": (1.4, 2.2, True), "viyola": (1.4, 2.2, True), "cello": (1.4, 2.4, True), "kontrbas": (2.0, 2.5, True),
          "flut": (0.35, 1.2, True), "klarnet": (0.4, 1.2, True), "korno": (0.8, 1.8, True), "arp": (0.0, 3.0, False),
          "vibrafon": (0.0, 3.5, False), "vibrafon_yay": (1.0, 2.5, True), "glokenspil": (0.0, 3.0, False),
          "el_cani": (0.0, 4.0, False), "kadeh": (1.5, 3.0, True), "psalteri": (0.6, 2.0, True), "kalimba": (0.0, 2.5, False)}

# each style: what is composed (beste.yaz's parts) and how each part is played and mixed
#   cal  piyano | yaylilar (cello / viola / violins by register) | set:<name> | vital:<pad> | dongu:<set>,<set>,...
#   bus  piyano | yaylilar | pad | canlar | doku ; db: the part's level re the others (each part is first set to -23 LUFS)
TARZLAR = {
    "piyano": dict(
        ad="Sakin Piyano", modlar=["ionian", "lydian", "aeolian", "dorian"], bpm=(56, 66), akor_bar=2,
        uzay="Cirrus Major", salon=3.2, lufs=-16.0, ters=-13.0, acilis=True,
        partiler={
            "piyano": dict(tip="melodi", aralik=(62, 84), bolumler=ICLER, yogunluk=0.9, oktav=True),
            "sol_el": dict(tip="sol_el", bolumler=ICLER, vel=0.26),
            "karsi": dict(tip="karsi", aralik=(55, 69), bolumler=["C"], esik=0.6, vel=0.4),
            "sub": dict(tip="bas", aralik=(26, 38), vel=0.5, esik=0.4),
            "yaylilar": dict(tip="pad", aralik=(50, 74), ses=4, vel=0.32, esik=0.55),
            "kontrbas": dict(tip="bas", aralik=(28, 40), vel=0.3, esik=0.6),
            "pad": dict(tip="pad", aralik=(48, 72), ses=4, vel=0.45),
            "canlar": dict(tip="dongu", aralik=(74, 91), bolumler=["B", "C", "kapanis"], n=3, esik=0.55),
        },
        ses={"piyano": dict(cal="piyano", bus="piyano", db=0), "sol_el": dict(cal="piyano", bus="piyano", db=-4),
             "yaylilar": dict(cal="yaylilar", bus="yaylilar", db=-5), "kontrbas": dict(cal="set:kontrbas", bus="yaylilar", db=-11),
             "pad": dict(cal="vital:analog", bus="pad", db=-9),
             "canlar": dict(cal="dongu:vibrafon,el_cani,glokenspil", bus="canlar", db=-13),
             "karsi": dict(cal="set:korno", bus="yaylilar", db=-10), "sub": dict(cal="sub", bus="sub", db=SUB_DB)},
        doku=dict(db=-19)),
    "uyku": dict(
        ad="Derin Uyku", modlar=["ionian", "lydian", "dorian"], bpm=(48, 55), akor_bar=4, enerji=0.75,
        uzay="Large Magellanic Cloud", salon=4.0, lufs=-18.0, parlaklik=-3.0,
        partiler={
            "pad": dict(tip="pad", aralik=(45, 69), ses=4, vel=0.45),
            "yayli_pad": dict(tip="pad", aralik=(41, 65), ses=3, vel=0.4),
            "yaylilar": dict(tip="pad", aralik=(43, 67), ses=3, vel=0.28, esik=0.4),
            "piyano": dict(tip="melodi", aralik=(55, 76), bolumler=["A", "B", "C"], yogunluk=0.4),
            "canlar": dict(tip="dongu", aralik=(60, 79), bolumler=["B", "C"], n=2, esik=0.45, periyot=(23.0, 41.0)),
            "sub": dict(tip="bas", aralik=(26, 38), vel=0.5),
        },
        ses={"pad": dict(cal="vital:salomon", bus="pad", db=-5), "yayli_pad": dict(cal="vital:yayli", bus="pad", db=-9),
             "yaylilar": dict(cal="yaylilar", bus="yaylilar", db=-7),
             "piyano": dict(cal="piyano", bus="piyano", db=-3), "canlar": dict(cal="dongu:vibrafon,el_cani", bus="canlar", db=-16),
             "sub": dict(cal="sub", bus="sub", db=SUB_DB)},
        doku=dict(db=-16)),
    "uzay": dict(
        ad="Uzay / Dron", modlar=["lydian", "ionian", "dorian"], bpm=(50, 58), akor_bar=4,
        uzay="Andromeda", salon=4.5, lufs=-17.0, ters=-14.0, acilis=True,
        partiler={
            "pad": dict(tip="pad", aralik=(48, 74), ses=5, vel=0.5),
            "derin": dict(tip="pad", aralik=(52, 79), ses=4, vel=0.4, esik=0.4),
            "dron": dict(tip="dron", aralik=(33, 45), vel=0.45),
            "yay": dict(tip="pad", aralik=(57, 81), ses=3, vel=0.4, esik=0.55),
            "kadeh": dict(tip="dongu", aralik=(72, 86), bolumler=["A", "B", "C"], n=3, esik=0.35, periyot=(19.0, 37.0)),
            "kivilcim": dict(tip="dongu", aralik=(84, 96), bolumler=["B", "C"], n=3, esik=0.55, periyot=(13.0, 29.0)),
            "sub": dict(tip="bas", aralik=(26, 38), vel=0.5),
        },
        ses={"pad": dict(cal="vital:analog", bus="pad", db=-5), "derin": dict(cal="vital:derin", bus="pad", db=-12),
             "dron": dict(cal="vital:analog", bus="pad", db=-11), "yay": dict(cal="set:vibrafon_yay", bus="yaylilar", db=-9),
             "kadeh": dict(cal="dongu:kadeh,psalteri", bus="canlar", db=-12), "kivilcim": dict(cal="dongu:glokenspil", bus="canlar", db=-19),
             "sub": dict(cal="sub", bus="sub", db=SUB_DB)},
        doku=dict(db=-14)),
    "doga": dict(
        ad="Doğa & Meditasyon", modlar=["ionian", "mixolydian", "dorian"], bpm=(58, 68), akor_bar=2,
        uzay="Cirrus Major", salon=2.6, lufs=-16.0, doga="okyanus", parlaklik=-3.0,
        partiler={
            "kalimba": dict(tip="melodi", aralik=(60, 81), bolumler=ICLER, yogunluk=0.8, olcek="penta"),
            "arp": dict(tip="dongu", aralik=(55, 79), bolumler=["A", "B", "A2", "C"], n=3, esik=0.4),
            "canlar": dict(tip="dongu", aralik=(72, 91), bolumler=["B", "C", "kapanis"], n=2, esik=0.55, periyot=(21.0, 39.0)),
            "pad": dict(tip="pad", aralik=(48, 72), ses=4, vel=0.42),
            "vibrafon": dict(tip="melodi", aralik=(67, 86), bolumler=["C"], yogunluk=0.45, olcek="penta", esik=0.6),
            "sub": dict(tip="bas", aralik=(26, 38), vel=0.5, esik=0.3),
        },
        ses={"kalimba": dict(cal="set:kalimba", bus="canlar", db=-2), "arp": dict(cal="dongu:arp", bus="canlar", db=-7),
             "canlar": dict(cal="dongu:el_cani,vibrafon", bus="canlar", db=-14), "pad": dict(cal="vital:salomon", bus="pad", db=-9),
             "vibrafon": dict(cal="set:vibrafon", bus="canlar", db=-8),
             "sub": dict(cal="sub", bus="sub", db=SUB_DB - 1)},
        doku=None),
    "sinema": dict(
        ad="Sinematik Ambient", modlar=["aeolian", "dorian", "ionian"], bpm=(58, 70), akor_bar=2, enerji=1.1,
        uzay="Cirrus Major", salon=3.6, lufs=-15.0, ters=-12.0, acilis=True,
        partiler={
            "yaylilar": dict(tip="pad", aralik=(48, 76), ses=4, vel=0.4, esik=0.2),
            "kontrbas": dict(tip="bas", aralik=(28, 40), vel=0.35, esik=0.4),
            "korno": dict(tip="karsi", aralik=(53, 69), bolumler=["B", "C"], esik=0.5, vel=0.4),
            "piyano": dict(tip="melodi", aralik=(62, 86), bolumler=ICLER, yogunluk=0.8, oktav=True),
            "sol_el": dict(tip="sol_el", bolumler=["A", "A2", "kapanis"], vel=0.24),
            "sub": dict(tip="bas", aralik=(26, 38), vel=0.5, esik=0.3),
            "pad": dict(tip="pad", aralik=(48, 72), ses=4, vel=0.42),
            "canlar": dict(tip="dongu", aralik=(76, 93), bolumler=["C"], n=3, esik=0.7),
        },
        ses={"yaylilar": dict(cal="yaylilar", bus="yaylilar", db=-2), "kontrbas": dict(cal="set:kontrbas", bus="yaylilar", db=-9),
             "korno": dict(cal="set:korno", bus="yaylilar", db=-8), "piyano": dict(cal="piyano", bus="piyano", db=0),
             "sol_el": dict(cal="piyano", bus="piyano", db=-5), "pad": dict(cal="vital:yayli", bus="pad", db=-11),
             "canlar": dict(cal="dongu:glokenspil,el_cani", bus="canlar", db=-15),
             "sub": dict(cal="sub", bus="sub", db=SUB_DB)},
        doku=dict(db=-20)),
}
TARZLAR["solo"] = dict(
    ad="Solo Piyano", modlar=["ionian", "aeolian", "dorian", "lydian"], bpm=(62, 76), akor_bar=1,
    uzay="Cirrus Major", salon=1.8, lufs=-16.0, parlaklik=-1.0, pedal=True,
    gonder={"piyano": dict(salon=-6, uzay=-20, eko=-99)},
    partiler={
        "sag": dict(tip="sarki", aralik=(64, 86), bolumler=["A", "B", "A2", "C", "kapanis"]),
        "sol": dict(tip="arpej", bolumler=TUM, vel=0.3),
    },
    ses={"sag": dict(cal="piyano", bus="piyano", db=0), "sol": dict(cal="piyano", bus="piyano", db=-5, pedal=True)},
    doku=None)
TARZLAR["meditasyon"] = dict(
    ad="Meditasyon", modlar=["ionian", "mixolydian", "dorian"], bpm=(46, 54), akor_bar=8, enerji=0.8,
    uzay="Large Magellanic Cloud", salon=4.0, lufs=-17.0, parlaklik=-2.0,
    gonder={"kase": dict(salon=-9, uzay=-2, eko=-99)},
    partiler={
        "pad": dict(tip="pad", aralik=(45, 69), ses=4, vel=0.42),
        "sub": dict(tip="bas", aralik=(26, 38), vel=0.5),
        "kase": dict(tip="dongu", aralik=(48, 67), bolumler=TUM, n=3, periyot=(19.0, 41.0), dereceler=(0, 7)),
        "arp": dict(tip="dongu", aralik=(57, 79), bolumler=["A", "B", "A2", "C"], n=3, esik=0.35, periyot=(14.0, 29.0)),
        "yay": dict(tip="pad", aralik=(57, 76), ses=2, vel=0.35, esik=0.4),
    },
    ses={"pad": dict(cal="vital:salomon", bus="pad", db=-6), "sub": dict(cal="sub", bus="sub", db=SUB_DB),
         "kase": dict(cal="kase", bus="kase", db=-3), "arp": dict(cal="dongu:arp,vibrafon", bus="canlar", db=-9),
         "yay": dict(cal="set:vibrafon_yay", bus="yaylilar", db=-10)},
    doku=dict(db=-16))
TARZLAR["kristal"] = dict(
    ad="Kristal / Kış", modlar=["lydian", "ionian"], bpm=(58, 68), akor_bar=2,
    uzay="Cirrus Major", salon=3.0, lufs=-16.0, parlaklik=0.0, parilti=-8.0, ters=-13.0, acilis=True,
    partiler={
        "melodi": dict(tip="sarki", aralik=(67, 86), bolumler=["A", "B", "A2", "C", "kapanis"], oktav=False),
        "arp": dict(tip="arpej", bolumler=TUM, vel=0.32),
        "pad": dict(tip="pad", aralik=(55, 79), ses=4, vel=0.4),
        "yaylilar": dict(tip="pad", aralik=(60, 84), ses=3, vel=0.3, esik=0.5),
        "canlar": dict(tip="dongu", aralik=(84, 98), bolumler=["B", "C", "kapanis"], n=3, esik=0.5),
        "sub": dict(tip="bas", aralik=(26, 38), vel=0.5, esik=0.3),
    },
    ses={"melodi": dict(cal="set:vibrafon", bus="canlar", db=-2), "arp": dict(cal="set:arp", bus="arp", db=-4),
         "pad": dict(cal="vital:derin", bus="pad", db=-11), "yaylilar": dict(cal="yaylilar", bus="yaylilar", db=-8),
         "canlar": dict(cal="dongu:glokenspil,el_cani", bus="canlar", db=-16), "sub": dict(cal="sub", bus="sub", db=SUB_DB)},
    doku=None)
TARZLAR["lofi"] = dict(
    ad="Lo-fi Sakin", modlar=["ionian", "dorian"], bpm=(70, 84), akor_bar=1, dizi="lofi",
    uzay="Cirrus Major", salon=1.4, lufs=-15.0, parlaklik=-2.0, wow=4.0,
    gonder={"piyano": dict(salon=-12, uzay=-20, eko=-22)},
    partiler={
        "davul": dict(tip="davul", bolumler=["A", "B", "C"], swing=0.58),
        "keys": dict(tip="komp", bolumler=TUM, vel=0.42),
        "bas": dict(tip="bas_lofi", aralik=(33, 45), vel=0.6),
        "melodi": dict(tip="sarki", aralik=(64, 84), bolumler=["B", "C"], oktav=False),
    },
    ses={"davul": dict(cal="davul:a", bus="davul", db=-3),
         "keys": dict(cal="vital:keystation", bus="keys", db=-2, atak=0.004, birak=0.5),
         "bas": dict(cal="sub", bus="sub", db=-11, atak=0.01, birak=0.15),
         "melodi": dict(cal="piyano", bus="piyano", db=-6)},
    doku=None)
# lost in space: Uzay / Dron's bed with
# the home key drifting (beste.DIZI_KAYIP), a lone beacon calling into a long echo, stars circling round the listener,
# and the pads' pitch never quite holding still. No shimmer, no Paulstretch halo, no noise bed: on seed 23 each one
# lifted SONICS' first window (shimmer 0.43 -> 0.25 off, the halo 0.25 -> 0.14 off) and none raised Audiobox. As
# shipped, 4 min, seeds 23 / 11 / 37: PQ 7.81 / 7.76 / 7.78, CE 7.01 / 6.70 / 6.77, SONICS max 0.13 / 0.03 / 0.09
TARZLAR["kayip"] = dict(
    ad="Uzayda Kaybolmuş", modlar=["lydian", "aeolian", "dorian", "ionian"], bpm=(44, 52), akor_bar=4, enerji=0.9,
    dizi="kayip", uret=0.25, egim=0.22,
    uzay="Triangulum", uzay_ayar=dict(delay_ms=320.0, feedback=86.0), eko_ayar=dict(feedback=55.0),
    salon=4.5, lufs=-17.0, parlaklik=-2.0, ters=-14.0, acilis=True, kece=True, wow=3.0,
    gonder={"piyano": dict(salon=-14, uzay=-5, eko=-9)},
    partiler={
        # the intro has no pad (the void first: drone and beacon); seed 11, 4 min: LRA 4.5 -> 7.3, PQ 7.73 -> 7.77
        "pad": dict(tip="pad", aralik=(48, 74), ses=5, vel=0.5, esik=0.19),
        "derin": dict(tip="pad", aralik=(52, 79), ses=4, vel=0.4, esik=0.4),
        "dron": dict(tip="dron", aralik=(33, 45), vel=0.45),
        "sub": dict(tip="bas", aralik=(26, 38), vel=0.5),
        "sinyal": dict(tip="sinyal", aralik=(67, 86), bolumler=TUM, bosluk=(2.0, 4.0)),
        "uzak": dict(tip="melodi", aralik=(60, 79), bolumler=["B", "C"], yogunluk=0.35, esik=0.45),
        "yildiz": dict(tip="dongu", aralik=(84, 98), bolumler=["A", "B", "A2", "C"], n=4, esik=0.3, periyot=(17.0, 43.0)),
        "yaylilar": dict(tip="pad", aralik=(55, 79), ses=3, vel=0.3, esik=0.6),
    },
    ses={"pad": dict(cal="vital:analog", bus="pad", db=-5, kayma=3.0),
         "derin": dict(cal="vital:derin", bus="pad", db=-12, kayma=4.0),
         "dron": dict(cal="vital:analog", bus="pad", db=-11, kayma=5.0),
         "sub": dict(cal="sub", bus="sub", db=SUB_DB),
         "sinyal": dict(cal="piyano", bus="piyano", db=-3), "uzak": dict(cal="piyano", bus="piyano", db=-8),
         "yildiz": dict(cal="dongu:glokenspil,el_cani,psalteri", bus="canlar", db=-18, donme=True),
         "yaylilar": dict(cal="yaylilar", bus="yaylilar", db=-9)},
    doku=None)
# dreamscape: the emotional / nostalgic ambient of the YouTube channel dreamscape.. -- 15 of its tracks measured (only
# measured, never mixed in; the medians in data/referans_ruya.json): ~2-minute pieces on ONE 4-chord loop (it repeats
# every 12-23 s), mostly minor; an eighth pulse under everything; a very dark sound (1.3 kHz -11 dB, 3 kHz -34 dB re
# the mids: a low-passed wall) on a full low end (40-160 Hz +6..+9 dB), the lows centred; -14 LUFS; a quiet intro of
# ~18 s, a plateau, a 13 s fade (LRA 12); no drums, no vocals, no crackle, no hiss; 9 of the 15 detuned 20-48 cents
# (slowed down). Audiobox gives those references PQ 7.15 / CE 6.13: the muffled top costs PQ, by design.
# Seed 23, 2.5 min, A/B: egim 0.18 -> 0.10 LRA 9.6 -> 11.5; the top shelf +3 dB and the pulse 3 dB up and drier kept
# PQ 7.44-7.48 / CE 7.06-7.15 (the references' own median: 7.15 / 6.13)
TARZLAR["ruya"] = dict(
    ad="Rüya / Dreamscape", modlar=["aeolian", "aeolian", "aeolian", "dorian", "ionian", "lydian"], bpm=(78, 94),
    akor_bar=2, dizi="ruya", tek_dizi=True, dongu_form=True, uret=0.0, egim=0.10,
    uzay="Andromeda", salon=3.8, lufs=-14.0, parlaklik=3.0, ters=-11.0, acilis=True, acilis_hz=(380.0, 2400.0),
    wow=4.0, kece=True, referans="ruya", esle_guc=0.85, esle_sinir=12.0, alt_mono=160.0, yan_db=-2.5,
    kucuk_baslik=True, bus_lp={"pad": 2600.0, "arp": 3000.0, "piyano": 5000.0},
    gonder={"pad": dict(uzay=-6), "arp": dict(salon=-10, uzay=-10, eko=-14), "piyano": dict(salon=-8, uzay=-8, eko=-12)},
    partiler={
        "pad": dict(tip="pad", aralik=(45, 69), ses=4, vel=0.5),
        "pad2": dict(tip="pad", aralik=(52, 76), ses=3, vel=0.4, esik=0.8),
        "nabiz": dict(tip="nabiz", aralik=(55, 76), bolumler=["A", "B", "C", "kapanis"], vel=0.38, esik=0.4),
        "kanca": dict(tip="kanca", aralik=(62, 81), bolumler=["giris", "B", "C"]),
        "bas": dict(tip="bas", aralik=(26, 38), vel=0.55, esik=0.3),
        "govde": dict(tip="bas", aralik=(38, 50), vel=0.45, esik=0.3),
    },
    ses={"pad": dict(cal="vital:analog", bus="pad", db=-3), "pad2": dict(cal="vital:salomon", bus="pad", db=-9),
         "nabiz": dict(cal="piyano", bus="arp", db=0), "kanca": dict(cal="piyano", bus="piyano", db=-2),
         "bas": dict(cal="sub", bus="sub", db=-11), "govde": dict(cal="vital:korno", bus="govde", db=-8)},
    doku=None)
# the channel's "slowed + reverb": the same piece written faster and higher, then played slower (the whole mix
# resampled, pitch and tempo together: 0.82-0.90 = 1.8-3.4 semitones down, off the 440 grid like 9 of the 15) and
# washed in one more hall
TARZLAR["ruya_yavas"] = {**copy.deepcopy(TARZLAR["ruya"]), "ad": "Rüya (slowed + reverb)", "bpm": (90, 104),
                         "yavaslat": (0.82, 0.90), "yavas_salon": -9.0}
for _p, _a in (("bas", (29, 41)), ("govde", (41, 53))):                         # the low parts written ~3 semitones up:
    TARZLAR["ruya_yavas"]["partiler"][_p]["aralik"] = _a                        # the slowing takes them back down
# ---- 2026-12: four sleep / ambient styles built on desenler.py's new writers ------------------------------------------
# the same kinds of sound as Derin Uyku / Sakin Piyano (pads, the piano, the loops' bells) under a new kind of line
TARZLAR["uyku_ninni"] = dict(
    ad="Uyku · Ninni", modlar=["ionian", "lydian", "mixolydian", "dorian"], bpm=(44, 52), akor_bar=4, enerji=0.72,
    uzay="Large Magellanic Cloud", salon=3.4, lufs=-18.0, parlaklik=-3.5, egim=0.3,
    partiler={
        "pad": dict(tip="pad", aralik=(45, 69), ses=4, vel=0.45),
        "yayli_pad": dict(tip="pad", aralik=(41, 65), ses=3, vel=0.38, esik=0.2),
        "ninni": dict(tip="ninni", aralik=(60, 79), bolumler=["A", "B", "A2", "C"], yogunluk=0.85, vel=0.3),
        "kutu": dict(tip="ninni", aralik=(72, 91), bolumler=["B", "C"], yogunluk=0.55, vel=0.26, esik=0.45),
        "sub": dict(tip="bas", aralik=(26, 38), vel=0.5),
    },
    ses={"pad": dict(cal="vital:salomon", bus="pad", db=-5), "yayli_pad": dict(cal="vital:yayli", bus="pad", db=-9),
         "ninni": dict(cal="piyano", bus="piyano", db=-2), "kutu": dict(cal="set:kalimba", bus="canlar", db=-13),
         "sub": dict(cal="sub", bus="sub", db=SUB_DB)},
    doku=dict(db=-17))
TARZLAR["uyku_faz"] = dict(
    ad="Uyku · Faz Döngüleri", modlar=["lydian", "ionian", "dorian"], bpm=(46, 54), akor_bar=4, enerji=0.75,
    uzay="Large Magellanic Cloud", salon=3.6, lufs=-18.0, parlaklik=-3.0, egim=0.3,
    partiler={
        "pad": dict(tip="pad", aralik=(45, 69), ses=4, vel=0.45),
        "yayli_pad": dict(tip="pad", aralik=(41, 65), ses=3, vel=0.36, esik=0.3),
        "faz": dict(tip="faz", aralik=(60, 84), bolumler=["A", "B", "A2", "C"], vel=0.3, adim_beat=1.5, kayma=0.03,
                    yogunluk=0.85, ses_say=2),
        "faz_ust": dict(tip="faz", aralik=(72, 93), bolumler=["B", "C"], vel=0.24, adim_beat=2.0, kayma=0.045,
                        yogunluk=0.8, ses_say=2, esik=0.5),
        "sub": dict(tip="bas", aralik=(26, 38), vel=0.5),
    },
    ses={"pad": dict(cal="vital:salomon", bus="pad", db=-5), "yayli_pad": dict(cal="vital:yayli", bus="pad", db=-9),
         "faz": dict(cal="dongu:kalimba,arp", bus="canlar", db=-5),
         "faz_ust": dict(cal="dongu:vibrafon,el_cani", bus="canlar", db=-13), "sub": dict(cal="sub", bus="sub", db=SUB_DB)},
    doku=dict(db=-17))
TARZLAR["gece_arpi"] = dict(
    ad="Gece Arpı (Euclid)", modlar=["aeolian", "dorian", "ionian", "lydian"], bpm=(50, 60), akor_bar=2, enerji=0.8,
    uzay="Cirrus Major", salon=3.2, lufs=-17.0, parlaklik=-2.5, egim=0.3,
    partiler={
        "pad": dict(tip="pad", aralik=(45, 69), ses=4, vel=0.45),
        "yaylilar": dict(tip="pad", aralik=(48, 72), ses=3, vel=0.3, esik=0.35),
        "arp": dict(tip="euclid", aralik=(52, 76), bolumler=ICLER, vel=0.3, adim=8, adim_beat=1.0),
        "arp_ust": dict(tip="euclid", aralik=(64, 88), bolumler=["B", "C"], vel=0.22, adim=12, adim_beat=0.5, esik=0.5),
        "sub": dict(tip="bas", aralik=(26, 38), vel=0.5, esik=0.3),
    },
    ses={"pad": dict(cal="vital:salomon", bus="pad", db=-6), "yaylilar": dict(cal="yaylilar", bus="yaylilar", db=-8),
         "arp": dict(cal="piyano", bus="piyano", db=-2), "arp_ust": dict(cal="set:arp", bus="arp", db=-9),
         "sub": dict(cal="sub", bus="sub", db=SUB_DB)},
    doku=dict(db=-18))
TARZLAR["akan_piyano"] = dict(
    ad="Akan Piyano (Markov)", modlar=["ionian", "lydian", "aeolian", "dorian"], bpm=(52, 62), akor_bar=2, enerji=0.85,
    uzay="Cirrus Major", salon=3.0, lufs=-16.5, parlaklik=-2.0, egim=0.3,
    partiler={
        "piyano": dict(tip="markov", aralik=(60, 84), bolumler=ICLER, yogunluk=0.7, vel=0.3),
        "sol_el": dict(tip="sol_el", bolumler=ICLER, vel=0.22),
        "pad": dict(tip="pad", aralik=(48, 72), ses=4, vel=0.45),
        "yaylilar": dict(tip="pad", aralik=(50, 74), ses=3, vel=0.28, esik=0.5),
        "canlar": dict(tip="dongu", aralik=(74, 91), bolumler=["B", "C", "kapanis"], n=2, esik=0.55, periyot=(19.0, 37.0)),
        "sub": dict(tip="bas", aralik=(26, 38), vel=0.5, esik=0.4),
    },
    ses={"piyano": dict(cal="piyano", bus="piyano", db=0), "sol_el": dict(cal="piyano", bus="piyano", db=-5),
         "pad": dict(cal="vital:analog", bus="pad", db=-9), "yaylilar": dict(cal="yaylilar", bus="yaylilar", db=-7),
         "canlar": dict(cal="dongu:vibrafon,el_cani", bus="canlar", db=-15), "sub": dict(cal="sub", bus="sub", db=SUB_DB)},
    doku=dict(db=-19))
# a piece of nothing but a sleep sound (no music): white / pink / brown noise, a fan, rain, surf or wind -- written by
# gurultu_parca(), in chunks, at a quiet loudness (Spotify turns loud tracks down and leaves quiet ones as they are).
# Spotify pays a "noise" recording only from two minutes (2024 royalty rules), so the generator refuses anything shorter
SADECE_GURULTU_DK = 2.0
GURULTU_TURLERI = ["pembe", "beyaz", "kahve", "fan", "yagmur", "okyanus", "ruzgar"]
TARZLAR["gurultu"] = dict(ad="Sadece Gürültü / Doğa", sadece_gurultu=True, doga="pembe", lufs=-20.0, modlar=[], bpm=(0, 0))
GURULTU_AD = {"beyaz": "White Noise", "pembe": "Pink Noise", "kahve": "Brown Noise", "fan": "Fan Sound",
              "yagmur": "Rain Sounds", "okyanus": "Ocean Waves", "ruzgar": "Wind Sounds"}
GURULTU_SIFAT = ["Soft", "Deep", "Gentle", "Quiet", "Calm", "Steady", "Smooth", "Night", "Warm", "Low", "Even", "Still"]
GURULTU_SON = ["for Sleep", "at Night", "for Deep Rest", "for Focus", "for Relaxation", "for Studying", "till Morning"]
# where each bus sits and how much of it each space gets (dB re the bus); every return is band-limited
BUSLAR = {"piyano": dict(salon=-9, uzay=-15, eko=-21), "yaylilar": dict(salon=-6, uzay=-11, eko=-99),
          "pad": dict(salon=-99, uzay=-10, eko=-99), "canlar": dict(salon=-8, uzay=-3, eko=-10),
          "doku": dict(salon=-99, uzay=-8, eko=-99), "sub": dict(salon=-99, uzay=-99, eko=-99),
          "kase": dict(salon=-9, uzay=-6, eko=-99), "arp": dict(salon=-7, uzay=-10, eko=-18),
          "ters": dict(salon=-99, uzay=-99, eko=-99), "davul": dict(salon=-18, uzay=-99, eko=-99),
          "keys": dict(salon=-12, uzay=-17, eko=-24), "govde": dict(salon=-14, uzay=-16, eko=-99)}
SIFAT = ["Quiet", "Still", "Slow", "Soft", "Pale", "Distant", "Gentle", "Silver", "Amber", "Northern", "Faint", "Drifting",
         "Velvet", "Weightless", "Golden", "Misty", "Winter", "Morning", "Evening", "Calm", "Open", "Wide", "Warm", "Clear",
         "Hidden", "Low", "Late", "Lucid", "Hushed", "Tender"]
ISIM = ["Harbor", "Light", "Tide", "Water", "Garden", "Fields", "Rooms", "Hours", "Shore", "Horizon", "Lanterns", "Snow",
        "Rain", "River", "Clouds", "Meadow", "Glass", "Embers", "Haze", "Dawn", "Lake", "Moss", "Fog", "Stars", "Valley",
        "Windows", "Letters", "Breath", "Echoes", "Pines", "Sails", "Orbit", "Coast", "Petals", "Silence", "Island"]
ZAMAN = ["at Dawn", "at Dusk", "after Rain", "in Winter", "at Night", "in Spring", "before Sleep", "in the Fog"]
# a style that names its pieces from its own words: (adjectives, nouns, endings)
KELIMELER = {"kayip": (["Lost", "Drifting", "Distant", "Silent", "Weightless", "Fading", "Endless", "Hollow", "Pale", "Last",
                        "Far", "Slow", "Frozen", "Lonely", "Quiet", "Faint", "Cold", "Sleeping", "Wandering", "Forgotten",
                        "Outer", "Dim"],
                       ["Orbit", "Signal", "Starlight", "Nebula", "Horizon", "Satellite", "Comet", "Moon", "Station",
                        "Transmission", "Gravity", "Stardust", "Stars", "Eclipse", "Aurora", "Pulsar", "Constellation",
                        "Void", "Planet", "Drift", "Beacon", "Cosmos", "Meteor", "Sky", "Light"],
                       ["Beyond the Stars", "Far from Earth", "in Zero Gravity", "after the Last Signal", "between the Stars",
                        "past the Moon", "at the Edge of the Sky", "in Deep Space", "Light Years Away", "out of Reach"]),
             # the dreamscape channel's vocabulary (its titles' words counted: memories, lost, winter, dreams, alone,
             # cold, silence, distant, rain, snow, fading...) -- words, never its titles; written in lower case there
             "ruya": (["fading", "distant", "lost", "silent", "lonely", "cold", "empty", "quiet", "endless", "forgotten",
                       "hollow", "pale", "soft", "broken", "last", "familiar", "sleepless", "drifting", "frozen", "hidden",
                       "late", "weightless", "numb", "faded", "warm", "slow", "far"],
                      ["memories", "dreams", "winter", "snow", "rain", "light", "nights", "hours", "rooms", "echoes",
                       "silence", "skies", "stars", "waves", "letters", "places", "summers", "hallways", "mornings",
                       "streets", "windows", "clouds", "years", "afternoons", "streetlights", "seasons", "tides"],
                      ["we left behind", "of another life", "in the snow", "before sunrise", "after you", "at 4am",
                       "from another room", "under water", "that never ended", "we used to know", "in slow motion",
                       "far from home", "in the rain", "of a quiet town", "between dreams"],
                      ["afterglow", "nostalgia", "solitude", "reverie", "stillness", "haze", "evermore", "lullaby",
                       "homesick", "tidal", "overcast", "dusk", "nightfall", "wistful", "undertow"])}
# the sleep styles: bedtime words (adjectives, nouns, endings, single words)
_UYKU_KEL = (["Sleepy", "Drowsy", "Hushed", "Soft", "Quiet", "Gentle", "Slow", "Still", "Moonlit", "Velvet", "Tender", "Calm",
              "Warm", "Dim", "Faint", "Silver", "Late", "Low"],
             ["Lullaby", "Moon", "Pillow", "Night", "Dream", "Lantern", "Blanket", "Stars", "Cradle", "Slumber", "Harbor",
              "Window", "Candle", "Meadow", "Tide", "Clouds", "Hours", "Garden"],
             ["before Sleep", "at Midnight", "under the Moon", "in the Dark", "all Night", "by the Window", "at Bedtime",
              "after Dusk", "till Morning"],
             ["Nightfall", "Bedtime", "Drift", "Hush", "Lullaby", "Slumber", "Stillness", "Evenfall"])
for _k in ("uyku_ninni", "uyku_faz", "gece_arpi", "akan_piyano"):
    KELIMELER[_k] = _UYKU_KEL


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def lufs(x):
    try:
        v = pyloudnorm.Meter(SR).integrated_loudness(np.asarray(x).T.astype(np.float64))
    except ValueError:
        return -120.0
    return float(v) if np.isfinite(v) else -120.0


def baslik_uret(rng, mevcut, kelimeler=None):
    """a title from the words (adjective noun / noun ending; a style with a fourth list sometimes takes one word)"""
    sifat, isim, zaman = (kelimeler or (SIFAT, ISIM, ZAMAN))[:3]
    tek = kelimeler[3] if kelimeler and len(kelimeler) > 3 else None
    for _ in range(200):
        r = rng.random()
        if tek and r < 0.2:
            b = str(rng.choice(tek))
            if b.lower() not in mevcut:
                return b
            continue
        if r < 0.7:
            b = f"{rng.choice(sifat)} {rng.choice(isim)}"
        else:
            b = f"{rng.choice(isim)} {rng.choice(zaman)}"
        if b.lower() not in mevcut:
            return b
    return f"{rng.choice(sifat)} {rng.choice(isim)} {int(rng.integers(2, 9))}"


def yerlestir(x, pan=0.0, genislik=1.0):
    """balance a stereo part to `pan` (-1..1, equal power) and scale its side by `genislik`"""
    m, s = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2 * genislik
    l, r = m + s, m - s
    a = (pan + 1) * np.pi / 4
    return np.stack([l * np.cos(a) * np.sqrt(2), r * np.sin(a) * np.sqrt(2)]).astype(np.float32)


def otomasyon_egrisi(pts, n):
    t = np.arange(n) / SR
    return np.interp(t, [p[0] for p in pts], [p[1] for p in pts]).astype(np.float32)


def dondur(x, rng, periyot=(45.0, 80.0), derinlik=0.6):
    """a part circling slowly round the listener: its balance swung by a slow sine (one turn every 45-80 s, its own
    phase), equal power -- the stars pass overhead"""
    n = x.shape[1]
    pan = derinlik * np.sin(2 * np.pi * np.arange(n) / SR / float(rng.uniform(*periyot)) + rng.uniform(0, 2 * np.pi))
    a = (pan + 1) * np.pi / 4
    m, s = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2
    return np.stack([(m + s) * np.cos(a) * np.sqrt(2), (m - s) * np.sin(a) * np.sqrt(2)]).astype(np.float32)


def surukle(x, rng, cent):
    """weightless: the part's pitch wandering `cent` cents up and down, one slow swing every 30-80 s with no fixed
    period, as a modulated fractional delay (both channels together: the image stays put) -- a held chord that never
    quite holds still, its partials smeared over a few hertz instead of standing as lines"""
    n = x.shape[1]; t = np.arange(n) / SR
    f = float(rng.uniform(0.0125, 0.033))
    d0 = cent / 1200 * np.log(2) / (2 * np.pi * f)                               # the delay swing for `cent` at f Hz
    d = d0 * np.sin(2 * np.pi * f * t + rng.uniform(0, 2 * np.pi)) * sentez.yavas(n, rng, 0.01, 0.6)
    idx = np.clip(np.arange(n) - (d + 2 * d0) * SR, 0, n - 1)
    return np.stack([np.interp(idx, np.arange(n), c) for c in x]).astype(np.float32)


_SETS = {}


def set_al(ad):
    if ad not in _SETS:
        a, r, u = SETLER[ad]
        _SETS[ad] = Set(ad, attack=a, release=r, uzun=u)
    return _SETS[ad]


def cal(cal_tipi, notes, n, skor, rng, piyano, ayar=None):
    """a part's notes played on its instrument -> stereo, n samples; `ayar` the part's sound settings (atak / birak
    for a Vital part or the sine floor)"""
    ayar = ayar or {}
    if not notes:
        return np.zeros((2, n), np.float32)
    if cal_tipi.startswith("davul:"):
        return davul_cal(cal_tipi[6:], [nt[:4] for nt in notes], n, rng)
    if cal_tipi == "piyano":
        return piyano.cal([nt[:4] for nt in notes], n)
    if cal_tipi == "yaylilar":                                                  # an orchestra's seats by register
        out = np.zeros((2, n), np.float32)
        for ad, lo, hi, pan in (("cello", 0, 55, 0.35), ("viyola", 55, 65, 0.1), ("keman", 65, 128, -0.3)):
            part = [nt[:4] for nt in notes if lo <= nt[1] < hi]
            if part:
                out += yerlestir(set_al(ad).cal(part, n), pan, 0.8)
        return out
    if cal_tipi.startswith("set:"):
        return set_al(cal_tipi[4:]).cal([nt[:4] for nt in notes], n)
    if cal_tipi == "sub":
        return sentez.sub([nt[:4] for nt in notes], n, attack=ayar.get("atak", 1.5), release=ayar.get("birak", 3.0),
                          rng=rng)
    if cal_tipi == "kase":
        return sentez.kase([nt[:4] for nt in notes], n, rng)
    if cal_tipi.startswith("vital:"):
        return sentez.vital_cal(cal_tipi[6:], [nt[:4] for nt in notes], n, bpm=skor.bpm,
                                envelope_1_attack=ayar.get("atak", 2.2), envelope_1_release=ayar.get("birak", 4.0))
    if cal_tipi.startswith("dongu:"):                                            # each loop its own instrument and seat
        sets = cal_tipi[6:].split(",")
        out = np.zeros((2, n), np.float32)
        ids = sorted({nt[4] for nt in notes})
        for j, i in enumerate(ids):
            part = [nt[:4] for nt in notes if nt[4] == i]
            pan = -0.6 + 1.2 * j / max(1, len(ids) - 1) if len(ids) > 1 else 0.0
            out += yerlestir(set_al(sets[j % len(sets)]).cal(part, n), pan, 1.0)
        return out
    raise ValueError(cal_tipi)


def doku(skor, n, piyano, rng):
    """the halo: each chord's voicing struck softly on the piano and Paulstretched across the chord, cross-faded"""
    out = np.zeros((2, n), np.float32); onceki = None
    for a in skor.akorlar:
        ses = beste.ses_ver(a.pcs, a.kok, a.kalite, onceki, 55, 79, 4); onceki = ses
        L = a.t1 - a.t0
        chord = piyano.cal([(0.0, m, 0.3, 4.0) for m in ses], int(5.0 * SR))
        st = sentez.paul(chord, (L + 6.0) / 5.0, pencere=0.4, rng=rng)
        m = st.shape[1]; f = min(int(3.0 * SR), m // 3)
        env = np.ones(m, np.float32); env[:f] = np.linspace(0, 1, f) ** 2; env[-f:] = np.linspace(1, 0, f) ** 2
        i = int(max(0.0, a.t0 - 1.5) * SR); e = min(n, i + m)
        out[:, i:e] += (st * env)[:, :e - i]
    return out


def ters(skor, n, piyano, tarz, rng, bolumler=("B", "C")):
    """reverse swells: before each named section the chord it opens on, struck softly on the piano and drowned in the
    big space, played backwards so its tail grows into that downbeat -- the producer's way into a new section"""
    out = np.zeros((2, n), np.float32)
    for b in skor.bolumler:
        if b.ad not in bolumler or b.t0 < 8.0:
            continue
        a = skor.akor_at(b.t0 + 0.01)
        ses = beste.ses_ver(a.pcs, a.kok, a.kalite, None, 60, 79, 4)
        x = piyano.cal([(0.0, m, 0.35, 3.0) for m in ses], int(7.0 * SR))
        w = run(plug("ValhallaSupermassive.vst3", mode=tarz.get("uzay", "Cirrus Major"), mix=100.0, delaysync="Msec",
                     delay_ms=180.0, feedback=80.0, density=80.0, width=100.0, lowcut=250.0, highcut=8000.0,
                     modrate=0.25, moddepth=40.0), x)
        L = int(5.0 * SR); y = w[:, :L][:, ::-1].copy()
        y *= np.linspace(0.0, 1.0, L, dtype=np.float32) ** 1.5                  # grows into the downbeat
        e = int((b.t0 - 0.03) * SR); a0 = max(0, e - L)
        out[:, a0:e] += y[:, L - (e - a0):]
    return out


def acilis(x, skor, kapali=1500.0, acik=9000.0):
    """the pads' filter following the form: a 12 dB/oct low-pass whose corner moves with the section's energy
    (closed in the quiet ones, open at the high point), applied as a smoothed gain over the STFT -- no zipper"""
    import librosa
    hop = 1024; nfft = 4096
    f = librosa.fft_frequencies(sr=SR, n_fft=nfft)
    e_pts = [(b.t0, b.enerji) for b in skor.bolumler] + [(skor.sure, skor.bolumler[-1].enerji)]
    out = []
    for c in x:
        S = librosa.stft(c, n_fft=nfft, hop_length=hop)
        t = librosa.frames_to_time(np.arange(S.shape[1]), sr=SR, hop_length=hop)
        e = np.interp(t, [p[0] for p in e_pts], [p[1] for p in e_pts])
        e = np.convolve(np.pad(e, 40, mode="edge"), np.hanning(81) / np.hanning(81).sum(), mode="valid")  # ~2 s glide
        fc = kapali * (acik / kapali) ** np.clip((e - 0.2) / 0.6, 0.0, 1.0)
        G = 1.0 / np.sqrt(1.0 + (f[:, None] / fc[None, :]) ** 4)
        out.append(librosa.istft(S * G, hop_length=hop, length=len(c)))
    return np.stack(out).astype(np.float32)


def doga_katmani(tur, n, rng):
    if tur == "okyanus":
        return sentez.dalga(n, rng)
    if tur == "yagmur":
        return sentez.yagmur(n, rng)
    if tur == "ruzgar":
        return sentez.ruzgar(n, rng)
    if tur in sentez.GURULTULER:                                                # 2026-12: white / pink / brown / fan
        return sentez.GURULTULER[tur](n, rng)
    return None


def bus_isle(ad, x, tarz):
    """the bus inserts: EQ for the part's place, a little tape warmth on the piano, a gentle leveller"""
    q = "FabFilter/FabFilter Pro-Q 4.vst3"
    if ad == "piyano":
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=45.0,
                     band_1_slope="12 dB/oct", band_2_used="Used", band_2_shape="Bell", band_2_frequency=280.0, band_2_q=0.8,
                     band_2_gain=-2.5, band_3_used="Used", band_3_shape="High Shelf",
                     band_3_frequency=3500.0 if tarz.get("kece") else 6500.0, band_3_q=0.7,
                     band_3_gain=-5.0 if tarz.get("kece") else -3.0), x)
        x = run(plug("FabFilter/FabFilter Saturn 2.vst3", band_1_style="Warm Tape", band_1_drive=12.0, mix=25.0,
                     high_quality_mode="Good"), x)
        x = run(plug("FabFilter/FabFilter Pro-C 2.vst3", style="Opto", threshold=-26.0, ratio=2.0, knee=18.0, attack=15.0,
                     release=250.0, auto_gain=False), x)
    elif ad == "yaylilar":
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=38.0,
                     band_1_slope="12 dB/oct", band_2_used="Used", band_2_shape="Bell", band_2_frequency=2600.0, band_2_q=1.0,
                     band_2_gain=-2.0, band_3_used="Used", band_3_shape="High Shelf", band_3_frequency=9000.0,
                     band_3_q=0.7, band_3_gain=-3.0), x)
    elif ad == "pad":
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=70.0,
                     band_1_slope="12 dB/oct", band_2_used="Used", band_2_shape="High Cut", band_2_frequency=9000.0,
                     band_2_slope="12 dB/oct", band_3_used="Used", band_3_shape="Bell", band_3_frequency=350.0,
                     band_3_q=0.7, band_3_gain=-1.5), x)
    elif ad == "canlar":
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=220.0,
                     band_1_slope="12 dB/oct", band_2_used="Used", band_2_shape="High Shelf", band_2_frequency=8000.0,
                     band_2_q=0.7, band_2_gain=-3.0), x)
    elif ad == "sub":                                                           # only the floor: no space, no top
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=27.0,
                     band_1_slope="24 dB/oct", band_2_used="Used", band_2_shape="High Cut", band_2_frequency=140.0,
                     band_2_slope="24 dB/oct"), x)
    elif ad == "kase":                                                          # the bowls' fundamentals stay
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=60.0,
                     band_1_slope="12 dB/oct", band_2_used="Used", band_2_shape="High Shelf", band_2_frequency=9000.0,
                     band_2_q=0.7, band_2_gain=-2.0), x)
    elif ad == "arp":                                                           # a harp playing the left hand's figures
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=40.0,
                     band_1_slope="12 dB/oct", band_2_used="Used", band_2_shape="Bell", band_2_frequency=300.0,
                     band_2_q=0.8, band_2_gain=-1.5), x)
    elif ad == "davul":                                                         # dusty: dark, taped, held together
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=35.0,
                     band_1_slope="12 dB/oct", band_2_used="Used", band_2_shape="High Cut", band_2_frequency=7000.0,
                     band_2_slope="12 dB/oct"), x)
        x = run(plug("FabFilter/FabFilter Saturn 2.vst3", band_1_style="Old Tape", band_1_drive=18.0, mix=40.0,
                     high_quality_mode="Good"), x)
        x = run(plug("FabFilter/FabFilter Pro-C 2.vst3", style="Punch", threshold=-22.0, ratio=3.0, knee=12.0, attack=8.0,
                     release=120.0, auto_gain=False), x)
    elif ad == "keys":
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=90.0,
                     band_1_slope="12 dB/oct", band_2_used="Used", band_2_shape="High Cut", band_2_frequency=6500.0,
                     band_2_slope="12 dB/oct"), x)
        x = run(plug("FabFilter/FabFilter Saturn 2.vst3", band_1_style="Warm Tape", band_1_drive=14.0, mix=30.0,
                     high_quality_mode="Good"), x)
    elif ad == "doku":
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=120.0,
                     band_1_slope="12 dB/oct", band_2_used="Used", band_2_shape="High Cut", band_2_frequency=7000.0,
                     band_2_slope="12 dB/oct"), x)
    elif ad == "govde":                                                         # the warm body under the pads (dreamscape)
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut", band_1_frequency=35.0,
                     band_1_slope="24 dB/oct", band_2_used="Used", band_2_shape="High Cut", band_2_frequency=420.0,
                     band_2_slope="12 dB/oct"), x)
    lp = tarz.get("bus_lp", {}).get(ad)
    if lp:                                                                      # a style that darkens this bus
        x = run(plug(q, processing_mode="Natural Phase", band_1_used="Used", band_1_shape="High Cut",
                     band_1_frequency=float(lp), band_1_slope="12 dB/oct"), x)
    return x


def mekanlar(sends, skor, tarz):
    """the three shared spaces, each fed its own send sum: a hall, a vast modulated space, a dark tape echo; a style
    may lengthen the space (uzay_ayar) and the echo (eko_ayar)"""
    out = {}
    ua = {"delay_ms": 240.0, "feedback": 82.0, **tarz.get("uzay_ayar", {})}
    ea = {"vurus": 1.5, "feedback": 42.0, **tarz.get("eko_ayar", {})}
    if "salon" in sends:
        s = sentez.bp(sends["salon"], 180.0, 9500.0)
        out["salon"] = run(plug("FabFilter/FabFilter Pro-R 2.vst3", style="Modern", space=tarz.get("salon", 3.2),
                                decay_rate=100.0, distance=55.0, brightness=-25.0, character=20.0, stereo_width=110.0,
                                predelay=22.0, mix=100.0), s)
    if "uzay" in sends:
        s = sentez.bp(sends["uzay"], 220.0, 8000.0)
        out["uzay"] = run(plug("ValhallaSupermassive.vst3", mode=tarz.get("uzay", "Cirrus Major"), mix=100.0, delaysync="Msec",
                               delay_ms=ua["delay_ms"], feedback=ua["feedback"], density=70.0, width=100.0, lowcut=200.0,
                               highcut=6500.0, modrate=0.25, moddepth=45.0), s)
    if tarz.get("parilti") and "uzay" in out:                                   # shimmer: the tail an octave up, re-spaced
        sh = sentez.parilti(out["uzay"], None)
        out["parilti"] = run(plug("ValhallaSupermassive.vst3", mode=tarz.get("uzay", "Cirrus Major"), mix=100.0,
                                  delaysync="Msec", delay_ms=240.0, feedback=85.0, density=70.0, width=100.0, lowcut=600.0,
                                  highcut=9000.0, modrate=0.3, moddepth=50.0), sh) * 10 ** (tarz["parilti"] / 20)
    if "eko" in sends:
        s = sentez.bp(sends["eko"], 300.0, 6000.0)
        q = 60.0 / skor.bpm
        out["eko"] = run(plug("FabFilter/FabFilter Timeless 3.vst3", delay_sync="Free", delay_time=q * (1000.0 * ea["vurus"]),
                              ping_pong="Ping Pong L-R", feedback=ea["feedback"], mix=100.0), s)
    return out


def esle(x, guc=ESLE_GUC, sinir=ESLE_SINIR, referans=None):
    """the reference-match EQ a mastering engineer reaches for (Pro-Q 4's EQ Match): the mix's 1/3-octave balance
    (olc.bantlar) against the median of the 14 calm references (or a style's own: data/referans_<name>.json), `guc`
    of the difference, each band within +-`sinir` dB, smoothed over neighbours, 40 Hz - 16 kHz only, as one
    linear-phase FIR (no phase smear, its delay removed)"""
    from scipy.signal import fftconvolve, firwin2
    yol = olc.REF.with_name(f"referans_{referans}.json") if referans else olc.REF
    ref = np.array(json.loads(yol.read_text(encoding="utf-8"))["bantlar"])
    d = np.clip(guc * (ref - np.array(olc.bantlar(x, SR))), -sinir, sinir)
    d = np.convolve(np.pad(d, 1, mode="edge"), np.ones(3) / 3, mode="valid")
    f = np.array(olc.MERKEZ)
    d[(f < 40) | (f > 16000)] = 0.0
    fr = np.concatenate([[0.0], f, [SR / 2]]); g = 10 ** (np.concatenate([[0.0], d, [0.0]]) / 20)
    taps = 4097
    h = firwin2(taps, fr / (SR / 2), g)
    y = np.stack([fftconvolve(c, h)[(taps - 1) // 2:(taps - 1) // 2 + x.shape[1]] for c in x]).astype(np.float32)
    return y, [round(float(v), 1) for v in d]


def alt_ortala(x, f):
    """the lows in the centre (a mono maker): the side channel high-passed at f, 24 dB/oct"""
    m, s = (x[0] + x[1]) / 2, sentez.hp((x[0] - x[1]) / 2, f, order=4)
    return np.stack([m + s, m - s]).astype(np.float32)


def master(x, hedef, parlaklik, rng, esleme=True, alcak_gecis=None, wow=2.5, referans=None, esle_guc=ESLE_GUC,
           esle_sinir=ESLE_SINIR, alt_mono=None, yan_db=0.0, alt_kesim=28.0):
    if yan_db:                                                                  # a narrower image (side gain)
        m_, s_ = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2 * 10 ** (yan_db / 20)
        x = np.stack([m_ + s_, m_ - s_]).astype(np.float32)
    if esleme:                                                                  # toward the references first, then the
        x, _ = esle(x, esle_guc, esle_sinir, referans)                          # style's own shelf keeps its colour
    ek = dict(band_3_used="Used", band_3_shape="High Cut", band_3_frequency=float(alcak_gecis),
              band_3_slope="12 dB/oct") if alcak_gecis else {}
    eq = plug("FabFilter/FabFilter Pro-Q 4.vst3", processing_mode="Natural Phase", band_1_used="Used", band_1_shape="Low Cut",
              band_1_frequency=float(alt_kesim), band_1_slope="24 dB/oct", band_2_used="Used", band_2_shape="High Shelf",
              band_2_frequency=10000.0, band_2_q=0.7, band_2_gain=float(parlaklik), **ek)
    x = run(eq, x)
    if alt_mono:
        x = alt_ortala(x, alt_mono)
    x = sentez.bant(x, rng, wow_cent=wow)
    x = (x * 10 ** ((-20 - lufs(x)) / 20)).astype(np.float32)
    x = run(plug("FabFilter/FabFilter Pro-C 2.vst3", style="Mastering", threshold=-27.0, ratio=1.5, knee=18.0, attack=30.0,
                 release=300.0, auto_gain=False), x)
    gain = hedef - lufs(x) + 0.5
    out = x
    for _ in range(6):
        lim = plug("FabFilter/FabFilter Pro-L 2.vst3", style="Transparent", gain=float(np.clip(gain, 0, 30)),
                   output_level=-1.0, oversampling="4x", true_peak_limiting=True)
        if gain < 0:                                                            # quieter than the target already
            out = run(lim, (x * 10 ** (gain / 20)).astype(np.float32))
        else:
            out = run(lim, x)
        miss = hedef - lufs(out)
        if abs(miss) < 0.2:
            break
        gain += miss
    return out


def solma(x, giris=2.5, cikis=10.0):
    n = x.shape[1]; g = np.ones(n, np.float32)
    a = int(giris * SR); b = int(cikis * SR)
    g[:a] = np.linspace(0, 1, a) ** 2
    g[n - b:] = np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return x * g


def gercek_tepe(x):
    """true peak (dBTP, 4x oversampled), 30 s at a time with a little overlap: an hour at 4x would not fit in memory"""
    import soxr
    pk, adim, pay = 0.0, 30 * SR, SR // 10
    for i in range(0, x.shape[1], adim):
        seg = x[:, max(0, i - pay):i + adim + pay]
        pk = max(pk, float(np.abs(soxr.resample(seg.T, SR, SR * 4)).max()))
    return float(20 * np.log10(pk + 1e-12))


def kontrol(wav, m=None):
    """the checks: the decoder-comb test always (ai_izi.py, numpy only); SONICS and Audiobox Aesthetics when they are
    installed (pip install -r requirements-kontrol.txt). A failed check is reported, never fatal"""
    import ai_izi
    out = {}
    try:
        out["ai_izi"] = ai_izi.incele(str(wav), sonics=True)
    except Exception as e:                                                      # noqa: BLE001
        out["ai_izi"] = {"hata": repr(e)}
    try:
        out["audiobox"] = audiobox(wav)
    except Exception as e:                                                      # noqa: BLE001
        out["audiobox"] = {"hata": repr(e)}
    return out


def audiobox(wav):
    """Audiobox Aesthetics (Meta, CC-BY 4.0): PQ production quality, PC complexity, CE enjoyment, CU usefulness, 1-10;
    a 4-minute stretch from the middle of a long piece (it holds the whole input in memory)"""
    try:
        import torch
        from audiobox_aesthetics.infer import initialize_predictor
    except ImportError:
        return {"atlandi": "audiobox-aesthetics kurulu degil"}
    y, sr = sf.read(str(wav), dtype="float32", always_2d=True)
    if y.shape[0] > 6 * 60 * sr:
        a = y.shape[0] // 2 - 2 * 60 * sr
        y = y[a:a + 4 * 60 * sr]
    s = initialize_predictor().forward([{"path": torch.from_numpy(np.ascontiguousarray(y.T)), "sample_rate": sr}])[0]
    return {k: round(float(v), 2) for k, v in s.items()}


# lo-fi kits from FL Studio's own packs (Ogg in WAV, read by fl_oku) when FL Studio is installed: round kicks, soft
# rims / snares, dull hats; otherwise the same hits synthesised (sentez.davul_ornek)
KITLER = {"a": {36: "Kicks/FPC 2 Kick.wav", 38: "Snares/RD Rim.wav", 42: "Hats/Grv CH 04.wav"},
          "b": {36: "Kicks/Ekit Kick.wav", 38: "Snares/FPC Snare 2.wav", 42: "Hats/Ekit 2 Hat.wav"},
          "c": {36: "Kicks/Alma Kick.wav", 38: "Snares/FPC Rim.wav", 42: "Hats/Ekit 3 Hat.wav"}}


def davul_cal(kit, notes, n, rng):
    """the drum hits on their one-shots: velocity as a curve, each hit a hair sharp or flat (a played kit is never
    twice the same)"""
    import soxr
    kok = ayarlar.fl_davul()
    out = np.zeros((2, n), np.float32)
    for t, p, v, d in notes:
        rel = KITLER[kit].get(int(p))
        if rel is None:
            continue
        if kok is not None and (kok / rel).exists():
            y = fl_oku(str(kok / rel))
            KULLANIM["FL Studio davul"] = "eklenti"
        else:
            y = sentez.davul_ornek(int(p), rng)
            if KULLANIM.get("FL Studio davul") != "eklenti":
                KULLANIM["FL Studio davul"] = "yedek"
        r = 2 ** (rng.normal(0, 0.12) / 12)
        y = soxr.resample(y.T, SR * r, SR).T.astype(np.float32) if abs(r - 1) > 1e-4 else y
        i = int(max(0.0, t) * SR); L = min(y.shape[1], n - i)
        if L > 0:
            out[:, i:i + L] += y[:, :L] * (v ** 1.4)
    return out


# each piece picks its own sounds from these (all measured before): "ses.<part>.cal" / a style key -> alternatives
PALETLER = {
    "piyano": {"ses.pad.cal": ["vital:analog", "vital:yayli", "vital:salomon"],
               "ses.canlar.cal": ["dongu:vibrafon,el_cani,glokenspil", "dongu:arp,vibrafon", "dongu:el_cani,kalimba"],
               "uzay": ["Cirrus Major", "Gemini", "Andromeda"], "salon": [2.6, 3.2, 3.8]},
    "solo": {"salon": [1.4, 1.8, 2.3], "kece": [False, False, True], "uzay": ["Cirrus Major", "Andromeda"]},
    "uyku": {"ses.pad.cal": ["vital:salomon", "vital:salomon", "vital:analog"], "uzay": ["Large Magellanic Cloud", "Cirrus Major"],
             "ses.canlar.cal": ["dongu:vibrafon,el_cani", "dongu:arp,el_cani"]},
    "uzay": {"ses.pad.cal": ["vital:analog", "vital:derin"], "ses.derin.cal": ["vital:derin", "vital:salomon"],
             "uzay": ["Andromeda", "Cirrus Major", "Large Magellanic Cloud"], "parilti": [None, None, -10.0]},
    "doga": {"ses.kalimba.cal": ["set:kalimba", "set:kalimba", "set:arp"], "ses.pad.cal": ["vital:salomon", "vital:analog"]},
    "sinema": {"ses.pad.cal": ["vital:yayli", "vital:analog"], "uzay": ["Cirrus Major", "Andromeda", "Gemini"],
               "salon": [3.2, 3.6, 4.2]},
    "kristal": {"ses.melodi.cal": ["set:vibrafon", "set:vibrafon", "set:arp"], "ses.pad.cal": ["vital:derin", "vital:analog"],
                "parilti": [-8.0, -11.0]},
    "lofi": {"ses.davul.cal": ["davul:a", "davul:b", "davul:c"], "ses.melodi.cal": ["piyano", "piyano", "set:vibrafon"]},
    "meditasyon": {"ses.pad.cal": ["vital:salomon", "vital:salomon", "vital:analog"],
                   "uzay": ["Large Magellanic Cloud", "Andromeda"]},
    # the four slowest-blooming, longest Supermassive modes measured (bloom 1.3-2.0 s, T60 26-53 s)
    "kayip": {"ses.pad.cal": ["vital:analog", "vital:derin", "vital:salomon"],
              "ses.sinyal.cal": ["piyano", "piyano", "set:vibrafon", "set:el_cani"],
              "uzay": ["Triangulum", "Andromeda", "Great Annihilator", "Large Magellanic Cloud"]},
    # dreamscape, seed 23 A/B: the piano hook scored best (PQ 7.44 / CE 7.10), a bell hook sits closest to the channel
    # (band distance 2.8-3.5 dB vs 5.5, the top's air back) at PQ 7.30; Salomon PQ 7.51; Cirrus Major PQ 7.64 /
    # CE 7.36 (darker); the harp pulse 7.17 / 6.81. Out: Vital plucks (PQ 6.42), Float Chords (6.19), Damped Horn pad
    "ruya": {"ses.pad.cal": ["vital:analog", "vital:salomon"],
             "ses.kanca": [dict(cal="piyano", bus="piyano", db=-2), dict(cal="piyano", bus="piyano", db=-2),
                           dict(cal="set:vibrafon", bus="canlar", db=-2), dict(cal="set:el_cani", bus="canlar", db=-2)],
             "ses.nabiz.cal": ["piyano", "piyano", "piyano", "set:arp"],
             "uzay": ["Andromeda", "Cirrus Major", "Triangulum"]},
}
PALETLER["ruya_yavas"] = PALETLER["ruya"]
PALETLER["uyku_ninni"] = {"ses.pad.cal": ["vital:salomon", "vital:salomon", "vital:analog"],
                          "ses.ninni.cal": ["piyano", "piyano", "set:vibrafon"],
                          "uzay": ["Large Magellanic Cloud", "Cirrus Major"], "salon": [3.0, 3.4, 3.8]}
PALETLER["uyku_faz"] = {"ses.pad.cal": ["vital:salomon", "vital:analog"],
                        "ses.faz.cal": ["dongu:kalimba,arp", "dongu:arp,vibrafon"],
                        "uzay": ["Large Magellanic Cloud", "Andromeda"]}
PALETLER["gece_arpi"] = {"ses.pad.cal": ["vital:salomon", "vital:analog", "vital:derin"],
                         "uzay": ["Cirrus Major", "Gemini", "Large Magellanic Cloud"], "salon": [2.8, 3.2, 3.8]}
PALETLER["akan_piyano"] = {"ses.pad.cal": ["vital:analog", "vital:yayli", "vital:salomon"],
                           "uzay": ["Cirrus Major", "Gemini", "Andromeda"], "salon": [2.6, 3.0, 3.6]}


def palet(ad, tarz, tohum):
    """a copy of the style with this piece's own sounds (PALETLER), picked by its seed -> (style, the picks)"""
    import copy
    t = copy.deepcopy(tarz); rng = np.random.default_rng(tohum + 77); secim = {}
    for yol, secenek in PALETLER.get(ad, {}).items():
        v = secenek[int(rng.integers(len(secenek)))]
        parca = yol.split(".")
        hedef = t
        for k in parca[:-1]:
            hedef = hedef.get(k, {})
        if parca[0] == "ses" and parca[1] not in t["ses"]:
            continue
        if v is None:
            hedef.pop(parca[-1], None)
        else:
            hedef[parca[-1]] = v
        secim[yol] = v
    return t, secim


def bolum(tarz, sure_s, tohum, ton, mod, bpm, doga, kat):
    """one movement: composed, played, mixed and mastered -> (stereo, the score, each part's level)"""
    rng = np.random.default_rng(tohum + 1)
    log("beste: armoni, form, melodi")
    yavas = float(np.random.default_rng(tohum + 3).uniform(*tarz["yavaslat"])) if tarz.get("yavaslat") else None
    if yavas:                                                                   # written shorter and higher: the slowing
        sure_s *= yavas                                                         # brings both back (a key asked for is
        if ton is not None:                                                     # met within half a semitone, off-grid)
            ton = (ton + int(round(-12 * np.log2(yavas)))) % 12
    skor = beste.yaz(tarz, sure_s, tohum, ton=ton, mod=mod, bpm=bpm)
    oz = skor.ozet()
    log(f"beste: {oz['ton']}, {oz['bpm']} BPM, {len(skor.akorlar)} akor, {sum(oz['notalar'].values())} nota")
    n = int((skor.sure + 12.0) * SR)

    piyano = Piyano(release=1.6, rezonans_db=-16.0)
    buslar, seviyeler = {}, {}
    for parca, notes in skor.partiler.items():
        s = tarz["ses"][parca]
        log(f"calma: {parca} ({s['cal']}, {len(notes)} nota)")
        x = cal(s["cal"], notes, n, skor, rng, piyano, s)
        x = np.pad(x, ((0, 0), (0, max(0, n - x.shape[1]))))[:, :n]              # every part exactly n samples long
        if s.get("pedal"):                                                      # the pedal changes with each chord
            x += piyano.pedal([a.t0 for a in skor.akorlar[1:]], n, rng)
        if s.get("kayma"):
            x = surukle(x, rng, s["kayma"])
        if s.get("donme"):
            x = dondur(x, rng)
        x *= otomasyon_egrisi(skor.otomasyon[parca], n)[None]
        L = lufs(x)
        if L < -90:
            continue
        x *= 10 ** ((-23.0 + s["db"] - L) / 20)
        seviyeler[parca] = round(L, 1)
        buslar[s["bus"]] = buslar.get(s["bus"], 0) + x
    if tarz.get("doku"):
        log("calma: doku (piyano akorlari Paulstretch)")
        x = doku(skor, n, piyano, rng)
        x *= otomasyon_egrisi([(0, 0.0), (8.0, 1.0), (skor.sure - 4, 1.0), (skor.sure + 6, 0.0)], n)[None]
        if lufs(x) > -90:
            buslar["doku"] = x * 10 ** ((-23.0 + tarz["doku"]["db"] - lufs(x)) / 20)

    log("miks: bus efektleri ve mekanlar")
    sends = {"salon": 0, "uzay": 0, "eko": 0}
    kuru = np.zeros((2, n), np.float32)
    if kat:
        kat.mkdir(parents=True, exist_ok=True)
    if tarz.get("ters") is not None:
        log("calma: ters swell'ler")
        x = ters(skor, n, piyano, tarz, rng)
        if lufs(x) > -90:
            buslar["ters"] = x * 10 ** ((-23.0 + tarz["ters"] - lufs(x)) / 20)
    for ad in list(buslar):
        x = bus_isle(ad, buslar.pop(ad).astype(np.float32), tarz)
        if ad == "pad" and tarz.get("acilis"):
            x = acilis(x, skor, *tarz.get("acilis_hz", (1500.0, 9000.0)))
        if kat:
            sf.write(kat / f"bus_{ad}.wav", x.T, SR, subtype="FLOAT")
        kuru += x
        for k, db in {**BUSLAR[ad], **tarz.get("gonder", {}).get(ad, {})}.items():
            if db > -90:
                sends[k] = sends[k] + x * 10 ** (db / 20)
    sends = {k: v for k, v in sends.items() if isinstance(v, np.ndarray)}
    for k, v in mekanlar(sends, skor, tarz).items():
        if kat:
            sf.write(kat / f"mekan_{k}.wav", v.T, SR, subtype="FLOAT")
        kuru += v
    del sends
    if yavas:                                                                   # slowed + reverb: the whole mix played
        import soxr                                                             # slower, then one more hall over it
        log(f"miks: slowed x{yavas:.3f} ({12 * np.log2(yavas):+.2f} yarim ses) + reverb")
        kuru = soxr.resample(kuru.T, SR, SR / yavas, quality="VHQ").T.astype(np.float32)
        n = kuru.shape[1]
        r = run(plug("FabFilter/FabFilter Pro-R 2.vst3", style="Modern", space=4.2, decay_rate=100.0, distance=60.0,
                     brightness=-35.0, character=10.0, stereo_width=100.0, predelay=30.0, mix=100.0),
                sentez.bp(kuru, 200.0, 7000.0))
        kuru = (kuru + r * 10 ** (tarz.get("yavas_salon", -9.0) / 20)).astype(np.float32)
        skor.yavaslatma = yavas
    if doga:
        log(f"miks: doga sesi ({doga})")
        d = doga_katmani(doga, n, rng)
        if d is not None:
            kuru += d * 10 ** ((lufs(kuru) + tarz.get("doga_db", DOGA_DB) - lufs(d)) / 20)

    log("master: EQ, bant, glue, Pro-L 2")
    m = master(kuru, tarz.get("lufs", -16.0), tarz.get("parlaklik", -1.5), rng, tarz.get("esle", True),
               tarz.get("alcak_gecis"), tarz.get("wow", 2.5), referans=tarz.get("referans"),
               esle_guc=tarz.get("esle_guc", ESLE_GUC), esle_sinir=tarz.get("esle_sinir", ESLE_SINIR),
               alt_mono=tarz.get("alt_mono"), yan_db=tarz.get("yan_db", 0.0), alt_kesim=tarz.get("alt_kesim", 28.0))
    m = solma(m, 2.5, 10.0)
    # trim the silence after the last tail (-70 dBFS), keep half a second of room
    env = np.abs(m).max(0); on = env > 10 ** (-70 / 20)
    last = int(np.nonzero(on)[0].max()) if on.any() else n
    return m[:, :min(n, last + SR // 2)], skor, seviyeler


def gurultu_baslik(rng, tur, mevcut):
    """an honest title for a noise piece: what it is, in plain words (Brown Noise for Sleep)"""
    ad = GURULTU_AD.get(tur, "Ambient Sounds")
    for _ in range(100):
        r = rng.random()
        b = (f"{rng.choice(GURULTU_SIFAT)} {ad}" if r < 0.4 else f"{ad} {rng.choice(GURULTU_SON)}" if r < 0.8 else
             f"{rng.choice(GURULTU_SIFAT)} {ad} {rng.choice(GURULTU_SON)}")
        if b.lower() not in mevcut:
            return b
    return f"{ad} {int(rng.integers(2, 99))}"


def yavas_seviye(x, oran=0.85, pencere=4.0, sinir_db=12.0):
    """a slow leveller for the gusty beds (surf, wind, rain): the gain rides toward the piece's long-term RMS
    ((long / short) ** oran, at most +-sinir_db, smoothed over `pencere` s) so no wave or gust jumps out of a sleeper's
    night. Measured on 3 min beds, loudness of 3 s windows: surf -28.8..-15.2 LUFS, wind -33.7..-13.2 before"""
    from scipy.ndimage import uniform_filter1d
    p = (x.astype(np.float64) ** 2).mean(0)
    kisa = np.sqrt(uniform_filter1d(p, max(3, int(pencere * SR)), mode="nearest"))
    uzun = np.sqrt(p.mean())
    g_db = np.clip(oran * 20 * np.log10((uzun + 1e-9) / (kisa + 1e-9)), -sinir_db, sinir_db)
    g = 10 ** (uniform_filter1d(g_db, max(3, int(pencere * SR / 2)), mode="nearest") / 20)
    return (x * g.astype(np.float32)[None]).astype(np.float32)


def gurultu_parca(tarz, sure_s, tohum, tur, hedef=None):
    """a noise-only piece -> (stereo, the recipe's "beste" block). Written in chunks of at most six minutes (each its own
    seed, each brought to the target loudness, peaks held under -1 dBTP) and joined over six seconds, equal power: noise
    is stationary, so the join cannot be heard, and an hour never has to sit in memory as float64"""
    hedef = tarz.get("lufs", -20.0) if hedef is None else hedef
    CH, F = 360.0, 6.0
    k = max(1, int(np.ceil((sure_s - F) / (CH - F))))
    L = (sure_s + (k - 1) * F) / k
    log(f"beste: gurultu ({tur}), {sure_s / 60:g} dk, {k} parca")
    m = None
    for i in range(k):
        log(f"calma: {tur}" + (f" ({i + 1}/{k})" if k > 1 else ""))
        rng = np.random.default_rng(tohum + 104729 * (i + 1))
        x = doga_katmani(tur, int(L * SR), rng)
        x = np.pad(x, ((0, 0), (0, max(0, int(L * SR) - x.shape[1]))))[:, :int(L * SR)].astype(np.float32)
        if tur in ("okyanus", "ruzgar", "yagmur"):                              # gusty beds: even out the swells
            x = yavas_seviye(x)
        x *= 10 ** ((hedef - lufs(x)) / 20)
        tp = gercek_tepe(x)
        if tp > -1.0:                                                           # a gust or a drop: back under the ceiling
            x *= 10 ** ((-1.0 - tp) / 20)
        m = x if m is None else birlestir(m, x, F)
    log("miks: parcalar birlestirildi")
    m = solma(m, 3.0, 6.0)
    log(f"master: {lufs(m):.1f} LUFS")
    oz = {"ton": "-", "bpm": None, "sure": round(m.shape[1] / SR, 1), "bolumler": [], "akorlar": [], "notalar": {},
          "gurultu": tur}
    return m, oz


def birlestir(a, b, gecis):
    """b joined to the end of a over `gecis` s, equal-power (the two are unrelated: their powers add)"""
    g = int(gecis * SR)
    g = min(g, a.shape[1], b.shape[1])
    t = np.linspace(0, np.pi / 2, g, dtype=np.float32)
    mid = a[:, -g:] * np.cos(t) + b[:, :g] * np.sin(t)
    return np.concatenate([a[:, :-g], mid, b[:, g:]], axis=1)


def sonraki_no(klasor):
    m = 0
    for f in klasor.glob("*"):
        r = re.match(r"^(\d+)\s*-", f.name)
        if r:
            m = max(m, int(r.group(1)))
    return m + 1


def zincir(gurultu=False):
    """what this piece was made with, from what the machine had (eklenti.KULLANIM)"""
    if gurultu:
        return "sentezlenmis gurultu / doga sesi (acik DSP: FFT ile sekillendirilmis gurultu); hicbir asamada sinir agi yok"
    gercek = sorted(k for k, v in KULLANIM.items() if v == "eklenti")
    yedek = sorted(k for k, v in KULLANIM.items() if v == "yedek")
    parca = ["kural tabanli beste", "gercek enstruman kayitlari (Salamander, VSCO 2 CE, VCSL)"]
    if gercek:
        parca.append("eklentiler: " + ", ".join(gercek))
    if yedek:
        parca.append("dahili esdegerleri: " + ", ".join(yedek))
    return " + ".join(parca) + "; hicbir asamada sinir agi yok"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tarz", default="piyano", choices=list(TARZLAR))
    ap.add_argument("--dakika", type=float, default=5.0)
    ap.add_argument("--tohum", type=int, default=None)
    ap.add_argument("--ton", default="otomatik")
    ap.add_argument("--doga", default=None, help="yok | okyanus | yagmur | ruzgar (default: the style's)")
    ap.add_argument("--baslik", default="")
    ap.add_argument("--no", type=int, default=None)
    ap.add_argument("--cikis", default=str(TESLIM))
    ap.add_argument("--kontrol", default="evet")
    ap.add_argument("--katmanlar", default="", help="a folder: every bus (after its inserts) and space return as a wav")
    a = ap.parse_args(argv)
    t_bas = time.time()
    tohum = a.tohum if a.tohum is not None else int(np.random.default_rng().integers(1, 2 ** 31 - 1))
    tarz, secim = palet(a.tarz, TARZLAR[a.tarz], tohum)                         # this piece's own sounds
    rng = np.random.default_rng(tohum)
    cikis = Path(a.cikis); cikis.mkdir(parents=True, exist_ok=True)
    no = a.no or sonraki_no(cikis)
    mevcut = {re.sub(r"^\d+\s*-\s*", "", f.stem).lower() for f in cikis.glob("*.json")}
    gurultu_modu = bool(tarz.get("sadece_gurultu"))
    if gurultu_modu and a.dakika < SADECE_GURULTU_DK:
        sys.exit(f"gurultu parcasi en az {SADECE_GURULTU_DK:g} dakika olmali (Spotify bundan kisa gurultuyu odemiyor)")
    doga = tarz.get("doga") if a.doga is None else (None if a.doga == "yok" else a.doga)
    if gurultu_modu and doga not in GURULTU_TURLERI:
        doga = tarz.get("doga")
    baslik = a.baslik.strip() or (gurultu_baslik(rng, doga, mevcut) if gurultu_modu else
                                  baslik_uret(rng, mevcut, KELIMELER.get(a.tarz) or KELIMELER.get(tarz.get("dizi"))))
    if tarz.get("kucuk_baslik") and not a.baslik.strip():                       # the genre writes its titles lower case
        baslik = baslik.lower()
    ton = None if a.ton in ("", "otomatik") else NOTA[a.ton]
    log(f"=== ambient {no}: {baslik} -- {tarz['ad']}, {a.dakika:g} dk, tohum {tohum}")
    kat = Path(a.katmanlar) if a.katmanlar else None
    hedef = tarz.get("lufs", -16.0)

    skor = None
    if gurultu_modu:
        m, oz = gurultu_parca(tarz, a.dakika * 60.0, tohum, doga)
        seviyeler = {}
    elif a.dakika <= UZUN_DK:
        m, skor, seviyeler = bolum(tarz, a.dakika * 60.0, tohum, ton, None, None, doga, kat)
        oz = skor.ozet()
    else:
        # a long piece: movements of ~9 min in one key, mode and tempo, each its own progressions and melodies,
        # joined over GECIS s where one movement's close meets the next one's opening (both quiet)
        k = int(np.ceil(a.dakika / 9.0))
        r0 = np.random.default_rng(tohum)
        mod = str(r0.choice(tarz["modlar"])); tonik = ton if ton is not None else int(r0.choice(tarz.get("tonlar", [0, 2, 3, 5, 7, 8, 9, 10])))
        bpm = float(r0.uniform(*tarz["bpm"]))
        L = (a.dakika * 60.0 + (k - 1) * GECIS) / k
        m, oz = None, {"bolumler": [], "akorlar": [], "notalar": {}}
        seviyeler = {}
        for i in range(k):
            log(f"=== bolum {i + 1}/{k}")
            y, skor, sev = bolum(tarz, L, tohum + 7919 * (i + 1), tonik, mod, bpm, doga, None)
            seviyeler[f"bolum_{i + 1}"] = sev
            o = skor.ozet(); oz.update({"ton": o["ton"], "bpm": o["bpm"]}); oz["akorlar"] += o["akorlar"]
            for kk, v in o["notalar"].items():
                oz["notalar"][kk] = oz["notalar"].get(kk, 0) + v
            m = y if m is None else birlestir(m, y, GECIS)
        oz["sure"] = round(m.shape[1] / SR, 1); oz["bolum_sayisi"] = k
        if gercek_tepe(m) > -0.9:                                               # two faded tails summed over a join
            m = run(plug("FabFilter/FabFilter Pro-L 2.vst3", style="Transparent", gain=0.0, output_level=-1.0,
                         oversampling="4x", true_peak_limiting=True), m)
    if getattr(skor, "yavaslatma", None):                                       # slowed: what the listener hears
        f = skor.yavaslatma; kay = -12 * np.log2(f)
        son = (skor.tonik - kay) % 12; yakin = int(round(son)) % 12
        oz["yavaslatma"] = {"oran": round(f, 3), "yarim_ses": round(-kay, 2), "bpm": round(skor.bpm * f, 1),
                            "ton": f"{beste.NOTA[yakin]} {skor.mod} {int(round((son - round(son)) * 100)):+d} sent"}
    adi = f"{no} - {baslik}"
    wav = cikis / f"{adi}.wav"; mp3 = cikis / f"{adi}.mp3"
    sf.write(wav, m.T, SR, subtype="PCM_24")
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-codec:a", "libmp3lame", "-b:a", "320k",
                        "-id3v2_version", "3", "-metadata", f"title={baslik}", "-metadata", "genre=Ambient", str(mp3)],
                       check=False)
    else:
        log("mp3 atlandi: ffmpeg bulunamadi (wav hazir)")
    olcum = {"lufs": round(lufs(m), 2), "gercek_tepe_db": round(gercek_tepe(m), 2), "sure_sn": round(m.shape[1] / SR, 1),
             "hedef_lufs": hedef}
    log(f"master: {olcum['lufs']} LUFS, tepe {olcum['gercek_tepe_db']} dBTP, {olcum['sure_sn']} sn")

    rapor = {"no": no, "baslik": baslik, "tarz": a.tarz, "tarz_adi": tarz["ad"], "dakika": a.dakika, "tohum": tohum,
             "palet": secim,
             "ton_istek": a.ton, "doga": doga or "yok", "beste": oz, "parti_lufs": seviyeler, "olcum": olcum,
             "zincir": zincir(gurultu_modu), "eklentiler": dict(sorted(KULLANIM.items())),
             "kaynaklar": (KUT / "LISANS.txt").read_text(encoding="utf-8") if (KUT / "LISANS.txt").exists() else ""}
    if a.kontrol == "evet":
        log("kontrol: AI izi ve Audiobox")
        rapor["kontrol"] = kontrol(wav, m)
        ai = rapor["kontrol"].get("ai_izi", {})
        if "fourier_z" in ai:
            rapor["ai_izi_sonuc"] = "suphe" if ai.get("decoder_izi") else "temiz"
            log(f"kontrol: AI izi z {ai['fourier_z']} ({rapor['ai_izi_sonuc']}), SONICS {ai.get('sonics_sahte', ai.get('sonics', '-'))}")
        ab = rapor["kontrol"].get("audiobox", {})
        if "PQ" in ab:
            log(f"kontrol: Audiobox PQ {ab['PQ']} CE {ab['CE']} CU {ab['CU']} PC {ab['PC']}")
    rapor["sure_dk"] = round((time.time() - t_bas) / 60, 1)
    (cikis / f"{adi}.json").write_text(json.dumps(rapor, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"=== bitti: {adi} ({rapor['sure_dk']} dk)")


if __name__ == "__main__":
    main()
