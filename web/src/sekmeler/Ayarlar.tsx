import { GOMULU } from '../gomulu';
import React, { useEffect, useState } from 'react';
import {
  Plug, LogIn, LogOut, Copy, Loader2, HardDrive, CircleCheck, CircleDashed, Archive, ShieldCheck, ExternalLink, FolderOpen,
} from 'lucide-react';
import { useVeri } from '../baglam';
import type { SpotifyDurum, Sistem } from '../ortak/api';
import { api } from '../ortak/api';
import { Kart } from '../ortak/bilesenler';
import { KURAL_METNI } from '../ortak/veri';

// Ayarlar: the Spotify connection (your own app's Client ID -- not a secret, PKCE has none -- and the sign-in), the
// machine (library, folders, plugins: `python -m ambient durum`), what to back up.

function Satir({ ad, deger, iyi }: { ad: string; deger: React.ReactNode; iyi?: boolean }) {
  return (
    <div className="flex items-start gap-3 py-2 border-b border-white/5 last:border-0">
      <span className="mt-0.5 shrink-0" aria-hidden>
        {iyi === undefined ? <FolderOpen size={14} className="cok-soluk" /> : iyi ? <CircleCheck size={14} className="text-[var(--iyi)]" /> : <CircleDashed size={14} className="cok-soluk" />}
      </span>
      <span className="text-xs soluk w-36 shrink-0">{ad}</span>
      <span className="text-xs min-w-0 break-all">{deger}</span>
    </div>
  );
}

export function Ayarlar() {
  const { spotify, spotifyYenile, bildir, sorgu, git } = useVeri();
  const [cid, setCid] = useState('');
  const [kaydediliyor, setKaydediliyor] = useState(false);
  const [sistem, setSistem] = useState<Sistem | null>(null);
  const [baglaniyor, setBaglaniyor] = useState(false);

  useEffect(() => { setCid(spotify?.clientId ?? ''); }, [spotify?.clientId]);
  useEffect(() => { void api<Sistem>('/api/ambient/durum').then((r) => { if (r.ok) setSistem(r.veri); }); }, []);
  useEffect(() => {                                                       // back from Spotify's sign-in page
    const s = sorgu.get('spotify');
    if (!s) return;
    if (s === 'bagli') bildir('Spotify hesabın bağlandı', 'iyi');
    else bildir(sorgu.get('mesaj') ?? 'Spotify girişi başarısız', 'hata');
    void spotifyYenile();
    git('ayarlar');                                                       // the query read once, then dropped
  }, [sorgu, bildir, spotifyYenile, git]);

  const kaydet = async (e: React.FormEvent) => {
    e.preventDefault();
    setKaydediliyor(true);
    const r = await api<SpotifyDurum>('/api/ambient/spotify/clientid', { clientId: cid.trim() });
    setKaydediliyor(false);
    if (r.ok) { bildir('Client ID kaydedildi (ayarlar.json)', 'iyi'); void spotifyYenile(); }
    else bildir(r.veri.error ?? 'Kaydedilemedi', 'hata');
  };
  const baglan = async () => {
    setBaglaniyor(true);
    const r = await api<{ url: string }>('/api/ambient/spotify/giris?json=1');
    if (r.ok && GOMULU) {                                                   // Spotify's page does not open in a frame: its own window
      window.open(r.veri.url, '_blank', 'noopener');
      bildir('Spotify penceresi açıldı: orada izin ver, sonra buraya dön', 'bilgi');
      const son = Date.now() + 180000;
      const bak = window.setInterval(async () => {
        const d = await api<SpotifyDurum>('/api/ambient/spotify/durum');
        if ((d.ok && d.veri.bagli) || Date.now() > son) {
          window.clearInterval(bak);
          setBaglaniyor(false);
          if (d.ok && d.veri.bagli) { bildir('Spotify bağlandı', 'iyi'); void spotifyYenile(); }
        }
      }, 3000);
    } else if (r.ok) window.location.href = r.veri.url;
    else { setBaglaniyor(false); bildir(r.veri.error ?? 'Bağlanılamadı', 'hata'); }
  };
  const cikis = async () => {
    await api('/api/ambient/spotify/cikis', {});
    void spotifyYenile();
    bildir('Spotify bağlantısı kesildi; token bu bilgisayardan silindi', 'bilgi');
  };
  const kopyala = async (metin: string) => {
    try { await navigator.clipboard.writeText(metin); bildir('Kopyalandı', 'iyi'); } catch { bildir('Kopyalanamadı: elle seç', 'hata'); }
  };
  const ru = spotify?.redirectUri ?? 'http://127.0.0.1:8765/spotify/callback';
  const yerelAdres = window.location.hostname === '127.0.0.1';

  return (
    <div className="grid lg:grid-cols-2 gap-5 items-start">
      <Kart baslik="Spotify" ikon={<Plug size={15} />} id="spotify" className="lg:row-span-2" govdeSinif="p-5 flex flex-col gap-5"
        sag={<span className={`rozet ${spotify?.bagli ? 'rozet-iyi' : ''}`}>{spotify?.bagli ? 'Bağlı' : 'Bağlı değil'}</span>}>
        {spotify?.bagli ? (
          <div className="cam-ic p-4 flex items-center justify-between gap-3">
            <div className="min-w-0">
              <div className="text-sm font-medium truncate">{spotify.kullanici?.ad ?? 'Spotify hesabı'}</div>
              <div className="text-xs cok-soluk">Playlist Studio yalnız bu hesapta, senin listelerini oluşturur.</div>
            </div>
            <button className="dugme dugme-kucuk" onClick={() => void cikis()}><LogOut size={12} aria-hidden /> Bağlantıyı kes</button>
          </div>
        ) : (
          <ol className="flex flex-col gap-3 text-xs soluk leading-relaxed list-decimal pl-4 marker:text-[var(--vurgu)]">
            <li>
              <a href="https://developer.spotify.com/dashboard" target="_blank" rel="noreferrer" className="vurgu underline underline-offset-2 inline-flex items-center gap-1">
                developer.spotify.com/dashboard <ExternalLink size={10} aria-hidden /></a>'da bir uygulama oluştur; API olarak <strong className="text-[var(--yazi)]">Web API</strong>'yi seç.
            </li>
            <li>
              Redirect URI olarak tam olarak şunu ekle (<strong className="text-[var(--yazi)]">localhost değil</strong>, 127.0.0.1):
              <span className="mt-1.5 flex items-center gap-2">
                <code className="cam-ic px-2 py-1 text-[11px] text-[var(--yazi)] break-all">{ru}</code>
                <button className="dugme dugme-kucuk dugme-ikon shrink-0" onClick={() => void kopyala(ru)} aria-label="Redirect URI'yi kopyala"><Copy size={12} /></button>
              </span>
            </li>
            <li>Uygulama Geliştirme Modu'nda kalır: sahibinin <strong className="text-[var(--yazi)]">Premium</strong> hesabı olmalı; en çok 5 kullanıcı. Kendi hesabının e-postasını User Management'a ekle.</li>
            <li>Client ID'yi aşağıya yapıştırıp kaydet, sonra Bağlan. (Client secret gerekmez, sorulmaz: giriş PKCE ile.)</li>
          </ol>
        )}
        <form onSubmit={kaydet} className="flex flex-col gap-2">
          <label htmlFor="cid" className="amb-etiket !mb-0">Client ID</label>
          <div className="flex gap-2">
            <input id="cid" value={cid} onChange={(e) => setCid(e.target.value)} placeholder="32 karakter" className="amb-alan font-mono !text-[12px]"
              spellCheck={false} autoComplete="off" maxLength={64} />
            <button className="dugme shrink-0" disabled={kaydediliyor || cid.trim() === (spotify?.clientId ?? '')}>
              {kaydediliyor ? <Loader2 size={13} className="animate-spin" aria-hidden /> : null} Kaydet
            </button>
          </div>
          <p className="text-[11px] cok-soluk">ayarlar.json'a yazılır (git dışı). SPOTIFY_CLIENT_ID ortam değişkeni varsa o geçerlidir.</p>
        </form>
        {!spotify?.bagli && (
          <button className="dugme dugme-ana h-11" onClick={() => void baglan()} disabled={!spotify?.clientId || baglaniyor}>
            {baglaniyor ? <Loader2 size={15} className="animate-spin" aria-hidden /> : <LogIn size={15} aria-hidden />} Spotify'a bağlan
          </button>
        )}
        {!yerelAdres && (
          <p className="text-[11px] text-[var(--uyari)]">Bu sayfayı {window.location.host} adresinden açtın; Spotify seni 127.0.0.1'e geri gönderir. Aynı yerde kalmak için sayfayı http://127.0.0.1:{window.location.port || '8765'} ile aç.</p>
        )}
        <div className="text-[11px] cok-soluk leading-relaxed border-t border-white/5 pt-4 flex flex-col gap-1">
          <span>İzinler: {spotify?.kapsamlar ?? 'playlist-modify-public playlist-modify-private ugc-image-upload'} (liste oluşturma ve kapak yükleme; dinleme geçmişin okunmaz).</span>
          <span>Token yalnız bu bilgisayarda: .gecici/spotify.json (git dışı). Bağlantıyı kesince silinir.</span>
        </div>
      </Kart>

      <Kart baslik="Klasörler ve eklentiler" ikon={<HardDrive size={15} />} id="sistem">
        {!sistem ? <p className="text-sm soluk">Yükleniyor…</p> : (
          <div className="flex flex-col">
            <Satir ad="Enstrüman kütüphanesi" iyi={sistem.kutuphane.hazir}
              deger={<>{sistem.kutuphane.hazir ? 'hazır' : 'eksik: python -m ambient kutuphane'} <span className="cok-soluk">· {sistem.kutuphane.setler.length} set · {sistem.kutuphane.yol}</span></>} />
            <Satir ad="Çıktı klasörü" deger={sistem.cikti} />
            <Satir ad="Yayın paketleri" deger={sistem.paket} />
            {sistem.eklentiler.map((e) => (
              <Satir key={e.ad} ad={e.ad} iyi={!!e.yol} deger={e.yol ? 'var' : 'yok → dahili eşdeğeri'} />
            ))}
            <Satir ad="Vital presetleri" iyi={sistem.vital.var} deger={sistem.vital.var ? sistem.vital.yol : 'yok → dahili pad'} />
            <Satir ad="FL Studio davulları" iyi={!!sistem.flDavul} deger={sistem.flDavul ?? 'yok → sentezlenmiş lo-fi davul'} />
            <Satir ad="ffmpeg" iyi={!!sistem.ffmpeg} deger={sistem.ffmpeg ?? 'yok (mp3 ve yayın paketi için gerekli)'} />
            {sistem.eklentisiz && <Satir ad="AMBIENT_EKLENTISIZ" iyi={false} deger="açık: bütün eklentiler dahili eşdeğerleriyle" />}
          </div>
        )}
      </Kart>

      <Kart baslik="Yedekleme" ikon={<Archive size={15} />} id="yedek" govdeSinif="p-5 text-xs soluk leading-relaxed flex flex-col gap-2">
        <p><strong className="text-[var(--yazi)]">Çıktı klasörünü</strong> yedekle: parçalar (wav, mp3), tarifleri (json: tohum, tarz, ölçümler) ve
          <code className="mx-1 text-[var(--yazi)]">_yayin.json</code>(hangi parça paketlendi, yüklendi, Spotify linki). Bir parçayı tarifinden yeniden üretebilirsin (aynı tohum, aynı nota).</p>
        <p>Depo kökündeki <code className="text-[var(--yazi)]">ayarlar.json</code> klasör yollarını ve Client ID'yi tutar. <code className="text-[var(--yazi)]">.gecici/spotify.json</code>'u
          yedekleme ve paylaşma: o senin oturumun; gerekirse yeniden bağlanırsın.</p>
        <p>Yayın paketleri klasörü RouteNote'a yüklediklerinin kopyasıdır.</p>
      </Kart>

      <Kart baslik="Kurallar" ikon={<ShieldCheck size={15} />} id="kurallar" className="lg:col-span-2" govdeSinif="p-5 text-xs soluk leading-relaxed flex flex-col gap-2">
        <p className="text-[var(--yazi)]">{KURAL_METNI}</p>
        <p>Yayın paketindeki yapay zekâ beyanı parçanın gerçek içeriğini söyler: üretken model yok; kural tabanlı beste + gerçek enstrüman kayıtları,
          gürültü parçalarında kodla sentezlenmiş gürültü. Playlist adları betimleyicidir: marka, "official", başka sanatçının adı ya da kanıtlanamaz iddia kullanılmaz.</p>
      </Kart>
    </div>
  );
}
