"""AppImage içerik ve boyut kapısı birim testleri."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import appimage_denetle as mod  # noqa: E402


def _tam_agac(tmp_path: Path) -> Path:
    kok = tmp_path / "squashfs-root"
    for yol in mod.ZORUNLU_YOLLAR:
        hedef = kok / yol
        hedef.parent.mkdir(parents=True, exist_ok=True)
        icerik = "x"
        if yol.endswith("LICENSE"):
            icerik = (ROOT / "LICENSE").read_text(encoding="utf-8")
        elif yol.endswith("THIRD_PARTY_NOTICES.md"):
            icerik = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        elif yol.endswith("pdf-chat.appdata.xml"):
            icerik = "<component><project_license>MIT</project_license></component>"
        hedef.write_text(icerik, encoding="utf-8")
    return kok


def test_tam_icerik_gecer(tmp_path):
    mod.icerik_denetle(_tam_agac(tmp_path))


def test_eksik_dosya_reddedilir(tmp_path):
    kok = _tam_agac(tmp_path)
    (kok / "AppRun").unlink()
    with pytest.raises(mod.DenetimHatasi, match="zorunlu dosyaları eksik"):
        mod.icerik_denetle(kok)


def test_pycache_reddedilir(tmp_path):
    kok = _tam_agac(tmp_path)
    (kok / "usr" / "src" / "__pycache__").mkdir()
    with pytest.raises(mod.DenetimHatasi, match="__pycache__"):
        mod.icerik_denetle(kok)


def test_pyc_reddedilir(tmp_path):
    kok = _tam_agac(tmp_path)
    (kok / "usr" / "src" / "x.pyc").write_text("x", encoding="utf-8")
    with pytest.raises(mod.DenetimHatasi, match=".pyc"):
        mod.icerik_denetle(kok)


def test_boyut_siniri_reddedilir():
    with pytest.raises(mod.DenetimHatasi, match="boyut sınırını"):
        mod.boyut_denetle(257 * 1024 * 1024, 256 * 1024 * 1024)
    mod.boyut_denetle(191 * 1024 * 1024, 256 * 1024 * 1024)


def test_eksik_lisans_metni_reddedilir(tmp_path):
    kok = _tam_agac(tmp_path)
    (kok / "usr" / "share" / "doc" / "pdf-chat" / "LICENSE").write_text(
        "MIT License\n", encoding="utf-8")
    with pytest.raises(mod.DenetimHatasi, match="LICENSE kaynak LICENSE ile eşleşmiyor"):
        mod.icerik_denetle(kok)


def test_eksik_bildirim_reddedilir(tmp_path):
    kok = _tam_agac(tmp_path)
    (kok / "usr" / "share" / "doc" / "pdf-chat" / "THIRD_PARTY_NOTICES.md").write_text(
        "# THIRD PARTY NOTICES\n", encoding="utf-8")
    with pytest.raises(mod.DenetimHatasi, match="THIRD_PARTY_NOTICES.md kaynak"):
        mod.icerik_denetle(kok)


def test_appstream_lisansi_yanlissa_reddedilir(tmp_path):
    kok = _tam_agac(tmp_path)
    (kok / "usr" / "share" / "metainfo" / "pdf-chat.appdata.xml").write_text(
        "<component><!-- <project_license>MIT</project_license> -->"
        "<project_license>LicenseRef-Proprietary</project_license></component>",
        encoding="utf-8")
    with pytest.raises(mod.DenetimHatasi, match="AppStream lisansı MIT değil"):
        mod.icerik_denetle(kok)


def test_appimage_denetle_artifacti_calistirmaz(tmp_path, monkeypatch):
    import subprocess
    appimage = tmp_path / "paket.AppImage"
    appimage.write_bytes(b"\0" * 4096 + b"hsqs" + b"\0" * 64)
    cagrilar = []

    def sahte_calistir(cmd, **kwargs):
        cagrilar.append(cmd)
        return subprocess.CompletedProcess(cmd, 1, "", "hata")

    monkeypatch.setattr(
        mod.shutil, "which",
        lambda ad: "/usr/bin/unsquashfs" if ad == "unsquashfs" else None)
    monkeypatch.setattr(mod.subprocess, "run", sahte_calistir)
    with pytest.raises(mod.DenetimHatasi, match="AppImage açılamadı"):
        mod.appimage_denetle(appimage)
    assert cagrilar and cagrilar[0][0].endswith("unsquashfs")
    assert cagrilar[0][0] != str(appimage)
    assert str(appimage) in cagrilar[0]
    assert cagrilar[0][cagrilar[0].index("-o") + 1] == "4096"


def test_appimage_denetle_unsquashfs_ile_gecer(tmp_path, monkeypatch):
    import shutil
    import subprocess
    sablon = _tam_agac(tmp_path / "sablon")
    appimage = tmp_path / "paket.AppImage"
    appimage.write_bytes(b"\0" * 4096 + b"hsqs" + b"\0" * 64)
    cagrilar = []

    def sahte_calistir(cmd, **kwargs):
        cagrilar.append(cmd)
        hedef = Path(cmd[cmd.index("-d") + 1])
        shutil.copytree(sablon, hedef)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(
        mod.shutil, "which",
        lambda ad: "/usr/bin/unsquashfs" if ad == "unsquashfs" else None)
    monkeypatch.setattr(mod.subprocess, "run", sahte_calistir)
    mod.appimage_denetle(appimage)
    assert cagrilar[0][0].endswith("unsquashfs")
    assert cagrilar[0][cagrilar[0].index("-o") + 1] == "4096"
