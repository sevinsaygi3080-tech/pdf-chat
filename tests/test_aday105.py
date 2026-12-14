"""aday-105: man-sayfaları — pdf-chat.1 (yönetici) + pdf-chat-nuitka.1
(uygulama). Kullanıcı-kararı (A, 2026-11-18): troff+gzip; zip-zinciriyle
teslim; ~/.local/share/man/man1 kurulum-talimatı. Doküman-gerçekleri
src/pdf_chat_app_v44.py'den doğrulandı (ör. uygulama-veri-leveri
PDFCHAT_DATA_DIR → ~/.local/share/pdf-chat/data/user; betik-leveri
PDFCHAT_DATA_ROOT → ~/pdf-chat-data; OCR-DPI-varsayılan 300; idle-10).
Groff sandbox'ta kurulu değil → render-smoke koşulda (varsa).
"""
import pathlib
import shutil
import subprocess

KOK = pathlib.Path(__file__).resolve().parents[1]
MAN = KOK / "man"


def test_105_man_yapisi_ve_gzip_tutarliligi():
    for ad in ("pdf-chat.1", "pdf-chat-nuitka.1"):
        duz = MAN / ad
        gz = MAN / (ad + ".gz")
        s = duz.read_text(encoding="utf-8")
        assert s.startswith(".TH"), ad
        assert ".SH AD" in s and ".SH ÖZET" in s and ".SH AÇIKLAMA" in s
        assert "\\(hy" in s or "\\-" in s   # tire-kaçışları troff-kuralı
        rr = subprocess.run(["gzip", "-t", str(gz)], capture_output=True, text=True)
        assert rr.returncode == 0, rr.stderr
        # düz-metin == gzip-çözümü (kopya-sapması YASAK; aynı-kekeden-üretim)
        geri = subprocess.run(["gzip", "-dcn", str(gz)],
                              capture_output=True).stdout.decode("utf-8")
        assert geri == s, f"gz != düz: {ad}"


def test_105_help_man_paritesi():
    """aday-104-dersi: --help'teki HER komut man'da da olmalı (sapma-guard)."""
    rr = subprocess.run([str(KOK / "pdf-chat.sh"), "--help"],
                        capture_output=True, text=True)
    assert rr.returncode == 0, rr.stderr
    man = (MAN / "pdf-chat.1").read_text(encoding="utf-8").replace("\\-", "-")
    for satir in rr.stdout.splitlines():
        satir = satir.strip()
        if satir.startswith("./pdf-chat.sh "):
            bayrak = satir.split()[1]
            if not bayrak.startswith("--"):
                continue  # açıklama-satırı (ör. './pdf-chat.sh Etkileşimli menü')
            assert bayrak in man, f"man eksik: {bayrak}"


def test_105_env_gercekleri_pini():
    script = (MAN / "pdf-chat.1").read_text(encoding="utf-8")
    for anahtar in ("PDFCHAT_DATA_ROOT", "PDFCHAT_DOCUMENTS_DIR",
                    "PDFCHAT_DOCUMENTS_MODE", "INSTALL_OPTIONAL",
                    "dist/nuitka/pdf\\-chat\\-nuitka.dist/pdf\\-chat\\-nuitka",
                    "dist/pdfchat_exe/pdf\\-chat.exe"):
        assert anahtar in script, anahtar
    uygulama = (MAN / "pdf-chat-nuitka.1").read_text(encoding="utf-8")
    for anahtar in ("PDFCHAT_DATA_DIR", "PDFCHAT_SYSTEM_DIR",
                    "~/.local/share/pdf\\-chat/data/user",
                    "PDFCHAT_OCR_DPI", "Varsayılan: 300",
                    "PDFCHAT_EMBEDDING_IDLE_MINUTES", "Varsayılan: 10",
                    "PDFCHAT_YEREL_SENARYO", "PDFCHAT_EMBED_ISLEM",
                    "PDFCHAT_AUTO_DOWNLOAD", "PDFCHAT_GROQ_TPM_LIMIT",
                    "GROQ_API_KEY", "PDFCHAT_LOG_LEVEL",
                    "OPENROUTER_API_KEY"):
        assert anahtar in uygulama, anahtar
    # çapraz-bağ:
    assert "pdf\\-chat\\-nuitka (1)" in script
    assert "pdf\\-chat (1)" in uygulama


def test_105_groff_render_varsa():
    groff = shutil.which("groff")
    if not groff:
        import pytest
        pytest.skip("groff sandbox'ta kurulu değil; render-smoke kullanıcıda")
    for ad in ("pdf-chat.1", "pdf-chat-nuitka.1"):
        rr = subprocess.run([groff, "-man", "-Tutf8", str(MAN / ad)],
                            capture_output=True, text=True)
        assert rr.returncode == 0, rr.stderr
        # aday-122 (DIŞ-ANALİZ-14 P2): troff-uyarıları stderr'e düşer; render
        # "başarılı" görünse de satırlar sessizce düşebilir (.nf içinde '.').
        assert not rr.stderr, rr.stderr
        # Justify edilmiş çıktıda sözcükler arası boşluk çoğalabilir.
        duz = " ".join(rr.stdout.split())
        assert "PDF Chat" in duz or "PDF\\-Chat" in duz
