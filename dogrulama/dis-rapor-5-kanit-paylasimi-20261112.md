# Dış-rapor-5 kanıt-paylaşımı (2026-11-12) — analist istekleri

Bu dosya dış-rapor-5 yazarının iki isteğine yanıt verir:
(1) repo-pinleri (test_yedek:23, test_offline_fallback:74+,
test_bellek_aday41–43), (2) R1–R7 repro-betikleri →
`dis-rapor-5-reprolar-r1-r7.py` (self-contained; SRC değişkeniyle istenen
src/ ağacına karşı koşar).

## Sürüm-uyarısı (önemli)

Bizim ağaç, sizin analiz ettiğiniz sürümün ÜZERİNDE: aday-50–55 arası
~130 satır ek (guard/MANIFEST, _KisitliUnpickler, mkstemp, decompress-tavanı,
0700, as_uri, doc-lock, finally-close, symlink-atla, manifest-doğrulama, A3,
A7, A9, A12, Y1–Y4, A5-uyarı). Satır-kaymanız (16148→bizde 16276) bununla
tutarlı. Bu yüzden:

- Pinler bizim GÜNCEL kodumuza karşı yazıldı; sizin yamalı-ORİJİNAL'inizde
  aday-53–55 kodu olmadığından bazı pinler sizde ÇALIŞMAZ (özellik-yok ≠ yama-
  yanlış). Aşağıda pin-başına "sizde beklenen sonuç" notu var.
- R1–R7 betikleri nötr sonuç basar (koruma VAR/YOK) — hangi ağaçta koşarsanız
  okuması ona göredir.

## Pin 1 — tests/test_yedek.py:23 (yedek-üçlüsü + üzerine-yazma pin'i)

    def test_yedek_olustur_bilgi_geri_yukle_ve_uzerine_yazma(tmp_path):
        data = tmp_path / 'data'
        (data / 'notlar').mkdir(parents=True)
        (data / 'sessions').mkdir()
        (data / 'pdf').mkdir()
        (data / 'notlar' / 'a.pdf.json').write_text('[]', encoding='utf-8')
        (data / 'sessions' / 's1.json').write_text('{"x":1}', encoding='utf-8')
        (data / 'pdf' / 'b.pdf').write_bytes(b'%PDF')
        (data / '.son-yedek.json').write_text('{}', encoding='utf-8')
        hedef = tmp_path / 'yedek.zip'
        ok, yol, sayi = ymod.yedek_olustur(data, hedef)
        assert ok and hedef.exists() and sayi == 3  # işaret dosyası hariç
        bilgi = ymod.yedek_bilgi(hedef)
        assert bilgi['dosya'] == 3 and bilgi['manifest']['surum'] == 1
        assert bilgi['manifest']['dosya_sayisi'] == 3
        d2 = tmp_path / 'data2'
        d2.mkdir()
        ok2, _m, s2 = ymod.yedekten_geri_yukle(hedef, d2)

Not: son satırlar (aday-55 Y1 öncesi yazılmış) şimdi skip-listesiyle
'ilgili' — dosya-akışında tam-koşum için tests/test_yedek.py'nin tamamına
bakın (aday-55 pin güncellemesi: elle-manifest '{}' artık geçersiz).

Sizin ağaçta beklenen: manifest-şeması/sayım-pinleri sizin Y5-yamanızla
uyumluysa geçer; 'üzerine-yazma' bölümü bizde aday-55'le skip-oldu (Y1).

## Pin 2 — tests/test_offline_fallback.py:74 (A7-pin'i: localhost http kalır)

    def test_ollama_base_url_varsayilan_env_ve_ayar(monkeypatch):
        monkeypatch.delenv('PDFCHAT_OLLAMA_BASE_URL', raising=False)
        monkeypatch.setattr(v44, 'load_settings', lambda: {})
        assert v44._ollama_base_url() == 'https://ollama.com'

        # Ayar dosyası
        monkeypatch.setattr(v44, 'load_settings',
                            lambda: {'ollama_base_url': 'localhost:11434/'})
        assert v44._ollama_base_url() == 'http://localhost:11434'

Kritik-satır: `localhost:11434/` → `http://localhost:11434` (https'e
YÜKSELTİLMEZ). Sizin A7-yamanız da loopback'i koruduğu için sizde de geçmeli.

## Pin 3 — tests/test_bellek_aday41–43 (bellek/serialize pinleri)

- test_bellek_aday41.py (×14): `_pages` önbelleği 3 sınıf,
  BM25PageIndex=BM25PageIndexFast kimliği, akış-yazıcı bayt-birebir.
- test_bellek_aday42.py (×7): `_dizgi_paylas` + install-öncesi hook'lar.
- test_bellek_aday43.py (×6): fp16 yerleşik-depolama, yerinde-norm,
  `_deserialize_index` girişleri (115/124: serialize↔restore birebir).

A1-yamanız (KisitliUnpickler) bizde ampirik izin-envanteriyle kuruldu
(builtins-kapsayıcı + collections + numpy* + bm25s*) — aday-43:115/124 gibi
deserialize-pinleri allowlist'in ALTINDA kaldığı için etkilenmez. Sizin
allowlist'inizle koşurken bu üç testi de koşun: serialize-çıktınızın
globalleri izin-dışı kalırsa cache-tamamı-miss olur (sessiz-geriye-gidiş).

## Nasıl koşulur

    # bizim ağaç (aday-55):
    cd <repo> && python3 -m pytest tests/test_yedek.py \
        tests/test_offline_fallback.py tests/test_bellek_aday43.py -q
    # R1–R7 (SRC varsayılan: ../src):
    SRC=<src-dizini> python3 dis-rapor-5-reprolar-r1-r7.py
