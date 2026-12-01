# aday-25→28 doğrulama rehberi (2026-11-10)

Son dört aday (25 hijyen+ruff kapısı, 26 #4-sil+OCR incelemesi, 27 B904/B905/B007,
28 test-düzeneği cwd-bağımsızlığı) **uygulama davranışını değiştirmez**; iki istisna
aşağıda. Bu rehber tek geçişte doğrulama adımlarını verir.

## 1. Teslim

- Drive ID: `1v6gTlyHfJKhEwsOBeL05WapCK9uUzPbe` (aday-28; 246 dosya, 16.656.974 B)
- sha256: `6738788f44f4419f660ed729fb3acc36830e4c751bb7ab526feb8f588d1c3782`
- İndirme:
  `curl -L -o pdf-chat-debian13-ikinci-kaynak.zip "https://drive.usercontent.google.com/download?id=1v6gTlyHfJKhEwsOBeL05WapCK9uUzPbe&export=download&confirm=t"`
- Sandbox taraflı yapılmış çıkarım-denetimi: zip 246 dosya, tüm src `py_compile` OK,
  `*.sh` 755, kök varlıkları (ruff.toml/Dockerfile/requirements*/pdf-chat.sh) yerinde.

## 2. Doğrulama (kullanıcı makinesi)

```bash
unzip -o pdf-chat-debian13-ikinci-kaynak.zip
cd pdf-chat
python3 -m ruff check .        # → All checks passed!  (kapı 10 kural ailesiyle)
bash pdf-chat.sh --test        # faz-1 ekransız + faz-2 Xvfb 5 grup; ~12 dk
```

Beklenen: faz-1 ve faz-2 yeşil (aday-24 zincir-3 baseline: 2346P/866S + 3207P/6S;
sayılar test eklenmesinden birkaç puan oynayabilir: 25-28'de 3 pin-testi eklendi,
tiktoken testi paketli ortamda aynen KOŞAR — skip yalnız cache'siz çıplak ortamda).

## 3. Bilinçli davranış farkları (yalnız 2)

1. **zip strict=True** (16 siteden paralel-liste olanları): yanlış boyutlu paralel
   liste artık sessiz kısaltma yerine ValueError — gizli bug'ı erken gösterir.
   Kasıtlı kısaltma siteleri strict=False + yorumlu.
2. **Hata-zincirleri (B904)**: OCR guard-raise'ler `from None` (bütünlük/iptal
   override'ı) — traceback'te özgün sayfa-hatası gürültüsü görünmez; PDF-şifreli/
   bozuk ve yerel-model raise'leri `from e` — sebep görünür.

## 4. Sorun olursa

- Geri dönüş: Drive çöptündeki aday-24 (`1_lLORVd_IbgEWTuAk2AZ-bUK4AFYFKoj`)
  geri alınabilir; ya da değişiklikler yalnız test/kod-hijyen olduğundan tek dosya
  geri alma yeterli olabilir (README aday-25…28 bölümlerinde dosya-envanteri var).
- Testler artık her cwd'den aynı koşar (kök veya src/ fark etmez; REPO_KOK çapası).

## 5. Sandbox'ta doğrulanamayan ve nedeni

`--test` Docker ister; aday-29 sırasında geliştirme sandbox'ında docker komutu
yok (root değil, 25G disk, 1G RAM). Bu yüzden konteyner-içi faz-1/faz-2 doğrulaması
yukarıdaki 2. adımla kullanıcının makinesinde yapılır. Test-düzeneği tarafı
iki-cwd matrisiyle (54P/2S == 54P/2S) ve dokunulan 16 modülün seçmeli süitleriyle
(86P, 233P, 60P, 50P, 53P, 27P) zaten kanıtlandı.
