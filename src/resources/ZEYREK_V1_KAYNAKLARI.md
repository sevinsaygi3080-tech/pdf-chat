# Zeyrek 1.1.0 kaynakları

`../zeyrek_v1_combined.py`, https://github.com/obulat/zeyrek deposunun
`d973c00` (sürüm 1.1.0) kaynak kodundan üretilmiş tek dosyalık saf Python
modülüdür. Upstream lisansları `../resources_zeyrek_v1/LICENSE` (MIT) ve
`../resources_zeyrek_v1/LICENSE-zemberek` (Apache-2.0) dosyalarındadır.

Modül yalnızca morfolojik analiz için gereken kaynak alt kümesini kullanır:
`lexicon.cache`, sözlükler, `morphotactics*.txt`, fonetik dosyaları ve
tokenizasyon verileri. Normalizasyon, yazım denetimi ve deasciifier modelleri
bu pakete dahil edilmemiştir. Rust hızlandırıcısı (`zeyrek-rs`) kullanılmaz;
analiz saf Python yolunda çalışır.
