"""aday-97: Nuitka-derleme altyapısı (kullanıcı-kararı: "nuitka ile derlem
için çalışmaya başla", 2026-11-17).

Kapsam (dürüst): sandbox'ta-WINDOWS-exe-ÜRETİLEMEZ (cross-compile-yok —
Nuitka-resmî-pozisyonu; dis-rapor-aday-97). Teslim: (1) Linux-standalone
scripti + Windows-PS1 + CI-workflow (windows-latest) + requirements-dev
-nuitka; (2) araç-zinciri-sigara-testi (Linux-smoke: NK-SMOKE kanıtı
dis-raporda). Bu-testler altyapı-PİNLERİ — gerçek-exe-derlemesi CI/Windows
-sız-kullanıcı-tarafında.
"""
import pathlib
import subprocess

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_97_linux_script_pini():
    s = (KOK / "scripts" / "nuitka_derle.sh").read_text(encoding="utf-8")
    assert "--standalone" in s
    assert "--enable-plugin=tk-inter" in s
    assert "--include-package-data=customtkinter" in s
    assert "--include-package-data=tkinterweb" in s
    assert "src/pdf_chat_app_v44.py" in s
    # bash-söz-dizimi
    r = subprocess.run(["bash", "-n", str(KOK / "scripts" / "nuitka_derle.sh")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_97_windows_ps1_pini():
    s = (KOK / "scripts" / "nuitka_derle_windows.ps1").read_text(encoding="utf-8")
    assert "--standalone" in s
    assert "--enable-plugin=tk-inter" in s
    assert "--windows-console-mode=disable" in s
    assert "pdf_chat_app_v44.py" in s
    assert "pdf-chat.exe" in s


def test_97_ci_workflow_pini():
    # snapshot-güvenli-birincil: scripts/ kopyası (.github nokta-dizini
    # sandbox-snapshot'ında-düşebilir; zip-ritüeli İKİSİNİ de alır)
    y = (KOK / "scripts" / "nuitka-windows-exe.yml").read_text(
        encoding="utf-8")
    assert "runs-on: windows-latest" in y
    assert "workflow_dispatch" in y
    assert "requirements-dev.txt" in y
    assert "--enable-plugin=tk-inter" in y
    assert "pdf-chat.exe" in y
    assert "upload-artifact" in y


def test_97_requirements_dev_nuitka():
    s = (KOK / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "nuitka>=" in s
