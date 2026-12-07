import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import {
  Play, Pause, Download, Square, Loader2, X, RefreshCw, ShieldCheck, Package, Trash2, ChevronDown, Check, Sparkles, Clock,
  Music, Leaf, ListFilter,
} from 'lucide-react';
import './AmbientAtolye.css';

// The ambient generator: a style, a length, a key and a nature bed in, a calm instrumental out (`python -m ambient arayuz`
// serves this page and runs ambient/uretici.py), delivered to the output folder (./cikti by default).
// Composed by rules, played on recordings of real instruments, mixed with FabFilter / Valhalla when installed (built-in
// stand-ins otherwise) -- no AI model anywhere, and every piece is checked for the decoder comb AI-music detectors look for.

type Tarz = 'piyano' | 'solo' | 'uyku' | 'uzay' | 'doga' | 'sinema' | 'kristal' | 'meditasyon' | 'lofi' | 'kayip' | 'ruya' | 'ruya_yavas' | 'uyku_ninni' | 'uyku_faz' | 'gece_arpi' | 'akan_piyano' | 'gurultu';
interface Is {
  id: string; tarz: Tarz; dakika: number; ton: string; doga: string; baslik: string;
  durum: 'calisiyor' | 'bitti' | 'hata' | 'durduruldu';
  baslangic: number; bitis?: number; asama: string; adim: number; satir: string; hata?: string;
}
interface Parca {
  no: number; baslik: string; tarih: number; wav?: string; mp3?: string; tarz?: string; ton?: string; bpm?: number;
  sure?: number; lufs?: number; tohum?: number; doga?: string; aiIzi?: string; aiZ?: number; kalite?: number; keyif?: number;
  yedek?: string[];
}

const TARZLAR: { k: Tarz; ad: string; not: string }[] = [
  { k: 'piyano', ad: 'Sakin Piyano', not: 'Yumuşak piyano melodisi, yaylılar, sıcak pad ve çanlar.' },
  { k: 'solo', ad: 'Solo Piyano', not: 'Yalnız piyano: sol elde akan arpejler, şarkı gibi bir melodi, pedal ve oda sesi.' },
  { k: 'uyku', ad: 'Derin Uyku', not: 'Çok yavaş, alçak ve karanlık; uzun pad\'ler, seyrek piyano.' },
  { k: 'uzay', ad: 'Uzay / Dron', not: 'Geniş dron ve pad\'ler, şarap kadehleri, yaylı vibrafon, ışıltılar.' },
  { k: 'doga', ad: 'Doğa & Meditasyon', not: 'Kalimba, arp ve el çanları; okyanus sesi, pentatonik.' },
  { k: 'sinema', ad: 'Sinematik Ambient', not: 'Yaylılar, korno ve piyano; daha duygusal, yükselen bölümler.' },
  { k: 'kristal', ad: 'Kristal / Kış', not: 'Arp figürleri, vibrafon melodisi, yüksek çanlar ve parıldayan (shimmer) yankı.' },
  { k: 'meditasyon', ad: 'Meditasyon', not: 'Şarkı kâseleri, derin dron ve yavaş pad; neredeyse hiç melodi yok.' },
  { k: 'lofi', ad: 'Lo-fi Sakin', not: 'Yumuşak swing davul, caz renkli akorlar, davula kilitli bas ve sakin bir melodi.' },
  { k: 'kayip', ad: 'Uzayda Kaybolmuş', not: 'Boşlukta yalnız bir sinyal, sürüklenen akorlar, etrafında dönen yıldızlar ve çok uzun bir uzay yankısı.' },
  { k: 'ruya', ad: 'Rüya / Dreamscape', not: 'Nostaljik, duygusal ambient: baştan sona dönen tek akor döngüsü, sekizlik nabız, akılda kalan bir motif; boğuk, sıcak ve dolgun. En iyisi 2-3 dk.' },
  { k: 'ruya_yavas', ad: 'Rüya (slowed + reverb)', not: 'Aynı rüya, yavaşlatılmış: perde ve tempo birlikte iner, bir salon yankısı daha eklenir.' },
  { k: 'uyku_ninni', ad: 'Uyku · Ninni', not: 'Çok yavaş pad\'ler üstünde ninni: kısa bir hücre sorulur, bir derece aşağıdan yanıtlanır; kalimba müzik kutusu.' },
  { k: 'uyku_faz', ad: 'Uyku · Faz Döngüleri', not: 'Aynı figür iki sesle, döngüler biraz farklı uzunlukta: sesler dakikalar içinde yavaşça kayıp yeniden buluşur.' },
  { k: 'gece_arpi', ad: 'Gece Arpı (Euclid)', not: 'Euclid ritmiyle akor seslerinin arpejlenmesi; her bölümde desen bir adım döner.' },
  { k: 'akan_piyano', ad: 'Akan Piyano (Markov)', not: 'Adımlı, hafif alçalan, nakaratı olmayan gezinen piyano; uzun notalar ve sessizlikler.' },
  { k: 'gurultu', ad: 'Sadece Gürültü / Doğa', not: 'Müziksiz: beyaz, pembe, kahverengi gürültü, fan, yağmur, dalga ya da rüzgâr. En az 2 dakika; "Doğa sesi" menüsünden türü seç.' },
];
const SURELER = [2, 3, 5, 8, 10, 15, 20, 30, 45, 60];
const TONLAR = ['otomatik', 'C', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'];
const DOGALAR: [string, string][] = [
  ['varsayilan', 'Tarzın kendi seçimi'], ['yok', 'Yok'], ['okyanus', 'Okyanus'], ['yagmur', 'Yağmur'], ['ruzgar', 'Rüzgâr'],
  ['beyaz', 'Beyaz gürültü'], ['pembe', 'Pembe gürültü'], ['kahve', 'Kahverengi gürültü'], ['fan', 'Fan / klima'],
];
const ADIMLAR = ['Beste', 'Çalma', 'Miks', 'Master', 'Kontrol'];
const SANATCI_KEY = 'ambient.yayinSanatci';

const sure = (ms: number) => {
  const s = Math.max(0, Math.round(ms / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
};
const tarih = (t: number) => new Date(t).toLocaleString('tr-TR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

interface Secenek<T> { deger: T; ad: string; aciklama?: string; sayi?: number }

// The page's dropdown (AmbientAtolye.css): a button that opens a list -- the select-only combobox of the WAI-ARIA
// practices: arrows / Home / End move, Enter / Space pick, Escape closes, typing jumps to a name, a click outside closes
function Secici<T extends string | number>({ etiket, ikon, deger, secenekler, onSec, kucuk = false, sag = false, genis = false }: {
  etiket: string; ikon?: React.ReactNode; deger: T; secenekler: Secenek<T>[]; onSec: (d: T) => void;
  kucuk?: boolean; sag?: boolean; genis?: boolean;
}) {
  const [acik, setAcik] = useState(false);
  const [etkin, setEtkin] = useState(0);
  const kok = useRef<HTMLDivElement>(null);
  const yazilan = useRef({ metin: '', zaman: 0 });
  const id = useId();
  const secili = secenekler.findIndex((s) => s.deger === deger);

  useEffect(() => {
    if (!acik) return;
    const disari = (e: MouseEvent) => { if (!kok.current?.contains(e.target as Node)) setAcik(false); };
    document.addEventListener('mousedown', disari);
    return () => document.removeEventListener('mousedown', disari);
  }, [acik]);
  useEffect(() => {
    if (acik) document.getElementById(`${id}-${etkin}`)?.scrollIntoView({ block: 'nearest' });
  }, [acik, etkin, id]);

  const ac = () => { setEtkin(Math.max(0, secili)); setAcik(true); };
  const sec = (i: number) => {
    const s = secenekler[i];
    if (s) onSec(s.deger);
    setAcik(false);
  };
  const tus = (e: React.KeyboardEvent) => {
    const n = secenekler.length;
    if (!acik) {
      if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(e.key)) { e.preventDefault(); ac(); }
      return;
    }
    if (e.key === 'ArrowDown') { e.preventDefault(); setEtkin((i) => Math.min(n - 1, i + 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setEtkin((i) => Math.max(0, i - 1)); }
    else if (e.key === 'Home') { e.preventDefault(); setEtkin(0); }
    else if (e.key === 'End') { e.preventDefault(); setEtkin(n - 1); }
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); sec(etkin); }
    else if (e.key === 'Escape') { e.preventDefault(); setAcik(false); }
    else if (e.key === 'Tab') setAcik(false);
    else if (e.key.length === 1) {                                      // type-ahead: "r" -> Rüya
      const y = yazilan.current; const simdi = Date.now();
      y.metin = (simdi - y.zaman > 700 ? '' : y.metin) + e.key.toLocaleLowerCase('tr-TR'); y.zaman = simdi;
      const j = secenekler.findIndex((s) => s.ad.toLocaleLowerCase('tr-TR').startsWith(y.metin));
      if (j >= 0) setEtkin(j);
    }
  };

  return (
    <div ref={kok} className="amb-secici" data-acik={acik} data-boyut={kucuk ? 'kucuk' : undefined}>
      <button
        type="button" role="combobox" aria-haspopup="listbox" aria-expanded={acik} aria-controls={`${id}-liste`}
        aria-activedescendant={acik ? `${id}-${etkin}` : undefined} aria-label={etiket}
        className="amb-secici-buton" onClick={() => (acik ? setAcik(false) : ac())} onKeyDown={tus}
      >
        {ikon && <span className="amb-secici-ikon">{ikon}</span>}
        <span className="amb-secici-deger">{secenekler[secili]?.ad ?? ''}</span>
        <ChevronDown size={15} className="amb-secici-ok" />
      </button>
      {acik && (
        <ul id={`${id}-liste`} role="listbox" aria-label={etiket} className="amb-menu" data-sag={sag || undefined} data-genis={genis || undefined}>
          {secenekler.map((s, i) => (
            <li
              key={String(s.deger)} id={`${id}-${i}`} role="option" aria-selected={i === secili} data-etkin={i === etkin}
              aria-label={s.ad} aria-describedby={s.aciklama ? `${id}-${i}-a` : undefined}
              className="amb-secenek" onMouseEnter={() => setEtkin(i)} onMouseDown={(e) => e.preventDefault()} onClick={() => sec(i)}
            >
              <Check size={14} className="amb-secenek-tik" aria-hidden />
              <span className="amb-secenek-metin">
                <span className="amb-secenek-ad">{s.ad}</span>
                {s.aciklama && <span id={`${id}-${i}-a`} className="amb-secenek-aciklama">{s.aciklama}</span>}
              </span>
              {s.sayi !== undefined && <span className="amb-secenek-sayi" aria-hidden>{s.sayi}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export const AmbientAtolye: React.FC = () => {
  const [tarz, setTarz] = useState<Tarz>('piyano');
  const [dakika, setDakika] = useState(5);
  const [ton, setTon] = useState('otomatik');
  const [doga, setDoga] = useState('varsayilan');
  const [baslik, setBaslik] = useState('');
  const [isler, setIsler] = useState<Is[]>([]);
  const [parcalar, setParcalar] = useState<Parca[]>([]);
  const [hata, setHata] = useState<string | null>(null);
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [calan, setCalan] = useState<{ dosya: string; baslik: string } | null>(null);
  const [duraklatildi, setDuraklatildi] = useState(true);
  const [now, setNow] = useState(Date.now());
  const [filtre, setFiltre] = useState<string>('');                         // a style's name, '' = all
  const [paketler, setPaketler] = useState<Record<number, { ok: boolean; mesaj: string } | 'hazirlaniyor'>>({});
  const audioRef = useRef<HTMLAudioElement>(null);

  const headers = useMemo<HeadersInit>(() => ({ 'Content-Type': 'application/json' }), []);

  const yukle = useCallback(async () => {
    try {
      const [a, b] = await Promise.all([
        fetch('/api/ambient/isler', { headers, credentials: 'include' }).then((r) => r.json()),
        fetch('/api/ambient/teslimler', { headers, credentials: 'include' }).then((r) => r.json()),
      ]);
      setIsler(a.isler ?? []);
      setParcalar(b.teslimler ?? []);
    } catch {
      /* the server is restarting; the next poll catches up */
    }
  }, [headers]);

  const calisan = isler.find((j) => j.durum === 'calisiyor');
  const sonHata = !calisan ? isler.find((j) => j.durum === 'hata' && j.bitis && now - j.bitis < 6 * 3600 * 1000) : undefined;

  useEffect(() => { void yukle(); }, [yukle]);
  useEffect(() => {
    const t = setInterval(() => { void yukle(); }, calisan ? 3000 : 20000);
    return () => clearInterval(t);
  }, [yukle, calisan]);
  useEffect(() => {
    if (!calisan) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [calisan]);

  const uret = async (govde: Record<string, unknown>) => {
    setGonderiliyor(true); setHata(null);
    try {
      const r = await fetch('/api/ambient/baslat', { method: 'POST', headers, credentials: 'include', body: JSON.stringify(govde) });
      const j = await r.json();
      if (!r.ok) setHata(j.error ?? 'Başlatılamadı');
      else setBaslik('');
      await yukle();
    } catch {
      setHata('Sunucuya ulaşılamadı');
    } finally {
      setGonderiliyor(false);
    }
  };

  const gonder = (e: React.FormEvent) => {
    e.preventDefault();
    void uret({ tarz, dakika, ton, doga, baslik: baslik.trim() });
  };

  // the same style, length and bed with a new seed: another piece of the same kind
  const benzeri = (p: Parca) => {
    const t = TARZLAR.find((x) => x.ad === p.tarz)?.k ?? tarz;
    const d = p.doga && p.doga !== 'yok' ? p.doga : 'yok';
    void uret({ tarz: t, dakika: Math.max(1, Math.round((p.sure ?? 300) / 60)), ton: 'otomatik', doga: d });
  };

  // the package is only prepared (./yayin_paketleri); uploading stays a person's step
  const paketle = async (no: number) => {
    let ad = '';
    try { ad = localStorage.getItem(SANATCI_KEY) ?? ''; } catch { /* storage blocked */ }
    ad = (window.prompt('Yayının çıkacağı sanatçı adı', ad) ?? '').trim();
    if (!ad) return;
    try { localStorage.setItem(SANATCI_KEY, ad); } catch { /* storage blocked */ }
    setPaketler((p) => ({ ...p, [no]: 'hazirlaniyor' }));
    try {
      const r = await fetch('/api/ambient/paket', { method: 'POST', headers, credentials: 'include', body: JSON.stringify({ no, sanatciAdi: ad }) });
      const j = await r.json();
      setPaketler((p) => ({ ...p, [no]: { ok: r.ok, mesaj: r.ok ? j.mesaj : j.error } }));
    } catch {
      setPaketler((p) => ({ ...p, [no]: { ok: false, mesaj: 'Sunucuya ulaşılamadı' } }));
    }
  };

  const sil = async (p: Parca) => {
    if (!window.confirm(`"${p.baslik}" silinsin mi? (wav, mp3 ve tarifi çıktı klasöründen silinir)`)) return;
    const dosya = p.mp3 ?? p.wav;
    if (dosya && calan?.dosya === dosya) { audioRef.current?.pause(); setCalan(null); }
    await fetch(`/api/ambient/teslim/${p.no}`, { method: 'DELETE', headers, credentials: 'include' }).catch(() => undefined);
    await yukle();
  };

  const durdur = async (id: string) => {
    await fetch(`/api/ambient/durdur/${id}`, { method: 'POST', headers, credentials: 'include' }).catch(() => undefined);
    await yukle();
  };

  const cal = (dosya: string, ad: string) => {
    const a = audioRef.current;
    if (!a) return;
    if (calan?.dosya === dosya) {
      if (a.paused) void a.play(); else a.pause();
      return;
    }
    setCalan({ dosya, baslik: ad });
    a.src = `/ambient-teslim/${encodeURIComponent(dosya)}`;
    void a.play();
  };

  const secili = TARZLAR.find((x) => x.k === tarz)!;
  // the styles the list holds, in the menu's order, for the filter menu (a style whose pieces were all deleted drops out)
  const tarzlarListede = TARZLAR.map((x) => x.ad).filter((ad) => parcalar.some((p) => p.tarz === ad));
  const suzgec = filtre && tarzlarListede.includes(filtre) ? filtre : '';
  const gorunen = suzgec ? parcalar.filter((p) => p.tarz === suzgec) : parcalar;

  return (
    <div className="amb-sayfa h-full w-full overflow-y-auto flex flex-col bg-white dark:bg-[#09090b] text-zinc-900 dark:text-zinc-100">
      <div className="w-full max-w-3xl mx-auto px-6 py-10 flex-1">
        <header className="mb-8">
          <h1 className="text-2xl font-semibold tracking-tight">Ambient</h1>
          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
            Vokalsiz, sakin bir parça: kurallarla bestelenir, gerçek enstrüman kayıtlarıyla çalınır (piyano, yaylılar, arp, çanlar),
            FabFilter ve Valhalla ile mikslenir (yüklü değilse dahili eşdeğerleriyle). Zincirde hiçbir yapay zekâ modeli yok.
          </p>
        </header>

        <form onSubmit={gonder} className="grid grid-cols-2 sm:grid-cols-[1.4fr_0.8fr_0.9fr_1.2fr] gap-x-2 gap-y-3 items-end">
          <div className="col-span-2 sm:col-span-1">
            <span className="amb-etiket">Tarz</span>
            <Secici
              etiket="Tarz" ikon={<Sparkles size={14} />} deger={tarz} onSec={setTarz} genis
              secenekler={TARZLAR.map((x) => ({ deger: x.k, ad: x.ad, aciklama: x.not }))}
            />
          </div>
          <div>
            <span className="amb-etiket">Süre</span>
            <Secici
              etiket="Süre" ikon={<Clock size={14} />} deger={dakika} onSec={setDakika}
              secenekler={SURELER.map((m) => ({ deger: m, ad: `${m} dk` }))}
            />
          </div>
          <div>
            <span className="amb-etiket">Ton</span>
            <Secici
              etiket="Ton" ikon={<Music size={14} />} deger={ton} onSec={setTon}
              secenekler={TONLAR.map((t) => ({ deger: t, ad: t === 'otomatik' ? 'Otomatik' : t }))}
            />
          </div>
          <div className="col-span-2 sm:col-span-1">
            <span className="amb-etiket">Doğa sesi</span>
            <Secici
              etiket="Doğa sesi" ikon={<Leaf size={14} />} deger={doga} onSec={setDoga} sag
              secenekler={DOGALAR.map(([k, v]) => ({ deger: k, ad: v }))}
            />
          </div>
          <label className="col-span-2 sm:col-span-3">
            <span className="amb-etiket">Başlık (boş bırakırsan parça kendine bir ad seçer)</span>
            <input
              value={baslik} onChange={(e) => setBaslik(e.target.value)} placeholder="Quiet Harbor" maxLength={60}
              className="amb-alan"
            />
          </label>
          <button
            type="submit"
            disabled={gonderiliyor || !!calisan}
            className="h-10 px-4 col-span-2 sm:col-span-1 rounded-xl text-sm font-medium bg-zinc-900 text-white hover:bg-zinc-700 dark:bg-white dark:text-black dark:hover:bg-zinc-200 disabled:cursor-not-allowed disabled:bg-zinc-200 disabled:text-zinc-400 dark:disabled:bg-zinc-800 dark:disabled:text-zinc-500"
          >
            {gonderiliyor ? <Loader2 size={16} className="animate-spin mx-auto" /> : 'Üret'}
          </button>
        </form>
        <p className="mt-2 text-sm text-zinc-500 dark:text-zinc-400">{secili.not}</p>
        {hata && <p className="mt-2 text-sm text-red-600 dark:text-red-400">{hata}</p>}

        {calisan && (
          <section className="mt-6 rounded-lg border border-zinc-200 dark:border-zinc-800 p-4">
            <div className="flex items-start justify-between gap-4">
              <div className="min-w-0">
                <div className="text-sm font-medium truncate">
                  {TARZLAR.find((x) => x.k === calisan.tarz)?.ad ?? calisan.tarz} · {calisan.dakika} dk
                  {calisan.baslik ? ` · ${calisan.baslik}` : ''}
                </div>
                <div className="mt-0.5 text-sm text-zinc-500 dark:text-zinc-400">
                  {calisan.asama} · <span className="tabular-nums">{sure(now - calisan.baslangic)}</span>
                </div>
              </div>
              <button
                onClick={() => durdur(calisan.id)}
                className="inline-flex items-center gap-1.5 h-7 px-2.5 rounded-md text-xs border border-zinc-200 text-zinc-600 hover:border-red-400 hover:text-red-600 dark:border-white/10 dark:text-zinc-400"
              >
                <Square size={11} /> Durdur
              </button>
            </div>
            <ol className="mt-4 grid grid-cols-5 gap-2">
              {ADIMLAR.map((ad, i) => {
                const n = i + 1;
                const durum = calisan.adim > n ? 'bitti' : calisan.adim === n ? 'simdi' : 'sirada';
                return (
                  <li key={ad} className="flex flex-col gap-1.5">
                    <div className={`h-1 rounded-full ${
                      durum === 'bitti' ? 'bg-zinc-900 dark:bg-white' : durum === 'simdi' ? 'bg-zinc-400 dark:bg-zinc-500 animate-pulse' : 'bg-zinc-200 dark:bg-white/10'
                    }`} />
                    <span className={`text-xs ${durum === 'sirada' ? 'text-zinc-400 dark:text-zinc-600' : 'text-zinc-700 dark:text-zinc-300'}`}>{ad}</span>
                  </li>
                );
              })}
            </ol>
            <p className="mt-3 text-xs text-zinc-400 dark:text-zinc-500">
              Yaklaşık parçanın kendi süresi kadar sürer (5 dakikalık parça ≈ 5 dakika). Bu sayfayı kapatabilirsin; iş arkada devam eder.
            </p>
          </section>
        )}

        {sonHata && (
          <section className="mt-6 rounded-lg border border-red-200 dark:border-red-500/20 p-4">
            <div className="text-sm font-medium">{TARZLAR.find((x) => x.k === sonHata.tarz)?.ad ?? sonHata.tarz} tamamlanamadı</div>
            {sonHata.hata && (
              <pre className="mt-2 text-xs text-zinc-500 dark:text-zinc-400 whitespace-pre-wrap break-words max-h-40 overflow-y-auto">{sonHata.hata}</pre>
            )}
          </section>
        )}

        <section className="mt-10">
          <div className="flex items-center justify-between gap-3 mb-3">
            <h2 className="text-sm font-medium">
              Parçalar <span className="ml-1 text-xs font-normal text-zinc-400 tabular-nums">{gorunen.length}</span>
            </h2>
            {tarzlarListede.length > 1 && (
              <div className="w-56 max-w-[60%]">
                <Secici
                  etiket="Parçaları tarza göre süz" ikon={<ListFilter size={14} />} deger={suzgec} onSec={setFiltre} kucuk sag
                  secenekler={[
                    { deger: '', ad: 'Tümü', sayi: parcalar.length },
                    ...tarzlarListede.map((ad) => ({ deger: ad, ad, sayi: parcalar.filter((p) => p.tarz === ad).length })),
                  ]}
                />
              </div>
            )}
          </div>
          {gorunen.length === 0 ? (
            <p className="text-sm text-zinc-500 dark:text-zinc-400 py-6">Henüz bir parça yok.</p>
          ) : (
            <ul className="divide-y divide-zinc-100 dark:divide-white/5 border-y border-zinc-100 dark:border-white/5">
              {gorunen.map((p) => {
                const dosya = p.mp3 ?? p.wav!;
                const aktif = calan?.dosya === dosya && !duraklatildi;
                const pk = paketler[p.no];
                const bilgi = [p.tarz, p.ton, p.bpm ? `${Math.round(p.bpm)} BPM` : '', p.sure ? sure(p.sure * 1000) : '', tarih(p.tarih),
                  p.yedek && p.yedek.length ? 'dahili efektlerle' : '']
                  .filter(Boolean).join(' · ');
                return (
                  <li key={p.no} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5">
                    <span className="w-8 text-xs text-zinc-400 tabular-nums text-right">{p.no}</span>
                    <div className="min-w-0 flex-1">
                      <div className="text-sm truncate flex items-center gap-2">
                        <span className="truncate">{p.baslik}</span>
                        {p.aiIzi === 'temiz' && (
                          <span
                            className="inline-flex items-center gap-1 shrink-0 text-[11px] text-zinc-500 dark:text-zinc-400"
                            title={`AI dedektörlerinin aradığı decoder izi yok (z ${p.aiZ?.toFixed(2)})`}
                          >
                            <ShieldCheck size={12} /> AI izi yok
                          </span>
                        )}
                        {p.aiIzi === 'suphe' && <span className="shrink-0 text-[11px] text-red-600 dark:text-red-400">AI izi şüphesi</span>}
                      </div>
                      <div
                        className="text-xs text-zinc-400 dark:text-zinc-500 truncate"
                        title={[p.tohum ? `Tohum ${p.tohum}` : '', p.yedek && p.yedek.length ? `Dahili eşdeğeri kullanılan: ${p.yedek.join(', ')}` : '']
                          .filter(Boolean).join('\n') || undefined}
                      >{bilgi}</div>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        onClick={() => cal(dosya, p.baslik)}
                        className={`inline-flex items-center justify-center gap-1.5 h-7 w-[72px] rounded-md text-xs border transition-colors ${
                          aktif
                            ? 'border-zinc-900 bg-zinc-900 text-white dark:border-white dark:bg-white dark:text-black'
                            : 'border-zinc-300 text-zinc-700 hover:border-zinc-500 dark:border-zinc-700 dark:text-zinc-300 dark:hover:border-zinc-500'
                        }`}
                      >
                        {aktif ? <Pause size={12} /> : <Play size={12} />}
                        Dinle
                      </button>
                      {p.wav && (
                        <a
                          href={`/ambient-teslim/${encodeURIComponent(p.wav)}`} download
                          className="inline-flex items-center justify-center gap-1 h-7 px-2 rounded-md text-xs text-zinc-500 hover:text-zinc-900 hover:bg-zinc-100 dark:hover:text-white dark:hover:bg-white/5"
                          title="WAV indir (44.1 kHz / 24 bit, yayın için)"
                        >
                          <Download size={13} /> WAV
                        </a>
                      )}
                      {p.mp3 && (
                        <a
                          href={`/ambient-teslim/${encodeURIComponent(p.mp3)}`} download
                          className="inline-flex items-center justify-center gap-1 h-7 px-2 rounded-md text-xs text-zinc-500 hover:text-zinc-900 hover:bg-zinc-100 dark:hover:text-white dark:hover:bg-white/5"
                          title="MP3 indir (320 kbps)"
                        >
                          <Download size={13} /> MP3
                        </a>
                      )}
                      {p.aiIzi === 'temiz' && (
                        <button
                          onClick={() => paketle(p.no)}
                          disabled={pk === 'hazirlaniyor'}
                          className="inline-flex items-center justify-center gap-1.5 h-7 px-2.5 rounded-md text-xs border border-zinc-300 text-zinc-700 hover:border-zinc-500 dark:border-zinc-700 dark:text-zinc-300 dark:hover:border-zinc-500 disabled:opacity-60"
                          title="RouteNote yayın paketi hazırla (wav, kapak, form). Hiçbir yere göndermez."
                        >
                          {pk === 'hazirlaniyor' ? <Loader2 size={12} className="animate-spin" /> : <Package size={12} />}
                          Paket
                        </button>
                      )}
                      <button
                        onClick={() => benzeri(p)}
                        disabled={!!calisan || gonderiliyor}
                        className="inline-flex items-center justify-center w-7 h-7 rounded-md text-zinc-500 hover:text-zinc-900 hover:bg-zinc-100 dark:hover:text-white dark:hover:bg-white/5 disabled:opacity-40 disabled:cursor-not-allowed"
                        title="Benzerini üret: aynı tarz, süre ve doğa sesiyle yeni bir parça"
                      >
                        <RefreshCw size={13} />
                      </button>
                      <button
                        onClick={() => sil(p)}
                        className="inline-flex items-center justify-center w-7 h-7 rounded-md text-zinc-400 hover:text-red-600 hover:bg-zinc-100 dark:hover:bg-white/5"
                        title="Sil"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                    {pk && pk !== 'hazirlaniyor' && (
                      <p className={`basis-full pl-11 text-xs whitespace-pre-wrap ${pk.ok ? 'text-zinc-500 dark:text-zinc-400' : 'text-red-600 dark:text-red-400'}`}>
                        {pk.mesaj}
                      </p>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>

      <div className={`sticky bottom-0 border-t border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-950 px-6 py-3 ${calan ? '' : 'hidden'}`}>
        <div className="max-w-3xl mx-auto flex items-center gap-4">
          <div className="min-w-0 flex-1 text-sm truncate">{calan?.baslik}</div>
          <audio
            ref={audioRef} controls className="h-8 w-full max-w-md"
            onPlay={() => setDuraklatildi(false)} onPause={() => setDuraklatildi(true)} onEnded={() => setDuraklatildi(true)}
          />
          <button
            onClick={() => { audioRef.current?.pause(); setCalan(null); }}
            className="w-7 h-7 inline-flex items-center justify-center rounded-md text-zinc-500 hover:text-zinc-900 dark:hover:text-white"
            title="Kapat"
          >
            <X size={14} />
          </button>
        </div>
      </div>
    </div>
  );
};

export default AmbientAtolye;
