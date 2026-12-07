import type { LucideIcon } from 'lucide-react';
import {
  Piano, Music, Moon, Orbit, Leaf, Film, Snowflake, Flower2, Coffee, Satellite, Cloud, CloudMoon, Star, Infinity as Sonsuz,
  Music2, Droplets, AudioWaveform, Circle, Waves, Mountain, Fan, CloudRain, Wind, Sparkles, Ban,
} from 'lucide-react';

// The styles the generator knows (ambient/uretici.py TARZLAR): the card grid's icon and one line, the longer note
// under the form. `ad` is what the recipes call the style (the server's teslimler list carries it as `tarz`).
export type Tarz =
  | 'piyano' | 'solo' | 'uyku' | 'uzay' | 'doga' | 'sinema' | 'kristal' | 'meditasyon' | 'lofi' | 'kayip' | 'ruya'
  | 'ruya_yavas' | 'uyku_ninni' | 'uyku_faz' | 'gece_arpi' | 'akan_piyano' | 'gurultu';

export interface TarzBilgi { k: Tarz; ad: string; kisa: string; not: string; ikon: LucideIcon; grup: 'uyku' | 'muzik' | 'gurultu'; yeni?: boolean }

export const TARZLAR: TarzBilgi[] = [
  { k: 'uyku_ninni', ad: 'Uyku · Ninni', kisa: 'Pad üstünde ninni, müzik kutusu', grup: 'uyku', ikon: Star, yeni: true,
    not: 'Çok yavaş pad\'ler üstünde ninni: kısa bir hücre sorulur, bir derece aşağıdan yanıtlanır; kalimba müzik kutusu.' },
  { k: 'uyku_faz', ad: 'Uyku · Faz Döngüleri', kisa: 'İki ses yavaşça kayıp buluşur', grup: 'uyku', ikon: Sonsuz, yeni: true,
    not: 'Aynı figür iki sesle, döngüler biraz farklı uzunlukta: sesler dakikalar içinde yavaşça kayıp yeniden buluşur.' },
  { k: 'gece_arpi', ad: 'Gece Arpı (Euclid)', kisa: 'Euclid ritimli akor arpejleri', grup: 'uyku', ikon: Music2, yeni: true,
    not: 'Euclid ritmiyle akor seslerinin arpejlenmesi; her bölümde desen bir adım döner.' },
  { k: 'akan_piyano', ad: 'Akan Piyano (Markov)', kisa: 'Nakaratsız, gezinen piyano', grup: 'uyku', ikon: Droplets, yeni: true,
    not: 'Adımlı, hafif alçalan, nakaratı olmayan gezinen piyano; uzun notalar ve sessizlikler.' },
  { k: 'uyku', ad: 'Derin Uyku', kisa: 'Yavaş, alçak, karanlık', grup: 'uyku', ikon: Moon,
    not: 'Çok yavaş, alçak ve karanlık; uzun pad\'ler, seyrek piyano.' },
  { k: 'gurultu', ad: 'Sadece Gürültü / Doğa', kisa: 'Müziksiz uyku sesi, en az 2 dk', grup: 'gurultu', ikon: AudioWaveform, yeni: true,
    not: 'Müziksiz: beyaz, pembe, kahverengi gürültü, fan, yağmur, dalga ya da rüzgâr. En az 2 dakika, −20 LUFS; türü aşağıdan seç.' },
  { k: 'piyano', ad: 'Sakin Piyano', kisa: 'Piyano, yaylılar, sıcak pad', grup: 'muzik', ikon: Piano,
    not: 'Yumuşak piyano melodisi, yaylılar, sıcak pad ve çanlar.' },
  { k: 'solo', ad: 'Solo Piyano', kisa: 'Yalnız piyano, oda sesi', grup: 'muzik', ikon: Music,
    not: 'Yalnız piyano: sol elde akan arpejler, şarkı gibi bir melodi, pedal ve oda sesi.' },
  { k: 'uzay', ad: 'Uzay / Dron', kisa: 'Geniş dron, kadehler, ışıltı', grup: 'muzik', ikon: Orbit,
    not: 'Geniş dron ve pad\'ler, şarap kadehleri, yaylı vibrafon, ışıltılar.' },
  { k: 'doga', ad: 'Doğa & Meditasyon', kisa: 'Kalimba, arp, okyanus', grup: 'muzik', ikon: Leaf,
    not: 'Kalimba, arp ve el çanları; okyanus sesi, pentatonik.' },
  { k: 'meditasyon', ad: 'Meditasyon', kisa: 'Kâseler, derin dron', grup: 'muzik', ikon: Flower2,
    not: 'Şarkı kâseleri, derin dron ve yavaş pad; neredeyse hiç melodi yok.' },
  { k: 'sinema', ad: 'Sinematik Ambient', kisa: 'Yaylılar, korno, yükselen', grup: 'muzik', ikon: Film,
    not: 'Yaylılar, korno ve piyano; daha duygusal, yükselen bölümler.' },
  { k: 'kristal', ad: 'Kristal / Kış', kisa: 'Arp, vibrafon, shimmer', grup: 'muzik', ikon: Snowflake,
    not: 'Arp figürleri, vibrafon melodisi, yüksek çanlar ve parıldayan (shimmer) yankı.' },
  { k: 'lofi', ad: 'Lo-fi Sakin', kisa: 'Swing davul, caz akorları', grup: 'muzik', ikon: Coffee,
    not: 'Yumuşak swing davul, caz renkli akorlar, davula kilitli bas ve sakin bir melodi.' },
  { k: 'kayip', ad: 'Uzayda Kaybolmuş', kisa: 'Boşlukta yalnız bir sinyal', grup: 'muzik', ikon: Satellite,
    not: 'Boşlukta yalnız bir sinyal, sürüklenen akorlar, etrafında dönen yıldızlar ve çok uzun bir uzay yankısı.' },
  { k: 'ruya', ad: 'Rüya / Dreamscape', kisa: 'Nostaljik döngü, boğuk ve sıcak', grup: 'muzik', ikon: Cloud,
    not: 'Nostaljik, duygusal ambient: baştan sona dönen tek akor döngüsü, sekizlik nabız, akılda kalan bir motif. En iyisi 2-3 dk.' },
  { k: 'ruya_yavas', ad: 'Rüya (slowed + reverb)', kisa: 'Aynı rüya, yavaşlatılmış', grup: 'muzik', ikon: CloudMoon,
    not: 'Aynı rüya, yavaşlatılmış: perde ve tempo birlikte iner, bir salon yankısı daha eklenir.' },
];
export const tarzBul = (kOrAd?: string | null) => TARZLAR.find((t) => t.k === kOrAd || t.ad === kOrAd);

export const SURELER = [2, 3, 5, 8, 10, 15, 20, 30, 45, 60];
export const GURULTU_MIN_DK = 2;
export const TONLAR = ['otomatik', 'C', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'];

export interface DogaBilgi { k: string; ad: string; ikon: LucideIcon; gurultu: boolean }
export const DOGALAR: DogaBilgi[] = [
  { k: 'varsayilan', ad: 'Tarzın kendi seçimi', ikon: Sparkles, gurultu: false },
  { k: 'yok', ad: 'Yok', ikon: Ban, gurultu: false },
  { k: 'pembe', ad: 'Pembe gürültü', ikon: Waves, gurultu: true },
  { k: 'kahve', ad: 'Kahverengi gürültü', ikon: Mountain, gurultu: true },
  { k: 'beyaz', ad: 'Beyaz gürültü', ikon: Circle, gurultu: true },
  { k: 'fan', ad: 'Fan / klima', ikon: Fan, gurultu: true },
  { k: 'yagmur', ad: 'Yağmur', ikon: CloudRain, gurultu: true },
  { k: 'okyanus', ad: 'Okyanus', ikon: Waves, gurultu: true },
  { k: 'ruzgar', ad: 'Rüzgâr', ikon: Wind, gurultu: true },
];
export const dogaAd = (k?: string | null) => DOGALAR.find((d) => d.k === k)?.ad ?? (k || '');

export const ADIMLAR = ['Beste', 'Çalma', 'Miks', 'Master', 'Kontrol'];
export const YAYIN_ADIMLARI: { k: 'uretildi' | 'paketlendi' | 'dagitimciya_yuklendi' | 'yayinda'; ad: string }[] = [
  { k: 'uretildi', ad: 'Üretildi' }, { k: 'paketlendi', ad: 'Paketlendi' },
  { k: 'dagitimciya_yuklendi', ad: 'Yüklendi' }, { k: 'yayinda', ad: 'Yayında' },
];

export const TEMALAR: { k: string; ad: string }[] = [
  { k: 'uyku', ad: 'Uyku' }, { k: 'odak', ad: 'Odak / Çalışma' }, { k: 'piyano', ad: 'Sakin Piyano' },
  { k: 'yagmur', ad: 'Yağmur' }, { k: 'gurultu', ad: 'Gürültü' }, { k: 'meditasyon', ad: 'Meditasyon' },
  { k: 'ambient', ad: 'Ambient' },
];

export const SANATCI_KEY = 'ambient.yayinSanatci';
export const KURAL_METNI = 'Bot, sahte stream, satın alınmış dinleme, başkasının adını/markasını kullanma yok. Yalnızca kendi hesabımda, kendi playlistlerim.';
