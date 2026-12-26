# Sızdırmış 5 API Anahtarının Rotasyonu (2026-12-16 olayı)

Repo köküne düşen `settings.toml` içindeki **groq, ollama, cohere, openrouter,
nvidia** anahtarları sohbete eklendi (makine-dışı kopya oluştu). Git geçmişine
sızmadı (`git log --all -- settings.toml` → 0 commit) ve dosya silindi; ancak
**beş anahtarın tamamı riskli sayılmalı ve sağlayıcı panellerinden yenilenmelidir**.
Ayrıntılı olay kaydı: `dogrulama/gizli-anahtar-dokumu-20261216.md`, genel
yanıt planı: `docs/GIZLI-ANAHTAR-YANIT.md`.

> Bu adımların 1–2. maddeleri yalnızca sizin sağlayıcı hesaplarınızda
> yapılabilir; yardımcı betik anahtar değerini görmez, saklamaz veya yazdırmaz.

## 1. Eski anahtarları iptal et (sırayla)

| Sağlayıcı | Panel |
|---|---|
| Groq | `console.groq.com` → API Keys |
| Ollama Cloud | `ollama.com` → Settings → API Keys |
| Cohere | `dashboard.cohere.com` → API Keys |
| OpenRouter | `openrouter.ai` → Keys |
| NVIDIA | `build.nvidia.com` → API Keys / Settings |

Her panelde **sızdırmış anahtarı revoke/delete et**, ardından **yeni anahtar üret**
ve yalnızca bir kez kopyalayıp aşağıdaki adıma geç.

## 2. Yerel keyring'i güncelle

Eski anahtarlar hâlâ OS keyring'inde (`pdfchat` servisi, `{provider}_key`)
kayıtlıdır; uygulama rotated öncesi bunları kullanmaya devam eder. Durumu
görmek için (değerler yazdırılmaz):

```bash
.venv/bin/python scripts/anahtar_rotasyonu.py --durum
```

Her sağlayıcı için yeni anahtarı **görünmez** girip keyring'e yaz:

```bash
.venv/bin/python scripts/anahtar_rotasyonu.py --guncelle groq
.venv/bin/python scripts/anahtar_rotasyonu.py --guncelle ollama
.venv/bin/python scripts/anahtar_rotasyonu.py --guncelle cohere
.venv/bin/python scripts/anahtar_rotasyonu.py --guncelle openrouter
.venv/bin/python scripts/anahtar_rotasyonu.py --guncelle nvidia
```

Bazı sağlayıcıları artık kullanmıyorsanız eski kaydı silin:

```bash
.venv/bin/python scripts/anahtar_rotasyonu.py --sil <sağlayıcı>
```

Betik boş anahtarı ve eskiyle aynı değeri reddeder; doğrulamayı bellek içi
SHA-256 ile yapar, anahtarı ekrana/dosyaya yazmaz.

## 3. Doğrula ve kaydet

```bash
python3 scripts/gizli_anahtar_tara.py
.venv/bin/python scripts/anahtar_rotasyonu.py --durum
```

Son olarak `dogrulama/WORKLOG.md` içine **hangi sağlayıcıların döndürüldüğünü**
yazın (canlı anahtar değerini asla yazmayın).

## 4. Sızıntıyı tekrarlamamak için (aday-213)

- **GitHub PAT:** sohbete yapıştırılan `ghp_` token'ı GitHub
  Settings → Developer settings → Personal access tokens üzerinden **iptal edin**;
  yerine yalnızca gerekli kapsam ve kısa ömürlü bir token üretin (mümkünse
  fine-grained token / GitHub App).
- **Ek ve geçici dosyalar:** anahtar içeren `.cloud-attachments/*`,
  `settings.toml`, `.env` gibi dosyalar git-ignored olsa bile makine-dışı
  kopya oluşturur. Paylaştırmadan önce `python3 scripts/gizli_anahtar_tara.py`
  ile tarayın; bulgu varsa dosyayı silip ilgili kimliği rotate edin.
- **Yerel commit koruması (isteğe bağlı):**
  `git config core.hooksPath .githooks` → her commit'te gizli anahtar taraması
  + MANIFEST tazeleme + paket doğrulaması çalışır. CI zaten aynı taramayı
  her koşumda yapar (`scripts/gizli_anahtar_tara.py`, değer yazdırmaz).
