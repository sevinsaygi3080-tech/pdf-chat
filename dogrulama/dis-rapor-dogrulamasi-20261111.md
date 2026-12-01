# Dış-rapor doğrulaması (2026-11-11, aday-34) — "bu öneriler gerçek mi"

İkinci dış inceleme (13 madde + düşükler) kod-kanıtıyla doğrulandı. Raporun kendi
kabulu: "Kod çalıştırılmadı; 4 dosya paylaşıldı; bazı fonksiyonlar paylaşılmadı."
Örüntü: **okuyabildikleri dosyalardaki bulgular büyük ölçüde gerçek; sahip olmadığı
dosyalara dair iddialar büyük ölçüde sahte.**

## KARAR TABLOSU

| # | İddia | Karar | Kod-kanıtı |
|---|---|---|---|
| 1 | worker'dan `self.after` | **KISMEN GERÇEK** | `iscten_after` köprüsü VAR (v44:2717, 36 çağrı; aday-21). Ama 8 listeli fonksiyonda doğrudan `self.after` sürüyor: `_try_ocr_fallback` ×1 (gerçek worker), `_convert_file_to_pdf_background` ×6, `_check_pdf/document/pages_size_or_warn` ×2/3/3, `_load_all_pdfs_restore` ×1, `_on_retry` ×1. `_autosave_async`/`_release_normal_worker` temiz (0). Risk teorik: 5 yeşil zincir + kullanıcı oturumlarında belirti yok. Yama = orta-scope migration. |
| 2 | `session_` önek uyuşmazlığı → Yükle bozuk | **GERÇEK (kesin)** | Yazıcı normalize ediyor (v44:~10897 `data[f"session_{session_id}" if not ...]`), okuyucular HAM id: `load_pdf_session` → `data.get(session_id)` (10943), `load_all_…` → `if session_id in data` (11888), `delete_session_from_pdf` → ham (10999). `self.session_id` ham zaman-damgası (24262: `datetime+uuid`). Test-pin yok (yalnız stub). Sonuç: tarayıcı-Yükle per-PDF geçmişi BULAMAZ. |
| 3 | purge aktif oturumu da siliyor | **GERÇEK (kesin)** | `_purge_pdf_session_file` (21791): `not k.startswith(current_session_base)`; çağıran `_delete_all_sessions` (21811-21812) `current_session_base = self.session_id` (HAM) → önekli anahtarlarla asla eşleşmez → "Aktif oturumu koru" yorumuna rağmen aktif oturum da silinir. |
| 4 | URL indirme: donma + sınır-yok + üzerine-yazma | **GERÇEK** | `_open_url_dialog` (24069) içinde `requests.get(url, timeout=30, stream=True)` (24128) — dialog'da = ana-thread. `iter_content` döngüsünde bayt-sayacı yok (yalnız content-length başlığı okunuyor); content-type denetimi yok; `open(save_path,"wb")` → üzerine yazma (`_copy_file_to_user_dir` bu akışta kullanılmıyor). |
| 5 | sayfa-regex `[-–tove]+` | **GERÇEK (kesin)** | merged_auxiliary_modules.py:1438 karakter sınıfı gerçekten `t,o,v,e` harflerini içeriyor → "3 ve 5" → 3-5 aralığı. Önerilen düzeltme doğru desen. |
| 6 | ana-thread'de Zeyrek yüklenebilir | **KISMEN** | Mekanizma doğru: `_ensure_loaded` ağır yükü ÇAĞIRAN thread'de yapar (v44 ~775-800 "LOCK DIŞINDA ağır I/O" = inline), `_send` ana-thread'de, aday-31 kök-zinciri erişir. Ama: startup'ta Zeyrek PRELOAD var (12419 "Zeyrek preload tamamlandı"), module-level önbellek (zeyrek_combined lru_cache :2040), retry-interval, ve get_stem yalnız dil-adlı sorgularda ≤6 token → pratikte dar uç-durum. nonblocking önerisi makul, düşük öncelik. |
| 7 | except-tuple tanımsız ad (tk, tomllib) | **SAHTE (siteler)** | `import tkinter as tk` module-level (:62), `import tomllib` module-level (:211) → adlandırılan sitelerde NameError senaryosu imkansız. (llama-cpp worker-except kısa derece doğrulanmadı — merged:5622.) |
| 8 | `_valid_quote` ImportError çökmesi | **KISMEN** | Sarmsız `from pdfchat_ocr_quote_audit import _valid_quote` gerçek (pdfchat_local_actions.py:221/230/239) AMA modül her zaman pakette (workspace'te mevcut + testleri var) → kırılma yalnız bozuk-kurulumda. Savunmacı try eklemek ucuz, gereklik düşük. |
| 9 | Configure-handler birikimi | **DOĞRULANAMADI/KISMEN** | v44'tte tek `<Configure>` bind var (19948, `text_widget._textbox` — tablo değil). merged:8893 `parent.bind("<Configure>", reflow_columns, add="+")` gerçek; parent'ın tablo-başına mı paylaşımlı mı olduğu ayrıca izlenmeli. İddianın v44 kısmı yok. |
| 10 | keyring yoksa anahtar düz-metin diske | **GERÇEK (bilinçli tasarım)** | v44:3219 docstring aynen: "backend hatalarında settings kullanılır"; keyring-fail → False, çağıran settings'e yazar. Öneri (oturum-belleği + uyarı) meşru ama davranış-değişikliği → kullanıcı kararı. |
| 11 | zip-slip (`_yedekten_geri_yukle`) | **SAHTE** | Rapor yazarı dosyaya sahip olmadığını yazdı; kod zaten korunmuş: `pdfchat_yedek.py:25 _gvenli_hedef` — `user/` öneki zorunlu, `../` kaçışı ve mutlak yol reddi (resolve+parents), üye-başına ve toplam boyut-sınırı, manifest zorunlu (97-135). |
| 12 | tekrar-tekrar tam-hash (performans) | **GÖZLEM kısmen / ÇÖZÜM RED** | İki `qa_guard` (19099 qa_request_guard, 19460 guard_single) ayrı yollar — "her istekte iki kez" kanıtsız. Önerilen mtime-cache çözümü aday-25'te 6b RET ile reddedilen tasarımın aynısı: stat `os.utime` ile sahtelenebilir (suitin pin-testi kanıtlı); raporun kendi uyarısı ("aynı boyut+mtime yakalanmaz") tam da o deliği kabul ediyor. Bütünlük kararı kesin — uygulanmaz. |
| 13 | `join_all` iş-parçacığı-başına timeout | **GERÇEK** | v44:11930: her alive thread'e `t.join(timeout=timeout)` — kümülatif. Deadline önerisi doğru, küçük yama. |

## Düşükler
- `_kaynak_sayfasina_git` UnboundLocalError: **SAHTE** — `active`, `_dene` tanımından ÖNCE atanyor (lineer akış; v44 ~23040-23085).
- `_streaming_text_widgets` sınırsız: **SAHTE** — temizleme var (19154-55 `.remove(...)`).
- `assert` + `-O`: genel bilgi, gerçek (vakalar ayrıca sayılmadı).
- `_fallback` doc.close: doğrulanamadı (pymupdf4llm_patch).
- CTk name-mangled erişim: **GERÇEK** (v44:553 `_DrawEngine__…`) — kırılganlık notu meşru.

## Özet
- **Kesin gerçek:** #2, #3, #4, #5, #13 (+CTk düşükü) → #2+#3 veri-erişim kaybı, en yüksek öncelik.
- **Kısmen/doğrulanamadı:** #1, #6, #8, #9.
- **Sahte:** #7 (siteler), #11, düşük-1, düşük-2.
- **Çözüm reddedilen tasarım:** #12 (6b kararı).
- **Tasarım kararı:** #10 (güvenlik davranışı değişir).

YAMA YAPILMADI — "hiçbir bulgu onaysız yamalanmaz" kuralı. Onay bekleyen öneri
sırası: (1) #2+#3 (küçük yama, büyük etki), (2) #4, (3) #5, (4) #13, (5) #1
migration, (6) #6+#8 savunmacı satırlar, (7) #10 tasarım kararı.
