"""aday-210b: SemanticIndex.build/search_detailed ön eki kaynağı testi.

Gerçek model yüklemez: `pdf_chat_app_v44.py` içinde `SemanticIndex.build`
ve `search_detailed` metodlarında `_model_rol_metni` çağrısının varlığını
kaynak kod üzerinden doğrular. Ayrıca `_model_rol_metni`'nin e5/MiniLM
davranışını test eder (mock model gerekmez).
"""
import ast
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))


def _calistir(env_ek: dict, kod: str) -> str:
    env = os.environ.copy()
    env.pop("PDFCHAT_EMBEDDING_MODEL", None)
    env.update(env_ek)
    son = subprocess.run([sys.executable, "-c", kod], capture_output=True,
                         text=True, env=env, cwd=str(ROOT))
    assert son.returncode == 0, son.stderr
    return son.stdout.strip()


def test_build_segment_on_egi_kaynakta_var():
    """SemanticIndex.build'de segmentlere _model_rol_metni eklenmiş."""
    v44 = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    tree = ast.parse(v44)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "build":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
                    if sub.func.id == "_model_rol_metni":
                        return
    raise AssertionError("_model_rol_metni build metodunda yok")


def test_search_detailed_on_egi_kaynakta_var():
    """SemanticIndex.search_detailed'de sorguya _model_rol_metni eklenmiş."""
    v44 = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    tree = ast.parse(v44)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "search_detailed":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
                    if sub.func.id == "_model_rol_metni":
                        return
    raise AssertionError("_model_rol_metni search_detailed metodunda yok")


def test_on_ek_e5_icin_eklenir():
    kod = (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_yerel_anlam as ya; "
        "print(ya._model_rol_metni('merhaba', 'sorgu'), '|', "
        "ya._model_rol_metni('merhaba', 'parca'))"
    )
    assert _calistir({"PDFCHAT_EMBEDDING_MODEL": "intfloat/multilingual-e5-large"}, kod) == (
        "query: merhaba | passage: merhaba"
    )


def test_on_ek_minilm_icin_noop():
    kod = (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_yerel_anlam as ya; "
        "print(ya._model_rol_metni('merhaba', 'sorgu'), '|', "
        "ya._model_rol_metni('merhaba', 'parca'))"
    )
    assert _calistir({}, kod) == "merhaba | merhaba"
