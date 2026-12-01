# Dış-rapor-6 doğrulaması (2026-11-12) — "bu değişiklikler sağlıklı mı, alınmalı mı?"

Paket: 5 kaynak (v44-2, embed_islem, notlar, okuma, yedek) + 7 test (20 test).
Yöntem: kural-uyarın — her-bulgu canlı-repro/kod-kanıtı + **7-test-dosyasını
bizim-ağaçta koştum**: **13 PASS / 7 FAIL**.

## Sonuç-tablosu

| Grup | Testler (bizim-ağaçta) | Kaynak-değişikliği | KARAR |
|---|---|---|---|
| belge-adı-çakışması (notlar/okuma `_eski_guvenli_ad`) | ×4 **PASS** | helper-ekleme | **BAYAT — alınmasın** (bizde zaten-çakışma-çözümü var) |
| embed bozuk-json (el-sıkışma try/except) | ×3 **PASS** | try/except | **BAYAT — alınmasın** |
| yedek-bilgi dizin-sayımı | ×2 **PASS** | infolist()-sayımı | **BAYAT — alınmasın** |
| okuma salt-okunur | ×2 **PASS** | guard'lar | **BAYAT — alınmasın** |
| geçici-dizin temizliği (`_gecici_html_dizini_sil`) | ×3 FAIL (AttributeError) | helper-extract + kök-guard | **Gerek-yok** — bizim-inline-temizlik var (v44:23700-23715, `startswith(gettempdir())`-guard'lı); gerçek-akış mkdtemp-parent → kök-tetik-yok. İsteğe-refactor |
| kilit `_owners` defteri | ×2 FAIL (attr-yok) | sahiplik-defteri | **Gerek-yok** — canlı-repro: çapraz-thread release **KABUL**, zombi-yok, kilit-yeniden-kullanılabilir (davranış-farkı-gösterilemedi; B1-07 yeterli) |
| **markdown-HTML sertleştirme** | ×2 FAIL | NUL/kontrol-strip + parça-parça-kaçış + stash-anahtar-şekli | **KISMEN-GERÇEK — alınmaya-değer (aday-59 önerisi)** |

## markdown-HTML bulguları (canlı-repro, bizim-ağaç)

- RA1 `<img onerror>` / `<script>`: **kaçırılıyor ✓** → **XSS-YOK** (her-satır-escape mevcut; dış-rapor'un "kaçışsız-geçer" iddiası bizim-kodda yanlış)
- RA2 **NUL-stash-sahteciliği GERÇEK**: belge-satırı `\x00STASH0\x00` → gerçek-stash-HTML'ine **dönüştü** (içerik-yanlış-yerleştirme/bütünlük; script-çalıştırma-değil — stash-içeriği bizim-kaçırdığımız-HTML)
- RA3 kontrol-karakterleri (`\x07`, `\x0b`) çıktıya **geçiyor** (kozmetik/bütünlük)
- Onların-fix'i (kontrol-strip + her-parça-escape + `_MD_STASH_RE`-şekil-deneti) sesli ve davranış-korumalı; ×2-testleriyle gelmeli

## Küçük-not

v44-2'deki `except: pass → log.debug("Semantik model bırakılamadı", exc_info=True)` (18860-bölgesi) — zararsız-log-iyileştirmesi; markdown-yamasıyla-birlikte alınabilir.

## TAVSİYE

**Alınacak-tek-anlamlı-parça: markdown-HTML sertleştirmesi (aday-59)** + opsiyonel-log-satırı. Kalan 4-grup bayat (13/20-test-bizde-zaten-yeşil), 2-grup refactor/gerek-yok. Onayla-yoksa hiçbir-değişiklik-ağaca-girmez. v44-2'nin 123-diff-satırı dolu-dolu-incelendi; sürüm-tabanları-yakın (satır-kayması ~50-60) ama bizim-ağaç aday-50–58R ile ileride — onların-v44'ü doğrudan-KOPYALANMAZ, yalnız-seçili-hunk'lar-count-assert'le-girilir.

## aday-59 UYGULAMA (2026-11-12, "devam et"=onay)

4-hunk seçili-giriş (kopyalama-YOK, count-assert'li): (1) _MD_STASH_RE +
_MD_KONTROL_RE sabitleri (_MD_ITALIC_RE-sonrası); (2) docstring + giriş
_MD_KONTROL_RE.sub("", str(text or "")); (3) satır-döngüsü → metin_kacir/
satir_isle (placeholders-gerçek-HTML-parça-içinde; ayrı-replace-adımı-kalktı —
davranış-eşdeğer); (4) except-pass → log.debug("Semantik model bırakılamadı",
exc_info=True). Testler: onların test_markdown_html_xss ×4 tests/'e aynen;
test_bellek_aday59 (RA1-korunur + RA2-kapandı + RA3-atılır + tablo/yer-tutucu
sağlam + kaynak-pini). Koşum aynı-process: aday59+xss+gecmis_goster
11P+3S; ruff yeşil. RA2-test-dersi: ilk-payload'da kod-bloğu-vardı → meşru
<pre> assert-i yanlış-pozitif-kırıldı; saf-payload'a-çevrildi.
