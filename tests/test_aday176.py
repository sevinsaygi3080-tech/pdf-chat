"""aday-176: OCR karışım katlaması — BM25 kök uzayı harf/rakam karışımlarını emer.

aday-175 ı→i katlamasının genişlemesi (pdfchat_bm25_compat.OCR_KATLAMA):
Türkçe-özgü harfler ASCII tabana (ş→s, ğ→g, ç→c, ö→o, ü→u), rakamlar
OCR-şaşması harfe (0→o, 1→l, 5→s, 6→b, 8→b) katlanır; sorgu ve derlem aynı
katlamalı kök uzayında buluşur. Kanıt: dogrulama/ocr-gurultu-benchmarki-
20261216.md — pair@5 iki backend'de de %100'e çıkar, MRR 0,528→0,611.
"""
import ast
from pathlib import Path

import pytest

import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app
from pdfchat_bm25_compat import OCR_KATLAMA


@pytest.fixture(scope='module')
def lemma(bm25_paylasilan_lemma):
    return bm25_paylasilan_lemma


@pytest.fixture(scope='module')
def fallback_class():
    tree = ast.parse(Path(app.__file__).read_text())
    branch = next(n for n in tree.body if isinstance(n, ast.If) and isinstance(n.test, ast.Name) and n.test.id == 'BM25S_PATCH_AVAILABLE')
    cls = next(n for n in branch.orelse if isinstance(n, ast.ClassDef) and n.name == 'BM25PageIndex')
    namespace = dict(vars(app))
    exec(compile(ast.Module(body=[cls], type_ignores=[]), app.__file__, 'exec'), namespace)
    return namespace['BM25PageIndex']


@pytest.mark.parametrize('sol,sag', [
    ('fındık', 'findık'),   # ı↔i  (aday-175 dilimi)
    ('yağ', 'yag'),         # ğ↔g
    ('şeker', 'seker'),     # ş↔s
    ('ölçü', 'olcu'),       # ö↔o (ü↔u)
    ('iç', 'ic'),           # ç↔c
    ('2021', 'bobl'),       # 0↔O, 1↔l, aday-196: 2→b
    ('50', 'so'),           # 5↔S
    ('16', 'lb'),           # 1↔l, 6↔b
    ('80', 'bo'),           # 8↔B
])
def test_karisim_sinifi_uyeleri_ayni_koke_iner(sol, sag):
    # Tablo girdiye değil kök çıktısına uygulanır; yüzey zaten tr_lower'dadır.
    assert sol.translate(OCR_KATLAMA) == sag.translate(OCR_KATLAMA)


@pytest.mark.parametrize('metin,beklenen', [
    ('şeker çığ ölü', ['seker', 'cig', 'olu']),
    ('2021', ['bobl']),   # aday-196: 2→b genişlemesi
    ('fındık findık', ['findik', 'findik']),
])
@pytest.mark.parametrize('engine', ['fast', 'rank'])
def test_fast_ve_fallback_ayni_kok_uzayinda(metin, beklenen, engine, fallback_class):
    class Stub:
        def get_stem(self, word):
            return word

    cls = aux.BM25PageIndexFast if engine == 'fast' else fallback_class
    assert cls(Stub())._tokenize(metin) == beklenen


@pytest.mark.parametrize('engine', ['fast', 'rank'])
def test_ocr_bozuk_kanit_rakam_karisimiyle_geri_getirilir(engine, lemma, fallback_class):
    pytest.importorskip("bm25s")
    pytest.importorskip("rank_bm25")
    cls = aux.BM25PageIndexFast if engine == 'fast' else fallback_class
    idx = cls(lemma)
    idx.build('--- Sayfa 1 ---\nBağkur primi genel bilgileri anlatılmıştır.\f'
              '--- Sayfa 2 ---\nZeytin rekoltesi raporu. 2O2l yılında 6B4 bin ton '
              'olarak kaydedilmiştir.\f'
              '--- Sayfa 3 ---\nOkul bahçesi ağaçları ve bahar çiçekleri.')
    assert idx.is_ready
    hits = idx.get_top_chunks('Zeytin 2021 rekoltesi kaç bin ton?', 1)
    assert hits and hits[0][1] == 1  # OCR-bozuk kanıt sayfası (0-based)
