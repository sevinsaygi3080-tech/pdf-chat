# aday-84 (2026-11-14): ana-pencere alt-şeridi ekran-dışında kalıyordu — ölçüm-kanıtı + A+B yaması

**Bildirim (kullanıcı):** "Uygulama ana penceresinde PDF dosyaları altındaki pencere
çizgisi gözükmüyor; dolayısıyla bilgi notu da görünmüyor."

## Ölçüm-kanıtı (yama-ÖNCESİ; Xvfb 1366×768 @100dpi — Tk-scaling 1.389, kullanıcı-senaryosu)

Kenar-çubuğu satırlarının grid-istenen-yükseklikleri (kümülatif):

| Satır | İçerik | İstenen-h | Kümülatif-alt |
|---|---|---|---|
| r0-r16 | logo, sağlayıcı, anahtar, status, model, ayarlar | — | 516px |
| r17 | **PDF-liste (CTkScrollableFrame)** | 212 | 732px |
| r19 | ayırıcı (sep) | 1 | 741px |
| r20 | token/bilgi satırı | 28 | 773px (**ekran-dışı +5px**) |
| r21 | **istatistik (Sayfa/Kelime/Karakter/Mesaj)** | **200** | **987px** |

- Pencere: `CONFIG.WINDOW_SIZE = 1280x820` → 768'lik ekranda pencerenin alt-kenarı
  ve ondaki her şey ekran-dışı (kullanıcının "pencere çizgisi yok" gözlemi).
- Kenar-çubuğu istenen-toplam 987px > 820 (pencere) > 768 (ekran) → weight'siz
  grid taşması: alt-şerit (ayırıcı+token+istatistik) kırpılıyor.

## İki-birikimli-sebep

1. **Sebep-A:** 820px pencere-ölçüsü ekran-yüksekliğine sığdırılmıyor (768'de +52px).
2. **Sebep-B:** (b1) PDF-liste satırı + filler weight'siz → taşma-bütçesini kimse
   absorbe etmiyor; (b2) istatistik-çerçevesi CTkFrame varsayılanı olan **200px**
   istiyor (kart içeriği ~48-66px); filler da aynı hayaleti besliyordu.

## Yama (kullanıcı onayı: A+B — "En-küçük-güvenli-düzeltme")

- **A (src/pdf_chat_app_v44.py, App.__init__):** geometry artık
  `min(config, ekran-40)` (40px üst-bar/payda payı; ölçülemezse fallback eski
  davranış). 1080p+ ekranlarda açılış-ölçüsü değişmez (820 < 1040).
- **B1:** `sb.grid_rowconfigure(r, weight=1)` PDF-liste satırına — liste TEK
  esnek-satır; taşma-bütçesini kendisi absorbe eder (scrollable olduğundan
  küçülme scroll'a döner).
- **B2:** işlevsiz "Filler" bloğu (200px hayalet-bütçenin eski-parçası) kaldırıldı.
- **B3:** istatistik-çerçevesi `height=68` + `grid_propagate(False)` (kartlar
  grid'li, üstten-çizilir; 1.389-ölçekte içerik ~48px).

## Ölçüm-kanıtı (yama-SONRASI; aynı-Xvfb, en-kötü-olası 500px-master ile bile)

| Satır | Önce-y | Sonra-y | Durum |
|---|---|---|---|
| r17 liste | 520-732 (sabit-212) | **h=1px** (weight-absorbe) | liste scrollable |
| r19 sep | 740 (ekran-dışı) | 520-521 | **görünür** |
| r20 token | 745-773 (ekran-dışı) | 525-553 | **görünür** |
| r21 istatistik | 773-977 (ekran-dışı) | 557-625 | **görünür** |

Gerçek-pencerede (min 660 / sığdırılmış 728 / 820) liste-satırı 29-189px alır;
alt-şerit her-koşulda görünür. Invariant: weight'siz-satırların sabit-bütçesi
635px ≤ MIN_SIZE[1]=660 → grid'in weight-büzme algoritması kalan taşmayı listeden
keser; alt-şerit matematiksel-olarak daima sığar.

## Testler (tests/test_aday84.py — 5 test)

- 3 headless-pin: A-geometri-sığdırma (fallback-dalında tek sabit-geometry),
  B1-tek-weight-satırı + filler-gitti, B3-istatistik-68+propagate.
- 2 GUI (X11): `test_gui_alt_serit_en_kucuk_pencerede_bile_sigar` —
  weight'siz-satırların sabit-bütçesi ≤ MIN_SIZE[1] (regresyon-invariant'ı) +
  liste-satırı weight==1 + istatistik-çerçevesi gerçek-68px;
  `test_gui_pencere_istegi_ekrani_asmaz` — geometry-isteği ekranı aşmamalı
  (WM'siz-stale-ortamlarda üst-sınır-asserti).

## Doğrulama

- Hedefli-Xvfb (8-dosya): 67P+1S; hedefli-headless: aday84 3P+2S.
- TAM-HEADLESS: 2612P + 880S, 0-F (koşum-28; +5P = aday-84 testleri).
- TAM-XVFB: (koşum-29 kaydı dis-rapor-8'de).
- ruff: temiz. Test-yazım-dersleri: `@GUI`-decorator-unutma headless'ta
  TclError-ERROR verir (skip-değil); CTk'de `winfo_class()` TK-sınıfı döner
  ("Frame", "CTkFrame" değil) → yer-tespiti grid-satırıyla; background-&-zinciri
  cd'i yutar.

**Kullanıcı-notu:** PDF-listesi artık dar-pencerede kısalıp scroll eder — bu
tasarım-bilinçli-takas (alt-şerit görünür ↔ liste scroll). Geniş-pencerede liste
öncekinden bile yüksek (weight=1 büyümesini-üstlenir).

## KAYNAK-TEYİDİ (2026-11-15, kullanıcı-önerisi: python-docs-3.15 tkinter + grid(3tk))
aday-84/84a-mekanizma-iddiaları resmî-dokümanla BİREBİR-teyitli; kod-değişikliği-YOK:
- **grid(3tk) -weight:** "sets the relative weight for apportioning any extra spaces
  among rows. **A weight of zero (0) indicates the row will not deviate from its
  requested size.**" → ölçüm-kanıtı-teyit: 987px-e-artmasında-weight'siz-satırlar
  istenenlerinde-KALDI; taşma-alanı tek-weight-satırına-gitti/geldi.
- **grid(3tk) THE GRID ALGORITHM (küçülme):** "For containers whose size is smaller
  than the requested layout, **space is taken away from columns and rows according to
  their weights. However, once a column or row shrinks to its minsize, its weight is
  taken to be zero.**" → empirik-212→1px-büzülme-birebir (liste-satırı-minsize-
  default-0; diğerleri-weight-0=dokunulmaz).
- **grid(3tk) clip:** "If more space needs to be removed ... as when all the rows are
  at their minimum sizes, **the layout is placed and clipped according to the anchor
  value.**" → aday-84-ÖNCESİ-ekran-dışı-alt-şeridin-resmî-açıklaması (clip).
- **grid(3tk) GEOMETRY PROPAGATION:** propagate-default-ON (container=content-e
  göre-boyut-talep eder); "may be used ... if you wish for a container window to
  have a fixed size" → 84a'da-propagate-kapatma-yerine-doğal-büyüme-bırakma-doğru;
  sb'nin-MEVcut-grid_propagate(False)'i sabit-320px-genişlik için meşru-bu-kategori.
- **grid(3tk) ÖRNEK:** "text + scrollbar → grid rowconfigure ... -weight 1 = content
  take all the extra room" — B1-yamasının-birebir-resmî-deseni.
- **python-docs-3.15 Geometry management:** grid "rows and columns can be told how
  to absorb extra space"; pack+grid-mix-hang-warning (aday-84-bölgesi yalnız-grid ✓);
  ayrıntılar-grid(3tk)'ye-delegasyon (link-docs içinde).
Kaynaklar: docs.python.org/3.15/library/tkinter.html#geometry-management;
manpages.debian.org/trixie/tk8.6-doc/grid.3tk.en.html (tcl-lang grid.htm 500-verdi).

## aday-84b EK-SEKMİ (2026-11-15): kart 66→33px
84a-sonrası-kullanıcı-bulgu "hâlâ-yüksekliği-fazla". Kök-sebep-probe: CTkLabel-
varsayılan-height=28 (ctk_label.py-L28) → 2-label=56px-dolgu, kart-66px (alt-yarı-
boş; görsel-kanıt: /home/user/probe84b_buyuk.png A/B/C-karşılaştırma, 220%-zoom).
Yama: değer-height=15+başlık-height=10+pady-3/3 → kart-33px. Ölçüm: sabit-bütçe-
635→600px (84-öncesi-987). Pin: test_aday84.py test_b2b (6-test-tümü-Xvfb-6P).
Koşum-34: 2618P+879S-0F; koşum-35: 3489P+8S-0F. Ayrıntı: dis-rapor-8-84b-§.
