# Gizli Anahtar Sızıntısı Yanıtı

Bu belge kısa bir yanıt planıdır.

## 1. Tespit

- CI `Secret scan` job'u veya `scripts/gizli_anahtar_tara.py` çıktısına bak.
- Bulgu biçimi: `ANAHTAR: dosya:satir (desen)` veya `GİZLİ DOSYA: dosya`.

## 2. Durdur

- Sızan anahtarı hemen iptal et veya döndür (rotate).
- Etkilenen serviste yeni anahtar üret.
- 5 sağlayıcının rotasyon adımları ve yerel keyring güncellemesi: `docs/ANAHTAR-ROTASYONU.md`.

## 3. Temizle

- Anahtarı dosyadan sil.
- Gerekirse geçmişi temizle; yalnız gerektiğinde ve dikkatle yap.
- Yeni anahtarı repoya koyma. Ortam değişkeni veya yerel ayar kullan.

## 4. Doğrula

- `python3 scripts/gizli_anahtar_tara.py` komutunu çalıştır.
- İlgili testleri çalıştır.
- `MANIFEST.sha256` ve `dogrulama/WORKLOG.md` dosyalarını güncelle.

## 5. Kayıt

- Ne sızdığını, ne zaman fark edildiğini ve hangi anahtarın döndürüldüğünü `dogrulama/WORKLOG.md` içine yaz.
- Canlı anahtar değerini WORKLOG'a yazma.
