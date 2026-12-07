import React from 'react';
import {
  AudioLines, Rocket, Upload, Clock3, Play, Pause, CircleCheck, Circle, ArrowRight, WandSparkles, ListChecks, Music, Activity,
} from 'lucide-react';
import { useVeri } from '../baglam';
import type { SekmeK } from '../baglam';
import { sureYaz, tarihYaz, yerel } from '../ortak/api';
import { BosDurum, CalisanIs, Kart, KaliteRozetleri } from '../ortak/bilesenler';
import { tarzBul } from '../ortak/veri';

// Panel: how many pieces, how many out, this week's uploads; the piece being made; the next step on the way from a
// rendered piece to a playlist; the latest pieces.

const SIRA = ['uretildi', 'paketlendi', 'dagitimciya_yuklendi', 'yayinda'];

function Sayac({ ikon, deger, ad, alt, ton }: { ikon: React.ReactNode; deger: React.ReactNode; ad: string; alt?: string; ton?: 'uyari' }) {
  return (
    <div className="cam p-4 flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <span className="text-xs soluk">{ad}</span>
        <span className={ton === 'uyari' ? 'text-[var(--uyari)]' : 'vurgu'} aria-hidden>{ikon}</span>
      </div>
      <div className="text-2xl font-semibold tabular-nums tracking-tight">{deger}</div>
      {alt && <div className={`text-[11px] ${ton === 'uyari' ? 'text-[var(--uyari)]' : 'cok-soluk'}`}>{alt}</div>}
    </div>
  );
}

export function Panel() {
  const { parcalar, yayin, calisan, simdi, durdur, git, oynat, calan, yuklendi } = useVeri();
  const yp = yayin?.parcalar ?? [];
  const enAz = (d: string) => yp.filter((p) => SIRA.indexOf(p.durum) >= SIRA.indexOf(d)).length;
  const yayinda = enAz('yayinda');
  const hafta = yayin?.haftalik;
  const toplam = parcalar.reduce((s, p) => s + (p.sure ?? 0), 0);
  const listeler = yerel<{ ad: string; link: string; tarih: number }[]>('ambient.listeler', []);

  const adimlar: { ad: string; aciklama: string; tamam: boolean; sekme: SekmeK; eylem: string }[] = [
    { ad: 'Üret', aciklama: 'Atölye\'de bir tarz seç, parçayı üret ve dinle.', tamam: parcalar.length > 0, sekme: 'atolye', eylem: 'Atölye' },
    { ad: 'Paketle', aciklama: 'Beğendiğin parçanın yayın paketini hazırla (FLAC, kapak, form).', tamam: enAz('paketlendi') > 0, sekme: 'kutuphane', eylem: 'Kütüphane' },
    { ad: 'Dağıtımcıya yükle', aciklama: 'Paketi RouteNote\'a kendin yükle, burada "yüklendi" olarak işaretle.', tamam: enAz('dagitimciya_yuklendi') > 0, sekme: 'yayin', eylem: 'Yayın' },
    { ad: 'Linki yapıştır', aciklama: 'Parça Spotify\'da çıkınca linkini Yayın sekmesine yapıştır.', tamam: yayinda > 0, sekme: 'yayin', eylem: 'Yayın' },
    { ad: 'Playlist', aciklama: 'Playlist Studio\'da tanınmış parçaların arasına kendi parçalarını yerleştir.', tamam: listeler.length > 0, sekme: 'studio', eylem: 'Studio' },
  ];
  const siradaki = adimlar.findIndex((a) => !a.tamam);
  const son = parcalar.slice(0, 5);

  return (
    <div className="flex flex-col gap-5">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Sayac ikon={<AudioLines size={16} />} deger={parcalar.length} ad="Üretilen parça" alt={`${sureYaz(toplam)} toplam`} />
        <Sayac ikon={<Rocket size={16} />} deger={yayinda} ad="Spotify'da yayında" alt={`${enAz('paketlendi')} paketlendi`} />
        <Sayac
          ikon={<Upload size={16} />} deger={hafta?.yuklenen ?? 0} ad="Son 7 günde yüklenen"
          alt={hafta && hafta.yuklenen >= 3 ? 'Yavaşla: art arda benzer yükleme spam sayılabilir' : hafta?.gurultu ? `${hafta.gurultu} gürültü parçası` : 'Az ama seçilmiş'}
          ton={hafta && hafta.yuklenen >= 3 ? 'uyari' : undefined}
        />
        <Sayac ikon={<Clock3 size={16} />} deger={calisan ? 'Üretiliyor' : 'Boşta'} ad="Atölye" alt={calisan ? calisan.asama : 'Bir sonraki parça için hazır'} />
      </div>

      <div className="grid lg:grid-cols-[1.25fr_1fr] gap-5 items-start">
        <div className="flex flex-col gap-5 min-w-0">
          <Kart baslik="Şu an üretilen" ikon={<Activity size={15} />} id="calisan">
            {calisan ? <CalisanIs is={calisan} simdi={simdi} durdur={durdur} /> : (
              <BosDurum
                ikon={<WandSparkles size={18} />} baslik="Çalışan iş yok"
                aciklama="Bir parça üretilirken beş adımı (beste, çalma, miks, master, kontrol) burada canlı izlersin."
                eylem={<button className="dugme dugme-ana" onClick={() => git('atolye')}>Yeni parça üret</button>}
              />
            )}
          </Kart>
          <Kart baslik="Son parçalar" ikon={<Music size={15} />} id="son" govdeSinif="p-2"
            sag={parcalar.length > 0 && <button className="dugme dugme-hayalet dugme-kucuk" onClick={() => git('kutuphane')}>Tümü <ArrowRight size={12} aria-hidden /></button>}>
            {!yuklendi ? <p className="text-sm soluk p-4">Yükleniyor…</p> : son.length === 0 ? (
              <BosDurum ikon={<Music size={18} />} baslik="Henüz parça yok" aciklama="Üretilen parçalar burada ve Kütüphane'de listelenir." />
            ) : (
              <ul className="flex flex-col">
                {son.map((p) => {
                  const t = tarzBul(p.tarz);
                  const Ikon = t?.ikon ?? Music;
                  const aktif = calan?.no === p.no;
                  return (
                    <li key={p.no} className="flex items-center gap-3 px-3 py-2.5 rounded-xl hover:bg-white/[0.03]">
                      <button className="dugme dugme-kucuk dugme-ikon shrink-0" onClick={() => oynat(p)} aria-label={`${p.baslik} dinle`}>
                        {aktif ? <Pause size={12} /> : <Play size={12} />}
                      </button>
                      <Ikon size={15} className="shrink-0 cok-soluk" aria-hidden />
                      <div className="min-w-0 flex-1">
                        <div className="text-sm truncate">{p.baslik}</div>
                        <div className="text-xs cok-soluk truncate">{[p.tarz, p.sure ? sureYaz(p.sure) : '', tarihYaz(p.tarih)].filter(Boolean).join(' · ')}</div>
                      </div>
                      <div className="hidden sm:flex items-center gap-1.5 shrink-0"><KaliteRozetleri p={p} /></div>
                    </li>
                  );
                })}
              </ul>
            )}
          </Kart>
        </div>

        <Kart baslik="Sıradaki adım" ikon={<ListChecks size={15} />} id="adimlar">
          <ol className="flex flex-col gap-1">
            {adimlar.map((a, i) => {
              const sirada = i === siradaki;
              return (
                <li key={a.ad} className={`flex gap-3 p-3 rounded-xl ${sirada ? 'bg-[var(--vurgu-zemin)] border border-[rgba(165,180,252,0.22)]' : 'border border-transparent'}`}
                  aria-current={sirada ? 'step' : undefined}>
                  <span className="mt-0.5 shrink-0" aria-hidden>
                    {a.tamam ? <CircleCheck size={17} className="text-[var(--iyi)]" /> : <Circle size={17} className={sirada ? 'vurgu' : 'cok-soluk'} />}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className={`text-sm font-medium ${a.tamam ? 'soluk line-through decoration-white/20' : ''}`}>
                      {i + 1}. {a.ad}<span className="gorunmez">{a.tamam ? ' (tamam)' : sirada ? ' (sıradaki)' : ''}</span>
                    </div>
                    <div className="text-xs soluk mt-0.5 leading-relaxed">{a.aciklama}</div>
                  </div>
                  {sirada && (
                    <button className="dugme dugme-kucuk self-center shrink-0" onClick={() => git(a.sekme)}>
                      {a.eylem} <ArrowRight size={12} aria-hidden />
                    </button>
                  )}
                </li>
              );
            })}
          </ol>
          {siradaki === -1 && <p className="text-xs soluk mt-3 px-1">Hepsi tamam. Yeni parçaları az ve çeşitli tut; Yayın sekmesindeki haftalık sayaca göz at.</p>}
        </Kart>
      </div>
    </div>
  );
}
