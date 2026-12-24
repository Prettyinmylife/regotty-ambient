import React, { useEffect, useRef, useState } from 'react';
import {
  LayoutDashboard, WandSparkles, Library, ListMusic, Rocket, Settings, Play, Pause, X, Moon, CircleCheck, TriangleAlert, Info,
  CalendarClock, Disc3,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { VeriSaglayici, useVeri, SEKMELER } from './baglam';
import type { SekmeK } from './baglam';
import { api, sureYaz } from './ortak/api';
import { GOMULU, rebornaSoyle, rebornDinle } from './gomulu';
import { DalgaOnizleme, IsAdimlari } from './ortak/bilesenler';
import { Panel } from './sekmeler/Panel';
import { Atolye } from './sekmeler/Atolye';
import { Kutuphane } from './sekmeler/Kutuphane';
import { Studio } from './sekmeler/Studio';
import { YayinSekmesi } from './sekmeler/Yayin';
import { Otomatik } from './sekmeler/Otomatik';
import { DistroKid } from './sekmeler/DistroKid';
import { Ayarlar } from './sekmeler/Ayarlar';

// Ambient Atölye: the shell around the eight tabs (hash routes #/panel ... #/ayarlar), the player at the bottom and the
// messages. Composed by rules, played on real instrument recordings, no AI model anywhere; Playlist Studio builds
// playlists in your own Spotify account only.

const BOLUMLER: Record<SekmeK, { ad: string; ikon: LucideIcon; alt: string }> = {
  panel: { ad: 'Panel', ikon: LayoutDashboard, alt: 'Ne üretildi, ne yayında, sıradaki adım' },
  atolye: { ad: 'Atölye', ikon: WandSparkles, alt: 'Yeni bir parça: tarz, süre, ton ve doğa / gürültü katmanı' },
  kutuphane: { ad: 'Kütüphane', ikon: Library, alt: 'Üretilen parçalar: dinle, indir, paketle' },
  studio: { ad: 'Playlist Studio', ikon: ListMusic, alt: 'Kendi Spotify hesabında, tanınmış parçaların arasına kendi parçaların' },
  yayin: { ad: 'Yayın', ikon: Rocket, alt: 'Her parçanın yolu: üretildi → paketlendi → yüklendi → yayında' },
  otomatik: { ad: 'Otomatik yayın', ikon: CalendarClock, alt: "Uyku, ambient ve beyaz gürültü: her profil kendi sanatçısıyla, sırası gelince 10 parçalık albüm RouteNote'a" },
  distrokid: { ad: 'DistroKid', ikon: Disc3, alt: "10-15 parçalık ambient albümler: yapılır, paketlenir, DistroKid'e gönderilir" },
  ayarlar: { ad: 'Ayarlar', ikon: Settings, alt: 'Spotify bağlantısı, klasörler ve eklentiler' },
};

function Gezinti({ yatay = false }: { yatay?: boolean }) {
  const { sekme } = useVeri();
  const kok = useRef<HTMLElement>(null);
  // dar ekranda etkin sekme görünür kalsın
  useEffect(() => {
    if (!yatay) return;
    kok.current?.querySelector('[aria-current="page"]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [sekme, yatay]);
  return (
    <nav ref={kok} aria-label="Bölümler" className={yatay ? 'flex gap-1 overflow-x-auto px-3 pb-2' : 'flex flex-col gap-1'}>
      {SEKMELER.map((k, i) => {
        const b = BOLUMLER[k];
        const Ikon = b.ikon;
        return (
          <a
            key={k} href={`#/${k}`} aria-current={sekme === k ? 'page' : undefined}
            className={`gezinti-oge ${yatay ? 'shrink-0 h-9 text-[13px]' : ''}`} title={`${b.ad} (Alt+${i + 1})`}
          >
            <Ikon size={yatay ? 15 : 17} aria-hidden />
            <span>{b.ad}</span>
          </a>
        );
      })}
    </nav>
  );
}

function YanDurum() {
  const { calisan, spotify, git } = useVeri();
  return (
    <div className="mt-auto flex flex-col gap-3">
      {calisan && (
        <button className="cam-ic p-3 text-left hover:border-[var(--kenar-guclu)] transition-colors" onClick={() => git('atolye')}>
          <div className="text-[11px] font-medium vurgu mb-0.5">Üretiliyor</div>
          <div className="text-xs truncate mb-2">{calisan.asama}</div>
          <IsAdimlari adim={calisan.adim} kucuk />
        </button>
      )}
      <button className="flex items-center gap-2 text-xs soluk hover:text-[var(--yazi)] px-1" onClick={() => git('ayarlar')}>
        <span className={`w-2 h-2 rounded-full ${spotify?.bagli ? 'bg-emerald-300' : 'bg-white/20'}`} aria-hidden />
        {spotify?.bagli ? `Spotify: ${spotify.kullanici?.ad ?? 'bağlı'}` : 'Spotify bağlı değil'}
      </button>
    </div>
  );
}

function Oynatici() {
  const { calan, durdurCal } = useVeri();
  const ses = useRef<HTMLAudioElement>(null);
  const [caliyor, setCaliyor] = useState(false);
  const [zaman, setZaman] = useState(0);
  const [sure, setSure] = useState(0);
  const [tepeler, setTepeler] = useState<number[] | null>(null);
  const yuklu = useRef<string | null>(null);

  useEffect(() => {
    const a = ses.current;
    if (!a) return;
    if (!calan) { a.pause(); yuklu.current = null; return; }
    if (yuklu.current === calan.dosya) {                                // the same piece again: play / pause
      if (a.paused) void a.play(); else a.pause();
      return;
    }
    yuklu.current = calan.dosya;
    a.src = `/ambient-teslim/${encodeURIComponent(calan.dosya)}`;
    setZaman(0); setSure(calan.sure ?? 0); setTepeler(null);
    void a.play().catch(() => setCaliyor(false));
    let iptal = false;
    void api<{ tepeler: number[] }>(`/api/ambient/dalga/${encodeURIComponent(calan.dosya)}`).then((r) => {
      if (!iptal && r.ok) setTepeler(r.veri.tepeler);
    });
    return () => { iptal = true; };
  }, [calan]);

  useEffect(() => rebornDinle(() => ses.current?.pause()), []);

  const oran = sure ? zaman / sure : 0;
  return (
    <>
    {calan && (
    <div className="sticky bottom-0 z-30 border-t border-white/10 bg-[rgba(9,10,17,0.86)] backdrop-blur-xl" role="region" aria-label="Oynatıcı">
      <div className="max-w-6xl mx-auto px-4 md:px-8 py-3 flex items-center gap-4">
        <button
          className="dugme dugme-ana dugme-ikon rounded-full shrink-0" aria-label={caliyor ? 'Duraklat' : 'Çal'}
          onClick={() => { const a = ses.current; if (a) { if (a.paused) void a.play(); else a.pause(); } }}
        >
          {caliyor ? <Pause size={15} /> : <Play size={15} />}
        </button>
        <div className="min-w-0 w-40 sm:w-56 shrink-0">
          <div className="text-sm truncate">{calan?.baslik}</div>
          <div className="text-xs soluk tabular-nums">{sureYaz(zaman)} / {sureYaz(sure)}</div>
        </div>
        <div className="flex-1 min-w-0">
          <DalgaOnizleme
            tepeler={tepeler} ilerleme={oran} sure={sure} etiket={`${calan.baslik}: konum`}
            onAra={(o) => { const a = ses.current; if (a && sure) a.currentTime = o * sure; }}
          />
        </div>
        <button className="dugme dugme-hayalet dugme-ikon shrink-0" aria-label="Oynatıcıyı kapat" onClick={durdurCal}>
          <X size={15} />
        </button>
      </div>
    </div>
    )}
      <audio
        ref={ses} className="hidden"
        onPlay={() => { setCaliyor(true); rebornaSoyle({ tur: 'caliyor' }); }} onPause={() => setCaliyor(false)} onEnded={() => setCaliyor(false)}
        onTimeUpdate={(e) => setZaman(e.currentTarget.currentTime)}
        onLoadedMetadata={(e) => { if (Number.isFinite(e.currentTarget.duration)) setSure(e.currentTarget.duration); }}
      />
    </>
  );
}

function Bildirimler() {
  const { bildirimler, kapat } = useVeri();
  return (
    <div className="fixed z-50 right-4 bottom-24 flex flex-col gap-2 w-[min(24rem,calc(100vw-2rem))]" aria-live="polite" role="status">
      {bildirimler.map((b) => {
        const Ikon = b.tur === 'iyi' ? CircleCheck : b.tur === 'hata' ? TriangleAlert : Info;
        return (
          <div key={b.id} className={`cam belir flex items-start gap-3 p-3 pr-2 text-sm ${b.tur === 'hata' ? 'border-[rgba(252,165,165,0.3)]' : ''}`}>
            <Ikon size={16} className={`mt-0.5 shrink-0 ${b.tur === 'iyi' ? 'text-[var(--iyi)]' : b.tur === 'hata' ? 'text-[var(--hata)]' : 'vurgu'}`} aria-hidden />
            <p className="flex-1 leading-snug">{b.mesaj}</p>
            <button className="dugme dugme-hayalet dugme-kucuk dugme-ikon" aria-label="Kapat" onClick={() => kapat(b.id)}><X size={13} /></button>
          </div>
        );
      })}
    </div>
  );
}

function Kabuk() {
  const { sekme, git } = useVeri();
  const baslik = useRef<HTMLHeadingElement>(null);
  const ilk = useRef(true);
  const b = BOLUMLER[sekme];

  useEffect(() => {                                                       // a new tab: its title read out, focus there
    document.title = `${b.ad} · Ambient Atölye`;
    rebornaSoyle({ tur: 'sekme', sekme });
    if (ilk.current) { ilk.current = false; return; }
    baslik.current?.focus({ preventScroll: true });
    window.scrollTo({ top: 0 });
  }, [sekme, b.ad]);
  useEffect(() => {
    const tus = (e: KeyboardEvent) => {
      if (!e.altKey || e.ctrlKey || e.metaKey) return;
      const i = Number(e.key) - 1;
      if (i >= 0 && i < SEKMELER.length) { e.preventDefault(); git(SEKMELER[i]); }
    };
    window.addEventListener('keydown', tus);
    return () => window.removeEventListener('keydown', tus);
  }, [git]);

  return (
    <div className="amb-sayfa min-h-full flex text-[var(--yazi)]">
      <a href="#icerik" className="gorunmez focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 dugme" onClick={(e) => { e.preventDefault(); baslik.current?.focus(); }}>
        İçeriğe geç
      </a>
      {!GOMULU && <aside className="hidden md:flex w-60 shrink-0 flex-col gap-6 sticky top-0 h-screen p-4 border-r border-white/5">
        <div className="flex items-center gap-2.5 px-2 pt-1">
          <div className="w-8 h-8 rounded-xl grid place-items-center isik-dugum border" aria-hidden><Moon size={16} className="vurgu" /></div>
          <div>
            <div className="text-sm font-semibold tracking-tight">Ambient Atölye</div>
            <div className="text-[11px] cok-soluk">kurallarla, modelsiz</div>
          </div>
        </div>
        <Gezinti />
        <YanDurum />
      </aside>}
      <div className="flex-1 min-w-0 flex flex-col">
        {!GOMULU && <header className="md:hidden sticky top-0 z-30 bg-[rgba(7,8,13,0.85)] backdrop-blur-xl border-b border-white/5">
          <div className="flex items-center gap-2 px-4 pt-3 pb-2">
            <Moon size={16} className="vurgu" aria-hidden />
            <span className="text-sm font-semibold">Ambient Atölye</span>
          </div>
          <Gezinti yatay />
        </header>}
        <main id="icerik" className="flex-1 w-full max-w-6xl mx-auto px-4 md:px-8 py-6 md:py-9">
          <div className="mb-6 md:mb-8">
            <h1 ref={baslik} tabIndex={-1} className="text-2xl md:text-[28px] font-semibold tracking-tight outline-none">{b.ad}</h1>
            <p className="mt-1 text-sm soluk">{b.alt}</p>
          </div>
          {sekme === 'panel' && <Panel />}
          {sekme === 'atolye' && <Atolye />}
          {sekme === 'kutuphane' && <Kutuphane />}
          {sekme === 'studio' && <Studio />}
          {sekme === 'yayin' && <YayinSekmesi />}
          {sekme === 'otomatik' && <Otomatik />}
          {sekme === 'distrokid' && <DistroKid />}
          {sekme === 'ayarlar' && <Ayarlar />}
        </main>
        <Oynatici />
      </div>
      <Bildirimler />
    </div>
  );
}

export default function App() {
  return (
    <VeriSaglayici>
      <Kabuk />
    </VeriSaglayici>
  );
}
