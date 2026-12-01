"""The selected source text is ordered only when provenance is unambiguous."""
import types
import pytest
import pdf_chat_app_v44 as app


def index(chunks, pages=None, heading='Ana Başlık'):
    pages=pages or [0]*len(chunks)
    metadata=[{'headings':((1,1,heading),),'table_header':''} for _ in chunks]
    return types.SimpleNamespace(_chunks=chunks, _page_map=pages, _chunk_metadata=metadata)


def shown(idx, i, budget=2000):
    return app._evidence_chunk(idx, i, idx._page_map[i], idx._chunks[i], budget)


def test_already_selected_adjacent_chunks_reordered_without_misplaced_headings():
    idx=index(['Birinci kanıt','İkinci kanıt','Üçüncü kanıt'])
    ranked=[(0,shown(idx,i)) for i in (2,0,1)]
    out=app._select_ranked_evidence(ranked,2000,idx,source_contiguous=True)
    assert out.index('Birinci kanıt') < out.index('İkinci kanıt') < out.index('Üçüncü kanıt')
    assert out.count('Bölüm başlığı [Sayfa 1]: Ana Başlık') == 1
    assert '[...]' not in out and '--- Sayfa 1 ---' in out


@pytest.mark.parametrize('order', [(2,0), (0,2)])
def test_skipped_source_pieces_are_explicitly_marked_even_if_already_ordered(order):
    idx=index(['Önce gelen gerçek','Bu parça seçilmedi','Sonra gelen gerçek'])
    out=app._select_ranked_evidence([(0,shown(idx,i)) for i in order],2000,idx,source_contiguous=True)
    assert out.index('Önce gelen gerçek') < out.index('[...]') < out.index('Sonra gelen gerçek')
    assert 'Bu parça seçilmedi' not in out


def test_filtered_index_never_asserts_contiguity():
    idx=index(['Birinci','İkinci'])
    out=app._select_ranked_evidence([(0,shown(idx,1)),(0,shown(idx,0))],2000,idx)
    assert out.index('Birinci') < out.index('[...]') < out.index('İkinci')


def test_duplicate_source_text_is_ambiguous_and_preserves_rank_order():
    idx=index(['Tekrar','Biricik','Tekrar'])
    ranked=[(0,shown(idx,i)) for i in (1,0)]
    out=app._select_ranked_evidence(ranked,2000,idx,source_contiguous=True)
    assert out.index('Biricik') < out.index('Tekrar')


def test_non_monotone_source_page_map_does_not_claim_source_order():
    idx=index(['Bir','İki','Üç'],[0,1,0])
    ranked=[(0,shown(idx,2)),(0,shown(idx,0))]
    out=app._select_ranked_evidence(ranked,2000,idx,source_contiguous=True)
    assert out.index('Üç') < out.index('Bir')


def test_reorder_never_exceeds_budget_and_does_not_lose_selected_text():
    idx=index(['Önce','Arada çıkarılan metin','Sonra'])
    ranked=[(0,shown(idx,i)) for i in (2,0)]
    for budget in (100,120,150,300):
        before=app._select_ranked_evidence(ranked,budget)
        after=app._select_ranked_evidence(ranked,budget,idx,source_contiguous=True)
        assert len(after) <= int(budget*.95)
        assert ('Önce' in before) == ('Önce' in after)
        assert ('Sonra' in before) == ('Sonra' in after)
    # When the added omission marker does not fit, keep the previous order.
    tight = next(b for b in range(40, 100)
                 if 'Önce' in (app._select_ranked_evidence(ranked,b) or '')
                 and 'Sonra' in (app._select_ranked_evidence(ranked,b) or ''))
    assert app._select_ranked_evidence(ranked,tight,idx,True) == app._select_ranked_evidence(ranked,tight)


def test_raw_or_partial_evidence_is_not_reordered():
    idx=index(['önce','sonra'])
    assert app._select_ranked_evidence([(0,'sonra'),(0,'önce')],2000,idx,True).index('sonra') < \
           app._select_ranked_evidence([(0,'sonra'),(0,'önce')],2000,idx,True).index('önce')
    very_long=index(['kaynak '+ 'x'*500])
    out=app._select_ranked_evidence([(0,shown(very_long,0))],100,very_long,True)
    assert len(out)<=95 and out.startswith('\n--- Sayfa 1 ---')


def test_independent_index_ordinals_are_not_assumed_equal():
    bm=index(['bir','üç'])
    semantic=index(['bir','iki','üç'])
    ranked=[(0,shown(bm,1)),(0,shown(bm,0))]
    out=app._select_ranked_evidence(ranked,2000,semantic,True)
    assert out.index('bir') < out.index('[...]') < out.index('üç')


def test_reordering_keeps_table_header_and_real_heading_page():
    table='| Yıl | Veri |\n| --- | --- |'
    idx=types.SimpleNamespace(_chunks=['| 2024 | 7 |','| 2025 | 9 |'], _page_map=[4,4],
        _chunk_metadata=[{'headings':((1,2,'Tablo bölümü'),),'table_header':table} for _ in range(2)])
    ranked=[(4,shown(idx,1)),(4,shown(idx,0))]
    out=app._select_ranked_evidence(ranked,2000,idx,True)
    assert '--- Sayfa 5 ---' in out and 'Bölüm başlığı [Sayfa 2]: Tablo bölümü' in out
    assert out.count(table)==2 and out.index('| 2024 | 7 |') < out.index('| 2025 | 9 |')
