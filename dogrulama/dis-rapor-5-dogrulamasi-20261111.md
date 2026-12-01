# Dış-rapor-5 doğrulaması — "Güvenlik Yamaları" raporu (2026-11-11)

**Yöntem (aday-34/35/46/47 kuralı):** Her iddia için canlı-repro + kod-kanıtı;
yama UYGULANMADI (onay bekler). Dış-rapor-5'in diff'leri (uploads/*-yama.py)
ve run_tests.py (kendi /home/claude/work/out kopyalarına karşı 40 test) KAĞIT
ÜSTÜNDÜR — bizim ağaca hiçbir değişiklik gelmedi. Sürümler eşleşmediği için
diff'ler körlenmeden uygulanamaz (öneri-mantığı alınır, metin alınmaz).

**Özet:** 21 bulgudan **18 GERÇEK** (6'sı canlı-repro'la, 12'si kod-kanıtıyla),
**1 YAPISAL** (tetik gösterilemedi), **1 SAHTE** (bizim kodda karşılığı yok),
1 zararsız-ölü-kod. Dış-rapor-5 büyük ölçüde DÜRÜST: "yamalanmadı/kısmen/kalan"
dediği yerler de doğru. Yama-kapsamında 3 kırıcı/tartışmalı öneri var (aşağıda).

## Karar tablosu — Ana uygulama (A1–A15)

| ID | İdda | KARAR | Kanıt (kod + repro) |
|---|---|---|---|
| A1 | İndeks-önbelleği kısıtsız `pickle.load` | **GERÇEK (canlı)** | v44:1675; **R3:** ilgisiz sınıf (OrderedDict) cache-dosyasına ekildi → `pickle.load` KABUL etti (allowlist yok) → ekili-dosya = kod-çalıştırma. Şiddet: orta (yerel/ekili-cache; data-dir senkronu senaryosu). Yama `_KisitliUnpickler` mantıklı; **bayat-pin taraması şart**: test_bellek_aday41–43 deserialize/fp16 pinleri allowlist'te karşılanmalı |
| A2 | Oturum dosyaları 0644 | **GERÇEK (kısmen-canlı)** | **R7 (umask-kanıtı):** `open()`-tabanlı yazım → 0644; mkstemp → 0600. ANCAK raporun "7 nokta" genelleştirmesi fazla: settings (v44:3325) ve ana sıkıştırılmış-oturum (v44:10769) **zaten mkstemp(0600+rastgele)** — A2/A8 yalnız sabit-`.tmp` siteleri için geçerli (bkz. A8). config.toml da 0644 (v44:2147) — A5 ile birleşince düz-metin-anahtar okunabilir |
| A3 | Yol-kontrolü çözülmemiş metinde; mutlak yollar serbest | **GERÇEK (canlı)** | **R1:** `_to_absolute_path("../../etc/x.pdf")` → Kontrol GEÇTİ, `.../data/user/../../etc/x.pdf` döndü (startswith-string-check `..`'yi görmez); `/etc/passwd` aynen döndü (v44:496–517). Şiddet: düşük-orta (oturum-geri-yükleme yolundan sahte-oturumla DATA_DIR-dışı okuma). **Dikkat:** Docker `/documents` mutlak-yol akışı MEŞRU — mutlak-yasağı yalnız `.pdf` + STRICT default-KAPALI olmalı (dış-yama buna uygun) |
| A4 | Oturum-decompress sınırsız | **GERÇEK (canlı)** | **R2:** 199 KB gz → decompress-tepe **400 MB** (v44:10845–10875; `gz_f.read()` sınırsız). Oturum-dosyası dışarıdan alınabiliyor (tarayıcı-Yükle) → OOM-DoS gerçek. 200 MB tavan yaması uyumlu (aday-9 corrupt-path pinleri etkilenmez) |
| A5 | Keyring yoksa düz-metin settings | **GERÇEK (bilinen)** | v44:3270 docstring + 15456/15462 `key_source="settings"` fallback. **Bekleyen madde #10** — kullanıcı kararı; rapor "UI uyarısı gerekli" diyerek yamamadı (dürüst) |
| A6 | Dizin-izinleri 0700 değil | **GERÇEK** | v44'te `chmod`/`0o700` = 0 hit. Açılışta data-dizinlerine 0700 + sahiplik-farklıysa sessiz-atlama makul |
| A7 | Ollama uzak-host `http://` | **GERÇEK** | v44:5610–5626: şemasız hosta `'http://' + raw`. **Pin:** test_offline_fallback:81–82 `localhost:11434`→`http` BEKLER — dış-yama loopback/özel-ağı koruduğu için uyumlu; yalnız genel-host https'e yükselir. Davranış-değişikliği → onay ister |
| A8 | Sabit `.tmp` adları | **GERÇEK** | 6 site `path + ".tmp"` (v44:10827, 11021, 11115, 20740, 20758, 22033): öngörülebilir ad + `open("wb")` → yerel-saldırgan symlink-çakışması/clobber; aynı siteler 0644 (A2) |
| A9 | URL-indirme özel-IP + yönlendirme | **GERÇEK-davranış (canlı); yama-kapsamı TARTIŞMALI** | **R4:** loopback GET 200; 302 TAKİP edildi (v44:24380 `requests.get(url, stream=True)` — bayrak-yok). API-çağrılarının TAMAMI zaten `allow_redirects=False` (4100, 4143, 4505, 4685, 5746, 6447). **AMA:** yönlendirme-reddi meşru indirmeleri kırar (arXiv/CDN yönlendirir); tehdit-modeli zayıf (URL'yi kullanıcı verir). Öneri: yönlendirme TAKİP + her-sekmede özel-IP denetimi (kırmayan-sertleştirme); tam-reddi kullanıcı-kararı |
| A10 | CWD-göreli PDF yolu (`with_suffix('.pdf')`, 2 yer) | **SAHTE / BULUNAMADI** | v44 + merged'de `with_suffix`/`getcwd` = 0 hit; `_url_indirme_hedefi` (aday-38) zaten `.pdf`-garantili + `_to_absolute_path` DATA_DIR-bağlar. Dış-diff'in bağlam-satırları bizim ağaçta yok. **Reddedildi — kayda geçti** |
| A11 | `file://` kodlanmıyor | **GERÇEK** | v44:23496 `f"file://{html_path}"` — boşluk/`#`'li yolda bozuk-URL. `as_uri()` düşük-riskli |
| A12 | Worker pre-try istisnası send-kilidi sızdırır | **YAPISAL-GERÇEK (tetik-gösterilemedi)** | Yapı doğru betimlenmiş: pre-try bölgesi VAR (v44:19563–19580), release dış-try'nin finally'inde (19830). Ancak pre-try çağrıları saf-dizge/regex (`parse_page_reference` = pdfchat_local_actions:1535, her-hata→PageReference(error)) — raise-eden girdi üretilemedi. Savunma-sarması zararsız; öncelik düşük |
| A13 | Görüntüleyici render/close yarışı | **GERÇEK (yapısal)** | merged:8379–8380 `page = self._doc[page_num]` **doc-kilidi-DIŞI** (yalnız cache `_cache_lock`'ta); `_on_close` (8480–8490) `_render_thread`'i beklemeden `self._doc.close()`. Yaygın-durum worker'da RuntimeError-yakalanır (yumuşak); kalan pencere C-düzeyi çökme. Doc-lock + join önerisi ses |
| A14 | PDFProcessor istisna-yolunda doc-sızıntısı | **GERÇEK (canlı)** | **R6b:** `len(doc)` (iç-try DIŞI) RuntimeError → `doc.close()` HİÇ çağrılmadı (merged:605–632; close yalnız başarı-yolunda) |
| A15 | Ölü `RuntimeProtectionLinux` | **GERÇEK (zararsız)** | merged:7703 tanım, kullanım-yok (yalnız `__all__`:10674). Rapor da silmedi — uyumlu |

## Karar tablosu — Yedek modülü (Y1–Y5, pdfchat_yedek.py)

| ID | İdda | KARAR | Kanıt |
|---|---|---|---|
| Y1 | Geri-yükleme settings/index_cache/pkl üzerine yazar | **GERÇEK (canlı)** | **R5b:** kullanıcının GÜNCEL anahtarı → yedekteki ESKİ anahtarla değişti. **Pin-çelişkisi:** test_yedek.py:23 `..._uzerine_yazma` üzerine-yazmayı BEKLER → yama pin-güncellemesi ister (bayat-pin kuralı). **DAVRANIŞ-KARARI:** taşınabilirlik (kullanıcı kuralı: data taşınabilir) vs güvenlik — ayar/anahtar yedekten GELMESİN derseniz göç-akışı değişir |
| Y2 | Yedekte düz-metin anahtarlar | **GERÇEK (canlı)** | **R5:** `GIZLI-ANAHTAR-123` zip içeriğinde. **DAVRANIŞ-KARARI:** anahtarları yedekten çıkarmak göç-kolaylığını azaltır (Y1 ile aynı karar) |
| Y3 | Symlink hedefi arşive kopyalanır | **GERÇEK (canlı)** | **R5:** data-İÇİ symlink → data-DIŞI dosyanın içeriği arşive girdi (veri-sızıntısı; `is_file()` takip-eder). Atlama-yaması net |
| Y4 | Kısmi geri-yükleme | **GERÇEK (kod)** | yerleştirme doğrudan-hedefe (127–133); OSError → "yarıda kesildi (n dosya)". Staging-önerisi kısmen-çözüm (rapor dürüst) |
| Y5 | Manifest yalnız varlık-kontrolü | **GERÇEK (canlı)** | **R5:** `uygulama="başka-uygulama"`, `dosya_sayısı=9999` → restore KABUL (2 dosya yazıldı). İçerik-doğrulaması eklenebilir (aday-20 üst-sınırları zaten var) |

## "Kalanlar" bölümünün denetimi (raporun kendisi-hakkında)

- diskcache pickle (merged:1649) — **doğru**, gerçek-kalan; `_KisitliUnpickler` uyarlanmalı ya da JSON-fallback.
- A5-UI, A9-DNS-rebinding, A12-kapsam, Y4-tam-atomiklik — **dürüst-limit tanımı**.

## Kullanıcı-kararı gerektirenler (yamadan ÖNCE)

1. **Y1+Y2 (tek karar):** Yedek/geri-yükleme settings.toml + anahtarları **hariç mi** tutsun? (a) Hariç = güvenli, ama göçte anahtar-yeniden-giriş; (b) Dahil-kalsın = taşınabilirlik, plaintext-risk kalır; (c) Orta-yol: yedeğe ŞİFRELİ-anahtar-dosyası (parola-sorusu) — iş-büyür.
2. **A9:** (a) yönlendirme-reddi (dış-rapor önerisi; arXiv/CDN kırılır), (b) yönlendirme-takip + sekme-başı özel-IP-denetimi (önerim), (c) dokunma.
3. **A7:** genel-host http→https (LAN/localhost korunur) — onay.
4. **A3:** STRICT_PATHS default-KAPALI kalsın mı (öneri: kalsın; Docker /documents akışı bozulmasın).
5. **A5:** keyring-düşme uyarısı UI-değişikliği — #10 ile birlikte karar.

## Önerilen yama-seti (onay-bekliyor — aday-53 olacak)

- **Güvenli-set (davranış-kırmaz):** A1 (KisitliUnpickler + pin-taraması), A2/A8 (tüm yazımlar mkstemp-desenine), A4 (200 MB tavan), A6 (0700 + sahiplik-atla), A11 (`as_uri()`), A13 (doc-lock + join), A14 (`finally: doc.close()`), Y3 (symlink-atla), Y5 (manifest-uygulama/sürüm/sayı doğrula).
- **Kararlı-set (yukarıdaki 1–5'ten onay gelenler):** A3, A7, A9, A12, Y1, Y2, Y4, A5.
- **Reddedilen:** A10 (SAHTE).

Paket/Drive değişmedi: canlı aday-51 `1ftc7L5Oy--dOFwMzVW46phwsnXC3QTfj` (sha `e454f0f7…704af27`).

## aday-53: GÜVENLİ-SET uygulandı (2026-11-11, "devam et" onayı)

G1 _KisitliUnpickler (izn-envanteri: builtins-kapsayıcı/collections/numpy*/bm25s*;
ekili-eval→UnpicklingError→cache-miss; pickle.load(f)→1 site), G2 7×mkstemp
(ConfigManager/oturum-fallback/save_pdf_session/_write_session_file×2/
oturum-güncelle/sil; +top-level import tempfile: import-zamanı save() NameError
düzeltildi), G3 _OTURUM_DECOMPRESS_UST_BAYT=200MB (LZ4FrameFile+capped-gzip;
ValueError→aday-9 corrupt-akışı), G4 ensure_data_structure 0700 (uid-eşleşme
şartı), G5 as_uri, G6 _doc_lock+join(5s) (getattr-korunaklı), G7 finally-close,
G8 symlink-atla, G9 manifest-doğrulama (uygulama/sürüm/geçerli-üye-sayısı —
kaçış-üyeleri sayılmaz). Smoke: bomba→corrupt, eval→miss, 0600, sızıntı-yok,
yabancı-manifest-ret, len(doc)-istisnası→close. Testler: aday-53 19P;
regresyon: yedek+inceleme+bm25-identity 29P+2S, history+41+48 43P,
tkinterweb+43+50 15P (xvfb), 42+44 15P+1S; ruff yeşil. Pin-güncellemesi:
test_yedek:72 '{}'→geçerli-manifest (kasıtlı sertleştirme). Kararlı-set
(A3,A7,A9,A12,Y1,Y2,Y4,A5) ONAYSIZ beklemede.

## aday-54: KARARLI-SET (önerisi-netler) uygulandı (2026-11-11, "devam et")

Kapsam: A3 (resolve+is_relative_to; mutlak yalnız .pdf; STRICT default-KAPALI),
A7 (uzak http→https; loopback/özel/.local korunur), A9 (yönlendirme-takip +
sekme-başı denetim, cap-5; tam-reddi SEÇİLMEDİ), A12 (iki worker pre-try
sarması: kilit-serbest + zarif-UI), Y4 (.geri.tmp + os.replace dosya-başı
atomik; CRC/BadZipFile → "yarıda kesildi" + kalıntı-yok). Harici: Y1+Y2 ve A5
özel-kullanıcı-kararı beklemede. Smoke S1-S5: localhost-http pin-uyumu,
traversal-raise, /documents-x.pdf serbest, .txt-mutlak-ret, iki-worker kilit-
release. Testler: aday-54 22P; regresyon: offline_fallback+url_indirme+yedek
19P+2S, oturum_anahtari+history+aday53 45P, inceleme+48+core 35P; ruff yeşil.

## aday-55: Y1+Y2+(a) ve A5 — dis-rapor-5 KAPANIŞ (2026-11-11, "devam et" devri)

Y2: yedek_olustur settings.toml'u _anahtar_satiri_mi filtresiyle yazar
(*_key satırları düşer; key_source/diğer ayarlar kalır; UTF-8-okunamayan dosya
ham kopya). Y1: yedekten_geri_yukle skip-listesi (user/settings.toml,
/index_cache/, *.pkl) — güncel-ayarlar ezilmez. Konvansiyon-notu: yedek/geri-
yükleme data_dir = kullanıcı-klasörünün KENDİSİ (arc 'user/settings.toml');
G9 arşiv-sayımı skip'siz → tutarlı; _YEDEK_SURUMU 1 → eski yedekler kabul
(skip onları da korur). A5: _save_api_key düz-metin-düşmesinde log.warning +
final status 'warn' (ok-status ezilmedi; dialog yok, #10 hâlâ kullanıcıda).
Testler: aday-55 7P; yedek+53+54 44P+2S; api_key+inceleme 19P+18S; ruff yeşil.
KARAN-DURUMU: 18 GERÇEK bulgu → 17 yamalandı (G1-G9, A3, A7, A9, A12, Y1-Y4,
A5-uyarı), A15 ölü-kod bilinçli-bırakıldı, A10 SAHTE-ret, A12 savunma-
sarması (tetik-yok), Y4 dosya-başı-atomik. KALANLAR (bilinçli): diskcache-
pickle (ayrı iş), DNS-rebinding penceresi, Y4 tümüyle-atomik-değil.

## DÜZELTME (2026-11-12): A10 SAHTE-değil, GERÇEK — kanıt-arama hatam

Analistin itirazı DOĞRU çıktı. Benim aday-52 aramam `with_suffix`/`getcwd`
desenleriydi; asıl desen `Path(file_path).stem + '.pdf'` (dizin-sız göreli
ad). Bizim ağaçta: v44:16276 (_convert_file_to_pdf_background) ve v44:16811
(_set_active_pdf) → Path(pdf_path).exists() CWD-göreli arar; CWD'de aynı-adlı
PDF varsa YANLIŞ belge yüklenir; convert_to_pdf(file_path, pdf_path) CWD'ye
yazar. Ek-bulgu: _process_single_pdf → _to_absolute_path göreli adı DATA_DIR'e
bağlar (aday-54-A3) → dönüşüm-CWD'de kalır, yükleme DATA_DIR'de arar (iki-
katmanlı yanlışlık). merged:969 (EPUB) output_dir-default'lu (dizinli) —
güvenli; analist de 2-site demişti. Analistin satır-numaraları (16148/16683)
bizden ~128 geride = eski-sürüm-tutarlı-kayma (aday-50–55 ekleri). Yamalı
sürümünde with_suffix ile çözmüş — bizim ağaçta ÇÖZÜM YOK → aday-56 adayı
(2-site with_suffix + test) ONAY BEKLİYOR.
Diğer-yanıtlar: run_tests.py-yorumunda anlaşmazlık yok (OUT = analistin
yamalı kopyası — zaten böyle kayıtlıydı). Y1/Y2=(a) ve A5-uyarısı aday-55'te
UYGULANDI (bizde settings ayrıca tamamen skip — analistin (a)'sından bir-tık-
sert, bedel-belgeli). A9=her-adım-denetimi aday-54'te UYGULANDI (cap-5;
analistin cap-3 önerisi not-edildi, cap-5 kaldı). A1-diskcache: ertele-uyumlu
(pin-taraması olmadan dokunma = mevcut-kural).

## aday-56: A10 uygulandı (2026-11-12, "devam et")

v44:16276 + v44:16811 `.stem + '.pdf'` → `str(Path(...).with_suffix('.pdf'))`
(dizinli). merged:969 dokunulmadı (output_dir-default güvenli — pin-testte
korunur). Smoke: eski-ifade CWD-pdf'ini (YANLIŞ belge) seçiyordu; yeni-ifade
kaynak-dizindeki PDF'i buluyor. A3-uyumu: mutlak-.pdf serbest (aday-54).
Testler: aday-56 4P; regresyon 53+54+55 48P; core+yedek 13P+2S; ruff yeşil.

## aday-57: zincir-6 (6. koşum) 14F teşhis + fix (2026-11-12)

Guard ikinci-kez OK. 14F = 3 kök (üretim-kodu temiz): (1) aday-54 A12
streaming-testi iscten_after finally-sızıntısı (10F; benim test-izolasyon
hatam — batch-koşumlar sakladı; fix: tam-monkeypatch), (2) G9 vs eski
yedek-yardımcısı manifest (2F; fix: geçerli-manifest), (3) G1 hook-değişimi
vs pickle.load pin-hedefi (2F; fix: _KisitliUnpickler.load hedefi).
Kanıt: 4 aynı-process batch (45P/87P+2S/100P+2S/30P); ruff yeşil.

## #10 KEYRING TAM-ÇÖZÜM — aday-63 (2026-11-12, kullanıcı: "#10 keyring devam et")

Durum-tespiti: keyring requirements'ta HİÇ YOKTU → kullanıcı-makinesinde
kurulu-değil → her anahtar settings'e DÜZ-METİN düşüyordu (A5-uyarısı-sadece-
görünür-kılıyordu). Uygulanan-çözüm: (1) requirements.txt: keyring>=24,<27
(Docker-imaj-imza-değişir → otomatik-yeniden-derleme); (2) modül-düzeyi
_duz_metin_anahtarlari_tasi(): settings'teki dolu *_key değerlerini keyring'e
yazıp settings'ten SİLER (Y1/Y2 'anahtar-hariç' ilkesi; keyring-kullanılamazsa
yerinde-kalır — A5-düşme-yolu-değişmeden-korundu, dialog-YOK-kararı-uyumlu;
idempotent; log/return yalnız sağlayıcı-adları — anahtar-değeri-ASLA);
(3) App-init çapası (load_settings-arkası, try/except-sarmalı): ilk-açılışta-
migrasyon + save_settings + log.info. Load-tarafı (_load_api_key_secure
öncelikler) DOKUNULMADI.

Testler: test_keyring_aday63 5P (taşıma+temizlik, yazamazsa-dokunulmaz,
boş+idempotent, çoklu-sağlayıcı, 3-kaynak-pini [fonksiyon, init-çapası,
requirements]); aynı-process 36P+18S (402 + replacement + aday55-A5 +
inceleme); collect 3386/0-error; ruff yeşil. Ders: test-pini tırnak-kaçışı
syntaks-hatası → collect-error yakaladı (gate-çalıştı).
Kullanıcı-yapacak: 7. koşumda venv yeniden kurulunca keyring otomatik gelir;
ilk açılışta mevcut düz-metin anahtar(lar) keyring'e taşınıp settings temizlenir
(log: "Düz-metin anahtarlar keyring'e taşındı: …"). Docker'da SecretService
backend'i yoksa davranış bugünkü gibi düz-metin + A5-uyarısı (bilinçli-fark).

## aday-63 takip (2026-11-12): "Keyring kullanılamıyor" log'unun KESİN-teşhisi

Kullanıcı 7.-koşum --run log'undaki 3×A5-uyarısını sordu. Kanıt-zinciri:
(1) requirements-optional.txt:2 `-r requirements.txt` → keyring Docker'a
KURULU geldi (aday-63-çalıştı); (2) sandbox'ta-aynı-koşul-canlı (D-Bus-session
yok): keyring 25.7.0, aktif-backend `keyring.backends.fail.Keyring`,
set_password → **NoKeyringError: No recommended backend was available**,
DBUS_SESSION_BUS_ADDRESS=<yok>. → Log-doğru: KÜTÜPHANE-var, ANAHTARLIK-
HİZMETİ-yok (Docker-konteynerde gnome-keyring/KWallet-daemon + D-Bus-oturumu
çalışmaz — headless). _save_api_key_secure NoKeyringError'ı-yakalar → False →
düz-metin + A5-uyarısı (aday-55-tasarımı); migrasyon-atlandı-log'suz (aday-63
kuralı: taşınan-yoksa-log-yok). BEKLENEN-davranış (aday-63 bilinçli-fark-kaydı).
Kod-değişikliği-YOK. Seçenekler-kullanıcıda: (a) kabul (settings 0600-atomik;
yedeklerde-anahtar-yok); (b) Docker'da dbus+gnome-keyring-daemon (ağır/kırılgan);
(c) keyrings.alt dosya-backend'i (ana-parola-UX'i); (d) API-anahtarlarını
docker -e ENV ile vermek → _load_api_key_secure env-fallback'i-okur,
settings'e-HİÇ-yazılmaz (en-temiz-Docker-yolu).

## A1-diskcache PIN-TARAMASI (2026-11-12, "devam et"; salt-okuma — yama-onay-bekler)

ENVANTER (2-nesne): (1) _pdf_cache = diskcache.Cache(DATA_DIR/'cache', 1GB-LRU;
merged:7563) — değer {"text":str,"pages":int} → diskcache-non-primitive =
PICKLE-diske; içerik-adresli-anahtar ("pdf-pages-v3:"+sha); okuma-yolu
isinstance/str/int-validasyonlu AMA pickle.load-exec'i-ÖNCEDEN-gerçekleşir
(valide-sonrası-yararsız; except-Exception-RCE'yi-geç-fark-eder). (2)
_VectorDiskCache._meta (merged:1644) — değer {"chunks":[dict],"path":str} →
PICKLE; npy-vektörleri np.load(allow_pickle=False-default ✓ ayrı-güvenli).
İZİNLER: cache-dizini mkdir-umask (G4-0700-YOK) → çok-kullanıcılı-host'ta
644-okunabilirlik (gizlilik); pickle-yazma-izni = uygulama-kullanıcısı →
tehdit-modeli-dar (erteleme-gerekçesi-tutarlı). TEST-PİNLERİ: 1-var
(patch-identity+corrupt-recovery+sızıntı ✓, read-error-fallback ✓);
KAPALI: _VectorDiskCache-diskcache-yolu-corrupt-recovery (JSON-fallback-yolu
kod-var-test-YOK), unpicklable-giriş-davranışı, izinler. YAMA-SEÇENEKLERİ
(aday-64; onay-bekler): (a) cache-dizinleri-0700 (tek-bölge; G4-öncül);
(b) PICKLE-ÇIKAR: iki-değer-de-JSON-able → _VectorDiskCache-diskcache-yolunu
mevcut-JSON-yoluna-bağla + _pdf_cache-değerini-JSON- string/split-kayıt →
A1-kök-kapanır (diskcache-anahtar-değer-str-modu); (c) salt-kapsama-testleri.
ÖNERİ: (b)+(a) birlikte; kapsama-testleri-bunlarla-gelir.
  - A1-taraması-düzeltme (kaba-grep-dersi-yine): ikinci-pin-kaçmıştı →
    test_inceleme_yamalari:204 _VectorDiskCache._key-bileşim-pini VAR (mtime/size).
    Kapsama-hükmü-güncel: KAPALI = diskcache-yolu-save/load-roundtrip + corrupt-
    meta-recovery + JSON-fallback-yolu (Key-pini-bunları-kapsamaz).

## aday-64 UYGULANDI (2026-11-12, "devam et"=onay) — A1 KÖKÜ KAPANDI

(b)-PICKLE-ÇIKAR: (1) _pdf_cache-değerleri JSON-string ("pdf-pages-v4:json:"
kimliği — eski-v3/pickle girdileri ANAHTAR-düzeyinde-asla-okunmaz; üzerine-
yazılır); okuma-tek-desen (str→json.loads→dict-validasyon); her-iki-yazma-yolu
(diskcache/set + dict-fallback) JSON. (2) _VectorDiskCache-JSON-only: diskcache/
pickle-meta-yolu-kalktı (meta.json); bozuk-JSON→boş-güvenli-rebuild; eski-
diskcache-meta-girdileri-yetim (yeniden-build-güvenli).
(a)-İZİNLER: DATA_DIR/cache + semantic_vectors chmod 0700 (her-açılışta-
idempotent; var-olan-644-dizini-de-düzeltir; dosya-dizin-izniyle-kesilir).
Testler: test_diskcache_aday64 5P (roundtrip+str-kanıtı, bozuk-JSON-rebuild,
v3-pickle-girdi-askerleşme-kanıtı, VectorDiskCache-roundtrip+corrupt+0700,
gerçek-cache-dir-0700+8-kaynak-pini); lifecycle-PIN-GÜNCELLENDİ (corrupt-recovery
JSON-kayıt) + changing-cache-testi YENİ-ARAYÜZE (JSON-hit-yolu; senaryo-korundu).
Gates: ruff yeşil; collect 3396/0-error; aynı-process **251P+2S** (cache-kullanan
10-dosya + adaylar); aday60-yalnız 10P. Ders: arayüz-değişiminde-tuple/dict-
eski-form-çoklu-pin-taraması-deseni-formları-da-icermeli (changing-cache-ilk-
koşumda-yakalandı ✓ gate-çalıştı). A1-artık-KAPALI-değil-KAPANDI: disk-cache'te
pickle-yok + 0700 + kapsama.
