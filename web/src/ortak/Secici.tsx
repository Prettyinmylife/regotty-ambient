import React, { useEffect, useId, useRef, useState } from 'react';
import { ChevronDown, Check } from 'lucide-react';
import './Secici.css';

export interface Secenek<T> { deger: T; ad: string; aciklama?: string; sayi?: number }

// The page's dropdown (Secici.css): a button that opens a list -- the select-only combobox of the WAI-ARIA
// practices: arrows / Home / End move, Enter / Space pick, Escape closes, typing jumps to a name, a click outside closes
export function Secici<T extends string | number>({ etiket, ikon, deger, secenekler, onSec, kucuk = false, sag = false, genis = false }: {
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
