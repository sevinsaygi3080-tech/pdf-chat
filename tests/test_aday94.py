"""aday-94: Docker-yolu env-forwarding — PDFCHAT_PDF_ENGINE.

Bulgu (kullanıcı-log-kanıtı 2026-11-17): `PDFCHAT_PDF_ENGINE=pypdfium2
./pdf-chat.sh --run` komutunda host-env konteynere ulaşmıyordu (log:
"fitz uyum katmanı: fitz → pymupdf bağlandı" + "PDF Engine: pymupdf").
Kök-neden: run_gui docker-run sabit-env-listesi (PDFCHAT_PDF_ENGINE yoktu).
Kullanıcı-kararı: minimal-yama (yalnız bu değişken; bare `-e` pass-through —
docker'da host'ta-yoksa konteynerde-de-yok → varsayılan-davranış-korunur).
Kapı-zaten env'i her-çağrıda-okur (cache-yok; F1/F8 kanıtları) → tek-satır
forward yeterli.
"""
import pathlib

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_94_run_gui_engine_forward_pini():
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    satir = "    -e PDFCHAT_PDF_ENGINE \\\n"
    assert s.count(satir) == 1, "tam-bir-pass-through-satırı-olmalı"
    # yalnız GUI-yolunda (run_gui) — konum-kanıtı
    assert s.index(satir) > s.index("run_gui")
    # mevcut-pass-through-ailesiyle-aynı-blokta
    blok = s[s.index("run_gui"):s.index(satir) + 200]
    assert "GROQ_API_KEY" in blok and "DISPLAY" in blok
    # shell_dev/test-bloklarına-sızma (minimal-kapsam)
    dev = s[s.index("shell_dev()"):]
    assert "-e PDFCHAT_PDF_ENGINE" not in dev


def test_94_kapi_env_okuma_uncached():
    """Kapı env'i her-çağrıda-okur (uygula-cache-yok) → forward-tek-satır
    yeterli; varsayılan-string-birebir-pinned (F1-dönüş-değerleri-bağlı)."""
    s = (KOK / "src" / "pdfchat_fitz_compat.py").read_text(encoding="utf-8")
    assert 'os.environ.get("PDFCHAT_PDF_ENGINE", "pymupdf")' in s
