import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { Is, Parca, SpotifyDurum, Yayin } from './ortak/api';
import { api } from './ortak/api';

// What every tab reads: the jobs, the finished pieces, their release states, the Spotify connection; and what every
// tab can do: start / stop a piece, play one, show a message, go to another tab. Polled from the local server (every
// 3 s while a piece is being made, 20 s otherwise).

export type SekmeK = 'panel' | 'atolye' | 'kutuphane' | 'studio' | 'yayin' | 'otomatik' | 'distrokid' | 'ayarlar';
export const SEKMELER: SekmeK[] = ['panel', 'atolye', 'kutuphane', 'studio', 'yayin', 'otomatik', 'distrokid', 'ayarlar'];

export interface Bildirim { id: number; mesaj: string; tur: 'iyi' | 'hata' | 'bilgi' }
export interface Calan { dosya: string; baslik: string; no: number; sure?: number }

interface Veri {
  isler: Is[]; parcalar: Parca[]; yayin: Yayin | null; spotify: SpotifyDurum | null; calisan?: Is; simdi: number;
  yuklendi: boolean;
  yenile: () => Promise<void>; yayinYenile: () => Promise<void>; spotifyYenile: () => Promise<void>;
  uret: (govde: Record<string, unknown>) => Promise<string | null>; durdur: (id: string) => Promise<void>;
  bildir: (mesaj: string, tur?: Bildirim['tur']) => void; bildirimler: Bildirim[]; kapat: (id: number) => void;
  calan: Calan | null; oynat: (p: Parca) => void; durdurCal: () => void;
  sekme: SekmeK; sorgu: URLSearchParams; git: (s: SekmeK, sorgu?: string) => void;
}

const Baglam = createContext<Veri | null>(null);
export const useVeri = () => {
  const v = useContext(Baglam);
  if (!v) throw new Error('VeriSaglayici yok');
  return v;
};

function hashOku(): { sekme: SekmeK; sorgu: URLSearchParams } {
  const h = window.location.hash.replace(/^#\/?/, '');
  const [yol, q] = h.split('?');
  const sekme = (SEKMELER as string[]).includes(yol) ? (yol as SekmeK) : 'panel';
  return { sekme, sorgu: new URLSearchParams(q ?? '') };
}

export function VeriSaglayici({ children }: { children: React.ReactNode }) {
  const [isler, setIsler] = useState<Is[]>([]);
  const [parcalar, setParcalar] = useState<Parca[]>([]);
  const [yayin, setYayin] = useState<Yayin | null>(null);
  const [spotify, setSpotify] = useState<SpotifyDurum | null>(null);
  const [yuklendi, setYuklendi] = useState(false);
  const [simdi, setSimdi] = useState(Date.now());
  const [bildirimler, setBildirimler] = useState<Bildirim[]>([]);
  const [calan, setCalan] = useState<Calan | null>(null);
  const [yer, setYer] = useState(hashOku);

  const bildir = useCallback((mesaj: string, tur: Bildirim['tur'] = 'bilgi') => {
    const id = Date.now() + Math.random();
    setBildirimler((b) => [...b.slice(-3), { id, mesaj, tur }]);
    window.setTimeout(() => setBildirimler((b) => b.filter((x) => x.id !== id)), tur === 'hata' ? 9000 : 5000);
  }, []);
  const kapat = useCallback((id: number) => setBildirimler((b) => b.filter((x) => x.id !== id)), []);

  const yayinYenile = useCallback(async () => {
    const r = await api<Yayin>('/api/ambient/yayin');
    if (r.ok) setYayin(r.veri);
  }, []);
  const spotifyYenile = useCallback(async () => {
    const r = await api<SpotifyDurum>('/api/ambient/spotify/durum');
    if (r.ok) setSpotify(r.veri);
  }, []);
  const yenile = useCallback(async () => {
    const [a, b] = await Promise.all([
      api<{ isler: Is[] }>('/api/ambient/isler'), api<{ teslimler: Parca[] }>('/api/ambient/teslimler'),
    ]);
    if (a.ok) setIsler(a.veri.isler ?? []);
    if (b.ok) setParcalar(b.veri.teslimler ?? []);
    setYuklendi(true);
  }, []);

  const calisan = isler.find((j) => j.durum === 'calisiyor');
  const oncekiCalisan = React.useRef<string | undefined>(undefined);

  useEffect(() => { void yenile(); void yayinYenile(); void spotifyYenile(); }, [yenile, yayinYenile, spotifyYenile]);
  useEffect(() => {
    const t = window.setInterval(() => { void yenile(); }, calisan ? 3000 : 20000);
    return () => window.clearInterval(t);
  }, [yenile, calisan]);
  useEffect(() => {
    if (!calisan) return;
    const t = window.setInterval(() => setSimdi(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, [calisan]);
  useEffect(() => {                                                       // a piece finished: the lists catch up
    if (oncekiCalisan.current && !calisan) {
      const j = isler.find((x) => x.id === oncekiCalisan.current);
      if (j?.durum === 'bitti') bildir('Parça hazır: Kütüphane\'de dinleyebilirsin', 'iyi');
      else if (j?.durum === 'hata') bildir('Parça tamamlanamadı (ayrıntı Atölye\'de)', 'hata');
      void yayinYenile();
    }
    oncekiCalisan.current = calisan?.id;
  }, [calisan, isler, bildir, yayinYenile]);
  useEffect(() => {
    const f = () => setYer(hashOku());
    window.addEventListener('hashchange', f);
    return () => window.removeEventListener('hashchange', f);
  }, []);

  const git = useCallback((s: SekmeK, sorgu?: string) => {
    window.location.hash = `#/${s}${sorgu ? `?${sorgu}` : ''}`;
  }, []);

  const uret = useCallback(async (govde: Record<string, unknown>) => {
    const r = await api<{ is: Is }>('/api/ambient/baslat', govde);
    await yenile();
    if (!r.ok) return r.veri.error ?? 'Başlatılamadı';
    bildir('Üretim başladı', 'bilgi');
    return null;
  }, [yenile, bildir]);
  const durdur = useCallback(async (id: string) => {
    await api(`/api/ambient/durdur/${id}`, {});
    await yenile();
  }, [yenile]);

  const oynat = useCallback((p: Parca) => {
    const dosya = p.mp3 ?? p.wav;
    if (!dosya) return;
    setCalan((c) => (c?.dosya === dosya ? { ...c } : { dosya, baslik: p.baslik, no: p.no, sure: p.sure }));
  }, []);
  const durdurCal = useCallback(() => setCalan(null), []);

  const v = useMemo<Veri>(() => ({
    isler, parcalar, yayin, spotify, calisan, simdi, yuklendi, yenile, yayinYenile, spotifyYenile, uret, durdur, bildir,
    bildirimler, kapat, calan, oynat, durdurCal, sekme: yer.sekme, sorgu: yer.sorgu, git,
  }), [isler, parcalar, yayin, spotify, calisan, simdi, yuklendi, yenile, yayinYenile, spotifyYenile, uret, durdur, bildir,
    bildirimler, kapat, calan, oynat, durdurCal, yer, git]);
  return <Baglam.Provider value={v}>{children}</Baglam.Provider>;
}
