import benchmark_synthetic_qa as benchmark


def test_synthetic_grounding_benchmark_is_offline_and_deterministic(monkeypatch):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("benchmark must not load a model or call a provider")

    monkeypatch.setattr(benchmark.app._lemmatizer, "_ensure_loaded", forbidden)
    monkeypatch.setattr(benchmark.app, "_call_economic_summary_once", forbidden)

    first = benchmark.run_benchmark()
    second = benchmark.run_benchmark()

    assert first["pages"] == 69
    assert first["cases"] == 24
    assert first["overall"] == second["overall"]
    assert first["by_kind"] == second["by_kind"]
    assert first["by_kind"]["ocr"]["count"] == 2
    assert first["by_kind"]["table"]["count"] == 2
    assert first["overall"]["page_source_pair_at_5"] == 1.0
