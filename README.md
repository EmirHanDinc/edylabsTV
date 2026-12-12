# Kendi M3U kanal listem

Kanalları `panel.html` üzerinden yönetirsin. Panel listeyi `channels.json` dosyasına kaydeder. GitHub Actions bu dosyadan `playlist.m3u` üretir ve her sabah linkleri kontrol edip sonucu `status.json` dosyasına yazar.

## Kurulum (bir kerelik, ~10 dk)

1. **Repo aç:** GitHub'da yeni bir **public** repo oluştur (örnek: `kanallarim`).
2. **Dosyaları yükle:** Add file → Upload files ile `panel.html`, `build.py`, `channels.json`, `README.md` dosyalarını yükle.
   Workflow dosyası için: Add file → Create new file, dosya adı olarak `.github/workflows/build.yml` yaz ve içeriğini yapıştır. (Gizli klasörler sürükle-bırakta bazen atlanır.)
3. **Pages'i aç:** Settings → Pages → Source: *Deploy from a branch*, Branch: `main`, klasör: `/ (root)` → Save.
4. **Token oluştur:** Profil → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate new token.
   - Repository access: *Only select repositories* → sadece `kanallarim`
   - Permissions → Repository: **Contents: Read and write**, **Actions: Read and write**
5. **Paneli aç:** `https://KULLANICI_ADIN.github.io/kanallarim/panel.html`
   Kullanıcı adını, repo adını ve token'ı gir, sonra "Bağlan ve yükle"ye bas.
6. **Kanalları ekle:** "iptv-org'dan içe aktar" ile Türk kanallarını seç ya da elle ekle. Son olarak **Kaydet ve yayınla**'ya bas.

## Oynatıcıya girilecek adres

```
https://KULLANICI_ADIN.github.io/kanallarim/playlist.m3u
```

Pages adresinde sorun yaşarsan raw adresi kullanabilirsin:
`https://raw.githubusercontent.com/KULLANICI_ADIN/kanallarim/main/playlist.m3u`

## Bilmen gerekenler

- **Kapattığın kanallar** listede kalır ama playlist'e yazılmaz.
- **Kırmızı nokta**, son link kontrolünde yanıt alınamadığı anlamına gelir. Kontrol GitHub'ın yurt dışındaki sunucularından yapıldığı için, sadece Türkiye'den açılan yayınlar kırmızı görünüp sende çalışabilir. Bu yüzden kırmızı kanallar otomatik silinmez; karar senin.
- **Paneldeki "Test" butonu** bazı yayınları açamaz, çünkü bu yayınlar tarayıcıdan erişimi (CORS) engelliyor. Aynı yayınlar VLC'de ve IPTV uygulamalarında çalışır.
- **Token** sadece senin tarayıcında saklanır. Panel sayfası herkese açık olsa da token olmadan kimse bir şey değiştiremez.
- **Actions push edemiyorsa:** Settings → Actions → General → Workflow permissions → *Read and write permissions*.
- **Sadece herkese açık, ücretsiz yayınları ekle.** Ücretli platformların yayınlarını ekleme.
