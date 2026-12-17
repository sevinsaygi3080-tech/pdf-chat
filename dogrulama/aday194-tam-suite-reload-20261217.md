# aday-194 — tam-suite reload-sızıntısı: 25 FAILED → 0 (2026-12-17)

## Bulgu
aday-193'ün tam `ci_yerel.sh tam` tazelemesi ilk kez 25 FAILED yakaladı
(4097 passed): hepsi `tests/test_yerel_anlam.py` — `test_soru_tipi_matrisi` ve
diğer `SoruTipi is` karşılaştırmaları. **Test-altyapısı gerilemesi**: src-kodu
sağlam.

## Kök-neden
`tests/test_aday187.py::test_kapi_varsayilan_kapali` (aday-187, 2026-12-17)
`importlib.reload(pdfchat_yerel_anlam)` yapıyordu:

- `importlib.reload` modülü **aynı nesnede yerinde** yeniden çalıştırır —
  `sys.modules`'a eski nesneyi geri koymak işe yaramaz (ilk deneme:
  finally-restore, pair-run'da hâlâ 15 FAILED).
- Yeniden çalıştırma `SoruTipi` enum sınıfını **yeniden yaratır**: modülün
  `soru_tipi()` fonksiyonu artık B sınıfının üyelerini döner; alfabetik sırayla
  sonra koşan `test_yerel_anlam.py`'nin collection-zamanında import ettiği
  `SoruTipi` A sınıfıdır → `assert ya.soru_tipi(q) is beklenen` her satırda
  düşer.
- Neden bugün görüldü: son tam-suite 2026-12-16 13:42'teydi (aday-187'den
  önce); 187-192 yalnız kendi pin-testleriyle doğrulanmıştı. İzole-koşumda
  test geçer (reload kimseyi kirletmez) — yalnız tam-suite'te patlar.
  **Ders: yeni test-dosyası = yeni import-düzeni; pin-only doğrulama yeterli
  değil, periyodik tam-suite şart.**

## Neden reload gereksizdi
`_HAVUZ_SAYFA_CAPA_VARSAYILAN` düz sabittir (env'den okunmaz);
`_havuz_sayfa_capa_istek()` env'i **çağrı-anında** okur. Temiz env
(monkeypatch) + doğrudan çağrı aynı sözleşmeyi reload'sız doğrular.

## Onarım
- `tests/test_aday187.py`: reload kaldırıldı; aday-193 yorumuyla neden
  yazıldı (gelecekte birisi "import-time davranış" sanıp geri eklemesin).
- Doğrulama: `pytest tests/test_aday187.py tests/test_yerel_anlam.py -q` →
  **55 passed, 2 skipped** (önce: 15 failed); ruff temiz; tam-suite tekrar
  koşuldu (`ci_tam_aday194.log` — sonuç WORKLOG'da).

## Kural (test-yazımına)
Bir test modülünü reload edecekse, onu yapan test dosyasının adı alfabetik
olarak o modülün kimlik-karşılaştırması yapan testlerinden SONRA koşsa bile
durum sızıntısı bütün suite'i zehirler. Reload'suz alternatif yoksa: enum
karşılaştırmalarını `==`'e çevirmek yerine sızıntıyı kaynağında kapat.

## İkinci yarı — tam-suite'in yakaladığı ÖNCEDEN-VAR 9 failure (aday-182..191'den kalma)
İlk tam-koşumun 25 FAILED'ından 16'sı reload-sızıntısıydı; kalan 9'u iki koşumda
ortaktı (HEAD'de önceden-var; son yeşil tam-koşum 2026-12-16 13:42, aday-182'den
önce olduğu için hiçbir tam-suite görmemişti):

1. **MANIFEST.sha256 bayatlığı (aday-103 kapısı)** — aday-182..191'in yeni
   test-dosyaları (aday183/184/185/188/189/190/191/192, benchmark_performans)
   manifest'e HİÇ eklenmemiş; `.dockerignore` vb. hash'leri de bayat
   (`--degisenler` HEAD'e göre bakar, commit-sonrası kaçırır). Onarım:
   9 eksik izli-dosya açık-argümanla eklendi + `--hepsi` hash-tazelemesi →
   `Paket-bütünlüğü OK`.
2. **paket_dogrula FAZLA-yalansızı** — `tests/.anlam_vektor_cache/` (gitignored
   çalışma-zamanı önbelleği, aday-190'dan beri yazılıyor) KAPSAM taramasında
   FAZLA sayılıyordu; `YOKSAY_DIZIN`'a eklendi (aday-194 yorumu).
3. **aday-158 ×3** — "bugun" (ASCII) pinleri; i18n sözlüğü tr değeri artık
   "bugün" (aday-184 sınıfı). 4 pin güncellendi (bugün; yokluk-pinleri de).
4. **aday-69** — `f"Sayfa {hedef} başlığı bulunamadı"` sabiti i18n'e taşındı;
   pin → çağrı-yeri `_ui_metin(..., "sayfa_basligi_yok").format(sayfa=sayfa)`.
5. **aday-83 + aday-66 hijye ×2** — paralel-oturumun 3538cd1 ("Çeviri geçmişi
   paneli") gereçesiz `except (RuntimeError, tk.TclError): pass` eklemiş
   (kardeş-sitelerde yorum var, panel-kopyasında unutulmuş) → aynı biçimde
   yorum tamamlandı. + Benim aday-188/190 kodumdaki 4 adet önbellek
   `except Exception: pass` gerekçesizdi → 5 gerekçe-yorumu eklendi
   (notlar ×1, yerel_anlam ×4). Hijye-kapısı src-GENİŞ: yeni modül-açan her
   değişiklikte tam-suite şart.
6. **ikinci_kaynaklar** — "zaten hedef dilde görünüyor" i18n sözlüğüne taşındı
   (app-dosyasında kaçışlı-değil, sözlükte düz-metin; uygulama yalnız
   anahtar-referansı veriyor). Pin: sözlük + çağrı-yeri-referansları + sıra.

## Doğrulama
- Tekil: aday103 3 passed; aday158 6; aday69 2; aday83+aday66 14;
  ikinci_kaynaklar 20; aday187+yerel_anlam 55 — hepsi yeşil; ruff temiz.
- Tam-suite yeniden koşuldu (ci_tam_aday194.log) — SONUÇ WORKLOG'da.
