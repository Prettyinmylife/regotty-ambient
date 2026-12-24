# regotty-ambient · Ambient Atölye

Vokalsiz, sakin ambient parçalar üreten bir araç. Parçalar müzik teorisi kurallarıyla bestelenir, **gerçek enstrüman
kayıtlarıyla** (piyano, yaylılar, arp, çanlar, kalimba…) nota nota çalınır ve bir prodüktörün yaptığı gibi mikslenip
masterlanır. **Zincirin hiçbir aşamasında yapay zekâ (sinir ağı) modeli yoktur.** Aynı tarif (tarz, süre, tohum, ton)
her zaman aynı parçayı verir (gerçek eklentilerin bıraktığı çok küçük fark için bkz.
[Testler ve doğrulama](#testler-ve-doğrulama)).

- 17 tarz, 1–60 dakika (12 dakikadan uzun parçalar bölümlere ayrılır). Beşi yeni: dört uyku tarzı ve müziksiz
  "Sadece Gürültü / Doğa"
- İsteğe bağlı doğa / gürültü katmanı: okyanus, yağmur, rüzgâr, beyaz, pembe, kahverengi gürültü, fan (hepsi sentezlenmiş)
- Her parça: WAV (44.1 kHz / 24 bit), MP3 (320 kbps) ve tarif dosyası (JSON)
- AI izi kontrolü: AI müzik dedektörlerinin aradığı "decoder tarağı" testi
- Yayın paketi: FLAC, MP3, 3000×3000 özgün kapak ve RouteNote formu alan alan; hiçbir yere göndermez
- **Playlist Studio:** kendi Spotify hesabında, tanınmış parçaların arasına yayındaki kendi parçalarını kurallarla
  yerleştiren ("sandviç") listeler kurar: her tür (uyku, ambient, beyaz gürültü …) ayrı liste, 20–200 şarkı, varsayılan en az 8 sa 40 dk. Giriş
  PKCE ile; depoda ve ayarlarda hiçbir sır yok
- **Otomatik yayın:** uyku, ambient ve beyaz gürültü; her biri kendi RouteNote sanatçısıyla, sırası gelince 10
  parçalık albüm yapılıp RouteNote'a gönderilir. Spotify'a çıkınca parçalar yalnızca kendi türünün playlistlerine girer
- **DistroKid:** 10–15 parçalık ambient albümler, RouteNote'tan bağımsız kendi sırasıyla yapılıp DistroKid'e gönderilir
- Tarayıcı arayüzü (sekiz sekme: Panel, Atölye, Kütüphane, Playlist Studio, Yayın, Otomatik yayın, DistroKid, Ayarlar)
  ve komut satırı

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

Windows'ta **`baslat.bat`**, macOS/Linux'ta `./baslat.sh`. Tarayıcıda http://127.0.0.1:8765 açılır. Spotify girişi
`localhost` adresini kabul etmediği için sayfayı bu adresle kullan.

Sekiz sekme var; `Alt+1` … `Alt+8` ile de geçilir:

| Sekme | Ne var |
|---|---|
| **Panel** | Üretilen, yayında olan ve son 7 günde yüklenen parça sayısı; çalışan iş; sıradaki adım; son parçalar |
| **Atölye** | Tarz kartları (Uyku · Gürültü · Müzik), süre, ton, doğa ya da gürültü türü, başlık, isteğe bağlı tohum. **Üret**'e basınca beş adım canlı izlenir: Beste → Çalma → Miks → Master → Kontrol |
| **Kütüphane** | Arama ve filtreler. Her parça için **Dinle**, **WAV** / **MP3**, **Paket** (yayın paketi), **↻** (aynı tarzda yeni parça), **Sil**. Oynatıcı alt çubukta, dalga biçimiyle |
| **Playlist Studio** | Kendi Spotify hesabında sandviç listesi kurmak; bkz. [Playlist Studio ve Spotify](#playlist-studio-ve-spotify) |
| **Yayın** | Her parçanın yolu: üretildi → paketlendi → dağıtımcıya yüklendi → yayında. Spotify linkini buraya yapıştırınca parça "yayında" olur ve Playlist Studio'da görünür. Haftalık yükleme sayacı ve spam uyarısı |
| **Otomatik yayın** | Üç profil (uyku, ambient, beyaz gürültü), RouteNote penceresi, zamanlayıcı, albümler ve günlükleri; bkz. [Otomatik yayın](#otomatik-yayın-routenote) |
| **DistroKid** | Ambient albümlerin DistroKid hattı: kurulum adımları, ayarlar, onayladığın beyanlar, zamanlayıcı, albümler; bkz. [DistroKid](#distrokid) |
| **Ayarlar** | Spotify Client ID, bağlan / çıkış, sistem durumu (kütüphane, ffmpeg, eklentiler) |

Bir parça kabaca kendi süresi kadar sürede hazırlanır; eklentisiz daha hızlıdır. Sayfayı kapatabilirsin, iş arkada sürer.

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
python -m ambient otomatik --plan                                    # otomatik yayın: hangi gün hangi profil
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

## Playlist Studio ve Spotify

Kendi Spotify hesabında kendi playlistlerini kurar: tanınmış parçaların arasına, Spotify'da yayında olan kendi
parçalarını belli bir oranla yerleştirir. Listeyi kurup hesabına yazar; başka bir şey yapmaz.

**Kurallar.** Bot, sahte stream, satın alınmış dinleme, başkasının adını / markasını kullanma yok. Yalnızca kendi
hesabında, kendi playlistlerin. Araç dinleme üretmez, takipçi toplamaz, başka bir hesaba dokunmaz.

### Kurulum (bir kez)

1. https://developer.spotify.com/dashboard → **Create app**.
2. **Redirect URI** olarak `http://127.0.0.1:8765/spotify/callback` ekle (arayüzü başka portla açıyorsan o portu yaz).
   API olarak **Web API**'yi seç.
3. Uygulamanın **Client ID**'sini Ayarlar sekmesine yapıştır (ya da `ayarlar.json`'a `SPOTIFY_CLIENT_ID`). Client
   secret gerekmez ve istenmez: giriş Authorization Code + PKCE ile yapılır.
4. **Spotify'a bağlan**. İstenen izinler yalnızca liste kurmak ve kapak yüklemek için: `playlist-modify-public`,
   `playlist-modify-private`, `ugc-image-upload`.

Giriş anahtarı `.gecici/spotify.json` içinde durur ve git'e girmez. Ayarlar'daki **Çıkış** onu siler.

Spotify uygulaması geliştirici modundayken uygulamanın sahibinin **Premium** hesabı olmalı. Uygulamayı en çok
**5 kullanıcı** kullanabilir ve Dashboard'da (User Management) eklenmiş olmaları gerekir. Spotify liste kurmayı 403 ile
reddederse Studio bunu söyler ve **URI listesini kopyala** düğmesini gösterir: sırayı masaüstü uygulamasında yeni bir
listeye yapıştırabilirsin. Bu düğme bağlanmadan da çalışır.

### Sandviç kuralları

- **Liste uzunluğu** 20–200 şarkı arası seçilir (varsayılan 200). Liste bu uzunluğa tanınmış parçalarla tamamlanır;
  fazla tanınmış parça sondan kesilir, kilitli olanlar kalır.
- **Hedef süre (en az)** 1–12 saat arası seçilir. Varsayılan 8 sa 40 dk: bir yetişkinin gece uykusu (7–9 saat, ortası
  8) ve 40 dakika. Sayaç süreyi hedefin yanında gösterir; altındaysa Studio kaç dakika eksik olduğunu yazar.
- Kendi parçalarının payı %5–25 arası seçilir (varsayılan %12) ve en çok bu kadar olur: yayında yeterli parçan yoksa
  pay düşer. Gerçekleşen pay sayaçta görünür.
- İlk 3 ve son 2 parça tanınmış parçadır. İki kendi parçan arasında en az 5 tanınmış parça olur. Aynı sanatçı arka
  arkaya gelmez, bir parça iki kez girmez. Bu sayılar Studio'dan değiştirilebilir.
- Kendi parçaların liste boyunca eşit aralıklı yerleşir, tohumla biraz kayar. **Yeniden karıştır** yeni bir tohum seçer;
  aynı tohum aynı sırayı verir.
- Sürükleyip bıraktığın ya da `L` ile kilitlediğin parça yerinde kalır; yeniden karıştırma onun çevresinde yapılır.
  Klavyeyle `Alt+↑` / `Alt+↓` parçayı taşır.
- Oran, kurallara sığabilecekten fazla kendi parçası isterse ya da yayında yeterli parçan yoksa Studio bunu açıkça yazar.
  Kuralı bozan satırlar şeritte işaretlenir.

### Tür sekmeleri

Studio'da her tür ayrı bir liste: **Uyku, Ambient, Beyaz gürültü, Sakin piyano, Yağmur, Meditasyon, Odak**. Her türün
taslağı ayrı saklanır; sekme değiştirmek ötekini bozmaz. Yayındaki parçalarından o türe uyanlar işaretli gelir, ötekiler
elle eklenebilir.

### Otomatik doldur

Spotify'ın Şubat 2026 kurallarıyla, geliştirici modundaki uygulamalar dinlenme sayısı ya da popülerlik bilgisi alamıyor ve
başkasının listesindeki parçaları okuyamıyor (yalnızca listenin adını, sahibini ve takipçi sayısını). Bu yüzden üç yol
var:

- **Sanatçı zincirinden:** bir sanatçıdan başlar (ad ya da Spotify sanatçı linki, ör. "Calmly"):
  1. Albümlerinden rastgele birkaç şarkı alır (her sanatçıdan kaç tane alınacağı seçilir, varsayılan 4).
  2. Sonra aynı plak şirketindeki ya da onunla parça yapan, daha önce uğranmamış başka bir sanatçıya geçer; ondan da
     alır, öyle devam eder.
  3. Bir sanatçıdan yeni bir yere çıkılamıyorsa, görülmüş ama uğranmamış bir sanatçıdan sürer.

  Her doldurmada yol yeniden çizilir. Aynı başlangıçtan iki zincir 40'ar şarkıda ortak şarkı vermedi (denendi).
  Spotify yeni uygulamalara "Fans also like" (benzer sanatçılar: 403), en popüler parçalar (403) ve öneriler (404)
  vermiyor; bu yüzden benzerlik plak şirketinden kurulur. Örneğin Calmly'nin şirketi Ambie: Brainy, Elizabeth Mor…
  Sözlü şarkıcılar, engellediğin sanatçılar ve adında başka türün kelimesi geçenler zincire girmez. Zincir notlarda
  yazılır (Calmly → Alys Coliere → Rose Wanders → …). 40 şarkı yaklaşık 70 okuma isteği ve yarım dakika sürer.

- **Spotify aramasından:** yalnızca Spotify'ın tür etiketiyle arar (ör. `genre:"sleep"`, `genre:"white noise"`). Düz
  kelimeyle arama ("sleep") sözlü pop şarkıları getirdiği için kullanılmaz. Hızlıdır, ama gelenler her zaman hit değildir.
- **Popüler listelerden:** Studio türe uyan listeleri takipçi sayısına göre sıralar. Adı sözlü bir liste gösteren
  listeler ("songs", "sad", "rap", "pop", "hits", "slowed", "remix" …) gösterilmez. Bir listeyi Spotify uygulamasında
  açıp `Ctrl+A`, `Ctrl+C` ile kopyalar, havuza yapıştırırsın; birden çok liste eklenebilir. Seçimde birden çok listede
  geçen parçalar önce gelir, sonra listede üstte olanlar.

İki yolda da:

- Senin parçaların ve sanatçı adların, zaten eklenmiş parçalar ve aynı kaydın başka sürümleri alınmaz; 1 dakikadan kısa
  parça yok.
- **Sözlü görünen parça alınmaz:** Spotify'da "explicit" işaretli olanlar ve adında `feat.`, `ft.`, `(with …)`, `lyrics`,
  `slowed`, `sped up`, `commentary`, `interview` geçenler. Bir de tanınmış şarkıcı ve rapçiler listesi var (Drake,
  The Weeknd, Taylor Swift … ve bazı Türkçe pop / rap adları); popüler bir uyku listesinden havuza gelen sözlü
  şarkıları o yakalar. Her tür taslağı açılırken bunlardan ve engellediğin sanatçılardan temizlenir. Spotify artık tür
  ya da "enstrümantal mı" bilgisi vermediği için bu bir tahmindir. Kaçan olursa listede **sözlü?** işareti, **sözlü görüneni çıkar** düğmesi ve satırdaki **engelle**
  düğmesi var. Engellenen sanatçı bir daha hiçbir türde alınmaz; engel Studio'dan kaldırılabilir.
- **Listeler arasında tekrar yok:** Spotify'a gönderdiğin (ya da URI listesini kopyaladığın) bir listedeki hiçbir şarkı,
  tanınmış ya da senin, bir daha hiçbir listeye konmaz. Otomatik doldurma onları almaz, taslaktan çıkarır ve elle
  eklenmelerine izin vermez. Sunucu da böyle bir listeyi kurmayı reddeder. Öteki türlerin taslakları da önce atlanır.
  Yeni parça yetmezse liste eksik kalır ve Studio bunu yazar.
- **Kendi parçaların sırayla:** bir listeye konan parçan "Kendi parçaların" listesinde gri görünür, hangi listede
  olduğu yazar ve seçilemez. Sıradaki listeye henüz kullanılmamış parçaların girer. Liste oluşunca taslak boşalır;
  tür ayarları, kapak stili ve uzunluk kalır.
- Kaç parça gerektiği liste uzunluğundan hesaplanır (ör. 200 şarkı ve yayında 4 parça için 196 tanınmış parça).
- **Süre hedefi:** her boş yer için kalan süreden kısa olan parça önce kenara konur, yani uzun parçalar önce girer. Liste
  dolunca toplam süre hedefe ulaşmış olur; yeterince uzun parça yoksa Studio kaç dakika eksik kaldığını yazar.
- Bu kurallardan ikisi yalnızca yeni parça kalmayınca gevşer, her seferinde bir tanesi ve şu sırayla:
  1. **Sanatçı sınırı:** önce sanatçı başına en çok 2 parça alınır. Yeni sanatçı kalmazsa her 40 şarkı için 1 parça
     (200 şarkıda en çok 5) olur. Bazı türlerde (ör. beyaz gürültü) az sayıda sanatçı yüzlerce parça çıkarıyor.
  2. **Süre:** kısa parçalar da alınır.

  Tekrar kuralı hiç gevşemez.

  Gevşeyen her kuralı ve kaç parçayı etkilediğini Studio notlarda yazar.
- Spotify geçici bir hata (5xx) verirse okuma istekleri birkaç kez yeniden denenir; yazma istekleri (liste kurma) hiç
  yeniden denenmez. Doldurma yarıda kesilirse o ana kadar bulunanlar eklenir.

Kurulan listelerin kaydı ve engellenen sanatçılar `cikti/_studio.json` içinde tutulur.

### Ad, açıklama, kapak

- Ad ve açıklama önerileri betimleyicidir (ör. "Slow Night · Slow Strings"). Platform ve marka adları, Spotify'ın kendi
  liste adları, "official" / "resmi", başka sanatçı adları, "#1", "100%", "proven", "cure" gibi iddialar engellenir.
  Ad en çok 80, açıklama en çok 300 karakter.
- Kapak 640×640 JPEG'dir, yerelde çizilir (dış görsel, ikon seti ya da yapay zekâ yok) ve 256 KB'ı aşmaz. Üç stil var:
  - **Rüya** (varsayılan): hiç çekilmemiş, rüya gibi bir film fotoğrafı. Sahne üç türden biri olur: mavi saatte
    tepeler arasında bir göl, halkalı bir gezegenin ve küçük bir ayın asılı durduğu yabancı bir gökyüzü, ya da ay
    altında açık deniz. Çoğu zaman arkadan görülen, aşırı pozlanmış bir baskı gibi beyaz parlayan bir insan figürü
    olur; ışık başın tam arkasında hale olur ya da yana kayar. Üstüne filmin ve eski bir lensin izleri eklenir:
    - kenarlara doğru zoom izi, yana sürüklenmiş su;
    - yumuşak odak, parlama ve halation;
    - soğuk ton, kaldırılmış siyahlar, hafif renk saçağı, vinyet;
    - bazen ışık sızıntısı;
    - film greni, toz, kıl ve çizik.

    Ad ince bir yazıyla yazılır: italik serif (Windows'ta Sitka Banner) ya da geniş aralıklı ince sans (Segoe UI
    Light). Yazı 4 kat büyük çizilip küçültülür; altındaki gökyüzü açıksa koyu mürekkep kullanılır. Bu yazı tipleri
    yoksa Georgia / DejaVu gibi en yakını kullanılır.
  - **İkonlu:** türün renklerinde bir renk geçişi ve ortada büyük beyaz bir ikon. Uyku için ay ve
    yıldızlar, yağmur için bulut ve damlalar, beyaz gürültü için ses dalgası, sakin piyano için tuşlar, meditasyon için
    lotus, odak için kulaklık, ambient için dalgalar. Altta listenin adı kalın yazıyla durur; ikonlar Pillow ile çizilen
    basit geometridir.
  - **Manzara:** boyalı bir manzara; ad istenirse üstüne yazılır.

  Logo ya da başka bir markanın şablonu kullanılmaz. **Başka kapak** yeni bir tohum seçer; aynı ad, tür ve tohum hep
  aynı kapağı verir.

Parçaların yayın durumu `cikti/_yayin.json` içinde tutulur.

## Otomatik yayın (RouteNote)

Üç profil var: **Uyku**, **Ambient** ve **Beyaz gürültü**. Her biri RouteNote'ta ayrı bir sanatçı, kendi tarzları ve
kendi playlist türü var; birbirine karışmaz. Sırası gelen profil için sistem şunları yapar:

1. 10 yeni parça yapar (`profil.py`). Her biri profilin tarzlarından, birbirinden farklı:
   - bir tarz albümde en çok 3 kez geçer, aynı tarz art arda gelmez;
   - gürültü albümünde her tür (beyaz, pembe, kahverengi, fan, yağmur, okyanus, rüzgâr) biri tekrar etmeden önce
     gelir;
   - slowed / sped up kopya ve davullu lo-fi hiçbir albümde yok.

   | Profil | Tarzlar | Parça süresi | RouteNote türü | Yayın kapağı |
   |---|---|---|---|---|
   | Uyku | Derin Uyku, Ninni, Faz Döngüleri, Gece Arpı, Sakin Piyano, Solo Piyano, Meditasyon | 4–8 dk | New Age / Easy Listening | rüya albüm kapağı (g) |
   | Ambient | Uzay / Dron, Uzayda Kaybolmuş, Kristal / Kış, Sinematik, Doğa & Meditasyon, Rüya, Akan Piyano | 4–7 dk | Electronic / New Age | rüya albüm kapağı (g) |
   | Beyaz gürültü | 7 gürültü / doğa sesi türü | 5–12 dk | New Age / Electronic | rüya albüm kapağı (g) |

2. Albüm adını profilin kelimelerinden kendisi koyar (ör. "Pillows of the Night", "Signals of the Far Side"). Daha
   önce kullanılmış ya da marka / iddia içeren ad seçilmez. Parça adları üreticinin kendi adlarıdır.
3. AI izi kontrolünden geçmeyen parçayı silip yeniden yapar (en çok iki kez).
4. Albümü paketler: FLAC, 3000×3000 özgün kapak, form (`ambient_paket.py`). Kapak **rüya albüm kapağıdır** (stil g,
   `album_kapak.py`):
   - Resim Playlist Studio'nun rüya kapağıyla aynı türden; o kapağın kodu değişmedi.
   - Playlist gibi değil, albüm kapağı gibi durur. Çoğunlukla resim krem ya da mat siyah kâğıt üstünde bir baskıdır;
     altında albüm adı (italik serif) ve sanatçı (geniş aralıklı ince harfler) baskı notu gibi yazar.
   - Bazen resim kenardan kenaradır ve yazılar küçüktür.
   - Üstünde yalnızca albüm adı ve sanatçı adı vardır (mağazalar başka yazı kabul etmez).
   - Resim 1800 px çizilip büyütülür. Kâğıt, gölge ve yazı 3000 px'te çizilir, keskin kalır.
   - Elle paketlerken de seçilebilir: `--stil g --tema uyku`.
5. RouteNote'a girer (`ambient/yayin/routenote.py`):
   - cover hayır, söz hayır;
   - besteci senin yasal adın, Producer sanatçı;
   - bütün mağazalar, YouTube Content ID kapalı;
   - **Distribute** ayarlardaki seçime göre basılır ya da taslak bırakılır.
6. Albüm Spotify'a çıktıktan (gönderimden en az bir gün) sonra parçaları Spotify'da adı ve sanatçısıyla arar.
   Bulduğunu "yayında" yapar. Playlist Studio o parçaları **yalnızca kendi profilinin sekmesine** koyar:
   - uyku parçası ambient listesine elle de eklenemez;
   - ambient listesine adında / sanatçısında "sleep", "lullaby", "noise" geçen tanınmış parça alınmaz;
   - uyku listesine gürültü, odak ya da çalışma (focus, study…) parçası alınmaz.

**Sıra:** günde en çok 1 albüm; bir profil `aralik` günde bir (varsayılan 3). Böylece her gün sırayla bir profil
gider: uyku, ambient, beyaz gürültü, uyku… En uzun bekleyen önce gider.

**Kurulum (Otomatik yayın sekmesi):**
1. **RouteNote penceresini aç**: bu araca ait ayrı bir Chrome profili açılır (`.gecici/routenote_chrome`, git'e
   girmez). RouteNote'a bir kez kendin giriş yap (CAPTCHA senin), pencereyi açık bırak.
2. Besteciyi (yasal adın, ad soyad) ve isteğe bağlı label'ı gir. `ayarlar.json`'da durur (git'e girmez).
3. Her profile RouteNote sanatçı adını yaz ve profili aç. Her profil ayrı bir sanatçı olmalı. Sanatçının
   RouteNote / Spotify profili henüz yoksa "ilk albümde yeni profil açılsın" kutusunu işaretle. İlk albümden sonra
   kendiliğinden kapanır. Sistem yalnızca adı birebir tutan profili seçer; emin olamazsa durur.
4. **Windows zamanlayıcısı** (`schtasks`, "regotty-ambient Otomatik Yayin") her saat penceresiz bakar:
   - ayarlardaki saatten önce bir şey yapmaz;
   - günün albümü bittiyse bir şey yapmaz;
   - bilgisayar kapalıyken kaçan gün, açılınca ilk bakışta yapılır.

   Sekmeden kapatılabilir.

Elle: sekmedeki **Şimdi bir albüm yap ve gönder** düğmesi, ya da komut satırından:

```bash
python -m ambient otomatik                          # sırası gelen varsa: albüm yap, paketle, gönder
python -m ambient otomatik --profil uyku --simdi    # o profilin albümü şimdi (sırası gelmemiş olsa da)
python -m ambient otomatik --plan                   # hangi gün hangi profil
```

**Kaldığı yerden devam eder.** Her adım `cikti/_otoyayin.json`'a, albümün günlüğü `cikti/_otoyayin/`'a,
RouteNote'ta hangi adımda kaldığı paketin `routenote_durum.json`'una yazılır. Giriş düşmüşse, pencere kapanmışsa ya
da bir hata olmuşsa bir sonraki çalışma oradan sürer. Yarım bir albüm varken yenisi başlamaz. Üç kez duran albüm
sekmedeki **Yeniden dene**'yi bekler.

**Durduğu yerler:**
- RouteNote'a giriş yoksa;
- sanatçı profili belirsizse;
- Smart Review telif / cover uyarısı verirse (taslak sana kalır);
- bir sayfa değişmişse.

Sebebini albümün satırına ve günlüğe yazar. Bot, sahte dinleme ya da başka hesap yok: yalnızca senin RouteNote
hesabına, senin sanatçılarınla yükler.

**Hız senin seçimin.** Spotify'ın spam filtresi toplu ve birbirine benzeyen "işlevsel" yüklemeleri (uyku / gürültü)
arar. Varsayılan hız (her profil 3 günde bir, günde 1 albüm) bile Yayın sekmesinin haftalık uyarı eşiğinin üstünde.
Hesabın ve sanatçı profillerin için risk sende; aralık sekmeden büyütülebilir.

Gereken: Chrome ve Playwright (`pip install -r requirements.txt` kurar). Playwright tarayıcı indirmez, açık Chrome
penceresine bağlanır.

## DistroKid

Otomatik yayının ikinci hattı: tek sanatçı, **10–15 parçalık ambient albümler**. Parça üretimi, AI izi kontrolü, kapak,
paket ve Spotify'da bulma RouteNote'takiyle aynıdır. Sırası, ayarları (`ayarlar.json` › `DISTROKID`) ve zamanlayıcısı
ayrıdır; birinde takılan albüm öbürünü durdurmaz.

> **Risk:** DistroKid'in kullanım şartları siteye script ya da robotla erişmeyi yasaklıyor ve hesabı haber vermeden
> kapatabileceğini söylüyor. Otomatik gönderim bu riski taşır. "Done'a sistem bassın" kapatılırsa son adım sana kalır,
> ama formu yine sistem doldurur. Riske girmemek için paketteki `DISTROKID.txt` ile elle yükleyebilirsin.

**Kurulum (DistroKid sekmesi, bir kez):**
1. **DistroKid penceresini aç**: ayrı bir Chrome profili (`.gecici/distrokid_chrome`). Girişi, kodu ve CAPTCHA'yı sen
   yaparsın; pencere açık kalır.
2. Sanatçı adını DistroKid'deki gibi, besteciyi gerçek yasal adınla gir ve kaydet. Sanatçının Spotify profili yoksa "yeni
   profil açılsın"ı işaretle; aynı adda birden çok sanatçı varsa Spotify linkini gir.
3. **Formu oku**: alanlar, planın izinleri, sanatçı ve beyanlar senin hesabında okunur. Hiçbir şey gönderilmez.
4. **Beyanlar:** DistroKid'in formun sonunda senin adına istediği sözler. Yalnızca metnini okuyup onayladıkların
   işaretlenir. Metin değişirse ya da yeni bir beyan çıkarsa sistem durur ve sana sorar.
5. **Şimdi bir albüm yap ve gönder** ya da zamanlayıcı ("regotty-ambient DistroKid", her saat; varsayılan 3 günde bir
   albüm).

**Göndermeden önce ve sonra:**
- Yayın tarihi gönderildiği gündür (formun izin verdiği en erken gün).
- **Ücretli ekler hep kapalıdır.** "Shazam" kutusu mağaza gibi durur ama ücretlidir (parça başına yıllık); o da kapalı
  kalır. Formda ödenecek tutar 0 değilse gönderilmez. Ayrıca hak beyanı isteyen Snapchat ve Roblox işaretlenmez.
- Bir mağazada aynı adda birden çok sanatçı varsa hangisinin sen olduğunu ayarlarda seçersin: var olan profil, yeni
  profil ya da "bu mağazaya gitmesin". Apple Music bazı adlarda yeni sanatçıya izin vermez; o zaman son seçenek kalır.
- DistroKid'de taslak yoktur: form her seferinde baştan doldurulur, sonra bütünüyle geri okunup paketle karşılaştırılır.
  Tek fark varsa gönderilmez.
- Ücretli eklerin hepsi kapatılır ve kapalı olduğu doğrulanır. Ödeme / plan yükseltme sayfası açılırsa durur.
- Her denemeden önce "My Music"e bakılır: aynı adlı yayın varsa ikinci kez gönderilmez. Done'a basılıp sonuç
  görünmezse yalnızca yeniden bakılır; **Gitmemiş, yeniden gönder** kararı senindir.
- Giriş yoksa, sanatçı hesapta ya da Spotify'da belirsizse, bir alan bulunamazsa, DistroKid uyarı verirse durur. Üç kez
  duran albüm **Yeniden dene**'yi bekler; **Vazgeç** sırayı sonraki albüme açar.

Beyan edilenler: özgün kayıt (cover değil), enstrümantal, explicit değil, AI hayır, söz / beste sende (rol: Music), Apple
Music'te icracı ve yapımcı sanatçının kendisi. Tür: Ambient varsa o, yoksa Electronic (alt tür Ambient); ikincisi New Age.
Önizleme başlangıcı forma girilmez, `DISTROKID.txt`'te yazar.

```bash
python -m ambient distrokid             # sırası geldiyse: albüm yap, paketle, gönder
python -m ambient distrokid --simdi     # şimdi yeni bir albüm (ya da yarım kalanı sürdür)
python -m ambient distrokid --plan      # eksikler ve sıradaki günler
```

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
| `SPOTIFY_CLIENT_ID` | Playlist Studio için Spotify uygulamasının Client ID'si (sır değildir; secret istenmez) | boş |

## Nasıl çalışır

| Dosya | Ne yapar |
|---|---|
| `ambient/beste.py` | Armoni (modlar, renk tonları, ses yürütme), form (giriş · A · B · A′ · C · kapanış), melodi motifleri, Brian Eno tarzı birbirine denk gelmeyen çan döngüleri |
| `ambient/enstruman.py` | Salamander Grand Piano (16 dinamik katmanı), VSCO 2 CE ve VCSL örnekleri. Her örneğin perdesi ölçülür; kaydından uzun notalar kaydın kendi sabit kısmından örülerek uzatılır (WSOLA) |
| `ambient/desenler.py` | Yeni melodi yazıcıları: ninni, Euclid arpeji, Markov piyano, faz döngüleri. Her nota, gerçekten çalındığı andaki akora oturtulur |
| `ambient/sentez.py` | Vital pad'leri ya da dalga tablosu pad'leri, Paulstretch hale, okyanus / yağmur / rüzgâr sentezi, beyaz / pembe / kahverengi gürültü ve fan, şarkı kâseleri, bant wow / flutter |
| `ambient/uretici.py` | Her tarzın enstrümanları, bus efektleri, salon / uzay / eko mekânları, 14 sakin referans parçanın ortalama dengesine EQ eşleme, mastering (tarza göre −15…−18 LUFS, −1 dBTP) |
| `ambient/eklenti.py` | VST3 yükleyici; bulunamayan her eklentinin yerine aynı parametreleri okuyan açık DSP eşdeğeri |
| `ambient/ai_izi.py` | Decoder tarağı testi (Afchar ve ark., "A Fourier Explanation of AI-music Artifacts", ISMIR 2025): z ≥ 1, tepe ≥ 5 dB ve ızgara kapsaması ≥ 0.6 ise şüphe |
| `ambient/yayin/` | Yayın paketi ve kapak çizimi (dış görsel kullanılmaz); `film_kapak.py` ve `ikon_kapak.py` Playlist Studio'nun rüya ve ikonlu kapakları, `album_kapak.py` yayınların rüya albüm kapağı (stil g) |
| `ambient/liste.py` | Playlist Studio'nun Spotify'sız kısmı: sandviç sıralama ve denetimi, ad / açıklama denetimi, liste kapağı, yayın durumları |
| `ambient/profil.py` | Otomatik yayının üç profili: tarzlar, albüm planı (10 farklı parça), albüm adı, hangi gün hangi profil |
| `ambient/otoyayin.py` | Otomatik yayın: üret → paketle → RouteNote → Spotify'da bul; ayarlar, durum, kilit, Windows zamanlayıcısı |
| `ambient/yayin/routenote.py` | RouteNote'un kendi sayfalarını kendi Chrome pencerende doldurur (Playwright), kaldığı adımdan sürer, isteniyorsa Distribute'a basar |
| `ambient/distrokid_yayin.py` | DistroKid hattı: 10–15 parçalık ambient albüm → paket → DistroKid; ayarlar, beyan onayları, sıra |
| `ambient/yayin/distrokid.py` | DistroKid'in yükleme formunu kendi Chrome pencerende doldurur, geri okuyup doğrular, gönderir, My Music'te arar; bütün alan adları dosyanın başında |
| `ambient/yayin/distrokid_paket.py` | Yayın paketini DistroKid'e çevirir: `distrokid.json` ve `DISTROKID.txt` |
| `ambient/spotify.py` | Spotify Web API istemcisi: PKCE girişi, anahtar yenileme, 429'da bekleme, liste kurma, 100'erli parça ekleme, kapak yükleme, otomatik doldurma için arama ve popüler listeler |
| `ambient/sunucu.py` + `web/` | Arayüz: sekmeli React sayfası (`web/dist` derlenmiş hâliyle depoda) ve onu sunan küçük Python sunucusu |

İkinci görüş kontrolleri isteğe bağlıdır ve ağırdır (PyTorch): `pip install -r requirements-kontrol.txt` ile SONICS
(Suno/Udio'ya karşı eğitilmiş dedektör) ve Audiobox Aesthetics (kalite puanı) de çalışır.

## Yayınlarken

- Paket kendisi hiçbir yere yüklemez. Yüklemeyi sen yaparsın ya da [Otomatik yayın](#otomatik-yayın-routenote) senin
  RouteNote hesabına, [DistroKid](#distrokid) hattı DistroKid hesabına, senin açtığın pencerede yapar.
- Yapay zekâ beyanı: üretken AI modeli kullanılmadı. Müzikli parçalarda kural tabanlı beste + gerçek kayıtlar,
  gürültü parçalarında sentezlenmiş gürültü / doğa sesi (açık DSP). Paket hangisinin geçerli olduğunu parçaya göre
  yazar. Formdaki "Ses" satırı parçanın gerçekten hangi araçlarla yapıldığını (eklenti ya da dahili eşdeğer) yazar.
- YouTube Content ID'yi açma. Parçalar CC0 ve kamu malı kayıtlarla çalındığı için uygun değil; Content ID gürültü ve
  doğa sesi kayıtlarını da genelde kabul etmez. Gerekçesi formda yazılı.
- Mağazalar çok sayıda benzer "uyku/odak" parçasının art arda yüklenmesini spam sayabiliyor. Her yayını farklı tarz,
  ton ve uzunlukta tut; az ama seçilmiş yayınla. Yayın sekmesi son 7 günde yüklenenleri sayar. Renk eşikleri (3+
  yükleme ya da 2+ gürültü sarı, 6+ ya da 3+ gürültü kırmızı) bizim önerimiz; Spotify'ın yayımlanmış bir sınırı değil.
- Gürültü parçaları en az 2 dakika olur: Spotify 2 dakikadan kısa gürültü / doğa sesi kayıtlarına telif ödemiyor.

## Testler ve doğrulama

```bash
python tests/hepsi.py     # bütün testler; pytest, ses kaydı ya da Spotify hesabı gerekmez
```

Son çalıştırma (24 Aralık 2026): **88 test geçti, 0 kaldı.** DistroKid sürücüsünün beş testi Chrome ister, ~3 dakika sürer.

| Dosya | Test | Neyi doğrular |
|---|---|---|
| `tests/test_desenler.py` | 6 | Yeni melodi yazıcıları, notalar düzeyinde: aynı tohum aynı parça, nota aralığı, akor uyumu, sakinlik, çeşitlilik, faz kayması, Euclid deseni |
| `tests/test_liste.py` | 26 | Sandviç kuralları 400 rastgele durumda (baş / son koruması, en az aralık, aynı sanatçı yok, tekrar yok, oran), kilitler, eşit aralık, aynı tohum aynı sıra, liste uzunluğu ve kesme sırası, yasak kelimeler, kapak boyutu, ikonlu ve rüya kapakları (her türe ayrı ikon, her sahne ve figür, aynı tohum aynı kapak), rüya albüm kapağı (baskı / tam, kâğıt rengi, aynı tohum aynı kapak), yayın durumları; otomatik doldurma: hedef sayı, havuz sıralaması, seçim kuralları, tema tahmini, sözlü parça ve liste adı süzgeci, engelli sanatçı, kullanılmış parçanın sona kalması, süre hedefi (önce uzun parçalar) ve kuralların sırayla gevşemesi, Studio kaydı (tanınmış parçalar ve listeye konan kendi parçaların) |
| `tests/test_spotify.py` | 21 | `requests` taklit edilir, gerçek Spotify'a gidilmez: PKCE (RFC 7636 örneği), giriş, anahtar yenileme, 401'de bir kez yenileyip yeniden deneme, 429'da `Retry-After` kadar bekleme, 403 mesajı, 100'erli ekleme, kapak yükleme, popüler liste arama (sözlü adlı listeler gizlenir), aramadan ve havuzdan doldurma, paralel bakış ve 429, sözlü ve kullanılmış parçaların atlanması, 5xx'te yalnızca okumanın yeniden denenmesi, sanatçı zinciri (bir sanatçıya iki kez uğranmaz, sanatçı başına sınır, uygun olmayan sanatçı girmez, aynı tohum aynı yol, başka tohum başka yol, çıkmazda görülenden sürer) |
| `tests/test_sunucu.py` | 12 | Arayüz sunucusu geçici klasörlerde, gerçek HTTP ile: uç noktalar, Spotify yönlendirmeleri, liste kurma, yayın durumları, otomatik doldurma (429'da ve 5xx'te bulunanlar korunur, süre hedefi), liste uzunluğu, kurulan listelerin kaydı, sanatçı engeli ve tekrarın sona kalması, otomatik yayın uçları (ayar doğrulama, hazır olmayan profil, günlük yolu), zincirle doldurma |
| `tests/test_otoyayin.py` | 10 | Üretici, paketleyici ve RouteNote taklit edilir: albüm planı (10 farklı parça, uyku tarzı ambient'e girmez, gürültüde her tür, 2 dk altı yok), albüm adı, hangi gün hangi profil, ayarlar (aynı sanatçı iki profilde olmaz, marka adı olmaz), baştan sona bir çalışma (AI izi şüpheli parça yeniden yapılır, paket ve form, yeni profil bir kez), duran albümün aynı yerden sürmesi, Spotify'da bulunan parçanın yalnızca kendi türüne girmesi, aramada henüz görünmeyen albümün sanatçı sayfasından bulunması, tür dışı tanınmış parçalar, RouteNote paketinin okunması |
| `tests/test_distrokid.py` | 13 | Ayarlar, beyan onayları, sıra (RouteNote'tan bağımsız), paket, baştan sona bir çalışma, üç duruş, belirsiz gönderim; sürücü gerçek Chrome'da, DistroKid'in yerine konan bir deneme formunda (`tests/distrokid_sahte.html`): 12 parçalık gönderim, ücretli ekler kapalı, onaysız beyan / ödeme sayfası / ikinci gönderim / yanlış sanatçı durdurur. Gerçek formda da çalıştı (Aralık 2026). DistroKid formu değiştirirse alan adları eskiyebilir; "Formu oku" kendi hesabında doğrular |

Testlerin dışında elle ölçülüp doğrulananlar:

- **Mevcut 12 tarz değişmedi.** Bu güncellemeden önce ve sonra beste, enstrüman paleti ve seviyelerin parmak izi aynı
  (375 anahtar). Eklentisiz çıktı bit bit aynı. `ambient/data/` ölçüm dosyalarına dokunulmadı.
- **Akor uyumu testi gerçekten yakalıyor:** `beste.uydur` bilerek bozulunca `test_desenler` kalıyor.
- **Yayın paketi:** müziksiz gürültü paketinde ve karışık pakette AI beyanı parçaya uygun; yayın kapakları eski kodla
  bayt bayt aynı.
- **Arayüz:** yedi sekme, 1440×900 ve 390×844 ekranda, dolu ve boş durumda: sayfa taşması yok, axe-core (WCAG 2 A/AA)
  ihlali yok. `npx tsc --noEmit` temiz.
- **Otomatik yayın, gerçek üretici ve paketleyiciyle:** ayrı bir çıktı klasöründe 2 gürültü parçası üretildi, AI izi
  temiz çıktı, tek yayın olarak paketlendi (FLAC, 3000×3000 kapak, form). RouteNote betiğinin okuduğu her alan
  (besteci, (C) / (P), label, tür, dosyalar, kapak) doğru çıktı. RouteNote'un kendisine bu adımda gidilmedi: sayfa
  seçicileri regotty-main'in ve YuE_Studio'nun canlı RouteNote sayfalarında doğrulanmış sürücülerinden alındı ve
  6 Aralık 2026'da kaydedilmiş RouteNote sayfalarıyla karşılaştırıldı (cover = `#No3`, söz = `#No1`, türler).
- **Yeni parçaların ölçümü** (bu makinede, gerçek eklentilerle, 3'er dakika):

| Parça | Tarz | Ses yüksekliği | Gerçek tepe | Audiobox PQ / CE |
|---|---|---|---|---|
| Drift | Uyku · Ninni | −18.0 LUFS | −1.03 dBTP | 7.55 / 6.60 |
| Warm Dream | Uyku · Faz Döngüleri | −18.0 LUFS | −1.02 dBTP | 7.83 / 6.62 |
| Nightfall | Gece Arpı (Euclid) | −16.99 LUFS | −1.03 dBTP | 7.92 / 7.22 |
| Lantern at Bedtime | Akan Piyano (Markov) | −16.5 LUFS | −1.03 dBTP | 7.91 / 7.11 |
| Steady Brown Noise for Relaxation | Gürültü · kahverengi | −20.05 LUFS | −6.53 dBTP | 4.78 / 2.99 |
| Steady Fan Sound | Gürültü · fan | −20.03 LUFS | −7.75 dBTP | 5.10 / 3.51 |
| Soft Ocean Waves | Gürültü · okyanus | −20.05 LUFS | −4.52 dBTP | 6.43 / 4.06 |

Yedisinde de AI izi kontrolü temiz. Gürültülerde 3 saniyelik pencerelerle ses yüksekliği (giriş / çıkış hariç):
kahverengi −20.9…−19.1 LUFS (sapma 0.46), fan sapma 0.62, okyanus sapma 1.34 (dalgalar yüzünden; crest faktörü
17.8 dB'e çıkıyor). 13 dakikalık pembe gürültü üç parça hâlinde üretilir: eklerin çevresinde 1 saniyelik ses
yüksekliği −19.5…−21.5 LUFS arasında, çukur yok. Karşılaştırma için eski tarzlarda 1 dakikalık örnek: Sakin Piyano
7.68 / 6.67, Derin Uyku 7.36 / 5.84.

Audiobox Aesthetics (PQ: üretim kalitesi, CE: içerikten alınan keyif) müzik ve konuşmayla eğitilmiş bir model; gürültü
parçalarındaki düşük puan bir kalite hükmü değildir. Bu tablo ölçümdür, "iyi ses" iddiası değildir.

**Yalnızca kulakla doğrulanabilecekler.** Bunlar henüz dinlenerek onaylanmadı:

- Dört yeni uyku tarzının gerçekten sakin, hoş ve uykuya uygun olup olmadığı: ninnide soru-cevap hissi, faz
  döngülerinde seslerin kayıp yeniden buluşmasının duyulması, Euclid arpejinin akıcılığı, Markov piyanonun gezinirken
  dağılmaması.
- Gürültülerin rengi; ıslık, vızıltı ya da fark edilen bir tekrar olup olmadığı; fanın gerçek bir fana benzeyip
  benzemediği.
- Okyanus sesindeki dalga kabarmalarının uyutup uyutmadığı ya da uyandırıp uyandırmadığı.
- Uzun gürültü parçalarındaki eklerin duyulup duyulmadığı (ölçümde çukur yok; kulak daha hassas olabilir).
- Kapakların ve önerilen liste adlarının beğenilip beğenilmediği.

**Tekrarlanabilirlik.** Aynı tohum aynı besteyi, aynı enstrüman seçimini ve aynı seviyeleri verir; eklentisiz
(`AMBIENT_EKLENTISIZ=1`) çıktı bit bit aynıdır. Gerçek eklentilerle (Vital, Valhalla, FabFilter) iki çalıştırma arasında
yaklaşık −37 dB'lik çok küçük bir fark kalır, çünkü eklentiler bit düzeyinde deterministik değil. Bu güncellemeden
önce de böyleydi.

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
npx tsc --noEmit # tip denetimi (önce bir kez: npm i --no-save @types/react@19 @types/react-dom@19)
npm run build    # web/dist'i yeniden yazar
```

Arayüzü kullanmak için Node gerekmez; derlenmiş hâli `web/dist` içinde.

**Reborn içinde:** Sayfa `?gomulu=1` ile açılınca (Reborn'un sol menüsü böyle açar) kendi menüsünü gizler, Reborn'un
renklerini kullanır ve onunla haberleşir: sekme değişince menü de değişir, aynı anda tek çalar çalar. Kod: `web/src/gomulu.ts`,
renkler `web/src/tema.css` içinde `html.gomulu`. Tek başına açılınca hiçbir şey değişmez.

## Sorun giderme

- **`durum` "kütüphane EKSİK" diyor:** `python -m ambient kutuphane` çalıştır. Kesilirse yeniden başlat, kaldığı yerden
  devam eder.
- **MP3 çıkmıyor, paket hata veriyor:** ffmpeg kurulu değil ya da PATH'te değil.
- **Bir eklenti yüklenemiyor:** otomatik olarak dahili eşdeğeri kullanılır. Tamamen kapatmak için
  `AMBIENT_EKLENTISIZ=1`.
- **Port dolu:** `baslat.bat --port 8800`. Spotify kullanıyorsan bu portun redirect adresini de Dashboard'a ekle.
- **Spotify'a bağlanmıyor:** sayfa `localhost` ile açıksa http://127.0.0.1:8765 ile aç; redirect adresi Dashboard'dakiyle
  harfi harfine aynı olmalı. Liste kurarken 403: geliştirici modu sınırları (Premium sahip, en çok 5 kullanıcı); o
  zaman **URI listesini kopyala**.
- **Kapakta font farklı:** Windows dışında Bahnschrift / Segoe UI yerine en yakın font (Helvetica, Arial, DejaVu)
  kullanılır.
