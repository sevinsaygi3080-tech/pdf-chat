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

## Ürün kapsamı

Bu modül uygulama tarafından import edilmez; çalışma zamanında ürün
`zeyrek_combined` modülünü kullanır. `zeyrek_v1_combined.py` 1.1.0
davranışını izole doğrulamak ve olası bir sürüm yükseltmesini
değerlendirmek için kaynak ağacında tutulur. Test kapsamı
`tests/test_zeyrek_v1.py` dosyasındadır.
