# regotty-ambient · Ambient Atölye

Vokalsiz, sakin ambient parçalar üreten bir araç. Parçalar müzik teorisi kurallarıyla bestelenir, **gerçek enstrüman
kayıtlarıyla** (piyano, yaylılar, arp, çanlar, kalimba…) nota nota çalınır ve bir prodüktörün yaptığı gibi mikslenip
masterlanır. **Zincirin hiçbir aşamasında yapay zekâ (sinir ağı) modeli yoktur.** Aynı tarif (tarz, süre, tohum, ton)
her zaman aynı parçayı verir.

- 15 tarz, 1–60 dakika (12 dakikadan uzun parçalar bölümlere ayrılır)
- İsteğe bağlı doğa / gürültü katmanı: okyanus, yağmur, rüzgâr, beyaz, pembe, kahverengi gürültü, fan (hepsi sentezlenmiş)
- Her parça: WAV (44.1 kHz / 24 bit), MP3 (320 kbps) ve tarif dosyası (JSON)
- AI izi kontrolü: AI müzik dedektörlerinin aradığı "decoder tarağı" testi
- Yayın paketi: FLAC, MP3, 3000×3000 özgün kapak ve RouteNote formu alan alan; hiçbir yere göndermez
- Tarayıcı arayüzü (Ambient Atölye) ve komut satırı

## Tarzlar

| Kod | Ad | Ne çalar |
|---|---|---|
| `piyano` | Sakin Piyano | Yumuşak piyano melodisi, yaylılar, sıcak pad ve çanlar |
| `solo` | Solo Piyano | Yalnız piyano: sol elde akan arpejler, şarkı gibi bir melodi, pedal ve oda sesi |
| `uyku` | Derin Uyku | Çok yavaş, alçak ve karanlık; uzun pad'ler, seyrek piyano |
| `uzay` | Uzay / Dron | Geniş dron ve pad'ler, şarap kadehleri, yaylı vibrafon, ışıltılar |
| `doga` | Doğa & Meditasyon | Kalimba, arp ve el çanları; okyanus sesi, pentatonik |
| `sinema` | Sinematik Ambient | Yaylılar, korno ve piyano; daha duygusal, yükselen bölümler |
| `kristal` | Kristal / Kış | Arp figürleri, vibrafon melodisi, yüksek çanlar |
| `meditasyon` | Meditasyon | Şarkı kâseleri, derin dron ve yavaş pad; neredeyse hiç melodi yok |
| `lofi` | Lo-fi Sakin | Yumuşak swing davul, caz renkli akorlar, davula kilitli bas, sakin bir melodi |
| `kayip` | Uzayda Kaybolmuş | Boşlukta yalnız bir sinyal, sürüklenen akorlar, etrafında dönen yıldızlar, çok uzun bir uzay yankısı |
| `ruya` | Rüya / Dreamscape | Nostaljik, duygusal ambient: tek akor döngüsü, sekizlik nabız, döngüyle dönen bir motif; boğuk, sıcak, dolgun alt; 2-3 dk |
| `ruya_yavas` | Rüya (slowed + reverb) | Aynı rüya yavaşlatılmış: perde ve tempo birlikte iner (akort ızgaranın dışında kalır), bir salon yankısı daha |
| `uyku_ninni` | Uyku · Ninni | Çok yavaş pad'ler üstünde ninni: pentatonik bir hücre sorulur, bir derece aşağıdan yanıtlanır, akor sesinde kapanır; kalimba "müzik kutusu" |
| `uyku_faz` | Uyku · Faz Döngüleri | Aynı figür iki sesle, döngü uzunlukları %3 farklı: sesler dakikalar içinde yavaşça kayıp yeniden buluşur (Reich) |
| `gece_arpi` | Gece Arpı (Euclid) | Euclid ritmiyle (8 adımda 3 ya da 5 vuruş) akor seslerinin arpejlenmesi; her bölümde desen bir adım döner |
| `akan_piyano` | Akan Piyano (Markov) | Adımlı, hafif alçalan, nakaratı olmayan gezinen piyano çizgisi; uzun notalar, uzun sessizlikler |
| `gurultu` | Sadece Gürültü / Doğa | Müziksiz: beyaz / pembe / kahverengi gürültü, fan, yağmur, dalga ya da rüzgâr. En az 2 dakika (Spotify kısa gürültüyü ödemiyor), −20 LUFS |

## Gereksinimler

- **Python 3.10 veya üstü** (3.11 ile test edildi)
- **~2.5 GB boş alan**: enstrüman kayıtları bir kez indirilir
- **ffmpeg** (önerilir): MP3 ve yayın paketi için. Yoksa yalnızca WAV yazılır.
- **İsteğe bağlı eklentiler.** Bulunurlarsa kullanılır, yoksa her birinin dahili eşdeğeri devreye girer; araç her
  durumda tam çalışır. En iyi ses gerçek eklentilerle çıkar:
  - FabFilter Pro-Q 4, Pro-C 2, Pro-R 2, Pro-L 2, Saturn 2, Timeless 3 (ücretli)
  - [Valhalla Supermassive](https://valhalladsp.com/shop/reverb/valhalla-supermassive/) (ücretsiz)
  - [Vital](https://vital.audio) (ücretsiz) ve fabrika preset'leri: Analog Pad, Strings Section, Abbysun, Salomon,
    A Night in Kalyan, Keystation, Damped Horn
  - FL Studio: lo-fi davulları için kendi davul paketleri. Yoksa davullar sentezlenir.

`python -m ambient durum` bu makinede neyin bulunduğunu, neyin yerine dahili eşdeğerin kullanılacağını gösterir.
Her parçanın tarif dosyası da hangi eklentiyle, hangi eşdeğerle yapıldığını yazar.

## Kurulum

### Windows

1. [Python 3.10+](https://www.python.org/downloads/) kur. Kurulumda **"Add python.exe to PATH"** kutusunu işaretle.
2. (Önerilir) ffmpeg kur: `winget install Gyan.FFmpeg`
3. Depoyu indir: `git clone https://github.com/Prettyinmylife/regotty-ambient.git`
   (ya da GitHub'da **Code → Download ZIP**, sonra klasörü aç)
4. Klasördeki **`kur.bat`** dosyasına çift tıkla. Şunları yapar:
   - sanal ortamı kurar,
   - paketleri yükler,
   - enstrüman kayıtlarını indirir (~2 GB; internet hızına göre 15–40 dakika),
   - kayıtların perdesini bir kez ölçer.

   Kesilirse yeniden çalıştır; inmiş dosyaları atlar.

### macOS / Linux

```bash
git clone https://github.com/Prettyinmylife/regotty-ambient.git
cd regotty-ambient
./kur.sh            # ffmpeg için: brew install ffmpeg  /  sudo apt install ffmpeg
```

## Kullanım

### Arayüz (Ambient Atölye)

Windows'ta **`baslat.bat`**, macOS/Linux'ta `./baslat.sh`. Tarayıcıda http://localhost:8765 açılır.

1. Tarz, süre, ton ve doğa sesi seç, istersen bir başlık yaz, **Üret**'e bas.
2. İlerleme beş adımda görünür: Beste → Çalma → Miks → Master → Kontrol. Bir parça kabaca kendi süresi kadar sürede
   hazırlanır; eklentisiz daha hızlıdır. Sayfayı kapatabilirsin, iş arkada sürer.
3. Listede her parça için şunlar var:
   - **Dinle**, **WAV** / **MP3** indir,
   - **Paket**: yayın paketi hazırlar,
   - **↻**: aynı tarzda yeni bir parça üretir,
   - **Sil**.

Arayüz yalnızca bu bilgisayarda açılır (127.0.0.1). Başka bir port için: `baslat.bat --port 8800`.

### Komut satırı

Önce sanal ortamı etkinleştir: Windows'ta `.venv\Scripts\activate`, macOS/Linux'ta `source .venv/bin/activate`.

```bash
python -m ambient uret --tarz uzay --dakika 10
python -m ambient uret --tarz piyano --dakika 5 --tohum 23 --ton D --doga yagmur --baslik "Quiet Harbor"
python -m ambient paket --no 3 --sanatci-adi "Sanatçı Adın"                          # tek parça (single)
python -m ambient paket --no 3,4,5 --ad "EP Adı" --sanatci-adi "Sanatçı Adın"         # birkaç parça tek yayın
python -m ambient kontrol "cikti/3 - Quiet Harbor.wav"                               # AI izi kontrolü
python -m ambient durum
```

`--doga`: `yok`, `okyanus`, `yagmur`, `ruzgar`, `beyaz`, `pembe`, `kahve`, `fan` (verilmezse tarzın kendi seçimi). `--ton`: `C`, `Db`, … `B` ya da `otomatik`.

## Çıktılar

- `cikti/<no> - <Başlık>.wav`, `.mp3`, `.json`. JSON parçanın tarifidir:
  - tarz ve tohum, ton, BPM,
  - bölümler, ses seviyeleri ve kontroller,
  - kullanılan eklentiler.

  Aynı tarz, süre, tohum ve tonla aynı parça yeniden çıkar.
- `yayin_paketleri/<no> - <Başlık> (Ambient)/`:
  - FLAC (24 bit), MP3, `kapak.jpg`,
  - `ROUTENOTE.txt`: form alan alan, Türkçe açıklamalı,
  - `routenote.json`.

## Ayarlar

Ortam değişkenleriyle ya da depo kökünde bir `ayarlar.json` ile değiştirilir (`ayarlar.ornek.json`'ı kopyala):

| Ad | Ne | Varsayılan |
|---|---|---|
| `AMBIENT_KUTUPHANE` | Enstrüman kayıtlarının klasörü | `./kutuphane` |
| `AMBIENT_CIKTI` | Parçaların yazıldığı klasör | `./cikti` |
| `AMBIENT_PAKET` | Yayın paketlerinin klasörü | `./yayin_paketleri` |
| `AMBIENT_VST3` | VST3 eklentileri için ek bir klasör | İşletim sisteminin VST3 klasörleri |
| `AMBIENT_VITAL_PRESET` | Vital preset klasörü | `~/Documents/Vital` |
| `AMBIENT_FL_DAVUL` | FL Studio davul paketleri | Kuruluysa kendisi bulur |
| `AMBIENT_EKLENTISIZ` | `1`: hiçbir eklentiyi kullanma, hepsi dahili eşdeğerle | `0` |

## Nasıl çalışır

| Dosya | Ne yapar |
|---|---|
| `ambient/beste.py` | Armoni (modlar, renk tonları, ses yürütme), form (giriş · A · B · A′ · C · kapanış), melodi motifleri, Brian Eno tarzı birbirine denk gelmeyen çan döngüleri |
| `ambient/enstruman.py` | Salamander Grand Piano (16 dinamik katmanı), VSCO 2 CE ve VCSL örnekleri. Her örneğin perdesi ölçülür; kaydından uzun notalar kaydın kendi sabit kısmından örülerek uzatılır (WSOLA) |
| `ambient/sentez.py` | Vital pad'leri ya da dalga tablosu pad'leri, Paulstretch hale, okyanus / yağmur / rüzgâr sentezi, şarkı kâseleri, bant wow / flutter |
| `ambient/uretici.py` | Her tarzın enstrümanları, bus efektleri, salon / uzay / eko mekânları, 14 sakin referans parçanın ortalama dengesine EQ eşleme, mastering (tarza göre −15…−18 LUFS, −1 dBTP) |
| `ambient/eklenti.py` | VST3 yükleyici; bulunamayan her eklentinin yerine aynı parametreleri okuyan açık DSP eşdeğeri |
| `ambient/ai_izi.py` | Decoder tarağı testi (Afchar ve ark., "A Fourier Explanation of AI-music Artifacts", ISMIR 2025): z ≥ 1, tepe ≥ 5 dB ve ızgara kapsaması ≥ 0.6 ise şüphe |
| `ambient/yayin/` | Yayın paketi ve kapak çizimi (dış görsel kullanılmaz) |
| `ambient/sunucu.py` + `web/` | Arayüz: React sayfası (`web/dist` derlenmiş hâliyle depoda) ve onu sunan küçük Python sunucusu |

İkinci görüş kontrolleri isteğe bağlıdır ve ağırdır (PyTorch): `pip install -r requirements-kontrol.txt` ile SONICS
(Suno/Udio'ya karşı eğitilmiş dedektör) ve Audiobox Aesthetics (kalite puanı) de çalışır.

## Yayınlarken

- Paket hiçbir yere yüklemez; yüklemeyi sen yaparsın.
- Yapay zekâ beyanı: üretken AI modeli kullanılmadı (kural tabanlı beste + gerçek kayıtlar). Formdaki "Ses" satırı
  parçanın gerçekten hangi araçlarla yapıldığını (eklenti ya da dahili eşdeğer) yazar.
- YouTube Content ID'yi açma. Parçalar CC0 ve kamu malı kayıtlarla çalındığı için uygun değil; gerekçesi formda yazılı.
- Mağazalar çok sayıda benzer "uyku/odak" parçasının art arda yüklenmesini spam sayabiliyor. Her yayını farklı tarz,
  ton ve uzunlukta tut; az ama seçilmiş yayınla.

## Testler

```bash
python tests/test_desenler.py     # yeni melodi yazıcıları: aynı tohum aynı parça, nota aralığı, akor uyumu, sakinlik, çeşitlilik
```
Ses kayıtları gerekmez; notalar düzeyinde çalışır. Gürültü parçaları için ölçüm: `python -m ambient uret --tarz gurultu --dakika 3 --doga kahve`.

## Lisanslar ve teşekkürler

- **Salamander Grand Piano V3:** Alexander Holm. Yazarı 2022'de kamu malı yaptı; FreePats sürümünün belgesi hâlâ
  CC-BY 3.0 diyor, bu yüzden "Salamander Grand Piano by Alexander Holm" diye anmak iyi olur.
- **VS Chamber Orchestra 2 Community Edition** ve **Versilian Community Sample Library:** Versilian Studios, CC0.
- **`ambient/data/referans.json`:** Scott Buckley'nin 14 sakin parçasından ölçülmüş spektrum sayıları (eserleri
  CC-BY 4.0). Ses dosyaları depoda yok.
- Enstrüman kayıtları depoya dahil değildir; `python -m ambient kutuphane` onları kaynaklarından indirir.
- FabFilter, Valhalla, Vital ve FL Studio kendi sahiplerinindir; bu depo onları içermez, yalnızca kuruluysa kullanır.

## Arayüzü geliştirmek

```bash
cd web
npm install
npm run dev      # http://localhost:5173 (API için başka bir pencerede: python -m ambient arayuz)
npm run build    # web/dist'i yeniden yazar
```

Arayüzü kullanmak için Node gerekmez; derlenmiş hâli `web/dist` içinde.

## Sorun giderme

- **`durum` "kütüphane EKSİK" diyor:** `python -m ambient kutuphane` çalıştır. Kesilirse yeniden başlat, kaldığı yerden
  devam eder.
- **MP3 çıkmıyor, paket hata veriyor:** ffmpeg kurulu değil ya da PATH'te değil.
- **Bir eklenti yüklenemiyor:** otomatik olarak dahili eşdeğeri kullanılır. Tamamen kapatmak için
  `AMBIENT_EKLENTISIZ=1`.
- **Port dolu:** `baslat.bat --port 8800`.
- **Kapakta font farklı:** Windows dışında Bahnschrift / Segoe UI yerine en yakın font (Helvetica, Arial, DejaVu)
  kullanılır.
