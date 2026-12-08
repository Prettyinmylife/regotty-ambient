import React, { useCallback, useEffect, useState } from 'react';
import {
  CalendarClock, LogIn, Play, Loader2, ExternalLink, RefreshCcw, ClipboardList, CircleAlert, Save, Power,
} from 'lucide-react';
import { useVeri } from '../baglam';
import { api } from '../ortak/api';
import { Kart } from '../ortak/bilesenler';

// Otomatik yayın: three profiles (sleep, ambient, white noise), each its own RouteNote artist. On its turn a profile
// gets ten new pieces made, packed as one album and typed into RouteNote and sent; once on Spotify, its tracks go
// into the playlists of their own type only. Runs every hour from Windows' Task Scheduler (nothing before the set
// hour, one album a day at most), or by hand here.

interface ProfilAyar { aktif: boolean; sanatci: string; yeni_profil: boolean }
interface OtoAyar {
  besteci: string; etiket: string; aralik: number; gonder: boolean; saat: number;
  profiller: Record<string, ProfilAyar>;
}
interface ProfilBilgi { ad: string; tema: string; tur: string[]; dakika: number[]; tarzlar: string[]; dogalar: string[]; eksik: string[] }
interface AlbumParca { no: number | null; baslik: string | null; tarz: string; doga: string | null; dakika: number }
interface Album {
  id: string; profil: string; ad: string; sanatci: string; tarih: string; durum: string; mesaj: string;
  link: string | null; deneme: number; gonderildi: string | null; guncelleme: string; parcalar: AlbumParca[];
}
interface Gorunum {
  ayar: OtoAyar; profiller: Record<string, ProfilBilgi>; albumler: Album[]; siradaki: { tarih: string; profil: string }[];
  calisiyor: boolean; zamanlayici: { var: boolean; destek: boolean; sonraki?: string; son?: string; durum?: string };
  parcaSayisi: number;
}

const DURUM_AD: Record<string, string> = {
  uretiliyor: 'Parçalar yapılıyor', paketlendi: 'Paketlendi', yukleniyor: 'RouteNote\'a yükleniyor', durdu: 'Durdu',
  hata: 'Hata', taslak: 'RouteNote\'ta taslak', gonderildi: 'Gönderildi', iptal: 'İptal',
};
const durumRenk = (d: string) => (d === 'gonderildi' ? 'rozet-iyi' : d === 'hata' || d === 'durdu' ? '!text-[var(--uyari)]' : '');
const gunYaz = (s: string) => new Date(`${s}T12:00:00`).toLocaleDateString('tr-TR', { weekday: 'short', day: 'numeric', month: 'short' });

export function Otomatik() {
  const { bildir } = useVeri();
  const [g, setG] = useState<Gorunum | null>(null);
  const [a, setA] = useState<OtoAyar | null>(null);
  const [kaydediliyor, setKaydediliyor] = useState(false);
  const [rn, setRn] = useState<string | null>(null);
  const [rnBakiyor, setRnBakiyor] = useState(false);
  const [acik, setAcik] = useState<string | null>(null);
  const [log, setLog] = useState<string[]>([]);

  const yukle = useCallback(async (ayarDa = false) => {
    const r = await api<Gorunum>('/api/ambient/otoyayin');
    if (!r.ok) return;
    setG(r.veri);
    if (ayarDa) setA(r.veri.ayar);
  }, []);
  useEffect(() => { void yukle(true); }, [yukle]);
  useEffect(() => {                                                // while a run works: its progress every few seconds
    const t = window.setInterval(() => { void yukle(false); }, g?.calisiyor ? 4000 : 20000);
    return () => window.clearInterval(t);
  }, [g?.calisiyor, yukle]);
  useEffect(() => {
    if (!acik) return undefined;
    const al = () => { void api<{ satirlar: string[] }>(`/api/ambient/otoyayin/log?id=${encodeURIComponent(acik)}`).then((r) => { if (r.ok) setLog(r.veri.satirlar); }); };
    al();
    const t = window.setInterval(al, 4000);
    return () => window.clearInterval(t);
  }, [acik]);

  const kaydet = async () => {
    if (!a) return;
    setKaydediliyor(true);
    const r = await api<Gorunum>('/api/ambient/otoyayin/ayar', a);
    setKaydediliyor(false);
    if (!r.ok) { bildir(r.veri.error ?? 'Kaydedilemedi', 'hata'); return; }
    setG(r.veri); setA(r.veri.ayar);
    bildir('Otomatik yayın ayarları kaydedildi', 'iyi');
  };
  const baslat = async (profil?: string) => {
    const r = await api<{ basladi: boolean }>('/api/ambient/otoyayin/baslat', profil ? { profil } : {});
    if (!r.ok) { bildir(r.veri.error ?? 'Başlatılamadı', 'hata'); return; }
    bildir(profil ? `${g?.profiller[profil]?.ad} albümü başladı: parçalar yapılıyor, sonra RouteNote'a gidecek` : 'Otomatik yayın çalıştırıldı', 'iyi');
    window.setTimeout(() => { void yukle(false); }, 1500);
  };
  const yeniden = async (id: string) => {
    const r = await api<{ basladi: boolean }>('/api/ambient/otoyayin/yeniden', { id });
    if (!r.ok) bildir(r.veri.error ?? 'Başlatılamadı', 'hata'); else bildir('Yeniden deneniyor', 'iyi');
    window.setTimeout(() => { void yukle(false); }, 1500);
  };
  const routenote = async (islem: 'ac' | 'durum') => {
    setRnBakiyor(true);
    const r = await api<{ durum: string }>('/api/ambient/otoyayin/routenote', { islem });
    setRnBakiyor(false);
    if (!r.ok) { bildir(r.veri.error ?? 'Olmadı', 'hata'); return; }
    if (islem === 'ac') bildir('RouteNote penceresi açıldı: giriş yap ve pencereyi açık bırak', 'bilgi');
    else setRn(r.veri.durum);
  };
  const zamanlayici = async (acik_: boolean) => {
    const r = await api<Gorunum['zamanlayici']>('/api/ambient/otoyayin/zamanlayici', { acik: acik_ });
    if (!r.ok) { bildir(r.veri.error ?? 'Olmadı', 'hata'); return; }
    setG((x) => (x ? { ...x, zamanlayici: r.veri } : x));
    bildir(acik_ ? 'Zamanlayıcı kuruldu: her saat bakar, sırası gelen profilin albümünü gönderir' : 'Zamanlayıcı kaldırıldı', 'iyi');
  };

  if (!g || !a) return <div className="cam p-6 text-sm soluk flex items-center gap-2"><Loader2 size={14} className="animate-spin" aria-hidden /> Yükleniyor</div>;
  const profilAyar = (k: string, alan: Partial<ProfilAyar>) => setA({ ...a, profiller: { ...a.profiller, [k]: { ...a.profiller[k], ...alan } } });
  const degisti = JSON.stringify(a) !== JSON.stringify(g.ayar);

  return (
    <div className="flex flex-col gap-5">
      <section className="cam p-4 md:p-5 flex flex-col gap-3" aria-labelledby="oto-baslik">
        <h2 id="oto-baslik" className="text-sm font-semibold">Nasıl çalışır</h2>
        <p className="text-xs soluk leading-relaxed max-w-4xl">
          Üç profil var: <b className="text-[var(--yazi)]">Uyku</b>, <b className="text-[var(--yazi)]">Ambient</b> ve <b className="text-[var(--yazi)]">Beyaz gürültü</b>.
          Her biri RouteNote'ta ayrı bir sanatçı ve kendi tarzları var; birbirine karışmaz. Sırası gelen profil için {g.parcaSayisi} yeni parça
          yapılır (her biri farklı, slowed / sped up kopya yok), albüm adı ve parça adları kendiliğinden verilir, özgün kapak çizilir; albüm
          RouteNote'a girilir ve {a.gonder ? 'Distribute ile gönderilir' : 'taslak bırakılır'}. Günde en çok 1 albüm; bir profil {a.aralik} günde bir.
          Parçalar Spotify'a çıkınca bulunur ve yalnızca kendi türünün playlistlerine girer.
        </p>
        <p className="text-[11px] cok-soluk leading-relaxed max-w-4xl">
          Toplu ve birbirine benzeyen yüklemeler Spotify'ın spam filtresine takılabilir; hız senin seçimin. AI izi kontrolünden geçmeyen parça
          gönderilmez, yeniden yapılır. Smart Review telif / cover uyarısı verirse durur, taslak sana kalır.
        </p>
      </section>

      <div className="grid lg:grid-cols-2 gap-5 items-start">
        <Kart baslik="RouteNote ve zamanlayıcı" ikon={<CalendarClock size={15} />} id="oto-baglanti" govdeSinif="p-4 md:p-5 flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <button className="dugme" onClick={() => void routenote('ac')}><LogIn size={14} aria-hidden /> RouteNote penceresini aç</button>
            <button className="dugme dugme-hayalet" onClick={() => void routenote('durum')} disabled={rnBakiyor}>
              {rnBakiyor ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <RefreshCcw size={14} aria-hidden />} Giriş var mı?
            </button>
            {rn && <span className={`rozet ${rn === 'GIRIS VAR' ? 'rozet-iyi' : '!text-[var(--uyari)]'}`} role="status">
              {rn === 'GIRIS VAR' ? 'Giriş var' : rn === 'GIRIS YOK' ? 'Giriş yok' : rn === 'CHROME YOK' ? 'Pencere kapalı' : rn}</span>}
          </div>
          <p className="text-xs soluk leading-relaxed">
            Kendi profili olan ayrı bir Chrome penceresi açılır; RouteNote'a bir kez sen giriş yaparsın (CAPTCHA senin). Yükleme sırasında pencere
            açık kalmalı; kapalıysa sistem kendisi açar, giriş düşmüşse durur ve bir sonraki çalışmada kaldığı yerden devam eder.
          </p>
          <div className="cam-ic p-3 flex flex-wrap items-center justify-between gap-3">
            <div className="text-xs">
              <div className="font-medium flex items-center gap-1.5"><Power size={13} aria-hidden className={g.zamanlayici.var ? 'text-[var(--iyi)]' : 'soluk'} />
                Windows zamanlayıcısı: {g.zamanlayici.var ? 'açık' : g.zamanlayici.destek ? 'kapalı' : 'bu sistemde yok'}</div>
              {g.zamanlayici.var && <div className="cok-soluk mt-0.5">Sonraki bakış: {g.zamanlayici.sonraki ?? '-'} · son: {!g.zamanlayici.son || g.zamanlayici.son.includes('1999') ? 'henüz yok' : g.zamanlayici.son}</div>}
            </div>
            {g.zamanlayici.destek && (
              <button className={`dugme dugme-kucuk ${g.zamanlayici.var ? '' : 'dugme-ana'}`} onClick={() => void zamanlayici(!g.zamanlayici.var)}>
                {g.zamanlayici.var ? 'Kapat' : 'Aç (her saat bak)'}
              </button>
            )}
          </div>
          <div>
            <div className="amb-etiket">Sıradaki günler</div>
            {g.siradaki.length ? (
              <ul className="flex flex-wrap gap-1.5">
                {g.siradaki.map((s) => <li key={s.tarih} className="rozet !text-[11px]">{gunYaz(s.tarih)}: {g.profiller[s.profil]?.ad}</li>)}
              </ul>
            ) : <p className="text-xs cok-soluk">Hazır profil yok: aşağıda sanatçı adını, besteciyi gir ve profili aç.</p>}
          </div>
        </Kart>

        <Kart baslik="Genel ayarlar" ikon={<ClipboardList size={15} />} id="oto-genel" govdeSinif="p-4 md:p-5 flex flex-col gap-3">
          <label className="flex flex-col gap-1">
            <span className="amb-etiket !mb-0">Besteci (senin yasal adın, ad soyad)</span>
            <input className="amb-alan" value={a.besteci} onChange={(e) => setA({ ...a, besteci: e.target.value })} autoComplete="name" />
            <span className="text-[11px] cok-soluk">RouteNote'ta Composer ve (C) satırı. Yalnızca bu bilgisayarda, ayarlar.json'da durur (git'e girmez).</span>
          </label>
          <label className="flex flex-col gap-1">
            <span className="amb-etiket !mb-0">Label / (P) satırı (boşsa sanatçı adı)</span>
            <input className="amb-alan" value={a.etiket} onChange={(e) => setA({ ...a, etiket: e.target.value })} />
          </label>
          <div className="flex flex-wrap gap-4">
            <label className="flex items-center gap-2 text-xs">
              <span className="soluk">Profil başına</span>
              <input type="number" min={1} max={30} value={a.aralik} className="amb-alan !h-8 !w-16 tabular-nums"
                onChange={(e) => setA({ ...a, aralik: Math.min(30, Math.max(1, Number(e.target.value) || 1)) })} />
              <span className="soluk">günde bir albüm</span>
            </label>
            <label className="flex items-center gap-2 text-xs">
              <span className="soluk">En erken saat</span>
              <input type="number" min={0} max={23} value={a.saat} className="amb-alan !h-8 !w-16 tabular-nums"
                onChange={(e) => setA({ ...a, saat: Math.min(23, Math.max(0, Number(e.target.value) || 0)) })} />
            </label>
          </div>
          <label className="flex items-start gap-2 text-xs cursor-pointer">
            <input type="checkbox" checked={a.gonder} onChange={(e) => setA({ ...a, gonder: e.target.checked })} className="accent-[var(--vurgu-koyu)] w-4 h-4 mt-0.5" />
            <span>Distribute'a sistem bassın (Premium Distribution; gönderildikten sonra yayın değiştirilemez). Kapalıyken albüm RouteNote'ta taslak kalır.</span>
          </label>
        </Kart>
      </div>

      <div className="grid lg:grid-cols-3 gap-5 items-start">
        {Object.entries(g.profiller).map(([k, p]) => {
          const pa = a.profiller[k];
          const son = g.albumler.find((x) => x.profil === k);
          return (
            <Kart key={k} baslik={p.ad} id={`oto-${k}`} govdeSinif="p-4 flex flex-col gap-3"
              sag={<span className={`rozet !text-[11px] ${p.eksik.length ? '' : 'rozet-iyi'}`}>{p.eksik.length ? p.eksik.join(', ') : 'hazır'}</span>}>
              <label className="flex items-center gap-2 text-xs cursor-pointer">
                <input type="checkbox" checked={pa.aktif} onChange={(e) => profilAyar(k, { aktif: e.target.checked })} className="accent-[var(--vurgu-koyu)] w-4 h-4" />
                Bu profil otomatik yayınlasın
              </label>
              <label className="flex flex-col gap-1">
                <span className="amb-etiket !mb-0">RouteNote sanatçı adı</span>
                <input className="amb-alan" value={pa.sanatci} onChange={(e) => profilAyar(k, { sanatci: e.target.value })} />
              </label>
              <label className="flex items-start gap-2 text-[11px] soluk cursor-pointer">
                <input type="checkbox" checked={pa.yeni_profil} onChange={(e) => profilAyar(k, { yeni_profil: e.target.checked })} className="accent-[var(--vurgu-koyu)] w-4 h-4 mt-0.5" />
                RouteNote / Spotify'da bu sanatçının profili yok: ilk albümde yeni profil açılsın (sonra kendiliğinden kapanır)
              </label>
              <dl className="text-[11px] grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
                <dt className="cok-soluk">Tarzlar</dt><dd>{p.dogalar.length ? p.dogalar.join(', ') : p.tarzlar.join(', ')}</dd>
                <dt className="cok-soluk">Parça</dt><dd>{g.parcaSayisi} × {p.dakika[0]}-{p.dakika[1]} dk</dd>
                <dt className="cok-soluk">Tür</dt><dd>{p.tur.join(' / ')}</dd>
                <dt className="cok-soluk">Playlist</dt><dd>yalnızca Playlist Studio'nun "{p.ad.split(' (')[0]}" sekmesi</dd>
                <dt className="cok-soluk">Son albüm</dt><dd>{son ? `${son.ad} · ${DURUM_AD[son.durum] ?? son.durum}` : 'henüz yok'}</dd>
              </dl>
              <button className="dugme dugme-kucuk self-start" disabled={!!p.eksik.length || g.calisiyor || degisti} onClick={() => void baslat(k)}
                title={degisti ? 'Önce ayarları kaydet' : undefined}>
                <Play size={12} aria-hidden /> Şimdi bir albüm yap ve gönder
              </button>
            </Kart>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button className="dugme dugme-ana" onClick={() => void kaydet()} disabled={!degisti || kaydediliyor}>
          {kaydediliyor ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <Save size={14} aria-hidden />} Ayarları kaydet
        </button>
        <button className="dugme" onClick={() => void baslat()} disabled={g.calisiyor || degisti}>
          {g.calisiyor ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <Play size={14} aria-hidden />}
          {g.calisiyor ? 'Çalışıyor…' : 'Sırası geleni şimdi çalıştır'}
        </button>
        {degisti && <span className="text-xs text-[var(--uyari)]">Kaydedilmemiş değişiklik var</span>}
      </div>

      <Kart baslik="Albümler" ikon={<ClipboardList size={15} />} id="oto-albumler" govdeSinif="p-4 flex flex-col gap-2">
        {g.albumler.length === 0 && <p className="text-xs cok-soluk">Henüz albüm yok.</p>}
        <ul className="flex flex-col gap-2">
          {g.albumler.map((x) => (
            <li key={x.id} className="cam-ic p-3 flex flex-col gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium text-sm">{x.ad}</span>
                <span className="text-xs soluk">{x.sanatci} · {g.profiller[x.profil]?.ad} · {x.tarih}</span>
                <span className={`rozet !text-[11px] ${durumRenk(x.durum)}`}>{DURUM_AD[x.durum] ?? x.durum}</span>
                {x.link && <a href={x.link} target="_blank" rel="noreferrer" className="vurgu text-xs inline-flex items-center gap-1 underline underline-offset-2">RouteNote <ExternalLink size={11} aria-hidden /></a>}
                <span className="flex-1" />
                {(x.durum === 'hata' || x.durum === 'durdu') && (
                  <button className="dugme dugme-kucuk" onClick={() => void yeniden(x.id)} disabled={g.calisiyor}><RefreshCcw size={12} aria-hidden /> Yeniden dene</button>
                )}
                <button className="dugme dugme-hayalet dugme-kucuk" onClick={() => setAcik(acik === x.id ? null : x.id)} aria-expanded={acik === x.id}>
                  {acik === x.id ? 'Günlüğü gizle' : 'Günlük'}
                </button>
              </div>
              {x.mesaj && <p className={`text-xs ${x.durum === 'hata' || x.durum === 'durdu' ? 'text-[var(--uyari)]' : 'soluk'} flex gap-1.5`}>
                {(x.durum === 'hata' || x.durum === 'durdu') && <CircleAlert size={13} className="shrink-0 mt-0.5" aria-hidden />}{x.mesaj}</p>}
              <ol className="text-[11px] soluk grid sm:grid-cols-2 gap-x-4 gap-y-0.5">
                {x.parcalar.map((p, i) => (
                  <li key={i} className="truncate">{i + 1}. {p.baslik ?? <span className="cok-soluk">{p.doga ?? p.tarz} · bekliyor</span>} <span className="cok-soluk">· {p.dakika} dk</span></li>
                ))}
              </ol>
              {acik === x.id && (
                <pre className="text-[10.5px] leading-snug max-h-72 overflow-auto cam-ic p-2 whitespace-pre-wrap" aria-label="Albüm günlüğü">{log.join('\n') || 'Günlük boş'}</pre>
              )}
            </li>
          ))}
        </ul>
      </Kart>
    </div>
  );
}
