import React, { useMemo } from 'react';
import { ShieldCheck, TriangleAlert, Square } from 'lucide-react';
import type { Is, Parca } from './api';
import { sureYaz } from './api';
import { ADIMLAR, tarzBul } from './veri';

// Small pieces every tab uses: the glass card, an empty state, the quality badges, the job's five steps, the live
// waveform while a piece is made, and the waveform preview of a finished one.

export function Kart({ baslik, ikon, sag, children, className = '', govdeSinif = 'p-5', id, etiket }: {
  baslik?: React.ReactNode; ikon?: React.ReactNode; sag?: React.ReactNode; children: React.ReactNode; className?: string;
  govdeSinif?: string; id?: string; etiket?: string;
}) {
  const bid = id ? `${id}-baslik` : undefined;
  return (
    <section className={`cam ${className}`} aria-labelledby={baslik ? bid : undefined} aria-label={!baslik ? etiket : undefined}>
      {(baslik || sag) && (
        <header className="flex items-center justify-between gap-3 px-5 pt-4">
          {baslik && (
            <h2 id={bid} className="flex items-center gap-2 text-sm font-semibold tracking-tight">
              {ikon && <span className="vurgu" aria-hidden>{ikon}</span>}
              {baslik}
            </h2>
          )}
          {sag && <div className="flex items-center gap-2 min-w-0">{sag}</div>}
        </header>
      )}
      <div className={govdeSinif}>{children}</div>
    </section>
  );
}

export function BosDurum({ ikon, baslik, aciklama, eylem }: {
  ikon: React.ReactNode; baslik: string; aciklama?: React.ReactNode; eylem?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center text-center gap-2 py-8 px-4">
      <div className="w-11 h-11 rounded-2xl grid place-items-center cam-ic vurgu" aria-hidden>{ikon}</div>
      <p className="text-sm font-medium">{baslik}</p>
      {aciklama && <p className="text-xs soluk max-w-sm leading-relaxed">{aciklama}</p>}
      {eylem && <div className="mt-2">{eylem}</div>}
    </div>
  );
}

export function KaliteRozetleri({ p }: { p: Parca }) {
  return (
    <>
      {p.aiIzi === 'temiz' && (
        <span className="rozet rozet-iyi" title={`AI dedektörlerinin aradığı decoder izi yok (z ${p.aiZ?.toFixed(2) ?? '-'})`}>
          <ShieldCheck size={11} aria-hidden /> AI izi yok
        </span>
      )}
      {p.aiIzi === 'suphe' && (
        <span className="rozet rozet-hata"><TriangleAlert size={11} aria-hidden /> AI izi şüphesi</span>
      )}
      {p.kalite !== undefined && p.kalite !== null && (
        <span className="rozet" title="Audiobox Aesthetics, 1-10: PQ yapım kalitesi, CE keyif. Bir modelin tahmini; kulakla dinlemenin yerini tutmaz.">
          PQ {p.kalite.toFixed(1)} · CE {p.keyif?.toFixed(1) ?? '-'}
        </span>
      )}
    </>
  );
}

export function IsAdimlari({ adim, kucuk = false }: { adim: number; kucuk?: boolean }) {
  return (
    <ol className={`grid grid-cols-5 ${kucuk ? 'gap-1.5' : 'gap-2'}`} aria-label="Üretim adımları">
      {ADIMLAR.map((ad, i) => {
        const n = i + 1;
        const durum = adim > n ? 'bitti' : adim === n ? 'simdi' : 'sirada';
        return (
          <li key={ad} className="flex flex-col gap-1.5" aria-current={durum === 'simdi' ? 'step' : undefined}>
            <div className={`h-1 rounded-full ${durum === 'bitti' ? 'bg-[var(--vurgu)]' : durum === 'simdi' ? 'bg-[var(--vurgu)] nabiz' : 'bg-white/10'}`} />
            {!kucuk && <span className={`text-[11px] ${durum === 'sirada' ? 'cok-soluk' : 'text-[var(--yazi)]'}`}>{ad}</span>}
            <span className="gorunmez">{`${ad}: ${durum === 'bitti' ? 'bitti' : durum === 'simdi' ? 'şimdi' : 'sırada'}`}</span>
          </li>
        );
      })}
    </ol>
  );
}

// a row of bars rising and falling at different phases: "something is being played right now" (still when the system
// asks for reduced motion)
export function CanliDalga({ adet = 48, yukseklik = 44 }: { adet?: number; yukseklik?: number }) {
  const cubuklar = useMemo(() => Array.from({ length: adet }, (_, i) => {
    const h = 0.35 + 0.65 * Math.abs(Math.sin(i * 0.37) * Math.cos(i * 0.11));
    return { h, gecikme: ((i * 0.083) % 1.4).toFixed(2) };
  }), [adet]);
  return (
    <div className="canli-dalga flex items-center gap-[3px]" style={{ height: yukseklik }} aria-hidden>
      {cubuklar.map((c, i) => (
        <span key={i} style={{ height: `${Math.round(c.h * 100)}%`, animationDelay: `-${c.gecikme}s` }} />
      ))}
    </div>
  );
}

export function CalisanIs({ is, simdi, durdur, ozet = false }: { is: Is; simdi: number; durdur: (id: string) => void; ozet?: boolean }) {
  const t = tarzBul(is.tarz);
  const Ikon = t?.ikon;
  return (
    <div className="flex flex-col gap-4" aria-live="polite">
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-3 min-w-0">
          {Ikon && <div className="w-10 h-10 shrink-0 rounded-xl grid place-items-center cam-ic vurgu" aria-hidden><Ikon size={18} /></div>}
          <div className="min-w-0">
            <div className="text-sm font-medium truncate">
              {t?.ad ?? is.tarz} · {is.dakika} dk{is.baslik ? ` · ${is.baslik}` : ''}
            </div>
            <div className="text-xs soluk mt-0.5">
              {is.asama} · <span className="tabular-nums">{sureYaz((simdi - is.baslangic) / 1000)}</span>
            </div>
          </div>
        </div>
        <button className="dugme dugme-kucuk dugme-tehlike" onClick={() => durdur(is.id)}>
          <Square size={11} aria-hidden /> Durdur
        </button>
      </div>
      {!ozet && <CanliDalga />}
      <IsAdimlari adim={is.adim} kucuk={ozet} />
      {!ozet && (
        <p className="text-xs cok-soluk">
          Yaklaşık parçanın kendi süresi kadar sürer (gürültü parçaları çok daha hızlı). Sayfayı kapatabilirsin; iş arkada devam eder.
        </p>
      )}
    </div>
  );
}

// a finished piece's waveform: peaks as bars, the played part in the accent, a click or the arrow keys seek
export function DalgaOnizleme({ tepeler, ilerleme, sure, onAra, etiket }: {
  tepeler: number[] | null; ilerleme: number; sure: number; onAra?: (oran: number) => void; etiket: string;
}) {
  const n = tepeler?.length ?? 0;
  const tus = (e: React.KeyboardEvent) => {
    if (!onAra || !sure) return;
    const adim = e.shiftKey ? 30 : 5;
    if (e.key === 'ArrowRight') { e.preventDefault(); onAra(Math.min(1, ilerleme + adim / sure)); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); onAra(Math.max(0, ilerleme - adim / sure)); }
    else if (e.key === 'Home') { e.preventDefault(); onAra(0); }
    else if (e.key === 'End') { e.preventDefault(); onAra(0.999); }
  };
  return (
    <div
      role="slider" tabIndex={0} aria-label={etiket} aria-valuemin={0} aria-valuemax={Math.round(sure)}
      aria-valuenow={Math.round(ilerleme * sure)} aria-valuetext={`${sureYaz(ilerleme * sure)} / ${sureYaz(sure)}`}
      className="relative h-10 w-full cursor-pointer select-none rounded-md"
      onKeyDown={tus}
      onClick={(e) => {
        if (!onAra) return;
        const r = (e.currentTarget as HTMLDivElement).getBoundingClientRect();
        onAra(Math.min(0.999, Math.max(0, (e.clientX - r.left) / r.width)));
      }}
    >
      {n === 0 ? (
        <div className="absolute inset-x-0 top-1/2 h-px bg-white/10" />
      ) : (
        <svg viewBox={`0 0 ${n} 100`} preserveAspectRatio="none" className="absolute inset-0 w-full h-full" aria-hidden>
          {tepeler!.map((v, i) => {
            const h = Math.max(4, v * 92);
            return (
              <rect key={i} x={i + 0.15} width={0.7} y={(100 - h) / 2} height={h} rx={0.3}
                fill={i / n <= ilerleme ? 'var(--vurgu)' : 'rgba(255,255,255,0.18)'} />
            );
          })}
        </svg>
      )}
    </div>
  );
}
