"""dist_dosyalari.py: dist/ paket tanıma ve sürüm kipinde bilinmeyen dosya kuralı."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
DIST_MODUL = KOK / "scripts" / "dist_dosyalari.py"
TAZELIK_BETIK = KOK / "scripts" / "artefakt_tazelik.py"


@pytest.fixture(scope="module")
def dist_mod():
    spec = importlib.util.spec_from_file_location(
        "dist_dosyalari", DIST_MODUL)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def tazelik_mod():
    spec = importlib.util.spec_from_file_location(
        "artefakt_tazelik", TAZELIK_BETIK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _dist_hazirla(kok, dosyalar):
    """dist/ altında verilen göreli yollarda dosya oluşturur."""
    for goreli in dosyalar:
        yol = kok / "dist" / goreli
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text("x\n", encoding="utf-8")


def test_taninan_dist_dosyalari_paketleri_ve_isaretcileri_tanir(dist_mod, tmp_path):
    """AppImage, yan dosyaları, EXE ağacı ve derleme işaretçileri tanınır."""
    paketler = [
        "pdf-chat-3.12.0-x86_64.AppImage",
        "pdf-chat-3.12.0-x86_64.AppImage.sha256",
        "pdf-chat-3.12.0-x86_64.AppImage.commit",
        "pdfchat_exe/pdf-chat.exe",
        "pdfchat_exe/_internal/BUILD-COMMIT",
        "pdfchat_exe/_internal/libs/x.dll",
        ".builder-stamp/abc.sha256",
        ".pdf-chat-cache/veri",
    ]
    _dist_hazirla(tmp_path, paketler)
    assert dist_mod.taninan_dist_dosyalari(tmp_path) == set(paketler)


def test_taninan_dist_dosyalari_bilinmeyen_ve_gizli_dosyalari_elemez(dist_mod, tmp_path):
    """Bilinmeyen dosya ve gizli dosya tanınanlar kümesine girmez."""
    _dist_hazirla(tmp_path, [
        "pdf-chat-3.12.0-x86_64.AppImage",
        "exe_duman.log",
        "notlar.txt",
        ".gizli",
    ])
    tanin = dist_mod.taninan_dist_dosyalari(tmp_path)
    assert "pdf-chat-3.12.0-x86_64.AppImage" in tanin
    for ad in ("exe_duman.log", "notlar.txt", ".gizli"):
        assert ad not in tanin


def test_surum_kipi_bilinmeyen_dist_dosyasini_reddeder(tazelik_mod, tmp_path):
    """Sürüm kipi: tanınmayan dosya hatadır, gizli dosya yok sayılır."""
    _dist_hazirla(tmp_path, [
        "pdf-chat-3.12.0-x86_64.AppImage",
        "pdfchat_exe/pdf-chat.exe",
        "exe_duman.log",
        ".gizli",
    ])
    hatalar = tazelik_mod._beklenen_dosya_hatalari(tmp_path)
    assert len(hatalar) == 1
    assert "bilinmeyen dosya" in hatalar[0]
    assert "exe_duman.log" in hatalar[0]
    assert ".gizli" not in hatalar[0]


def test_surum_kipi_temiz_distte_ve_distsiz_hata_vermez(tazelik_mod, tmp_path):
    """Sürüm kipi: yalnız tanınan paketler varsa veya dist/ yoksa hata yok."""
    _dist_hazirla(tmp_path, [
        "pdf-chat-3.12.0-x86_64.AppImage",
        "pdf-chat-3.12.0-x86_64.AppImage.sha256",
        "pdfchat_exe/pdf-chat.exe",
    ])
    assert tazelik_mod._beklenen_dosya_hatalari(tmp_path) == []
    assert tazelik_mod._beklenen_dosya_hatalari(tmp_path / "yok") == []
