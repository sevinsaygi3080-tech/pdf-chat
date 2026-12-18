"""BM25 stop roots must not silently erase recoverable Turkish nouns."""
import ast
from pathlib import Path
import types
import pytest
import pdf_chat_app_v44 as app
import merged_auxiliary_modules as aux


@pytest.fixture(scope='module')
def lemma(bm25_paylasilan_lemma):
    return bm25_paylasilan_lemma


@pytest.fixture(scope='module')
def fallback_class():
    tree=ast.parse(Path(app.__file__).read_text())
    branch=next(n for n in tree.body if isinstance(n, ast.If) and isinstance(n.test, ast.Name) and n.test.id=='BM25S_PATCH_AVAILABLE')
    cls=next(n for n in branch.orelse if isinstance(n,ast.ClassDef) and n.name=='BM25PageIndex')
    namespace=dict(vars(app));exec(compile(ast.Module(body=[cls],type_ignores=[]),app.__file__,'exec'),namespace)
    return namespace['BM25PageIndex']


@pytest.fixture(params=['fast','rank'])
def index(request, lemma, fallback_class):
    return (aux.BM25PageIndexFast if request.param=='fast' else fallback_class)(lemma)


@pytest.mark.parametrize('word,expected',[
    ('deniz','denib'),('denizi','denib'),('denizde','denib'),('denizden','denib'),('denizler','denib'),  # aday-196: z→b
    # aday-175: tokenizer sorgu ve derlemi aynı ı→i katlamasından geçirir;
    # kökler katlamalı biçimde sabitlenir ('varlık'→'varlik').
    ('varlık','varlik'),('varlığı','varlik'),('varlıklar','varlik'),
    ('birlik','birlik'),('birliği','birlik'),('deneyim','deneyim'),
    ('su','su'),('suyun','su'),('sular','su'),
])
def test_real_noun_inflections_survive(index,word,expected):
    assert index._tokenize(word)==[expected]


@pytest.mark.parametrize('word',['de','dedi','bunu','bunun','bunlar','şu','şunu','şunlar','neden','birlikte','olur','olurlar','olmazlar','olarak','olmak'])
def test_common_function_words_remain_filtered(index,word):
    assert index._tokenize(word)==[]


def test_no_general_stem_change(lemma):
    assert lemma.get_stem('deniz')=='de'
    assert lemma.get_stem('evinde') != 'deniz'


@pytest.mark.parametrize('engine',['fast','rank'])
def test_document_and_query_use_same_lemma(engine,lemma,fallback_class,monkeypatch):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    if engine=='fast':
        cls=aux.BM25PageIndexFast
    else:
        cls=fallback_class
    idx=cls(lemma)
    text=('--- Sayfa 1 ---\nDenizde mercanlar ve deniz canlıları yaşarlar.\f'
          '--- Sayfa 2 ---\nDağlarda ağaçlar ve orman canlıları yaşarlar.\f'
          '--- Sayfa 3 ---\nKentlerde sokaklar ve binalar insanlar için vardır.')
    idx.build(text)
    assert idx._bm25 is not None
    hits=idx.get_top_chunks('deniz',top_k=3)
    assert hits and hits[0][1]==0 and 'Denizde' in hits[0][3]


def test_bad_or_proper_analysis_is_not_rescued(lemma,index,monkeypatch):
    orig=lemma._analyze_word_or_text
    fake=types.SimpleNamespace(lemma='deniz',pos='Noun',formatted='[deniz:Noun,Prop] deniz:Noun+A3sg')
    monkeypatch.setattr(lemma,'_analyze_word_or_text',lambda analyzer,word:[[fake]] if word=='deniz' else orig(analyzer,word))
    assert index._tokenize('deniz')==[]


def test_stub_lemma_still_supported(fallback_class):
    class Stub:
        def get_stem(self,w):return w
    for cls in (aux.BM25PageIndexFast,fallback_class):
        assert cls(Stub())._tokenize('su kitap')==['su','kitap']


def test_timeout_during_alternative_is_reported_not_guessed(lemma,monkeypatch):
    # A successful initial stop-root lookup must not mask a failed extra analysis.
    assert lemma.get_stem('deniz')=='de'
    monkeypatch.setattr(lemma,'_analyze_word_or_text',lambda *args: (_ for _ in ()).throw(TimeoutError()))
    before=lemma._timeout_count()
    assert aux.BM25PageIndexFast(lemma)._tokenize('deniz')==[]
    assert lemma._timeout_count()==before+1
