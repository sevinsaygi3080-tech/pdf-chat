"""aday-97: Nuitka-derleme altyapısı (kullanıcı-kararı: "nuitka ile derlem
için çalışmaya başla", 2026-11-17).

Kapsam (dürüst): sandbox'ta-WINDOWS-exe-ÜRETİLEMEZ (cross-compile-yok —
Nuitka-resmî-pozisyonu; dis-rapor-aday-97). Teslim: (1) Linux-standalone
scripti + Windows-PS1 + CI-workflow (windows-latest) + requirements-dev
-nuitka; (2) araç-zinciri-sigara-testi (Linux-smoke: NK-SMOKE kanıtı
dis-raporda). Bu-testler altyapı-PİNLERİ — gerçek-exe-derlemesi CI/Windows
-sız-kullanıcı-tarafında.

aday-117 (2026-11-19) bayrakları: üç-yerel-yol (sh/ps1/yml) bu dosyada
pinlenir — Dockerfile.nuitka CMD'siyle aynı set olmak zorunda (test_aday117).
"""
import pathlib
import subprocess

KOK = pathlib.Path(__file__).resolve().parents[1]

# aday-117 seti (Dockerfile.nuitka CMD'si ile birebir; şema ayrılığı yasak)
BAYRAKLAR_117 = [
    "--include-package-data=zeyrek",
    "--include-module=zeyrek_combined",
    "resources=resources",  # --include-data-dir=...src/resources=resources (yol-farkı serbest)
    "--include-package=mistune",
    "--include-package=pygments",
    "--include-package=huggingface_hub",
]


def test_97_linux_script_pini():
    s = (KOK / "scripts" / "nuitka_derle.sh").read_text(encoding="utf-8")
    assert "--standalone" in s
    assert "--enable-plugin=tk-inter" in s
    assert "--include-package-data=customtkinter" in s
    assert "--include-package-data=tkinterweb" in s
    for bayrak in BAYRAKLAR_117:
        assert bayrak in s, bayrak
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
    for bayrak in BAYRAKLAR_117:
        if bayrak == "resources=resources":
            continue  # ps1'de mutlak yol: $Kaynaklar=resources
        assert bayrak in s, bayrak
    # resources yolu $Kok'tan kurulmalı; göreli "src/resources=resources"
    # yalnız proje-kökünden çalışır — başka klasörden kırılır (2026-12-12).
    assert 'Join-Path $Kok "src\\resources"' in s
    assert '--include-data-dir="$Kaynaklar=resources"' in s
    assert '--include-data-dir="src/resources=resources"' not in s
    assert '--include-data-dir="src\\resources=resources"' not in s


def test_97_ci_workflow_pini():
    # snapshot-güvenli-birincil: scripts/ kopyası (.github nokta-dizini
    # sandbox-snapshot'ında-düşebilir; zip-ritüeli İKİSİNİ de alır)
    y = (KOK / ".github" / "workflows" / "nuitka-windows-exe.yml").read_text(
        encoding="utf-8")
    assert "runs-on: windows-latest" in y
    assert "workflow_dispatch" in y
    # Etiket tetikleyicisi yok: sürüm yolu release.yml (Docker+wine --exe).
    assert "exe-*" not in y
    assert "tags:" not in y
    assert "release.yml" in y
    assert "requirements-build.txt" in y
    assert "--enable-plugin=tk-inter" in y
    assert "pdf-chat.exe" in y
    assert "upload-artifact" in y
    for bayrak in BAYRAKLAR_117:
        assert bayrak in y, bayrak


def test_97_requirements_build_nuitka():
    # nuitka test ortamında değil, derleme dosyasında (item-10 bölmesi).
    s = (KOK / "requirements-build.txt").read_text(encoding="utf-8")
    assert "nuitka>=" in s
    dev = (KOK / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "nuitka>=" not in dev


def test_nuitka_lisans_bildirimleri():
    for rel in (
        "Dockerfile.nuitka",
        "scripts/nuitka_derle.sh",
        "scripts/nuitka_derle_windows.ps1",
        ".github/workflows/nuitka-windows-exe.yml",
    ):
        metin = (KOK / rel).read_text(encoding="utf-8")
        assert "LICENSE=LICENSE" in metin, rel
        assert "THIRD_PARTY_NOTICES.md=THIRD_PARTY_NOTICES.md" in metin, rel
