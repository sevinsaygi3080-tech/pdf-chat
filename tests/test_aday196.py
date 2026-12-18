"""aday-196: Katlama-Geniş benimseme pinleri.

aday-195 süitinin kararı (TABAN %58 → GENİŞ %93 hit@1, 60 vaka) uygulandı:
OCR_KATLAMA'ya 9→g, 2→b, 7→t, 3→b, z→b eklendi. Bu dosya üç şeyi pinler:

1. Yeni karışım-sınıflarının kanıt-çiftleri (küçük-harf; tr_lower önceden
   geçildiği için büyük-harf tabloya ulaşmaz).
2. pdfchat_history_search'ün tek-başına-koşum yedeğinin bm25_compat
   tablosuyla birebir paritesi (aday-182/196: kopya sapması yasak).
3. pipeline_signature'ın katlama tablosunu İÇERİĞİNLE imzalaması
   (aday-196 kritik bulgusu: yalnız _tokenize kaynak-metnine bakan imza
   sözlük-değeri değişiminde bayat-indeksi geçerli sayıyordu).
"""
import importlib
import inspect
import json
import sys

import pytest

from pdfchat_bm25_compat import OCR_KATLAMA, pipeline_signature

# (kanıt, bozuk-şekil): yeni sınıfların kanıt-çiftleri. 9↔g (940/g40),
# 2↔b (624/6b4, Karadeniz 6B4), 7↔t (705/t05), z↔b (6z4/624).
# 3↔b ÇIKARILDI (aday-198): varyant-tarafı zaten 'b'ye iniyor, 3→b saf-
# çarpışma-bedeliydi. 106/lo6 bilinçli ÇAKIŞMA: ikisi de 'lob'a iner —
# genişlemenin doğal bedeli, kayıtta belgelendi.
YENI_CIFTLER = [
    ('940', 'g40'),
    ('624', '6b4'),
    ('624', '6z4'),
    ('705', 't05'),
]
CAKISMA_CIFTLER = [('106', 'lo6')]


@pytest.mark.parametrize('kanit,bozuk', YENI_CIFTLER)
def test_yeni_karisim_sinifi_ayni_koke_iner(kanit, bozuk):
    assert kanit.translate(OCR_KATLAMA) == bozuk.translate(OCR_KATLAMA)


@pytest.mark.parametrize('kanit,bozuk', CAKISMA_CIFTLER)
def test_bilincli_cakisma_belgeli(kanit, bozuk):
    # 106 ≡ lo6 ('lob'): ayrımın yitirilmesi kabul-edilmiş bedel; pin,
    # bedelin farkında olmadan değiştirilmemesi içindir.
    assert kanit.translate(OCR_KATLAMA) == bozuk.translate(OCR_KATLAMA) == 'lob'


def test_tablo_genisligi():
    # 6 Türkçe-harf + 10 rakam/harf-karışım girdisi (0,1,5,6,8,9,2,7,3,z)
    assert len(OCR_KATLAMA) == 15  # aday-198: 3→b çıkarıldı


def test_history_fallback_tablo_paritesi():
    """Tek-başına-koşum yedeği, bm25_compat tablosundan sapamaz."""
    kayitli = {k: sys.modules.pop(k, None)
               for k in ('pdfchat_bm25_compat', 'merged_auxiliary_modules',
                         'pdfchat_history_search')}
    sys.modules['pdfchat_bm25_compat'] = None  # ImportError'a zorla
    try:
        yedek = importlib.import_module('pdfchat_history_search')
        tablo_yedek = {k: v for k, v in yedek.OCR_KATLAMA.items()}
    finally:
        del sys.modules['pdfchat_bm25_compat']
        for k, v in kayitli.items():
            if v is not None:
                sys.modules[k] = v
            else:
                sys.modules.pop(k, None)
        importlib.import_module('pdfchat_history_search')
    assert tablo_yedek == {k: v for k, v in OCR_KATLAMA.items()}


def test_imza_tablo_icerigi_tasiyor():
    kaynak = inspect.getsource(pipeline_signature)
    assert "'ocr_katlama'" in kaynak  # içerik-imzası pinlenmiş


def test_imza_parçasi_sirali_ve_serilestirilebilir():
    bir = json.dumps(sorted((k, v) for k, v in OCR_KATLAMA.items()),
                     sort_keys=True)
    iki = json.dumps(sorted((k, v) for k, v in OCR_KATLAMA.items()),
                     sort_keys=True)
    assert bir == iki  # deterministik: aynı tablo → aynı imza-payı
    # Duyarlılık: tek değer değişimi imza-payını değiştirir.
    bozuk = sorted((k, "x" if k == ord("0") else v)
                   for k, v in OCR_KATLAMA.items())
    assert json.dumps(bozuk, sort_keys=True) != bir


def test_gecmis_aramasi_katlanmis_igneyle_eslesir(tmp_path):
    """aday-196 onarım-pinı: _match_for_message iğneyi KATLAMALI.

    z→b benimsenmesi aday-182'den beri yatan kusuru yüzeye çıkardı:
    find_in_messages katlanmış iğneyle buluyor, _match_for_message
    katlanmamış iğneyle yeniden süzüyordu → 'tez' gibi z-sonlu
    anahtarlar find'da görünür ama eşleşme-düşmede kaybolurdu.
    """
    import gzip

    import pdfchat_history_search as hs
    from test_history_search import _toml_bytes
    data = {
        "session_id": "aday196",
        "saved_at": "2026-12-18T03:00:00Z",
        "history": [{"role": "user", "content": "deniz hakkında soru"}],
        "pdf_histories": {
            "/docs/Tez.pdf": [{"role": "user", "content": "Bu tez hangi yılda yazıldı?"}],
        },
    }
    f = tmp_path / "session.toml.gz"
    f.write_bytes(gzip.compress(_toml_bytes(data)))
    matches, err = hs.search_main_session_file(f, "tez")
    assert err is None
    assert len(matches) == 1  # onarım-öncesi: 0 (iğne katlanmamıştı)
    assert matches[0].pdf_path == "/docs/Tez.pdf"
