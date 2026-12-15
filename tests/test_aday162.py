"""aday-162: yapı numarası (commit) Hakkında ve --version'da.

En sade bicim: _build_commit() sirayla PDFCHAT_BUILD_COMMIT ortami,
yanindaki BUILD-COMMIT dosyasi ve git kisa commit'ini dener; hicbiri
gecerli degilse 'bilinmiyor' doner. surum_metni() bunu tek satira koyar.
--version GUI acmadan yazdirir. Commit bulunamazsa hicbir sey bozulmaz.
"""

import inspect
import sys

import customtkinter as ctk
import pytest

import pdf_chat_app_v44 as v44
from test_kutuphane import GUI, _kur


@pytest.fixture()
def unwrap(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    yield app
    app.destroy()


def _tum_metinler(widget):
    try:
        out = [str(widget.cget("text"))]
    except Exception:  # pencere/frame metinsiz
        out = []
    for child in widget.winfo_children():
        out.extend(_tum_metinler(child))
    return out


def test_162_ortam_commit_gecerli(monkeypatch):
    monkeypatch.setenv("PDFCHAT_BUILD_COMMIT", "0a1b2c3")
    assert v44._build_commit() == "0a1b2c3"


def test_162_gecersiz_ortam_atlanir(monkeypatch, tmp_path):
    monkeypatch.setenv("PDFCHAT_BUILD_COMMIT", "HEAD; rm -rf /")
    # Sahte kaynak: ne BUILD-COMMIT dosyasi ne git deposu var.
    # GIT_CEILING_DIRECTORIES git'in tmp_path ustune cikmasini engeller:
    # CI basetemp'i proje icinde oldugundan git -C aksi halde proje
    # deposunu bulup HEAD commit'ini alirdi (2026-12-14 tam CI kaniti).
    # Bos .git dosyasi/klasoru guvenilir bir sinir degildir: bos klasor
    # sinir kurmaz, bos dosya git'in hata vermesine dayanir.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    sahte = tmp_path / "src" / "pdf_chat_app_v44.py"
    sahte.parent.mkdir(parents=True)
    sahte.write_text("", encoding="utf-8")
    monkeypatch.setattr(v44, "__file__", str(sahte))
    assert v44._build_commit() == "bilinmiyor"


def test_162_dosyadan_okunur(monkeypatch, tmp_path):
    monkeypatch.delenv("PDFCHAT_BUILD_COMMIT", raising=False)
    sahte = tmp_path / "usr" / "src" / "pdf_chat_app_v44.py"
    sahte.parent.mkdir(parents=True)
    sahte.write_text("", encoding="utf-8")
    (sahte.parent / "BUILD-COMMIT").write_text("abc1234\n", encoding="utf-8")
    monkeypatch.setattr(v44, "__file__", str(sahte))
    assert v44._build_commit() == "abc1234"


def test_162_surum_metni_iki_bicim(monkeypatch):
    monkeypatch.setenv("PDFCHAT_BUILD_COMMIT", "abc1234")
    assert v44.surum_metni() == f"{v44.APP_VERSION} (abc1234)"
    monkeypatch.setenv("PDFCHAT_BUILD_COMMIT", "")
    monkeypatch.setattr(v44, "_build_commit", lambda: "bilinmiyor")
    assert v44.surum_metni() == v44.APP_VERSION


def test_162_version_gui_acmadan_yazar(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["pdf_chat_app_v44.py", "--version"])
    monkeypatch.setenv("PDFCHAT_BUILD_COMMIT", "abc1234")
    v44.main()  # GUI kurulmadan doner
    cikti = capsys.readouterr().out
    assert cikti.strip() == f"PDF Chat {v44.APP_VERSION} (abc1234)"


def test_162_version_denetimi_main_basinda():
    kaynak = inspect.getsource(v44.main)
    assert kaynak.index('"--version"') < kaynak.index("_tema_uygula")


@GUI
def test_162_hakkinda_penceresi_surum_ve_commit_gosterir(unwrap, monkeypatch):
    monkeypatch.setenv("PDFCHAT_BUILD_COMMIT", "abc1234")
    monkeypatch.setattr(v44, "_build_commit", lambda: "abc1234")
    unwrap._hakkinda_penceresi()
    unwrap.update()
    win = next(
        w for w in unwrap.winfo_children()
        if isinstance(w, ctk.CTkToplevel) and str(w.title()) == "Ayarlar"
    )
    metin = "\n".join(_tum_metinler(win))
    # Commit tek yerde: 'Derleme' satirinda (sürüm satirinda tekrarlanmaz).
    assert v44.APP_VERSION in metin and "Sürüm" in metin
    assert "abc1234" in metin
    assert "Derleme" in metin and "Python" in metin and "Veri klasörü" in metin


@GUI
def test_162_kenar_surum_satiri_commit_icerir(monkeypatch, tmp_path):
    monkeypatch.setattr(v44, "surum_metni", lambda: "3.12.0 (abc1234)")
    app = _kur(monkeypatch, tmp_path)
    try:
        assert "(abc1234)" in str(app.surum_lbl.cget("text"))
    finally:
        app.destroy()
