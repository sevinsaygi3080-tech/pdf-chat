"""Sürüm etiketi iş akışı: AppImage + EXE derle ve GitHub Release'e yükle."""
import subprocess
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
AKIS = KOK / ".github" / "workflows" / "release.yml"


def test_release_akisi_tetik_ve_izin():
    y = AKIS.read_text(encoding="utf-8")
    assert "tags:" in y and "'v*'" in y
    assert "workflow_dispatch" in y
    assert "contents: write" in y
    assert "gh release create" in y and "gh release upload" in y
    assert "scripts/surum_etiketi_dogrula.py" in y


def test_release_akisi_appimage_ve_exe_derler():
    y = AKIS.read_text(encoding="utf-8")
    assert y.count("PDFCHAT_META_GUNCELLE: '0'") == 2
    assert "--appimage" in y and "--exe" in y
    assert "scripts/exe_site_hazirla.sh" in y
    assert "upload-artifact" in y and "download-artifact" in y
    assert "git push" not in y
    assert "sha256sum" in y


def test_release_akisi_taslak_ve_disk_temizligi():
    y = AKIS.read_text(encoding="utf-8")
    assert "taslak:" in y and "--draft" in y
    assert "TASLAK_RELEASE" in y
    assert y.count("Disk alanı boşalt") == 2
    assert "APP_VERSION=\"$SURUM\"" in y


def test_workflow_yaml_gecerli():
    yaml = pytest.importorskip("yaml")
    for yol in sorted((KOK / ".github" / "workflows").glob("*.yml")):
        veri = yaml.safe_load(yol.read_text(encoding="utf-8"))
        assert isinstance(veri, dict) and isinstance(veri.get("jobs"), dict), yol.name


def test_surum_etiketi_dogrula_durumlari(tmp_path):
    import sys
    sys.path.insert(0, str(KOK / "scripts"))
    import surum_etiketi_dogrula as mod
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "pdf_chat_app_v44.py").write_text(
        'APP_VERSION = "3.12.0"\n', encoding="utf-8")
    (tmp_path / "pdf-chat.sh").write_text(
        "VERSION=${APP_VERSION:-3.12.0}\n", encoding="utf-8")
    assert mod.dogrula(tmp_path, "v3.12.0") == "3.12.0"
    for etiket in ("3.12.0", "v", "surum-3", ""):
        with pytest.raises(ValueError):
            mod.dogrula(tmp_path, etiket)
    with pytest.raises(ValueError):
        mod.dogrula(tmp_path, "v3.13.0")
    (tmp_path / "pdf-chat.sh").write_text(
        "VERSION=${APP_VERSION:-9.9.9}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        mod.dogrula(tmp_path, "v3.12.0")


def test_surum_etiketi_dogrula_cikti_ve_hata():
    r = subprocess.run(
        ["python3", str(KOK / "scripts" / "surum_etiketi_dogrula.py"), "v3.12.0"],
        capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "3.12.0", r.stderr
    r = subprocess.run(
        ["python3", str(KOK / "scripts" / "surum_etiketi_dogrula.py"), "v9.9.9"],
        capture_output=True, text=True)
    assert r.returncode == 1 and "HATA:" in r.stderr


def test_exe_site_hazirla_betik_pinleri():
    s = (KOK / "scripts" / "exe_site_hazirla.sh").read_text(encoding="utf-8")
    assert "uv pip install --target build/py-site" in s
    assert "--python-version 3.12" in s
    assert "--python-platform windows" in s
    assert "-r requirements.txt -r requirements-exe.txt" in s
    assert "build/py-wheels" in s
    r = subprocess.run(
        ["bash", "-n", str(KOK / "scripts" / "exe_site_hazirla.sh")],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_pdf_chat_sh_meta_guncelle_kapatilabilir():
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert "PDFCHAT_META_GUNCELLE:-1" in s
    assert "build/py-site eksik" in s
    r = subprocess.run(["bash", "-n", str(KOK / "pdf-chat.sh")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
