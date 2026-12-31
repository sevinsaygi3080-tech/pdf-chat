import threading
from pathlib import Path

import pytest
import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app
import zeyrek_combined as z


def test_six_packaged_dictionaries_present():
    assert len(z.RootLexicon.DEFAULT_DICTIONARY_RESOURCES) == 6
    for name in z.RootLexicon.DEFAULT_DICTIONARY_RESOURCES:
        assert (Path(z.__file__).parent / 'resources' / name).is_file()


def test_combined_backend_preferred_and_first_call_uses_zeyrek():
    assert app._ZEYREK_BACKENDS[0].__name__ == 'zeyrek_combined'
    lemmatizer = app.TurkishLemmatizer()
    # Fallback suffix stripping returns 'kitab', but the morphological root is 'kitap'.
    assert lemmatizer.get_stem('kitabı') == 'kitap'
    assert lemmatizer.is_active
    assert lemmatizer.get_stem('evlerden') == 'ev'
    assert lemmatizer.get_stem('çocuklar') == 'çocuk'
    assert 'kitap' in lemmatizer.get_all_forms('kitapların')


def test_tokenizer_does_not_require_punkt_tab():
    assert z._tokenize_text('kitaplar ve evler') == ['kitaplar', 've', 'evler']


def test_nltk_tokenizer_does_not_look_up_punkt(monkeypatch):
    import pytest
# aday-124: pytest-9.1 default exc_type=ModuleNotFoundError; skip-kontrati icin resmi-idiom (docs: exc_type=ImportError).
    nltk = pytest.importorskip('nltk', exc_type=ImportError)
    def no_models(*args, **kwargs):
        raise LookupError('punkt is unavailable')
    monkeypatch.setattr(nltk.data, 'find', no_models)
    assert z._tokenize_text('kitaplar ve evler') == ['kitaplar', 've', 'evler']


def test_turkish_case_in_bm25_tokenizer():
    class Echo:
        def get_stem(self, word):
            return word
    index = aux.BM25PageIndexFast(Echo())
    # aday-175/176 katlaması: 'IĞDIR' → 'ığdır' → 'igdir' (ı→i, ğ→g)
    assert index._tokenize('İSTANBUL IĞDIR') == ['istanbul', 'igdir']


def test_bm25_cache_roundtrip_and_old_cache_invalidation():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    lemmatizer = app.TurkishLemmatizer()
    assert lemmatizer._ensure_loaded()
    index = aux.BM25PageIndexFast(lemmatizer)
    text = ('--- Sayfa 1 ---\nKitaplar farklı konularda araştırma sunar. ' * 4 + '\f' +
            '--- Sayfa 2 ---\nDenizde balıklar ve mercanlar bulunur. ' * 4 + '\f' +
            '--- Sayfa 3 ---\nDağlardaki ormanlarda kuşlar yaşar. ' * 4)
    index.build(text)
    assert index.is_ready
    data = app._serialize_index(index, 'bm25')
    restored = app._deserialize_index(data, 'bm25', lemmatizer)
    assert restored and restored.is_ready
    assert restored._chunks == index._chunks
    assert restored._page_map == index._page_map
    assert restored.get_top_pages('kitaplar', 1) == index.get_top_pages('kitaplar', 1)
    data['_ver'] = 1
    assert app._deserialize_index(data, 'bm25', lemmatizer) is None


def test_unknown_foreign_words_keep_original_lemmas_instead_of_unk():
    lemmatizer = app.TurkishLemmatizer()
    assert lemmatizer._ensure_loaded()
    assert lemmatizer.get_stem('Gestell') == 'gestell'
    assert lemmatizer.get_stem('Seinsgeschichte') == 'seinsgeschichte'
    assert lemmatizer.get_stem('xyzqzxabc') == 'xyzqzxabc'
    assert 'unk' not in lemmatizer.get_all_forms('gestell')
    assert lemmatizer.get_stem('kitabı') == 'kitap'


def test_unknown_names_do_not_collapse_in_real_bm25_index():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    lemmatizer = app.TurkishLemmatizer()
    assert lemmatizer._ensure_loaded()
    index = aux.BM25PageIndexFast(lemmatizer)
    index.build('--- Sayfa 1 ---\nGestell kavramı üzerine ayrı bir değerlendirme yapılır.\f'
                '--- Sayfa 2 ---\nSeinsgeschichte farklı bir kavram olarak geçer.\f'
                '--- Sayfa 3 ---\nHiç ilgisi olmayan bir cümle burada yer alır.')
    one=index.get_top_chunks('Gestell',top_k=10)
    two=index.get_top_chunks('Seinsgeschichte',top_k=10)
    assert one and all(page==0 for _,page,_,_ in one)
    assert two and all(page==1 for _,page,_,_ in two)
    assert index.get_top_chunks('xyzqzxabc',top_k=10)==[]
    cached=app._serialize_index(index,'bm25')
    assert cached['_ver']==5
    old=dict(cached);old['_ver']=4
    assert app._deserialize_index(old,'bm25',lemmatizer) is None


def test_single_word_analysis_matches_original_and_bypasses_tokenizer(monkeypatch):
    import pytest
    analyzer=z.MorphAnalyzer()
    words=['kitabı', 'evlerden', 'İSTANBUL', 'çocuklar', 'gestell', '123', 'beyazlaştırmak', 'düşüncelerimizden']
    expected={w:analyzer.analyze(w) for w in words}
    def fail_tokenizer(*a,**k):
        raise AssertionError('single words must not call NLTK')
    monkeypatch.setattr(z, '_tokenize_text', fail_tokenizer)
    for word in words:
        assert analyzer.analyze_word(word)==expected[word]
    lemmatizer=app.TurkishLemmatizer()
    lemmatizer._analyzer=analyzer
    lemmatizer._available=True
    assert lemmatizer.get_stem('kitabı')=='kitap'
    assert 'kitap' in lemmatizer.get_all_forms('kitapların')
    for invalid in ['iki kelime', "Ankara'da", 'a_b', 'a'*129, '']:
        with pytest.raises(ValueError): analyzer.analyze_word(invalid)


def test_external_backend_and_nonword_path_unchanged():
    class External:
        def __init__(self): self.calls=[]
        def analyze(self, text):
            self.calls.append(text)
            return [[type('P', (), {'lemma':'kitap'})()]]
    lemmatizer=app.TurkishLemmatizer()
    lemmatizer._analyzer=backend=External();lemmatizer._available=True
    assert lemmatizer.get_stem('kitabı')=='kitap'
    assert lemmatizer.get_stem('iki sözcük')=='kitap'
    assert backend.calls==['kitabı','iki sözcük']


def test_timeout_never_cached_and_can_retry():
    class Backend:
        def __init__(self): self.calls=0
        def analyze(self, text):
            self.calls+=1
            if self.calls in (1,3): raise TimeoutError('regex timed out')
            return [[type('P',(),{'lemma':'kitap'})()]]
    lemmatizer=app.TurkishLemmatizer()
    lemmatizer._analyzer=backend=Backend();lemmatizer._available=True
    assert lemmatizer.get_stem('kitabı')=='kitabı'
    assert 'kitabı' not in lemmatizer._cache
    assert lemmatizer.get_stem('kitabı')=='kitap'
    assert lemmatizer.get_all_forms('kitapları')=={'kitapları'}
    assert 'kitapları' not in lemmatizer._lemma_cache
    assert 'kitap' in lemmatizer.get_all_forms('kitapları')
    assert lemmatizer._timeout_count()==2


def test_very_long_word_does_not_hit_analyzer_or_cache():
    class Backend:
        def analyze(self, text): raise AssertionError('must not analyze')
    lemma=app.TurkishLemmatizer();lemma._analyzer=Backend();lemma._available=True
    word='ş'*129
    assert lemma.get_stem(word)==word and lemma.get_all_forms(word)=={word}
    assert word not in lemma._cache and word not in lemma._lemma_cache


def test_cached_phonetic_attributes_are_isolated():
    first=z.calculate_phonetic_attributes('acak')
    expected=first.copy()
    first.add(z.PhoneticAttribute.CannotTerminate)
    assert z.calculate_phonetic_attributes('acak') == expected
    assert z.calculate_phonetic_attributes('acak') is not first


def test_repeated_verb_analysis_does_not_mutate_stems_or_cache():
    analyzer=z.MorphAnalyzer()
    for word in ('sağlayacak', 'yapacak', 'kitabı', 'düşüncelerimizden'):
        first=analyzer.analyze_word(word)
        assert first and first[0] and first[0][0].lemma != 'Unk'
        assert all(analyzer.analyze_word(word)==first for _ in range(5))
        assert analyzer.analyze(word)==first

def test_external_flat_parse_list_compatibility():
    from collections import namedtuple

    Parse = namedtuple("Parse", "word lemma pos morphemes formatted")

    class ExternalFlat:
        def analyze_word(self, word):
            return [
                Parse(word, "kitap", "Noun", ["Noun"], "[kitap:Noun] kitap:Noun+A3sg"),
                Parse(word, "Kitap", "Noun", ["Noun"], "[Kitap:Noun,Prop] Kitap:Noun+A3sg"),
            ]

    lemmatizer = app.TurkishLemmatizer()
    lemmatizer._analyzer = ExternalFlat()
    lemmatizer._available = True
    assert lemmatizer.get_stem("kitabı") == "kitap"
    assert lemmatizer._suffix_fallback("kitabı") != "kitap"
    assert "kitap" in lemmatizer.get_all_forms("kitabı")


def test_zeyrek_resources_dir_finds_packaged_fallback(tmp_path):
    kaynak = tmp_path / "zeyrek" / "resources"
    (kaynak / "tr").mkdir(parents=True)
    (kaynak / "tr" / "master-dictionary.dict").write_text("x", encoding="utf-8")
    assert z._zeyrek_resources_dir(tmp_path) == kaynak

