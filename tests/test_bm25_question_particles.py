"""Turkish question particles must not merge with director/müdür."""
import pytest
import pdf_chat_app_v44 as app
import merged_auxiliary_modules as aux
from test_bm25_turkish_stop_ambiguity import fallback_class  # noqa: F811 — pytest fixture ad-uzayı (param çözümü buradan)


@pytest.fixture(scope='module')
def lemma(bm25_paylasilan_lemma):
    return bm25_paylasilan_lemma


@pytest.fixture(params=['fast','rank'])
def index(request,lemma,fallback_class):
    cls=aux.BM25PageIndexFast if request.param=='fast' else fallback_class
    return cls(lemma)


@pytest.mark.parametrize('word',['mi','mı','mu','mü','misin','mısın','musun','müsün',
                                 'miyim','mıyım','muyum','müyüm','midir','mıdır','mudur'])
def test_real_question_particle_forms_are_filtered(index,word):
    assert index._tokenize(word)==[]


@pytest.mark.parametrize('word',['müdür','müdürü','müdürün','müdürler','müdürlük'])
def test_real_director_forms_share_a_searchable_noun(index,word):
    assert index._tokenize(word)==['mudur']  # aday-176: ü→u katlaması


@pytest.mark.parametrize('word,root',[('mum','mum'),('mumlar','mum'),('mısır','misir'),  # aday-175: ı→i katlaması
                                     ('müzik','mubik'),('müze','mube'),('denizde','denib')])  # aday-176: ü→u; aday-196: z→b
def test_other_content_is_retained(index,word,root):
    assert index._tokenize(word)==[root]


@pytest.mark.parametrize('engine',['fast','rank'])
def test_director_inflections_retrieve_same_document(engine,lemma,fallback_class):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    cls=aux.BM25PageIndexFast if engine=='fast' else fallback_class
    idx=cls(lemma)
    idx.build('--- Sayfa 1 ---\nOkul müdürleri ve müdürler toplantı yaptı.\f'
              '--- Sayfa 2 ---\nBahçedeki ağaçlar ve bahar çiçekleri açtı.\f'
              '--- Sayfa 3 ---\nKütüphanede kitaplar ve ansiklopediler vardır.')
    assert idx.is_ready
    for query in ('müdür','müdürü'):
        hits=idx.get_top_chunks(query,3)
        assert hits and hits[0][1]==0
    assert idx.get_top_chunks('mu mü musun müsün mudur',3)==[]


def test_generic_lemma_remains_usable(fallback_class):
    class Stub:
        def get_stem(self,word):return word
    for cls in (aux.BM25PageIndexFast,fallback_class):
        assert cls(Stub())._tokenize('mu mü müdür mum')==['mudur','mum']  # aday-176: ü→u


def test_question_root_change_invalidates_persisted_bm25(lemma,monkeypatch):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    from pdfchat_bm25_compat import pipeline_signature
    idx=app.BM25PageIndex(lemma)
    idx.build('--- Sayfa 1 ---\nMüdürler okul toplantısında konuştu.\f'
              '--- Sayfa 2 ---\nOrmandaki ağaçlar sonbaharda değişti.')
    saved=app._serialize_index(idx,'bm25');before=pipeline_signature(idx,lemma)
    assert app._deserialize_index(saved,'bm25',lemma)
    monkeypatch.setattr(type(idx),'_STOP_STEMS',type(idx)._STOP_STEMS-{'mü'})
    assert pipeline_signature(idx,lemma)!=before
    assert app._deserialize_index(saved,'bm25',lemma) is None
    with pytest.raises(ValueError):app._serialize_index(idx,'bm25')
