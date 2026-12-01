"""aday-44 pinleri: süreç-ayrık embedding (SurecEmbedding) + kimlik-birliği.

Sahte-çocuk protokol testleri hermetiktir (model gerektirmez); gerçek-çocuk
testi model açılamazsa atlanır. Kaynak-pin'leri entegrasyon yerlerini sabitler.
"""
import base64
import hashlib
import subprocess
import sys
import numpy as np
import pytest

import pdf_chat_app_v44 as app
import pdfchat_embed_islem as ei
from pdfchat_embed_islem import SurecEmbedding, SurecMusteriHatasi
from pdfchat_models import MODEL_NAME

FAKE = r'''
import base64, hashlib, json, os, sys
import numpy as np
argv = sys.argv[1:]
cokme = "--cokme" in argv
yarim = "--yarim" in argv
isaret = argv[argv.index("--isaret") + 1] if "--isaret" in argv else None
sys.stdout = sys.stderr


def yaz(o):
    os.write(1, (json.dumps(o) + "\n").encode())


def vek(metin):
    h = hashlib.sha256(metin.encode("utf-8")).digest()
    return np.array([b / 255.0 for b in h[:4]], dtype="<f4")


for satir in sys.stdin.buffer:
    istek = json.loads(satir)
    op = istek.get("op")
    if op == "hello":
        yaz({"ok": True, "model_dir": "/tmp", "model_file": "yok.onnx",
             "model_name": "fake", "tokenizer": None})
    elif op == "embed":
        if cokme and isaret and not os.path.exists(isaret):
            open(isaret, "w").close()
            os._exit(9)
        matris = np.stack([vek(t) for t in istek["texts"]]).astype("<f4")
        if yarim:
            ilk = matris[:2]
            yaz({"ok": True, "adet": ilk.shape[0], "boyut": 4,
                 "b64": base64.b64encode(ilk.tobytes()).decode(), "son": False})
            os._exit(9)
        yaz({"ok": True, "adet": matris.shape[0], "boyut": 4,
             "b64": base64.b64encode(matris.tobytes()).decode(), "son": True})
    elif op == "identity":
        yaz({"ok": True, "kimlik": ["f" * 64, 4]})
    elif op == "bye":
        break
'''


def _fake_komut(*ek: str) -> list[str]:
    return [sys.executable, "-c", FAKE, *ek]


def _beklenen(metin: str) -> np.ndarray:
    h = hashlib.sha256(metin.encode("utf-8")).digest()
    return np.array([b / 255.0 for b in h[:4]], dtype="<f4")


# ── protokol: sıra/değer/yeniden-başlatma/düşme ──────────────────────

def test_surec_embed_sira_ve_degerler():
    m = SurecEmbedding(komut=_fake_komut())
    try:
        metinler = ["bir", "iki", "üç", "dört", "beş"]
        vektorler = list(m.embed(metinler, batch_size=2))
        assert len(vektorler) == 5
        for metin, vektor in zip(metinler, vektorler):
            assert vektor.dtype == np.float32
            np.testing.assert_array_equal(vektor, _beklenen(metin))
        assert m.model_name == MODEL_NAME
        assert m.model.tokenizer is None          # sahte tokenizer göndermedi
        assert m.model._model_dir == __import__("pathlib").Path("/tmp")
    finally:
        m.kapat_sureci()


def test_surec_cokmede_bir_kez_yeniden_baslatir(tmp_path):
    isaret = tmp_path / "coktu"
    m = SurecEmbedding(komut=_fake_komut("--cokme", "--isaret", str(isaret)))
    try:
        ilk_pid = m._surec.pid
        vektorler = list(m.embed(["a", "b"], batch_size=2))
        np.testing.assert_array_equal(vektorler[0], _beklenen("a"))
        assert m._surec.pid != ilk_pid            # çocuk gerçekten değişti
    finally:
        m.kapat_sureci()


def test_surec_yarim_teslimde_tekrar_etmez(tmp_path):
    m = SurecEmbedding(komut=_fake_komut("--yarim"))
    try:
        ureten = m.embed(["a", "b", "c", "d"], batch_size=4)
        ilk = next(ureten)                        # ilk grup teslim edildi
        np.testing.assert_array_equal(ilk, _beklenen("a"))
        with pytest.raises(SurecMusteriHatasi):
            list(ureten)                          # kalan vektörler TEKRARLANMAZ
    finally:
        m.kapat_sureci()


def test_surec_acilamazsa_seffaf_yerel_duser(monkeypatch):
    cagri = {"n": 0}

    def _sahte_yerel(self):
        cagri["n"] += 1

        class _Motor:
            model = "sahte-iç-motor"

            @staticmethod
            def embed(documents, *a, **k):
                yield np.ones(4, dtype=np.float32)
        return _Motor()

    monkeypatch.setattr(SurecEmbedding, "_yerel_motor_olustur", _sahte_yerel)
    m = SurecEmbedding(komut=[sys.executable, "-c", "import sys; sys.exit(3)"])
    try:
        assert cagri["n"] == 1
        assert m._yerel is not None
        assert m.model == "sahte-iç-motor"        # kabuk değil, gerçek motor
        cikti = list(m.embed(["x"]))
        assert len(cikti) == 1 and np.array_equal(cikti[0], np.ones(4, dtype=np.float32))
    finally:
        m.kapat_sureci()


def test_kapat_idempotent_ve_del_guvenli():
    uyku = ("import json, os, sys\n"
            "sys.stdout = sys.stderr\n"
            "def yaz(o): os.write(1, (json.dumps(o) + \"\\n\").encode())\n"
            "for satir in sys.stdin.buffer:\n"
            "    istek = json.loads(satir)\n"
            "    if istek.get('op') == 'hello':\n"
            "        yaz({'ok': True, 'model_dir': '/tmp', 'model_file': 'y',\n"
            "             'model_name': 'f', 'tokenizer': None})\n")
    m = SurecEmbedding(komut=[sys.executable, "-c", uyku])
    pid = m._surec.pid
    m.kapat_sureci()
    assert m._surec is None
    assert m._surec is None                       # ikinci çağrı
    m.kapat_sureci()
    del m                                          # __del__ istisna fırlatmaz


def test_havuz_entegrasyonu_sahte_cocukla(monkeypatch):
    # havuz yolu komut veremez (anahtar-değerleri basit tipler) — varsayılan
    # komut üreticisi sahte çocuğa yönlendirilir; anahtar/değer akışı gerçek.
    monkeypatch.setattr(ei, "_varsayilan_komut", lambda t: _fake_komut())
    from pdfchat_embedding_pool import acquire_embedding
    from pdfchat_semantic_compat import embedding_identity
    tanim = lambda m: embedding_identity(m, recipe_source="aday44-sahte")
    kwargs = {"threads": None, "recipe_source": "aday44-sahte"}
    h1, k1 = acquire_embedding(SurecEmbedding, kwargs, tanim)
    try:
        h2, k2 = acquire_embedding(SurecEmbedding, kwargs, tanim)
        assert h1 is h2                            # tek çocuk paylaşılıyor
        assert k1 == ("f" * 64, 4)                 # kimlik çocuktan geldi
        vektorler = list(h1.embed(["p"], batch_size=1))
        np.testing.assert_array_equal(vektorler[0], _beklenen("p"))
    finally:
        h1._engine.kapat_sureci()


def test_gercek_kimlik_yerel_ile_birebir(monkeypatch):
    """Önbellek-uyumu pini: surec kimliği == yerel kimliği (aynı özet).

    Sıralı koşar (aynı anda tek model — kısıtlı-RAM ortamları için) ve
    indirmeyi yasaklar: model yoksa hızlıca atlanır.
    """
    import gc
    import warnings as _w
    monkeypatch.setenv("PDFCHAT_AUTO_DOWNLOAD", "0")
    from pdfchat_models import fastembed_kwargs
    from pdfchat_semantic_compat import embedding_identity
    try:
        with _w.catch_warnings():
            _w.simplefilter("ignore", UserWarning)
            from fastembed import TextEmbedding
            yerel = TextEmbedding(**fastembed_kwargs(threads=2))
        yerel_k = embedding_identity(yerel, recipe_source="aday44-eslik")
        del yerel
        gc.collect()
        surec = SurecEmbedding(threads=2)
        try:
            surec_k = surec.kimlik(recipe_source="aday44-eslik")
        finally:
            surec.kapat_sureci()
    except Exception:
        pytest.skip("FastEmbed modeli bu ortamda çevrimdışı açılamadı")
    assert surec_k == yerel_k


# ── kaynak-pin'leri ──────────────────────────────────────────────────

def test_entegrasyon_kaynak_pinleri():
    import inspect
    src = inspect.getsource(app)
    # iki acquisition dalı
    assert src.count('acquire_embedding(\n                        _SurecEmbedding') == 1
    assert '"recipe_source": "arama-lazy"' in src
    assert src.count("_surec_embedding_aktif()") >= 3   # tanım + init + lazy
    # unload: çocuk deterministik sonlandırılıyor
    assert "getattr(_motor, 'kapat_sureci', None)" in src
    import pdfchat_semantic_compat as _compat
    compat = inspect.getsource(_compat)
    assert "isinstance(motor, SurecEmbedding)" in compat
    islem = inspect.getsource(ei)
    assert "@atexit.register" in islem
    assert 'os.environ.get("PDFCHAT_EMBED_ISLEM"' in islem or \
           'os.environ.get("PDFCHAT_EMBED_ISLEM"' in src


def test_env_anahtari():
    assert app._surec_embedding_aktif() is True     # varsayılan süreç
    monkey_defaults = {"PDFCHAT_EMBED_ISLEM": "yerel"}
    import os
    eski = os.environ.get("PDFCHAT_EMBED_ISLEM")
    try:
        os.environ["PDFCHAT_EMBED_ISLEM"] = "yerel"
        assert app._surec_embedding_aktif() is False
        os.environ["PDFCHAT_EMBED_ISLEM"] = "YEREL"  # büyük-küçük duyarsız
        assert app._surec_embedding_aktif() is False
    finally:
        if eski is None:
            os.environ.pop("PDFCHAT_EMBED_ISLEM", None)
        else:
            os.environ["PDFCHAT_EMBED_ISLEM"] = eski
