# Sağlayıcı / model kalite matrisi — 2026-12-15

Bu matris canlı ölçektir. 2026-12-15 günü bu makinedeki anahtarlarla
çalıştırıldı. Anahtar değeri bu dosyada yok.

Yöntem:

- Tur 1: her sağlayıcıdaki her model — 1 kısa soru ("Türkiye'nin başkenti?
  Yalnızca şehir adını yaz."). Doğru cevap Ankara ise geçti.
- Tur 2: Tur 1'i geçen modellerle 4 soru — matematik (17×24), mantık
  (tavuk/ördek bulmacası), Türkçe çoğul, tek cümle özet.
- Süreler tek koşu süresidir. Ağ ve sağlayıcı yükü süreyi değiştirir.
- "Boş yanıt": sağlayıcı HTTP 200 verdi ama uygulama gövdeyi okuyamadı.
  Bu, modelin cevap üretemediği anlamına gelmez; uzun akıl yürütme
  jeton sınırına takılabilir.

## Sonuçlar

| Sağlayıcı | Model | Tur 1 | Tur 2 doğru | Ort. süre (sn) | Durum |
|---|---|---:|---:|---:|---|
| Groq | openai/gpt-oss-20b | geçti | 3/4 (mantık boş) | ~4,7 | çalışıyor |
| Groq | openai/gpt-oss-120b | geçti | 3/4 (mantık boş) | ~6,1 | çalışıyor |
| Groq | qwen/qwen3.8-27b | geçti | 3/4 (mantık yanlış) | ~5,8 | çalışıyor |
| Groq | minimaxai/minimax-m2.7 | hata | — | — | model erişilemiyor |
| Groq | meta-models/muse-spark-open | hata | — | — | kullanım koşulu onayı istiyor |
| Ollama Cloud | gpt-oss:120b | HTTP 402 | — | — | kredi yok |
| Ollama Cloud | gpt-oss:20b | HTTP 402 | — | — | kredi yok |
| Ollama Cloud | gemma4:31b | HTTP 402 | — | — | kredi yok |
| Ollama Cloud | deepseek-v4.1-flash | HTTP 402 | — | — | kredi yok |
| Ollama Cloud | glm-5.3-flash | HTTP 402 | — | — | kredi yok |
| Ollama Cloud | minimax-m3.1-flash | HTTP 402 | — | — | kredi yok |
| Ollama Cloud | kimi-k2.6 | HTTP 402 | — | — | kredi yok |
| Cohere | command-a-03-2025 | geçti | 4/4 | ~4,7 | çalışıyor |
| Cohere | c4ai-aya-expanse-32b | geçti | 3/4 (mantık yanlış) | ~5,8 | çalışıyor |
| OpenRouter | openrouter/free | geçti | 2/4 (mantık boş, özet kısa) | ~4,8 | çalışıyor, dalgalı |
| OpenRouter | nvidia/nemotron-3-ultra-550b-a55b:free | geçti | 3/4 (mantık boş) | ~7,8 | çalışıyor |
| NVIDIA | minimaxai/minimax-m3.1-flash | geçti | 3/4 (mantık yanlış) | ~5,6 | çalışıyor |
| NVIDIA | nvidia/nemotron-3.5-lightning-30b-a3b | boş yanıt | — | — | kısa cevap boş |
| NVIDIA | nvidia/nemotron-3.5-bolt-e4b | HTTP 400 DEGRADED | — | — | bozuk |

## Sıralama (bu ölçümle)

1. **Cohere — command-a-03-2025**: 4/4 doğru, en dengeli. Uzun belgeler
   için de uygun (256k bağlam).
2. **Groq — openai/gpt-oss-20b**: 3/4 doğru, en hızlı. Günlük soru için
   en iyi hız/kalite dengesi.
3. **Groq — qwen/qwen3.8-27b** ve **Groq — openai/gpt-oss-120b**: 3/4
   doğru; 20b'den yavaş.
4. **NVIDIA — minimaxai/minimax-m3.1-flash**: 3/4 doğru. Mantık sorusu
   yanlış.
5. **OpenRouter — nemotron-3-ultra (free)**: 3/4 doğru ama mantık boş
   ve yavaş.
6. **Cohere — c4ai-aya-expanse-32b**: 3/4 doğru.

## Kullanım önerisi

- Genel sohbet: Cohere command-a-03-2025 veya Groq gpt-oss-20b.
- Hız önemliyse: Groq gpt-oss-20b.
- Uzun PDF özeti: Cohere command-a-03-2025 (256k bağlam).
- NVIDIA kullanılacaksa: yalnız minimaxai/minimax-m3.1-flash.
  Bolt bozuk; lightning kısa cevapta boş dönüyor.
- Ollama Cloud: kredi eklenmeden kullanılamaz (HTTP 402).
- Groq minimax-m2.7 ve muse-spark-open: bu hesapta kullanılamaz.

Not: Sıralama tek günlük küçük ölçümle yapıldı. Üretim kararı için
daha çok soru ve belge içeriğiyle tekrar ölçüm gerekir.
