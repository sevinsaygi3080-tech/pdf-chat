"""aday-212: gömme sözleşmesi canary'si.

Geçmişteki iki sessiz hata sınıfını CI'da yakalar:
1. e5-large seçildiğinde `query:`/`passage:` ön eki bir `.embed(...)` yolunda
   unutulursa sonuçlar hatasız ama yanlış/boyutsuz döner (aday-210b/c).
2. `_model_rol_metni` mantığı değişirse eski vektör önbelleği geçersiz olur;
   `SEMANTIC_BUILD_RECIPE` bump'ı unutulmamalı.

Ayrıca çalışma ortamındaki `fastembed` sürümünü ölçülmüş tabana (0.10.1,
mean-pooling davranışı) sabitler: sürüm kayarsa CI kırmızı olur ve ölçüm
tabanı yeniden doğrulanır. Gerçek model yüklemez; AST + kaynak kodu denetimidir.
"""
from __future__ import annotations

import ast
import hashlib
import inspect
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# (dosya, kapsayan fonksiyon, oluşum sırası) → ön ekli mi?
# Ön ekli yollar `_model_rol_metni` çağırır; öneksiz yollar ya MiniLM'e sabit
# (SemanticSearchEngine / SemanticIntentResolver), ya boyut-probesi, ya da
# yukarı katmanda ön eki uygulanmış ham geçiş (embedding_pool / embed_islem).
_BEKLETILEN_CAGRI_YERLERI: dict[tuple[str, str, int], bool] = {
    ("pdf_chat_app_v44.py", "build", 1): True,
    ("pdf_chat_app_v44.py", "search_detailed", 1): True,
    ("pdfchat_yerel_anlam.py", "_vektorle", 1): False,  # çağıran önekler
    ("pdfchat_semantic_compat.py", "_embedding_identity", 1): False,  # probe
    ("pdfchat_models.py", "ensure_fastembed", 1): False,  # probe
    ("pdfchat_models.py", "ensure_fastembed", 2): False,  # probe
    ("pdfchat_embedding_pool.py", "embed", 1): False,  # geçiş
    ("pdfchat_embed_islem.py", "embed", 1): False,  # geçiş
    ("pdfchat_embed_islem.py", "kos", 1): False,  # alt-süreç geçişi
    ("merged_auxiliary_modules.py", "build_index", 1): False,  # MiniLM
    ("merged_auxiliary_modules.py", "semantic_search", 1): False,  # MiniLM
    ("merged_auxiliary_modules.py", "_ensure_loaded", 1): False,  # MiniLM şablon
    ("merged_auxiliary_modules.py", "resolve", 1): False,  # MiniLM sorgu
}

_MODEL_ROL_METNI_HASH = "bc56b87cb1d00456"  # _model_rol_metni kaynak kodu SHA-256[:16]
_RECIPE_ETIKETI = "e5-prefix-v1"


def _uretim_embed_yerleri() -> dict[tuple[str, str, int], bool]:
    bulunan: dict[tuple[str, str, int], bool] = {}
    for yol in sorted((ROOT / "src").glob("*.py")):
        kaynak = yol.read_text(encoding="utf-8")
        agac = ast.parse(kaynak)
        for dugum in ast.walk(agac):
            if not isinstance(dugum, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for alt in ast.walk(dugum):
                if (isinstance(alt, ast.Call)
                        and isinstance(alt.func, ast.Attribute)
                        and alt.func.attr == "embed"):
                    anahtar = (yol.name, dugum.name, 1)
                    n = 1
                    while anahtar in bulunan:
                        n += 1
                        anahtar = (yol.name, dugum.name, n)
                    parca = ast.get_source_segment(kaynak, alt) or ""
                    bulunan[anahtar] = "_model_rol_metni" in parca
    return bulunan


def test_uretim_embed_cagri_yerleri_pinli():
    """Yeni/yeniden düzenlenen `.embed(...)` yolu onaysız geçemez."""
    assert _uretim_embed_yerleri() == _BEKLETILEN_CAGRI_YERLERI


def test_model_rol_metni_degisimi_recipe_bumpi_zorunlu():
    import pdfchat_semantic_compat as sc
    import pdfchat_yerel_anlam as ya

    hash_ = hashlib.sha256(inspect.getsource(ya._model_rol_metni).encode()).hexdigest()[:16]
    assert hash_ == _MODEL_ROL_METNI_HASH, (
        "_model_rol_metni değişti: SEMANTIC_BUILD_RECIPE bump'ı ve bu pin güncellemesi gerekli")
    assert _RECIPE_ETIKETI in sc.SEMANTIC_BUILD_RECIPE


def test_fastembed_surum_pini():
    """Ölçülmüş mean-pooling davranışı (0.10.1) ortamda korunmalı.

    `requirements.txt` derlenmiş artefaktların kaynak pininde olduğundan orada
    sürüm değiştirmek yeniden derleme zorunlu kılar; bu canary kurulu sürümü
    denetleyerek aynı korumayı derleme olmadan sağlar.
    """
    from importlib.metadata import PackageNotFoundError, version
    try:
        kurulu = version("fastembed")
    except PackageNotFoundError:
        return  # fastembed opsiyonel; yoksa denetim bağlam dışı
    assert kurulu == "0.10.1", (
        f"fastembed {kurulu} — ölçülmüş taban 0.10.1 (mean pooling); "
        "gömme özdeşliği/benchmark yeniden doğrulanmalı")


def test_subprocess_on_ek_sozlesmesi_e5():
    """e5 seçiliyken v44 ön-ek yardımcısı gerçekten `query:`/`passage:` üretir."""
    kod = (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_yerel_anlam as ya; "
        "print(ya._model_rol_metni('x', 'sorgu'), ya._model_rol_metni('x', 'parca'))"
    )
    env = {"PDFCHAT_EMBEDDING_MODEL": "intfloat/multilingual-e5-large"}
    import os
    ortam = os.environ.copy()
    ortam.update(env)
    son = subprocess.run([sys.executable, "-c", kod], capture_output=True,
                         text=True, env=ortam, cwd=str(ROOT), check=True)
    assert son.stdout.strip() == "query: x passage: x"
