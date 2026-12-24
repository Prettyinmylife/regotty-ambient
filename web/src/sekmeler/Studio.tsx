import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Search, Plus, X, Lock, LockOpen, GripVertical, Shuffle, Copy, Send, Loader2, Link2, ListMusic, Sparkles, ImageIcon,
  TriangleAlert, ExternalLink, Rocket, Music, Disc3, Check, SlidersHorizontal, ShieldCheck, RefreshCcw, WandSparkles,
  ListPlus, Users, Ban, Shapes, Mountain, Aperture,
} from 'lucide-react';
import { useVeri } from '../baglam';
import type { Bekleyen, Gecmis, Ihlal, Istatistik, PListe, SParca, Sandvic } from '../ortak/api';
import { api, sureYaz, yerel, yerelYaz } from '../ortak/api';
import { BosDurum, Kart } from '../ortak/bilesenler';
import { KURAL_METNI } from '../ortak/veri';

// Playlist Studio: a playlist in your own Spotify account, built as a sandwich -- the well-known tracks you picked
// (searched or pasted), with your own released pieces spread through them by the rules (liste.py). The preview is
// recomputed by the server on every change; drag a track (or Alt+arrows) to place it by hand -- it is then locked and
// stays put when you reshuffle. Nothing here streams or plays anything on Spotify: it only builds your playlist.
// Auto fill: Spotify gives apps no play counts and not the tracks of other people's playlists, so it fills either from
// Spotify's search order for the theme, or from a pool you paste from popular playlists (copied in the Spotify app):
// tracks in more of the playlists first, then the ones nearer a top. None of yours, at most two per artist, none
// that looks sung, none by an artist you blocked; a track already in another playlist of yours only when nothing new
// is left. Each theme (sleep, ambient, white noise, ...) is its own draft, kept apart in localStorage.

const URI_RX = [/^spotify:track:([0-9A-Za-z]{22})$/,
  /^(?:https?:\/\/)?open\.spotify\.com\/(?:intl-[a-z]{2}(?:-[a-z]{2})?\/)?(?:embed\/)?track\/([0-9A-Za-z]{22})(?:[/?#].*)?$/i];
const uriNormalize = (s: string) => {
  const t = s.trim().replace(/^[<"']|[>"']$/g, '');
  for (const rx of URI_RX) { const m = rx.exec(t); if (m) return `spotify:track:${m[1]}`; }
  return null;
};

interface Durum {
  taninmis: SParca[]; oran: number; tohum: number; sira: SParca[] | null; tema: string; ad: string;
  aciklama: string; kapakTohum: number; kapakYazi: boolean; herkeseAcik: boolean;
  kural: { minAralik: number; basKoru: number; sonKoru: number };
  uzunluk: number;                                // the playlist's length, in tracks
  hedefSure: number;                              // minutes it should last at least: a night's sleep and 40 more
  kapakStil: 'film' | 'ikon' | 'manzara';         // the cover: a dreamlike film photo, the type's glyph, or a landscape
  kapakSecildi?: boolean;                         // the style picked by hand (else the default)
  ikonYazi: boolean;                              // the name on the film / icon cover (kapakYazi: on the landscape)
  kendiElle: Record<string, boolean>;             // own tracks ticked / unticked by hand (else: the ones of this theme)
  havuz: { ad: string; uris: string[] }[];        // the auto fill's pool: one entry per playlist pasted
  koru: boolean;                                  // auto fill keeps the tracks already on the list
  zincirBaslangic: string;                        // the artist chain's first artist (a name or a Spotify artist link)
  zincirHer: number;                              // tracks taken from each artist on the chain
}
const ANAHTAR = 'ambient.studio';
const HEDEF_SURE = 8 * 60 + 40;                   // 8 h (an adult's night of sleep, 7-9 h) + 40 min, in minutes
const SURE_MIN = 60, SURE_MAX = 12 * 60;
/** minutes -> "8 sa 40 dk" */
const saatYaz = (dk: number) => {
  const sa = Math.floor(dk / 60), m = Math.round(dk % 60);
  return [sa ? `${sa} sa` : '', m ? `${m} dk` : ''].filter(Boolean).join(' ') || '0 dk';
};
const toplamMs = (l: SParca[]) => l.reduce((t, p) => t + (p.sure_ms ?? 0), 0);
const yeniTohum = () => Math.floor(Math.random() * 2_000_000_000) + 1;
const ilkDurum = (): Durum => ({
  taninmis: [], oran: 0.12, tohum: yeniTohum(), sira: null, tema: 'uyku', ad: '', aciklama: '',
  kapakTohum: yeniTohum(), kapakYazi: false, herkeseAcik: false, kural: { minAralik: 5, basKoru: 3, sonKoru: 2 },
  uzunluk: 200, hedefSure: HEDEF_SURE, kapakStil: 'film', ikonYazi: true, kendiElle: {}, havuz: [], koru: true, zincirBaslangic: '', zincirHer: 4,
});
const TEMA_SIRA = ['uyku', 'ambient', 'gurultu', 'piyano', 'yagmur', 'meditasyon', 'odak'];
const TEMA_AD: Record<string, string> = {
  uyku: 'Uyku', ambient: 'Ambient', gurultu: 'Beyaz gürültü', piyano: 'Sakin piyano', yagmur: 'Yağmur',
  meditasyon: 'Meditasyon', odak: 'Odak',
};
const taslakAnahtar = (t: string) => `${ANAHTAR}.${t}`;
const AKTIF = `${ANAHTAR}.aktif`;
/** a theme's draft; the one draft of before (a single "ambient.studio") becomes the draft of its theme */
function taslakOku(t: string): Durum {
  const kayitli = yerel<Partial<Durum> | null>(taslakAnahtar(t), null);
  const eski = yerel<Partial<Durum>>(ANAHTAR, {});
  const d = { ...ilkDurum(), ...(kayitli ?? ((eski.tema ?? 'uyku') === t ? eski : {})), tema: t };
  if (d.kapakStil === 'ikon' && !d.kapakSecildi) d.kapakStil = 'film';     // the icon cover was only the default
  return d;
}
/** the well-known tracks of the other themes' drafts: the auto fill keeps them out while new ones last */
const digerTaslaklar = (t: string) => TEMA_SIRA.filter((x) => x !== t)
  .flatMap((x) => (yerel<Partial<Durum> | null>(taslakAnahtar(x), null)?.taninmis ?? []).map((p) => p.uri));
const SOZLU_RX = /\b(feat\.?|ft\.|featuring)\s|\(with\s|\blyrics?\b|\bsped\s*up\b|\bslowed\b|\bcommentary\b|\binterview\b/i;
/** most likely sung: explicit, "feat." / "slowed" ... in the name, or by a well-known singer or rapper */
const sozluMu = (p: SParca, bilinen?: Set<string>) => !!p.explicit || SOZLU_RX.test(p.ad ?? '')
  || (!!bilinen && (p.sanatcilar ?? []).some((a) => bilinen.has(a.trim().toLowerCase())));
const HAVUZ_LISTE = 10, HAVUZ_PARCA = 1000;
const sayiKisa = new Intl.NumberFormat('tr-TR', { notation: 'compact', maximumFractionDigits: 1 });


function useGecikmeli<T>(deger: T, ms: number) {
  const [v, setV] = useState(deger);
  useEffect(() => { const t = window.setTimeout(() => setV(deger), ms); return () => window.clearTimeout(t); }, [deger, ms]);
  return v;
}

const sanatciYaz = (p: SParca) => (p.sanatcilar && p.sanatcilar.length ? p.sanatcilar.join(', ') : 'sanatçı bilinmiyor');

export function Studio() {
  const [tema, setTema] = useState<string>(() => {
    const t = yerel<string>(AKTIF, '');
    return TEMA_SIRA.includes(t) ? t : (yerel<Partial<Durum>>(ANAHTAR, {}).tema ?? 'uyku');
  });
  const [ozet, setOzet] = useState<Record<string, number>>(() => Object.fromEntries(TEMA_SIRA.map((t) => [t, taslakOku(t).taninmis.length])));
  const onOzet = useCallback((t: string, n: number) => setOzet((x) => (x[t] === n ? x : { ...x, [t]: n })), []);
  const sec = (t: string) => { setTema(t); yerelYaz(AKTIF, t); };
  const sekmeler = useRef<(HTMLButtonElement | null)[]>([]);
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <div role="tablist" aria-label="Playlist türü" className="cam p-1.5 flex gap-1 overflow-x-auto">
          {TEMA_SIRA.map((t, i) => (
            <button
              key={t} ref={(el) => { sekmeler.current[i] = el; }} role="tab" id={`tur-${t}`} aria-selected={tema === t}
              aria-controls="studio-taslak" tabIndex={tema === t ? 0 : -1} onClick={() => sec(t)}
              onKeyDown={(e) => {
                if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
                e.preventDefault();
                const j = (i + (e.key === 'ArrowRight' ? 1 : TEMA_SIRA.length - 1)) % TEMA_SIRA.length;
                sec(TEMA_SIRA[j]); sekmeler.current[j]?.focus();
              }}
              className={`shrink-0 h-9 px-3.5 rounded-xl text-sm inline-flex items-center gap-2 border transition-colors ${tema === t
                ? 'border-[var(--kenar-guclu)] bg-white/[0.08] text-[var(--yazi)] font-medium' : 'border-transparent soluk hover:bg-white/[0.04]'}`}
            >
              {TEMA_AD[t]}
              {ozet[t] ? <span className="rozet !h-5 !px-1.5 !text-[10px] tabular-nums">{ozet[t]}</span> : null}
            </button>
          ))}
        </div>
        <p className="text-xs soluk px-1">
          Her tür ayrı bir liste: tanınmış şarkıları, havuzu, uzunluğu, adı ve kapağı ayrı tutulur. Bir listede kullanılan şarkı,
          tanınmış ya da senin, bir daha hiçbir listeye konmaz. Liste oluşunca taslak boşalır; sıradaki listeye senin
          kullanılmamış şarkıların ve yeni tanınmış şarkılar girer.
        </p>
      </div>
      <div role="tabpanel" id="studio-taslak" aria-labelledby={`tur-${tema}`}>
        <Taslak key={tema} tema={tema} onOzet={onOzet} />
      </div>
    </div>
  );
}

function Taslak({ tema, onOzet }: { tema: string; onOzet: (t: string, n: number) => void }) {
  const { spotify, yayin, bildir, git } = useVeri();
  const [d, setD] = useState<Durum>(() => taslakOku(tema));
  const guncelle = useCallback((k: Partial<Durum>) => setD((x) => ({ ...x, ...k })), []);
  useEffect(() => { yerelYaz(taslakAnahtar(tema), d); onOzet(tema, d.taninmis.length); }, [d, tema, onOzet]);

  const [kendi, setKendi] = useState<SParca[]>([]);
  const [ist, setIst] = useState<Istatistik | null>(null);
  const [uyarilar, setUyarilar] = useState<string[]>([]);
  const [ihlaller, setIhlaller] = useState<Ihlal[]>([]);
  const [hesaplaniyor, setHesaplaniyor] = useState(false);
  const istekNo = useRef(0);
  const siraRef = useRef<SParca[] | null>(d.sira);
  siraRef.current = d.sira;

  // own tracks: only the ones that are out (state "yayinda" with a Spotify URI) go in a playlist; the ones sent to
  // RouteNote / DistroKid that Spotify does not have yet are shown below them, waiting
  const [bekleyen, setBekleyen] = useState<Bekleyen[]>([]);
  const [bakiliyor, setBakiliyor] = useState(false);
  const [kendiSurum, setKendiSurum] = useState(0);                // bumped once a playlist is made: its tracks are used
  const kendiKoy = useCallback((v: { kendi: SParca[]; bekleyen?: Bekleyen[] }) => {
    // a track of an automatic-release profile only ever in its own type (sleep / ambient / noise never mix)
    setKendi([...v.kendi].filter((p) => !p.profil || p.tema === tema)
      .sort((a, b) => Number(!!a.kullanildi?.length) - Number(!!b.kullanildi?.length) || Number(b.tema === tema) - Number(a.tema === tema)));
    setBekleyen((v.bekleyen ?? []).filter((p) => p.tema === tema));
  }, [tema]);
  useEffect(() => {
    void api<{ kendi: SParca[]; bekleyen?: Bekleyen[] }>('/api/ambient/liste/kendi').then((r) => { if (r.ok) kendiKoy(r.veri); });
  }, [yayin, kendiKoy, kendiSurum]);
  const kendiBul = async () => {
    setBakiliyor(true);
    const r = await api<{ kendi: SParca[]; bekleyen: Bekleyen[]; bulunan: number; error?: string }>('/api/ambient/liste/kendi/bul', {});
    setBakiliyor(false);
    if (!r.ok) { bildir(r.veri.error ?? 'Spotify\'da aranamadı', 'hata'); return; }
    kendiKoy(r.veri);
    bildir(r.veri.bulunan ? `Spotify'da ${r.veri.bulunan} yeni parçan bulundu` : 'Yeni parça yok: bekleyenler Spotify\'da henüz görünmüyor', r.veri.bulunan ? 'iyi' : 'bilgi');
  };
  // a track already in one of your playlists is never used again; the others of this type are in
  const kendiAcik = useCallback((p: SParca) => !p.kullanildi?.length && (p.profil ? true : d.kendiElle[p.uri] ?? (p.tema === tema)),
    [d.kendiElle, tema]);
  const kendiYeni = useMemo(() => kendi.filter((p) => !p.kullanildi?.length), [kendi]);
  const kendiAktif = useMemo(() => kendi.filter(kendiAcik), [kendi, kendiAcik]);

  // the order: recomputed on every change (locked tracks keep their places)
  const oran = useGecikmeli(d.oran, 120);
  const uzunluk = useGecikmeli(d.uzunluk, 120);
  const hesapla = useCallback(async () => {
    const no = ++istekNo.current;
    setHesaplaniyor(true);
    const kilitli = (siraRef.current ?? []).map((p, i) => (p.kilitli ? { konum: i, uri: p.uri } : null)).filter(Boolean);
    const r = await api<Sandvic>('/api/ambient/liste/sandwich', {
      kendi: kendiAktif, taninmis: d.taninmis, oran, uzunluk, tohum: d.tohum, kilitli, ...d.kural,
    });
    if (no !== istekNo.current) return;
    setHesaplaniyor(false);
    if (!r.ok) { bildir(r.veri.error ?? 'Sıra hesaplanamadı', 'hata'); return; }
    setD((x) => ({ ...x, sira: r.veri.sira }));
    setIst(r.veri.istatistik); setUyarilar(r.veri.uyarilar); setIhlaller(r.veri.ihlaller);
  }, [kendiAktif, d.taninmis, oran, uzunluk, d.tohum, d.kural, bildir]);
  useEffect(() => { void hesapla(); }, [hesapla]);

  const denetle = useCallback(async (sira: SParca[]) => {
    const no = ++istekNo.current;
    const r = await api<{ ihlaller: Ihlal[]; istatistik: Istatistik }>('/api/ambient/liste/denetle', { sira, oran: d.oran, ...d.kural });
    if (no !== istekNo.current || !r.ok) return;
    setIhlaller(r.veri.ihlaller); setIst((x) => ({ ...(x ?? r.veri.istatistik), ...r.veri.istatistik }));
  }, [d.oran, d.kural]);

  // ---- the well-known tracks: search, paste ----
  const [sorgu, setSorgu] = useState('');
  const [sonuclar, setSonuclar] = useState<SParca[] | null>(null);
  const [araniyor, setAraniyor] = useState(false);
  const [yapistir, setYapistir] = useState('');
  const [cozuluyor, setCozuluyor] = useState(false);
  const ekli = useMemo(() => new Set(d.taninmis.map((p) => p.uri)), [d.taninmis]);
  const kendiUri = useMemo(() => new Set(kendi.map((p) => p.uri)), [kendi]);

  const ekle = (yeni: SParca[]) => {
    const eski = yeni.filter((p) => kullanilan.has(p.uri) && !ekli.has(p.uri));
    const temiz = yeni.filter((p) => !ekli.has(p.uri) && !kendiUri.has(p.uri) && !kullanilan.has(p.uri));
    if (yeni.some((p) => kendiUri.has(p.uri))) bildir('Kendi parçan tanınmış listesine eklenmez; o sol sütunda', 'bilgi');
    if (eski.length) bildir(`${eski.length} şarkı daha önce bir listende kullanıldı, eklenmedi`, 'bilgi');
    if (temiz.length) guncelle({ taninmis: [...d.taninmis, ...temiz.map((p) => ({ ...p, tur: 'taninmis' as const, kilitli: false }))] });
    return temiz.length;
  };
  const ara = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sorgu.trim()) return;
    setAraniyor(true);
    const r = await api<{ parcalar: SParca[] }>('/api/ambient/spotify/ara', { q: sorgu });
    setAraniyor(false);
    if (r.ok) setSonuclar(r.veri.parcalar);
    else bildir(r.veri.error ?? 'Arama yapılamadı', 'hata');
  };
  const yapistirEkle = async () => {
    const satirlar = yapistir.split(/[\s,]+/).map((s) => s.trim()).filter(Boolean);
    const uris = [...new Set(satirlar.map(uriNormalize))];
    const gecersiz = satirlar.filter((s) => !uriNormalize(s)).length;
    const gecerli = uris.filter((u): u is string => !!u);
    if (!gecerli.length) { bildir('Geçerli Spotify parça linki bulunamadı (open.spotify.com/track/… ya da spotify:track:…)', 'hata'); return; }
    setCozuluyor(true);
    const sonuc: SParca[] = [];
    if (spotify?.bagli) {
      for (const u of gecerli) {
        if (ekli.has(u)) continue;
        const r = await api<{ parca: SParca }>('/api/ambient/spotify/coz', { link: u });
        sonuc.push(r.ok ? r.veri.parca : { uri: u, ad: null, sanatcilar: [] });
      }
    } else {
      gecerli.forEach((u) => sonuc.push({ uri: u, ad: null, sanatcilar: [] }));
    }
    setCozuluyor(false);
    const n = ekle(sonuc);
    setYapistir('');
    bildir(`${n} parça eklendi${gecersiz ? `, ${gecersiz} satır geçersizdi` : ''}${!spotify?.bagli ? ' (Spotify bağlı değil: adlar ve sanatçılar bilinmiyor, sanatçı kuralı denetlenemez)' : ''}`,
      gecersiz ? 'bilgi' : 'iyi');
  };

  // ---- auto fill: from Spotify's search, or from a pool pasted from popular playlists ----
  const hedefSayi = ist?.hedef_taninmis ?? 30;
  const eksik = Math.max(0, hedefSayi - d.taninmis.length);
  const adet = d.koru ? eksik : hedefSayi;
  const hedefMs = d.hedefSure * 60_000;
  const sureMs = (ist?.sure_dk ?? 0) * 60_000;                     // the order as it stands
  const sureEksikDk = Math.max(0, Math.ceil((hedefMs - sureMs) / 60_000));
  // what the picks should add up to: the target, less what stays (the list as it is, or only your tracks)
  const kalanSureMs = Math.max(0, hedefMs - (d.koru ? sureMs : toplamMs(kendiAktif)));
  const [dolduruluyor, setDolduruluyor] = useState<'arama' | 'havuz' | 'zincir' | null>(null);
  const [notlar, setNotlar] = useState<string[]>([]);
  const [populer, setPopuler] = useState<PListe[] | null>(null);
  const [listelerYukleniyor, setListelerYukleniyor] = useState(false);
  const [havuzMetni, setHavuzMetni] = useState('');
  const [sonAcilan, setSonAcilan] = useState<string | null>(null);
  const [gizlenen, setGizlenen] = useState(0);
  const [gecmis, setGecmis] = useState<Gecmis | null>(null);
  const gecmisAl = useCallback(() => {
    void api<Gecmis>('/api/ambient/liste/gecmis').then((r) => { if (r.ok) setGecmis(r.veri); });
  }, []);
  const kullanilan = useMemo(() => new Set(gecmis?.kullanilanUriler ?? []), [gecmis?.kullanilanUriler]);
  // a draft still holding tracks of a playlist made already (made before this rule, or in another tab): they go
  useEffect(() => {
    if (!kullanilan.size) return;
    const n = d.taninmis.filter((p) => kullanilan.has(p.uri)).length;
    if (!n) return;
    setD((x) => ({ ...x, taninmis: x.taninmis.filter((p) => !kullanilan.has(p.uri)), sira: null }));
    bildir(`Taslaktan daha önce bir listende kullanılmış ${n} şarkı çıkarıldı`, 'bilgi');
  }, [kullanilan]);                                                               // eslint-disable-line react-hooks/exhaustive-deps
  // a playlist made: the draft starts again empty (the name, cover and settings stay), its tracks are used
  const yeniTaslak = () => {
    setD((x) => ({ ...x, taninmis: [], sira: null, tohum: yeniTohum(), kapakTohum: yeniTohum(), ad: '', aciklama: '', kendiElle: {} }));
    setKendiSurum((n) => n + 1);
    gecmisAl();
  };
  useEffect(() => { gecmisAl(); }, [gecmisAl]);
  const engelle = async (sanatci: string, kaldir = false) => {
    const r = await api<{ engelli: string[] }>('/api/ambient/liste/engelle', { sanatci, kaldir });
    if (!r.ok) { bildir(r.veri.error ?? 'Olmadı', 'hata'); return; }
    setGecmis((g) => (g ? { ...g, engelli: r.veri.engelli } : g));
    if (kaldir) { bildir(`${sanatci} yeniden seçilebilir`, 'bilgi'); return; }
    const ad = sanatci.trim().toLocaleLowerCase('tr');
    const var_ = (p: SParca) => (p.sanatcilar ?? []).some((a) => a.trim().toLocaleLowerCase('tr') === ad);
    const n = d.taninmis.filter(var_).length;
    setD((x) => ({ ...x, taninmis: x.taninmis.filter((p) => !var_(p)), sira: x.sira ? x.sira.filter((p) => p.tur === 'kendi' || !var_(p)) : x.sira }));
    bildir(`${sanatci} engellendi${n ? `, ${n} şarkısı çıkarıldı` : ''}; otomatik doldurma onu bir daha seçmez`, 'iyi');
  };
  const bilinenSozlu = useMemo(() => new Set((gecmis?.sozluSanatcilar ?? []).map((a) => a.toLowerCase())), [gecmis?.sozluSanatcilar]);
  const sozluler = useMemo(() => d.taninmis.filter((p) => sozluMu(p, bilinenSozlu)), [d.taninmis, bilinenSozlu]);
  // once the lists are in: the draft loses its sung tracks and the blocked artists' (a draft from before the filters)
  const temizlendi = useRef(false);
  useEffect(() => {
    if (!gecmis || temizlendi.current) return;
    temizlendi.current = true;
    const engelli = new Set(gecmis.engelli.map((a) => a.trim().toLocaleLowerCase('tr')));
    const at = d.taninmis.filter((p) => sozluMu(p, bilinenSozlu)
      || (p.sanatcilar ?? []).some((a) => engelli.has(a.trim().toLocaleLowerCase('tr'))));
    if (!at.length) return;
    const uri = new Set(at.map((p) => p.uri));
    setD((x) => ({ ...x, taninmis: x.taninmis.filter((p) => !uri.has(p.uri)), sira: x.sira ? x.sira.filter((p) => !uri.has(p.uri)) : x.sira }));
    const adlar = [...new Set(at.flatMap((p) => p.sanatcilar ?? []))];
    bildir(`${TEMA_AD[tema]} taslağından ${at.length} sözlü şarkı çıkarıldı: ${adlar.slice(0, 4).join(', ')}${adlar.length > 4 ? '…' : ''}`, 'iyi');
  }, [gecmis, bilinenSozlu]);                                                     // eslint-disable-line react-hooks/exhaustive-deps
  const sozluleriCikar = () => {
    const at = new Set(sozluler.map((p) => p.uri));
    setD((x) => ({ ...x, taninmis: x.taninmis.filter((p) => !at.has(p.uri)), sira: x.sira ? x.sira.filter((p) => !at.has(p.uri)) : x.sira }));
    bildir(`${at.size} sözlü görünen şarkı çıkarıldı`, 'iyi');
  };
  const havuzOzet = useMemo(() => {
    const say = new Map<string, number>();
    d.havuz.forEach((h) => new Set(h.uris).forEach((u) => say.set(u, (say.get(u) ?? 0) + 1)));
    return { toplam: say.size, coklu: [...say.values()].filter((n) => n > 1).length };
  }, [d.havuz]);

  const doldur = async (kaynak: 'arama' | 'havuz' | 'zincir') => {
    if (!adet) { bildir('Liste zaten hedefte; daha çok parça için oranı düşür ya da "Eklediklerimi koru"yu kapat', 'bilgi'); return; }
    if (!d.koru && d.taninmis.length && !window.confirm('Şu anki tanınmış parçalar yenileriyle değiştirilsin mi?')) return;
    const mevcut = d.koru ? d.taninmis : [];
    setDolduruluyor(kaynak);
    const r = await api<{ parcalar: SParca[]; notlar: string[] }>('/api/ambient/liste/otomatik', {
      kaynak, tema, adet, mevcut, listeler: kaynak === 'havuz' ? d.havuz.map((h) => h.uris) : undefined,
      digerTaslaklar: digerTaslaklar(tema), kalanSureMs,
      ...(kaynak === 'zincir' ? { baslangic: d.zincirBaslangic.trim(), herSanatci: d.zincirHer } : {}),
    });
    setDolduruluyor(null);
    if (!r.ok) {
      bildir(r.veri.girisGerekli ? 'Önce Ayarlar\'dan Spotify\'a bağlan' : (r.veri.error ?? 'Doldurulamadı'), 'hata');
      return;
    }
    setNotlar(r.veri.notlar);
    setD((x) => ({ ...x, taninmis: [...(x.koru ? x.taninmis : []), ...r.veri.parcalar], sira: x.koru ? x.sira : null }));
    bildir(`${r.veri.parcalar.length} tanınmış parça eklendi`, r.veri.parcalar.length ? 'iyi' : 'bilgi');
  };
  const listeleriBul = async () => {
    setListelerYukleniyor(true);
    const r = await api<{ listeler: PListe[]; gizlenen: number }>('/api/ambient/liste/populer', { tema });
    setListelerYukleniyor(false);
    if (r.ok) { setPopuler(r.veri.listeler); setGizlenen(r.veri.gizlenen ?? 0); }
    else bildir(r.veri.girisGerekli ? 'Önce Ayarlar\'dan Spotify\'a bağlan' : (r.veri.error ?? 'Listeler bulunamadı'), 'hata');
  };
  const havuzaEkle = () => {
    const uris = [...new Set(havuzMetni.split(/[\s,]+/).map(uriNormalize).filter((u): u is string => !!u))].slice(0, HAVUZ_PARCA);
    if (!uris.length) { bildir('Geçerli Spotify parça linki bulunamadı: listede bir parçaya tıkla, Ctrl+A, Ctrl+C', 'hata'); return; }
    if (d.havuz.length >= HAVUZ_LISTE) { bildir(`Havuzda en çok ${HAVUZ_LISTE} liste olur`, 'hata'); return; }
    guncelle({ havuz: [...d.havuz, { ad: sonAcilan ?? `Liste ${d.havuz.length + 1}`, uris }] });
    setHavuzMetni(''); setSonAcilan(null);
    bildir(`${uris.length} parça havuza eklendi`, 'iyi');
  };

  // ---- the strip: drag and drop, keyboard moves, locks ----
  const [surukle, setSurukle] = useState<number | null>(null);
  const [hedef, setHedef] = useState<number | null>(null);
  const [duyuru, setDuyuru] = useState('');
  const satirlar = useRef<(HTMLLIElement | null)[]>([]);
  const odak = useRef<number | null>(null);
  useEffect(() => {
    if (odak.current !== null) { satirlar.current[odak.current]?.focus(); odak.current = null; }
  });
  const tasi = (from: number, to: number) => {
    const sira = d.sira;
    if (!sira || from === to || to < 0 || to >= sira.length) return;
    const yeni = [...sira];
    const [p] = yeni.splice(from, 1);
    yeni.splice(to, 0, { ...p, kilitli: true });
    guncelle({ sira: yeni });
    setDuyuru(`${p.ad ?? 'Parça'} ${to + 1}. sıraya taşındı ve kilitlendi`);
    void denetle(yeni);
    return to;
  };
  const kilitDegis = (i: number) => {
    if (!d.sira) return;
    const yeni = d.sira.map((p, j) => (j === i ? { ...p, kilitli: !p.kilitli } : p));
    guncelle({ sira: yeni });
    setDuyuru(`${yeni[i].ad ?? 'Parça'} ${yeni[i].kilitli ? 'kilitlendi' : 'kilidi açıldı'}`);
  };
  const ihlalKonum = useMemo(() => {
    const m = new Map<number, string[]>();
    ihlaller.forEach((x) => m.set(x.konum, [...(m.get(x.konum) ?? []), x.mesaj]));
    return m;
  }, [ihlaller]);
  const kilitSayisi = (d.sira ?? []).filter((p) => p.kilitli).length;

  // ---- name, description, cover ----
  const sanatcilar = useMemo(() => [...new Set(d.taninmis.flatMap((p) => p.sanatcilar ?? []))], [d.taninmis]);
  const [oneriler, setOneriler] = useState<string[]>([]);
  const [sorunlar, setSorunlar] = useState<{ ad: string[]; aciklama: string[] }>({ ad: [], aciklama: [] });
  const oner = useCallback(async (tohum?: number) => {
    const r = await api<{ adlar: string[]; aciklama: string }>('/api/ambient/liste/isim', {
      tema, tohum: tohum ?? yeniTohum(), parcaSayisi: d.sira?.length || undefined, sureDk: ist?.sure_dk || undefined, sanatcilar,
    });
    if (!r.ok) return;
    setOneriler(r.veri.adlar);
    setD((x) => ({ ...x, ad: x.ad || r.veri.adlar[0], aciklama: x.aciklama || r.veri.aciklama }));
    return r.veri;
  }, [tema, d.sira?.length, ist?.sure_dk, sanatcilar]);
  useEffect(() => { if (!oneriler.length) void oner(d.kapakTohum); }, []);          // eslint-disable-line react-hooks/exhaustive-deps
  const adG = useGecikmeli(d.ad, 350);
  const acG = useGecikmeli(d.aciklama, 350);
  useEffect(() => {
    void api<{ ad: string[]; aciklama: string[] }>('/api/ambient/liste/isim', { ad: adG, aciklama: acG, sanatcilar }).then((r) => {
      if (r.ok) setSorunlar(r.veri);
    });
  }, [adG, acG, sanatcilar]);
  const kapakAd = useGecikmeli(d.ad, 900);
  const kapakYazisi = d.kapakStil === 'manzara' ? d.kapakYazi : d.ikonYazi;
  const kapakUrl = `/api/ambient/liste/kapak?ad=${encodeURIComponent(kapakAd)}&tohum=${d.kapakTohum}&yazi=${kapakYazisi ? 1 : 0}`
    + `&stil=${d.kapakStil}&tema=${tema}`;
  const [kapakYukleniyor, setKapakYukleniyor] = useState(true);
  useEffect(() => setKapakYukleniyor(true), [kapakUrl]);

  // ---- send / copy ----
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [sonuc, setSonuc] = useState<{ link?: string; hata?: string; limit?: boolean; kapak?: string | null } | null>(null);
  const [kopyaMetni, setKopyaMetni] = useState<string | null>(null);
  const uris = (d.sira ?? []).map((p) => p.uri);
  const tekrar = ihlaller.some((x) => x.kural === 'tekrar');
  const adHatali = sorunlar.ad.length > 0 || !d.ad.trim();
  const kopyala = async () => {
    const metin = uris.join('\n');
    try {
      await navigator.clipboard.writeText(metin);
      bildir(`${uris.length} parça kopyalandı: Spotify masaüstünde yeni bir listeye yapıştır (Ctrl+V)`, 'iyi');
      setKopyaMetni(null);
      const r = await api<Gecmis>('/api/ambient/liste/kaydet', { ad: d.ad.trim(), tema, uris });
      if (r.ok) { setGecmis(r.veri); yeniTaslak(); }
    } catch {
      setKopyaMetni(metin);                                                 // no clipboard: select it by hand
    }
  };
  const gonder = async () => {
    setGonderiliyor(true); setSonuc(null);
    const r = await api<{ link: string; eklenen: number; kapak: string | null }>('/api/ambient/liste/olustur', {
      ad: d.ad.trim(), aciklama: d.aciklama.trim(), uris, herkeseAcik: d.herkeseAcik, kapak: { tohum: d.kapakTohum, yazi: kapakYazisi, stil: d.kapakStil, tema }, sanatcilar, tema,
    });
    setGonderiliyor(false);
    if (r.ok) {
      setSonuc({ link: r.veri.link, kapak: r.veri.kapak });
      const liste = yerel<{ ad: string; link: string; tarih: number }[]>('ambient.listeler', []);
      yerelYaz('ambient.listeler', [{ ad: d.ad.trim(), link: r.veri.link, tarih: Date.now() }, ...liste].slice(0, 30));
      bildir(`"${d.ad.trim()}" Spotify hesabında oluşturuldu (${r.veri.eklenen} parça). Taslak boşaltıldı: sıradaki listeye kullanılmamış şarkılar girer`, 'iyi');
      yeniTaslak();
    } else {
      setSonuc({ hata: r.veri.error ?? 'Gönderilemedi', limit: r.veri.limit || r.durum === 403 });
      if (r.veri.girisGerekli) bildir('Önce Ayarlar\'dan Spotify\'a bağlan', 'hata');
    }
  };

  const yuzde = Math.round(d.oran * 100);
  const sira = d.sira ?? [];

  return (
    <div className="flex flex-col gap-5">
      {/* the toolbar: ratio, reshuffle, counters */}
      <section className="cam p-4 md:p-5 flex flex-col gap-4" aria-label="Oran ve sayaçlar">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-4">
          <label className="flex-1 min-w-[240px]">
            <span className="flex items-center justify-between text-xs mb-1">
              <span className="amb-etiket !mb-0">Kendi parçalarının payı (en çok)</span>
              <span className="vurgu font-semibold tabular-nums text-sm">%{yuzde}</span>
            </span>
            <input
              type="range" min={5} max={25} step={1} value={yuzde} className="kaydirici"
              style={{ ['--dolu' as string]: `${((yuzde - 5) / 20) * 100}%` }}
              onChange={(e) => guncelle({ oran: Number(e.target.value) / 100 })} aria-valuetext={`yüzde ${yuzde}`}
            />
            <span className="flex justify-between text-[10px] cok-soluk"><span>%5</span><span>%25</span></span>
          </label>
          <label className="flex-1 min-w-[240px]">
            <span className="flex items-center justify-between text-xs mb-1">
              <span className="amb-etiket !mb-0">Liste uzunluğu</span>
              <span className="vurgu font-semibold tabular-nums text-sm">{d.uzunluk} şarkı</span>
            </span>
            <input
              type="range" min={20} max={200} step={5} value={d.uzunluk} className="kaydirici"
              style={{ ['--dolu' as string]: `${((d.uzunluk - 20) / 180) * 100}%` }}
              onChange={(e) => guncelle({ uzunluk: Number(e.target.value) })} aria-valuetext={`${d.uzunluk} şarkı`}
            />
            <span className="flex justify-between text-[10px] cok-soluk"><span>20</span><span>200</span></span>
          </label>
          <label className="flex-1 min-w-[240px]">
            <span className="flex items-center justify-between text-xs mb-1">
              <span className="amb-etiket !mb-0">Hedef süre (en az)</span>
              <span className="vurgu font-semibold tabular-nums text-sm">{saatYaz(d.hedefSure)}</span>
            </span>
            <input
              type="range" min={SURE_MIN} max={SURE_MAX} step={10} value={d.hedefSure} className="kaydirici"
              style={{ ['--dolu' as string]: `${((d.hedefSure - SURE_MIN) / (SURE_MAX - SURE_MIN)) * 100}%` }}
              onChange={(e) => guncelle({ hedefSure: Number(e.target.value) })} aria-valuetext={saatYaz(d.hedefSure)}
            />
            <span className="flex justify-between text-[10px] cok-soluk">
              <span>1 sa</span>
              <button type="button" className="underline decoration-dotted hover:text-[var(--yazi)]" onClick={() => guncelle({ hedefSure: HEDEF_SURE })}>
                Uyku + 40 dk ({saatYaz(HEDEF_SURE)})
              </button>
              <span>12 sa</span>
            </span>
          </label>
          <dl className="flex items-center gap-5 text-sm" aria-live="polite">
            <div><dt className="text-[11px] cok-soluk">Toplam</dt><dd className="font-semibold tabular-nums text-lg">{ist?.toplam ?? 0}</dd></div>
            <div><dt className="text-[11px] cok-soluk">Tanınmış</dt><dd className="font-semibold tabular-nums text-lg">{ist?.taninmis ?? 0}</dd></div>
            <div><dt className="text-[11px] cok-soluk">Kendi</dt><dd className="font-semibold tabular-nums text-lg vurgu">{ist?.kendi ?? 0}</dd></div>
            <div><dt className="text-[11px] cok-soluk">Gerçek pay</dt><dd className="font-semibold tabular-nums text-lg">%{Math.round((ist?.pay ?? 0) * 100)}</dd></div>
            <div>
              <dt className="text-[11px] cok-soluk">Süre / hedef</dt>
              <dd className="font-semibold tabular-nums text-lg">
                <span className={sureEksikDk ? 'text-[var(--uyari)]' : 'text-[var(--iyi)]'}>{ist?.sure_dk ? sureYaz(ist.sure_dk * 60) : '–'}</span>
                <span className="text-xs soluk font-normal"> / {sureYaz(d.hedefSure * 60)}</span>
              </dd>
            </div>
          </dl>
          <div className="flex items-center gap-2">
            <button className="dugme" onClick={() => guncelle({ tohum: yeniTohum() })} disabled={!sira.length}
              title="Yeni bir tohumla yeniden karıştır; kilitli parçalar yerinde kalır">
              {hesaplaniyor ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <Shuffle size={14} aria-hidden />} Yeniden karıştır
            </button>
            {kilitSayisi > 0 && (
              <button className="dugme dugme-hayalet dugme-kucuk" onClick={() => { const y = sira.map((p) => ({ ...p, kilitli: false })); guncelle({ sira: y }); }}>
                <LockOpen size={12} aria-hidden /> {kilitSayisi} kilidi aç
              </button>
            )}
          </div>
        </div>
        <details className="text-xs">
          <summary className="cursor-pointer soluk inline-flex items-center gap-1.5 select-none"><SlidersHorizontal size={12} aria-hidden /> Kurallar: ilk {d.kural.basKoru} ve son {d.kural.sonKoru} parça tanınmış, aralarda en az {d.kural.minAralik} tanınmış, aynı sanatçı arka arkaya yok</summary>
          <div className="mt-3 flex flex-wrap gap-4">
            {([['basKoru', 'Baştaki tanınmış', 0, 10], ['sonKoru', 'Sondaki tanınmış', 0, 10], ['minAralik', 'Aradaki en az tanınmış', 1, 20]] as const).map(([k, ad, lo, hi]) => (
              <label key={k} className="flex items-center gap-2">
                <span className="soluk">{ad}</span>
                <input type="number" min={lo} max={hi} value={d.kural[k]} className="amb-alan !h-8 !w-16 !text-[13px] tabular-nums"
                  onChange={(e) => { const v = Math.min(hi, Math.max(lo, Number(e.target.value) || lo)); guncelle({ kural: { ...d.kural, [k]: v } }); }} />
              </label>
            ))}
          </div>
        </details>
        {(uyarilar.length > 0 || ihlaller.length > 0) && (
          <ul className="flex flex-col gap-1.5" aria-label="Uyarılar">
            {ihlaller.map((x, i) => (
              <li key={`i${i}`} className="flex gap-2 text-xs text-[var(--hata)]"><TriangleAlert size={13} className="shrink-0 mt-0.5" aria-hidden />Kural: {x.mesaj}</li>
            ))}
            {uyarilar.map((u, i) => (
              <li key={`u${i}`} className="flex gap-2 text-xs text-[var(--uyari)]"><TriangleAlert size={13} className="shrink-0 mt-0.5" aria-hidden />{u}</li>
            ))}
          </ul>
        )}
      </section>

      {/* auto fill */}
      <Kart baslik="Otomatik doldur" ikon={<WandSparkles size={15} />} id="otomatik" govdeSinif="p-4 md:p-5 flex flex-col gap-4"
        sag={<span className="text-xs soluk tabular-nums">Hedef <b className="text-[var(--yazi)]">{hedefSayi}</b> tanınmış · {eksik > 0 ? <span className="text-[var(--uyari)]">{eksik} eksik</span> : 'tamam'}{sureEksikDk > 0 && <> · süre <span className="text-[var(--uyari)]">{saatYaz(sureEksikDk)} eksik</span></>}</span>}>
        <div className="flex flex-wrap items-end gap-x-4 gap-y-2">
          <span className="rozet rozet-vurgu !h-8 !px-3 !text-xs">Tür: {TEMA_AD[tema]}</span>
          <label className="flex items-center gap-2 text-xs soluk h-8">
            <input type="checkbox" checked={d.koru} onChange={(e) => guncelle({ koru: e.target.checked })} className="accent-[var(--vurgu-koyu)] w-4 h-4" />
            Eklediklerimi koru
          </label>
          <p className="text-xs cok-soluk flex-1 min-w-[220px]">
            {kendiAktif.length
              ? `${d.uzunluk} şarkılık liste: ${kendiAktif.length} kendi parçan ve ${hedefSayi} tanınmış şarkı.`
              : `Bu türde seçili kendi parçan yok: ${hedefSayi} şarkılık bir taban kurulur, parçaların eklenince aralarına yerleşir.`}
            {' '}Yalnızca sözsüz şarkılar: tür filtreli arama, sözlü görünenler (explicit, feat., slowed, tanınmış şarkıcı ve rapçiler) ve engellediğin sanatçılar alınmaz.
            {' '}Süre hedefi ({saatYaz(d.hedefSure)}) için önce yeterince uzun şarkılar seçilir.
            {!adet && (sureEksikDk > 0
              ? ' Liste dolu ama süre hedefin altında: uzunluğu artır ya da "Eklediklerimi koru"yu kapatıp yeniden doldur.'
              : ' Liste şu an hedefte; baştan doldurmak için "Eklediklerimi koru"yu kapat.')}
          </p>
        </div>
        <div className="grid md:grid-cols-2 gap-4 items-start">
          <div className="cam-ic p-4 flex flex-col gap-3 md:col-span-2">
            <h3 className="text-sm font-medium flex items-center gap-2"><Link2 size={14} className="vurgu" aria-hidden /> Sanatçı zincirinden</h3>
            <p className="text-xs soluk leading-relaxed">
              Bir sanatçıdan başlar, ondan birkaç şarkı alır; sonra aynı plak şirketindeki ya da onunla parça yapan, daha önce uğranmamış
              başka bir sanatçıya geçer, ondan da alır, öyle devam eder. Her doldurmada başka bir yol, başka şarkılar.
              Spotify "Fans also like" listesini uygulamalara vermiyor; benzerlik plak şirketinden ve ortak parçalardan kurulur.
              Sözlü şarkıcılar, engellediğin sanatçılar ve başka türün parçaları zincire girmez.
            </p>
            <div className="flex flex-wrap items-end gap-3">
              <label className="flex flex-col gap-1 flex-1 min-w-[220px]">
                <span className="amb-etiket !mb-0">Başlangıç sanatçısı</span>
                <input className="amb-alan" value={d.zincirBaslangic} placeholder="ör. Calmly ya da open.spotify.com/artist/…"
                  onChange={(e) => guncelle({ zincirBaslangic: e.target.value })}
                  onKeyDown={(e) => { if (e.key === 'Enter' && d.zincirBaslangic.trim() && spotify?.bagli && adet && !dolduruluyor) void doldur('zincir'); }} />
              </label>
              <label className="flex flex-col gap-1">
                <span className="amb-etiket !mb-0">Her sanatçıdan</span>
                <input type="number" min={1} max={10} value={d.zincirHer} className="amb-alan !w-20 tabular-nums"
                  onChange={(e) => guncelle({ zincirHer: Math.min(10, Math.max(1, Number(e.target.value) || 1)) })} />
              </label>
              <button className="dugme dugme-ana" disabled={!spotify?.bagli || !!dolduruluyor || !adet || !d.zincirBaslangic.trim()} onClick={() => void doldur('zincir')}>
                {dolduruluyor === 'zincir' ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <Link2 size={14} aria-hidden />} Zincirle doldur{adet ? ` (${adet})` : ''}
              </button>
            </div>
            {dolduruluyor === 'zincir' && <p className="text-[11px] cok-soluk" role="status">Sanatçıdan sanatçıya geçiliyor; 200 şarkılık bir liste birkaç dakika sürebilir.</p>}
          </div>
          <div className="cam-ic p-4 flex flex-col gap-3">
            <h3 className="text-sm font-medium flex items-center gap-2"><Search size={14} className="vurgu" aria-hidden /> Spotify aramasından</h3>
            <p className="text-xs soluk leading-relaxed">
              Spotify'ın tür etiketiyle arar (ör. <code className="font-mono">genre:"sleep"</code>, <code className="font-mono">genre:"white noise"</code>): bu türde sözlü pop şarkı çıkmaz.
              Sanatçı başına en çok 2 (yeni sanatçı kalmazsa uzun listede biraz daha), senin parçaların hariç. Spotify dinlenme sayısı vermediği için hepsi hit olmayabilir; göndermeden önce göz at.
            </p>
            <button className="dugme dugme-ana self-start" disabled={!spotify?.bagli || !!dolduruluyor || !adet} onClick={() => void doldur('arama')}>
              {dolduruluyor === 'arama' ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <WandSparkles size={14} aria-hidden />} Spotify'dan doldur{adet ? ` (${adet})` : ''}
            </button>
            {!spotify?.bagli && (
              <p className="text-[11px] cok-soluk">Önce <button className="vurgu underline underline-offset-2" onClick={() => git('ayarlar')}>Spotify'a bağlan</button>.</p>
            )}
          </div>
          <div className="cam-ic p-4 flex flex-col gap-3">
            <h3 className="text-sm font-medium flex items-center gap-2"><Users size={14} className="vurgu" aria-hidden /> Popüler listelerden</h3>
            <p className="text-xs soluk leading-relaxed">
              Spotify başkalarının listelerindeki parçaları uygulamalara vermiyor. Listeyi sen kopyalarsın, seçimi sistem yapar:
              birden çok listede geçenler önce, sonra listede üstte olanlar.
            </p>
            <button className="dugme self-start" disabled={!spotify?.bagli || listelerYukleniyor} onClick={() => void listeleriBul()}>
              {listelerYukleniyor ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <Users size={14} aria-hidden />} Popüler listeleri bul
            </button>
            {populer && (
              <div className="cam-ic p-1">
                <div className="flex items-center justify-between px-2 py-1">
                  <span className="text-[11px] cok-soluk">{populer.length} liste, en çok takip edilen önce{gizlenen ? ` · ${gizlenen} liste adı sözlü şarkı gösterdiği için gizlendi` : ''}</span>
                  <button className="dugme dugme-hayalet dugme-kucuk dugme-ikon" aria-label="Listeleri kapat" onClick={() => setPopuler(null)}><X size={12} /></button>
                </div>
                <ul className="flex flex-col max-h-60 overflow-y-auto">
                  {populer.length === 0 && <li className="text-xs soluk px-2 py-3">Liste bulunamadı; başka bir tema dene</li>}
                  {populer.map((l) => (
                    <li key={l.id} className="flex items-center gap-2.5 px-2 py-1.5 rounded-lg hover:bg-white/[0.04]">
                      {l.gorsel ? <img src={l.gorsel} alt="" className="w-9 h-9 rounded-md object-cover shrink-0" loading="lazy" /> : <div className="w-9 h-9 rounded-md bg-white/5 shrink-0" />}
                      <div className="min-w-0 flex-1">
                        <div className="text-[13px] truncate">{l.ad ?? 'Adsız liste'}</div>
                        <div className="text-[11px] cok-soluk truncate">
                          {l.sahip ?? '?'}{l.parca_sayisi ? ` · ${l.parca_sayisi} parça` : ''} · {l.takipci != null ? `${sayiKisa.format(l.takipci)} takipçi` : 'takipçi bilinmiyor'}
                        </div>
                      </div>
                      <a className="dugme dugme-kucuk shrink-0" href={l.link} target="_blank" rel="noreferrer" onClick={() => setSonAcilan(l.ad)}
                        aria-label={`${l.ad ?? 'Liste'}: Spotify'da aç`}><ExternalLink size={12} aria-hidden /> Aç</a>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <ol className="text-[11px] soluk list-decimal pl-4 flex flex-col gap-0.5">
              <li>Listeyi Spotify uygulamasında aç (yukarıdan ya da kendin bul)</li>
              <li>Bir parçaya tıkla, <kbd className="font-mono">Ctrl+A</kbd> ile hepsini seç, <kbd className="font-mono">Ctrl+C</kbd> ile kopyala</li>
              <li>Aşağıya yapıştır, <b className="font-medium">Havuza ekle</b>; istersen başka listeleri de ekle</li>
            </ol>
            <div>
              <label className="gorunmez" htmlFor="havuz">Popüler listeden kopyalanan parça linkleri</label>
              <textarea id="havuz" value={havuzMetni} onChange={(e) => setHavuzMetni(e.target.value)} rows={3} className="amb-alan !text-[12px] font-mono"
                placeholder={sonAcilan ? `${sonAcilan}: parçaları buraya yapıştır` : 'https://open.spotify.com/track/…'} />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button className="dugme dugme-kucuk" disabled={!havuzMetni.trim()} onClick={havuzaEkle}><ListPlus size={12} aria-hidden /> Havuza ekle</button>
              <button className="dugme dugme-ana dugme-kucuk" disabled={!d.havuz.length || !!dolduruluyor || !adet} onClick={() => void doldur('havuz')}>
                {dolduruluyor === 'havuz' ? <Loader2 size={12} className="animate-spin" aria-hidden /> : <WandSparkles size={12} aria-hidden />} Havuzdan doldur{adet && d.havuz.length ? ` (${adet})` : ''}
              </button>
            </div>
            {d.havuz.length > 0 && (
              <div className="flex flex-col gap-1.5">
                <ul className="flex flex-wrap gap-1.5" aria-label="Havuzdaki listeler">
                  {d.havuz.map((h, i) => (
                    <li key={`${i}-${h.ad}`} className="rozet !pr-1 gap-1 max-w-full">
                      <span className="truncate max-w-[180px]">{h.ad}</span><span className="soluk tabular-nums">{h.uris.length}</span>
                      <button className="rounded hover:bg-white/10 p-0.5" aria-label={`${h.ad} havuzdan çıkar`}
                        onClick={() => guncelle({ havuz: d.havuz.filter((_, j) => j !== i) })}><X size={10} aria-hidden /></button>
                    </li>
                  ))}
                </ul>
                <span className="text-[11px] cok-soluk">Havuzda {havuzOzet.toplam} parça; {havuzOzet.coklu} tanesi birden çok listede</span>
              </div>
            )}
          </div>
        </div>
        {notlar.length > 0 && (
          <ul className="flex flex-col gap-0.5 text-[11px] soluk" aria-label="Son doldurmanın notları" aria-live="polite">
            {notlar.map((n, i) => <li key={i}>· {n}</li>)}
          </ul>
        )}
        {gecmis && (gecmis.listeler.length > 0 || gecmis.engelli.length > 0) && (
          <div className="flex flex-col gap-2 border-t border-white/5 pt-3 text-[11px] soluk">
            {gecmis.listeler.length > 0 && (
              <p>
                Daha önce kurulan {gecmis.listeler.length} listede {gecmis.kullanilan} tanınmış şarkı{gecmis.kendiKullanilan ? ` ve ${gecmis.kendiKullanilan} şarkın` : ''} kullanıldı; bunlar bir daha hiçbir listeye konmaz.{' '}
                {gecmis.listeler.slice(-3).map((l, i) => (
                  <span key={l.id}>{i ? ', ' : ''}{l.link ? <a className="vurgu underline underline-offset-2" href={l.link} target="_blank" rel="noreferrer">{l.ad}</a> : l.ad}</span>
                ))}
              </p>
            )}
            {gecmis.engelli.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5">
                <span>Engellenen sanatçılar:</span>
                {gecmis.engelli.map((a) => (
                  <span key={a} className="rozet !pr-1 gap-1">
                    {a}
                    <button className="rounded hover:bg-white/10 p-0.5" aria-label={`${a} engelini kaldır`} onClick={() => void engelle(a, true)}><X size={10} aria-hidden /></button>
                  </span>
                ))}
              </div>
            )}
          </div>
        )}
      </Kart>

      <div className="grid lg:grid-cols-2 xl:grid-cols-[0.85fr_1fr_1.25fr] gap-5 items-start">
        {/* own tracks */}
        <Kart baslik="Kendi parçaların" ikon={<Disc3 size={15} />} id="kendi" govdeSinif="p-2"
          sag={<span className="rozet" title="Bu listeye girecek / henüz kullanılmamış">{kendiAktif.length}/{kendiYeni.length}</span>}>
          {kendi.length > 0 && kendiYeni.length === 0 ? (
            <p className="text-xs soluk px-3 py-2">Bu türdeki parçalarının hepsi bir listende kullanıldı; yeni parçaların Spotify'a çıkınca buraya gelir.</p>
          ) : null}
          {kendi.length === 0 && bekleyen.length > 0 ? (
            <p className="text-xs soluk px-3 py-2">Bu türde Spotify'da görünen parçan henüz yok; gönderilenler aşağıda bekliyor.</p>
          ) : kendi.length === 0 ? (
            <BosDurum ikon={<Rocket size={18} />} baslik="Yayında parçan yok"
              aciklama="Yalnızca Spotify'da yayında olan (linki yapıştırılmış) parçalar listeye girer."
              eylem={<button className="dugme" onClick={() => git('yayin')}>Yayın sekmesi</button>} />
          ) : (
            <ul className="flex flex-col max-h-[460px] overflow-y-auto">
              {kendi.map((p) => {
                const ac = kendiAcik(p);
                const eski = !!p.kullanildi?.length;
                return (
                  <li key={p.uri} title={eski ? `Kullanıldı: ${p.kullanildi!.join(', ')}` : undefined}>
                    <label className={`flex items-center gap-3 px-3 py-2 rounded-xl ${eski ? 'opacity-50' : 'hover:bg-white/[0.03] cursor-pointer'}`}>
                      <input type="checkbox" checked={ac} disabled={eski} className="accent-[var(--vurgu-koyu)] w-4 h-4"
                        onChange={() => guncelle({ kendiElle: { ...d.kendiElle, [p.uri]: !ac } })} />
                      <span className={`isik-nokta shrink-0 ${ac ? '' : 'opacity-25'}`} aria-hidden />
                      <span className="min-w-0 flex-1">
                        <span className={`block text-sm truncate ${ac ? '' : 'soluk'}`}>{p.ad}</span>
                        <span className="block text-xs cok-soluk truncate">{sanatciYaz(p)}{p.sure_ms ? ` · ${sureYaz(p.sure_ms / 1000)}` : ''}{p.tema && p.tema !== tema ? ` · ${TEMA_AD[p.tema] ?? p.tema}` : ''}{eski ? ` · kullanıldı: ${p.kullanildi![0]}${p.kullanildi!.length > 1 ? ` +${p.kullanildi!.length - 1}` : ''}` : ''}</span>
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>
          )}
          {bekleyen.length > 0 && (
            <div className="flex flex-col gap-1 mt-2 pt-2 border-t border-white/[0.06]">
              <div className="flex items-center gap-2 px-3">
                <span className="text-xs font-medium flex-1">Gönderildi, Spotify'da bekleniyor <span className="cok-soluk font-normal">· {bekleyen.length}</span></span>
                <button className="dugme dugme-kucuk" onClick={() => void kendiBul()} disabled={bakiliyor}>
                  {bakiliyor ? <Loader2 size={12} className="animate-spin" aria-hidden /> : <RefreshCcw size={12} aria-hidden />} Spotify'da ara
                </button>
              </div>
              <ul className="flex flex-col max-h-[280px] overflow-y-auto">
                {bekleyen.map((p) => (
                  <li key={p.no} className="px-3 py-1.5 opacity-70">
                    <span className="block text-sm truncate soluk">{p.ad}</span>
                    <span className="block text-xs cok-soluk truncate">{p.sanatcilar.join(', ')}{p.sure_ms ? ` · ${sureYaz(p.sure_ms / 1000)}` : ''}</span>
                  </li>
                ))}
              </ul>
              <p className="text-[11px] cok-soluk px-3 pb-1">Spotify'da yayına girince listeye katılır; o zamana kadar playlist'e eklenemez.</p>
            </div>
          )}
        </Kart>

        {/* well-known tracks */}
        <Kart baslik="Tanınmış parçalar" ikon={<Music size={15} />} id="taninmis" govdeSinif="p-4 flex flex-col gap-4"
          sag={<span className="rozet">{d.taninmis.length}</span>}>
          {spotify?.bagli ? (
            <form onSubmit={ara} className="flex gap-2" role="search">
              <label className="relative flex-1">
                <span className="gorunmez">Spotify'da parça ara</span>
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 cok-soluk" aria-hidden />
                <input value={sorgu} onChange={(e) => setSorgu(e.target.value)} placeholder="Spotify'da ara: sanatçı ya da parça" className="amb-alan !pl-9" />
              </label>
              <button className="dugme" disabled={araniyor || !sorgu.trim()}>{araniyor ? <Loader2 size={14} className="animate-spin" aria-label="Aranıyor" /> : 'Ara'}</button>
            </form>
          ) : (
            <p className="text-xs soluk cam-ic p-3 leading-relaxed">
              Arama için <button className="vurgu underline underline-offset-2" onClick={() => git('ayarlar')}>Spotify'a bağlan</button>.
              Bağlanmadan da parça linklerini aşağıya yapıştırabilirsin (o zaman ad ve sanatçı bilinmez).
            </p>
          )}
          {sonuclar && (
            <div className="cam-ic p-1.5">
              <div className="flex items-center justify-between px-2 py-1">
                <span className="text-[11px] cok-soluk">{sonuclar.length} sonuç (Spotify en çok 10 veriyor)</span>
                <button className="dugme dugme-hayalet dugme-kucuk dugme-ikon" aria-label="Sonuçları kapat" onClick={() => setSonuclar(null)}><X size={12} /></button>
              </div>
              <ul className="flex flex-col max-h-64 overflow-y-auto">
                {sonuclar.length === 0 && <li className="text-xs soluk px-2 py-3">Sonuç yok</li>}
                {sonuclar.map((p) => {
                  const var_ = ekli.has(p.uri);
                  return (
                    <li key={p.uri} className="flex items-center gap-2.5 px-2 py-1.5 rounded-lg hover:bg-white/[0.04]">
                      {p.gorsel ? <img src={p.gorsel} alt="" className="w-8 h-8 rounded-md object-cover shrink-0" loading="lazy" /> : <div className="w-8 h-8 rounded-md bg-white/5 shrink-0" />}
                      <div className="min-w-0 flex-1">
                        <div className="text-[13px] truncate">{p.ad}</div>
                        <div className="text-[11px] cok-soluk truncate">{sanatciYaz(p)}</div>
                      </div>
                      <button className="dugme dugme-kucuk dugme-ikon" disabled={var_} onClick={() => ekle([p])} aria-label={var_ ? `${p.ad} eklendi` : `${p.ad} ekle`}>
                        {var_ ? <Check size={12} /> : <Plus size={12} />}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
          <div>
            <label className="amb-etiket flex items-center gap-1.5" htmlFor="yapistir"><Link2 size={11} aria-hidden /> Link yapıştır (her satıra bir parça)</label>
            <textarea id="yapistir" value={yapistir} onChange={(e) => setYapistir(e.target.value)} rows={3} className="amb-alan !text-[12px] font-mono"
              placeholder={'https://open.spotify.com/track/…\nspotify:track:…'} />
            <button className="dugme dugme-kucuk mt-2" onClick={() => void yapistirEkle()} disabled={!yapistir.trim() || cozuluyor}>
              {cozuluyor ? <Loader2 size={12} className="animate-spin" aria-hidden /> : <Plus size={12} aria-hidden />} Ekle
            </button>
          </div>
          {d.taninmis.length > 0 ? (
            <div>
              <div className="flex items-center justify-between mb-1">
                <span className="amb-etiket !mb-0">Eklenenler (bu sırayla)</span>
                {sozluler.length > 0 && (
                  <button className="dugme dugme-kucuk !text-[var(--uyari)]" onClick={sozluleriCikar}><TriangleAlert size={12} aria-hidden /> {sozluler.length} sözlü görüneni çıkar</button>
                )}
                <button className="dugme dugme-hayalet dugme-kucuk" onClick={() => { if (window.confirm('Bütün tanınmış parçalar listeden çıkarılsın mı?')) guncelle({ taninmis: [], sira: null }); }}>Temizle</button>
              </div>
              <ul className="flex flex-col max-h-72 overflow-y-auto cam-ic p-1">
                {d.taninmis.map((p, i) => (
                  <li key={p.uri} className="flex items-center gap-2 px-2 py-1 rounded-lg hover:bg-white/[0.03]">
                    <span className="text-[11px] cok-soluk tabular-nums w-6 text-right shrink-0">{i + 1}</span>
                    <div className="min-w-0 flex-1">
                      <div className="text-[13px] truncate">{p.ad ?? p.uri}</div>
                      <div className="text-[11px] cok-soluk truncate">{sanatciYaz(p)}</div>
                    </div>
                    {sozluMu(p, bilinenSozlu) && <span className="rozet !text-[10px] shrink-0 !text-[var(--uyari)]" title="Explicit, adında feat. / slowed var ya da tanınmış bir şarkıcı / rapçi: büyük ihtimalle sözlü">sözlü?</span>}
                    {p.kac && p.kac > 1 ? <span className="rozet !text-[10px] shrink-0" title="Kaç popüler listede geçiyor">{p.kac} listede</span> : null}
                    {(p.sanatcilar?.length ?? 0) > 0 && (
                      <button className="dugme dugme-hayalet dugme-kucuk dugme-ikon" title={`${p.sanatcilar![0]}: engelle (bir daha seçilmez)`}
                        aria-label={`${p.sanatcilar![0]} sanatçısını engelle`} onClick={() => void engelle(p.sanatcilar![0])}><Ban size={12} /></button>
                    )}
                    <button className="dugme dugme-hayalet dugme-kucuk dugme-ikon" aria-label={`${p.ad ?? p.uri} çıkar`}
                      onClick={() => guncelle({ taninmis: d.taninmis.filter((x) => x.uri !== p.uri) })}><X size={12} /></button>
                  </li>
                ))}
              </ul>
            </div>
          ) : !sonuclar && (
            <p className="text-xs cok-soluk">Henüz tanınmış parça yok. Yukarıdan otomatik doldur, ara ya da link yapıştır; liste kendi parçalarından çok daha uzun olmalı.</p>
          )}
        </Kart>

        {/* the sandwich */}
        <Kart baslik="Sandviç" ikon={<ListMusic size={15} />} id="sandvic" className="lg:col-span-2 xl:col-span-1" govdeSinif="p-2"
          sag={<span className="text-[11px] cok-soluk hidden sm:inline">Sürükle ya da Alt+↑/↓ · L kilitler</span>}>
          <p className="gorunmez" aria-live="polite">{duyuru}</p>
          {sira.length === 0 ? (
            <BosDurum ikon={<ListMusic size={18} />} baslik="Önizleme boş" aciklama="Tanınmış parça ekledikçe sıra burada oluşur; kendi parçaların parlayan düğümler olarak görünür." />
          ) : (
            <ol className="flex flex-col gap-1 max-h-[640px] overflow-y-auto p-1" aria-label="Playlist sırası">
              {sira.map((p, i) => {
                const k = p.tur === 'kendi';
                const ih = ihlalKonum.get(i);
                return (
                  <li
                    key={p.uri} ref={(el) => { satirlar.current[i] = el; }} tabIndex={0} draggable
                    aria-label={`${i + 1}. ${p.ad ?? p.uri}, ${sanatciYaz(p)}${k ? ', kendi parçan' : ''}${p.kilitli ? ', kilitli' : ''}${ih ? `, kural: ${ih.join('; ')}` : ''}`}
                    onDragStart={(e) => { setSurukle(i); e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', String(i)); }}
                    onDragOver={(e) => { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; if (hedef !== i) setHedef(i); }}
                    onDrop={(e) => { e.preventDefault(); if (surukle !== null) tasi(surukle, i); setSurukle(null); setHedef(null); }}
                    onDragEnd={() => { setSurukle(null); setHedef(null); }}
                    onKeyDown={(e) => {
                      if (e.altKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
                        e.preventDefault();
                        const to = tasi(i, e.key === 'ArrowUp' ? i - 1 : i + 1);
                        if (to !== undefined) odak.current = to;
                      } else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
                        e.preventDefault();
                        satirlar.current[e.key === 'ArrowUp' ? Math.max(0, i - 1) : Math.min(sira.length - 1, i + 1)]?.focus();
                      } else if (e.key === 'l' || e.key === 'L') { e.preventDefault(); kilitDegis(i); }
                    }}
                    className={`group flex items-center gap-2.5 pl-1.5 pr-1 py-1.5 rounded-xl border cursor-grab active:cursor-grabbing transition-colors
                      ${k ? 'isik-dugum' : 'border-[var(--kenar)] bg-white/[0.02] hover:bg-white/[0.04]'}
                      ${surukle === i ? 'surukleniyor' : ''} ${hedef === i && surukle !== null && surukle !== i ? 'birakma-ust' : ''}
                      ${ih ? '!border-[rgba(252,165,165,0.55)]' : ''}`}
                    title={ih?.join('\n')}
                  >
                    <GripVertical size={14} className="cok-soluk shrink-0 opacity-60 group-hover:opacity-100" aria-hidden />
                    <span className={`text-[11px] tabular-nums w-6 text-right shrink-0 ${k ? 'vurgu font-semibold' : 'cok-soluk'}`}>{i + 1}</span>
                    {k ? <span className="isik-nokta shrink-0" aria-hidden /> : <span className="w-[0.55rem] h-[0.55rem] rounded-full bg-white/15 shrink-0" aria-hidden />}
                    <div className="min-w-0 flex-1">
                      <div className={`text-[13px] truncate ${k ? 'font-medium' : ''}`}>{p.ad ?? p.uri}</div>
                      <div className="text-[11px] cok-soluk truncate">{sanatciYaz(p)}</div>
                    </div>
                    {ih && <TriangleAlert size={13} className="text-[var(--hata)] shrink-0" aria-hidden />}
                    <button
                      className={`dugme dugme-hayalet dugme-kucuk dugme-ikon shrink-0 ${p.kilitli ? '!text-[var(--vurgu)]' : 'opacity-50 group-hover:opacity-100'}`}
                      onClick={() => kilitDegis(i)} aria-pressed={!!p.kilitli} aria-label={p.kilitli ? 'Kilidi aç' : 'Bu sırada kilitle'} tabIndex={-1}
                    >
                      {p.kilitli ? <Lock size={12} /> : <LockOpen size={12} />}
                    </button>
                  </li>
                );
              })}
            </ol>
          )}
        </Kart>
      </div>

      <div className="grid lg:grid-cols-[1fr_340px] gap-5 items-start">
        <Kart baslik="Ad ve açıklama" ikon={<Sparkles size={15} />} id="ad" govdeSinif="p-5 flex flex-col gap-4">
          <div className="flex flex-wrap items-end gap-2">
            <span className="rozet !h-9 !px-3 !text-xs">Tür: {TEMA_AD[tema]}</span>
            <button className="dugme" onClick={() => void oner()}><RefreshCcw size={13} aria-hidden /> Öneri</button>
            <button className="dugme dugme-hayalet" onClick={async () => { const r = await oner(); if (r) guncelle({ ad: r.adlar[0], aciklama: r.aciklama }); }}>Ad ve açıklamayı yenile</button>
          </div>
          {oneriler.length > 0 && (
            <div className="flex flex-wrap gap-1.5" aria-label="Ad önerileri">
              {oneriler.map((o) => (
                <button key={o} className={`rozet !h-7 !px-3 !text-xs hover:!text-[var(--yazi)] hover:!border-[var(--kenar-guclu)] ${d.ad === o ? 'rozet-vurgu' : ''}`}
                  onClick={() => guncelle({ ad: o })} aria-pressed={d.ad === o}>{o}</button>
              ))}
            </div>
          )}
          <label>
            <span className="amb-etiket flex justify-between"><span>Playlist adı</span><span className="tabular-nums normal-case tracking-normal">{d.ad.length}/80</span></span>
            <input value={d.ad} onChange={(e) => guncelle({ ad: e.target.value })} maxLength={80} className="amb-alan"
              aria-invalid={sorunlar.ad.length > 0} aria-describedby="ad-sorun" placeholder="Deep Sleep · Soft Piano & Rain" />
          </label>
          <label>
            <span className="amb-etiket flex justify-between"><span>Açıklama</span><span className="tabular-nums normal-case tracking-normal">{d.aciklama.length}/300</span></span>
            <textarea value={d.aciklama} onChange={(e) => guncelle({ aciklama: e.target.value })} maxLength={300} className="amb-alan" rows={3}
              aria-invalid={sorunlar.aciklama.length > 0} aria-describedby="ad-sorun" />
          </label>
          <div id="ad-sorun" aria-live="polite">
            {[...sorunlar.ad, ...sorunlar.aciklama].map((s, i) => (
              <p key={i} className="text-xs text-[var(--hata)] flex gap-1.5"><TriangleAlert size={12} className="mt-0.5 shrink-0" aria-hidden />{s}</p>
            ))}
            {!sorunlar.ad.length && !sorunlar.aciklama.length && d.ad.trim() && (
              <p className="text-xs text-[var(--iyi)] flex gap-1.5"><ShieldCheck size={12} className="mt-0.5 shrink-0" aria-hidden />Dürüst ve betimleyici: marka, başka sanatçı adı ya da iddia yok</p>
            )}
          </div>
          <p className="text-[11px] cok-soluk leading-relaxed border-t border-white/5 pt-3">{KURAL_METNI}</p>
        </Kart>

        <div className="flex flex-col gap-5">
          <Kart baslik="Kapak" ikon={<ImageIcon size={15} />} id="kapak" govdeSinif="p-4 flex flex-col gap-3">
            <div className="flex gap-1.5" role="group" aria-label="Kapak stili">
              {([['film', 'Rüya', <Aperture key="f" size={13} aria-hidden />], ['ikon', 'İkonlu', <Shapes key="i" size={13} aria-hidden />],
                ['manzara', 'Manzara', <Mountain key="m" size={13} aria-hidden />]] as const).map(([s, ad, ik]) => (
                <button key={s} className={`dugme dugme-kucuk flex-1 ${d.kapakStil === s ? 'dugme-ana' : ''}`} aria-pressed={d.kapakStil === s}
                  onClick={() => guncelle({ kapakStil: s, kapakSecildi: true })}>{ik} {ad}</button>
              ))}
            </div>
            <div className="relative aspect-square rounded-xl overflow-hidden cam-ic">
              <img src={kapakUrl} alt={`Playlist kapağı önizlemesi (${d.kapakStil === 'film' ? 'rüya gibi bir film fotoğrafı' : d.kapakStil === 'ikon' ? `${TEMA_AD[tema]} ikonu` : 'manzara'})${kapakYazisi ? `: ${kapakAd}` : ''}`} className="w-full h-full object-cover"
                onLoad={() => setKapakYukleniyor(false)} onError={() => setKapakYukleniyor(false)} />
              {kapakYukleniyor && <div className="absolute inset-0 grid place-items-center bg-black/30"><Loader2 size={20} className="animate-spin vurgu" aria-label="Kapak çiziliyor" /></div>}
            </div>
            <div className="flex items-center justify-between gap-2">
              <label className="flex items-center gap-2 text-xs soluk cursor-pointer">
                <input type="checkbox" checked={kapakYazisi} className="accent-[var(--vurgu-koyu)]"
                  onChange={(e) => guncelle(d.kapakStil === 'manzara' ? { kapakYazi: e.target.checked } : { ikonYazi: e.target.checked })} />
                Adı kapağa yaz
              </label>
              <button className="dugme dugme-kucuk" onClick={() => guncelle({ kapakTohum: yeniTohum() })}><RefreshCcw size={12} aria-hidden /> Başka kapak</button>
            </div>
          </Kart>

          <Kart baslik="Gönder" ikon={<Send size={15} />} id="gonder" govdeSinif="p-4 flex flex-col gap-3">
            <label className="flex items-center gap-2 text-xs soluk cursor-pointer">
              <input type="checkbox" checked={d.herkeseAcik} onChange={(e) => guncelle({ herkeseAcik: e.target.checked })} className="accent-[var(--vurgu-koyu)]" />
              Herkese açık liste (kapalıyken yalnız sen görürsün)
            </label>
            <button className="dugme dugme-ana h-11" onClick={() => void gonder()}
              disabled={!spotify?.bagli || !uris.length || adHatali || tekrar || gonderiliyor}
              title={!spotify?.bagli ? 'Önce Ayarlar\'dan Spotify\'a bağlan' : undefined}>
              {gonderiliyor ? <Loader2 size={15} className="animate-spin" aria-hidden /> : <Send size={15} aria-hidden />} Spotify'a gönder
            </button>
            <button className="dugme" onClick={() => void kopyala()} disabled={!uris.length}>
              <Copy size={14} aria-hidden /> URI listesini kopyala
            </button>
            {!spotify?.bagli && <p className="text-[11px] soluk">Spotify bağlı değil: sırayı kopyalayıp masaüstü uygulamasında yeni bir listeye yapıştırabilirsin.</p>}
            {kopyaMetni && (
              <textarea readOnly value={kopyaMetni} rows={4} className="amb-alan !text-[11px] font-mono" aria-label="URI listesi (seçip kopyala)"
                onFocus={(e) => e.currentTarget.select()} autoFocus />
            )}
            {sonuc?.link && (
              <div className="cam-ic p-3 text-xs flex flex-col gap-1 belir" role="status">
                <span className="text-[var(--iyi)] font-medium">Liste oluşturuldu</span>
                <a href={sonuc.link} target="_blank" rel="noreferrer" className="vurgu inline-flex items-center gap-1 underline underline-offset-2">Spotify'da aç <ExternalLink size={11} aria-hidden /></a>
                {sonuc.kapak && sonuc.kapak !== 'yuklendi' && <span className="text-[var(--uyari)]">Kapak {sonuc.kapak}</span>}
              </div>
            )}
            {sonuc?.hata && (
              <div className="p-3 rounded-xl border border-[rgba(252,165,165,0.3)] bg-[rgba(252,165,165,0.06)] text-xs leading-relaxed belir" role="alert">
                <p className="text-[var(--hata)]">{sonuc.hata}</p>
                {sonuc.limit && <button className="dugme dugme-kucuk mt-2" onClick={() => void kopyala()}><Copy size={12} aria-hidden /> URI listesini kopyala</button>}
              </div>
            )}
          </Kart>
        </div>
      </div>
    </div>
  );
}
