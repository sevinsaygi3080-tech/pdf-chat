# aday-83 TARAMA (2026-11-14): v44 gerekçesiz-sessiz-except envanteri — sınıflandırma + yama-önerisi

**DURUM: T1+T2+T3 UYGULANDI (2026-11-14, ask_user-onayı: "T1 + T2 + T3 (tam-temizlik)").**
Uygulama-ve-doğrulama kaydı rapor-sonundadır; yukarıdaki sınıflandırma tarama-anı-kesittir.

## Yöntem
aday-66 guard'ıyla BİREBİR (tests/test_except_hijyeni_aday66.py::test_yeni_sessiz_except_gerekceli):
`ExceptHandler` gövdesi tek-`pass` VE `pass`-satırında/üstünde yorum-yok. Tek-fark: her-siteye
kapsayan-fonksiyon + try-gövdesi-bağlamı eklendi (envanter: pytest-tmp/v44_except_envanteri.txt).

## DÜZELTME-KAYDI (aday-61x-dersi: mekanizma-kanıtı-şart)
aday-81-kaydındaki "2026-11-14 gerçek-sayım: v44=33-aday" sayısı guard-yöntemiyle
**yeniden-üretilemedi** (ölçüm-tanımsızdı). Gerçek-sayı (AST-sayımı, bugün):
**v44=55, toplam=79** — aday66_sessiz_except_izinli.json ile BİREBİR-eşit
(guard-yeşil; aday-82-yamaları sayımı-değiştirmedi). Sonuç: v44-borcu 55-site,
analist-"12-merged"-iddiası-zaten-aday-66'da-8'e-inmişti (izinli-JSON'da merged=8).

## Sınıflandırma-özeti (55 site)
| Grup | Adet | Nitelik | Öneri |
|---|---|---|---|
| A | 35 | Tk/UI yaşam-döngüsü: yok-edilmiş-widget TclError, after/after_cancel reddi, queue.Empty pompa-normalliği, thread-güvenli-tk-silme monkeypatch'i (8 site) | T1: gerekçe-yorumu |
| B | 12 | tmp-unlink/close/flush yarışı, opsiyonel-import, best-effort-çıkarım | T1: gerekçe-yorumu |
| C3 | 3 | tkinterweb find_text/_not_vurgula — iç-API; geniş-yakalama-haklı | T1: gerekçe-yorumu (veya log.debug) |
| C2 | 4 | geniş `Exception` → daraltılabilir (davranış-değişir) | T2: tip-daraltma |
| D | 1 | `except AttributeError` around ATTRIBUTE-SET (msg_area None-olabilir) | T3: None-guard (ayrı-analiz) |

## Yama-katmanları
- **T1 (50 site, davranış-değiştirmez):** her-`pass`'e tek-satır-gerekçe-yorumu;
  izinli-JSON güncellenir (v44: 55→5). Risk-sıfır; guard-testi tek-doğrulayıcı.
- **T2 (4 site, davranış-değiştirir — onay-şart):** C2-daraltmaları. Risk: dar-liste-dışı
  beklenmedik-tip artık-yayılır → hedefli-test + tam-headless-şart.
- **T3 (1 site, davranış-değiştirir):** L20019 — attr-set'te AttributeError mümkün-değil
  (msg_area None-senaryosu); None-guard-daha-doğru. Ayrı-analiz-le-onaylanmalı.

## Site-tablosu (55)
| Satır | İstisna-tipi | Kapsayan | Grup | Öneri |
|---|---|---|---|---|
| L605 | `ImportError` | `<modül>` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L1698 | `FileNotFoundError` | `save_index_to_disk` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L3459 | `OSError` | `save_settings` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L6092 | `ImportError` | `_map_cohere_exception` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L6357 | `(AttributeError, TypeError)` | `_call_economic_summary_once` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L6694 | `tk.TclError` | `_canli_tavan_kirp` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L6808 | `tk.TclError` | `reveal_message_index._focus` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L6821 | `tk.TclError` | `_flash_widget` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L6828 | `tk.TclError` | `_restore_border` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L11730 | `OSError` | `bitir` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L11742 | `(OSError, ValueError)` | `vazgec` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L11746 | `OSError` | `vazgec` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L11974 | `Exception` | `flush_pending_tk_deletions` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L11984 | `Exception` | `_font_del_thread_safe` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L11988 | `Exception` | `_font_del_thread_safe` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L11998 | `Exception` | `_image_del_thread_safe` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L12002 | `Exception` | `_image_del_thread_safe` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L12009 | `Exception` | `<modül>` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L12013 | `Exception` | `<modül>` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L12023 | `Exception` | `_schedule_tk_destructor_flush` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L13301 | `tk.TclError` | `_copy_history_report` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L13834 | `queue.Empty` | `_start_belge_ceviri_worker._pomba` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L14084 | `queue.Empty` | `_saglik_penceresi._pomba` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L14206 | `queue.Empty` | `_start_not_ceviri_worker._pomba` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L14409 | `queue.Empty` | `_start_sec_cevir_worker._pomba` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L14454 | `(RuntimeError, tk.TclError)` | `_kutuphane_paneli` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L14701 | `(RuntimeError, tk.TclError)` | `_quiz_penceresi._kontrol` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L14738 | `(RuntimeError, tk.TclError)` | `_yedekleme_paneli` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L15174 | `(RuntimeError, tk.TclError)` | `_start_provider_key_check.poll` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L15637 | `(AttributeError, OSError)` | `_try_ocr_fallback` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L15685 | `OSError` | `_copy_file_to_user_dir` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L18426 | `Exception` | `_schedule_semantic_model_unload` | C2 | T2: tip-daraltma |
| L19041 | `(tk.TclError, AttributeError)` | `_worker_streaming._on_stream_finished` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L19154 | `tk.TclError` | `_clear_failed_stream` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L19180 | `(tk.TclError, AttributeError, TypeError, ValueError)` | `_schedule_streaming_reflow.reflow` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L19185 | `tk.TclError` | `_schedule_streaming_reflow` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L19243 | `tk.TclError` | `_update_streaming_ui` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L19256 | `tk.TclError` | `_update_streaming_ui` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L19282 | `tk.TclError` | `_streaming_finalize_scroll` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L19289 | `tk.TclError` | `_streaming_finalize_scroll` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L19296 | `tk.TclError` | `_streaming_finalize_scroll` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L19960 | `(AttributeError, tk.TclError)` | `_add_streaming_bubble` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L20019 | `AttributeError` | `_stop_streaming` | D | T3: try/except-KALDIR → `if self.msg_area is not None:` None-guardı (ayrı-analiz; davranış-değişir) |
| L22991 | `tk.TclError` | `_sorguyu_duzenle` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L23289 | `Exception` | `_kaynak_sayfasina_git._dene` | C2 | T2: tip-daraltma |
| L23533 | `Exception` | `_open_html_viewer._bul` | C3 | gerekçe-yorumu (T1) veya log.debug |
| L23552 | `Exception` | `_open_html_viewer._bul` | C3 | gerekçe-yorumu (T1) veya log.debug |
| L24088 | `Exception` | `_open_html_viewer._ilk_vurgu` | C3 | gerekçe-yorumu (T1) veya log.debug |
| L24093 | `(RuntimeError, tk.TclError)` | `_open_html_viewer._ilk_vurgu` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L24163 | `(RuntimeError, tk.TclError)` | `_viewer_ceviri_penceresi._ilerle_async` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L24286 | `(RuntimeError, tk.TclError)` | `_viewer_ceviri_isi.run_wrap` | A | gerekçe-yorumu (T1; davranış-değişmez) |
| L24425 | `Exception` | `_open_url_dialog.do_load._isci._yukle` | C2 | T2: tip-daraltma |
| L24433 | `OSError` | `_open_url_dialog.do_load._isci` | B | gerekçe-yorumu (T1; davranış-değişmez) |
| L24440 | `Exception` | `_open_url_dialog.do_load._isci._tekrar_aktif` | C2 | T2: tip-daraltma |
| L24841 | `Exception` | `main` | B | gerekçe-yorumu (T1; davranış-değişmez) |

## Bekleyen-kullanıcı-yanı-kanıtları (bu-turu-illgilendirmez; hatırlatma)
semantik-önbellek-HIT-kanıtı + F1-çeviri-denemesi: kullanıcının --run oturumu-bekler
(HIT-INFO v44:16301 satırı); ~90-ileti-kırpma "2-mesajla-tetiklenmez"-beklenen-davranış.


## UYGULAMA-KAYDI (T1+T2+3; 2026-11-14, ask_user-onaylı)
- **T1 (50 site):** her-pass'e tek-satır-gerekçe-yorumu (satır-sayısı-koruyan; descending-
  sıra-edit). T2-pass'lerine de yorum (daraltma-sonrası-sessiz-pass-kalır).
- **T2 (4 site):** `_schedule_semantic_model_unload`-after_cancel-try → (RuntimeError,
  tk.TclError); `_kaynak_sayfasina_git._dene`-lift/focus-try → aynı-ikili; URL-dialog
  `_yukle`-dialog.destroy-try → aynı-ikili; `_tekrar_aktif`-configure-try → tk.TclError.
  NOT: `_schedule_semantic_model_unload`'daki-dış `except Exception` (log.debug'lı,
  bare-pass-değil) KASDİLİ-KORUNDU — 55-listesi-dışı, kapsam-dışı.
- **T3:** `_stop_streaming` try/except-AttributeError (4-satır) → None-guard (4-satır;
  satır-kayması-yok). Ön-analiz: msg_area yalnız-__init__-L12954'te-atanıyor; attr-set'te
  AttributeError ölü-dal; guard-davranış-eşdeğeri.
- **izinli-JSON:** v44 55→0, toplam 79→24 ("not"-alanına-güncelleme-notu).
- **TESTLER:** tests/test_aday83.py 5P (gerekçesiz=0 / izinli-0+24 / T2-dört-pin /
  T3-None-guard-AST / T1-örnek-yorum-pinleri). Pin-dersleri: (a) `is not None` →
  ast.IsNot (Is-değil); (b) ad-tablosu-aynı-adlı-iç-fonksiyonları-birleştirir →
  (fonksiyon-son-adı, try-gövdesi-çağrı-adı)-pini; (c) iç-içe-try gövde-taraması-dış-
  try'ın-pin'ini-çirkinleştirir → nested-Try-dışı-tutma.
- **KOŞUMLAR:** hedefli 57P+8S; TAM-HEADLESS **2608P+878S 0-F** (koşum-24);
  ruff-yeşil; hedefli-Xvfb (aday69+72+url_indirme+embedding_tuning+gecmis_goster+
  surukle_birak+stream_tr+oturum62) **46P+1S** ✓.
