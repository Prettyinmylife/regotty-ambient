import React, { useState } from 'react';
import { TriangleAlert, Package, Loader2, ExternalLink, Link2, Upload, Rocket, Check, X, Music } from 'lucide-react';
import { useVeri } from '../baglam';
import type { Yayin, YayinDurum, YayinParca } from '../ortak/api';
import { api, sureYaz, tarihYaz, yerel, yerelYaz } from '../ortak/api';
import { BosDurum, Kart } from '../ortak/bilesenler';
import { SANATCI_KEY, YAYIN_ADIMLARI, tarzBul } from '../ortak/veri';

// Yayın: each piece's way out -- rendered, packed (the package is only prepared here), uploaded to the distributor
// (by you, then marked here), out on Spotify (its link pasted here: only then can Playlist Studio use it). And a
// brake: many similar sleep / focus / noise uploads in a short time look like spam to the stores.

const SIRA: YayinDurum[] = ['uretildi', 'paketlendi', 'dagitimciya_yuklendi', 'yayinda'];
type Suzgec = 'hepsi' | 'bekleyen' | 'yayinda';

function Adimlar({ p, onSec }: { p: YayinParca; onSec: (d: YayinDurum) => void }) {
  const n = SIRA.indexOf(p.durum);
  return (
    <ol className="flex items-center gap-1" aria-label={`${p.baslik}: yayın adımları`}>
      {YAYIN_ADIMLARI.map((a, i) => {
        const bitti = i <= n;
        const tarih = p.tarihler?.[a.k];
        const olmaz = a.k === 'yayinda' && !p.spotifyUri;
        return (
          <li key={a.k} className="flex items-center gap-1">
            {i > 0 && <span className={`w-4 sm:w-6 h-px ${i <= n ? 'bg-[var(--vurgu)]' : 'bg-white/15'}`} aria-hidden />}
            <button
              type="button" onClick={() => !olmaz && onSec(a.k)} disabled={olmaz}
              aria-current={i === n ? 'step' : undefined}
              aria-label={`${a.ad}${bitti ? ' (tamam)' : ''}${olmaz ? ': önce Spotify linkini yapıştır' : ': bu duruma getir'}`}
              title={`${a.ad}${tarih ? ` · ${tarihYaz(tarih)}` : ''}${olmaz ? ' (önce Spotify linkini yapıştır)' : ''}`}
              className={`flex items-center gap-1.5 h-7 px-2 rounded-full border text-[11px] whitespace-nowrap transition-colors disabled:cursor-not-allowed ${
                i === n ? 'border-[rgba(165,180,252,0.45)] bg-[var(--vurgu-zemin)] text-[var(--yazi)]'
                  : bitti ? 'border-transparent text-[var(--vurgu)] hover:bg-white/5' : 'border-transparent cok-soluk hover:text-[var(--soluk)] hover:bg-white/5'}`}
            >
              <span className={`w-4 h-4 rounded-full grid place-items-center text-[9px] ${bitti ? 'bg-[var(--vurgu)] text-[#0b0d18]' : 'border border-white/20'}`} aria-hidden>
                {bitti ? <Check size={10} strokeWidth={3} /> : i + 1}
              </span>
              <span className="hidden sm:inline">{a.ad}</span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

export function YayinSekmesi() {
  const { yayin, yayinYenile, bildir, git, yuklendi } = useVeri();
  const [suzgec, setSuzgec] = useState<Suzgec>('hepsi');
  const [linkler, setLinkler] = useState<Record<number, string>>({});
  const [paket, setPaket] = useState<Record<number, 'form' | 'hazirlaniyor'>>({});
  const [sanatci, setSanatci] = useState(() => yerel<string>(SANATCI_KEY, ''));
  const [mesaj, setMesaj] = useState<Record<number, { ok: boolean; m: string }>>({});

  const parcalar = yayin?.parcalar ?? [];
  const gorunen = parcalar.filter((p) => suzgec === 'hepsi' || (suzgec === 'yayinda' ? p.durum === 'yayinda' : p.durum !== 'yayinda'));
  const h = yayin?.haftalik;
  const seviye = !h ? 0 : h.yuklenen >= 6 || h.gurultu >= 3 ? 2 : h.yuklenen >= 3 || h.gurultu >= 2 ? 1 : 0;

  const yaz = async (no: number, govde: Record<string, unknown>, basari?: string) => {
    const r = await api<Yayin>('/api/ambient/yayin', { no, ...govde });
    if (r.ok) {
      await yayinYenile();
      setMesaj((m) => { const y = { ...m }; delete y[no]; return y; });
      if (basari) bildir(basari, 'iyi');
      return true;
    }
    setMesaj((m) => ({ ...m, [no]: { ok: false, m: r.veri.error ?? 'Kaydedilemedi' } }));
    return false;
  };
  const paketle = async (no: number) => {
    const ad = sanatci.trim();
    if (!ad) return;
    yerelYaz(SANATCI_KEY, ad);
    setPaket((x) => ({ ...x, [no]: 'hazirlaniyor' }));
    const r = await api<{ mesaj: string }>('/api/ambient/paket', { no, sanatciAdi: ad });
    setPaket((x) => { const y = { ...x }; delete y[no]; return y; });
    setMesaj((m) => ({ ...m, [no]: { ok: r.ok, m: r.ok ? r.veri.mesaj : (r.veri.error ?? 'Paket hazırlanamadı') } }));
    if (r.ok) void yayinYenile();
  };

  return (
    <div className="flex flex-col gap-5">
      <section
        className={`cam p-4 md:p-5 flex gap-4 ${seviye === 2 ? '!border-[rgba(252,165,165,0.35)]' : seviye === 1 ? '!border-[rgba(252,211,77,0.3)]' : ''}`}
        aria-labelledby="spam-baslik"
      >
        <TriangleAlert size={20} className={`shrink-0 mt-0.5 ${seviye === 2 ? 'text-[var(--hata)]' : 'text-[var(--uyari)]'}`} aria-hidden />
        <div className="flex-1 min-w-0">
          <h2 id="spam-baslik" className="text-sm font-semibold">Yavaş ve çeşitli yükle</h2>
          <p className="text-xs soluk leading-relaxed mt-1 max-w-3xl">
            Kısa sürede çok sayıda benzer uyku / odak / gürültü parçası yüklemek Spotify'ın spam filtresine takılabilir: toplu yükleme,
            birbirinin kopyası parçalar ve yapay olarak kısa tutulmuş parçalar bu filtrenin aradığı şeyler. Gürültü parçalarını az ve
            birbirinden farklı tut (tür, uzunluk, ad); her yayını tek tek dinleyip seç.
          </p>
        </div>
        <div className="shrink-0 text-right" aria-live="polite">
          <div className="text-[11px] cok-soluk">Son {h?.gun ?? 7} günde</div>
          <div className={`text-2xl font-semibold tabular-nums ${seviye === 2 ? 'text-[var(--hata)]' : seviye === 1 ? 'text-[var(--uyari)]' : ''}`}>{h?.yuklenen ?? 0}</div>
          <div className="text-[11px] cok-soluk">yükleme · {h?.gurultu ?? 0} gürültü</div>
        </div>
      </section>
      <p className="text-[11px] cok-soluk -mt-3 px-1">Renkler bizim önerimiz (3+ yükleme ya da 2+ gürültü sarı, 6+ ya da 3+ kırmızı); Spotify'ın yayımlanmış bir sınırı değil.</p>

      <Kart etiket="Parçaların yayın durumu" govdeSinif="p-0">
        <div className="flex flex-wrap items-center gap-2 p-4 border-b border-white/5" role="group" aria-label="Süz">
          {([['hepsi', 'Hepsi'], ['bekleyen', 'Yayında değil'], ['yayinda', 'Yayında']] as const).map(([k, ad]) => (
            <button key={k} className={`dugme dugme-kucuk ${suzgec === k ? 'dugme-ana' : ''}`} aria-pressed={suzgec === k} onClick={() => setSuzgec(k)}>
              {ad} <span className="opacity-70 tabular-nums">{parcalar.filter((p) => k === 'hepsi' || (k === 'yayinda' ? p.durum === 'yayinda' : p.durum !== 'yayinda')).length}</span>
            </button>
          ))}
        </div>
        {!yuklendi || !yayin ? <p className="p-6 text-sm soluk">Yükleniyor…</p> : parcalar.length === 0 ? (
          <BosDurum ikon={<Rocket size={18} />} baslik="Henüz parça yok" aciklama="Önce Atölye'de bir parça üret."
            eylem={<button className="dugme dugme-ana" onClick={() => git('atolye')}>Atölye</button>} />
        ) : gorunen.length === 0 ? (
          <BosDurum ikon={<Rocket size={18} />} baslik="Bu süzgeçte parça yok" />
        ) : (
          <ul className="divide-y divide-white/5">
            {gorunen.map((p) => {
              const t = tarzBul(p.tarz);
              const Ikon = t?.ikon ?? Music;
              const link = linkler[p.no] ?? '';
              const id = p.spotifyUri?.split(':').pop();
              const m = mesaj[p.no];
              return (
                <li key={p.no} className="px-4 py-4 flex flex-col gap-3">
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                    <span className="w-7 text-xs cok-soluk tabular-nums text-right shrink-0">{p.no}</span>
                    <Ikon size={16} className="cok-soluk shrink-0" aria-hidden />
                    <div className="min-w-0 flex-1 basis-48">
                      <div className="text-sm font-medium truncate">{p.spotifyAd ?? p.baslik}</div>
                      <div className="text-xs cok-soluk truncate">{[p.tarz, p.sure ? sureYaz(p.sure) : '', p.sanatci ? `sanatçı: ${p.sanatci}` : ''].filter(Boolean).join(' · ')}</div>
                    </div>
                    <Adimlar p={p} onSec={(d) => void yaz(p.no, { durum: d })} />
                  </div>
                  <div className="flex flex-wrap items-center gap-2 pl-10">
                    {p.durum === 'uretildi' && (p.aiIzi === 'temiz' || p.aiIzi === undefined) && paket[p.no] !== 'form' && (
                      <button className="dugme dugme-kucuk" onClick={() => setPaket((x) => ({ ...x, [p.no]: 'form' }))} disabled={paket[p.no] === 'hazirlaniyor'}>
                        {paket[p.no] === 'hazirlaniyor' ? <Loader2 size={12} className="animate-spin" aria-hidden /> : <Package size={12} aria-hidden />} Paket
                      </button>
                    )}
                    {paket[p.no] === 'form' && (
                      <form className="flex flex-wrap items-center gap-2 belir" onSubmit={(e) => { e.preventDefault(); void paketle(p.no); }}>
                        <label>
                          <span className="gorunmez">Yayının çıkacağı sanatçı adı</span>
                          <input autoFocus value={sanatci} onChange={(e) => setSanatci(e.target.value)} placeholder="Yayın sanatçı adı (senin)"
                            className="amb-alan !h-[1.875rem] !text-[12px] !w-56" maxLength={100} />
                        </label>
                        <button className="dugme dugme-ana dugme-kucuk" disabled={!sanatci.trim()}>Hazırla</button>
                        <button type="button" className="dugme dugme-hayalet dugme-kucuk dugme-ikon" aria-label="Vazgeç"
                          onClick={() => setPaket((x) => { const y = { ...x }; delete y[p.no]; return y; })}><X size={12} /></button>
                      </form>
                    )}
                    {(p.durum === 'uretildi' || p.durum === 'paketlendi') && (
                      <button className="dugme dugme-kucuk dugme-hayalet" onClick={() => void yaz(p.no, { durum: 'dagitimciya_yuklendi' }, 'Yüklendi olarak işaretlendi')}
                        title="RouteNote'a kendin yükledikten sonra işaretle (tarih haftalık sayaca girer)">
                        <Upload size={12} aria-hidden /> Yüklendi olarak işaretle
                      </button>
                    )}
                    {p.durum === 'yayinda' && id ? (
                      <>
                        <a className="dugme dugme-kucuk" href={`https://open.spotify.com/track/${id}`} target="_blank" rel="noreferrer">
                          <ExternalLink size={12} aria-hidden /> Spotify'da aç
                        </a>
                        <code className="text-[11px] cok-soluk truncate max-w-[16rem]">{p.spotifyUri}</code>
                        <button className="dugme dugme-hayalet dugme-kucuk" onClick={() => void yaz(p.no, { spotify: '' })}>Linki kaldır</button>
                      </>
                    ) : (
                      <form className="flex items-center gap-2 flex-1 min-w-[260px] max-w-xl" onSubmit={(e) => { e.preventDefault(); void yaz(p.no, { spotify: link }, 'Yayında: Playlist Studio\'da kullanılabilir').then((ok) => ok && setLinkler((l) => ({ ...l, [p.no]: '' }))); }}>
                        <label className="relative flex-1">
                          <span className="gorunmez">{p.baslik}: Spotify parça linki</span>
                          <Link2 size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 cok-soluk" aria-hidden />
                          <input value={link} onChange={(e) => setLinkler((l) => ({ ...l, [p.no]: e.target.value }))}
                            placeholder="Spotify linkini yapıştır: open.spotify.com/track/…" className="amb-alan !h-[1.875rem] !pl-8 !text-[12px]"
                            aria-invalid={!!m && !m.ok} />
                        </label>
                        <button className="dugme dugme-kucuk" disabled={!link.trim()}>Kaydet</button>
                      </form>
                    )}
                  </div>
                  {m && <p className={`pl-10 text-xs whitespace-pre-wrap ${m.ok ? 'soluk' : 'text-[var(--hata)]'}`} role={m.ok ? undefined : 'alert'}>{m.m}</p>}
                </li>
              );
            })}
          </ul>
        )}
      </Kart>
    </div>
  );
}
