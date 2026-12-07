import React, { useState } from 'react';
import {
  Play, Pause, Download, Package, RefreshCw, Trash2, Loader2, ListFilter, Leaf, Search, Library, Music, X,
} from 'lucide-react';
import { useVeri } from '../baglam';
import type { Parca } from '../ortak/api';
import { api, sureYaz, tarihYaz, yerel, yerelYaz } from '../ortak/api';
import { Secici } from '../ortak/Secici';
import { BosDurum, Kart, KaliteRozetleri } from '../ortak/bilesenler';
import { DOGALAR, SANATCI_KEY, TARZLAR, dogaAd, tarzBul } from '../ortak/veri';

// Kütüphane: every finished piece in the output folder. Filter by style, nature / noise bed or title; listen (the
// player below shows the waveform), download, prepare a release package (prepared only, never sent), make another of
// the same kind, delete.

type PaketDurumu = { ok: boolean; mesaj: string } | 'hazirlaniyor' | 'form';

export function Kutuphane() {
  const { parcalar, calan, oynat, uret, calisan, yenile, yayinYenile, git, bildir, yuklendi } = useVeri();
  const [tarzF, setTarzF] = useState('');
  const [dogaF, setDogaF] = useState('');
  const [ara, setAra] = useState('');
  const [paketler, setPaketler] = useState<Record<number, PaketDurumu>>({});
  const [sanatci, setSanatci] = useState(() => yerel<string>(SANATCI_KEY, ''));

  const tarzlar = TARZLAR.map((t) => t.ad).filter((ad) => parcalar.some((p) => p.tarz === ad));
  const dogalar = DOGALAR.filter((d) => parcalar.some((p) => (p.doga ?? 'yok') === d.k));
  const tf = tarzlar.includes(tarzF) ? tarzF : '';
  const df = dogalar.some((d) => d.k === dogaF) ? dogaF : '';
  const q = ara.trim().toLocaleLowerCase('tr-TR');
  const gorunen = parcalar.filter((p) => (!tf || p.tarz === tf) && (!df || (p.doga ?? 'yok') === df)
    && (!q || p.baslik.toLocaleLowerCase('tr-TR').includes(q) || String(p.no) === q));

  const paketle = async (no: number) => {
    const ad = sanatci.trim();
    if (!ad) return;
    yerelYaz(SANATCI_KEY, ad);
    setPaketler((p) => ({ ...p, [no]: 'hazirlaniyor' }));
    const r = await api<{ mesaj: string }>('/api/ambient/paket', { no, sanatciAdi: ad });
    setPaketler((p) => ({ ...p, [no]: { ok: r.ok, mesaj: r.ok ? r.veri.mesaj : (r.veri.error ?? 'Paket hazırlanamadı') } }));
    if (r.ok) { bildir('Yayın paketi hazır (hiçbir yere gönderilmedi)', 'iyi'); void yayinYenile(); }
  };
  const benzeri = (p: Parca) => {
    const t = tarzBul(p.tarz)?.k ?? 'piyano';
    void uret({ tarz: t, dakika: Math.max(t === 'gurultu' ? 2 : 1, Math.round((p.sure ?? 300) / 60)), ton: 'otomatik',
      doga: p.doga && p.doga !== 'yok' ? p.doga : (t === 'gurultu' ? 'pembe' : 'yok') });
  };
  const sil = async (p: Parca) => {
    if (!window.confirm(`"${p.baslik}" silinsin mi? (wav, mp3 ve tarifi çıktı klasöründen silinir)`)) return;
    await api(`/api/ambient/teslim/${p.no}`, undefined, 'DELETE');
    await yenile(); await yayinYenile();
  };

  return (
    <Kart etiket="Parçalar" govdeSinif="p-0">
      <div className="flex flex-wrap items-center gap-2 p-4 border-b border-white/5">
        <label className="relative flex-1 min-w-[180px]">
          <span className="gorunmez">Başlıkta ara</span>
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 cok-soluk" aria-hidden />
          <input value={ara} onChange={(e) => setAra(e.target.value)} placeholder="Başlık ya da numara" className="amb-alan !pl-9 !h-[2.125rem] !text-[13px]" />
        </label>
        <div className="w-52 max-w-full">
          <Secici etiket="Tarza göre süz" ikon={<ListFilter size={14} />} deger={tf} onSec={setTarzF} kucuk sag
            secenekler={[{ deger: '', ad: 'Bütün tarzlar', sayi: parcalar.length },
              ...tarzlar.map((ad) => ({ deger: ad, ad, sayi: parcalar.filter((p) => p.tarz === ad).length }))]} />
        </div>
        <div className="w-48 max-w-full">
          <Secici etiket="Doğa / gürültüye göre süz" ikon={<Leaf size={14} />} deger={df} onSec={setDogaF} kucuk sag
            secenekler={[{ deger: '', ad: 'Bütün katmanlar', sayi: parcalar.length },
              ...dogalar.map((d) => ({ deger: d.k, ad: d.ad, sayi: parcalar.filter((p) => (p.doga ?? 'yok') === d.k).length }))]} />
        </div>
        <span className="text-xs cok-soluk tabular-nums ml-auto" aria-live="polite">{gorunen.length} parça</span>
      </div>

      {!yuklendi ? <p className="p-6 text-sm soluk">Yükleniyor…</p> : parcalar.length === 0 ? (
        <BosDurum ikon={<Library size={18} />} baslik="Henüz bir parça yok" aciklama="Atölye'de ürettiğin parçalar burada listelenir."
          eylem={<button className="dugme dugme-ana" onClick={() => git('atolye')}>Atölye'ye git</button>} />
      ) : gorunen.length === 0 ? (
        <BosDurum ikon={<Search size={18} />} baslik="Süzgece uyan parça yok"
          eylem={<button className="dugme" onClick={() => { setTarzF(''); setDogaF(''); setAra(''); }}>Süzgeci temizle</button>} />
      ) : (
        <ul className="divide-y divide-white/5">
          {gorunen.map((p) => {
            const dosya = p.mp3 ?? p.wav!;
            const aktif = calan?.dosya === dosya;
            const pk = paketler[p.no];
            const t = tarzBul(p.tarz);
            const Ikon = t?.ikon ?? Music;
            const bilgi = [p.tarz, p.doga && p.doga !== 'yok' ? dogaAd(p.doga) : '', p.ton && p.ton !== '-' ? p.ton : '',
              p.bpm ? `${Math.round(p.bpm)} BPM` : '', p.sure ? sureYaz(p.sure) : '', tarihYaz(p.tarih),
              p.yedek && p.yedek.length ? 'dahili efektlerle' : ''].filter(Boolean).join(' · ');
            return (
              <li key={p.no} className={`px-4 py-3 ${aktif ? 'bg-[var(--vurgu-zemin)]' : 'hover:bg-white/[0.02]'}`}>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                  <span className="w-7 text-xs cok-soluk tabular-nums text-right shrink-0">{p.no}</span>
                  <Ikon size={16} className={`shrink-0 ${aktif ? 'vurgu' : 'cok-soluk'}`} aria-hidden />
                  <div className="min-w-0 flex-1 basis-56">
                    <div className="text-sm flex items-center gap-2 min-w-0 flex-wrap">
                      <span className="truncate font-medium">{p.baslik}</span>
                      <KaliteRozetleri p={p} />
                    </div>
                    <div className="text-xs cok-soluk truncate mt-0.5" title={p.tohum ? `Tohum ${p.tohum}` : undefined}>{bilgi}</div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0 ml-auto">
                    <button onClick={() => oynat(p)} className={`dugme dugme-kucuk w-[74px] ${aktif ? 'dugme-ana' : ''}`} aria-label={`${p.baslik} dinle`}>
                      {aktif ? <Pause size={12} aria-hidden /> : <Play size={12} aria-hidden />} Dinle
                    </button>
                    {p.wav && <a href={`/ambient-teslim/${encodeURIComponent(p.wav)}`} download className="dugme dugme-hayalet dugme-kucuk" title="WAV indir (44.1 kHz / 24 bit, yayın için)"><Download size={12} aria-hidden /> WAV</a>}
                    {p.mp3 && <a href={`/ambient-teslim/${encodeURIComponent(p.mp3)}`} download className="dugme dugme-hayalet dugme-kucuk" title="MP3 indir (320 kbps)"><Download size={12} aria-hidden /> MP3</a>}
                    {p.aiIzi === 'temiz' && (
                      <button onClick={() => setPaketler((x) => ({ ...x, [p.no]: 'form' }))} disabled={pk === 'hazirlaniyor'}
                        className="dugme dugme-kucuk" title="RouteNote yayın paketi hazırla (FLAC, kapak, form). Hiçbir yere göndermez.">
                        {pk === 'hazirlaniyor' ? <Loader2 size={12} className="animate-spin" aria-hidden /> : <Package size={12} aria-hidden />} Paket
                      </button>
                    )}
                    <button onClick={() => benzeri(p)} disabled={!!calisan} className="dugme dugme-hayalet dugme-kucuk dugme-ikon"
                      title="Benzerini üret: aynı tarz, süre ve katmanla yeni bir parça" aria-label={`${p.baslik}: benzerini üret`}>
                      <RefreshCw size={12} />
                    </button>
                    <button onClick={() => sil(p)} className="dugme dugme-hayalet dugme-kucuk dugme-ikon dugme-tehlike" title="Sil" aria-label={`${p.baslik}: sil`}>
                      <Trash2 size={12} />
                    </button>
                  </div>
                </div>
                {pk === 'form' && (
                  <form className="mt-3 ml-10 flex flex-wrap items-center gap-2 belir" onSubmit={(e) => { e.preventDefault(); void paketle(p.no); }}>
                    <label className="flex-1 min-w-[200px]">
                      <span className="gorunmez">Yayının çıkacağı sanatçı adı</span>
                      <input autoFocus value={sanatci} onChange={(e) => setSanatci(e.target.value)} placeholder="Yayının çıkacağı sanatçı adı (senin)"
                        className="amb-alan !h-[2.125rem] !text-[13px]" maxLength={100} />
                    </label>
                    <button type="submit" className="dugme dugme-ana dugme-kucuk" disabled={!sanatci.trim()}>Paketi hazırla</button>
                    <button type="button" className="dugme dugme-hayalet dugme-kucuk dugme-ikon" aria-label="Vazgeç"
                      onClick={() => setPaketler((x) => { const y = { ...x }; delete y[p.no]; return y; })}><X size={13} /></button>
                  </form>
                )}
                {pk && typeof pk === 'object' && (
                  <p className={`mt-2 ml-10 text-xs whitespace-pre-wrap ${pk.ok ? 'soluk' : 'text-[var(--hata)]'}`} role={pk.ok ? undefined : 'alert'}>{pk.mesaj}</p>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Kart>
  );
}
