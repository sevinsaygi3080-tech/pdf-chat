"""artefakt_ortak.py: git çağrısı, meta okuma, paket yolu."""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
ORTAK_MODUL = KOK / "scripts" / "artefakt_ortak.py"


@pytest.fixture(scope="module")
def ortak_mod():
    scripts = str(KOK / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    spec = importlib.util.spec_from_file_location("artefakt_ortak", ORTAK_MODUL)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_meta_ham_oku_gecerli_ve_hatali_dosya(ortak_mod, tmp_path):
    """Geçerli TOML sözlük döner; bozuk veya eksik dosya ValueError verir."""
    meta = tmp_path / "meta.toml"
    meta.write_text('[appimage]\ncommit = "abc1234"\n', encoding="utf-8")
    veri = ortak_mod.meta_ham_oku(meta)
    assert veri["appimage"]["commit"] == "abc1234"
    meta.write_text("[appimage\ncommit = x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="meta okunamadı"):
        ortak_mod.meta_ham_oku(meta)
    with pytest.raises(ValueError, match="meta okunamadı"):
        ortak_mod.meta_ham_oku(tmp_path / "yok.toml")


def test_appimage_yolu_en_yeniyi_secer(ortak_mod, tmp_path):
    """dist/ yoksa None; varsa mtime'ı en yeni AppImage seçilir."""
    assert ortak_mod.appimage_yolu(tmp_path) is None
    dist = tmp_path / "dist"
    dist.mkdir()
    eski = dist / "pdf-chat-3.11.0-x86_64.AppImage"
    yeni = dist / "pdf-chat-3.12.0-x86_64.AppImage"
    eski.write_text("x\n", encoding="utf-8")
    yeni.write_text("x\n", encoding="utf-8")
    (dist / (yeni.name + ".sha256")).write_text("0" * 64 + "  x\n",
                                               encoding="utf-8")
    os.utime(eski, (1000, 1000))
    os.utime(yeni, (2000, 2000))
    assert ortak_mod.appimage_yolu(tmp_path) == yeni


def test_paket_yolu_artefakt_turune_gore_yol_verir(ortak_mod, tmp_path):
    """appimage en yeni paketi, exe sabit dist/pdfchat_exe yolunu verir."""
    assert ortak_mod.paket_yolu(tmp_path, "exe") == tmp_path / "dist" / "pdfchat_exe"
    assert ortak_mod.paket_yolu(tmp_path, "appimage") is None
    dist = tmp_path / "dist"
    dist.mkdir()
    appimage = dist / "pdf-chat-3.12.0-x86_64.AppImage"
    appimage.write_text("x\n", encoding="utf-8")
    assert ortak_mod.paket_yolu(tmp_path, "appimage") == appimage


def test_git_sarmalayici_cikti_ve_kod_dondurur(ortak_mod, tmp_path):
    """git yardımcısı komutu koşar, çıktıyı yakalar, hata kodunu döndürür."""
    sonuc = ortak_mod.git(tmp_path, "rev-parse", "--git-dir")
    assert sonuc.returncode != 0
    assert sonuc.stdout == ""
    sonuc = ortak_mod.git(tmp_path, "version")
    assert sonuc.returncode == 0
    assert sonuc.stdout.startswith("git version")


def test_git_deposu_mu_depo_olup_olmadigini_soyler(ortak_mod, tmp_path):
    """Git deposu olmayan klasör False; git init edilen klasör True."""
    assert ortak_mod.git_deposu_mu(tmp_path) is False
    depo = tmp_path / "depo"
    depo.mkdir()
    subprocess.run(["git", "-C", str(depo), "init", "-q"], check=True)
    assert ortak_mod.git_deposu_mu(depo) is True


def test_head_oku_depo_yok_head_yok_head_var(ortak_mod, tmp_path):
    """Depo yoksa (None, None); boş depoda hata; commit varsa özet döner."""
    assert ortak_mod.head_oku(tmp_path) == (None, None)
    depo = tmp_path / "depo"
    depo.mkdir()
    subprocess.run(["git", "-C", str(depo), "init", "-q"], check=True)
    ozet, sorun = ortak_mod.head_oku(depo)
    assert ozet is None and sorun == "HEAD çözülemiyor"
    subprocess.run(
        ["git", "-C", str(depo), "-c", "user.email=t@e.co", "-c",
         "user.name=T", "commit", "-q", "--allow-empty", "-m", "ilk"],
        check=True,
    )
    ozet, sorun = ortak_mod.head_oku(depo)
    assert sorun is None and ozet is not None and len(ozet) == 40
