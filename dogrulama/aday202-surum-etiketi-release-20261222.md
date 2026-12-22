# aday-202 — Sürüm etiketi release iş akışı (2026-12-22)

## Amaç

`v3.12.0` gibi bir sürüm etiketiyle AppImage ve Windows EXE paketlerini
derleyip GitHub Release sayfasına yükleyen iş akışını kurmak. Bu turda
push ve release yayımlama yapılmadı.

## Dosyalar

- `.github/workflows/release.yml`
  - Tetik: `push` + `tags: ['v*']` ve `workflow_dispatch` (girdi `etiket`).
  - `appimage` ve `exe` işleri paketleri ayrı ayrı derler.
  - Derleme adımları `PDFCHAT_META_GUNCELLE=0` ile meta güncellemesini atlar;
    iki paket ayrı işte derlendiği için depoda meta kapısı koşmaz.
  - `release` işi iki paketi indirir; `contents: write` izni yalnız bu işte.
  - Release varsa `gh release upload --clobber`, yoksa `gh release create`
    çalışır.
  - Taslak mod: manuel başlatmada `taslak` girdisi, etiket push'unda
    `TASLAK_RELEASE=true` depo değişkeni `gh release create --draft` ekler.
  - EXE paketi `pdf-chat-<sürüm>-windows-x86_64.zip` olarak paketlenir;
    içinde `pdf-chat.exe` ve `_internal/` vardır.
  - İki derleme işinde de büyük runner klasörleri silinerek disk boşaltılır.
- `scripts/surum_etiketi_dogrula.py`
  - Etiket biçimini (`v` + sayı), `APP_VERSION` eşitliğini ve
    `pdf-chat.sh` varsayılan `VERSION` değerini denetler.
  - İki işteki kopya doğrulama bloğunun yerini alır.
- `scripts/exe_site_hazirla.sh`
  - `build/py-wheels` ve `build/py-site` klasörlerini hazırlar (aday-191).
- `pdf-chat.sh`
  - `meta_guncelle` adımı `PDFCHAT_META_GUNCELLE=0` ile atlanır.
  - `--exe`, `build/py-site` yoksa net hata verir ve `exe_site_hazirla.sh`
    komutunu söyler.
- `tests/test_release_akisi.py`
  - İş akışı tetikleri, izin, taslak modu, derleme adımları, sürüm betiği,
    YAML ayrıştırma ve meta atlama anahtarını pinler.

## Kullanım

Yerel deneme için:

```bash
python3 scripts/surum_etiketi_dogrula.py v3.12.0
bash scripts/exe_site_hazirla.sh
```

Gerçek deneme: depoya `v3.12.0` etiketi push edilince iş akışı çalışır.
Etiket yayımlanmadan önce `workflow_dispatch` ile `taslak=true` seçilip
paketler kontrol edilebilir. GitHub Release yalnız taslak kapatılınca görünür.

## Sınır

- GitHub Actions koşumu bu makinede sınanmadı. Runner disk alanı, derleme
  süreleri ve `gh release` adımı ilk gerçek koşuda görülecek.
- EXE duman testi iş akışında yok. EXE yalnız derlenir ve paketlenir.
