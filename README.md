<div align="center">

<img src="docs/banner.svg" alt="edylabs TV" width="100%">

<br><br>

![GitHub Pages](https://img.shields.io/badge/Panel-GitHub%20Pages-222?style=for-the-badge&logo=github&logoColor=white)
![Cloudflare Workers](https://img.shields.io/badge/Sunucu-Cloudflare%20Workers-F38020?style=for-the-badge&logo=cloudflare&logoColor=white)
![Xtream Codes](https://img.shields.io/badge/API-Xtream%20Codes-e30a17?style=for-the-badge)
![Ücretsiz](https://img.shields.io/badge/Maliyet-0%20₺-22c55e?style=for-the-badge)

**[Özellikler](#-özellikler)** · **[Ekran görüntüleri](#-ekran-görüntüleri)** · **[Kurulum](#-kurulum)** · **[Kullanım](#-kullanım)** · **[Linkler](#-linkler)** · **[Sorun giderme](#-sorun-giderme)**

</div>

<br>

## ✨ Özellikler

<table>
<tr>
<td width="50%" valign="top">

### 📺 Kanallar
Sürükle-bırak sıralama, toplu açma/kapatma, kanalları panelde test etme, iptv-org'dan tek tıkla içe aktarma, her sabah otomatik link kontrolü.

</td>
<td width="50%" valign="top">

### 🎬 Filmler ve 🎞️ Diziler
Afişli kartlar, sezon ve bölüm yönetimi, adresleri yapıştırarak toplu bölüm ekleme. Uygulamada ayrı **Filmler** ve **Diziler** bölümlerinde görünürler.

</td>
</tr>
<tr>
<td valign="top">

### 🏷️ Kategoriler
Kanal, film ve dizi için ayrı kategoriler. Kategorileri yeniden adlandırabilir ve sıralayabilirsin. Her satırda kategoriyi doğrudan değiştirebileceğin bir menü var.

</td>
<td valign="top">

### 👥 Kullanıcılar
Kişiye özel kullanıcı adı ve şifre, bitiş tarihi, paket seçimi (kanal/film/dizi), tek tıkla **+1 ay** uzatma, giriş bilgilerini tek mesaj olarak kopyalama.

</td>
</tr>
<tr>
<td valign="top">

### 📡 Yayın akışı, yedek adres, cihaz sınırı
Her gün yayın akışı (EPG) otomatik indirilip kanallarla eşleştirilir. Kanallara yedek adres eklenebilir: ana adres düşünce sistem 3 saat içinde yedeğe geçer. Hiçbir adresi çalışmayan kanal için kaynak listelerde çalışan link otomatik aranır. D1 bağlıysa cihaz sınırı uygulanır ve panelde son görülme ile cihazlar görünür.

</td>
<td valign="top">

### 🔐 Güvenlik
Panel girişi kendi şifrenle. Token ve kullanıcı listesi **AES-256** ile şifreli tutuluyor, bu yüzden repo public olsa da okunamaz.

</td>
</tr>
<tr>
<td colspan="2" valign="top">

### ⚡ Sunucusuz
GitHub Pages, GitHub Actions ve Cloudflare Workers. Sunucu kiralaman, bakım yapman ya da ödeme yapman gerekmiyor.

</td>
</tr>
</table>

<br>

## 📸 Ekran görüntüleri

<table>
<tr>
<td width="50%"><img src="docs/kanallar.jpg" alt="Kanallar"><p align="center"><b>Kanallar</b></p></td>
<td width="50%"><img src="docs/kullanicilar.jpg" alt="Kullanıcılar"><p align="center"><b>Kullanıcılar</b></p></td>
</tr>
<tr>
<td><img src="docs/filmler.jpg" alt="Filmler"><p align="center"><b>Filmler</b></p></td>
<td><img src="docs/diziler.jpg" alt="Diziler"><p align="center"><b>Dizi ve bölümler</b></p></td>
</tr>
<tr>
<td><img src="docs/kategoriler.jpg" alt="Kategoriler"><p align="center"><b>Kategoriler</b></p></td>
<td><img src="docs/linkler.jpg" alt="Playlist linkleri"><p align="center"><b>Playlist linkleri</b></p></td>
</tr>
</table>

<details>
<summary><b>📱 Mobil görünüm ve giriş ekranı</b></summary>
<br>
<p align="center">
<img src="docs/mobil.jpg" alt="Mobil" width="260">
&nbsp;&nbsp;&nbsp;
<img src="docs/giris.jpg" alt="Giriş" width="520">
</p>
</details>

<sub>Görüntülerdeki kanal adresleri, filmler ve kullanıcılar örnektir.</sub>

<br>

## 🧭 Nasıl çalışır

```mermaid
flowchart LR
    P["🖥️ Panel<br/><sub>panel.html</sub>"] -- kaydet --> R[("📦 GitHub reposu<br/><sub>channels.json · users.enc.json</sub>")]
    R -- "her kayıtta<br/>ve her sabah" --> A["⚙️ GitHub Actions<br/><sub>build.py</sub>"]
    A -- "m3u + link kontrolü" --> R
    R --> G["🌐 GitHub Pages<br/><sub>playlist.m3u</sub>"]
    R --> W["☁️ Cloudflare Worker<br/><sub>Xtream API</sub>"]
    W --> U["📺 IPTV uygulamaları"]
    G --> U

    style P fill:#e30a17,color:#fff,stroke:#e30a17
    style W fill:#F38020,color:#fff,stroke:#F38020
```

| Parça | Görevi |
|:--|:--|
| 🖥️ **Panel** | Kanal, film, dizi ve kullanıcıları yönettiğin arayüz |
| 📦 **Repo** | Tüm verinin durduğu yer (`channels.json`, şifreli `users.enc.json`) |
| ⚙️ **Actions** | M3U dosyalarını üretir, her sabah 07:00'de linkleri kontrol eder |
| ☁️ **Worker** | Uygulamalara Xtream sunucusu gibi cevap verir. Kullanıcı girişini, bitiş tarihini ve paketi kontrol eder |

<br>

## 🚀 Kurulum

> [!NOTE]
> Toplam süre yaklaşık **20 dakika**. Gerekenler: bir GitHub hesabı ve bir Cloudflare hesabı (ikisi de ücretsiz).

<details open>
<summary><h3>1️⃣ GitHub reposu</h3></summary>

1. [github.com/new](https://github.com/new) adresinden **public** bir repo oluştur.
2. **Add file → Upload files** ile `panel.html`, `build.py`, `README.md` dosyalarını ve `docs/` klasörünü yükle.
3. **Add file → Create new file** ile dosya adına `.github/workflows/build.yml` yaz ve içeriğini yapıştır.
4. **Settings → Actions → General → Workflow permissions** bölümünde **Read and write permissions** seçeneğini işaretle.

> [!TIP]
> Adı nokta ile başlayan klasörler (`.github`) sürükle-bırakta atlanabilir. Bu yüzden workflow dosyasını her zaman elle oluştur.

</details>

<details open>
<summary><h3>2️⃣ GitHub Pages</h3></summary>

**Settings → Pages** → Source: **Deploy from a branch** → `main` / `(root)` → **Save**

1–2 dakika sonra panel şu adreste açılır:
```
https://KULLANICI_ADIN.github.io/REPO_ADIN/panel.html
```

</details>

<details open>
<summary><h3>3️⃣ Erişim token'ı</h3></summary>

[github.com/settings/personal-access-tokens/new](https://github.com/settings/personal-access-tokens/new) → **Fine-grained token**

| Alan | Değer |
|:--|:--|
| Token name | `kanal-paneli` |
| Expiration | En uzun süre |
| Repository access | **Only select repositories** → sadece bu repo |
| Contents | ✅ Read and write |
| Actions | ✅ Read and write |

> [!IMPORTANT]
> Token sadece bir kez gösterilir, hemen kopyala. Kimseyle paylaşma ve sohbete yapıştırma.

</details>

<details open>
<summary><h3>4️⃣ Panel ilk kurulumu</h3></summary>

Paneli aç. İlk açılışta gelen ekranda GitHub kullanıcı adını, repo adını, token'ı ve **panel şifreni** (en az 10 karakter) gir.

Bundan sonra her cihazda sadece şifre sorulur. ✅

</details>

<details open>
<summary><h3>5️⃣ Xtream sunucusu (Cloudflare Worker)</h3></summary>

1. [dash.cloudflare.com](https://dash.cloudflare.com) → **Workers & Pages → Create → Create Worker → Start with Hello World**. Bir ad ver (örneğin `tv`) ve **Deploy**'a bas.
2. **Edit code** → editördeki her şeyi sil → `worker.js` içeriğini yapıştır → **Deploy**.
3. **Settings → Variables and Secrets** bölümüne şunları ekle:

| Ad | Tür | Değer |
|:--|:--:|:--|
| `DATA_URL` | Text | `https://raw.githubusercontent.com/KULLANICI_ADIN/REPO_ADIN/main/channels.json` |
| `XT_USER` | Text | Yönetici kullanıcı adın |
| `XT_PASS` | 🔒 Secret | Yönetici şifren |
| `USERS_KEY` | 🔒 Secret | 6. adımda panelden alınacak |

> [!WARNING]
> Worker'ı oluştururken **Git bağlantısı ya da şablon seçme**. Git'e bağlı Worker'lar panelde düzenlenemez ve editör salt okunur açılır.

> [!TIP]
> **Kısa adres için:** Worker'ın adını `tv` yap ve **Workers & Pages → Subdomain → Change** ile hesap alt alan adını değiştir. Sonuç: `https://tv.edylabs.workers.dev`

</details>

<details open>
<summary><h3>6️⃣ Kullanıcı sistemi</h3></summary>

1. Panelde **Kullanıcılar → Başlat**'a bas ve panel şifreni gir.
2. Sayfanın altındaki **USERS_KEY → Kopyala**'ya bas ve değeri Cloudflare'e Secret olarak ekle.
3. **Xtream sunucusu** alanına Worker adresini yaz ve kaydet.

🎉 **Temel kurulum tamam!**

</details>

<details open>
<summary><h3>7️⃣ Cihaz sınırı ve son görülme (D1)</h3></summary>

1. Cloudflare → **Storage & Databases → D1 → Create database** → ad: `edylabs-tv` → **Create**.
2. Worker → **Settings → Bindings → Add → D1 database** → Variable name: **`DB`**, Database: `edylabs-tv` → **Deploy**.
3. Kontrol: `/durum` sayfasında **cihaz_siniri: AÇIK** yazmalı.

> [!NOTE]
> Tablo ilk istekte otomatik oluşur. Bir cihaz son **180 dakika** içinde bağlandıysa aktif sayılır. Süreyi değiştirmek için Worker'a `DEVICE_WINDOW_MIN` değişkenini (dakika) ekleyebilirsin.

</details>

<br>

## 📖 Kullanım

> [!IMPORTANT]
> Kanal, film, dizi ve kategori değişiklikleri, en üstteki **Kaydet ve yayınla** butonuna basana kadar yayınlanmaz. **Kullanıcılar** sayfasındaki değişiklikler ise anında kaydedilir.

**Durum göstergesi**

| | Anlamı |
|:--:|:--|
| 🟡 | **Playlist hazırlanıyor…** GitHub Actions çalışıyor (1–2 dk) |
| 🟢 | **Playlist güncel**, liste yayında |
| 🔴 | **Son işlem hata verdi.** Ayrıntı için göstergeye tıkla |

**Kanal durumları:** 🟢 son kontrolde çalıştı · 🔴 yanıt vermedi · ⚪ henüz kontrol edilmedi

<details>
<summary><b>📺 Kanallar</b></summary>
<br>

| İşlem | Nasıl |
|:--|:--|
| Kanal ekle | **+ Kanal ekle** → ad, kategori, `.m3u8` adresi, logo, kanal no |
| İçe aktar | iptv-org Türkiye listesi, bir M3U adresi ya da M3U metni yapıştırarak |
| Sırala | Satırı soldaki ⠿ tutamaçtan sürükle |
| Toplu işlem | Satırları seç → Aç / Kapat / Kategoriye taşı / Sil |
| Test | ▶ butonu yayını panelin içinde açar |
| Link bul | Çalışmayan kanalı kaynak listelerde (iptv-org vb.) arar, adayları test eder; çalışanı ana adres ya da yedek yapar. Tarama sonrası, toplu seçimde ya da kanal düzenleme ekranında |
| Yayınları tara | Kanalları gerçek izleyici gibi açar: liste, kalite, görüntü verisi ve yayının ilerleyip ilerlemediği kontrol edilir. Seçili kanal varsa sadece onlar, yoksa görünenler taranır |

</details>

<details>
<summary><b>🎬 Filmler</b></summary>
<br>

**+ Film ekle** → ad, yıl, kategori, afiş, video adresi (`.mp4` · `.m3u8` · `.mkv`)

> [!NOTE]
> Video adresinin tarayıcıda açınca **doğrudan videoyu** oynatması gerekiyor. Web sayfası ya da görsel linki çalışmaz.

</details>

<details>
<summary><b>🎞️ Diziler</b></summary>
<br>

1. **+ Dizi ekle** → ad, kategori, afiş
2. **Toplu bölüm ekle** → sezonu ve başlangıç bölümünü yaz, linkleri alt alta yapıştır:
   ```
   https://ornek.com/bolum1.mp4
   Pilot | https://ornek.com/bolum2.mp4
   ```
3. Bölümler oynatıcıda sezonlara göre gruplanır.

</details>

<details>
<summary><b>👥 Kullanıcılar</b></summary>
<br>

| İşlem | Nasıl |
|:--|:--|
| ➕ Yeni kullanıcı | Ad, şifre (**Üret** ile rastgele), süre, paket, cihaz sayısı |
| 📅 Süre uzatma | Satırdaki **+1 ay** |
| 🔘 Açma / kapatma | Satırdaki anahtar |
| 📋 Bilgileri gönderme | Kopyala simgesi. Sunucu, kullanıcı adı, şifre, bitiş tarihi ve M3U linki tek mesajda gelir |
| 📦 Paket | Kanal / Film / Dizi: hangilerini görebileceğini seçersin |

Değişiklikler **1–2 dakika** içinde sunucuda geçerli olur.

</details>

<details>
<summary><b>⌨️ Klavye kısayolları</b></summary>
<br>

| Kısayol | İşlem |
|:--|:--|
| <kbd>Ctrl</kbd> / <kbd>⌘</kbd> + <kbd>S</kbd> | Kaydet ve yayınla |
| <kbd>Ctrl</kbd> / <kbd>⌘</kbd> + <kbd>Z</kbd> | Geri al |
| <kbd>/</kbd> | Aramaya odaklan |

</details>

<br>

## 🔗 Linkler

### 👤 Kullanıcılara verilecek bilgiler

<table>
<tr>
<th>⭐ Xtream girişi (önerilen)</th>
<th>M3U linki</th>
</tr>
<tr>
<td valign="top">

Canlı TV, Filmler ve Diziler **ayrı bölümlerde** görünür.

```
Sunucu:   https://WORKER_ADRESIN
Kullanıcı: (panelden)
Şifre:     (panelden)
```

</td>
<td valign="top">

Xtream girişi olmayan uygulamalar için. Linkler **kişiye özel**.

```
https://WORKER_ADRESIN/get.php
  ?username=KULLANICI
  &password=SIFRE
  &type=m3u_plus
```

</td>
</tr>
</table>

> [!TIP]
> Bu bilgileri elle yazmana gerek yok. Paneldeki kopyala simgesi hepsini hazır bir mesaj olarak verir.

### 🛠️ Yönetim

| | Adres |
|:--|:--|
| 🖥️ Panel | `https://KULLANICI_ADIN.github.io/REPO_ADIN/panel.html` |
| ⚙️ Actions | `https://github.com/KULLANICI_ADIN/REPO_ADIN/actions` |

> [!CAUTION]
> `playlist.m3u`, `kanallar.m3u`, `filmler.m3u` ve `diziler.m3u` dosyaları GitHub Pages'te **şifresiz** yayınlanıyor, linki bilen herkes açabilir. Başkalarına her zaman Xtream bilgilerini ya da kişiye özel M3U linkini ver.

<details>
<summary><b>☁️ Worker uç noktaları</b></summary>
<br>

| Yol | Açıklama |
|:--|:--|
| `/player_api.php` | Xtream API: giriş, kategoriler, kanallar, filmler, diziler |
| `/get.php` | Kişiye özel M3U listesi |
| `/xmltv.php` | EPG (Ayarlar'da tanımlıysa) |
| `/live/…` · `/movie/…` · `/series/…` | Yayın adresleri. Giriş kontrolünden sonra asıl kaynağa yönlendirir |

</details>

<br>

## 🔧 Bakım

| Ne zaman | Ne yapılır |
|:--|:--|
| 🔑 Token'ın süresi dolduğunda | GitHub'dan yeni token al → **Ayarlar → Token'ı yenile** |
| 🔒 Şifreyi değiştirmek istediğinde | **Ayarlar → Panel şifresini değiştir** |
| 🆘 Şifreni unuttuğunda | Giriş ekranında **Yeniden kur**. ⚠️ Mevcut USERS_KEY değerini bilmiyorsan kullanıcı listesi kaybolur |
| 🆕 Kod güncellemesi geldiğinde | `panel.html` ve `build.py` dosyalarını GitHub'a, `worker.js` dosyasını Cloudflare'e yükle |

<br>

## 🩺 Sorun giderme

<details>
<summary><b>Panelin eski hali açılıyor</b></summary>
<br>
Tarayıcı önbelleği. Adresin sonuna <code>?v=2</code> ekle ya da başka bir tarayıcıda aç. Safari'de: <b>Develop → Empty Caches</b>.
</details>

<details>
<summary><b><code>playlist.m3u</code> 404 veriyor</b></summary>
<br>
Panelden henüz kayıt yapılmamış ya da Actions bitmemiş. <b>Kaydet ve yayınla</b>'ya bas ve 2–3 dakika bekle.
</details>

<details>
<summary><b>Durum göstergesi "hata verdi" diyor</b></summary>
<br>
Göstergeye tıklayıp ayrıntıyı aç. Push hatasıysa: <b>Settings → Actions → Workflow permissions → Read and write</b>. Actions sekmesinde hiç iş yoksa <code>build.yml</code> yanlış yerdedir. Doğru yol: <code>.github/workflows/build.yml</code>.
</details>

<details>
<summary><b>Kaydederken ya da link kontrolünde izin hatası</b></summary>
<br>
Token'da <b>Contents: Read and write</b> (kaydetme için) ya da <b>Actions: Read and write</b> (link kontrolü için) izni eksik.
</details>

<details>
<summary><b>Uygulamada "Kullanıcı adı ya da şifre hatalı"</b></summary>
<br>
Cloudflare'deki <code>USERS_KEY</code> paneldekiyle birebir aynı değil (baştaki ya da sondaki boşluklara dikkat et) ya da Worker kodu eski sürüm.
</details>

<details>
<summary><b>Cloudflare editörü salt okunur açılıyor</b></summary>
<br>
Bir sürüm (version) ekranındasın. Worker sayfasında sağ üstteki <b>Edit code</b>'a bas. Worker Git'e bağlıysa sil ve <b>Hello World</b> ile yeniden oluştur (aynı adı verirsen adres değişmez).
</details>

<details>
<summary><b>Tarama sonuçları ne anlama geliyor?</b></summary>
<br>

| Sonuç | Anlamı |
|:--|:--|
| 🟢 Yayında | Liste açıldı, video parçasında görüntü verisi var, yayın ilerliyor |
| 🟠 Yedekte | Ana adres çalışmıyor, yedek adres kullanılıyor |
| 🔴 Donmuş | Liste açılıyor ama birkaç saniyede ilerlemiyor |
| 🔴 Erişim engelli | Sunucu reddetti (403): bölge kısıtı ya da süresi dolmuş link |
| 🔴 Bulunamadı | Adres artık yok (404) |
| 🔴 Boş liste / Görüntü yok | Liste var ama içinde oynatılabilir video yok |
| 🔴 Canlı değil | Bitmiş bir kayıt, canlı yayın değil |
| 🔴 Yayın değil | Adres bir web sayfası ya da başka bir dosya |
| 🔴 Zaman aşımı | Sunucu 9 saniyede cevap vermedi |

Panelden yapılan tarama Cloudflare üzerinden, otomatik kontrol GitHub sunucularından yapılır. Tarama çubuğunda hangi konumdan tarandığı yazar.
</details>

<details>
<summary><b>Kanal 🔴 görünüyor ama çalışıyor</b></summary>
<br>
Link kontrolü GitHub'ın yurt dışındaki sunucularından yapılıyor. Türkiye'ye kısıtlı yayınlar orada yanıt vermeyebilir.
</details>

<details>
<summary><b>Test butonu yayını açmıyor</b></summary>
<br>
Bazı sunucular tarayıcıdan erişimi (CORS) engelliyor. Tarayıcılar <code>.mkv</code> dosyalarını da oynatamıyor. VLC'de dene.
</details>

<details>
<summary><b>M3U ile eklenince Diziler bölümü boş</b></summary>
<br>
Normal. M3U'da her şey Canlı TV'ye düşer. Ayrı Filmler ve Diziler bölümleri için <b>Xtream girişini</b> kullan.
</details>

<br>

## 🛡️ Güvenlik

| | |
|:--:|:--|
| 🔑 | Panel şifresi hiçbir yere gönderilmez. PBKDF2 (600.000 tur) ile anahtara dönüştürülür ve token'ı **AES-256-GCM** ile şifreler |
| 👥 | Kullanıcı listesi `USERS_KEY` ile şifrelenir. Repo public olsa da okunamaz |
| 🚫 | 5 hatalı girişte panel girişi 30 saniye kilitlenir |
| 📝 | **USERS_KEY'i güvenli bir yere not et.** Sıfırdan kurulumda kullanıcı listesini kurtarmanın tek yolu bu |

<br>

## ⚠️ Sınırlamalar

- **Cihaz sayısı bilgi amaçlıdır.** Uygulamaya bildirilir ama aynı anda bağlı cihazlar sayılmaz.
- **Yayınlar aracı sunucudan geçmez.** Worker girişi kontrol edip asıl kaynağa yönlendirir.
- **Gecikme:** Kanal değişiklikleri 1–5 dakikada, kullanıcı değişiklikleri 1–2 dakikada yansır.
- **Dizi bölümleri** otomatik link kontrolüne dahil değildir.
- **Ek satırlar:** Referrer gibi ek satır gerektiren kanallar Xtream üzerinden açılmayabilir.

<br>

## ⚖️ Yasal not

> [!CAUTION]
> Bu sistem bir **araçtır**. İçine ne koyduğun senin sorumluluğundadır.
> - Yalnızca kanalların herkese açık olarak yayınladığı akışları, kendi videolarını ya da telif süresi dolmuş içerikleri ekle.
> - Ücretli platform yayınlarını, sinema filmlerini ve dijital platform dizilerini izinsiz eklemek ve paylaşmak, para alınmasa bile **FSEK** ve **TCK** kapsamında suçtur.
> - Yayınları ücret karşılığında iletmek, **RTÜK** platform işletmeciliği yetkisi ve yayıncılarla anlaşma gerektirir.

<br>

<div align="center">
<sub>edylabs tarafından ❤️ ile yapıldı</sub>
</div>
