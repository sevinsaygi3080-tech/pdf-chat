"""aday-149: tek yalnız-yerel düğmesi tek ayara bağlı; Ekle belgede görünür."""

import pathlib

import pytest

KOK = pathlib.Path(__file__).resolve().parents[1]
import pdf_chat_app_v44 as v44  # noqa: E402
from test_kutuphane import GUI, _kur  # noqa: E402


@pytest.fixture()
def unwrap(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    yield app
    app.destroy()


@GUI
def test_149_tek_dugme_ayni_degeri_gosterir(unwrap, monkeypatch):
    cfg = v44.sys_cfg
    monkeypatch.setattr(cfg, "_data", dict(cfg._data))
    monkeypatch.setattr(cfg, "_file_path", "yok.toml")
    monkeypatch.setattr(cfg, "_dirty", False)
    monkeypatch.delenv("PDFCHAT_YEREL_SENARYO", raising=False)
    monkeypatch.delenv("PDFCHAT_GIZLILIK_YALNIZ_YEREL", raising=False)
    monkeypatch.setattr(cfg, "save", lambda: True)

    unwrap.yalniz_yerel_var.set(False)
    unwrap._on_yalniz_yerel_toggle()

    assert unwrap.yalniz_yerel_var.get() is False
    assert unwrap.tb_yalniz_rozet.cget("text").startswith("☁")

    unwrap.yalniz_yerel_var.set(True)
    unwrap._on_yalniz_yerel_toggle()

    assert unwrap.yalniz_yerel_var.get() is True
    assert unwrap.tb_yalniz_rozet.cget("text") == "🛡 yalnız-yerel"
    assert "Yalnız yerel senaryo etkin" in unwrap.provider_mode_lbl.cget("text")


@GUI
def test_149_ekle_hizli_adindan_sonra_gorunur(unwrap, monkeypatch):
    """Yapısal hazırlık arkaya alınmış: _pdf_ready ham metni anında yayınlar."""
    baslangiclar = []

    def sahte_thread(_hedef=None, **_anahtar):
        baslangiclar.append(_hedef)

    monkeypatch.setattr(unwrap, "_start_document_indexes", lambda *_a: None)
    monkeypatch.setattr(v44, "thread_tracker", type("T", (), {"start": staticmethod(sahte_thread)})())
    monkeypatch.setattr(unwrap, "_process_single_pdf", lambda *_a: None)

    unwrap._pdf_ready(unwrap.active_pdf_path, "yeni metin", 1, ["yeni", "metin"])

    kayit = unwrap.pdfs[unwrap.active_pdf_path]
    assert kayit["text"] == "yeni metin"
    assert kayit["pages"] == 1


@GUI
def test_149_yapisal_metni_arka_plan_tek_sahibine_yayar(unwrap, monkeypatch):
    cagrildi = []
    monkeypatch.setattr(unwrap, "_prepare_structured_pdf_text",
                        lambda yol, metin, sayfa, _ocr=False: metin + "\n\n# Başlık")
    monkeypatch.setattr(unwrap, "_start_document_indexes",
                        lambda yol, metin: cagrildi.append((yol, metin)))
    unwrap.pdfs[unwrap.active_pdf_path]["text"] = "ham metin"

    unwrap._refine_pdf_text_background(unwrap.active_pdf_path, "ham metin", 1)
    unwrap.update()

    kayit = unwrap.pdfs[unwrap.active_pdf_path]
    assert kayit["text"] == "ham metin\n\n# Başlık"
    assert cagrildi == [(unwrap.active_pdf_path, "ham metin\n\n# Başlık")]
