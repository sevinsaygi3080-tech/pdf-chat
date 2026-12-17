"""aday-100: Windows-EXE Docker-yolu (AppImage-gibi; kullanıcı-kararı:
"Actions/PS1 yok, Docker ile oluşturulacak", 2026-11-17).

Pipeline: Debian-wine + Windows-Python (2026-12-16: python-build-standalone
PBS-zip → wine-önekine doğrudan açılır; tkinter dahil. Eski burn-MSI-carve →
wine-msiexec hattı iki wine sürümünde de çöküyordu — bookworm/8.0 stack
overflow, trixie/10.0 sessiz rc=1; kanıt: dogrulama kaydı) + tkinter-IMPORT-OK +
pip(win-wheels) + PyInstaller → EXE-ÇALIŞMA.

Teslim: Dockerfile.exe (deb-slim + wine + PBS-zip + pip + spec-CMD),
scripts/msi_cikar.py (MSCF-karver; Dockerfile artık kullanmıyor, fonksiyonel
testi korunuyor), scripts/pdfchat_exe.spec (console=False; PyMuPDF-exclude =
F6/F7-AGPL-sız), requirements-exe.txt (numpy==1.26.4 sabiti), pdf-chat.sh --exe.
"""
import pathlib
import struct
import subprocess
import sys

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_100_dockerfile_exe_pini():
    s = (KOK / "Dockerfile.exe").read_text(encoding="utf-8")
    assert "wine" in s and "wine32:i386" in s
    # 2026-12-16: PBS-zip hattı — MSI-kurulum yolu tamamen kalktı
    # (başlıktaki geçmiş-notu yorumuna izin verilir; komut/URL pinlenir).
    assert "msi_cikar" not in s
    assert "msiexec /i" not in s
    assert "python-${PYVER}-amd64.exe" not in s
    assert "PBS_TAG=20261215" in s
    assert (
        "cpython-${PYVER}+${PBS_TAG}-x86_64-pc-windows-msvc-install_only.tar.gz" in s
    )
    assert "tar -xzf /opt/python-pbs.tar.gz" in s
    assert "drive_c/Python312" in s
    assert "import tkinter; print('TK-OK')" in s
    assert "requirements-exe.txt" in s


def test_100_requirements_exe_numpy_sabiti():
    s = (KOK / "requirements-exe.txt").read_text(encoding="utf-8")
    assert "numpy==1.26.4" in s
    assert "pyinstaller>=6.10,<7" in s


def test_100_spec_pini():
    s = (KOK / "scripts" / "pdfchat_exe.spec").read_text(encoding="utf-8")
    assert "pdf_chat_app_v44.py" in s
    assert "pathex" in s
    assert "console=False" in s
    assert 'excludes=["PyMuPDF", "pymupdf", "fitz", "darkdetect._mac_detect",' in s
    assert '"keyring.backends.macOS"]' in s  # aday-191: PyInstaller 6.22 macOS-taraması
    assert 'collect_data_files("customtkinter")' in s
    assert 'collect_data_files("tkinterweb")' in s
    assert 'name="pdf-chat"' in s
    # aday-98/99-modülleri-exe-dahil
    assert "pdfchat_finans_dogrulama" in s
    assert "pdfchat_formul_atolyesi" in s


def test_100_shell_exe_yolu():
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert "exe_derle() {" in s
    assert "--exe) prepare; exe_derle ;;" in s
    assert "Dockerfile.exe" in s
    assert "pdf-chat-exe-builder:dev" in s
    assert "dist/pdfchat_exe/pdf-chat.exe" in s
    rr = subprocess.run(["bash", "-n", str(KOK / "pdf-chat.sh")],
                        capture_output=True, text=True)
    assert rr.returncode == 0, rr.stderr


def test_100_msi_cikar_fonksiyonel_carve(tmp_path):
    """MSCF-karver: sentetik-burn-yapıdan-cab-ayırma (boy-başlık-aritmetiği).
    Gerçek-installer-kanıtı: python-3.12.8-installer → 11-MSI (dis-rapor)."""
    sys.path.insert(0, str(KOK / "scripts"))
    import msi_cikar as mc
    veri = (b"JUNK" + b"MSCF" + b"\x00" * 4 + struct.pack("<I", 1024)
            + b"\x00" * 1008 + b"PAD" + b"MSCF" + b"\x00" * 4
            + struct.pack("<I", 2048) + b"\x00" * 2036)
    cabs = mc._mscf_karver(veri, tmp_path / "cabs")
    assert len(cabs) == 2
    assert cabs[0].stat().st_size == 1024
    assert cabs[1].stat().st_size == 2048
    # subject-ayıklama: file-yoksa-güvenli-boş-döner
    assert mc._subject(cabs[0]) == ""
