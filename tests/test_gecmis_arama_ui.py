"""Geçmiş arama sonuçlarından oturum açma yardımcıları."""
from __future__ import annotations

from pathlib import Path

import pdfchat_gecmis_arama_ui as ui
from pdfchat_history_search import HistoryMatch


def _eslesme(tur: str, **kw) -> HistoryMatch:
    varsayilan = dict(
        keyword="deniz", source_kind=tur, label="tez.pdf · oturum abc",
        role="user", match_count=1, snippet="deniz", message_index=None,
        file="/tmp/session.toml", pdf_path="/docs/tez.pdf",
        session_id="session_11111111-aaaa", saved_at=None,
    )
    varsayilan.update(kw)
    return HistoryMatch(**varsayilan)


def test_eslesme_hedefi_turleri():
    assert ui.eslesme_hedefi(_eslesme("pdf")) == (
        "pdf", "/docs/tez.pdf", "11111111-aaaa")
    assert ui.eslesme_hedefi(_eslesme(
        "pdf", session_id="session_alpha_session_beta")) == (
        "pdf", "/docs/tez.pdf", "alpha_session_beta")
    assert ui.eslesme_hedefi(_eslesme("main")) == (
        "main", "/tmp/session.toml", None)
    assert ui.eslesme_hedefi(_eslesme("current")) == ("current", None, None)
    assert ui.eslesme_hedefi(_eslesme("pdf", pdf_path=None)) == (
        "pdf_file", "/tmp/session.toml", "11111111-aaaa")
    assert ui.eslesme_hedefi(None) is None


def test_secim_etiketi_ve_indeksi():
    m = _eslesme("pdf")
    etiket = ui.secim_etiketi(1, m)
    assert etiket == "1. tez.pdf · oturum abc — user"
    assert ui.secim_indeksi(etiket) == 0
    assert ui.secim_indeksi("12. başka") == 11
    assert ui.secim_indeksi("bozuk") == -1
    assert ui.secim_indeksi("") == -1


def test_secili_sonuc_oturumu_agir():
    class Secim:
        def __init__(self, deger, eslesmeler):
            self.deger = deger
            self._pdfchat_eslesmeler = eslesmeler

        def get(self):
            return self.deger

    class FakeApp:
        def __init__(self):
            self.cagri = None

        def _load_pdf_session_by_id(self, pdf_path, session_id, win):
            self.cagri = ("pdf", pdf_path, session_id, win)

        def _load_session_file(self, path, win):
            self.cagri = ("main", path, win)

    app = FakeApp()
    eslesmeler = [_eslesme("pdf"), _eslesme(
        "pdf", pdf_path="/docs/ikinci.pdf",
        session_id="session_22222222-bbbb")]
    ui.open_selected_history_match(
        app, Secim("2. ikinci — user", eslesmeler), "win")
    assert app.cagri == ("pdf", "/docs/ikinci.pdf", "22222222-bbbb", "win")
    assert ui.eslesme_hedefi(eslesmeler[1]) == (
        "pdf", "/docs/ikinci.pdf", "22222222-bbbb")

    ui.open_selected_history_match(
        app, Secim("1. dosya — user", [_eslesme("main")]), "win")
    assert app.cagri == ("main", "/tmp/session.toml", "win")


def test_arama_pencere_secim_arayuzu_kaynak_pinleri():
    kaynak = Path(ui.__file__).read_text(encoding="utf-8")
    assert "CTkOptionMenu" in kaynak
    assert "open_selected_history_match" in kaynak
    assert "_open_selected_history_match" in kaynak
