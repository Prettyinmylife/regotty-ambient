// The local server's API (python -m ambient arayuz, ambient/sunucu.py): types and one fetch helper. Nothing here talks
// to Spotify directly -- the server does, with the token it keeps on this computer.

export type YayinDurum = 'uretildi' | 'paketlendi' | 'dagitimciya_yuklendi' | 'yayinda';

export interface Is {
  id: string; tarz: string; dakika: number; ton: string; doga: string; baslik: string;
  durum: 'calisiyor' | 'bitti' | 'hata' | 'durduruldu';
  baslangic: number; bitis?: number; asama: string; adim: number; satir: string; hata?: string;
}

export interface Parca {
  no: number; baslik: string; tarih: number; wav?: string; mp3?: string; tarz?: string; ton?: string; bpm?: number;
  sure?: number; lufs?: number; tohum?: number; doga?: string; aiIzi?: string; aiZ?: number; kalite?: number;
  keyif?: number; yedek?: string[];
}

export interface YayinParca extends Parca {
  durum: YayinDurum; spotifyUri?: string | null; tarihler: Partial<Record<YayinDurum, string>>;
  sanatci?: string | null; spotifyAd?: string | null; sanatcilar?: string[] | null;
}

export interface Yayin {
  parcalar: YayinParca[];
  haftalik: { gun: number; yuklenen: number; gurultu: number };
  durumlar: { k: YayinDurum; ad: string }[];
}

export interface SpotifyDurum {
  clientId: string; bagli: boolean; kullanici?: { id?: string; ad?: string } | null; redirectUri: string; kapsamlar: string;
}

export interface SParca {
  uri: string; ad?: string | null; sanatcilar?: string[] | null; album?: string | null; sure_ms?: number | null;
  gorsel?: string | null; link?: string | null; no?: number; tur?: 'kendi' | 'taninmis'; kilitli?: boolean;
  kac?: number;                                   // auto fill from a pool: in how many of the pasted playlists
  explicit?: boolean; tema?: string;              // tema: an own track's playlist theme (its profile's, else its style's)
  profil?: string | null;                         // the automatic release's profile it went out under
  kullanildi?: string[];                          // an own track: the playlists it is in already (then never again)
}

/** an own track sent to a distributor that has no Spotify link yet */
export interface Bekleyen { no: number; ad?: string | null; sanatcilar: string[]; sure_ms: number; profil?: string | null; tema?: string; tarih?: string | null }

/** the playlists built so far and the artists blocked from the auto fill */
export interface Gecmis {
  listeler: { id: string; ad: string; tema: string; link: string | null; tarih: string; parca: number }[];
  kullanilan: number; engelli: string[];
  kullanilanUriler?: string[];                    // every well-known track in one of them: never used again
  kendiKullanilan?: number;                       // your own tracks already in one of them
  sozluSanatcilar?: string[];                     // well-known singers and rappers (lower case): their tracks are sung
}

/** a popular playlist found for the auto fill (its tracks are not readable by apps: you copy them in Spotify) */
export interface PListe {
  id: string; ad: string | null; sahip: string | null; parca_sayisi: number | null; link: string; gorsel: string | null;
  takipci: number | null;
}

export interface Ihlal { kural: 'bas' | 'son' | 'aralik' | 'sanatci' | 'tekrar'; konum: number; mesaj: string }

export interface Istatistik {
  toplam: number; kendi: number; taninmis: number; pay: number; hedef_oran: number | null; sure_dk: number | null;
  istenen_kendi?: number; yerlesen_kendi?: number; sigan_en_cok?: number; tasma?: number; eksik?: number;
  kullanilmayan_kendi?: number; hedef_taninmis?: number; uzunluk?: number | null; kesilen_taninmis?: number;
}

export interface Sandvic { sira: SParca[]; istatistik: Istatistik; uyarilar: string[]; ihlaller: Ihlal[]; tohum: number }

export interface Sistem {
  kutuphane: { yol: string; hazir: boolean; setler: string[] }; cikti: string; paket: string;
  eklentiler: { ad: string; yol: string | null }[]; vital: { yol: string; var: boolean }; flDavul: string | null;
  ffmpeg: string | null; eklentisiz: boolean;
}

export interface Yanit<T> { ok: boolean; durum: number; veri: T & { error?: string; girisGerekli?: boolean; limit?: boolean } }

export async function api<T>(yol: string, govde?: unknown, yontem?: string): Promise<Yanit<T>> {
  try {
    const r = await fetch(yol, {
      method: yontem ?? (govde === undefined ? 'GET' : 'POST'),
      headers: govde === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: govde === undefined ? undefined : JSON.stringify(govde),
    });
    let veri: unknown = {};
    try { veri = await r.json(); } catch { /* an empty body */ }
    return { ok: r.ok, durum: r.status, veri: veri as Yanit<T>['veri'] };
  } catch {
    return { ok: false, durum: 0, veri: { error: 'Sunucuya ulaşılamadı (python -m ambient arayuz çalışıyor mu?)' } as Yanit<T>['veri'] };
  }
}

export const sureYaz = (sn: number) => {
  const s = Math.max(0, Math.round(sn));
  const sa = Math.floor(s / 3600);
  return sa ? `${sa}:${String(Math.floor((s % 3600) / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
    : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
};
export const tarihYaz = (t: number | string) =>
  new Date(t).toLocaleString('tr-TR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

export function yerel<T>(anahtar: string, varsayilan: T): T {
  try {
    const v = localStorage.getItem(anahtar);
    return v === null ? varsayilan : (JSON.parse(v) as T);
  } catch {
    return varsayilan;
  }
}
export function yerelYaz(anahtar: string, deger: unknown) {
  try { localStorage.setItem(anahtar, JSON.stringify(deger)); } catch { /* storage blocked */ }
}
