# B1: Swap kurulumu (aday-38, onaylı) — OOM + OCR-flake kök-çaresi

Neden: makine 7,7 GB RAM + **swap'sız**. Sorgu-anı zirvesi (semantic+BM25
build + sorgu aynı pencere — aday-30 bulgu-B) ve faz-1 OCR test-flake'i
(aday-33: tesseract 30 sn aşımı, koşum 468→645 sn) aynı kökten: bellek
baskısında çekirdeğin emniyet supabı yok. Swap, zirveyi diske sızdırır;
OOM-killer yan uygulamaları öldürmeyi bırakır.

## Kurulum (Debian 13, tek sefer)

```bash
sudo fallocate -l 8G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Doğrulama:

```bash
swapon --show          # /swapfile 8G satırı
free -h                # Swap: 8.0Gi
```

Notlar:
- 8G, 7,7G RAM'e karşı makul; disk 110G → yer sorunu yok. SSD'de kabul
  edilebilir (build sırasında swap kullanımı yavaşlatır ama çökmez).
- Daha hafif alternatif: `zram` (sıkıştırılmış RAM) — ama disk-swap zirve
  emniyeti için daha garantidir; ikisi bir arada da olabilir.
- Kaldırmak istersen: `sudo swapoff /swapfile && sudo rm /swapfile` +
  fstab'dan satırı sil.

## Kabul ölçütleri (aday-30 §12 ile uyumlu)

1. `INSTALL_OPTIONAL=1 ./pdf-chat.sh --test` → OCR testi
   (`test_optional_real_ocr_from_image_only_pdf`) **yeşil**; faz-1 süresi
   468-sn-baseline'a döner.
2. `--run` + 61 sayfalık PDF: sorgu-1 sırasında başka uygulamalar
   öldürülmez; sistem yanıt verir.
3. İstersen ölçüm (B4): `watch -n2 'free -h'` koşturup sorgu-anında
   Swap-used artışını gözle — zirvenin diske sızdığının kanıtı.

## Sorun-giderme (2026-11-12, kullanıcı-geri-bildirimi)

**`bash: swapon: komut yok`** → komut kayıp DEĞİL: `swapon` `/sbin`'dedir ve
normal-kullanıcı PATH'inde bulunmaz. Mutlak-yol ya da sudo ile çağırın:

- Doğrulama (kurulum-öncesi de çalışır): `cat /proc/swaps` (boş = swap yok)
  ya da `free -h` (Satır: `Swap: 0B`).
- Kurulum-sonrası doğrulama: `sudo /sbin/swapon --show` veya `sudo swapon --show`
  (sudo PATH'i düzeltir).
- Debian 13'te swapon/mkswap/fallocate `util-linux`'un parçasıdır; ayrıca
  paket-kurulumu GEREKMEZ.
- Ayrıca Docker-imaj içi swap GEREKMEZ: B1 host-seviyesindedir (imaj
  değişmez, --test/--appimage/--run'a dokunulmaz).

## KARAR (2026-11-12): kullanıcı swap İSTEMEDİ — B1 KAPANDI

"şimdilik böyle kalsın swap olmasın". Sonuç: zirve-anlarında OOM-riski
bilinçli-kullanıcıda (61-sayfa-OCR + sorgu zirvesi ~3,6 GiB-available'ı
aşabilir). Kapanış-koşulu yok; istenirse rehber geçerli. Buna-bağlı yeni
madde: sorgu-anı bellek-azaltma seçenekleri sunuldu (aday-58 adayları).
