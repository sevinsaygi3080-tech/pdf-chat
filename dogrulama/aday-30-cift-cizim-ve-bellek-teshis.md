# aday-30 teşhis raporu: çift-çizim + sorgu-anı bellek-zirvesi (2026-11-10)

## Zincir-4 doğrulaması (kullanıcı makinesi, aday-29 paketi)

`ruff` kapısı yeşil; faz-1 **2348P/866S** (7:48) + faz-2 Xvfb **3209P/6S**
(5 grup) — aday-24 baseline'ına tam uyumlu (+2P benim eklenen pin-testleri).
AppImage üretildi + duman testleri OK. `--run`: 61 sayfalık PDF, sorgu-1
ollama 402 → çevrimdışı ekstraktif yedek doğru devreye girdi, sorgu-2 Groq
`finish_reason=stop`. Aday-25→29 zinciri KAPANDI ve doğrulandı.

## Bulgu-A: "yanıt penceresi iki kere çiziliyor" — GERÇEK, bilinçli tasarım

**Kod-kanıtı:** `_toggle_theme` (v44 ~22984) → `_rebuild_ui_colors` →
"**Sohbet balonları render anındaki paletle çizilir; renk haritası zengin
renderer iç öğelerini kapsamaz**" yorumuyla `self._load_history_to_ui
(self.history)` (v44 ~22918-22925) — tema her değişimde TÜM sohbet
balonlarını yeniden çizer. Akış sürerken atlanır (`_streaming_active`
koruması). Kullanıcı log'undaki desen birebir: her "Tema değiştirildi"
→ "History UI yüklendi: 4 mesaj" → 2 render (3769 + 2633 char).

**Kanaat:** Bug değil; palet-değişiminin tek güvenli yolu. Rastgele/oto
tetiklenmiyor; yalnız kullanıcı temaya basınca olur. Rahatsız edici his:
yeniden çizimde flash/scroll-sıçraması.

**Seçenekler (onay bekliyor):**
- A1 (düşük dokunuş): reload'dan önce sohbet scroll-konumu saklanıp
  geri yüklenir (flash hissi azalır; davranış aynı).
- A2 (davranış değişir): tema-değişimi balonları yeniden çizmez; yalnız
  yeni mesajlar yeni paletle çizilir → eski balonlar eski paletle kalır
  (karışık görünüm — önerilmez).
- A3: dokunma (bilinçli davranış; sadece farkı bil).

## Bulgu-B: sorgu-anı aşırı bellek → OOM-killer diğer uygulamaları öldürüyor

**Log-kanıtı (zaman çizelgesi):**
- 02:26:25-27: PDF yüklendi → "BM25 indeks hazırlanıyor" + "Semantic indeks
  hazırlanıyor"; "Semantic cache'de kayıt yok; bu koşuda yeni build alınacak"
- 02:27:14: **sorgu-1 gönderildi** (build'ler hâlâ koşuyor)
- 02:27:33: SemanticIntentResolver ilk FastEmbed başlatması (18 s)
- 02:27:42: çevrimdışı-ekstraktif yedek → SpaCy yükleme
- 02:29:02-10: BM25 bitti (1182 parça, 164.8 sn); **semantic build bitiş
  satırı log'da yok → 5+ dakika sürdü**

**Kod-kanıtı:** `_build_semantic_index` docstring: "Semantik indeksi BM25
veya Zeyrek'in bitmesini **beklemeden** hazırla" (v44 16112) → iki ağır
build bilinçli PARALEL koşar; sorgu üstüne gelince üç ağır iş aynı
pencerede: semantic-embed (ONNX arena) + BM25 (1182 parça) + sorgu-yolu
(bağlam + model + çevrimdışı yedekte SpaCy). Embedding pool sağlam
(kimlik-anahtarlı paylaşım, weak-ref; pdfchat_embedding_pool 176 satır);
threads=2 default (v44 3164); batch env-kapısı var
(`PDFCHAT_EMBEDDING_BATCH_SIZE`, `PDFCHAT_EMBEDDING_THREADS` — v44 3190).

**Kanaat:** Gerçek ve beklenir bir zirve; ama **ölçüm yok** (sandbox'ta
ölçmek imkansız: 1G RAM, fastembed yok). OOM-killer uygulama-sürecini
öldürmemiş (02:31'de sorgu-2 akıyor) — en büyük RSS'li yan uygulamalar
kurban olmuş, tipik davranış.

**Seçenekler (onay bekliyor):**
- B1 (yama yok; sistem-düzeyi, EN ETKİLİ): 7.7G RAM + **swap YOK** koşumda
  4-8G swap dosyası ekle: `sudo fallocate -l 8G /swapfile && sudo chmod 600
  /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile` (+fstab).
  Zirve diske sızar, OOM sonlanması biter; build 5 dk uzasa da çalışır.
- B2 (env-only; yama yok): sorgu öncesi `PDFCHAT_EMBEDDING_THREADS=1
  PDFCHAT_EMBEDDING_BATCH_SIZE=8 ./pdf-chat.sh --run` → ONNX arena ve
  tepe bellek düşer; embed build yavaşlar.
- B3 (kod-yaması, orta): sorgu-aktifken build'leri frenle (batch-arası
  duraklatma bayrağı) veya build'leri sıralıya al → zirve düşer, toplam
  build süresi uzar; "beklemeden hazırla" tasarım kararı değişir.
- B4 (ölçüm önce): yamadan önce sorgu-anında `smem -t -k` veya
  `watch -n2 'free -h'` + uygulama RSS'i kaydet → yama kapsamı kanıta
  göre seçilir.

## Netleştirme (kullanıcı sorusu: "geçişlerde yanıt penceresi iki kere çizilmiyor mu?")

Hayır — aynı pencere asla iki kez var olmuyor. Kod-kanıtı: `load_messages` →
`_render_window` (v44 ~6509) her çağrıda ÖNCE `clear_messages()` +
`update_idletasks()` yapıyor (mevcut balonlar yok edilmeden yenisi çizilmez;
üst-üste binekme imkansız). Log'daki toggle-başına İKİ "Single textbox render"
satırı aynı pencerenin çift çizimi değil, İKİ FARKLI asistan balonunun
(3769 = 402-yedek yanıt, 2633 = Groq yanıtı) birer kez yeniden çizimidir;
4 mesajın 2 soru balonu zengin-render kullanmadığından log satırı üretmez
("History UI yüklendi: 4 mesaj" tam kümenin kanıtı). Yani tema geçişi =
TEMİZLE → tüm görünür balonları TEK SEFERDE yeniden çiz (destroy+recreate);
görsel etkisi kalıcı kopya değil, kısa flaş/titreşimdir. 02:31:50-06 arası
6 geçiş kullanıcının hızlı test tıklamaları; döngü her seferinde aynı.

## Karar bekleyen
1. Bulgu-A: A1 / A2 / A3?
2. Bulgu-B: B1 / B2 / B3 / B4 (karışım olabilir; önerim B1+B4, sonra gerekirse B3)?
3. Eskiden bekleyen: OpenRouter a/b/c; ollama kredisi (sorgu-1 402'yi
   doğruladı — çözerse çevrimdışı yedek devre dışı kalır).
