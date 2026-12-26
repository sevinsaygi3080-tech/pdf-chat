"""aday-210b/210c: e5-large sorgu/parça ön eki ve model seçimi testleri.

Bu testler gerçek model yüklemesini gerektirmez (mock kullanılır). Hedef:
- `PDFCHAT_EMBEDDING_MODEL` env ile MiniLM dışındaki model seçilebilir,
- e5 ailesinde `query:` / `passage:` ön eki eklenir (fastembed 0.7.4 eklemez),
- diğer modellerde ön ek eklenmez,
- disk önbellek anahtarı modele göre ayrılır (eski e5 önbelleği geçersiz),
- gömülü MiniLM yolu yalnız varsayılan model için zorunlu.
"""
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


# ── 1. Model seçimi ──────────────────────────────────────────────────

def test_varsayilan_model_minilm():
    cikti = _calistir({}, (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_models as m; "
        "print(m.MODEL_NAME, m.fastembed_kwargs()['model_name'])"
    ))
    ad = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    assert cikti == f"{ad} {ad}"


def test_override_gomulu_minilm_yolunu_zorlamaz():
    """e5/mpnet seçildiğinde `specific_model_path` (gömülü MiniLM) yok olmalı."""
    for ad in ("intfloat/multilingual-e5-large",
               "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"):
        cikti = _calistir({"PDFCHAT_EMBEDDING_MODEL": ad}, (
            "import sys; sys.path.insert(0, 'src'); "
            "import pdfchat_models as m; "
            "k = m.fastembed_kwargs(); "
            "print(m.MODEL_NAME, k['model_name'], 'specific_model_path' in k)"
        ))
        assert cikti == f"{ad} {ad} False"


# ── 2. Ön ek davranışı ───────────────────────────────────────────────

def test_on_ek_minilm_icin_noop():
    kod = (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_yerel_anlam as ya; "
        "print(ya._model_rol_metni('merhaba', 'sorgu'), '|', "
        "ya._model_rol_metni('merhaba', 'parca'))"
    )
    assert _calistir({}, kod) == "merhaba | merhaba"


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


def test_on_ek_mpnet_icin_noop():
    kod = (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_yerel_anlam as ya; "
        "print(ya._model_rol_metni('merhaba', 'sorgu'), '|', "
        "ya._model_rol_metni('merhaba', 'parca'))"
    )
    assert _calistir(
        {"PDFCHAT_EMBEDDING_MODEL": "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"},
        kod,
    ) == "merhaba | merhaba"


# ── 3. _model_rol_metni edge case'leri ──────────────────────────────

def test_on_ek_bos_metin():
    kod = (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_yerel_anlam as ya; "
        "print(repr(ya._model_rol_metni('', 'sorgu')), '|', "
        "repr(ya._model_rol_metni('', 'parca')))"
    )
    assert _calistir({"PDFCHAT_EMBEDDING_MODEL": "intfloat/multilingual-e5-large"}, kod) == (
        "'query: ' | 'passage: '"
    )


def test_on_ek_none_metin():
    kod = (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_yerel_anlam as ya; "
        "print(repr(ya._model_rol_metni(None, 'sorgu')), '|', "
        "repr(ya._model_rol_metni(None, 'parca')))"
    )
    assert _calistir({"PDFCHAT_EMBEDDING_MODEL": "intfloat/multilingual-e5-large"}, kod) == (
        "'query: ' | 'passage: '"
    )


def test_on_ek_gecersiz_rol():
    """Bilinmeyen rol önceki davranışı korur (metin aynen döner)."""
    kod = (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_yerel_anlam as ya; "
        "print(repr(ya._model_rol_metni('merhaba', 'gecersiz_rol')))"
    )
    assert _calistir({}, kod) == "'merhaba'"


# ── 4. Disk önbellek anahtarı ────────────────────────────────────────

def test_vektor_onbellek_anahtari_modele_gore_ayrisir():
    import benchmark_anlam_semantik as bas
    import pdfchat_models as m

    eski = m.MODEL_NAME
    try:
        m.MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        a = bas._metin_anahtari("örnek cümle")
        m.MODEL_NAME = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
        b = bas._metin_anahtari("örnek cümle")
        assert a != b
        assert bas._model_adi() == m.MODEL_NAME
    finally:
        m.MODEL_NAME = eski
