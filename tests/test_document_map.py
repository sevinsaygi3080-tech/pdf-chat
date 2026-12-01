"""Yerel belge haritası testleri (işlik 3).

200+ sayfalık belgelerde bölüm→sayfa haritası: kurulüm sezgileri, disk
önbelleği (bir kez kur, sonra yükle), kapsam satırı, bölüm bazlı sayfa
seçkisi ve smart_context entegrasyonunun ekleme dışı etkisizliği.
"""
import json
from pathlib import Path

import pytest

import pdfchat_document_map as dm


def make_pages(count: int, heading_every: int = 10) -> list[str]:
    pages = []
    for i in range(1, count + 1):
        text = f'Sayfa {i} gövde metni. ' + 'içerik ' * 12
        if heading_every and (i - 1) % heading_every == 0:
            number = (i - 1) // heading_every + 1
            text = f'{number}. Bölüm Başlığı {number}\n' + text
        pages.append(text)
    return pages


def test_numarali_basliklardan_bolum_haritasi():
    pages = make_pages(25, heading_every=10)
    docmap = dm.build_document_map(pages)
    assert docmap['page_count'] == 25
    titles = [s['title'] for s in docmap['sections']]
    assert titles[0] == '1 Bölüm Başlığı 1'
    assert docmap['sections'][0]['start'] == 1
    # 11. sayfadaki başlık yeni bölüm başlatır; önceki bölüm 10'da biter.
    second = docmap['sections'][1]
    assert second['start'] == 11
    assert docmap['sections'][0]['end'] == 10
    assert second['end'] == 20
    assert docmap['sections'][2]['start'] == 21
    assert docmap['sections'][2]['end'] == 25


def test_basliksiz_belge_tek_bolum():
    docmap = dm.build_document_map(['gövde'] * 5)
    assert len(docmap['sections']) == 1
    assert docmap['sections'][0] == {'title': 'Belge', 'start': 1, 'end': 5}


def test_cache_bir_kez_kurulur_sonra_yuklenir(tmp_path):
    pages = make_pages(210)
    pdf_text = '\f'.join(pages)
    docmap, source = dm.get_or_build_document_map(pdf_text, pages, tmp_path)
    assert source == 'build'
    path = dm.map_cache_path(tmp_path, dm.document_map_fingerprint(pdf_text, 210))
    assert path.is_file()

    loaded, source2 = dm.get_or_build_document_map(pdf_text, pages, tmp_path)
    assert source2 == 'cache'
    assert loaded == docmap


def test_bozuk_cache_yeniden_kurulur(tmp_path):
    pages = make_pages(201)
    pdf_text = '\f'.join(pages)
    path = dm.map_cache_path(tmp_path, dm.document_map_fingerprint(pdf_text, 201))
    path.parent.mkdir(parents=True)
    path.write_text('{bozuk', encoding='utf-8')
    docmap, source = dm.get_or_build_document_map(pdf_text, pages, tmp_path)
    assert source == 'build' and docmap['page_count'] == 201


def test_kapsam_satiri_secilen_bolumleri_verir():
    pages = make_pages(30, heading_every=10)
    docmap = dm.build_document_map(pages)
    line = dm.scope_line(docmap, [11, 12, 25])
    assert '30 sayfa' in line and '3 bölüm' in line  # belgenin toplam bölüm sayısı
    assert '(s.11–20)' in line and '(s.21–30)' in line
    assert 'Bölüm Başlığı 2' in line and 'Bölüm Başlığı 3' in line


def test_bolum_bazli_sayfa_seckisi_greedy_ve_sinirli():
    docmap = {'page_count': 4, 'sections': [
        {'title': 'A', 'start': 1, 'end': 2},
        {'title': 'B', 'start': 3, 'end': 4},
    ]}
    scores = {1: 0.5, 2: 0.5, 3: 3.0, 4: 1.0}
    assert dm.select_section_pages(docmap, scores, 2) == [3, 4]
    assert dm.select_section_pages(docmap, scores, 10) == [1, 2, 3, 4]
    assert dm.select_section_pages(docmap, {}, 5) == []


def test_augment_kucuk_belgeye_dokunmaz_buyuk_belgeye_harita_ekler(tmp_path):
    small = '\n--- Sayfa 1 ---\n' + 'metin ' * 30
    assert dm.augment_context_with_document_map(
        small, 'f\f'.join(['']), None, data_dir=tmp_path, large_doc_pages=200
    ) == small

    pages = make_pages(201, heading_every=10)
    pdf_text = '\f'.join(pages)
    big = '\n--- Sayfa 11 ---\n' + pages[10] + '\n--- Sayfa 12 ---\n' + pages[11]
    out = dm.augment_context_with_document_map(big, pdf_text, None, data_dir=tmp_path)
    assert out.endswith(big)
    header = out[:out.index('\n--- Sayfa')]
    assert header.startswith('[Yerel belge haritası: 201 sayfa,')
    assert '(s.11–' in header and 'Bölüm Başlığı 2' in header
    # Tek istek korunur: içerik yalnız satır eklenmiş, istek üretimi yok.
    assert out.count('--- Sayfa 11 ---') == 1


def test_augment_ayni_metinde_ikisi_ayni_cap_hedefine_yazar(tmp_path):
    pages = make_pages(200, heading_every=50)
    pdf_text = '\f'.join(pages)
    big = '\n--- Sayfa 51 ---\n' + pages[50]
    first = dm.augment_context_with_document_map(big, pdf_text, None, data_dir=tmp_path)
    second = dm.augment_context_with_document_map(big, pdf_text, None, data_dir=tmp_path)
    assert first == second
    assert len(list((tmp_path / 'cache' / 'document_maps').glob('*.json'))) == 1


def test_fingerprint_icerikle_degisir():
    assert dm.document_map_fingerprint('a', 1) != dm.document_map_fingerprint('b', 1)
    assert dm.document_map_fingerprint('a', 1) == dm.document_map_fingerprint('a', 1)


def test_smart_context_entegrasyonu_ekleme_disi_etkisiz(tmp_path, monkeypatch):
    monkeypatch.setattr(dm, 'LARGE_DOC_PAGES', 200, raising=False)
    pages = make_pages(201, heading_every=10)
    pdf_text = '\f'.join(pages)
    result = '\n--- Sayfa 11 ---\niçerik'
    class _Idx:
        _pages = pages
    out = dm.augment_context_with_document_map(result, pdf_text, _Idx(), data_dir=tmp_path)
    assert 'Yerel belge haritası' in out and out.endswith(result)
    # bm25 index sayfaları \f bölünmesiyle çelişirse sonuç yine bozulmaz.
    class _Bozuk:
        _pages = ['tek sayfa']
    out2 = dm.augment_context_with_document_map(result, pdf_text, _Bozuk(), data_dir=tmp_path)
    assert out2.endswith(result)


def test_tarihli_cumle_baslik_sayilmaz():
    # aday 13: '2024 Ocak ayında…' / '5 Ocak 2024 tarihinde…' gibi sayıyla
    # başlayan cümleler, noktasız tek sayı + serbest metin deseniyle yanlış
    # bölüm başlığı sanılıyordu; gerçek '2. Gerçek Bölüm' yine yakalanır.
    pages = ["2024 Ocak ayında bütçe planı hazırlandı. " + "gövde " * 20,
             "5 Ocak 2024 tarihinde toplantı yapıldı. " + "gövde " * 20,
             "2. Gerçek Bölüm\n" + "gövde " * 20]
    docmap = dm.build_document_map(pages)
    basliklar = [s["title"] for s in docmap["sections"]]
    assert all("Ocak" not in b and "toplantı" not in b for b in basliklar)
    assert any(b.startswith("2 Gerçek Bölüm") for b in basliklar)


@pytest.mark.parametrize("satir", ["1. GİRİŞ", "1 GİRİŞ", "3.2 Deney Düzeneği", "2) YÖNTEM"])
def test_gercek_baslik_bicimleri_korunur(satir):
    # tur-3: noktalı / parantezli / tamamen-büyük numaralı başlık biçimleri,
    # aday-13 sınıflandırmasıyla bölüm başı olarak yakalanmaya devam eder.
    docmap = dm.build_document_map([f"{satir}\nmetin", "devam", "devam"])
    basliklar = [s["title"] for s in docmap["sections"]]
    assert basliklar and basliklar[0] != "Belge"
