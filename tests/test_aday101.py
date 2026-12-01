"""aday-101: Linux çalıştırılabilir (Nuitka-standalone) — Docker-yolu
(kullanıcı-kararı: "linux makinede çalıştırılabilir dosya ... Docker ile",
2026-11-17; --nuitka). NK-SMOKE-kanıtlı-pipeline-Docker-sarmalı (aday-97);
Windows-yolu: --exe (aday-100). Binary AGPL-sız (yalnız requirements.txt —
F6/F7-duran-karar; PyMuPDF-optional-ağacı-imajda-YOK).
"""
import pathlib
import re
import subprocess

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_101_dockerfile_nuitka_pini():
    s = (KOK / "Dockerfile.nuitka").read_text(encoding="utf-8")
    assert "FROM python:3.12-slim-bookworm" in s
    assert "gcc libc6-dev patchelf ccache" in s    # nuitka-araç-zinciri (aday-113: +libc6-dev)
    assert "libc6-dev" in s                    # aday-113: C-backend-headers
    assert "libtk8.6 libtcl8.6" in s           # tk-inter-plugin-için
    assert "COPY requirements.txt /opt/requirements.txt" in s
    assert '"nuitka>=2.5,<3"' in s or "nuitka>=2.5,<3" in s
    assert "requirements-dev.txt" not in s     # PyMuPDF(dev)-imajda-YOK
    assert "requirements-optional.txt" not in s  # AGPL-ağacı-imajda-YOK
    assert "import tkinter; print('TK-OK')" in s
    assert "--standalone" in s
    assert "--enable-plugin=tk-inter" in s
    assert "--include-package-data=customtkinter" in s
    assert "--include-package-data=tkinterweb" in s
    assert "--output-filename=pdf-chat-nuitka" in s


def test_101_shell_nuitka_yolu():
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert "nuitka_derle() {" in s
    assert "--nuitka) prepare; nuitka_derle ;;" in s
    assert "Dockerfile.nuitka" in s
    assert "pdf-chat-nuitka-builder:dev" in s
    assert "dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka" in s
    rr = subprocess.run(["bash", "-n", str(KOK / "pdf-chat.sh")],
                        capture_output=True, text=True)
    assert rr.returncode == 0, rr.stderr


def test_101_kapsam_ayrimi_aday97_scriptten():
    """--nuitka Docker-yolu yerel-venv-scriptinin-yanında durur (aday-97
    scripts/nuitka_derle.sh değişmedi — iki-yol-ayrı-giriş)."""
    yerel = (KOK / "scripts" / "nuitka_derle.sh").read_text(encoding="utf-8")
    assert "--standalone" in yerel
    shell = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    # shell-yolu docker üzerinden gider; yerel-script-dokunulmadı
    assert shell.count("nuitka_derle() {") == 1


def test_102_tanimsiz_bare_call_yasagi():
    """aday-102 regresyonu: tanımsız-fonksiyon-çağrısı (rc=127) gemiden
    geçmez. 2026-11-18'de nuitka_derle+exe_derle gövdesinde tanımsız
    isim çağrılmıştı (kullanıcı-logu: 'ensure_docker: komut yok',
    satır 274); gerçek-yardımcı adı check_docker idi. Bu tarayıcı
    o böceği ilk koşuda yakalardı."""
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert "ensure_docker" not in s
    anahtar = {
        "done", "fi", "else", "esac", "then", "elif", "in", "do", "if",
        "for", "while", "until", "case", "function", "select", "time",
        "coproc", "{", "}", "!", ":",
    }
    yerlesik = {
        "echo", "exit", "shift", "return", "break", "continue", "local",
        "export", "readonly", "true", "false", "eval", "exec", "set",
        "unset", "cd", "wait", "trap",
    }
    tanimli = set()
    for satir in s.splitlines():
        k = satir.strip()
        if not k or k.startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*\(\)", k)
        if m:
            tanimli.add(m.group(1))
    heredoc = None
    sikayet = []
    for i, satir in enumerate(s.splitlines(), 1):
        if heredoc is not None:
            if satir.strip() == heredoc:
                heredoc = None
            continue
        m = re.search(r"<<-?['\"]?([A-Za-z_][A-Za-z0-9_]*)", satir)
        if m:
            heredoc = m.group(1)
            continue
        k = satir.strip()
        if not k or k.startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)$", k)
        if m and m.group(1) not in tanimli \
                and m.group(1) not in anahtar and m.group(1) not in yerlesik:
            sikayet.append(f"satir {i}: tanimsiz cagri '{m.group(1)}'")
    assert not sikayet, "tanimsiz bare-call: " + "; ".join(sikayet)
    # iki-derleme-yolu-da-gerçek-yardımcıyı-çağırıyor:
    govde = s[s.index("nuitka_derle() {"):s.index("exe_derle()")]
    assert "  check_docker" in govde
    govde2 = s[s.index("exe_derle() {"):s.index("appimage() {")]
    assert "  check_docker" in govde2
