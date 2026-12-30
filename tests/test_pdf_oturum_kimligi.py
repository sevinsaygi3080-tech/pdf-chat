"""İçerik tabanlı PDF oturum kimliği testleri.

Aynı adlı PDF'ler birbirinin geçmişini ezmemeli; taşınan/yeniden
adlandırılan PDF'nin geçmişi içerik özetiyle bulunmalı; eski ad-bazlı
oturum dosyaları güvenle taşınmalı.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pdf_chat_app_v44 as app


def _pdf(path: Path, icerik: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(icerik)
    return path


def test_ayni_adli_farkli_pdfler_ayri_gecmis_tutulur(tmp_path):
    a = _pdf(tmp_path / "a" / "kitap.pdf", b"%PDF-1.4 birinci belge")
    b = _pdf(tmp_path / "b" / "kitap.pdf", b"%PDF-1.4 ikinci belge")
    sid = "20261230_100000_aaaa1111"
    app.save_pdf_session(str(a), sid, [{"role": "user", "content": "A"}])
    app.save_pdf_session(str(b), sid, [{"role": "user", "content": "B"}])

    assert app._get_pdf_session_path(str(a)) != app._get_pdf_session_path(str(b))
    assert app.load_pdf_session(str(a), sid) == [{"role": "user", "content": "A"}]
    assert app.load_pdf_session(str(b), sid) == [{"role": "user", "content": "B"}]
    assert not (Path(app.CONFIG.PDF_SESSIONS_DIR) / "kitap.pdf.toml").exists()


def test_tasinan_pdfnin_gecmisi_icerikle_bulunur(tmp_path):
    eski = _pdf(tmp_path / "eski" / "kitap.pdf", b"%PDF-1.4 tasinan belge")
    yeni = tmp_path / "yeni" / "baska_ad.pdf"
    yeni.parent.mkdir(parents=True, exist_ok=True)
    sid = "20261230_101000_bbbb2222"
    mesaj = [{"role": "assistant", "content": "gecmis"}]
    app.save_pdf_session(str(eski), sid, mesaj)

    shutil.move(str(eski), str(yeni))

    assert app.load_pdf_session(str(yeni), sid) == mesaj


def test_eski_ad_bazli_oturum_icerik_kimligine_tasinir(tmp_path):
    pdf = _pdf(tmp_path / "legacy.pdf", b"%PDF-1.4 eski dosya")
    sid = "20261230_102000_cccc3333"
    eski = Path(app._legacy_pdf_session_path(str(pdf)))
    eski.parent.mkdir(parents=True, exist_ok=True)
    veri = {
        "_meta": {"pdf_path": str(pdf)},
        app._session_key(sid): [{"role": "user", "content": "eski mesaj"}],
    }
    app.tomli_w.dump(veri, eski.open("wb"))
    eski.with_name(eski.name + ".migrated").unlink(missing_ok=True)

    assert app.load_pdf_session(str(pdf), sid) == [
        {"role": "user", "content": "eski mesaj"}
    ]
    yeni = Path(app._get_pdf_session_path(str(pdf)))
    assert yeni.exists()
    assert not eski.exists()
    assert eski.with_name(eski.name + ".migrated").exists()
    assert app.load_pdf_session(str(pdf), sid) == [
        {"role": "user", "content": "eski mesaj"}
    ]


def test_baska_pdfnin_eski_dosyasi_tasinmaz(tmp_path):
    pdf = _pdf(tmp_path / "ortak.pdf", b"%PDF-1.4 yeni belge")
    baska = _pdf(tmp_path / "baska.pdf", b"%PDF-1.4 baska belge")
    sid = "20261230_103000_dddd4444"
    eski = Path(app._legacy_pdf_session_path(str(pdf)))
    eski.parent.mkdir(parents=True, exist_ok=True)
    veri = {
        "_meta": {"pdf_path": str(baska)},
        app._session_key(sid): [{"role": "user", "content": "yanlis belge"}],
    }
    app.tomli_w.dump(veri, eski.open("wb"))

    assert app.load_pdf_session(str(pdf), sid) is None
    assert eski.exists()
    assert not Path(app._get_pdf_session_path(str(pdf))).exists()


def test_olmayan_pdf_yol_kimligiyle_calisir(tmp_path):
    yok = str(tmp_path / "silinmis.pdf")
    sid = "20261230_104000_eeee5555"
    app.save_pdf_session(yok, sid, [{"role": "user", "content": "yol"}])
    assert Path(app._get_pdf_session_path(yok)).name.startswith("path-")
    assert app.load_pdf_session(yok, sid) == [{"role": "user", "content": "yol"}]
