"""aday-37 pinleri: oturum-anahtarı normalizasyonu (#2/#3), sayfa-regex
've'-bağlacı (#5), join_all tek son-tarihi (#13).

Dış-rapor doğrulamasında GERÇEK çıkan bulguların yamaları; yuvarlama-seferi
testleri kullanıcı etkisini birebir pinler (tarayıcı-Yükle ham id ile arar).
"""
from __future__ import annotations

import time
import weakref
from pathlib import Path

import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app

REPO_KOK = Path(__file__).resolve().parents[1]


# ── #2: oturum-anahtarı normalizasyonu ──────────────────

def test_session_key_idempotent():
    assert app._session_key("20261111_120000_ab12cd34") == "session_20261111_120000_ab12cd34"
    assert app._session_key("session_20261111_120000_ab12cd34") == "session_20261111_120000_ab12cd34"
    assert app._session_key("") == "session_"


def test_oturum_kaydet_oku_yuvarlama_seferi(tmp_path):
    # KULLANICI ETKİSİ: okuyucu ham id ile arar — eskiden None dönüyordu.
    pdf = str(tmp_path / "kitap.pdf")
    sid = "20261111_120000_ab12cd34"
    msgs = [{"role": "user", "content": "merhaba"},
            {"role": "assistant", "content": "selam"}]
    app.save_pdf_session(pdf, sid, msgs)
    yuklu = app.load_pdf_session(pdf, sid)
    assert [{k: v for k, v in m.items() if k not in ("id", "rev")}
            for m in yuklu] == [
        {k: v for k, v in m.items() if k not in ("id", "rev")}
        for m in msgs]
    yuklu2 = app.load_pdf_session(pdf, f"session_{sid}")
    assert [m["id"] for m in yuklu2] == [m["id"] for m in yuklu]


def test_load_all_tum_pdfler_ham_id_ile_bulunur(tmp_path):
    sid = "20261111_130000_11aa22bb"
    p1, p2 = str(tmp_path / "bir.pdf"), str(tmp_path / "iki.pdf")
    app.save_pdf_session(p1, sid, [{"role": "user", "content": "1"}])
    app.save_pdf_session(p2, sid, [{"role": "user", "content": "2"}])
    hist = app.load_all_pdf_histories_for_session(sid)
    assert hist.get(p1) and hist.get(p2)


def test_delete_ham_id_ile_calisir(tmp_path):
    pdf = str(tmp_path / "sil.pdf")
    sid = "20261111_140000_deadbeef"
    app.save_pdf_session(pdf, sid, [{"role": "user", "content": "x"}])
    assert app.delete_session_from_pdf(pdf, sid) is True
    assert app.load_pdf_session(pdf, sid) is None


def test_purge_aktif_oturumu_korur_kaynak_pini():
    src = (REPO_KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert "k != _session_key(current_session_base)" in src
    assert "not k.startswith(current_session_base)" not in src


# ── #5: sayfa-regex 've' bağlacı aralık değil ───────────

def test_sayfa_regex_ve_baglaci_ayri_sayfa_olarak_cozulur():
    p = aux.PDFPageProcessor()
    assert p.extract_page_numbers("3 ve 5 sayfa") == [3, 5]      # eskiden [3,4,5]
    assert p.extract_page_numbers("3-5 sayfa") == [3, 4, 5]      # gerçek aralık
    assert p.extract_page_numbers("10 ile 20 sayfa") == list(range(10, 21))
    assert p.extract_page_numbers("sayfa 12") == [12]


# ── #13: join_all tek son-tarihi ────────────────────────

def test_join_all_tek_son_tarihi(monkeypatch):
    class SahteThread:
        def __init__(self):
            self.zaman_asimlari = []

        def is_alive(self):
            return True

        def join(self, timeout=None):
            self.zaman_asimlari.append(timeout)

    tr = app.ThreadTracker()
    sahteler = [SahteThread(), SahteThread()]
    tr._threads = [weakref.ref(t) for t in sahteler]
    zamanlar = iter([100.0, 103.0, 104.0])
    monkeypatch.setattr(app.time, "monotonic", lambda: next(zamanlar))

    joined = tr.join_all(timeout=10.0)

    assert joined == 0
    # ikinci thread de tam 10 sn değil, ortak son-tariheye kalan süreyi alır
    assert [t.zaman_asimlari for t in sahteler] == [[7.0], [6.0]]
    monkeypatch.undo()

    tr2 = app.ThreadTracker()
    tr2.start(target=lambda: time.sleep(0.05), args=())
    assert tr2.join_all(timeout=2.0) == 1
