# Dış-Rapor-9 Doğrulaması — istisna-işleme AST-taraması (2026-11-12)

Rapor: kullanıcı-tarafından-aktarılan-53-dosya-AST-analizi (997-except /
349-geniş / 105-sessiz iddiası). Yöntem: her-iddia-satır-adresiyle-kanıt +
kendi-AST-tarayıcımızla-reproduksiyon + ExceptionManager-CANLI-test.
**GENEL-HÜKÜM: GERÇEK-analiz** — analist-bizim-güncel-ağacı-okumuş (öneri-
snipet'indeki `save_document_map(data_dir, fingerprint, docmap)` çağrısı
harfiyen-bizim-kod; S1-satır-adresleri-birebir).

## Sayısal-özet teyidi (bizim-tarayıcı, kendi-tanımlarımızla)

| Metrik | Rapor | Bizim-ölçüm | Hüküm |
|---|---|---|---|
| Toplam except | 997 | **1000** | ✓ (%0.3; tanım-farkı) |
| except Exception | 349 | **348** | ✓ |
| Tam-sessiz pass | 105 | **105 BİREBİR** | ✓✓ (dr8'deki-105-de-buydu) |
| Log'suz return/continue | 253 | 202 | tanım-farkı (bizim-tek-statement) |
| Debug-only | 48 | 67 | tanım-farkı |
| Logsuz warning/error | 179 | 198 | tanım-farkı |
| raise-from-eksik | 16 | 18 | ✓ |
| Çıplak except | 0 | **0** | ✓ |
| Kullanılmayan as-e | 0 | 0 | ✓ |
| **TUTARSIZ:** "24.693-satır" | — | **55.738** (53-dosya ✓, zeyrek-hariç ✓) | satır-toplamı-yanlış/eksik-tanımlı |

## S1 — satır-adresli-iddialar (10/10-adres-DOĞRU; 1-tehdit-büyütülmüş)

| # | Yer | Hüküm |
|---|---|---|
| 1 | yedek:205 son_yedek_yaz | **GERÇEK** — `except OSError: pass` ✓ |
| 2 | yedek:112 yedek_bilgi | **GERÇEK** (mekanizma-küçük-fark: BadZipFile→dış-pass; manifest-None-sadece-manifest-JSON-bozuksa) — teşhis-yanılgısı-GERÇEK |
| 3 | document_map:120 | **GERÇEK-EXACT** — öneri-snipet-harfiyen |
| 4 | okuma:54 _oku_json | **GERÇEK** — bozuk-JSON≡dosya-yok (ikisi-de None) |
| 5 | okuma:93 tum_konumlar | **GERÇEK** |
| 6 | ocr_index:155/179 chmod | Satırlar-**GERÇEK**; **tehdit-BÜYÜTÜLMÜŞ**: mkdir(mode=0o700)/os.open(0o600) zaten-kuruluşta-uygular, umask-sadece-biti-kaldırır-eklemez → residual yalnız-önceden-lax-var-dosya (latent-minör; "güvenlik-açığı"-değil) |
| 7 | v44:827 nltk | **GERÇEK** — quiet+yalnız-ImportError-yakalanır |
| 8 | v44:14798 boyut-toplamı | **GERÇEK-EXACT** |
| 9 | v44:18496 release_resolver_model | **GERÇEK-EXACT** |
| 10 | yedek:84 ham-ayar-arşive | **GERÇEK-latent-gizlilik** — temizlik-yalnız `_AYAR_ADI`'nda; okuma-başarısızsa (OSError/UnicodeDecode) HAM (Docker'da-plaintext-key!) arşive-girer; normal-durumda-key-stripped ✓ |

## S2 — GERÇEK. Örnek-adres-EXACT (v44:4293 log.debug-except). Sayı-tanım-farklı.

## S3 — KARIŞIK:
- **ExceptionManager-tip-miss: CANLI-DOĞRULANDI ✓✓** —
  `FALLBACK_STRATEGIES.get(exc_type)`-exact-type; canlı-test:
  `VerifiedPlanPreflightError` → **[ERROR]** (ValueError-stratejisi-MİSSED),
  düz-ValueError → [WARNING]. Kod-konum-✓ (5011, 6353-tanım).
  Pratik-etki-sınırlı-not: 8138'de-dedicated-handler-var; diğer-raise-
  siteleri-→-geniş-catch'e-düşer (etki: log-seviyesi/fallback-mesajı).
- **Satır-örnekleri-yarısı-YANLIŞ-adres:** 4500/4812/10453/merged-9923
  bizim-ağaçta-DAR-except (broad-değil); 10186 ✓ + 3298 ✓.

## S4 — ÇOĞU-GERÇEK:
- `_oku()` blocking-readline-timeout'suz ✓ GERÇEK (124; select-yok)
- `_embed_tek` reshape-doğrulanmamış ✓ GERÇEK (252; adet/boyut-isinstance-yok
  → KeyError/ValueError SurecMusteriHatasi-değil → restart-mantığı-kaçar)
- kimlik-AttributeError-iddiası **KISMEN-BAYAT**: kimlik-HARDENED (188-192:
  isinstance-str-64 + boyut-type/1..65536 → SurecMusteriHatasi); residual
  yalnız-unpack-TYPE-düzeyi (int-kimlik → TypeError).

## S5 — GERÇEK: assert:1665-EXACT ✓; main-dış-try-yok ✓ (guards-24569
excepthook-24599'DAN-ÖNCE → guard-crash→sadece-stderr); log-file-warning ✓
(1872); BaseException:189-dokunma-tavsiyesi-dozunda.

## ruff-iddiası ✓ EXACT: select'te-B904 + merged-per-file-ignore'da-B904.

## aday-66 ÖNERİ-SETİ (onay-bekler — bulgu-onaysız-yamalanmaz)
1. **S1-10-nokta-log** (yedek-84'e-ek-olarak: okuma-başarısızsa-ayar-dosyasını
   arşive-HİÇ-almama — key-leak-latent'ini-kökten-kapat; en-değerli-madde)
2. **ExceptionManager-isinstance-döngüsü** (canlı-kanıtli; küçük)
3. **assert→raise** (local_actions:1665; `-O`-güvenliği)
4. **embed_islem: _oku-timeout (select) + reshape-adet/boyut-validate +**
   **KeyError/ValueError→SurecMusteriHatasi-sarma** (donma-restart-tutarlılığı)
5. **S2-exci-info:** 109-except-Exception-log.warning'üne-exc_info (mekanik;
   TRY400-kapısı-ruff'a-eklenir)
6. S110/AST-guard (sessiz-except-gerekçe-yorumu) — kapı-kararı-kullanıcıda
ERTELENEN-karar: S3'ün-yanlış-adresli-örnekleri-yama-kapsamına-ALINMAZ.

## aday-66 UYGULANDI (2026-11-12, "devam et"=onay) — dr9-onaylı-set 1-5 + guard(6-düşük-sürtünme)

**1) S1-log'ları (10-nokta) + key-leak-kök-kapanışı:** yedek:84 → okunamayan
ayar-dosyası ARŞİVE ALINMAZ (HAM-giriş=sızıntı-potansiyeli; yedek-eksik-ama-
sızdırmaz; manifest dosya_sayisi+yedek_olustur dönüşü gerçek-yazılan-sayacı);
son_yedek_yaz/yedek_bilgi (BadZipFile ayrımı + sonuc['hata'] alanı —
"manifest eksik"≠"arşiv bozuk"); document_map-save; okuma _oku_json
(FileNotFoundError-sessiz-normal vs bozuk-JSON-warning) + tum_konumlar;
ocr_index chmod ×2; v44 nltk.download-false + boyut-sayımı + release_resolver.
**2) ExceptionManager-MRO:** tam-tip .get() → __mro__-walk (EN-ÖZEL-strateji);
canlı-kanıt-fix: VerifiedPlanPreflightError→WARNING+ValueError-fallback;
FileNotFoundError→OSError-stratejisi ('error'). Test-pini aday66'da.
**3) assert→raise:** build_page_context budget → ValueError (python -O-güvenli).
**4) embed_islem:** _oku select-timeout (_OKUMA_TIMEOUT=900s, PDFCHAT_EMBED_OKUMA_TIMEOUT
levier; sahte-akış-fallback TypeError dahil) + kimlik-unpack-wrap + b64/adet/boyut
validation (adet*boyut*4==len-ham) → TÜMÜ SurecMusteriHatasi (restart-mantığı-tutarlı).
**5) exc_info-kapısı:** 107-sitede exc_info=True (AST-otomatik: except-Exception
warning/error + her-handler error; nested-def-hariç; byte→char-col-düzeltmesi-
sonrası; satır-içi-kod-sessiz-commentlenmedi-kanıtı: marker-sonrası-kalıntı-0)
+ ruff TRY400 select'e-eklendi → ruff-yeşil (residual-0).
**6) AST-guard:** tests/test_except_hijyeni_aday66.py gerekçesiz-bare-pass
envanter-aşım-guard'ı + allowance-json (mevcut-79-site; 96-bare-pass'ın-17'si
gerekçeli). S110-select'e-ALINMADI (105-noqa-churn'u-ayrı-tur-ister; guard-
amaç-gerçekleşti).
**Testler:** test_except_hijyeni_aday66 **8P**; eski-HAM-kopya-pini-yeni-
sözleşmeye-güncellendi (test_y2_okunamayan_ayar_yedege_alinmaz — testler-
davranış-pini-değil-sözleşme-yazar dersi); yedek_guvence-'hata'-alanı-pin.
**Gates:** ruff yeşil (TRY400-dahil); collect 3404/0-error; dokunulan-modül-
batch'leri: 310P+154S ve 259P+2S (xvfb) ve aday60-yalnız 10P; **scripts/
ci_yerel.sh İLK-GERÇEK-KOŞUM: CI-YEREL YEŞİL** (collect 3404, duman 94P).
**Dersler:** ast-col-offset=UTF-8-BYTE (Türkçe-satırda-kayma → byte→char-
dönüşümü); insert-edits'te-')'-koruma + blanket-repair'da-sonrası-kalıntı-
kanıtı; python -O için assert=doğrulama-değil.

## aday-68 (2026-11-13): dr9-kalan-öneriler — (7)-UYGULANDI, (6)-RET (kanıt), pin-düzeltmesi

**(7) raise-from → UYGULANDI:** 18-sitenin-13'ü `from e` (log.error+ValueError-
sarmaları + DOCX-iki-raise + 7119/7124), 9-import-guard `from None` (mesaj-
self-contained; zincir-sessiz-bilinçli). AST-recheck: **from-eksik 18→0**;
kalıcı-kapı: test_raise_from_tam (aday66-dosyasında; merged dahil-TÜM-src).
Edit-dersi-yine: `", from e"`-araya-sokma-4-sitede-syntax-kırdı → blanket-
repair-kanıtıyla-düzeldi (insert-edits'te-")"-koruma-sürekli-geçerli).

**(6) debug-only-broad-catch → RET (blanket-formu-YANLIŞ):** 44-site-ölçüldü;
12-site-öz-jürisi: TÜMÜ-bilinçli-sessiz-yol — import/özellik-guard (654),
cache-pragma (1960), keyring-GİZLİLİK-comment (3344: "loglanmaz"), iptal-yol-
re-raise (5691/6329), fallback-bildirimi (translate:311, models:333), UI-
tema-retry (23151), unload-zamanlayıcı (18463). Promote = designed-fallback
log-spam + gizlilik-comment'ine-aykırılık. dr9'un-"48→warning"-önerisi
ocr-chmod-dersiyle-aynı-kalip: sayı-doğru, bağlam-yanlış. RET.

**66a-pytest-pin-DÜZELTMESİ:** Dockerfile:20'de pin VARmış (`pytest>=8,<9`
— user-side-8.x-kilitli; sandbox-9.2). "Pin-yok"-yorumu-YANLIŞ'tı; kök-
teşhis (propagate=False) aynen-geçerli. Range-işi-yapıyor → dokunma (churn-yok).

Gates: ruff yeşil; collect 3408; merged-batch 91P; aday66-dosyası 10P.
