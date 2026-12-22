"""Sürüm etiketi iş akışı: AppImage + EXE derle ve GitHub Release'e yükle."""
import subprocess
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
AKIS = KOK / ".github" / "workflows" / "release.yml"


def test_release_akisi_tetik_ve_izin():
    y = AKIS.read_text(encoding="utf-8")
    assert "tags:" in y and "'v*'" in y
    assert "workflow_dispatch" in y
    assert "contents: write" in y
    assert "gh release create" in y and "gh release upload" in y
    assert "APP_VERSION" in y


def test_release_akisi_appimage_ve_exe_derler():
    y = AKIS.read_text(encoding="utf-8")
    assert "PDFCHAT_META_GUNCELLE: '0'" in y
    assert "--appimage" in y and "--exe" in y
    assert "scripts/exe_site_hazirla.sh" in y
    assert "upload-artifact" in y and "download-artifact" in y
    assert "git push" not in y
    assert "sha256sum" in y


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
    r = subprocess.run(["bash", "-n", str(KOK / "pdf-chat.sh")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
