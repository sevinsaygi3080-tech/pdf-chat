# Üçüncü dış-rapor doğrulaması: bellek-optimizasyonu (2026-11-11, aday-35)

Raporun kendi kabulu: "Kod çalıştırılmadı; boyutlar tahminidir." Bu kez genel
kalite YÜKSEK — paylaşılan dosyalardaki yapı iddialarının çoğu kodda birebir
doğrulandı. Satır-satır karar:

## GERÇEK (kod-kanıtlı)

| İddia | Kanıt |
|---|---|
| Boşta-unload mekanizması var | `_unload_semantic_model` (v44:18459) + `embedding_idle_minutes` (3165) |
| GGUF opt-in kapalı-başlar; n_batch 512 | "Yerel GGUF önişlem kapalı" logu; `gguf_cfg.get("n_threads_batch", 512)` (6240) |
| Aynı metin 4 kopya (pdfs text, BM25 _chunks, semantik _chunks, _chunk_metadata) | yapılar mevcut (10475-10483, 16503…) |
| `_pages` her erişimde birleştirir | v44:9871 docstring "paragrafları sayfa bazında birleştirip" — gerçek |
| `_corpus_tokens` liste-içi-liste bellekte | 10475-76/10483 |
| `normed` ikinci float32 kopya (build anında) | (embeddings/norms).astype: 1544 + 9983 |
| FAISS IndexFlatIP (opsiyonel backend) | `_faiss_mod.IndexFlatIP` 1545 — raporun FAISS detayı DOĞRU |
| `_serialize_index` np.array copy (geçici 2. kopya) | 1417 (np.array default copy=True) |
| `_render_cache` sınıf-düzeyi + base64 + 30 giriş + kapanışta temizlenmiyor | merged:8023-26 (sınıf-gövdesinde dict, "→ base64 PNG string", _CACHE_MAX=30); `.clear` çağrısı YOK — rapordan DAHA kötü: sınıf-düzeyi olduğundan pencere-kapanışı sonra bileşenler arasında da taşınır |
| `widget_pool.get` çağrılıyor, `return_widget` HİÇ çağrılmıyor | tek tanım (10612), çağrı-sitesi sıfır → havuz hep boş |
| VIRTUAL_SCROLL_PAGE=30 | 1709 |
| 150 hücre sınırı | bilinen tasarım kuralı (X kaynak ≤150 hücre) |
| RepetitionDetector `_text_buffer += token` O(n²) | 5365 |
| `tr_lower` lru_cache(4096), anahtar-uzunluğu sınırsız | v44 yedek-yolunda birebir @lru_cache(4096) (10153-57); merged-yolunda tr_lower_saf "önbelleksiz kardeş" → birincil yol da cache'li |
| Zeyrek formatter.format her analizde | zeyrek_combined:7413; get_stem yalnız lemma ister → atlanabilir |
| DocumentElement pydantic BaseModel | merged:6562-6649 (pydantic yoksa düz-sınıf fallback) |
| `_prepare_save_data` her kayıtta TÜM geçmişleri kopyalar | 20460 `{k: list(v) for k, v in self.pdf_histories.items() if v}` |
| thread_tracker iş-başına Thread | bilinen; havuz önerisi makul |

## SAHTE / HATALI

- `_streaming_text_widgets` "hiç temizlenmiyor": **SAHTE (tekrar)** — temizleme
  var (19154-55 `.remove(...)`); ikinci rapordaki aynı yanlış tekrarlanmış.
- UTF-8-bytes önerisi (§3): Türkçe metinde kazanç-yok — ğ/ş/ı UTF-8'de de 2 bayt;
  UCS-2 (PEP 393 2-byte) ile fark pratikte yok. Unicode-okuma doğru, çözüm hedefi
  yanlış.
- Zeyrek "_cache(2000) + _lemma_cache(2000)": iki-önbellek var ama 2000 sayısı
  kodda doğrulanamadı (zeyrek_combined'da lru(128); v44 lemmatizer _cache_max
  farklı) — birleştirme önerisi yine de mantıklı.
- `_all_visible_messages` tip-karışıklığı: doğrulanamadı (düşük önemi).

## Değerlendirme

Bu rapor önceki ikisinden ÇOK daha isabetli: paylaşılan dosyalardaki hemen her
yapı-iddiası doğru çıktı (FAISS, normed, render-cache, widget_pool, pydantic,
save-kopyası). Sahte yalnız tekrarlanmış bir eski iddia + bir çözüm-önerisi.
"Önce ölç" (§1) ve kabul-ölçütleri (§12) yaklaşımı BULGU-B4 önerimiyle birebir
örtüşüyor. Öncelik tablosu (§11) makul.

## Onay bekleyen uygulama-sırası (önerim)

1. §6 render-cache: bayt-bütçeli LRU + örnek-değişkeni + kapanış-temizliği
   (düşük risk, somut kazanç).
2. §10 kirli-PDF kaydı + return_widget düzelt/kaldır (düşük).
3. §8 RepetitionDetector deque-tampon (düşük).
4. §12/§1 ölçüm-senaryosu kurulumu (B4 ile birleşik).
5. §2 model süreç-izolasyonu (orta risk — ayrı oturum; IPC hata-yönetimi şart).
6. §3/§4/§5 yapısal değişiklikler (ayrı oturum; float16 recall-ölçümü şart).


## aday-36 UYGULAMA KAYDI (2026-11-11, onaylı 1+2+3)

- §6 UYGULANDI: BaytLRU (merged, modül-düzeyi) + PdfVisualViewer örnek-düzeyi
  64 MB + _on_close temizliği. Tek bütçe-aşan girişi tutma kuralı test-yakalı
  eklendi (dev PNG yoksa hiç cache'lenmiyordu).
- §8 UYGULANDI: RepetitionDetector tamponu 300 kr sınırı (tüketicilerin tamamı
  kuyruk-okur — 5264/5280/5308); tespit birebir (pin'li).
- §10'dan return_widget kısmı: havuz TAMAMEN öldü (get de çağrılmıyordu) →
  WidgetPool + _periodic_cleanup mekanizması + CONFIG sabitleri kaldırıldı
  (sıfır artık-referans; kaynak-pini testte).
- §10 kirli-PDF kaydı İPTAL (bu tur): kopya sığ; ✎-düzenle yerinde-mutasyon
  riski → ayrı oturum.
- 26P + gate yeşil.
