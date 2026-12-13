"""aday-167: açılışta tiktoken blob'u indirilmez.

Blob yoksa açılış yalnız 'yok (isteğe bağlı…)' der; ağa çıkmaz. İndirme
yalnız istekle olur: sağlık penceresindeki "Onar" veya --models.
PDFCHAT_AUTO_DOWNLOAD=1 olsa bile açılış beklemez.
"""

import pdfchat_ayna
import pdfchat_models as m
import pdf_chat_app_v44 as app


def _cevre(monkeypatch, tmp_path):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path / "sys"))
    monkeypatch.setenv("PDFCHAT_AUTO_DOWNLOAD", "1")
    def yasak(*a, **k):
        raise AssertionError("açılış ağa çıkmamalı")
    monkeypatch.setattr(pdfchat_ayna, "pinli_indir", yasak)
    return tmp_path / "sys" / "tiktoken_cache"


def test_167_blob_yoksa_acilis_indirmez(monkeypatch, tmp_path):
    hedef = _cevre(monkeypatch, tmp_path)
    p = app.SystemDataPreloader()
    p._check_tiktoken_blob()
    assert p.results["tiktoken blob"].startswith("yok")
    assert not hedef.exists()  # indirme denendi mi diye klasör bile açılmadı


def test_167_blob_varsa_yuklu_der_ve_ag_yok(monkeypatch, tmp_path):
    hedef = _cevre(monkeypatch, tmp_path)
    hedef.mkdir(parents=True)
    (hedef / m.TIKTOKEN_BLOB).write_bytes(b"blob")
    p = app.SystemDataPreloader()
    p._check_tiktoken_blob()
    assert p.results["tiktoken blob"] == "yüklü"


def test_167_istemli_indirme_hala_calisir(monkeypatch, tmp_path):
    """Onar/--models yolu ağ indirmesini kullanmaya devam eder."""
    cagrildi = []
    _cevre(monkeypatch, tmp_path)
    monkeypatch.setattr(pdfchat_ayna, "pinli_indir",
                        lambda hedef, *a, **k: (cagrildi.append(hedef), hedef.write_bytes(b"x")))
    assert m.ensure_tiktoken_blob(True) == "indirildi"
    assert len(cagrildi) == 1
