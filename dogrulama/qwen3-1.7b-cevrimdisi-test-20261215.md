# Qwen3 1.7B çevrimdışı test — 2026-12-15

Bu rapor bu makinede yapılan canlı ölçümün kaydıdır.
Anahtar ve model dosyası bu repoda yoktur.

## Kurulum

- Model: `Qwen3-1.7B-Q4_K_M.gguf`, 1.107.409.472 bayt.
- Kaynak: Hugging Face `unsloth/Qwen3-1.7B-GGUF`.
  Resmî `Qwen/Qwen3-1.7B-GGUF` reposunda Q4_K_M yoktur; yalnız Q8_0 vardır.
- SHA-256: `b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897`
- Konum: `~/.local/share/pdf-chat/data/system/models/Qwen3-1.7B-Q4_K_M.gguf`
  Yani uygulamanın `_discover_gguf_models()` aradığı sistem modelleri dizini.
  Keşif bu dosyayı buldu (1 kayıt).
- Çalışma zamanı: `llama-cpp-python 0.3.38`, `.venv` içine kaynak koddan derlendi.
  Python 3.13 için hazır tekerlek kurulmadı; derleme birkaç dakika sürdü.
- Donanım: Intel Core i5-2430M (4 iş parçacığı, 2.40 GHz), 7.7 GiB RAM.
  Eski bir dizüstü CPU'sudur. Hız sonucu bu donanıma özeldir.

## Kod durumu

- GGUF bugün yalnız `LocalPreprocessor` ön işleminde kullanılır
  (küçük `n_ctx`, kısa üretim, 8 sn zaman aşımı).
- Üretken çevrimdışı sohbet yolu yoktur. Sohbet yalnız çevrimiçi sağlayıcılardır.
- Çevrimdışı yanıt yolu üretken model değildir; ekstraktif seçkidir
  (`pdfchat_offline_answers.build_offline_answer`).
- Bu yüzden test, modeli doğrudan `llama_cpp.Llama` ile koştu.
  Uygulama sohbetine bağlamadı. Ürün kodu değişmedi.

## Yöntem

- PDF: `Dirençlilikten Nefret Ediyorum.pdf`, 61 sayfa, yaklaşık 298.000 karakter.
- Bağlam: `ChatEngine.smart_context` (BM25 hazır) + `build_system_prompt`.
  Yerel koşu 5.000 karakter bütçe; çevrimiçi koşu 11.500 karakter bütçe kullandı.
  Bütçe farkı hızı etkiler. Sayfa sayısı ve sorular aynıdır.
- Yerel ayar: `n_ctx=8192`, 4 iş parçacığı, `flash_attn=True`, `use_mmap=True`.
- Çevrimiçi ayar: Groq `openai/gpt-oss-20b`, uygulamanın `call_api` yolu.

## Hız — yerel

| Ölçüm | Sonuç |
|---|---|
| Model yükleme | ~1.1-1.4 sn |
| Süreç RSS (yük sonrası) | ~2.4 GB |
| Kısa soru, 20 jeton, `think` açık | 5.8 sn, ~3.4 jeton/sn |
| Uzun bağlam (~1460 giriş jetonu), 250 jeton, `think` açık | 249.6 sn, ~1.0 jeton/sn |
| Kısa bağlam, 120 jeton, `think` açık | ~31 sn, ~3.9 jeton/sn |
| Kısa bağlam, 120 jeton, `/no_think` | ~68-74 sn, ~0.8-0.9 jeton/sn |

- `/no_think` bu kurulumda hızlandırmadı. Yanıt yine `<think>\n\n</think>`
  zarfıyla başladı. Süre daha uzun sürdü.
- 2 iş parçacığı 4 iş parçacığından hızlı olmadı. Fark küçüktür.
- Sonuç: bu makinede 250 jetonluk bir PDF yanıtı dakikalar sürer.
  Yükleme hızlıdır (1 sn). Üretim yavaştır. Darboğaz CPU'dur.

## Hız — çevrimiçi

| Soru | Süre | Çıktı jetonu |
|---|---|---:|
| Bu kitabın ana tezi nedir? | 1.0 sn | 273 |
| Homo resiliens ne demektir? | 6.2 sn | 455 |

- Çevrimiçi yanıtlar 1-6 sn sürer. Yerel yanıt aynı büyüklükte 30-250 sn sürer.
- Çevrimiçi yaklaşık 5-90 kat hızlıdır. Bu ölçümde fark büyüktür.

## Kalite

Yerel (kısa bağlam, `/no_think`, 60 jeton):

> Kitabın ana tezi, **dirençlilik kavramının eleştirilmesi** ve
> **homo resiliens fikrinin mistisizm ve acıyı erdem sayan söylemdir**
> şeklinde ifade edilir.

Çevrimiçi (aynı soru): ana tezi ideolojik araç / uyum söylemi olarak
daha ayrıntılı ve sayfa atıflarıyla verdi.

Gözlem:

- Yerel model Türkçe'yi anlar. Konuyu doğru özetler. Tek cümlede doğru yönü verir.
- Yerel model ayrıntıda zayıftır. Atıf (KAYNAKLAR sayfaları) üretmedi.
  Talimat biçimini (başlık, liste, son iki satır) uzun bağlamda koruyamadı.
  `think` açıkken yanıtın çoğu İngilizce iç düşünceye gitti; Türkçe yanıt
  250 jeton sınırına takıldı ve yarım kaldı.
- `/no_think` ile kısa Türkçe yanıt verildi. Ama hız kazancı olmadı.
- Çevrimiçi model aynı soruda daha uzun, kaynaklı ve biçimli yanıt verdi.

Bu bir kalite puanı değildir. Küçük örneklemde göz ile değerlendirmedir.
Puanlama yapılmadı.

## Not — çevrimiçi ölçümde görülen tuhaflık

`ChatEngine.send_message` ile yapılan ilk çevrimiçi denemelerde model
sorguyu görmedi; "Sorunuzu belirtin" türü yanıtlar geldi (1.0 sn ve 6.0 sn).
Aynı bağlam ve soru `call_api` ile doğrudan ikinci kez gönderilince
doğru yanıt alındı (1.0 sn ve 6.2 sn). Fark, zincir yolunun sorguyu
taşıyıp taşımadığı olabilir.

Bu rapor bu tuhaflığı düzeltmez. Yalnız kaydeder.
Zincir kodu bu işte değişmedi.

## Sonuç

- Qwen3 1.7B Q4_K_M bu makinede kuruldu ve çalıştı. Keşif listesinde görünür.
- Bu makinede kullanılabilir hızda değildir. 30-250 sn/yanıt.
- Yeni makinede (modern 4+ çekirdek) hızın çok daha iyi olması beklenir.
  Bu rapordaki hız o makineye genellenmez.
- Ürüne çevrimdışı üretken sohbet eklenmedi. Bu bir sonraki iş olur:
  yerel sağlayıcı halkası ya da zincire yerel halka. Zaman aşımı ve
  iptal kuralı o işte ayrıca gerekir (yerel üretim 30 sn üstü sürebilir).

## Kısıtlar

- Tek makine, tek PDF, 2-4 soru. Ağ ve sağlayıcı yükü çevrimiçi süreyi değiştirir.
- Bağlam bütçesi yerel/çevrimiçi arasında farklıdır (5.000 / 11.500 karakter).
- Yerel ölçümde `think` davranışı sürümü etkiler. llama-cpp-python 0.3.38 kullanıldı.
