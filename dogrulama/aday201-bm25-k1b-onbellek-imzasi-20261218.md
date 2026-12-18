# aday-201 eki — k1/b disk önbelleği imzası (2026-12-18)

## Bulgu

`pipeline_signature` (src/pdfchat_bm25_compat.py) sözlük ayarlarına k1/b'yi
katmıyordu. BM25 motoru `k1`/`b` değerlerini nesnesinde taşıdığından ve disk
kaydı bu motoru sakladığından, `PDFCHAT_BM25_K1`/`PDFCHAT_BM25_B` değişince
eski kayıt imzası yine eşleşiyor ve eski ayarlı motor geri yükleniyordu.

## Değişiklik

- `pipeline_signature` ayarlarına `bm25_ayarlar()` değerleri `k1`, `b` olarak
  eklendi. Env değişimi imzayı değiştirir; eski disk kaydı reddedilir ve
  indeks yeni ayarla yeniden kurulur. Varsayılanlar (1.5/0.75) için imza-eski
  kayıtlara göre bir kez değişir (tek seferlik taze kurulum).
- Test: `tests/test_bm25_k1b.py::test_k1b_degisince_pipeline_imzasi_ve_onbellek_tazelenir`
  — eski env kaydı yeni env altında reddedilir; yeni env ile kurulan motor
  (1.8/0.4) kaydedilip yüklenir; env geri alınınca bu kayıt da reddedilir.
