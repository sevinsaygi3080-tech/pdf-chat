# Gömme çağrısı sözleşmesi denetimi + canary (2026-12-26)

Tetikleyici: `test_semantic_intent_resolver_reload_always_minilm` koşumunda
(9dk42s, 1 geçti) `fastembed` uyarısı: *"sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 now uses mean pooling instead of CLS embedding … pinning fastembed version to 0.5.1"*.

## Karar: mean pooling ölçülmüş tabanın parçası

Tüm 176/188 çiftlik benchmark ölçümleri ve AppImage/EXE paketleri **fastembed 0.7.4 + mean pooling** ile üretildi; 0.5.1’e dönmek tüm sonuçları geçersiz kılar ve e5 ailesi desteğini riske atar. Bu yüzden uyarı **kabul edilen davranış** olarak kaydedildi; koruma, ortamda kurulu sürümü `0.7.4`’e sabitleyen canary testiyle sağlanıyor (`requirements.txt` değiştirilmedi — o dosya AppImage/EXE kaynak pininde olduğundan değişimi gereksiz yeniden derleme tetiklerdi).

## 12 üretim `.embed(...)` çağrı yerinin denetimi

| Dosya / fonksiyon | Ön ek | Gerekçe |
|---|---|---|
| `pdf_chat_app_v44.py::build` | `_model_rol_metni(..., "parca")` | aday-210b |
| `pdf_chat_app_v44.py::search_detailed` | `_model_rol_metni(..., "sorgu")` | aday-210b |
| `pdfchat_yerel_anlam.py::_vektorle` | çağıran uygular | `_semantik_benzerlikler` sorgu/parça öneki ekler |
| `pdfchat_semantic_compat.py::_embedding_identity` | yok | yalnız kimlik probesi |
| `pdfchat_models.py::ensure_fastembed` (×2) | yok | yalnız boyut probesi |
| `pdfchat_embedding_pool.py::embed` | yok | ham geçiş (üst katman önekli) |
| `pdfchat_embed_islem.py::embed` / `kos` | yok | ham geçiş / alt-süreç (üst katman önekli) |
| `merged_auxiliary_modules.py::build_index`, `semantic_search` | yok | `SemanticSearchEngine` MiniLM’e sabit |
| `merged_auxiliary_modules.py::_ensure_loaded`, `resolve` | yok | `SemanticIntentResolver` sabit MiniLM (aday-210c) |

**Bulgu / sınır:** `merged_auxiliary_modules.py:SemanticSearchEngine`
`CONFIG.SEMANTIC_MODEL_NAME` (varsayılan MiniLM) okur, **`PDFCHAT_EMBEDDING_MODEL`
env’inden habersizdir**. Bugün bu tutarlıdır (MiniLM ön-ek istemez); ancak
ileride bu motora e5 bağlanırsa ya `_model_rol_metni` eklenmeli ya da
`PDFCHAT_EMBEDDING_MODEL`’e uyarlanmalıdır. Canary pin’i bu dosyadaki
çağrı yerlerini de izlediği için sessiz değişimi engeller.

## Canary test: `tests/test_gomme_sozlesmesi.py` (4 test)

1. **AST çağrı-yeri pini:** `src/*.py` içindeki tüm `.embed(...)` çağrıları
   `(dosya, fonksiyon, sıra) → ön-ekli mi` sözlüğüyle birebir doğrulanır;
   yeni bir çağrı yeri veya ön-ek kaldırma testi kırmızı yapar.
2. **`_model_rol_metni` kaynak-hash pini + recipe etiketi:** fonksiyon gövdesi
   değişirse `SEMANTIC_BUILD_RECIPE` bump’ı zorunlu kılınır
   (`bc56b87cb1d00456` / `e5-prefix-v1`).
3. **Sürüm canary’si:** kurulu `fastembed == 0.7.4` (mean-pooling tabanı).
4. **Davranış canary’si:** e5 seçiliyken `_model_rol_metni` `query:`/`passage:`
   üretir.

Gerçek model yüklemez (~25 sn); CI duman kapısına bağlandı.
