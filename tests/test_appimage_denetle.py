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
        hedef.write_text("x", encoding="utf-8")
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
