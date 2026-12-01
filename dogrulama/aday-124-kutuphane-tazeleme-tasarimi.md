# aday-124 — Kütüphane penceresi canlı-tazeleme (TASARIM — yama-onay-bekler)

Kaynak: DIŞ-ANALİZ-13 **HATA 8** (kullanıcı-sunanı "Hata Tasnif Raporu", 2026-11-26).
Hüküm: semptom-GERÇEK; analistin-önerilen-tek-satır-fix'i-BİZİM-ağaçta-UYUMSUZ
(below). Bu belge 120b-kuralı-sırasıyla: tasarım-ÖNCE, yama-AYRI-onay.

## 1. Semptom ve kanıt-durumu
- Semptom: kütüphane penceresi açıkken PDF yüklendiğinde "Aktif Et" bölümü
  anında güncellenmiyor; pencere kapat/aç ile düzeliyor.
- Ağaç-kanıtı (2026-11-26): `_pdf_ready`@16595 ve `_document_ready`@16628
  gövdelerinde kütüphane-tazeleme-kanca-YOK; pencere yalnız açılışta
  `_doldur` ile dolduruluyor (`eski` destroy düzeni @14949-14965).
- Fix-uyumsuzluk-kanıtı: sınıf-metodu `self._kutuphane_yenile` YOK; yalnız
  pencere-yerel bağlama `win._kutuphane_yenile = _doldur`@15092 → analist
  fix'i (`self._kutuphane_yenile()` çağrısı) mevcut-ağaçta AttributeError
  üretir. (K-2-tipli dış-analiz-taban-farkı: analist-env farklı-sürüm.)

## 2. Tasarım (Seçenek-A: sınıf-düzeyi zayıf-hook — önerilen)
1. Sınıf-özniteliği: `self._kutuphane_tazele: Callable[[], None] | None = None`
   (init'te None; __init__ düzeni dokunmadan getattr-default ile de olur).
2. Bağlama: `_kutuphane_pencere` kurulumunda (15092 yakınında)
   `self._kutuphane_tazele = _doldur`.
3. Ayırma: pencere-destroy yolunda (14949 `eski` düzeni + close handler)
   `self._kutuphane_tazele = None` → ölü-referans/kapanmış-widget-çağrısı yok.
4. Tetikleme: `_pdf_ready` ve `_document_ready` başarı-kolunda
   (aktif-path-set-sonrası):
   `tazele = getattr(self, "_kutuphane_tazele", None)`
   `if callable(tazele): tazele()`
   — try/except-GEREKMİYOR: _doldur kendi hata-yolunu zaten yönetiyor;
   try/except eklenirse aday-66-gerekçe-yorumu-ŞART (sessiz-except-yasak).
5. Red-detayı (Seçenek-B `win.after`-polling): periyodik-poll gereksiz-CPU +
   kapanmış-widget-yarışı → RED.

## 3. Ölçüm-şartı (yama-ÖNCE — 120b-kuralı)
- Ölçüm-1: Xvfb-grup-koşumunda `_doldur` çağrı-süresi (time.perf_counter,
  tipik-kütüphane-20-belge-senaryosu) — hedef: tek-tazeleme < 150 ms
  (UI-donma-eşiği; 120b-bench-bandı-disiplini).
- Ölçüm-2: yük-akışı-tekrar-sayıları — `_pdf_ready` bir-yüklemede-kaç-kez
  koşuyor (çift-tazeleme-maliyeti); gerekiyorsa `after_idle`-tek-gebze.
- Ölçümsüz-yama-YOK: yama-turn'ünde bu iki-ölçüm koşum-kanıtına-eşlik-eder.

## 4. Kabul-kriterleri (yama-sonrası)
- K1: Xvfb-grup-testi: pencere-açık → PDF-yükle → _doldur-tetik-kanıtı
  (log-satırı-kanıtı-kuralı; `pdfchat_app_v44.py:<satır>`-etiketli).
- K2: pencere-kapalı → yükleme → çağrı-YOK (None-yolu; ölü-ref-yok).
- K3: aday-66-guard-yeşil (ek-sessiz-except-yok) + ruff-yeşil.
- K4: ×3-TAM-headless-koşum-aritmetiği (mevcut-2829P+899S-tabanı-korur;
  +yeni-pin'ler-varsa-artı-yla-birlikte-raporlanır).

## 5. Pin-planı
- Yeni-dosya DEĞİL; `test_aday105-hardening`-tarzı pin: pencere-mock ile
  tazele-None/callable-iki-yol (satır-yürüyüşü-assert; blok()-pin-dersi:
  `(?m)^[ \t]*`).

## 6. Durum
Tasarım-sunuldu → **yama-onay-bekliyor** (kullanıcı). Onay-gelirse sıra:
ölçüm-1/2 → yama → pin → ×3+xvfb → MANIFEST → zip-zinciri.

## 7. Uygulama-ve-ölçüm-kayıtı (yama-onaylı; 2026-11-27)
- **Yama (kullanıcı-"devam et"=onay):** _kutuphane_paneli'ne `_tazele_koruyucu`
  bağlama (winfo_exists-liveness; tasarım-adım-3'ün destroy-ayırma yerine
  geçen daha-güvenli eşdeğeri — mevcut ölü-pencere-idiomu 14951-157 ile aynı);
  `_pdf_ready`/`_document_ready` kapanışına getattr-default tetik (init-edit
  yok). Seçenek-B polling RED korundu.
- **Ölçüm-1 (yama-ÖNCE, gerçek-App+Xvfb, 20-belge):** _doldur = [204.4, 225.3,
  218.1, 208.4, 209.2] ms → ORT 213.1 / MAX 225.3. Tasarım-tahmini 150ms
  hedefi REVİZE: senkron-tek-atış kabul (panel-açık-yükleme kullanıcı-beklemeli;
  tek-seferlik). Pin-tripwire: 500ms (test-bağlamı ≈400ms: kalıcı-scan+cold-font).
- **Ölçüm-2:** yük-başına TEK deferred çağrı (iscten_after @16451/16576) →
  debounce-gereksiz kararı ölçümle.
- **Pin'ler:** 4 headless stub (callable-tetik ×2 / yok-noop / callable-guard)
  + 3 GUI gerçek-App (panel-açık-canlı-satır, ölü-pencere-güvenli, süre-bandı).
- **Koşum-zinciri:** ×3-TAM 2833P+902S rc=0 (220.65/221.41/215.96 s; aritmetik
  = 2829+4-stub, 899+3-GUI-skip) · Xvfb 22-grup **hata=0** (873 s) · CI-YEREL
  script-içi **4/4 İLK-KEZ YEŞİL** (PDFCHAT_CI_BASETEMP + mkdir-fix).
- **Dersler:** (1) öldürülen-koşum tempfile-sızıntısı /tmp'yi %100 doldurdu →
  global-OOM (pdfchat-tests-* ×241MB; koşum-öncesi /tmp-sağlık-kontrolü şart).
  (2) object.__new__(ctk-türü) RecursionError → düz-stub kuralı (lifecycle-
  Window-deseni). (3) GUI-pin'de gerçek-_start_document_indexes worker'ı
  sonraki GUI-testlerine el-sıkışması-race'i bulaştırır → hedef-dışı-workerlar
  stub'lanır. (4) MANIFEST-staleness koşumda aday103-F üretir → ritüel-sırası
  (MANIFEST-koşumdan-ÖNCE) 2.-teyit.
