# aday-117 pinleri — binary başlangıç-bulgu yaması (log-kanıt zinciri).
# Kanıt-1 (P3 bookworm traceback): zeyrek resources dist'te yok →
# FileNotFoundError turkish-letter-names.txt; backend-zinciri #629'a düştü.
# Kanıt-2 (P3 log): mistune/pygments/huggingface_hub "yok" uyarıları
# (pip'li-yerde-vardi-binary-de-yok = aday-115 Madde-3 tipi).
# Ders-uyumu: yalnız Dockerfile.nuitka'ya bakar; yamayla BİRLİKTE evrilir.
import pathlib

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_cmd_aday117_bayraklari():
    s = (KOK / "Dockerfile.nuitka").read_text(encoding="utf-8")
    cmd = s.split("CMD", 1)[1]
    for bayrak in (
        "--include-package-data=zeyrek",
        "--include-module=zeyrek_combined",
        "--include-data-dir=src/resources=resources",
        "--include-package=mistune",
        "--include-package=pygments",
        "--include-package=huggingface_hub",
    ):
        assert bayrak in cmd, bayrak


def test_regresyon_guardlari_duruyor():
    s = (KOK / "Dockerfile.nuitka").read_text(encoding="utf-8")
    # aday-113 apt + aday-116 rename + aday-114 uyumlu çekirdek
    assert "gcc libc6-dev patchelf ccache" in s
    assert "mv dist/nuitka/pdf_chat_app_v44.dist dist/nuitka/pdf-chat-nuitka.dist" in s
    cmd = s.split("CMD", 1)[1]
    assert "--enable-plugin=tk-inter" in cmd
    assert "--include-package-data=customtkinter" in cmd
    assert "--include-package-data=tkinterweb" in cmd
    script = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert "builder_imaji() {" in script
    assert '[[ -x "$exe" ]]' in script


def test_docs_kayit_kanitli():
    rapor = (KOK / "dogrulama" / "dis-rapor-8-dogrulamasi-20261112.md").read_text(
        encoding="utf-8"
    )
    duz = " ".join(rapor.split())
    assert "turkish-letter-names.txt" in duz
    assert "aday-117" in duz
