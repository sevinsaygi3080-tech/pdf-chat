"""Hybrid rank contribution: normalization, fallback and source integrity."""
import pytest
import pdf_chat_app_v44 as app


class Results:
    def __init__(self, rows):
        self.rows = rows
    def get_top_chunks(self, query, top_k):
        return self.rows
    def search_detailed(self, query, top_k):
        return self.rows


def test_rank_component_uses_normalized_reciprocal_rank_and_numeric_score():
    scores = [10, 4, 1]
    got = app._hybrid_normalized_scores(scores, True)
    rank_mid = (1 / 62 - 1 / 63) / (1 / 61 - 1 / 63)
    assert got == pytest.approx([1.0, .75 * (3 / 9) + .25 * rank_mid, 0.0])
    assert app._hybrid_normalized_scores([2 * x + 13 for x in scores], True) == pytest.approx(got)


@pytest.mark.parametrize('scores', [[], [5], [3, 3, 3]])
def test_empty_single_and_flat_lists_do_not_gain_arbitrary_order(scores):
    assert app._hybrid_normalized_scores(scores, True) == [1.0] * len(scores)


def test_single_source_falls_back_to_original_numeric_normalization():
    assert app._hybrid_normalized_scores([10, 4, 1], False) == pytest.approx([1, 1/3, 0])


def test_single_source_failure_does_not_enable_rank(monkeypatch):
    seen=[]
    original=app._hybrid_normalized_scores
    def track(scores, use_rank):
        seen.append(use_rank)
        return original(scores, use_rank)
    monkeypatch.setattr(app, '_hybrid_normalized_scores', track)
    class Broken:
        def search_detailed(self, *a, **k): raise RuntimeError('unavailable')
    result=app.ChatEngine('ollama','','test')._hybrid_smart_context(
        'soru', 300, Results([(0,0,1.,'Özgün kanıt')]), Broken())
    assert '--- Sayfa 1 ---' in result and 'Özgün kanıt' in result
    assert seen == [False,False]


def test_rank_can_promote_agreement_without_fabricating_source(monkeypatch):
    # Same genuine source ranked sixth by both retrievers, while their top
    # individual matches differ. Deliberately nonlinear artificial scores.
    scores=[1.,.7,.65,.55,.45,.391] + [0.38*(43-i)/43 for i in range(44)]
    target='KANIT_HEDEF '+('İçerik ' * 15)
    def rows(prefix):
        return [(i,72 if i==5 else i+(0 if prefix=='bm' else 100), score,
                 target if i==5 else f'{prefix}_{i} '+('Dolgu ' * 17))
                for i,score in enumerate(scores)]
    bm,sem=Results(rows('bm')),Results(rows('sem'))
    e=app.ChatEngine('ollama','','test')
    original=app._hybrid_normalized_scores
    monkeypatch.setattr(app, '_hybrid_normalized_scores', lambda x, use_rank: original(x,False))
    before=e._hybrid_smart_context('soru', 150, bm, sem)
    monkeypatch.setattr(app, '_hybrid_normalized_scores', original)
    after=e._hybrid_smart_context('soru', 150, bm, sem)
    assert 'KANIT_HEDEF' not in before
    assert 'KANIT_HEDEF' in after and '--- Sayfa 73 ---' in after
    assert len(after)<=int(150*.95)
