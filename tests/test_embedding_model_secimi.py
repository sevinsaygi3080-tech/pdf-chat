"""aday-210b: Türkçe-güçlü embedding modeli env ile seçilebilirliği.

Varsayılan model (MiniLM) değişmez; `PDFCHAT_EMBEDDING_MODEL` ile e5-large
veya mpnet-base-v2 seçildiğinde:
  - gömülü MiniLM yolu asla zorlanmaz,
  - e5 ailesinde sorgu/passage önekleri uygulanır,
  - benchmark disk-önbelleği model adına göre ayrılır.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _calistir(env_ek: dict, kod: str) -> str:
    env = os.environ.copy()
    env.pop("PDFCHAT_EMBEDDING_MODEL", None)
    env.update(env_ek)
    son = subprocess.run([sys.executable, "-c", kod], capture_output=True,
                         text=True, env=env, cwd=str(ROOT))
    assert son.returncode == 0, son.stderr
    return son.stdout.strip()


def test_varsayilan_model():
    cikti = _calistir({}, (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_models as m; "
        "print(m.MODEL_NAME, m.fastembed_kwargs()['model_name'])"
    ))
    ad = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    assert cikti == f"{ad} {ad}"


def test_override_gomulu_minilm_yolunu_zorlamaz():
    for ad in ("intfloat/multilingual-e5-large",
               "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"):
        cikti = _calistir({"PDFCHAT_EMBEDDING_MODEL": ad}, (
            "import sys; sys.path.insert(0, 'src'); "
            "import pdfchat_models as m; "
            "k = m.fastembed_kwargs(); "
            "print(m.MODEL_NAME, k['model_name'], 'specific_model_path' in k)"
        ))
        assert cikti == f"{ad} {ad} False"


def test_e5_onnekleri_ve_derlem_ayristirmasi():
    kod = (
        "import sys; sys.path.insert(0, 'src'); "
        "import pdfchat_yerel_anlam as ya; "
        "print(ya._model_rol_metni('merhaba', 'sorgu'), '|', "
        "ya._model_rol_metni('merhaba', 'parca'))"
    )
    assert _calistir({}, kod) == "merhaba | merhaba"
    assert _calistir({"PDFCHAT_EMBEDDING_MODEL": "intfloat/multilingual-e5-large"}, kod) == (
        "query: merhaba | passage: merhaba"
    )
    assert _calistir(
        {"PDFCHAT_EMBEDDING_MODEL": "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"},
        kod,
    ) == "merhaba | merhaba"


def test_vektor_onbellek_anahtari_modele_gore_ayrisir():
    sys.path.insert(0, str(ROOT / "tests"))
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
