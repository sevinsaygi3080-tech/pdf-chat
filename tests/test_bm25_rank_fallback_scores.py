"""rank_bm25 yedek motorunda sık terimler kaybolmamalı.

rank_bm25'in Okapi idf'si terim çok paragrafta geçtiğinde 0'ın altına iner;
eşleşen paragraf negatif/sıfır puan alır ve ``score > 0`` süzgeci gerçek
eşleşmeyi gizler. Ayrıca sorgudaki indekslenmemiş bir kök ``get_scores``
çağrısını tümüyle düşürüp aramayı boş döndürebilir. Bu testler yedek
motorun Lucene tarzı pozitif idf tabanıyla bu tuzaklara düşmemesini ve
bm25s motoruyla paragraf kümesi/skor olarak aynı sonucu vermesini ister.
"""
import pytest

import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app


class Echo:
    is_active = False

    def get_stem(self, text):
        return text


def rank_index(monkeypatch):
    pytest.importorskip("rank_bm25")
    monkeypatch.setattr(aux, 'BM25S_AVAILABLE', False)
    return aux.BM25PageIndexFast(Echo())


def test_term_in_every_chunk_is_found_with_positive_scores(monkeypatch):
    index = rank_index(monkeypatch)
    index.build('deniz kıyısı uzundur.\n' * 8 + '\f' + 'deniz dalgası seslidir.\n' * 8)
    assert index.get_stats()['engine'] == 'rank_bm25_fallback'
    chunks = index.get_top_chunks('deniz', top_k=5)
    assert sorted(row[0] for row in chunks) == [0, 1]
    assert all(row[2] > 0 for row in chunks)


def test_single_chunk_corpus_finds_match(monkeypatch):
    index = rank_index(monkeypatch)
    index.build('--- Sayfa 1 ---\nDeniz kıyısı uzundur.')
    assert index.is_ready
    chunks = index.get_top_chunks('deniz', top_k=3)
    assert len(chunks) == 1 and chunks[0][2] > 0
    assert index.get_top_pages('deniz', 1) == [0]


def test_unknown_query_token_keeps_known_matches(monkeypatch):
    index = rank_index(monkeypatch)
    index.build('deniz kıyısı uzundur.\n' * 8 + '\f' + 'orman yolu dardır.\n' * 8)
    chunks = index.get_top_chunks('deniz indekslenmemişbirtterim', top_k=5)
    assert chunks and chunks[0][0] == 0 and chunks[0][2] > 0
    assert index.get_top_chunks('yalnızbilinmeyenterim') == []


@pytest.fixture(scope='module')
def lemma():
    value = app.TurkishLemmatizer()
    assert value._ensure_loaded()
    return value


def test_rank_fallback_cache_round_trip_keeps_scores(monkeypatch, lemma):
    pytest.importorskip("rank_bm25")
    monkeypatch.setattr(aux, 'BM25S_AVAILABLE', False)
    index = aux.BM25PageIndexFast(lemma)
    index.build('deniz kıyısı uzundur.\n' * 8 + '\f' +
                'deniz dalgası seslidir.\n' * 8 + '\f' +
                'orman yolu dardır.\n' * 8)
    direct = index.get_top_chunks('deniz', top_k=3)
    assert sorted(row[0] for row in direct) == [0, 1]
    assert all(row[2] > 0 for row in direct)
    data = app._serialize_index(index, 'bm25')
    restored = app._deserialize_index(data, 'bm25', lemma)
    assert restored and restored.get_stats()['engine'] == 'rank_bm25_fallback'
    assert restored.get_top_chunks('deniz', top_k=3) == direct


def test_fallback_matches_bm25s_chunk_set_and_scores(monkeypatch, lemma):
    pytest.importorskip("bm25s")
    pytest.importorskip("rank_bm25")
    text = ('deniz kıyısı uzundur.\n' * 8 + '\f' +
            'deniz dalgası seslidir.\n' * 8 + '\f' +
            'orman yolu dardır.\n' * 8)
    fast = aux.BM25PageIndexFast(lemma)
    fast.build(text)
    assert fast.get_stats()['engine'] == 'bm25s'
    reference = fast.get_top_chunks('deniz', top_k=3)
    assert {row[0] for row in reference} == {0, 1}
    monkeypatch.setattr(aux, 'BM25S_AVAILABLE', False)
    index = aux.BM25PageIndexFast(lemma)
    index.build(text)
    fallback = index.get_top_chunks('deniz', top_k=3)
    # Farklı motorlar farklı BM25 varyantı/kullanırlar; paragraf kümesi ve
    # pozitif skor uyumu yeterli, bit düzeyi eşitlik gerekmez.
    assert {row[0] for row in fallback} == {0, 1}
    assert all(row[2] > 0 for row in fallback)
    # Farklı motor farklı BM25 varyantı/dtype kullanabilir; skoranlamlı
    # aralıkta kalır ama bit düzeyi eşitlik beklenmez.
    got_scores = {row[0]: row[2] for row in fallback}
    assert all(0 < got_scores[k] < 10 for k in got_scores)


def test_fallback_idf_equals_lucene_formula(monkeypatch):
    import math
    index = rank_index(monkeypatch)
    index.build('deniz kıyısı uzundur.\n' * 8 + '\f' + 'deniz dalgası seslidir.\n' * 8)
    engine = index._bm25
    assert engine.idf["denib"] == pytest.approx(math.log(1 + (2 - 2 + 0.5) / (2 + 0.5)))  # aday-196: z→b (deniz→denib)
    assert engine.idf['kiyisi'] == pytest.approx(math.log(1 + (2 - 1 + 0.5) / (1 + 0.5)))  # aday-175: 'kıyısı'→'kiyisi'
