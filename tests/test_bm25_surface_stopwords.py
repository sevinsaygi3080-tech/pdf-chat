"""Separate ambiguous Turkish stop surfaces from searchable roots."""
import pytest
import pdf_chat_app_v44 as app
import merged_auxiliary_modules as aux
from test_bm25_turkish_stop_ambiguity import fallback_class  # noqa: F811 — pytest fixture ad-uzayı (param çözümü buradan)


@pytest.fixture(scope='module')
def lemma(bm25_paylasilan_lemma):
    return bm25_paylasilan_lemma


@pytest.fixture(params=['fast','rank'])
def index(request,lemma,fallback_class):
    return (aux.BM25PageIndexFast if request.param=='fast' else fallback_class)(lemma)


@pytest.mark.parametrize('word',['için','İÇİN','ile','İLE','mı','mısın'])
def test_exact_function_words_and_question_particle(index,word):
    assert index._tokenize(word)==[]


@pytest.mark.parametrize('word,root',[
    ('iç','ic'),('içi','ic'),('içindeki','ic'),('içmek','ic'),  # aday-176: ç→c katlaması
    ('il','il'),('İL','il'),('iller','il'),('ilde','il'),('mısır','misir'),  # aday-175: ı→i katlaması
    ('denizde','denib'),('su','su'),('şu',None),  # aday-196: z→b
])
def test_content_roots_not_discarded(index,word,root):
    assert index._tokenize(word)==([root] if root else [])


@pytest.mark.parametrize('engine',['fast','rank'])
def test_queries_retrieve_content_not_function_word(engine,lemma,fallback_class):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    cls=aux.BM25PageIndexFast if engine=='fast' else fallback_class
    index=cls(lemma)
    index.build('--- Sayfa 1 ---\nKitabın içindeki içerik ve iç bölümler incelenmiştir.\f'
                '--- Sayfa 2 ---\nBu il ve iller büyük ormanlarıyla bilinir.\f'
                '--- Sayfa 3 ---\nHayvanlar için balık ile mercanlar yaşarlar.')
    assert index.is_ready
    assert index.get_top_chunks('iç')[0][1]==0
    assert index.get_top_chunks('il')[0][1]==1
    assert index.get_top_chunks('için ile')==[]


def test_custom_lemma_works_without_extra_methods(fallback_class):
    class Stub:
        def get_stem(self,word):return word
    for cls in (aux.BM25PageIndexFast,fallback_class):
        assert cls(Stub())._tokenize('il ile iç için')==['il','ic']  # aday-176: ç→c


def test_surface_stop_config_is_in_cache_identity(lemma,monkeypatch):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    from pdfchat_bm25_compat import pipeline_signature
    idx=app.BM25PageIndex(lemma)
    idx.build('--- Sayfa 1 ---\nİç bölümler ve deniz hakkında uzun açıklamalar.\f'
              '--- Sayfa 2 ---\nOrman ve dağlar hakkında başka açıklamalar.')
    before=pipeline_signature(idx,lemma);assert before
    saved=app._serialize_index(idx,'bm25')
    assert app._deserialize_index(saved,'bm25',lemma)
    monkeypatch.setattr(idx,'_STOP_SURFACE',idx._STOP_SURFACE|{'testozelstop'})
    assert pipeline_signature(idx,lemma)!=before
    with pytest.raises(ValueError):
        app._serialize_index(idx,'bm25')
    monkeypatch.setattr(type(idx),'_STOP_SURFACE',type(idx)._STOP_SURFACE|{'testozelstop'})
    assert app._deserialize_index(saved,'bm25',lemma) is None
