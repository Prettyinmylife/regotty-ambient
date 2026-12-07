import React, { useRef, useState } from 'react';
import { Clock, Music, Leaf, Loader2, TriangleAlert, WandSparkles, Activity, Hash, Info } from 'lucide-react';
import { useVeri } from '../baglam';
import { Secici } from '../ortak/Secici';
import { BosDurum, CalisanIs, Kart } from '../ortak/bilesenler';
import { DOGALAR, GURULTU_MIN_DK, SURELER, TARZLAR, TONLAR, tarzBul } from '../ortak/veri';
import type { Tarz, TarzBilgi } from '../ortak/veri';

// Atölye: a new piece. The style as a grid of cards (a radio group: arrows move, Space / Enter pick), then length, key,
// the nature / noise bed, an optional title and seed. A noise piece is at least two minutes.

const GRUPLAR: { k: TarzBilgi['grup']; ad: string }[] = [
  { k: 'uyku', ad: 'Uyku' }, { k: 'gurultu', ad: 'Gürültü' }, { k: 'muzik', ad: 'Müzik' },
];

function TarzIzgarasi({ deger, onSec }: { deger: Tarz; onSec: (t: Tarz) => void }) {
  const refler = useRef<Record<string, HTMLButtonElement | null>>({});
  const sirali = GRUPLAR.flatMap((g) => TARZLAR.filter((t) => t.grup === g.k));
  const tus = (e: React.KeyboardEvent, i: number) => {
    let j = -1;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') j = (i + 1) % sirali.length;
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') j = (i - 1 + sirali.length) % sirali.length;
    else if (e.key === 'Home') j = 0;
    else if (e.key === 'End') j = sirali.length - 1;
    if (j >= 0) {
      e.preventDefault();
      onSec(sirali[j].k);
      refler.current[sirali[j].k]?.focus();
    }
  };
  return (
    <div role="radiogroup" aria-label="Tarz" className="flex flex-col gap-5">
      {GRUPLAR.map((g) => (
        <div key={g.k}>
          <div className="amb-etiket">{g.ad}</div>
          <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-2">
            {TARZLAR.filter((t) => t.grup === g.k).map((t) => {
              const i = sirali.findIndex((x) => x.k === t.k);
              const secili = t.k === deger;
              const Ikon = t.ikon;
              return (
                <button
                  key={t.k} ref={(el) => { refler.current[t.k] = el; }} type="button" role="radio" aria-checked={secili}
                  tabIndex={secili ? 0 : -1} onClick={() => onSec(t.k)} onKeyDown={(e) => tus(e, i)}
                  className={`group text-left p-3 rounded-2xl border transition-colors min-h-[84px] flex flex-col gap-2 ${
                    secili ? 'isik-dugum border' : 'border-[var(--kenar)] bg-white/[0.025] hover:border-[var(--kenar-guclu)] hover:bg-white/[0.045]'}`}
                >
                  <span className="flex items-center justify-between gap-2">
                    <Ikon size={17} className={secili ? 'vurgu' : 'soluk group-hover:text-[var(--yazi)]'} aria-hidden />
                    {t.yeni && <span className="rozet rozet-vurgu !h-[18px] !text-[10px]">yeni</span>}
                  </span>
                  <span className="text-[13px] font-medium leading-tight">{t.ad}</span>
                  <span className="text-[11.5px] soluk leading-snug">{t.kisa}</span>
                </button>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}

export function Atolye() {
  const { calisan, isler, simdi, uret, durdur } = useVeri();
  const [tarz, setTarz] = useState<Tarz>('uyku_ninni');
  const [dakika, setDakika] = useState(5);
  const [ton, setTon] = useState('otomatik');
  const [doga, setDoga] = useState('varsayilan');
  const [baslik, setBaslik] = useState('');
  const [tohum, setTohum] = useState('');
  const [hata, setHata] = useState<string | null>(null);
  const [gonderiliyor, setGonderiliyor] = useState(false);

  const secili = tarzBul(tarz)!;
  const gurultu = tarz === 'gurultu';
  const dogalar = DOGALAR.filter((d) => (gurultu ? d.gurultu : true));
  const kisa = gurultu && dakika < GURULTU_MIN_DK;
  const tohumHatali = tohum !== '' && !/^[1-9]\d{0,9}$/.test(tohum);
  const sonHata = !calisan ? isler.find((j) => j.durum === 'hata' && j.bitis && simdi - j.bitis < 6 * 3600 * 1000) : undefined;

  const tarzSec = (t: Tarz) => {
    setTarz(t);
    if (t === 'gurultu' && !DOGALAR.find((d) => d.k === doga)?.gurultu) setDoga('pembe');
  };
  const gonder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (kisa || tohumHatali) return;
    setGonderiliyor(true); setHata(null);
    const h = await uret({ tarz, dakika, ton: gurultu ? 'otomatik' : ton, doga, baslik: baslik.trim(), tohum: tohum || undefined });
    setGonderiliyor(false);
    if (h) setHata(h); else { setBaslik(''); setTohum(''); }
  };

  return (
    <div className="grid xl:grid-cols-[1fr_380px] gap-5 items-start">
      <Kart baslik="Tarz" ikon={<WandSparkles size={15} />} id="tarz">
        <TarzIzgarasi deger={tarz} onSec={tarzSec} />
      </Kart>

      <div className="flex flex-col gap-5 xl:sticky xl:top-6">
        <Kart baslik={secili.ad} ikon={<secili.ikon size={15} />} id="form">
          <p className="text-xs soluk leading-relaxed -mt-1 mb-4">{secili.not}</p>
          <form onSubmit={gonder} className="grid grid-cols-2 gap-x-2 gap-y-3" noValidate>
            <div>
              <span className="amb-etiket">Süre</span>
              <Secici etiket="Süre" ikon={<Clock size={14} />} deger={dakika} onSec={setDakika}
                secenekler={SURELER.map((m) => ({ deger: m, ad: `${m} dk` }))} />
            </div>
            <div>
              <span className="amb-etiket">Ton</span>
              {gurultu ? (
                <div className="amb-alan flex items-center soluk text-[13px]" aria-label="Ton: gürültüde yok">Yok (müziksiz)</div>
              ) : (
                <Secici etiket="Ton" ikon={<Music size={14} />} deger={ton} onSec={setTon} sag
                  secenekler={TONLAR.map((t) => ({ deger: t, ad: t === 'otomatik' ? 'Otomatik' : t }))} />
              )}
            </div>
            <div className="col-span-2">
              <span className="amb-etiket">{gurultu ? 'Gürültü türü' : 'Doğa / gürültü katmanı'}</span>
              <Secici etiket={gurultu ? 'Gürültü türü' : 'Doğa / gürültü katmanı'} ikon={<Leaf size={14} />} deger={doga} onSec={setDoga}
                secenekler={dogalar.map((d) => ({ deger: d.k, ad: d.ad }))} />
            </div>
            <label className="col-span-2">
              <span className="amb-etiket">Başlık (boşsa parça kendine dürüst bir ad seçer)</span>
              <input value={baslik} onChange={(e) => setBaslik(e.target.value)} placeholder={gurultu ? 'Soft Brown Noise for Sleep' : 'Quiet Harbor'}
                maxLength={60} className="amb-alan" />
            </label>
            <label className="col-span-2">
              <span className="amb-etiket flex items-center gap-1"><Hash size={11} aria-hidden /> Tohum (isteğe bağlı: aynı tohum aynı parça)</span>
              <input value={tohum} onChange={(e) => setTohum(e.target.value.trim())} inputMode="numeric" placeholder="rastgele"
                className="amb-alan" aria-invalid={tohumHatali} aria-describedby={tohumHatali ? 'tohum-hata' : undefined} />
              {tohumHatali && <span id="tohum-hata" className="text-xs text-[var(--hata)] mt-1 block">Pozitif bir tam sayı olmalı</span>}
            </label>
            {gurultu && (
              <div className={`col-span-2 flex gap-2.5 p-3 rounded-xl border text-xs leading-relaxed ${kisa ? 'border-[rgba(252,211,77,0.35)] bg-[rgba(252,211,77,0.06)]' : 'border-[var(--kenar)] bg-white/[0.02]'}`}
                role={kisa ? 'alert' : undefined}>
                {kisa ? <TriangleAlert size={15} className="shrink-0 text-[var(--uyari)]" aria-hidden /> : <Info size={15} className="shrink-0 vurgu" aria-hidden />}
                <span className="soluk">
                  Gürültü parçası <strong className="text-[var(--yazi)]">en az {GURULTU_MIN_DK} dakika</strong> olmalı: Spotify 2 dakikadan kısa
                  gürültü / doğa sesi kayıtlarına telif ödemiyor. Parça −20 LUFS'ta, tepe −1 dBTP altında üretilir.
                </span>
              </div>
            )}
            <button type="submit" className="dugme dugme-ana col-span-2 h-11 text-sm mt-1" disabled={gonderiliyor || !!calisan || kisa || tohumHatali}>
              {gonderiliyor ? <Loader2 size={16} className="animate-spin" aria-label="Gönderiliyor" /> : <><WandSparkles size={15} aria-hidden /> Üret</>}
            </button>
            {calisan && <p className="col-span-2 text-xs soluk text-center">Aynı anda bir parça üretilir; bu bitince yenisini başlatabilirsin.</p>}
            {hata && <p className="col-span-2 text-sm text-[var(--hata)]" role="alert">{hata}</p>}
          </form>
        </Kart>

        <Kart baslik="Üretim" ikon={<Activity size={15} />} id="uretim">
          {calisan ? <CalisanIs is={calisan} simdi={simdi} durdur={durdur} /> : sonHata ? (
            <div role="alert">
              <div className="text-sm font-medium text-[var(--hata)]">{tarzBul(sonHata.tarz)?.ad ?? sonHata.tarz} tamamlanamadı</div>
              {sonHata.hata && <pre className="mt-2 text-xs soluk whitespace-pre-wrap break-words max-h-40 overflow-y-auto">{sonHata.hata}</pre>}
            </div>
          ) : (
            <BosDurum ikon={<Activity size={18} />} baslik="Şu an üretilen parça yok" aciklama="Üret'e basınca beş adım burada canlı ilerler." />
          )}
        </Kart>
      </div>
    </div>
  );
}
