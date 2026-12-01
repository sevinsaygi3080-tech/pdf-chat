"""aday-90s: ölü-kod temizliği (DIŞ-ANALİZ-12 "Ölü-adlar-(üretim)" listesi).

Kural-zinciri (kullanıcı): silmeden-önce (1) tests-araması ŞART, (2) def-
silme-öncesi-kullanım-ağacı (aday-61), (3) end_lineno-çapası (aday-62a).
AST-kanıt-taraması (2026-11-17, src/*.py-geneli): 16 ad SIFIR-NameRef +
SIFIR-test-referansı → silindi (v44: 8, merged: 8; `random` importu da
yalnız-exponential_backoff-kullandığı-gitti).
**SAKLananlar-kanıtla (analiz-iddiası-BAYATTI):**
- RerankerManager: get_reranker_manager-L2108-canlı-arama-zinciri (A9-
  reranking). _VectorDiskCache: SemanticSearchEngine-L1866-canlı-atama
  (SemanticSearchEngine test-kırıcı-üç-isimden-AYRILDI → transitif-canlı).
- _parse_ollama_native_stream_line/_parse_ollama_native_response: aday-90m
  ana-uç native /api/chat kararıyla CANLI (test_aday90m de referanslı) —
  eski "çağrısız" iddiası 90m-öncesi-kalıntısı.
**Hâlâ-yama-YOK (bilinçli):** SemanticSearchEngine/load_pdf_session/
_groq_server_size_limit (test-kırıcı-üç-isim); overlap_pages/max_chunks/
early_exit (yalnız-config alanı).
"""
import ast
import pathlib

import pytest

merged = pytest.importorskip("merged_auxiliary_modules")
app = pytest.importorskip("pdf_chat_app_v44")

KOK = pathlib.Path(__file__).resolve().parents[1]
V44 = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
MERGED = (KOK / "src" / "merged_auxiliary_modules.py").read_text(encoding="utf-8")

SILINEN_V44 = ["np_array_to_list", "get_cache_stats", "_check_gguf_model_exists",
               "is_table_line", "is_separator_line", "_table_preference_from_messages",
               "exponential_backoff", "get_all_sessions_for_pdf"]
SILINEN_MERGED = ["get_multi_format_processor", "update_file_dialog_compatibility",
                  "check_available_ram_gb", "epub_to_document", "_document_to_toml_manual",
                  "_simple_toml_parse", "extract_pdf_tables", "tables_to_context_text"]


def _def_yok(kaynak: str, ad: str) -> None:
    assert f"def {ad}(" not in kaynak and f"class {ad}" not in kaynak, ad


def _def_var(kaynak: str, ad: str) -> None:
    assert (f"def {ad}(" in kaynak) or (f"class {ad}" in kaynak), ad


def test_90s_v44_silinenler():
    for ad in SILINEN_V44:
        _def_yok(V44, ad)


def test_90s_merged_silinenler():
    for ad in SILINEN_MERGED:
        _def_yok(MERGED, ad)


def test_90s_rastgele_importu_gitti():
    assert "\nimport random\n" not in V44  # yalnız-exponential_backoff-kullanıyordu


def test_90s_saklananlar_canli():
    _def_var(MERGED, "RerankerManager")
    _def_var(MERGED, "_VectorDiskCache")
    _def_var(MERGED, "SemanticSearchEngine")   # test-kırıcı-üç-isimden
    _def_var(V44, "_parse_ollama_native_stream_line")
    _def_var(V44, "_parse_ollama_native_response")
    # canlılık-zincirleri: reranker-araması + SemanticSearchEngine-disk-cache
    assert "get_reranker_manager()" in MERGED
    assert "_VectorDiskCache(cache_dir)" in MERGED


def test_90s_silinenler_admetodu_bilinmeyen(monkeypatch):
    """Silinen-adlar-artık-modülde-YOK (hasattr-katı-kanıtı; sample-3+3)."""
    for ad in ("np_array_to_list", "exponential_backoff", "get_cache_stats"):
        assert not hasattr(app, ad), ad
    for ad in ("epub_to_document", "check_available_ram_gb", "extract_pdf_tables"):
        assert not hasattr(merged, ad), ad
