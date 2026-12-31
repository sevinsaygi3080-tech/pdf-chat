"""Sürüm öncesi upgrade/downgrade duman kapısı testleri."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]


def _modul():
    sys.path.insert(0, str(KOK / "scripts"))
    import surum_goc_dumani
    return surum_goc_dumani


def test_goc_dumani_aday_appimage_yoksa_hata_verir(tmp_path):
    mod = _modul()
    with pytest.raises(mod.GocHatasi):
        mod.goc_dumani(tmp_path / "eski.AppImage", tmp_path / "yeni.AppImage")


def test_goc_dumani_cli_yardim():
    r = subprocess.run(
        [sys.executable, str(KOK / "scripts" / "surum_goc_dumani.py"), "--help"],
        capture_output=True, text=True)
    assert r.returncode == 0
    assert "--eski-appimage" in r.stdout
    assert "--yeni-appimage" in r.stdout


def test_release_akisi_goc_dumanini_yayindan_once_kosar():
    y = (KOK / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "scripts/surum_goc_dumani.py" in y
    assert "gh release download \"$onceki\"" in y
    assert y.index("Paketleri indir") < y.index("Sürüm göç duman kapısı")
    assert y.index("Sürüm göç duman kapısı") < y.index("Release belgelerini üret")



def test_goc_dumani_ortami_display_degiskenlerini_tasir(monkeypatch, tmp_path):
    mod = _modul()
    monkeypatch.setenv("DISPLAY", ":99")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    ortam = mod._temel_ortam(tmp_path)
    assert ortam["DISPLAY"] == ":99"
    assert ortam["WAYLAND_DISPLAY"] == "wayland-0"
