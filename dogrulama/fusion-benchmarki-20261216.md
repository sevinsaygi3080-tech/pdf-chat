# Fusion uçtan uca benchmark — ilk ölçüm (2026-12-16)

## Ne kuruldu

`tests/benchmark_fusion.py` — kullanıcının gördüğü arama katmanını ölçen
üç-katmanlı benchmark. Mevcut ölçümler (benchmark_gercek_derlem,
benchmark_synthetic_qa) yalnız BM25'i ölçüyordu; kullanıcı ise
BM25 + FastEmbed + ağırlıklı birleşim alıyor. Bu araç aynı 93 çiftlik
gerçek altın seti (`tests/gercek_altin_set.toml`) üç katmanda koşar:

| Katman | Yol | pair@1 | pair@5 | MRR |
|---|---|---|---|---|
| A `bm25` | yalnız BM25 (gerçek-derlem ölçümüyle aynı) | %67,7 | %90,3 | 0,783 |
| B `semantic` | yalnız FastEmbed paragraf-vektörleri (sayfa-başına maks kosinüs) | %53,8 | %80,6 | 0,665 |
| C `fusion` | uygulamanın `ChatEngine._hybrid_smart_context` skorlamasının yansıması | **%77,4** | **%98,9** | **0,867** |

**Ana bulgu: fusion BM25'e göre pair@1'i +9,7 puan, pair@5'i +8,6 puan
yükseltiyor.** BM25 katmanı gerçek-derlem kaydındaki tabanla birebir
aynı çıktı (çapa ✓ — yansımanın BM25 tarafı doğru kurulmuş).

Kitap-başı fusion etkisi (bm25 → fusion pair@1): egilmez %62→%88,
sengor %67→%89, goswami %67→%89, kitap2 %86→%100, deprem %50→%62,
orgut %75→%88; kahneman %80→%80, kitap1 %65→%65, sinirlar %62→%62
(hiçbir kitapta gerileme yok).

## Yansıyan pipeline (sabitler, `pdf_chat_app_v44`'ten)

- `bm25_index.get_top_chunks(query, top_k=50)` + `semantic_index.search_detailed(query, top_k=50)`
- `_hybrid_normalized_scores`: min-max + (iki kaynak varken) 0.75·değer + 0.25·RRF(k=60)
  — bu fonksiyon uygulama modülünden DOĞRUDAN import edilir
- anahtar = (page_idx, görünür-metin); `\n[...]` kesmesiyle
- final = 0.5·bm25 + 0.5·semantic; ilk-2 sıradaki parçanın aynı-sayfa
  komşusuna ×0.65 bonus (`_verified_next_chunk`, uygulamadan import)
- sayfa skoru = o sayfadaki birleşik parça skorlarının maksimumu
  (uygulamanın `search_pages` maks stratejisiyle uyumlu)

Kapsam dışı: bağlam-bütçesi seçimi (`_select_ranked_evidence`) ve
sayfa-numarası bonusu (altın-set soruları sayfa numarası içermez).
Katman D (reranker): uygulamanın retrieval fusion'ında reranker çağrısı
yoktur (yalnız kullanılmayan `SemanticSearchEngine.hybrid_search`'ta);
öğrenen puanlayıcı cevap-katmanında cümle seçer — ayrı aday.

## Yöntem notları

- Referans ortam `.venv` (pymupdf 1.28.2, bm25s 0.2.14, fastembed 2.2.6);
  model yerelden (`data/system/fastembed`, MiniLM-L12 ONNX),
  `PDFCHAT_EMBED_ISLEM=yerel` ile süreç-içi embedding.
- Vektörler `tests/.fusion_vektor_cache/` altında parça-metni SHA'sıyla
  saklanır; parça listesi değişmişse yeniden gömülür (`--taze` yok sayar).
  İlk gömme ~75 dk (9 kitap, ~12 bin parça); önbellekli koşum ~5-6 dk.
- FAISS benchmark'ta kapalı (`_faiss_index=None`) — venv'de zaten yok;
  önbellek-li/önbellek-siz koşum aynı numpy yolunu kullanır.
- Determinizm: önbellekli ikinci koşum birincisiyle birebir aynı metrikleri
  verdi (aşağıda kapı çıktısı).
- Not: ölçüm sırasında paralel oturum iki kez çalışma-dizinindeki dosyayı
  sildi; commit'li içerik `git checkout HEAD --` ile geri getirildi ve
  eşik güncellemesi hemen commit edildi (çoklu-oturum kuralı gereği bu
  dosyaya dokunulmamalı).

## CI kapısı (`--gate`, 2026-12-16'da sabitlendi)

- fusion pair@1 ≥ 0,70 / pair@5 ≥ 0,95 / MRR ≥ 0,82
- fusion pair@1, BM25 pair@1'in 0,03 altına düşemez
  (birleşim tek kaynağı köreltip yerini tutmamalı)
- Koşum: `PDFCHAT_EMBED_ISLEM=yerel .venv/bin/python tests/benchmark_fusion.py --gate`
- Sıcak koşum süresi: **2 dk 6 sn** (9 kitap, önbellekli); üç koşum
  (ilk + doğrulama + zamanlı) birebir aynı metrikleri verdi.
- Soğuk-önbellek koruması: `--gate --gate-onbellek-ister` kipinde önbelleği
  olmayan kitap varsa kapı ATLANIR ve ısıtma komutu yazılır (~75 dk'lık gömme
  sürprizi olmasın diye; USB-yok kuralıyla aynı töre). Isıtma tek seferlik:
  `PDFCHAT_EMBED_ISLEM=yerel .venv/bin/python tests/benchmark_fusion.py`
- USB takılı değilse ATLANDI (serbest) — gerçek-derlem kapısıyla aynı kural.
- ci_yerel.sh bağlandı: adım [4/5]'e beşinci kapı olarak eklendi
  (`--gate-onbellek-ister` ile; 2026-12-16, koşum kanıtı: tam duman-profil YEŞİL).

## Kapı çıktısı (ilk ölçüm, 2026-12-16)

```
Fusion uçtan uca ölçüm (93 çift, gerçek altın set)
  bm25       n=93  pair@1= 67.7%  pair@5= 90.3%  MRR=0.783
  semantic   n=93  pair@1= 53.8%  pair@5= 80.6%  MRR=0.665
  fusion     n=93  pair@1= 77.4%  pair@5= 98.9%  MRR=0.867

Fusion etkisi (pair@1): BM25 67.7% → fusion 77.4% ↑ (+9.7 puan); 36 çiftte rank değişti
GATE OK — fusion katmanı taban korumasında.
```

## Bu ölçümün açtığı sorular

1. **kitap1'in 4 çifti fusion'da hâlâ @5-dışı** (ör. s.5 "Dirençli ile
   direnişçi" — BM25 rank 5'te buluyor, fusion KAÇIRIYOR): birleşim
   ağırlıkları bu kitapta çalışmıyor. Aday: pair@1 skorlama iyileştirmesi
   (öncelik-listesi 4) bu vakalarla test edilmeli.
2. Semantic yalnız-başına zayıf (%53,8) ama fusion'a net katkı veriyor —
   ağırlık taraması (0.3/0.5/0.7) ayrı bir ölçüm konusu.
3. Kalan 8 çift BM25'te de @5-dışı: tamamen getirme-sınırı vakaları
   (OCR/noise şüphesi — OCR gürültü süitiyle bağlanmalı).
