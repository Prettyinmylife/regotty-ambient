"""Playlist Studio: a playlist in your own Spotify account, built as a "sandwich" -- well-known tracks you picked, with a
few of your own released pieces spread evenly through it. Everything here is pure (no network): the order, the rule
check, an honest name and description, the cover, and the release states kept in <output>/_yayin.json. spotify.py does
the sending, and only to the account you signed in with.

The rules the order keeps (sandwich):
  - your tracks are `oran` of the whole (5-25 %, default 12 %), each used at most once, spread evenly (+-1 jitter);
  - the first `bas_koru` and the last `son_koru` tracks are well-known ones;
  - at least `min_aralik` well-known tracks between two of yours;
  - one artist never plays twice in a row;
  - a locked track stays where it was locked.
The same input and seed always give the same order.

What this is not: no bots, no fake or bought streams, no one else's name or brand on the playlist -- your own playlists,
in your own account, named for what is in them.
"""
import base64
import datetime
from collections import Counter
import hashlib
import io
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE / "yayin"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import ayarlar  # noqa: E402

ORAN_MIN, ORAN_MAX = 0.05, 0.25
UZUNLUK_MIN, UZUNLUK_MAX = 10, 200                                                 # a playlist's length, in tracks
AD_SINIR, ACIKLAMA_SINIR = 80, 300
KAPAK_SINIR = 256 * 1024                                                           # Spotify: base64 payload <= 256 KB

# ---- Spotify links -------------------------------------------------------------------------------------------------
_ID = r"([0-9A-Za-z]{22})"
_URI_KALIP = [re.compile(rf"^spotify:track:{_ID}$"),
              re.compile(rf"^(?:https?://)?open\.spotify\.com/(?:intl-[a-z]{{2}}(?:-[a-z]{{2}})?/)?(?:embed/)?track/{_ID}(?:[/?#].*)?$",
                         re.I)]


def uri_normalize(metin):
    """a pasted Spotify track link or URI -> 'spotify:track:<id>', or None (album / playlist links, short spotify.link
    links that need resolving, anything else)"""
    s = str(metin or "").strip().strip("<>\"'")
    for k in _URI_KALIP:
        m = k.match(s)
        if m:
            return f"spotify:track:{m.group(1)}"
    return None


def uri_id(uri):
    u = uri_normalize(uri)
    return u.split(":")[-1] if u else None


# ---- the sandwich --------------------------------------------------------------------------------------------------
def _sanatcilar(p):
    s = p.get("sanatcilar")
    if s is None:
        s = p.get("sanatci") or []
    if isinstance(s, str):
        s = [s]
    return {str(x).strip().casefold() for x in s if str(x).strip()}


def _cakisir(a, b):
    """one artist on both tracks (any of their artists, case ignored)"""
    return bool(a and b and _sanatcilar(a) & _sanatcilar(b))


def _kilit_listesi(kilitli):
    """{position: uri} from a dict, (position, uri) pairs or [{"konum", "uri"}]"""
    if isinstance(kilitli, dict):
        ogeler = kilitli.items()
    else:
        ogeler = [(k.get("konum"), k.get("uri")) if isinstance(k, dict) else tuple(k) for k in (kilitli or ())]
    out = {}
    for konum, uri in ogeler:
        try:
            konum = int(konum)
        except (TypeError, ValueError):
            continue
        if konum >= 0 and uri and konum not in out:
            out[konum] = str(uri)
    return out


def tohum_al(tohum, *parcalar):
    """the seed: the one given, or one taken from the tracks themselves (the same lists -> the same order)"""
    if tohum not in (None, ""):
        return int(tohum) % (2 ** 31)
    h = hashlib.sha256("|".join(p.get("uri", "") for liste in parcalar for p in liste).encode()).hexdigest()
    return int(h[:8], 16) % (2 ** 31)


def kendi_sigar(f, min_aralik, bas_koru, son_koru):
    """the most of your tracks `f` well-known ones can carry under the rules"""
    if f < bas_koru + son_koru:
        return 0
    return (f - bas_koru - son_koru) // max(1, min_aralik) + 1


def _konumlar(N, k, gerekli, yasak, bas_koru, son_koru, aralik, hedef):
    """k positions in 0..N-1 for your tracks: every required (locked) one among them, none on a forbidden one or in the
    protected head / tail, at least `aralik` apart (two locked ones may be closer: a lock wins), as near the targets as
    they can be (least squares; dynamic programming over positions, a sliding minimum for the reachable window).
    -> sorted list, or None if it cannot be done"""
    if k == 0:
        return [] if not gerekli else None
    R = sorted(gerekli)
    izin = [(p in gerekli) or (p not in yasak and bas_koru <= p <= N - 1 - son_koru) for p in range(N)]
    onceki_gerekli = [-1] * N                                                        # the last required position < p
    son = -1
    for p in range(N):
        onceki_gerekli[p] = son
        if p in gerekli:
            son = p
    INF = float("inf")
    en = [[INF] * N for _ in range(k)]
    geri = [[-1] * N for _ in range(k)]
    for p in range(N):
        if izin[p] and (not R or p <= R[0]):
            en[0][p] = (p - hedef[0]) ** 2
    for i in range(1, k):
        prev = en[i - 1]
        from collections import deque
        dq = deque()                                                                   # indices q, prev[q] increasing
        sag = -1                                                                       # last q pushed
        for p in range(N):
            ust = p - aralik
            while sag < ust:
                sag += 1
                if prev[sag] < INF:
                    while dq and prev[dq[-1]] >= prev[sag]:
                        dq.pop()
                    dq.append(sag)
            alt = max(0, onceki_gerekli[p])
            while dq and dq[0] < alt:
                dq.popleft()
            if not izin[p]:
                continue
            best_q, best_v = -1, INF
            if dq:
                best_q, best_v = dq[0], prev[dq[0]]
            r = onceki_gerekli[p]
            if p in gerekli and r >= 0 and r > ust and prev[r] < best_v:                # two locked ones, close
                best_q, best_v = r, prev[r]
            if best_q >= 0:
                en[i][p] = best_v + (p - hedef[i]) ** 2
                geri[i][p] = best_q
    adaylar = [p for p in range(N) if en[k - 1][p] < INF and (not R or p >= R[-1])]
    if not adaylar:
        return None
    p = min(adaylar, key=lambda x: (en[k - 1][x], x))
    out = [p]
    for i in range(k - 1, 0, -1):
        p = geri[i][p]
        out.append(p)
    return sorted(out)


def _sanatci_duzelt(sira, sabit):
    """one artist never twice in a row: a clashing well-known track swapped with the nearest one that fits (locked and
    own tracks stay); if that is not enough, the free well-known tracks laid out again, the most frequent artist first
    whenever it would otherwise run out of room"""
    N = len(sira)

    def iyi(i, oge):
        return not ((i > 0 and _cakisir(sira[i - 1], oge)) or (i < N - 1 and _cakisir(oge, sira[i + 1])))

    for _ in range(3):
        degisti = False
        for i in range(1, N):
            if not _cakisir(sira[i - 1], sira[i]):
                continue
            for j in ([i] if i not in sabit else []) + ([i - 1] if i - 1 not in sabit else []):
                bulundu = False
                for d in range(1, N):
                    for k in (j + d, j - d):
                        if 0 <= k < N and k not in sabit:
                            a, b = sira[j], sira[k]
                            sira[j], sira[k] = b, a
                            if iyi(j, b) and iyi(k, a):
                                bulundu = True
                                break
                            sira[j], sira[k] = a, b
                    if bulundu:
                        break
                if bulundu:
                    degisti = True
                    break
        if not degisti:
            break
    if not any(_cakisir(sira[i - 1], sira[i]) for i in range(1, N)):
        return sira
    # the layout again: walk the free slots, at each take the earliest track that fits (or the artist that must go)
    serbest = [i for i in range(N) if i not in sabit]
    havuz = [sira[i] for i in serbest]
    for i in serbest:
        sira[i] = None
    from collections import Counter
    for n_kalan, i in zip(range(len(serbest), 0, -1), serbest):
        sayac = Counter(next(iter(sorted(_sanatcilar(p))), "") for p in havuz)
        zorunlu = {a for a, c in sayac.items() if a and c > (n_kalan + 1) // 2}
        sec = None
        for idx, p in enumerate(havuz):
            if (i > 0 and sira[i - 1] is not None and _cakisir(sira[i - 1], p)) or \
                    (i < N - 1 and sira[i + 1] is not None and _cakisir(p, sira[i + 1])):
                continue
            if zorunlu and next(iter(sorted(_sanatcilar(p))), "") not in zorunlu:
                if sec is None:
                    sec = idx
                continue
            sec = idx
            break
        if sec is None:
            sec = 0                                                                     # nothing fits: the check reports it
        sira[i] = havuz.pop(sec)
    return sira


def denetle(sira, min_aralik=5, bas_koru=3, son_koru=2):
    """the rules, checked on any order (also one dragged by hand) -> list of {kural, konum, mesaj}"""
    out = []
    N = len(sira)
    kendi = [i for i, p in enumerate(sira) if p.get("tur") == "kendi"]
    for i in kendi:
        if i < bas_koru:
            out.append({"kural": "bas", "konum": i, "mesaj": f"İlk {bas_koru} parça tanınmış olmalı ({i + 1}. sırada kendi parçan var)"})
        if i > N - 1 - son_koru:
            out.append({"kural": "son", "konum": i, "mesaj": f"Son {son_koru} parça tanınmış olmalı ({i + 1}. sırada kendi parçan var)"})
    for a, b in zip(kendi, kendi[1:]):
        if b - a - 1 < min_aralik:
            out.append({"kural": "aralik", "konum": b, "mesaj": f"{a + 1}. ve {b + 1}. sıradaki kendi parçaların arasında "
                                                                 f"{b - a - 1} tanınmış parça var (en az {min_aralik})"})
    for i in range(1, N):
        if _cakisir(sira[i - 1], sira[i]):
            ortak = sorted(_sanatcilar(sira[i - 1]) & _sanatcilar(sira[i]))
            out.append({"kural": "sanatci", "konum": i, "mesaj": f"{i}. ve {i + 1}. parça aynı sanatçıdan ({ortak[0]})"})
    gorulen = {}
    for i, p in enumerate(sira):
        u = p.get("uri")
        if u in gorulen:
            out.append({"kural": "tekrar", "konum": i, "mesaj": f"{i + 1}. parça listede zaten var ({gorulen[u] + 1}. sırada)"})
        else:
            gorulen[u] = i
    return out


def istatistik(sira, oran=None):
    N = len(sira)
    k = sum(1 for p in sira if p.get("tur") == "kendi")
    sure = sum(int(p.get("sure_ms") or 0) for p in sira)
    return {"toplam": N, "kendi": k, "taninmis": N - k, "pay": round(k / N, 4) if N else 0.0,
            "hedef_oran": oran, "sure_dk": round(sure / 60000, 1) if sure else None}


def _yerlesen(F, kendi_sayisi, oran, min_aralik, bas_koru, son_koru):
    """how many of your tracks the sandwich places among F well-known ones (no locks)"""
    k_hedef = int(math.floor(oran * F / (1 - oran) + 0.5))
    return max(0, min(k_hedef, kendi_sayisi, kendi_sigar(F, min_aralik, bas_koru, son_koru)))


def uzunluk_plani(uzunluk, kendi_sayisi, oran=0.12, min_aralik=5, bas_koru=3, son_koru=2):
    """a playlist of `uzunluk` tracks: how many well-known ones it needs, and how many of yours go among them ->
    (F, k) with F + k = uzunluk (one less when one more of yours would go past it). `oran` is then the most your
    tracks can be: with few of them out, all go in and their share is smaller"""
    L = max(0, int(uzunluk))
    oran = min(max(float(oran), ORAN_MIN), ORAN_MAX)
    for F in range(L, -1, -1):                                                     # F + k grows with F: the largest fit
        k = _yerlesen(F, max(0, int(kendi_sayisi)), oran, max(1, int(min_aralik)), max(0, int(bas_koru)),
                      max(0, int(son_koru)))
        if F + k <= L:
            return F, k
    return 0, 0


def sandwich(kendi, taninmis, oran=0.12, min_aralik=5, bas_koru=3, son_koru=2, tohum=None, kilitli=(), uzunluk=None):
    """the order: every well-known track (in the order given, moved only to keep one artist from playing twice in a
    row), your tracks among them by the rules above -> {"sira", "istatistik", "uyarilar", "ihlaller", "tohum"}.
    Each track is a dict with "uri" (and "ad", "sanatcilar" / "sanatci", "sure_ms" if known). With `uzunluk` the
    playlist is that long: the well-known tracks past what it needs are left out from the end (locked ones stay)."""
    uyarilar = []
    try:
        oran = float(oran)
    except (TypeError, ValueError):
        oran = 0.12
    if not ORAN_MIN <= oran <= ORAN_MAX:
        uyarilar.append(f"Oran %{ORAN_MIN * 100:.0f}-%{ORAN_MAX * 100:.0f} arasında olmalı; %{min(max(oran, ORAN_MIN), ORAN_MAX) * 100:.0f} kullanıldı")
        oran = min(max(oran, ORAN_MIN), ORAN_MAX)
    min_aralik, bas_koru, son_koru = max(1, int(min_aralik)), max(0, int(bas_koru)), max(0, int(son_koru))

    def temizle(liste, tur, haric):
        out, gorulen = [], set(haric)
        for p in liste or []:
            u = uri_normalize(p.get("uri")) if isinstance(p, dict) else None
            if not u:
                uyarilar.append(f"Geçersiz Spotify parçası atlandı: {p.get('ad') or p.get('uri') if isinstance(p, dict) else p}")
                continue
            if u in gorulen:
                uyarilar.append(f"İki kez eklenen parça bir kez alındı: {p.get('ad') or u}")
                continue
            gorulen.add(u)
            out.append({**p, "uri": u, "tur": tur})
        return out

    kendi = temizle(kendi, "kendi", ())
    taninmis = temizle(taninmis, "taninmis", {p["uri"] for p in kendi})
    f_uzunluk, kesilen = None, 0
    if uzunluk is not None:
        uzunluk = min(max(int(uzunluk), UZUNLUK_MIN), UZUNLUK_MAX)
        f_uzunluk, _ = uzunluk_plani(uzunluk, len(kendi), oran, min_aralik, bas_koru, son_koru)
        if len(taninmis) > f_uzunluk:
            kilitli_uri = {uri_normalize(u) or u for u in _kilit_listesi(kilitli).values()}
            tut = {p["uri"] for p in taninmis if p["uri"] in kilitli_uri}
            for p in taninmis:
                if len(tut) >= f_uzunluk:
                    break
                tut.add(p["uri"])
            kesilen = len(taninmis) - len(tut)
            taninmis = [p for p in taninmis if p["uri"] in tut]
            uyarilar.append(f"Liste {uzunluk} parça: sondaki {kesilen} tanınmış parça listeye girmedi")
    tohum = tohum_al(tohum, kendi, taninmis)
    rng = np.random.default_rng(tohum)
    F = len(taninmis)

    k_hedef = int(math.floor(oran * F / (1 - oran) + 0.5))
    k_sigar = kendi_sigar(F, min_aralik, bas_koru, son_koru)
    k0 = min(k_hedef, len(kendi), k_sigar)

    kendi_uri = {p["uri"]: p for p in kendi}
    tan_uri = {p["uri"]: p for p in taninmis}
    kil = _kilit_listesi(kilitli)
    kil_kendi, kil_tan, kullanilan = {}, {}, set()
    for konum, u in sorted(kil.items()):
        u = uri_normalize(u) or u
        if u in kullanilan:
            continue
        if u in kendi_uri:
            kil_kendi[konum] = kendi_uri[u]
        elif u in tan_uri:
            kil_tan[konum] = tan_uri[u]
        else:
            uyarilar.append("Kilitli bir parça listede yok; kilidi kaldırıldı")
            continue
        kullanilan.add(u)
    while True:                                                                        # locks past the end fall away
        k = max(k0, len(kil_kendi))
        N = F + k
        disari = [c for c in list(kil_kendi) + list(kil_tan) if c >= N]
        if not disari:
            break
        for c in disari:
            kil_kendi.pop(c, None); kil_tan.pop(c, None)
        uyarilar.append(f"{len(disari)} kilit listenin sonundan dışarıda kaldı; kaldırıldı")

    # where your tracks go: an even grid (the well-known ones shared out over k + 1 gaps), each target moved +-1
    konumlar = None
    while konumlar is None:
        N = F + k
        hedef = [int(math.floor((i + 1) * F / (k + 1) + i + 0.5)) + int(rng.integers(-1, 2)) for i in range(k)]
        konumlar = _konumlar(N, k, set(kil_kendi), set(kil_tan), bas_koru, son_koru, min_aralik + 1, hedef)
        if konumlar is None:
            if k > len(kil_kendi):
                k -= 1
            else:                                                                      # only the locks: always possible
                konumlar = sorted(kil_kendi)
                k = len(konumlar)
                N = F + k

    secilen = [p for p in rng.permutation(len(kendi)).tolist()]
    serbest_kendi = [kendi[i] for i in secilen if kendi[i]["uri"] not in {p["uri"] for p in kil_kendi.values()}]
    sira = [None] * N
    sabit = set()
    for c in konumlar:
        if c in kil_kendi:
            sira[c] = {**kil_kendi[c], "kilitli": True}
            sabit.add(c)
        else:
            sira[c] = {**serbest_kendi.pop(0), "kilitli": False}
            sabit.add(c)                                                               # own tracks never move for artists
    for c, p in kil_tan.items():
        sira[c] = {**p, "kilitli": True}
        sabit.add(c)
    kalan = [p for p in taninmis if p["uri"] not in {q["uri"] for q in kil_tan.values()}]
    for c in range(N):
        if sira[c] is None:
            sira[c] = {**kalan.pop(0), "kilitli": False}
    sira = _sanatci_duzelt(sira, sabit)

    tasma = max(0, min(k_hedef, len(kendi)) - k)
    eksik = max(0, k_hedef - len(kendi))
    if F < bas_koru + son_koru and kendi:
        uyarilar.append(f"Kendi parçanı yerleştirmek için en az {bas_koru + son_koru} tanınmış parça gerekli (şu an {F})")
    elif tasma:
        uyarilar.append(f"{tasma} kendi parçan sığmadı: {F} tanınmış parçayla en çok {k_sigar} kendi parça yerleşir "
                        f"(başta {bas_koru}, sonda {son_koru}, araya en az {min_aralik} tanınmış). Tanınmış parça ekle ya da oranı düşür.")
    if f_uzunluk is not None and F < f_uzunluk:          # a length chosen: the ratio is then only the most yours can be
        uyarilar.append(f"Liste {uzunluk} şarkı olacak: {f_uzunluk - F} tanınmış şarkı eksik (Otomatik doldur)")
    elif eksik and f_uzunluk is None:
        uyarilar.append(f"%{oran * 100:.0f} oran için {k_hedef} kendi parça gerekiyor; yayında olan {len(kendi)} tane var")
    if kendi and k == 0 and F >= bas_koru + son_koru:
        uyarilar.append("Bu oranla hiç kendi parça yerleşmedi: daha çok tanınmış parça ekle ya da oranı artır")
    ist = istatistik(sira, oran)
    ist.update({"istenen_kendi": k_hedef, "yerlesen_kendi": k, "sigan_en_cok": k_sigar, "tasma": tasma, "eksik": eksik,
                "kullanilmayan_kendi": len(kendi) - k, "uzunluk": uzunluk, "kesilen_taninmis": kesilen,
                "hedef_taninmis": f_uzunluk if f_uzunluk is not None
                else hedef_taninmis(len(kendi), oran, min_aralik, bas_koru, son_koru)})
    return {"sira": sira, "istatistik": ist, "uyarilar": uyarilar,
            "ihlaller": denetle(sira, min_aralik, bas_koru, son_koru), "tohum": tohum}


# ---- auto fill: which well-known tracks, and how many ------------------------------------------------------------
# Spotify's Web API in Development Mode (February 2026) gives no play counts or popularity, and not the tracks of a
# playlist you don't own (only its name, owner and followers). So "popular" here is what can be seen: Spotify's own
# search order; and for a pool pasted from popular playlists (copied in the Spotify app), the tracks found in more of
# those playlists first, then the ones nearer their tops.
OTOMATIK = {
    "uyku": {"parca": ['genre:"sleep"', 'piano genre:"sleep"', 'rain genre:"sleep"', 'ambient genre:"sleep"',
                       'sleep genre:"new age"', 'sleep genre:"ambient"'],
             "liste": ["sleep instrumental", "deep sleep", "sleep music", "sleep piano"]},
    "ambient": {"parca": ['genre:"ambient"', 'piano genre:"ambient"', 'drone genre:"ambient"', 'sleep genre:"ambient"',
                          'genre:"new age"', 'calm genre:"ambient"'],
                "liste": ["ambient", "ambient sleep", "ambient instrumental"]},
    "gurultu": {"parca": ['genre:"white noise"', 'brown noise genre:"white noise"', 'pink noise genre:"white noise"',
                          'fan genre:"white noise"', 'noise genre:"sleep"', 'rain genre:"white noise"'],
                "liste": ["white noise", "brown noise", "white noise sleep", "pink noise"]},
    "piyano": {"parca": ['piano genre:"sleep"', 'piano genre:"neo-classical"', 'piano genre:"ambient"',
                         'piano genre:"new age"', 'calm piano genre:"sleep"', 'soft piano genre:"neo-classical"'],
               "liste": ["peaceful piano", "calm piano", "sleep piano", "piano instrumental"]},
    "yagmur": {"parca": ['rain genre:"sleep"', 'rain genre:"white noise"', 'rain genre:"ambient"', 'thunder genre:"sleep"',
                         'rain genre:"new age"', 'storm genre:"white noise"'],
               "liste": ["rain sounds", "rain sleep", "thunderstorm sounds"]},
    "meditasyon": {"parca": ['meditation genre:"new age"', 'meditation genre:"ambient"', 'singing bowl genre:"new age"',
                             'meditation genre:"sleep"', 'zen genre:"new age"', 'healing genre:"new age"'],
                   "liste": ["meditation music", "meditation", "singing bowls"]},
    "odak": {"parca": ['focus genre:"ambient"', 'study genre:"ambient"', 'piano genre:"neo-classical"',
                       'focus genre:"new age"', 'concentration genre:"ambient"', 'deep focus genre:"ambient"'],
             "liste": ["deep focus", "focus instrumental", "study instrumental"]},
}
# a playlist whose name says it holds sung songs is not offered as a source
LISTE_SOZLU = re.compile(r"\b(songs?|şarkı\w*|sarki\w*|sad|rap|r&b|rnb|pop|hits?|trap|lyrics?|slowed|sped\s*up|"
                         r"türkçe|turkce|vocals?|remix\w*|karaoke)\b", re.I)
_SOZLU_AD = re.compile(r"\b(feat\.?|ft\.|featuring)\s|\(with\s|\blyrics?\b|\bsped\s*up\b|\bslowed\b|\bcommentary\b|\binterview\b", re.I)


def liste_uygun(ad):
    """a playlist name fit to take tracks from: nothing in it that says it holds sung songs"""
    return not LISTE_SOZLU.search(str(ad or ""))


# well-known singers and rappers: everything of theirs is sung. Spotify gives apps no genres any more, so this list
# stands in for "pop / hip-hop / R&B" -- a sleep playlist pasted into the pool can carry them (Drake came in that way)
BILINEN_SOZLU = frozenset(a.casefold() for a in (
    # hip-hop
    "Drake", "2 Chainz", "Young Thug", "Skepta", "Mac Miller", "Future", "21 Savage", "Travis Scott", "Kendrick Lamar",
    "J. Cole", "Kanye West", "Ye", "Eminem", "JAY-Z", "Lil Wayne", "Nicki Minaj", "Cardi B", "Megan Thee Stallion",
    "Post Malone", "Lil Baby", "Lil Durk", "Lil Uzi Vert", "Playboi Carti", "Gunna", "DaBaby", "Roddy Ricch",
    "Juice WRLD", "XXXTENTACION", "Lil Nas X", "Polo G", "Pop Smoke", "Metro Boomin", "A$AP Rocky",
    "Tyler, The Creator", "Childish Gambino", "Kid Cudi", "Big Sean", "Meek Mill", "Rick Ross", "Wiz Khalifa",
    "Snoop Dogg", "50 Cent", "Dr. Dre", "2Pac", "The Notorious B.I.G.", "Nas", "Stormzy", "Dave", "Central Cee",
    "Jack Harlow", "NF", "Logic", "Lil Peep", "Trippie Redd", "Don Toliver", "Quavo", "Offset", "Migos", "Tyga",
    "French Montana", "Swae Lee", "Rae Sremmurd", "Kodak Black", "NBA YoungBoy", "YoungBoy Never Broke Again",
    # R&B and pop
    "The Weeknd", "Doja Cat", "SZA", "Rihanna", "Beyoncé", "Chris Brown", "Usher", "Bruno Mars", "Frank Ocean",
    "Daniel Caesar", "H.E.R.", "Summer Walker", "Jhené Aiko", "Bryson Tiller", "Khalid", "6LACK", "PARTYNEXTDOOR",
    "Giveon", "Brent Faiyaz", "Steve Lacy", "Miguel", "The Kid LAROI", "Taylor Swift", "Ed Sheeran", "Justin Bieber",
    "Ariana Grande", "Billie Eilish", "Olivia Rodrigo", "Dua Lipa", "Harry Styles", "Selena Gomez", "Shawn Mendes",
    "Camila Cabello", "Charlie Puth", "Sabrina Carpenter", "Chappell Roan", "Benson Boone", "Tate McRae", "Lady Gaga",
    "Katy Perry", "Miley Cyrus", "Adele", "Sam Smith", "Lewis Capaldi", "Lana Del Rey", "Halsey", "Sia",
    "Ellie Goulding", "Lorde", "Lizzo", "Joji", "Lauv", "keshi", "NIKI", "d4vd", "Gracie Abrams", "Conan Gray",
    "Jeremy Zucker", "Rex Orange County", "Clairo", "beabadoobee", "Cigarettes After Sex", "Mac DeMarco", "Cavetown",
    "Phoebe Bridgers", "Bon Iver", "Hozier", "Vance Joy", "James Arthur", "Dean Lewis", "Tom Odell", "Birdy",
    "Labrinth", "Zach Bryan", "Noah Kahan", "Coldplay", "Imagine Dragons", "Maroon 5", "OneRepublic",
    "Arctic Monkeys", "The 1975", "Glass Animals", "Twenty One Pilots", "Linkin Park", "BTS", "BLACKPINK", "Jung Kook",
    # Latin
    "Bad Bunny", "J Balvin", "KAROL G", "Rauw Alejandro", "Peso Pluma", "Feid", "Ozuna", "Anuel AA", "Daddy Yankee",
    "Shakira", "Myke Towers", "ROSALÍA",
    # Turkish
    "Tarkan", "Sezen Aksu", "Ezhel", "Mabel Matiz", "Sertab Erener", "Ceza", "Sagopa Kajmer", "Ben Fero", "Murda",
    "Semicenk", "Melike Şahin", "Zeynep Bastık", "Edis", "Hadise", "Aleyna Tilki", "Simge", "Gökhan Türkmen",
    "Cem Adrian", "Emre Aydın", "Hande Yener", "Teoman", "Model", "Duman", "maNga", "Müslüm Gürses",
    "Yüzyüzeyken Konuşuruz", "Dolu Kadehi Ters Tut", "Can Bonomo", "Mustafa Sandal", "Kenan Doğulu",
))


def sozlu_mu(p):
    """a track that is most likely sung: marked explicit, "feat." / "ft." / "(with" / "lyrics" / sped up / slowed in its
    name, or by a well-known singer or rapper (BILINEN_SOZLU). Spotify gives apps no genres or "instrumentalness" any
    more, so this is a guess"""
    return (bool(p.get("explicit")) or bool(_SOZLU_AD.search(str(p.get("ad") or "")))
            or bool(_sanatcilar(p) & BILINEN_SOZLU))


_TARZ_TEMA = (("gürültü", "gurultu"), ("uyku", "uyku"), ("gece arpı", "uyku"), ("piyano", "piyano"),
              ("meditasyon", "meditasyon"), ("lo-fi", "odak"))


def tema_tahmin(kendi):
    """the theme your own tracks point to (most of them): noise -> gurultu, the sleep styles -> uyku, piano -> piyano,
    ...; None with no tracks"""
    say = Counter()
    for p in kendi or ():
        t = str(p.get("tarz") or "").casefold()
        say[next((v for k, v in _TARZ_TEMA if k in t), "ambient")] += 1
    return say.most_common(1)[0][0] if say else None


def parca_tema(p):
    """an own track's playlist type: its automatic-release profile's (sleep / ambient / white noise never mix), else
    the one its style points to"""
    import profil
    k = p.get("profil")
    return profil.PROFILLER[k]["tema"] if k in profil.PROFILLER else tema_tahmin([p])


# words that put a well-known track in another type (its name or an artist's): an ambient playlist takes no sleep or
# noise track, a sleep one no noise and no focus / study track -- the types stay apart
TEMA_DISI = {
    "ambient": re.compile(r"\b(sleep\w*|lullab\w*|bedtime|insomnia|white noise|brown noise|pink noise|noise)\b", re.I),
    "uyku": re.compile(r"\b(white noise|brown noise|pink noise|fan noise|static|focus\w*|study|studying|"
                       r"concentrat\w*|productiv\w*|workout|energy|energi\w*)\b", re.I),
}


def hedef_taninmis(kendi_sayisi, oran=0.12, min_aralik=5, bas_koru=3, son_koru=2, bos=30, ust=200):
    """how many well-known tracks the sandwich wants for `kendi_sayisi` own tracks: as many as the ratio asks for
    (your tracks are `oran` of the whole), and at least what the rules need (the first / last ones, the gaps); with no
    own track, `bos`"""
    k = max(0, int(kendi_sayisi))
    if k == 0:
        return bos
    oran = min(max(float(oran), ORAN_MIN), ORAN_MAX)
    x = k * (1 - oran) / oran                                                      # k / (F + k) = oran
    # the whole number next to x whose share is nearest; the sandwich must still ask for all k (ceil(x) always does)
    adaylar = [f for f in (math.floor(x), math.ceil(x)) if math.floor(oran * f / (1 - oran) + 0.5) >= k]
    f_oran = min(adaylar, key=lambda f: (abs(k / (f + k) - oran), f))
    f_kural = max(0, int(bas_koru)) + max(0, int(son_koru)) + (k - 1) * max(1, int(min_aralik))
    return min(ust, max(f_oran, f_kural))


def havuz_sirala(listeler):
    """a pool pasted from popular playlists -- one list of links per playlist, its top first -> the tracks, the ones
    in more of the playlists first, then the ones nearer a top: [{"uri", "kac", "sira"}] (sira: the best place, 0 =
    first). A track twice in one playlist counts once; lines that are not track links are skipped"""
    puan = {}
    for liste_ in listeler or ():
        if isinstance(liste_, str):
            liste_ = re.split(r"[\s,]+", liste_)
        gorulen = []
        for satir in liste_ or ():
            u = uri_normalize(satir)
            if u and u not in gorulen:
                gorulen.append(u)
        for i, u in enumerate(gorulen):
            kac, en = puan.get(u, (0, i))
            puan[u] = (kac + 1, min(en, i))
    return [{"uri": u, "kac": k, "sira": i} for u, (k, i) in sorted(puan.items(), key=lambda x: (-x[1][0], x[1][1]))]


def _ad_anahtari(p):
    ad = re.sub(r"\s+", " ", str(p.get("ad") or "")).strip().casefold()
    s = sorted(_sanatcilar(p))
    return (ad, s[0]) if ad and s else None


class Secim:
    """the auto fill's picks, tried one by one in the order found. Never: yours (track or artist), already on the list,
    by an artist you blocked, looking sung, shorter than `min_sure_ms`, the same recording twice (also when it is out
    on another release: same name and artist), more than `sanatci_gevsek` tracks by one artist.

    Put aside first, and taken only when nothing else is left (`yedekten_doldur`, one rule eased at a time, in this
    order):
      - "sanatci": a 3rd track by an artist (over `sanatci_sinir`), counting the ones already on the list;
      - "kisa_hedef": with a length to reach (`kalan_sure_ms`, the time the picks should add up to), a track shorter
        than the time still wanted for each slot left -- so the longer ones go in first and the target is met when
        the slots are full;
      - "kullanildi": already in one of your other playlists (`kullanilmis`) -- the Studio never eases this one: a
        track used once is not used again (`yedekten_doldur(tekrar=False)`).
    The same input in the same order always gives the same picks."""

    GEVSEK_SIRA = ("sanatci", "kisa_hedef", "kullanildi")

    def __init__(self, adet, kendi=(), kendi_sanatcilar=(), mevcut=(), sanatci_sinir=2, min_sure_ms=60_000,
                 kullanilmis=(), engelli=(), kalan_sure_ms=0, sanatci_gevsek=None, tema_disi=None):
        self.tema_disi = tema_disi                          # a pattern: names / artists of another type (TEMA_DISI)
        self.adet = max(0, int(adet))
        mevcut = list(mevcut)
        self.sanatci_sinir = max(1, int(sanatci_sinir))
        # a long list may take a few more by one artist (one per 40 tracks) once the new artists run out
        varsayilan = math.ceil((len(mevcut) + self.adet) / 40)
        self.sanatci_gevsek = max(self.sanatci_sinir, int(sanatci_gevsek if sanatci_gevsek is not None else varsayilan))
        self.min_sure_ms = int(min_sure_ms or 0)
        self.kalan_sure_ms = max(0, int(kalan_sure_ms or 0))
        self.secilen, self._atlanan, self.yedek = [], Counter(), []
        self.serbest, self.gevsetilen, self.yeniden = set(), Counter(), 0
        self._secilen_ms = 0

        def urileri(liste_):
            return {uri_normalize(p.get("uri") if isinstance(p, dict) else p) for p in liste_} - {None}
        self._kendi_uri = urileri(kendi)
        self._uri = urileri(mevcut)
        self._yedek_uri = set()
        self._kullanilmis = urileri(kullanilmis) - self._uri - self._kendi_uri
        self._kendi_sanatci = {str(a).strip().casefold() for a in kendi_sanatcilar if str(a).strip()}
        for p in kendi:
            if isinstance(p, dict):
                self._kendi_sanatci |= _sanatcilar(p)
        self._engelli = {str(a).strip().casefold() for a in engelli if str(a).strip()}
        self._sayac = Counter(a for p in mevcut if isinstance(p, dict) for a in _sanatcilar(p))
        self._adlar = {k for k in (_ad_anahtari(p) for p in mevcut if isinstance(p, dict)) if k}

    @property
    def dolu(self):
        return len(self.secilen) >= self.adet

    @property
    def tekrar_serbest(self):
        return "kullanildi" in self.serbest

    @tekrar_serbest.setter
    def tekrar_serbest(self, deger):
        (self.serbest.add if deger else self.serbest.discard)("kullanildi")

    @property
    def atlanan(self):
        """left out, by reason: the ones turned down, and the ones still put aside"""
        return self._atlanan + Counter(n for n, _ in self.yedek)

    @property
    def sure_esigi(self):
        """the length each pick should have from here for the picks to reach `kalan_sure_ms` (0: none wanted)"""
        bos = self.adet - len(self.secilen)
        kalan = self.kalan_sure_ms - self._secilen_ms
        return kalan / bos if bos > 0 and kalan > 0 else 0

    def elenir(self, uri):
        """known to be out before looking the track up (not a track link, yours, or already on the list)"""
        u = uri_normalize(uri)
        return u is None or u in self._uri or u in self._kendi_uri

    def kullanilmis_mi(self, uri):
        return uri_normalize(uri) in self._kullanilmis

    def _neden(self, p, u, s):
        """why the track can't go in now (None: it can), and whether that is only for now"""
        if u in self._kendi_uri or s & self._kendi_sanatci:
            return "kendi", False
        if u is None or u in self._uri:
            return "tekrar", False
        if s & self._engelli:
            return "engelli", False
        if sozlu_mu(p):
            return "sozlu", False
        if self.tema_disi is not None and any(self.tema_disi.search(str(x or "")) for x in [p.get("ad"), *s]):
            return "tema_disi", False
        sure = p.get("sure_ms")
        if sure and sure < self.min_sure_ms:
            return "kisa", False
        if _ad_anahtari(p) in self._adlar:
            return "tekrar", False
        en_cok = max((self._sayac[a] for a in s), default=0)
        if en_cok >= self.sanatci_gevsek:
            return "sanatci", False
        if en_cok >= self.sanatci_sinir and "sanatci" not in self.serbest:
            return "sanatci", True
        if sure and sure < self.sure_esigi and "kisa_hedef" not in self.serbest:
            return "kisa_hedef", True
        if u in self._kullanilmis and "kullanildi" not in self.serbest:
            return "kullanildi", True
        return None, False

    def dene(self, p):
        """one track (a dict with "uri" and, if known, "ad", "sanatcilar", "sure_ms", "explicit") -> taken or not"""
        if self.dolu:
            return False
        u = uri_normalize(p.get("uri"))
        s = _sanatcilar(p)
        neden, sonra = self._neden(p, u, s)
        if neden and sonra:
            if u in self._yedek_uri:                                                   # found twice: aside once
                self._atlanan["tekrar"] += 1
            else:
                self._yedek_uri.add(u)
                self.yedek.append((neden, p))
            return False
        if neden:
            self._atlanan[neden] += 1
            return False
        if max((self._sayac[a] for a in s), default=0) >= self.sanatci_sinir:
            self.gevsetilen["sanatci"] += 1
        if p.get("sure_ms") and p["sure_ms"] < self.sure_esigi:
            self.gevsetilen["kisa_hedef"] += 1
        self._uri.add(u)
        if _ad_anahtari(p):
            self._adlar.add(_ad_anahtari(p))
        self._sayac.update(s)
        self._secilen_ms += int(p.get("sure_ms") or 0)
        self.yeniden += u in self._kullanilmis
        self.secilen.append({**p, "uri": u, "tur": "taninmis", "kilitli": False})
        return True

    def gevset(self, neden):
        """ease one rule, and try the tracks put aside again, in the order found"""
        self.serbest.add(neden)
        yedek, self.yedek, self._yedek_uri = self.yedek, [], set()
        for i, (n, p) in enumerate(yedek):
            if self.dolu:
                self.yedek.extend(yedek[i:])
                self._yedek_uri |= {uri_normalize(q.get("uri")) for _, q in yedek[i:]}
                break
            self.dene(p)

    def yedekten_doldur(self, tekrar=True):
        """nothing new left: the tracks put aside, easing one rule at a time (artist cap, then length, then -- only
        with `tekrar` -- the tracks in your other playlists)"""
        for neden in self.GEVSEK_SIRA:
            if self.dolu or (neden == "kullanildi" and not tekrar):
                break
            self.gevset(neden)

    def notlar(self):
        """what was left out, and which rules had to be eased, in Turkish"""
        ad = {"tekrar": "zaten listede ya da aynı kayıt", "kendi": "senin parçan / sanatçın",
              "engelli": "engellediğin sanatçı", "sozlu": "sözlü görünüyor (explicit, feat., slowed…)",
              "kisa": "1 dakikadan kısa", "sanatci": f"sanatçı başına {self.sanatci_sinir} sınırı",
              "kisa_hedef": "süre hedefi için kısa", "kullanildi": "başka bir listende kullanılmış",
              "tema_disi": "başka türün parçası (sleep / noise)"}
        out = [f"{n} parça atlandı: {ad[k]}" for k, n in self.atlanan.most_common() if n]
        if self.gevsetilen["sanatci"]:
            out.append(f"Yeni sanatçı azdı: {self.gevsetilen['sanatci']} parça için sanatçı başına sınır "
                       f"{self.sanatci_sinir} yerine en çok {self.sanatci_gevsek} oldu")
        if self.gevsetilen["kisa_hedef"]:
            out.append(f"Uzun parça yetmedi: {self.gevsetilen['kisa_hedef']} kısa parça da alındı")
        if self.yeniden:
            out.append(f"Yeterince yeni parça kalmadı: {self.yeniden} parça başka listelerinden yeniden kullanıldı")
        if self.kalan_sure_ms and self._secilen_ms < self.kalan_sure_ms and self.secilen:
            eksik = math.ceil((self.kalan_sure_ms - self._secilen_ms) / 60_000)
            out.append(f"Süre hedefine {eksik // 60} sa {eksik % 60} dk eksik kaldı: liste uzunluğunu artır ya da "
                       "havuzdan doldur")
        return out


# ---- an honest name and description ------------------------------------------------------------------------------
# what the playlist is for, and what it sounds like -- plain words; no one's name, no brand, no claim
TEMALAR = {
    "uyku": {"ad": "Uyku", "ana": ["Deep Sleep", "Sleep Sounds", "Night Sleep", "Bedtime", "Falling Asleep", "Slow Night"],
             "doku": ["Soft Piano", "Warm Pads", "Gentle Rain", "Slow Strings", "Quiet Ambient", "Distant Bells", "Felt Piano"],
             "amac": "for falling asleep"},
    "odak": {"ad": "Odak / Çalışma", "ana": ["Focus", "Deep Work", "Study Session", "Quiet Focus", "Concentration"],
             "doku": ["Calm Piano", "Ambient Textures", "Soft Synths", "Slow Strings", "Light Rain", "Warm Pads"],
             "amac": "for reading, studying and focused work"},
    "piyano": {"ad": "Sakin Piyano", "ana": ["Quiet Piano", "Soft Piano", "Piano at Night", "Slow Piano", "Still Piano"],
               "doku": ["Warm Pads", "Soft Strings", "Gentle Rain", "Room Ambience", "Distant Bells"],
               "amac": "for slowing down"},
    "yagmur": {"ad": "Yağmur", "ana": ["Rainy Night", "Rain & Piano", "Soft Rain", "Rain at the Window"],
               "doku": ["Soft Piano", "Warm Pads", "Distant Thunder", "Slow Strings", "Quiet Ambient"],
               "amac": "for rainy evenings and sleep"},
    "gurultu": {"ad": "Gürültü", "ana": ["Brown Noise", "Pink Noise", "White Noise", "Noise for Sleep", "Steady Noise"],
                "doku": ["Fan Sound", "Soft Rain", "Ocean Waves", "Low Rumble", "Calm Ambient"],
                "amac": "for sleep, focus and masking noise"},
    "meditasyon": {"ad": "Meditasyon", "ana": ["Meditation", "Stillness", "Breathing Space", "Slow Mind"],
                   "doku": ["Singing Bowls", "Drones", "Soft Pads", "Ocean Waves", "Quiet Bells"],
                   "amac": "for meditation and quiet breathing"},
    "ambient": {"ad": "Ambient", "ana": ["Ambient Drift", "Floating", "Night Ambient", "Slow Ambient", "Weightless"],
                "doku": ["Warm Pads", "Soft Piano", "Distant Bells", "Synth Textures", "Field Sounds"],
                "amac": "for drifting off"},
}
# never on a playlist of ours: a store or a service, Spotify's own editorial names and series, "official" / "verified",
# and claims nobody can back
YASAK_KELIMELER = ["spotify", "apple music", "itunes", "youtube", "deezer", "amazon music", "soundcloud", "shazam",
                   "tiktok", "headspace", "calm app", "lofi girl", "chillhop", "official", "resmi", "resmî", "verified",
                   "onaylı", "editorial", "editor's pick", "editors pick", "this is ", "discover weekly", "release radar",
                   "daily mix", "on repeat", "repeat rewind", "made for you", "wrapped", "top 50", "viral 50", "#1",
                   "number one", "no. 1", "grammy", "billboard", "proven", "clinically", "scientifically", "guaranteed",
                   "garantili", "kanıtlanmış", "cure", "tedavi", "insomnia treatment", "100%", "%100"]
YASAK_ADLAR = {"peaceful piano", "deep focus", "deep sleep", "sleep", "brain food", "peaceful guitar", "intense studying",
               "lofi beats", "lo-fi beats", "ambient relaxation", "calm vibes", "peaceful meditation", "sleepy piano",
               "white noise", "brown noise", "pink noise", "rain sounds", "nature sounds", "piano in the background",
               "jazz in the background", "chill lofi study beats", "lofi cafe", "lo-fi cafe"}


def _sozcukler():
    out = set()
    for t in TEMALAR.values():
        for s in t["ana"] + t["doku"]:
            out |= {w.casefold() for w in re.findall(r"[\w']+", s)}
    return out


SOZCUKLER = _sozcukler()


def ad_denetle(metin, sanatcilar=(), sinir=AD_SINIR):
    """what is wrong with a name / description -> list of Turkish messages (empty: fine). `sanatcilar`: the artists
    of the well-known tracks -- their names must not be on the playlist (a word of ours that is also an artist's name,
    like "Rain", is not counted)"""
    s = str(metin or "")
    out = []
    if not s.strip():
        out.append("Boş olamaz")
    if len(s) > sinir:
        out.append(f"En çok {sinir} karakter ({len(s)})")
    k = s.casefold()
    for w in YASAK_KELIMELER:
        if (re.search(rf"(?<![\w]){re.escape(w.strip())}(?![\w])", k) if w[0].isalnum() and w[-1].isalnum()
                else w in k):
            out.append(f"Kullanılamaz: \"{w.strip()}\" (marka, resmî görünüm ya da kanıtlanamaz iddia)")
    yalin = re.sub(r"\s+", " ", re.sub(r"[^\w\s&'-]", " ", k)).strip()
    if yalin in YASAK_ADLAR:
        out.append("Spotify'ın kendi listelerinden birinin adıyla birebir aynı: yanında ne olduğunu söyleyen bir kelime ekle")
    for a in {str(x).strip() for x in sanatcilar if str(x).strip()}:
        af = a.casefold()
        if len(af) < 3 or set(re.findall(r"[\w']+", af)) <= SOZCUKLER:
            continue
        if re.search(rf"(?<![\w]){re.escape(af)}(?![\w])", k):
            out.append(f"Başka bir sanatçının adı geçiyor: {a}")
    return out


def isim_uret(tema="uyku", tohum=None, sanatcilar=()):
    """a descriptive name: what the playlist is for and what it sounds like ("Deep Sleep · Soft Piano & Rain")"""
    t = TEMALAR.get(tema) or TEMALAR["uyku"]
    rng = np.random.default_rng(tohum_al(tohum, [{"uri": f"ad:{tema}"}]))
    for _ in range(50):
        ana = str(rng.choice(t["ana"]))
        d1, d2 = (str(x) for x in rng.choice(t["doku"], size=2, replace=False))
        r = rng.random()
        if r < 0.55:
            ad = f"{ana} · {d1} & {d2.split()[-1]}"
        elif r < 0.85:
            ad = f"{ana} · {d1}"
        else:
            ad = f"{d1} for {ana}" if not ana.lower().startswith(("deep", "focus", "study", "meditation")) else f"{ana} · {d1}"
        ad = ad[:AD_SINIR].strip()
        if not ad_denetle(ad, sanatcilar):
            return ad
    return t["ana"][0] + " · " + t["doku"][0]


def isim_onerileri(tema="uyku", tohum=None, n=5, sanatcilar=()):
    out, i = [], 0
    taban = tohum_al(tohum, [{"uri": f"oneriler:{tema}"}])
    while len(out) < n and i < n * 10:
        ad = isim_uret(tema, taban + i * 7919, sanatcilar)
        if ad not in out:
            out.append(ad)
        i += 1
    return out


def aciklama_uret(tema="uyku", tohum=None, parca_sayisi=None, sure_dk=None, sanatcilar=()):
    """an honest description: the mood and the use, in plain words; how many tracks and how long when known"""
    t = TEMALAR.get(tema) or TEMALAR["uyku"]
    rng = np.random.default_rng(tohum_al(tohum, [{"uri": f"aciklama:{tema}"}]))
    d = [str(x).lower() for x in rng.choice(t["doku"], size=3, replace=False)]
    giris = str(rng.choice(["A slow, quiet mix", "Calm instrumental music", "A gentle, unhurried playlist",
                            "Soft, steady sounds"]))
    s = f"{giris} {t['amac']}: {d[0]}, {d[1]} and {d[2]}."
    if parca_sayisi:
        s += f" {parca_sayisi} tracks"
        if sure_dk:
            s += f", about {sure_dk / 60:.1f} h" if sure_dk >= 90 else f", about {int(round(sure_dk))} min"
        s += "."
    s = s[:ACIKLAMA_SINIR]
    if ad_denetle(s, sanatcilar, ACIKLAMA_SINIR):                                   # never: our words are clean
        s = f"Calm instrumental music {t['amac']}."
    return s


# ---- the cover -----------------------------------------------------------------------------------------------------
KAPAK_STILLERI = ("film", "ikon", "manzara")


def kapak_jpeg(ad="", tohum=None, yazi=False, n=640, stil="manzara", tema=None):
    """the playlist's cover, as a JPEG whose base64 fits Spotify's 256 KB -> (bytes, info). Three styles, all drawn
    here: "film", film_kapak.ciz_film_kapak (a dreamlike photograph that was never taken: a lake at the blue hour, an
    alien sky or the sea, often a glowing figure, film grain; the name in fine type), "ikon",
    ikon_kapak.ciz_ikonlu_kapak (a gradient in the type's colours, one big glyph for the type, the name low), and
    "manzara", kapak.ciz_liste_kapagi (a painted landscape; the name only if asked)"""
    tohum = tohum_al(tohum, [{"uri": f"kapak:{ad}"}])
    if stil == "film":
        import film_kapak
        img, info = film_kapak.ciz_film_kapak(ad, tema if tema in TEMALAR else "ambient", tohum, n=n, yazi=yazi)
    elif stil == "ikon":
        import ikon_kapak
        img, info = ikon_kapak.ciz_ikonlu_kapak(ad, tema if tema in TEMALAR else "ambient", tohum, n=n, yazi=yazi)
    else:
        import kapak
        img, info = kapak.ciz_liste_kapagi(ad, tohum, n=n, yazi=yazi)
    for q in (90, 85, 80, 75, 70, 60, 50):
        b = io.BytesIO()
        img.save(b, "JPEG", quality=q, optimize=True, progressive=False)
        veri = b.getvalue()
        if len(base64.b64encode(veri)) <= KAPAK_SINIR:
            return veri, {**info, "kalite": q, "bayt": len(veri), "boyut": img.size[0]}
    raise ValueError("kapak 256 KB'a sığmadı")


# ---- release states (<output>/_yayin.json) ------------------------------------------------------------------------
DURUMLAR = ["uretildi", "paketlendi", "dagitimciya_yuklendi", "yayinda"]
DURUM_AD = {"uretildi": "Üretildi", "paketlendi": "Paketlendi", "dagitimciya_yuklendi": "Dağıtımcıya yüklendi",
            "yayinda": "Yayında"}


def yayin_dosyasi():
    return ayarlar.CIKTI / "_yayin.json"


def yayin_oku():
    try:
        v = json.loads(yayin_dosyasi().read_text(encoding="utf-8"))
        return v if isinstance(v, dict) and isinstance(v.get("parcalar"), dict) else {"parcalar": {}}
    except (OSError, ValueError):
        return {"parcalar": {}}


def yayin_yaz(v):
    f = yayin_dosyasi()
    f.parent.mkdir(parents=True, exist_ok=True)
    gecici = f.with_suffix(".json.tmp")
    gecici.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
    gecici.replace(f)


def studio_dosyasi():
    return ayarlar.CIKTI / "_studio.json"


def studio_oku():
    """{"listeler": [{"id", "ad", "tema", "link", "tarih", "taninmis": [uri]}], "engelli": [artist]}"""
    try:
        v = json.loads(studio_dosyasi().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        v = {}
    v = v if isinstance(v, dict) else {}
    return {"listeler": [x for x in v.get("listeler") or [] if isinstance(x, dict)],
            "engelli": [str(a) for a in v.get("engelli") or [] if str(a).strip()]}


def studio_yaz(v):
    f = studio_dosyasi()
    f.parent.mkdir(parents=True, exist_ok=True)
    gecici = f.with_suffix(".json.tmp")
    gecici.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
    gecici.replace(f)


def liste_kaydet(kimlik, ad, tema, link, taninmis, kendi=()):
    """a playlist built in your account: none of its tracks goes in another one -- its well-known tracks are not
    picked again, and your own tracks in it leave the Studio's list for the ones not used yet"""
    v = studio_oku()
    v["listeler"] = [x for x in v["listeler"] if x.get("id") != kimlik] + [{
        "id": kimlik, "ad": ad, "tema": tema, "link": link, "tarih": _simdi(),
        "taninmis": [u for u in (uri_normalize(x) for x in taninmis) if u],
        "kendi": [u for u in (uri_normalize(x) for x in kendi) if u]}]
    studio_yaz(v)
    return v


def kullanilmis_uriler():
    """every well-known track in a playlist the Studio built -> {uri: in how many}"""
    return Counter(u for x in studio_oku()["listeler"] for u in set(x.get("taninmis") or []))


def kullanilmis_kendi():
    """your own tracks already in a playlist the Studio built -> {uri: [the playlists' names]}"""
    out = {}
    for x in studio_oku()["listeler"]:
        for u in dict.fromkeys(x.get("kendi") or []):
            out.setdefault(u, []).append(x.get("ad") or "adsız liste")
    return out


def engelle(sanatci, kaldir=False):
    """block an artist from the auto fill (or let them back) -> the blocked list"""
    v = studio_oku()
    ad = str(sanatci or "").strip()
    if not ad:
        return v["engelli"]
    kalan = [a for a in v["engelli"] if a.casefold() != ad.casefold()]
    v["engelli"] = kalan if kaldir else kalan + [ad]
    studio_yaz(v)
    return v["engelli"]


def _simdi():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def yayin_guncelle(no, durum=None, spotify=None, sanatci=None, ad=None, sanatcilar=None, profil=None):
    """a track's state set: `durum` one of DURUMLAR; `spotify` a pasted link / URI ("" clears it; a valid one moves
    the track to "yayinda"); `profil` the automatic release's profile it went out under (its playlist type).
    -> (state, error or None)"""
    v = yayin_oku()
    r = v["parcalar"].setdefault(str(int(no)), {"durum": "uretildi", "tarihler": {}})
    r.setdefault("tarihler", {})
    if spotify is not None:
        if str(spotify).strip() == "":
            r.pop("spotify_uri", None)
            if r.get("durum") == "yayinda":
                r["durum"] = "dagitimciya_yuklendi"
        else:
            u = uri_normalize(spotify)
            if not u:
                return r, "Geçerli bir Spotify parça linki değil (open.spotify.com/track/... ya da spotify:track:...)"
            r["spotify_uri"] = u
            if durum is None:
                durum = "yayinda"
    if durum is not None:
        if durum not in DURUMLAR:
            return r, "Bilinmeyen durum"
        if durum == "yayinda" and not r.get("spotify_uri"):
            return r, "Yayında demek için önce parçanın Spotify linkini yapıştır"
        r["durum"] = durum
        r["tarihler"].setdefault(durum, _simdi())
    if sanatci:
        r["sanatci"] = str(sanatci).strip()[:100]
    if ad:
        r["ad"] = str(ad).strip()[:200]
    if sanatcilar:
        r["sanatcilar"] = [str(x)[:100] for x in sanatcilar][:10]
    if profil:
        r["profil"] = str(profil)[:20]
    r["guncelleme"] = _simdi()
    yayin_yaz(v)
    return r, None


def yayin_birlestir(teslimler, paket_klasoru=None):
    """the pieces in the output folder with their release states; a piece with a package folder counts as packed"""
    v = yayin_oku()["parcalar"]
    paketli = set()
    kl = Path(paket_klasoru or ayarlar.PAKET)
    if kl.exists():
        for d in kl.iterdir():
            m = re.match(r"^(\d+)(?:-(\d+))?\s*-", d.name)
            if d.is_dir() and m:
                a, b = int(m.group(1)), int(m.group(2) or m.group(1))
                paketli |= set(range(a, b + 1)) if b - a < 100 else {a, b}
    out = []
    for t in teslimler:
        r = dict(v.get(str(t["no"]), {}))
        durum = r.get("durum", "uretildi")
        if durum == "uretildi" and t["no"] in paketli:
            durum = "paketlendi"
        out.append({**t, "durum": durum, "spotifyUri": r.get("spotify_uri"), "tarihler": r.get("tarihler", {}),
                    "sanatci": r.get("sanatci"), "spotifyAd": r.get("ad"), "sanatcilar": r.get("sanatcilar"),
                    "profil": r.get("profil")})
    return out


def kendi_yayinda(teslimler):
    """Playlist Studio's own tracks: only the ones that are out (state "yayinda" with a valid Spotify URI)"""
    out = []
    for t in yayin_birlestir(teslimler):
        u = uri_normalize(t.get("spotifyUri"))
        if t["durum"] == "yayinda" and u:
            out.append({"uri": u, "ad": t.get("spotifyAd") or t.get("baslik"), "no": t["no"],
                        "sanatcilar": t.get("sanatcilar") or ([t["sanatci"]] if t.get("sanatci") else []),
                        "sure_ms": int((t.get("sure") or 0) * 1000), "tarz": t.get("tarz"), "doga": t.get("doga"),
                        "profil": t.get("profil")})
    return out


def kendi_bekleyen(teslimler):
    """the tracks sent to a distributor (RouteNote, DistroKid) that have no Spotify link yet: shown in Playlist Studio as
    on their way, never put in a playlist"""
    return [{"no": t["no"], "ad": t.get("spotifyAd") or t.get("baslik"), "sanatcilar": [t["sanatci"]] if t.get("sanatci") else [],
             "sure_ms": int((t.get("sure") or 0) * 1000), "tarz": t.get("tarz"), "doga": t.get("doga"), "profil": t.get("profil"),
             "tarih": t["tarihler"].get("dagitimciya_yuklendi")}
            for t in yayin_birlestir(teslimler) if t["durum"] == "dagitimciya_yuklendi"]


def haftalik_yukleme(teslimler, gun=7, simdi=None):
    """how many pieces went to the distributor in the last `gun` days, and how many of them were noise"""
    simdi = simdi or datetime.datetime.now().astimezone()
    say, gurultu = 0, 0
    for t in yayin_birlestir(teslimler):
        tr = t["tarihler"].get("dagitimciya_yuklendi")
        if not tr:
            continue
        try:
            d = datetime.datetime.fromisoformat(tr)
        except ValueError:
            continue
        if d.tzinfo is None:
            d = d.astimezone()
        if (simdi - d).total_seconds() <= gun * 86400:
            say += 1
            gurultu += t.get("tarz") == "Sadece Gürültü / Doğa"
    return {"gun": gun, "yuklenen": say, "gurultu": gurultu}
