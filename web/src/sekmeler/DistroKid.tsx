import React, { useCallback, useEffect, useState } from 'react';
import {
  CalendarClock, LogIn, Play, Loader2, ExternalLink, RefreshCcw, ClipboardList, CircleAlert, Save, Power, CircleCheck, Circle,
  FileSearch, Signature, Disc3,
} from 'lucide-react';
import { useVeri } from '../baglam';
import { api } from '../ortak/api';
import { Kart } from '../ortak/bilesenler';

// DistroKid: ambient albums of 10-15 new pieces under one artist, made, packed, typed into DistroKid's form and sent
// (ambient/distrokid_yayin.py). Its own line beside "Otomatik yayın" (RouteNote). Three things are yours, once: the
// login, the form read on your account, and the statements DistroKid asks for in your name.

interface DkAyar {
  aktif: boolean; sanatci: string; yeni_profil: boolean; spotify_id: string; besteci: string; etiket: string;
  aralik: number; saat: number; gonder: boolean; parca_min: number; parca_max: number;
  profiller: Record<string, string>;
}
interface DkForm {
  tarih: string; tamam: boolean | null; eksik: string[] | null; notlar: string[] | null; sanatcilar: string[] | null;
  bilgi: Record<string, string | null> | null; etiket_serbest: boolean | null; ekstra: string[] | null; magaza: number | null;
  profiller: Record<string, { deger: string; metin: string }[]> | null;
}
interface Beyan { id: string; metin: string; onayli: boolean }
interface DkAlbum {
  id: string; ad: string; sanatci: string; tarih: string; durum: string; mesaj: string; link: string | null; deneme: number;
  belirsiz: boolean | null; paket: string | null; gonderildi: string | null; guncelleme: string;
  parcalar: { no: number | null; baslik: string | null; tarz: string; dakika: number }[];
}
interface Zamanlayici { var: boolean; destek: boolean; sonraki?: string; son?: string; durum?: string }
interface Gorunum {
  ayar: DkAyar; eksik: string[]; form: DkForm | null; beyanlar: Beyan[]; tarzlar: string[]; dakika: number[];
  albumler: DkAlbum[]; siradaki: string[]; calisiyor: boolean; zamanlayici: Zamanlayici;
}

const U = '/api/ambient/distrokid';
const DURUM_AD: Record<string, string> = {
  uretiliyor: 'Parçalar yapılıyor', paketlendi: 'Paketlendi', yukleniyor: 'DistroKid\'e gönderiliyor', durdu: 'Durdu', hata: 'Hata',
  taslak: 'Form dolu, Done sende', gonderildi: 'Gönderildi', iptal: 'Vazgeçildi',
};
const takildi = (d: string) => d === 'hata' || d === 'durdu';
const durumRenk = (d: string) => (d === 'gonderildi' ? 'rozet-iyi' : takildi(d) ? '!text-[var(--uyari)]' : '');
const gunYaz = (s: string) => new Date(`${s}T12:00:00`).toLocaleDateString('tr-TR', { weekday: 'short', day: 'numeric', month: 'short' });

function Adim({ tamam, children }: { tamam: boolean; children: React.ReactNode }) {
  const Ikon = tamam ? CircleCheck : Circle;
  return (
    <li className="flex items-start gap-2 text-xs leading-relaxed">
      <Ikon size={14} className={`shrink-0 mt-0.5 ${tamam ? 'text-[var(--iyi)]' : 'cok-soluk'}`} aria-hidden />
      <span className={tamam ? 'soluk' : ''}><span className="sr-only">{tamam ? 'Tamam: ' : 'Yapılacak: '}</span>{children}</span>
    </li>
  );
}

export function DistroKid() {
  const { bildir } = useVeri();
  const [g, setG] = useState<Gorunum | null>(null);
  const [a, setA] = useState<DkAyar | null>(null);
  const [mesgul, setMesgul] = useState<string | null>(null);
  const [giris, setGiris] = useState<string | null>(null);
  const [onay, setOnay] = useState<Record<string, boolean>>({});
  const [acik, setAcik] = useState<string | null>(null);
  const [log, setLog] = useState<string[]>([]);

  const yukle = useCallback(async (ayarDa = false) => {
    const r = await api<Gorunum>(U);
    if (!r.ok) return;
    setG(r.veri);
    if (ayarDa) setA(r.veri.ayar);
  }, []);
  useEffect(() => { void yukle(true); }, [yukle]);
  useEffect(() => {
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

  // one call at a time; an answer that is the whole view replaces it
  const cagir = async (ad: string, uc: string, govde: unknown, iyi?: string) => {
    setMesgul(ad);
    const r = await api<Gorunum & { error?: string }>(`${U}/${uc}`, govde);
    setMesgul(null);
    if (!r.ok) { bildir(r.veri.error ?? 'Olmadı', 'hata'); return null; }
    if (r.veri.ayar) setG(r.veri);
    if (iyi) bildir(iyi, 'iyi');
    return r.veri;
  };
  const kaydet = async () => { const v = await cagir('kaydet', 'ayar', a, 'DistroKid ayarları kaydedildi'); if (v) setA(v.ayar); };
  const pencereAc = async () => { if (await cagir('ac', 'pencere', { islem: 'ac' })) bildir('DistroKid penceresi açıldı: giriş yap ve pencereyi açık bırak', 'bilgi'); };
  const girisBak = async () => { const v = await cagir('durum', 'pencere', { islem: 'durum' }) as unknown as { durum: string } | null; if (v) setGiris(v.durum); };
  const formOku = async () => { if (await cagir('oku', 'pencere', { islem: 'oku' }, 'Form okundu, hiçbir şey gönderilmedi')) setGiris('GIRIS VAR'); };
  const beyanOnayla = async () => {
    const secili = Object.fromEntries((g?.beyanlar ?? []).filter((b) => !b.onayli && onay[b.id]).map((b) => [b.id, b.metin]));
    if (await cagir('beyan', 'beyan', { onay: secili }, 'Beyanlar onaylandı')) setOnay({});
  };
  const calistir = async (uc: string, govde: unknown, iyi: string) => {
    if (await cagir('calis', uc, govde, iyi)) window.setTimeout(() => { void yukle(false); }, 1500);
  };
  const zamanlayici = async (ac: boolean) => {
    const v = await cagir('zaman', 'zamanlayici', { acik: ac }, ac ? 'Zamanlayıcı kuruldu' : 'Zamanlayıcı kaldırıldı') as unknown as Zamanlayici | null;
    if (v) setG((x) => (x ? { ...x, zamanlayici: v } : x));
  };

  if (!g || !a) return <div className="cam p-6 text-sm soluk flex items-center gap-2"><Loader2 size={14} className="animate-spin" aria-hidden /> Yükleniyor</div>;
  const degisti = JSON.stringify(a) !== JSON.stringify(g.ayar);
  const bekleyen = g.beyanlar.filter((b) => !b.onayli);
  const engelSimdi = g.eksik.filter((e) => e !== 'kapalı');
  const acikAlbum = g.albumler.find((x) => x.durum !== 'gonderildi' && x.durum !== 'iptal');
  const Don = ({ ad, ikon }: { ad: string; ikon: React.ReactNode }) => (mesgul === ad ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <>{ikon}</>);

  return (
    <div className="flex flex-col gap-5">
      <section className="cam p-4 md:p-5 flex flex-col gap-3" aria-labelledby="dk-nasil">
        <h2 id="dk-nasil" className="text-sm font-semibold">Nasıl çalışır</h2>
        <p className="text-xs soluk leading-relaxed max-w-4xl">
          Sırası gelince {g.ayar.parca_min}-{g.ayar.parca_max} yeni ambient parça yapılır, albüm adı ve kapağı hazırlanır, DistroKid'in yükleme formu
          kendi Chrome pencerende doldurulur. Form baştan sona geri okunup paketle karşılaştırılır, aynıysa {g.ayar.gonder ? 'gönderilir' : 'Done sana bırakılır'}.
          Ücretli eklerin hepsi kapalı tutulur. Aynı albüm iki kez gönderilmez. RouteNote'un sırasından bağımsızdır.
        </p>
        <p className="text-[11px] text-[var(--uyari)] leading-relaxed max-w-4xl">
          DistroKid'in kullanım şartları siteye script ya da robotla erişmeyi yasaklıyor ve hesabı haber vermeden kapatabileceğini söylüyor.
          Otomatik gönderim bu riski taşır; sık yükleme riski büyütür.
        </p>
      </section>

      <div className="grid lg:grid-cols-2 gap-5 items-start">
        <Kart baslik="Kurulum" ikon={<LogIn size={15} />} id="dk-kurulum" govdeSinif="p-4 md:p-5 flex flex-col gap-4">
          <ol className="flex flex-col gap-1.5">
            <Adim tamam={giris === 'GIRIS VAR' || !!g.form}>DistroKid penceresini aç ve bir kez giriş yap (kod ve CAPTCHA senin). Pencere açık kalsın.</Adim>
            <Adim tamam={!!g.ayar.sanatci && !!g.ayar.besteci}>Sanatçı adını ve yasal adını gir, kaydet.</Adim>
            <Adim tamam={!!g.form?.tamam}>Formu oku: alanlar senin hesabında kontrol edilir, hiçbir şey gönderilmez.</Adim>
            <Adim tamam={g.beyanlar.length > 0 && bekleyen.length === 0}>DistroKid'in senin adına istediği beyanları oku ve onayla.</Adim>
            <Adim tamam={g.ayar.aktif && g.zamanlayici.var}>Otomatik yayını ve zamanlayıcıyı aç, ya da albümü elle başlat.</Adim>
          </ol>
          <div className="flex flex-wrap items-center gap-2">
            <button className="dugme" onClick={() => void pencereAc()} disabled={!!mesgul}><Don ad="ac" ikon={<LogIn size={14} aria-hidden />} /> DistroKid penceresini aç</button>
            <button className="dugme dugme-hayalet" onClick={() => void girisBak()} disabled={!!mesgul}><Don ad="durum" ikon={<RefreshCcw size={14} aria-hidden />} /> Giriş var mı?</button>
            <button className="dugme" onClick={() => void formOku()} disabled={!!mesgul || g.calisiyor || degisti || !g.ayar.sanatci}
              title={degisti ? 'Önce ayarları kaydet' : !g.ayar.sanatci ? 'Önce sanatçı adını gir ve kaydet' : undefined}>
              <Don ad="oku" ikon={<FileSearch size={14} aria-hidden />} /> Formu oku
            </button>
            {giris && <span className={`rozet ${giris === 'GIRIS VAR' ? 'rozet-iyi' : '!text-[var(--uyari)]'}`} role="status">
              {giris === 'GIRIS VAR' ? 'Giriş var' : giris === 'GIRIS YOK' ? 'Giriş yok' : giris === 'CHROME YOK' ? 'Pencere kapalı' : giris}</span>}
          </div>
          {g.form && (
            <div className="cam-ic p-3 text-[11px] flex flex-col gap-1">
              <div className="font-medium text-xs">{g.form.tamam ? 'Form okundu: bütün alanlar yerinde' : 'Form okundu: bulunamayan alan var'}
                <span className="cok-soluk font-normal"> · {g.form.tarih.replace('T', ' ')}</span></div>
              {(g.form.eksik ?? []).map((e) => <p key={e} className="text-[var(--uyari)]">{e}</p>)}
              {g.form.bilgi && <p className="soluk">Dil: {g.form.bilgi.dil ?? '-'} · Tür: {[g.form.bilgi.tur1, g.form.bilgi.alt1, g.form.bilgi.tur2].filter(Boolean).join(' / ')} · Mağaza: {g.form.magaza ?? '-'}</p>}
              {!!g.form.sanatcilar?.length && <p className="soluk">Hesaptaki sanatçı: {g.form.sanatcilar.join(', ')}</p>}
              {g.form.etiket_serbest === false && <p className="soluk">Planın plak şirketi adını değiştirmeye izin vermiyor.</p>}
              {(g.form.notlar ?? []).map((n) => <p key={n} className="soluk">{n}</p>)}
            </div>
          )}
        </Kart>

        <Kart baslik="Ayarlar" ikon={<ClipboardList size={15} />} id="dk-ayar" govdeSinif="p-4 md:p-5 flex flex-col gap-3">
          <label className="flex flex-col gap-1">
            <span className="amb-etiket !mb-0">DistroKid'deki sanatçı adı (birebir)</span>
            <input className="amb-alan" value={a.sanatci} onChange={(e) => setA({ ...a, sanatci: e.target.value })} />
          </label>
          <label className="flex items-start gap-2 text-[11px] soluk cursor-pointer">
            <input type="checkbox" checked={a.yeni_profil} onChange={(e) => setA({ ...a, yeni_profil: e.target.checked, spotify_id: e.target.checked ? '' : a.spotify_id })} className="accent-[var(--vurgu-koyu)] w-4 h-4 mt-0.5" />
            Bu sanatçının Spotify'da profili yok: ilk albümde yeni profil açılsın (sonra kendiliğinden kapanır)
          </label>
          {!a.yeni_profil && (
            <label className="flex flex-col gap-1">
              <span className="amb-etiket !mb-0">Spotify sanatçı linki (aynı adda birden çok sanatçı varsa)</span>
              <input className="amb-alan" value={a.spotify_id} placeholder="https://open.spotify.com/artist/..." onChange={(e) => setA({ ...a, spotify_id: e.target.value })} />
            </label>
          )}
          {Object.entries(g.form?.profiller ?? {}).map(([magaza, sayfalar]) => (
            <label key={magaza} className="flex flex-col gap-1">
              <span className="amb-etiket !mb-0">{magaza}: bu adda birden çok sanatçı var, hangisi senin?</span>
              <select className="amb-alan" value={a.profiller[magaza] ?? ''} onChange={(e) => setA({ ...a, profiller: { ...a.profiller, [magaza]: e.target.value } })}>
                <option value="">Seçilmedi (sistem durur ve sorar)</option>
                <option value="new">Hiçbiri: yeni profil açılsın</option>
                <option value="yok">Albüm {magaza}'e gitmesin</option>
                {sayfalar.filter((x) => x.deger !== 'new').map((x) => <option key={x.deger} value={x.deger}>{x.metin} ({x.deger})</option>)}
              </select>
            </label>
          ))}
          <label className="flex flex-col gap-1">
            <span className="amb-etiket !mb-0">Besteci (senin yasal adın, ad soyad)</span>
            <input className="amb-alan" value={a.besteci} onChange={(e) => setA({ ...a, besteci: e.target.value })} autoComplete="name" />
            <span className="text-[11px] cok-soluk">DistroKid'de "Songwriter real name". Gerçek yasal ad olmalı. Yalnızca bu bilgisayarda, ayarlar.json'da durur.</span>
          </label>
          <label className="flex flex-col gap-1">
            <span className="amb-etiket !mb-0">Plak şirketi adı (boşsa sanatçı adı; planın izin veriyorsa)</span>
            <input className="amb-alan" value={a.etiket} onChange={(e) => setA({ ...a, etiket: e.target.value })} />
          </label>
          <div className="flex flex-wrap gap-4">
            <div className="flex items-center gap-2 text-xs">
              <span className="soluk">Albümde</span>
              <input type="number" min={10} max={15} value={a.parca_min} aria-label="En az parça" className="amb-alan !h-8 !w-16 tabular-nums"
                onChange={(e) => setA({ ...a, parca_min: Math.min(15, Math.max(1, Number(e.target.value) || 10)) })} />
              <span className="soluk">-</span>
              <input type="number" min={10} max={15} value={a.parca_max} aria-label="En çok parça" className="amb-alan !h-8 !w-16 tabular-nums"
                onChange={(e) => setA({ ...a, parca_max: Math.min(15, Math.max(1, Number(e.target.value) || 15)) })} />
              <span className="soluk">parça</span>
            </div>
            <label className="flex items-center gap-2 text-xs">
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
            <span>Done'a sistem bassın. Kapalıyken form dolu bekler, sen kontrol edip basarsın.</span>
          </label>
          <label className="flex items-start gap-2 text-xs cursor-pointer">
            <input type="checkbox" checked={a.aktif} onChange={(e) => setA({ ...a, aktif: e.target.checked })} className="accent-[var(--vurgu-koyu)] w-4 h-4 mt-0.5" />
            <span>Sırası gelince kendiliğinden yayınlasın</span>
          </label>
          <div className="flex items-center gap-2">
            <button className="dugme dugme-ana" onClick={() => void kaydet()} disabled={!degisti || !!mesgul}><Don ad="kaydet" ikon={<Save size={14} aria-hidden />} /> Ayarları kaydet</button>
            {degisti && <span className="text-xs text-[var(--uyari)]">Kaydedilmemiş değişiklik var</span>}
          </div>
        </Kart>
      </div>

      {g.beyanlar.length > 0 && (
        <Kart baslik="DistroKid'in senin adına istediği beyanlar" ikon={<Signature size={15} />} id="dk-beyan" govdeSinif="p-4 md:p-5 flex flex-col gap-3"
          sag={<span className={`rozet !text-[11px] ${bekleyen.length ? '!text-[var(--uyari)]' : 'rozet-iyi'}`}>{bekleyen.length ? `${bekleyen.length} onay bekliyor` : 'hepsi onaylı'}</span>}>
          <p className="text-xs soluk leading-relaxed">
            Bunlar senin verdiğin sözler. Yalnızca doğru olanları onayla; sistem her albümde onayladıklarını işaretler. DistroKid metni değiştirirse durur ve yeniden sorar.
          </p>
          <ul className="flex flex-col gap-2">
            {g.beyanlar.map((b) => (
              <li key={b.id} className="cam-ic p-3">
                <label className="flex items-start gap-2 text-xs leading-relaxed cursor-pointer">
                  <input type="checkbox" checked={b.onayli || !!onay[b.id]} disabled={b.onayli || !b.metin} onChange={(e) => setOnay({ ...onay, [b.id]: e.target.checked })}
                    className="accent-[var(--vurgu-koyu)] w-4 h-4 mt-0.5" />
                  <span lang={b.metin ? 'en' : undefined}>{b.metin || `Metni okunamadı (${b.id}): DistroKid penceresinde bak`}</span>
                </label>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap gap-2">
            {bekleyen.length > 0 && <button className="dugme dugme-ana" onClick={() => void beyanOnayla()} disabled={!!mesgul || !bekleyen.some((b) => onay[b.id])}>
              <Don ad="beyan" ikon={<Signature size={14} aria-hidden />} /> Okudum, işaretlediklerim doğru</button>}
            {g.beyanlar.some((b) => b.onayli) && <button className="dugme dugme-hayalet" onClick={() => void cagir('beyan', 'beyan', { geri: true }, 'Onaylar geri alındı')} disabled={!!mesgul}>Onayları geri al</button>}
          </div>
        </Kart>
      )}

      <Kart baslik="Çalıştır" ikon={<CalendarClock size={15} />} id="dk-calis" govdeSinif="p-4 md:p-5 flex flex-col gap-3"
        sag={<span className={`rozet !text-[11px] ${g.eksik.length ? '' : 'rozet-iyi'}`}>{g.eksik.length ? g.eksik.join(', ') : 'hazır'}</span>}>
        <div className="flex flex-wrap items-center gap-2">
          <button className="dugme dugme-ana" disabled={!!mesgul || g.calisiyor || degisti || engelSimdi.length > 0}
            title={degisti ? 'Önce ayarları kaydet' : engelSimdi.length ? engelSimdi.join(', ') : undefined}
            onClick={() => void calistir('baslat', { simdi: true }, acikAlbum ? `${acikAlbum.ad} kaldığı yerden sürüyor` : 'Albüm başladı: önce parçalar yapılıyor')}>
            {g.calisiyor ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <Play size={14} aria-hidden />}
            {g.calisiyor ? 'Çalışıyor…' : acikAlbum ? 'Yarım albümü sürdür' : g.ayar.gonder ? 'Şimdi bir albüm yap ve gönder' : 'Şimdi bir albüm yap, formu doldur'}
          </button>
          {g.zamanlayici.destek && (
            <button className="dugme" onClick={() => void zamanlayici(!g.zamanlayici.var)} disabled={!!mesgul}>
              <Power size={14} aria-hidden className={g.zamanlayici.var ? 'text-[var(--iyi)]' : 'soluk'} /> Zamanlayıcı: {g.zamanlayici.var ? 'açık, kapat' : 'kapalı, aç'}
            </button>
          )}
        </div>
        {g.zamanlayici.var && <p className="text-[11px] cok-soluk">Her saat bakar. Sonraki bakış: {g.zamanlayici.sonraki ?? '-'} · son: {!g.zamanlayici.son || g.zamanlayici.son.includes('1999') ? 'henüz yok' : g.zamanlayici.son}</p>}
        {g.ayar.aktif && g.siradaki.length > 0 && (
          <ul className="flex flex-wrap gap-1.5" aria-label="Sıradaki günler">{g.siradaki.map((d) => <li key={d} className="rozet !text-[11px]">{gunYaz(d)}</li>)}</ul>
        )}
        <p className="text-[11px] cok-soluk">Tarzlar: {g.tarzlar.join(', ')} · parça {g.dakika[0]}-{g.dakika[1]} dk</p>
      </Kart>

      <Kart baslik="Albümler" ikon={<Disc3 size={15} />} id="dk-albumler" govdeSinif="p-4 flex flex-col gap-2">
        {g.albumler.length === 0 && <p className="text-xs cok-soluk">Henüz albüm yok.</p>}
        <ul className="flex flex-col gap-2">
          {g.albumler.map((x) => (
            <li key={x.id} className="cam-ic p-3 flex flex-col gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium text-sm">{x.ad}</span>
                <span className="text-xs soluk">{x.sanatci} · {x.parcalar.length} parça · {x.tarih}</span>
                <span className={`rozet !text-[11px] ${durumRenk(x.durum)}`}>{DURUM_AD[x.durum] ?? x.durum}</span>
                {x.link && <a href={x.link} target="_blank" rel="noreferrer" className="vurgu text-xs inline-flex items-center gap-1 underline underline-offset-2">DistroKid <ExternalLink size={11} aria-hidden /></a>}
                <span className="flex-1" />
                {takildi(x.durum) && <button className="dugme dugme-kucuk" disabled={!!mesgul || g.calisiyor}
                  onClick={() => void calistir('yeniden', { id: x.id }, x.belirsiz ? 'My Music\'e yeniden bakılıyor' : 'Yeniden deneniyor')}><RefreshCcw size={12} aria-hidden /> {x.belirsiz ? 'Yeniden bak' : 'Yeniden dene'}</button>}
                {(x.belirsiz || x.durum === 'taslak') && <button className="dugme dugme-kucuk" disabled={!!mesgul || g.calisiyor}
                  onClick={() => { if (window.confirm(`"${x.ad}" DistroKid'de My Music'te gerçekten yok mu? Varsa iki kez yayınlanır.`)) void calistir('yeniden', { id: x.id, bastan: true }, 'Form yeniden dolduruluyor'); }}>
                  {x.belirsiz ? 'Gitmemiş, yeniden gönder' : 'Formu yeniden doldur'}</button>}
                {x.durum !== 'gonderildi' && x.durum !== 'iptal' && <button className="dugme dugme-hayalet dugme-kucuk" disabled={!!mesgul || g.calisiyor}
                  onClick={() => { if (window.confirm(`"${x.ad}" gönderilmesin mi? Parçalar Kütüphane'de kalır.`)) void cagir('vazgec', 'vazgec', { id: x.id }, 'Albümden vazgeçildi'); }}>Vazgeç</button>}
                <button className="dugme dugme-hayalet dugme-kucuk" onClick={() => { setLog([]); setAcik(acik === x.id ? null : x.id); }} aria-expanded={acik === x.id}>
                  {acik === x.id ? 'Günlüğü gizle' : 'Günlük'}
                </button>
              </div>
              {x.mesaj && <p className={`text-xs ${takildi(x.durum) ? 'text-[var(--uyari)]' : 'soluk'} flex gap-1.5`}>
                {takildi(x.durum) && <CircleAlert size={13} className="shrink-0 mt-0.5" aria-hidden />}{x.mesaj}</p>}
              <ol className="text-[11px] soluk grid sm:grid-cols-2 gap-x-4 gap-y-0.5">
                {x.parcalar.map((p, i) => (
                  <li key={i} className="truncate">{i + 1}. {p.baslik ?? <span className="cok-soluk">{p.tarz} · bekliyor</span>} <span className="cok-soluk">· {p.dakika} dk</span></li>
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
