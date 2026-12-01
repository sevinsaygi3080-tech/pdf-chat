# Bellek-kullanım senaryoları + tepe-çözümleri (2026-11-11, aday-41)

İstek: "bellek kullanım senaryolarını belirle, belleğin en yüksek noktaları için
çözüm üret." Bu, aday-35 bellek-raporunun §1/§12 ("önce ölç") + B4 önerisinin
uygulanmasıdır. Yöntem: (1) tepe-adaylarının kod-envanteri (çağıran-kanıtlı),
(2) tracemalloc/RSS ölçümleri, (3) kod-kanıtlı, davranış-koruyan yamalar.

Ölçüm ortamı: sandbox venv 3.13.16 (kullanıcı 3.12.16 — oranlar taşınır),
betik `tests/benchmark_bellek_senaryolari.py` (standalone; S0–S9).

## Senaryo tablosu (ölçümlü)

| # | Senaryo | Ölçüm (sandbox) | Sınır? | Çözüm-durumu |
|---|---|---|---|---|
| S1 | Belge-okuma `read_pdf` 200 sayfa | 0.4 MB metin; tepe 0.7 MB (5.4× dosya) | doğrusal | OK — §3/§4 yapısal birleştirme ayrı oturum |
| S2 | BM25 kurulumu 60 sayfa (gerçek Zeyrek) | tepe 5.7 MB; `_corpus_tokens` 9,300 token | evet | OK — tokens kayıt/geri-yüklemede zorunlu (1391/1484) |
| S3 | Semantik FAISS `normed` | geçici tepe = 2.00× embeddings (20k×384 → 58.7/29.3 MB) | geçici | öneri: float16 — recall-ölçümü ŞART (yapılmadı) |
| S4 | OCR tek-sayfa 300 DPI | PIL 24.9 MB; python-tepe 52.4 MB; tesseract çocuk peak-RSS 71.7 MB (kaba-sentetik; metin-yoğun sayfada daha yüksek) | tek-sayfa sıralı (`first/last=idx+1` kodda) | B1 swap (kullanıcı-tarafı) — zincir-5 flake'inin teşhisiyle uyumlu |
| S5 | Belge-çeviri (300 sayfa) | ESKİ 4.8 MB tepe (satirlar+govde+icerik ~4× metin) → AKIŞ 0.6 MB = **8.6× kazanç**; HTML bayt-birebir aynı | ✗ idi | **YAMA Y2 UYGULANDI** |
| S6 | Görüntüleyici render | pixmap 3.2 MB; PNG 0.05 MB; b64 cache-girişi 0.07 MB → 64 MB bütçe ≈ 965 metin-sayfası (görüntü-sayfada ~16–45) | BaytLRU 64 MB (aday-36) | OK |
| S7 | Oturum-kaydı (5 belge × 500 ileti) | kopya+JSON tepe 6.9 MB | evet (500-ileti-tavan) | OK |
| S8 | `_pages` erişimi (300 sayfa, 2,700 chunk) | ESKİ: her erişimde tüm-belge birleşimi — ilk 1.7 MB/10 ms; önbellekle 0.00 MB/0 ms | ✗ idi | **YAMA Y1 UYGULANDI** |
| S9 | Model-RAM | sözlük-modeli (Zeyrek/vnlp) +86 MB RSS; import-zinciri tepe ~260 MB; FastEmbed ONNX idle-unload 10 dk (mevcut); GGUF opt-in kapalı | kısmen | §2 süreç-izolasyonu orta-riskli — onay-şartlı |

`_pages` çağıranları (birleşim her seferinde çalışıyordu): "tamamını yaz"
sorguları (v44 8488/8602), `pdfchat_document_map` sayfa-haritası, belge-çeviri
sayfa-metinleri.

## Uygulanan yamalar (aday-41)

**Y1 — `_pages` birleşim-önbelleği (3 sınıf):**
- `merged_auxiliary_modules.BM25PageIndexFast` (CANLI sınıf — bm25s-patch
  `app.BM25PageIndex`'i bununla değiştiriyor: "bm25s ultra hızlı
  BM25PageIndex kullanılacak" logu),
- `pdf_chat_app_v44.SemanticIndex` (9824; fastembed-yol),
- `pdf_chat_app_v44.BM25PageIndex` (10351; bm25s-yedeği).
Önbellek `getattr`-korumalı (eski-pickle örnekleri çalışır), `build()` başında
düşürülür, dönüş her zaman taze liste kopyası (çağıran mutasyonu önbelleği
bozamaz; eski davranıştaki canlı-`_chunks`-alias'ı da ortadan kalkar).
İçerik eski algoritmayla birebir (table_candidate atlaması dahil) — pin-testli.

**Y2 — Belge-çeviri akış-yazıcısı:**
- Yeni `BelgeCeviriAkisYazici`: satır-satır `.part` dosyasına yazar;
  `bitir()` başlık+çipler+satırlar+altbilgiyi birleştirir; bellek-tepe
  sayfa-başına sabit. `vazgec()` istisna-yolu temizliği.
- `belge_ceviri_html_yaz` satır/başlık/kuyruk üretimini tekdefalı
  `_belge_ceviri_*` yardımcılarına devretti — iki yol **BAYT-birebir** aynı
  (pin-testler: normal, boş, 200-sayfa grup-çipli, karışık sayfa-no).
- Worker (`_start_belge_ceviri_worker.run`): `satirlar` listesi YOK;
  iptal-bildirimi `yazici.satir_sayisi` kullanır; istisnada `vazgec()`.
  HTML dosya-adındaki zaman-damgası yine döngü-sonrası (davranış-korundu).
- `motor.kapat()` finally'de kalmaya devam eder (ctranslate2 model-RAM'i
  sayfa-sayfa döngü-sonunda serbest).

## Testler + gate

- `tests/test_bellek_aday41.py` — **14P** (önbellek içerik/kopya/geçersizleme/
  table_candidate/eski-pickle; yazıcı bayt-birebir ×4, part-temizliği,
  vazgeç, kaynak-pinleri).
- Regresyon (xvfb): `test_belge_ceviri` + `test_bellek_aday36` +
  `test_bm25_cache_identity` = **28P** (uçtan-uca onay-akışı YENİ akış-yolu
  üzerinden); `test_core` = **10P**.
- ruff: All checks passed; py_compile 4 dosya OK.

## Kalan tepe-noktaları (öneri — onay/ölçüm-şartlı)

1. **4-kopya metin** (`pdfs[path]["text"]` + BM25 `_chunks` + semantik
   `_chunks` + `_chunk_metadata` arama-metni): yapısal (§3/§4); recall-pinleri
   ile ayrı oturum.
2. **`normed` 2× geçici kopya**: float16-depolama önerisi — recall-ölçümü
   şart. (`_serialize_index` copy=True BİLİNÇLİ — bağımsız-snapshot yorumu
   var; dokunulmadı.)
3. **FastEmbed ONNX model-RAM** (model-bağımlı): idle-unload mevcut
   (`embedding_idle_minutes=10`); kalıcı çözüm §2 süreç-izolasyonu (orta
   riskli, IPC şart).
4. **tesseract peak-RSS** (71.7 MB sentetik; gerçek-sayfada daha yüksek):
   B1 swap kurulumu bekleniyor (`dogrulama/b1-swap-kurulumu.md`).
5. **Chat-widget birikimi** (500 ileti-tavandan UI): görünürlük-kırpma
   davranış-değiştirir → ayrı onay.
6. **pymupdf4llm yolu** sandbox'ta kurulu değil (PyMuPDF fallback ölçüldü);
   AppImage'da kuruluysa markdown-tepe ~3–4× metin — zincir-6 izleme-maddesi.

## Zincir-6 bağlantısı (kullanıcı-tarafı izlenecekler)

`--run` bellek-davranışı: bu senaryoların gerçek-makine karşılıkları
(RSS-zaman), OCR-testi yeşil + log'da `Tesseract process timeout` görülmemesi
(swap ile), F1 çeviri, oturum-tarayıcı-Yükle, AppImage duman.

— aday-41, kod-kanıt + ölçüm-kanıt birlikte.

## aday-42 UYGULAMA KAYDI (2026-11-11, onaylı #1: 4-kopya metin — 1. dilim)

"devam et" = kalış-listesinin #1'i (4-kopya metin) onayı. Kod-kanıt incelemesi
aday-35'in iddiasını DÜZELTTİ: `_chunk_metadata` parça-metnini İÇERMEZ
(metadata_search_text yalnız başlık/tablo-başlığı; pdfchat_chunking:150) —
gerçek çift kopya, iki motorun AYRI AYRI ürettiği parça-dizgileridir
(`_build_bm25_index` ve `_build_semantic_index` aynı
`prepare_index_text(path, text)` sonucunu ayrı ayrı `split_document_with_metadata`
ile böler; split deterministik → içerik-eş, NESNE-ayrı).

**Y3 — parça-dizgisi paylaşımı (uygulandı):**
- `_dizgi_paylas(kaynak, hedef)` (v44, modül-düzeyi): eş-icerikli dizgileri
  nesne-düzeyinde paylaşır; kaynak-içi tekrarları da ilk-örneğe indirger;
  str-olmayanlara dokunmaz. Dizgiler değişmez olduğundan davranış farkı yoktur.
- İki hook, install-ÖNCESİ: semantik-build bitince BM25 kaydı bağıysa BM25'ten
  paylaşır; BM25-build bitince semantik bağıysa ondan paylaşır. Değişen
  yalnız paylaşımcının KENDİ yayımlanmamış listesi; karşı liste kurulmuş ve
  sabittir. Kaynak-pin'leri sıra-kanıtlı (test_bellek_aday42).
- S10 ölçümü (60 sayfa, gerçek build): 540/540 paylaşım; motor-başı parça-baytı
  tamamen tekilleşir (belge başına ~1× parça-metni kazanç; büyük belgede
  parça-baytı metinle doğrusal). Helper geçici-tepesi ~0 MB.

**Kapsam-dışı kalan (bu dilimde bilinçli):** span-deposu (chunks→offset)
redesign'i — yüksek-riskli, ayrı onay turu; her-iki-motor-da-cache'ten
(yeni-build-yok) geldiğinde paylaşım hook'u çalışmaz (nadir yol, belgelenmiş);
`_corpus_tokens` cache-serileştirmede zorunlu olduğundan dokunulmadı.

Testler: test_bellek_aday42 7P (birim + gerçek-build + interning-tuzuğu
yakalanan karışık-tip testi + sıra-kanitlı kaynak-pin'leri); regresyon 32P
(aday41+aday36+bm25-kimlik) ve 38P (semantik-cache ×2 + core); ruff +
py_compile yeşil. S10 benchmark'a eklendi.

## aday-43 UYGULAMA KAYDI (2026-11-11, "devam et" = #1-2. dilim + #2)

### Span-deposu (chunks→offset) tur-sonucu: YAMA YOK — gerekçeli karar

AST-envanteri: `_chunks`a doğrudan 59 erişim (v44 40 + merged 19; okuma/yazma/
subscript/zip/len karışık). Yapısal engeller: (1) v5 önbelleği parça-dizgi
LİSTESİ olarak gömülü ve `_corpus_tokens`/`_page_map` uzunluklarıyla çapraz-
doğrulanıyor — span-biçimi v6 + geri-okuyucu demektir (bir-kez-yeniden-kurulum);
(2) table-candidate parçaları YENİDEN KURULMUŞ metindir (satırlar birleştirilmiş)
ve overlap-bilginleri sonraki parçadan kesit ekler → saf offset-spanu imkânsız,
span/literal KARIŞIK temsil zorunlu; (3) 59 tüketicinin tamamı tembel-yüklemeye
geçmeli. aday-42 sonrası kalan kazanç zaten yalnız 1× parça-metni (iki motor
paylaşıyor) — risk/ödül olumsuz. **#1 KAPANIYOR: 4-kopya → 2-kopya hedefine
ulaşıldı (özgün metin + paylaşılan parça-dizgileri; başlık-üstverisi küçük).**

### #2 fp16 yerleşik-depolama: ölçüm-girvi GEÇTİ + yama UYGULANDI

Ölçüm (tests/benchmark_fp16_recall.py; gerçek paraphrase-multilingual-
MiniLM-L12-v2, 330 parça × 384): fp16-IP recall@10 **100/100**, maks-skor-
delta **5.4e-5**; yerinde-fp32-normalizasyon sıralama **birebir**; fallback-
fp16 cosine 100/100, delta 2e-5. Eşik (recall=1.0, delta≤1e-3) geçildi.

**Y4 — fp16 + yerinde normalizasyon (uygulandı):**
- build (FAISS dalı): `self.embeddings /= norms` YERİNDE — eski `normed`
  geçici-kopyası (2× tepe) kalktı; IndexFlatIP fp32'yi kendi kopyalar.
- build (her-iki dal): yerleşik dizi `astype(np.float16)` — yerleşik bellek
  yarıya iner (faiss requirements'ta yok; üretim NumPy-fallback'tır → tam
  2× kazanç).
- reader: fp32 anlık-görüntü fp16'ya indirger (build ile aynı değişmez);
  eski ham-fp32 önbellekler de yüklenir.
- NumPy-fallback sorgu-yolu: `np.asarray(..., dtype=np.float32)` birebir
  yükseltme — norm/dot fp32 hassasiyeti korunur; yerleşik dizi değişmez.
- `_serialize_index` DOKUNULMADI: np.array(dtype=float32, copy=True) fp16'yi
  birebir fp32'ye yükselten bağımsız anlık-görüntü üretir (disk-biçimi v3
  değişmedi; eski/yeni önbellekler karşılıklı okunur).

Testler: test_bellek_aday43 **6P** (fallback fp16↔fp32 uyum, fp32-anlık-
görüntü, reader indirgeme + eski-önbellek, build fp16+is_ready, kaynak-
pinleri); regresyon 38P (semantic-cache ×2 + shared-model) + 32P (aday41+42+
bm25-kimlik) + 19P (core + build-abandonment); ruff + py_compile yeşil.

## aday-44 UYGULAMA KAYDI (2026-11-11, "devam et" = #3: FastEmbed süreç-izolasyonu)

**Y5 — embedding modeli AYRI SÜREÇTE (uygulandı):**
- Yeni `src/pdfchat_embed_islem.py`: çocuk süreç (`kos`) stdin JSON-istek /
  stdout (os.write) JSON-yanıt hattı; model lazy yüklenir; embed yanıtları
  128'lik gruplarla base64(<f4>) akıtılır; istekler 256'lık dilimlere bölünür
  (arama, kurulum grupları ARASINDA kuyruğa girebilir).
- `SurecEmbedding`: TextEmbedding ördek-türü (embed üreteci + .model kabuğu +
  .model_name); `acquire_embedding` havuzuna SharedEmbedding sarımıyla girer →
  belgeler TEK çocuğu paylaşır (belge-başına model RAM'i YOK).
- **Kimlik-birliği (önbellek-uyumu) kanıtı:** ilk taslakta kabuk-nesnenin
  type(inner) özeti yerel yoldan saptı (1f1e8a29 ≠ 40a333); düzeltme: kimlik
  ÇOCUKTAKİ gerçek modelle hesaplanıyor (aynı `_embedding_identity`) →
  **1f1e8a29ebe6 == 1f1e8a29ebe6** — aday-43-sonrası v5 önbellekleri GEÇERLİ
  kalıyor (tek-yeniden-kurulum yok).
- Çökme-dayanıklılığı: boş-teslimde bir-kez yeniden başlatma; yarım-teslimde
  tekrar YOK (vektör-tekrarı yasak); süreç hiç açılamazsa ŞEFFAF yerel motora
  düşme (loglanır — kazara doğrulandı: disk/RAM baskısında düşme çalıştı).
- `PDFCHAT_EMBED_ISLEM=yerel` → eski süreç-içi yol (geri-alma anahtarı).
- `_unload_semantic_model`: artık çocuğu deterministik `kapat_sureci()` ile
  bitirir → ONNX belleği ANINDA işletim sistemine iade; yıkım-çökmesi (139)
  sınıfı ana süreci hiç etkilemez. __del__ + atexit güvenlik-ağı.

**S11 ölçümü (tests/benchmark_embed_surec.py, 330 parça):**
- ÇOCUK VmRSS = **679 MB** (model + onnxruntime burada);
- ANA SÜREÇ tepe-RSS = **353 MB** (uygulama-taban çizgisi — model YOK);
- süreç-içi (eski yol) aynı korpus: tek-süreçte ~980 MB eşdeğeri;
- embed süresi karşılaştırılabilir (330 metin ~2,6 sn süreç-yolu / ~4,0 sn
  yerel-faz; sayfa-önbelleği ısınma farkı);
- `kapat_sureci()` → çocuk sonlanıyor → RAM anında iade (eski yolda unload
  GC-yavaş + ONNX yıkım riski varken).

**Testler:** test_bellek_aday44 **8P + 1S** (sahte-çocuk protokol testleri
hermetik: sıra/değer, çökme-yeniden-başlatma, yarım-teslim koruması, şeffaf
düşme, kapat-idempotent, havuz-paylaşımı; gerçek-çocuk kimlik-eşlik testi
çevrimdışı model açılamazsa ATLANIR — sandbox'ta atlandı, kullanıcı makinesinde
koşar). Regresyon: semantic ×3 = 27P; bellek 41/42/43/44 = 35P+1S; core 10P.
**Test-flake düzeltmesi (aday-43 testi):** _stub_model hash(t) → sha256
(PYTHONHASHSEED koşumdan koşuma vektör değiştirip score>0 süzgecini
boşaltıyordu); sorgu chunk-metniyle eşlendi.

**Sandbox-dersleri (tekrarlanmasın):** /tmp tmpfs'e test-oturumu-başına 241 MB
model-kopyası birikiyor (RAM = tmpfs!); uzun koşumlarda `rm -rf
/tmp/pdfchat-tests-*` şart. RAM-kısıtlı ortamda gerçek-model testleri OOM'la
sessiz ölür.

**Kalan-riskler / zincir-6 izleme:** AppImage/Docker içinde çocuk
sys.executable + betik-yolu ile açılır (aynı yorumlayıcı); kullanıcı
makinesinde test_gercek_kimlik_yerel_ile_birebir koşmalı (önbellek-uyumunun
son kanıtı); `--run` sırasında log'da "Embedding süreci hazır (pid=…)"
görülmeli; boşta-unload logu artık çocuğu sonlandırıyor.

**#3 KAPANDI.** Bellek-listesi: #4 (chat-widget kırpma — davranış-değiştirir)
tek kod-maddesi kaldı.

## aday-45 UYGULAMA KAYDI (2026-11-11, "devam et" = #4: chat-widget kırpma)

**Kod-kanıt incelemesi:** pencere-sanallaştırması (load_messages → 30'lık
pencere + sentinel'ler + otomatik sayfa-yükleme) ZATEN VAR — ama yalnız
geçmiş-yükleme yolunda. Canlı-sohbet yolu (App._add_msg → ScrollableChatFrame.
add_message) her iletiyi grid'de biriktiriyordu; SESSION_HISTORY_MAX=500
tavanına kadar: ileti-başına ~1 dış-çerçeve + ~8-12 alt-widget.

**S12 ölçümü (tests/benchmark_widget_birikim.py, xvfb):** 150 canlı-ileti →
150 dış-widget, Python-tepe 8,2 MB, süreç-RSS +35 MB (Tk C-tarafı dahil);
500-ileti ekstrapolasyon ≈ +115 MB RSS.

**Y6 — canlı widget-tavanı (uygulandı):** add_message sonrası
`_canli_tavan_kirp()`: tavan (3×VIRTUAL_SCROLL_PAGE = 90) aşıldığında baştan
bir-sayfa+fazla widget destroy edilir; kalanlar yeniden satırlanır;
_msg_widgets/_widget_sources paralelliği korunur. Yalnız canlı yola dokunur
(source'lu sanal _register_widget etkilenmez). DAVRANIŞ-DEĞİŞİKLİĞİ (onaylı):
canlı oturumda ~90 eski ileti ekrandan kırpılır; TAM geçmiş 'Geçmişi göster'
HTML'i ve oturum-yüklemesinde yaşar — oturum-yükleme zaten son sayfayı
gösterdiğinden canlı-oturum aynı düzene gelir (tutarlılık-kazancı).

**Sonuç-ölçüm (aynı betik):** 150-ileti → 88 widget (tavan-sabit), RSS +24 MB;
500-ileti senaryosu ~88 widget'ta sabit ≈ +24 MB → **~4,8× kazanç**; Python-
tepe 8,2→6,4 MB. Tk C-tarafı ve X scroll-region maliyeti de tavana sabitlenir
(uzun-oturum UI-yavaşlığı riski kalkar).

**Testler:** test_bellek_aday45 **5P** (tavan-kırpma + paralel-listeler,
satır-yeniden-dizim 0..n-1, sanal-yol etkilenmez + sentinel-payı, kaynak-
pinleri, 150-ileti tavan-sabitlik). Regresyon: GUI 14P (belge-çeviri e2e +
geçmişi-göster — add_message/load_messages yolları), bellek-ailesi 35P+1S,
core 10P; ruff + py_compile yeşil.

**#4 KAPANDI → bellek-kalış-listesi BOŞ** (kalanlar: B1 swap — kullanıcı-tarafı;
float16-benzeri yapısal öneriler kapanmış; §3/§4 span/yeniden-birleştirme
aday-43'te gerekçeli-red).

## zincir-6 faz-1 kaydı + aday-46 (2026-11-11)

Kullanıcı koşumu: 2383P/866S/**1F** (907 sn); F = bayat test-pini
(test_ikinci_kaynaklar:403 `self.after(0, finish)` — aday-39/40 göçü bu
dizgeyi `iscten_after(self, 0, finish)` yapmıştı). Yama: pin güncellendi;
tam-dosya 20P + göç-katı 6P; başka bayat-pin yok (tarama). OCR-flake
tekrarlamadı. &&-zinciri --appimage/--run'a geçemedi → yeniden koşum:
INSTALL_OPTIONAL=1 ./pdf-chat.sh --test && --appimage && --run

## Sorgu-anı ölçüm-örneklemesi (2026-11-12, aday-58 girdisi; sandbox)

Sentetik-61-sayfa (0.55 MB metin ≈ gerçek-kitap 2-4×): import-baseline ~259 MB;
BM25 build +14 MB (py-peak 10); corpus_tokens pickle **0.23 MB**; sorgu×20 RSS
**düz (276→276)** — BM25 sorgu-yolu bellek-büyütmüyor. SEMANTIK vektör fp16:
2000-parça ≈ 1.5 MB. → Metin-tarafı önbellekleri KÜÇÜK; sorgu-oturumunun
bellek-domenanları: (1) import-baseline ~260 MB, (2) embedding ONNX ÇOCUK-süreç
(boşta IDLE_MINUTES'a kadar kalır), (3) OCR geçici-pixmap'leri (taranan-PDF
yükleme-zirvesi), (4) diğer-uygulamalarla paylaşım. Swap-yok kararıyla
OOM-kurban-seçimi çekirdeğe kalır (en-büyük-süreç = python çoğu-zaman).

## aday-58/59 KARAR: ikisi de BAYAT — yama gerekmez (2026-11-12, ölçüm+kod-kanıtı)

aday-58 (OCR-pixmap salımı) BAYAT: _try_ocr_fallback zaten aday-33'te (1)
TEK-SAYFA-anda render ediyor — convert_from_path(first_page=idx+1,
last_page=idx+1, thread_count=1) (v44:15983); (2) finally'de image.close()
(v44:16003-16006). Birikim YOK; kalıcı-tüketici yalnız 300-dpi tek-sayfa
(~25 MB geçici) + tesseract alt-süreci.aday-59 (_pages bayt-bütçesi) ZAYIF:
_pages_onbellek belge-orantılı (61-sayfa ≈ 0,2-0,3 MB; ölçüm-2: corpus
0,23 MB) ve aday-41'in bilinçli O(1)-erişim kararı — tek-kitapta anlam-yok.
Sorgu-anı gerçek-domenanlar (ölçüm): import-baz ~260 MB + embedding-ÇOCUK
(env PDFCHAT_EMBEDDING_IDLE_MINUTES ile boşta-kapanır) + OCR-zirvesi
geçici + sistem-paylaşımı. KALAN-GERÇEK-LEVER (öneri, onay-bekler):
PDFCHAT_OCR_DPI env-knock'u (default 300 = bugünkü-davranış; opt-in 150 =
OCR-RAM'i yarıya, kalite-denge-kullanıcıda). Davranış-kapısı olduğu için
onaysız-uygulanmadı.

## aday-58R UYGULANDI (2026-11-12, "devam et")

_ocr_dpi() modül-fonksiyonu (env PDFCHAT_OCR_DPI; default 300; 72-600 clamp;
geçersiz→300) + _try_ocr_fallback çağrı-yeri dpi=_ocr_dpi() (v44:15993-düz;
dpi=300-literal 0). Testler: test_bellek_aday58r 8P (kapı + pini + canlı-akış
150/300 + aday-33 tek-sayfa-anda teyit); belge-qa+iscten aynı-process 60P;
ruff yeşil. Kullanım-notu: taranmış-PDF zirvesi için PDFCHAT_OCR_DPI=150
(≈yarı-RAM); kalite-dengesi kullanıcıda; varsayılan-davranış değişmedi.
