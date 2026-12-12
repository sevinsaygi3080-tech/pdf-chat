"""aday-150: açış hızı + rozet.

Hız: _process_single_pdf yapısal hazırlığı YOLDA yapmaz; ham metni anında yayınlar,
hazırlık _refine_pdf_text_background ile arka planda tek kez çalışır.
Rozet: açılışta tb_yalniz_rozet boş kalmaz.
"""

import pathlib
import time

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
def test_150_rozet_acilista_bos_degil(unwrap):
    metin = unwrap.tb_yalniz_rozet.cget("text")
    assert metin.strip() != ""
    if v44._yalniz_yerel_aktif():
        assert metin == "🛡 yalnız-yerel"
    else:
        assert metin.startswith("☁ ")


@GUI
def test_150_yapısal_hazırlık_yolda_yapilmaz(unwrap, monkeypatch):
    """_process_single_pdf ham metni yayınlar; hazırlık yalnız arkada koşar."""
    hazir_arka = []
    macs = []
    info = {"path": None, "text": None, "pages": 2}

    def sahte_okuma(yol):
        macs.append(("oku", time.monotonic()))
        return "ham metin bir\n\fham metin iki", 2

    def sahte_pdf_ready(yol, *a, **_k):
        macs.append(("hazir", time.monotonic()))
        # iscten_after üzerinden gelen gerçek çağrıyı yakala: (path, text, pages, words,...)
        info.update(path=yol, text=(a[0] if a else _k.get("text")))
        # gercek _pdf_ready'i cagirma (monkeypatch ustunde); kayit dogrulamasini info ile yap

    def sahte_thread(_hedef=None, **_anahtar):
        macs.append(("thread", time.monotonic()))
        hedef = _anahtar.get("target", _hedef)
        if hedef is not None:
            hazir_arka.append(hedef)

    monkeypatch.setattr(unwrap, "_check_pdf_size_or_warn", lambda *_a: True)
    monkeypatch.setattr(unwrap, "_check_pdf_pages_or_warn", lambda *_a: True)
    monkeypatch.setattr(unwrap, "_prepare_structured_pdf_text",
                        staticmethod(lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("yolda hazirlik"))))
    monkeypatch.setattr(unwrap, "_start_document_indexes", lambda *_a: None)
    monkeypatch.setattr(v44, "read_pdf_cached", sahte_okuma)
    monkeypatch.setattr(v44, "thread_tracker", type("T", (), {"start": staticmethod(sahte_thread)})())
    monkeypatch.setattr(unwrap, "_pdf_ready", sahte_pdf_ready)
    monkeypatch.setattr(unwrap, "_copy_pdf_to_user_dir", lambda p: p + ".user")
    monkeypatch.setattr(unwrap, "_show_prog_indeterminate", lambda *a: macs.append(("prog", a[0] if a else "")))
    monkeypatch.setattr(unwrap, "_hide_prog", lambda: None)
    # Hash'leri hızlı sahteyle değiştir (gerçek dosyaya dokunma).
    class _D(bytes):
        def hex(self):
            return super().hex()
    monkeypatch.setattr("pdfchat_extraction_audit._hash_pdf",
                        lambda p, _c, _e=None: (object(), _D(b"\x01" * 32)))
    unwrap._loading_cancelled = False
    # iscten_after senkron: test main thread'de after kuyruğu beklemesin.
    monkeypatch.setattr(v44, "iscten_after", lambda _app, _ms, fn, *a: fn(*a))
    monkeypatch.setattr(v44, "_needs_page_ocr", lambda *_a: False)

    unwrap._process_single_pdf("ornek.pdf")
    unwrap.update()

    assert info["text"] == "ham metin bir\n\fham metin iki"
    assert info["path"] == "ornek.pdf.user"
    assert any(str(h) == "_refine_pdf_text_background" or getattr(h, "__name__", "") == "_refine_pdf_text_background"
               for h in hazir_arka)
    prog = [m for m in macs if m[0] == "prog"]
    assert prog and "Sayfalar okundu" in str(prog[-1][1])
