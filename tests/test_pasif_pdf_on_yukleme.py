"""Oturumdan geri yüklenen pasif PDF'lerin arka plan ön yüklemesi."""
from __future__ import annotations

import pytest

app = pytest.importorskip("pdf_chat_app_v44")


def test_restore_pasif_pdfler_icin_arka_plan_isi_baslatir(monkeypatch):
    baslatilan: list[dict] = []
    monkeypatch.setattr(app.thread_tracker, "start", lambda **kwargs: baslatilan.append(kwargs))

    class Window:
        def __init__(self):
            self.pdfs = {}
            self.eklenen = []
            self.aktif = None

        def _resolve_active_pdf_target(self, active_path, paths):
            return active_path if active_path in paths else (paths[0] if paths else "")

        def _add_pdf_widget(self, path):
            self.eklenen.append(path)

        def _cache_active_pdf(self, path, bildir=True, indeksle=True, pasif_iptal=None):
            self.pdfs[path] = {"text": "etkin"}

        def _hide_prog(self):
            pass

        def _set_active_pdf(self, path, **kwargs):
            self.aktif = path

        def _restore_history(self, *args, **kwargs):
            pass

        def _baslangic_uyarilarini_goster(self, **kwargs):
            pass

        def _pasif_pdfleri_on_yukle(self, paths):
            pass

    w = Window()
    loaded = [
        ("/a.pdf", None, 0, []),
        ("/b.pdf", None, 0, []),
        ("/c.pdf", None, 0, []),
    ]

    app.App._apply_restored_pdfs(w, loaded, "/a.pdf", {}, "s1")

    assert w.aktif == "/a.pdf"
    assert len(baslatilan) == 1
    assert baslatilan[0]["name"] == "passive_pdf_preloader"
    assert baslatilan[0]["target"].__name__ == "_pasif_pdfleri_on_yukle"
    assert baslatilan[0]["args"][0] == ["/b.pdf", "/c.pdf"]
    assert hasattr(baslatilan[0]["args"][1], "is_set")


def test_pasif_on_yukleme_hatali_belgeye_ragmen_devam_eder():
    cagrilar: list[tuple[str, bool, bool]] = []

    class Window:
        _shutting_down = False
        _loading_cancelled = False

        def _cache_active_pdf(self, path, bildir=True, indeksle=True, pasif_iptal=None):
            cagrilar.append((path, bildir, indeksle))
            if path == "/bozuk.pdf":
                raise RuntimeError("okunamadı")

    app.App._pasif_pdfleri_on_yukle(Window(), ["/a.pdf", "/bozuk.pdf", "/b.pdf"])

    assert cagrilar == [
        ("/a.pdf", False, False),
        ("/bozuk.pdf", False, False),
        ("/b.pdf", False, False),
    ]


def test_cache_active_pdf_yuklu_belgeyi_yeniden_okumaz(monkeypatch):
    okumalar: list[str] = []
    monkeypatch.setattr(
        app,
        "read_pdf_cached",
        lambda path: (okumalar.append(path) or ("yeni", 1)),
    )

    class Window:
        def __init__(self):
            self.pdfs = {"/a.pdf": {"text": "zaten yüklü"}}
            self.indeksler = []

        def _start_restored_indexes(self, *args):
            self.indeksler.append(args)

    w = Window()
    app.App._cache_active_pdf(w, "/a.pdf")

    assert okumalar == []
    assert w.indeksler == []
    assert w.pdfs["/a.pdf"]["text"] == "zaten yüklü"


def test_pasif_on_yukleme_iptal_edilirse_kaydetmez(monkeypatch):
    import threading

    iptal = threading.Event()

    def oku(_path):
        iptal.set()
        return ("metin", 1)

    monkeypatch.setattr(app, "read_pdf_cached", oku)

    class Window:
        def __init__(self):
            self.pdfs = {}
            self._shutting_down = False
            self._pasif_yukleme_iptali = iptal
            self._pasif_bekleyen_yollar = {"/a.pdf"}
            self.indeksler = []

        def _start_restored_indexes(self, *args):
            self.indeksler.append(args)

    w = Window()
    app.App._cache_active_pdf(
        w,
        "/a.pdf",
        bildir=False,
        indeksle=False,
        pasif_iptal=iptal,
    )

    assert w.pdfs == {}
    assert w.indeksler == []


def test_pasif_on_yukleme_belge_kaldirilirsa_geri_donmez(monkeypatch):
    import threading

    iptal = threading.Event()

    class Window:
        def __init__(self):
            self.pdfs = {}
            self._shutting_down = False
            self._pasif_yukleme_iptali = iptal
            self._pasif_bekleyen_yollar = {"/a.pdf"}
            self.indeksler = []

        def _start_restored_indexes(self, *args):
            self.indeksler.append(args)

    w = Window()

    def oku(path):
        w._pasif_bekleyen_yollar.discard(path)
        return ("metin", 1)

    monkeypatch.setattr(app, "read_pdf_cached", oku)
    app.App._cache_active_pdf(
        w,
        "/a.pdf",
        bildir=False,
        indeksle=False,
        pasif_iptal=iptal,
    )

    assert w.pdfs == {}
    assert w.indeksler == []


def test_pasif_cache_ham_kayit_olusturur_index_baslatmaz(monkeypatch):
    monkeypatch.setattr(app, "read_pdf_cached", lambda _path: ("--- Sayfa 1 ---\nmetin", 1))

    class Window:
        def __init__(self):
            self.pdfs = {}
            self._shutting_down = False
            self._pasif_yukleme_iptali = None
            self._pasif_bekleyen_yollar = {"/a.pdf"}
            self.indeksler = []

        def _start_restored_indexes(self, *args):
            self.indeksler.append(args)

    w = Window()
    app.App._cache_active_pdf(w, "/a.pdf", bildir=False, indeksle=False)

    assert w.pdfs["/a.pdf"]["_pasif_on_yukleme"] is True
    assert w.pdfs["/a.pdf"]["text"].endswith("metin")
    assert w.indeksler == []
