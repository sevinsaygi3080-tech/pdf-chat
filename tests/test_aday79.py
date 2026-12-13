"""aday-79: m6 (Groq ölü-llama-çifti: katalogdan çıkış + MODEL_NOT_FOUND'a
ayırt-edici kaldırılma-rehberliği; web-doğrulamalı
2026-11-14: llama-3.1-8b-instant + llama-3.3-70b-versatile 16.08.2026'da
kaldırıldı), m7 (PyMuPDF sınıf-eşlemesi: EmptyFileError → PDF_EMPTY,
FileDataError → PDF_CORRUPT; string-eşlemenin öncesine sınıf-katmanı),
m9 (encoding-siz text-open: v44'de 0, merged'de yalnız 2 gerçek-site).

Not: m7 öncesi de şifreli/bozuk string-eşlemesi VARDI (aday-79 katmanı
mesaj-drift'ine dayanıklılık + eksik boş-dosya mesajı); m9'da pdfplumber/
fitz/webbrowser belge-açıcıları text-open sayılmaz.
"""
import ast
from pathlib import Path

import pytest

import merged_auxiliary_modules as ma
import pdf_chat_app_v44 as v44

V44SRC = Path(v44.__file__).read_text(encoding="utf-8")
MASRC = Path(ma.__file__).read_text(encoding="utf-8")


class _SagteYanit:
    """_raise_groq_http_error için minimal requests.Response dublörü."""

    def __init__(self, kod, govde):
        self.status_code = kod
        self._govde = govde

    def json(self):
        return self._govde


def test_groq_404_olu_model_rehberlikli():
    # Mevcut MODEL_NOT_FOUND yolu KORUNUR (runtime_log_fixes sözleşmeleri);
    # aday-79 yalnız ölü-çifte ayırt-edici rehberlik ekler.
    with pytest.raises(v44.APIError) as yakalanan:
        v44._raise_groq_http_error(
            _SagteYanit(404, {"error": {"message": "model 'llama-3.1-8b-instant' not found",
                                        "code": "model_not_found"}}),
            model="llama-3.1-8b-instant")
    hata = yakalanan.value
    assert hata.code == "MODEL_NOT_FOUND"
    assert "16.08.2026" in hata.user_message
    assert "gpt-oss" in hata.user_message  # öneri-modelleri kullanıcıya görünür


def test_groq_404_bilinmeyen_model_genel_mesaj():
    # Ölü-çift dışındaki 404'lerde rehberlik YOK (eski davranış aynen)
    with pytest.raises(v44.APIError) as yakalanan:
        v44._raise_groq_http_error(
            _SagteYanit(404, {"error": {"message": "model 'bilmemne-xyz' not found",
                                        "code": "model_not_found"}}),
            model="bilmemne-xyz")
    assert yakalanan.value.code == "MODEL_NOT_FOUND"
    assert "16.08.2026" not in yakalanan.value.user_message


def test_groq_401_hala_auth_failed():
    # 404-dalı diğer kodları ele geçirmemeli (regresyon-koruma)
    with pytest.raises(v44.APIError) as yakalanan:
        v44._raise_groq_http_error(_SagteYanit(401, {"error": {"message": "bad key"}}),
                                   model="openai/gpt-oss-20b")
    assert yakalanan.value.code == "AUTH_FAILED"


def test_olu_modeller_listeden_cikti_limits_kalir():
    # Kalan 3+3 referans: GROQ_MODEL_LIMITS + payload-uyum-tuple'ı (2992) +
    # _raise_groq_http_error'daki rehberlik-tuple'ı — üçü de seçim-listesi
    # DEĞİL; kayıtlı-yapılandırma yolu bilinçli korunur (bütçe-hesabı, uyum-
    # dalı, 404→MODEL_NOT_FOUND + ayırt-edici rehberlik).
    assert V44SRC.count('"llama-3.1-8b-instant"') == 3
    assert V44SRC.count('"llama-3.3-70b-versatile"') == 3
    assert '"llama-3.1-8b-instant": 131_072' in V44SRC
    assert "aday-79: llama-3.1-8b-instant + llama-3.3-70b-versatile listeden" in V44SRC
    # Durum-notu gerçeğe hizalandı (eski "Enterprise gerekir" metni yanıltıcıydı)
    assert "Bu model Groq tarafından 16.08.2026'da kaldırıldı" in V44SRC
    assert "Enterprise erişimi gerekir; ücretsiz/Developer erişimi kapatıldı." not in V44SRC


def test_read_pdf_bos_dosya_pdf_empty(tmp_path):
    bos = tmp_path / "bos.pdf"
    bos.write_bytes(b"")
    with pytest.raises(v44.APIError) as yakalanan:
        v44.read_pdf(str(bos))
    assert yakalanan.value.code == "PDF_EMPTY"


def test_read_pdf_bozuk_dosya_pdf_corrupt(tmp_path):
    bozuk = tmp_path / "bozuk.pdf"
    bozuk.write_bytes(b"bu bir pdf degil; basligi bile yok " * 30)
    with pytest.raises(v44.APIError) as yakalanan:
        v44.read_pdf(str(bozuk))
    assert yakalanan.value.code == "PDF_CORRUPT"


def _text_open_kalinti(dosya):
    """encoding-siz gerçek-text open (belge-açıcılar hariç) listesi."""
    kalinti = []
    agac = ast.parse(Path(dosya).read_text(encoding="utf-8"))
    for dugum in ast.walk(agac):
        if not isinstance(dugum, ast.Call):
            continue
        f = dugum.func
        if isinstance(f, ast.Name) and f.id == "open":
            pass
        elif isinstance(f, ast.Attribute) and f.attr == "open":
            sahiplen = f.value
            if isinstance(sahiplen, ast.Name) and sahiplen.id == "os":
                continue  # os.open dosya-tanıtıcısı verir; text/binary kararı fdopen modundadır
            if isinstance(sahiplen, ast.Name) and sahiplen.id in (
                    "fitz", "_fitz", "pymupdf", "pdfplumber", "webbrowser",
                    "Image"):  # aday-88a: PIL.Image.open binary-görüntü yükler (text-open değil)
                continue
        elif isinstance(f, ast.Attribute) and f.attr == "fdopen" and isinstance(f.value, ast.Name) and f.value.id == "os":
            pass  # mod ikinci argümandır; aşağıda 'b' yoksa ve encoding yoksa işaretlenir
        else:
            continue
        kelimeler = {k.arg for k in dugum.keywords if k.arg}
        if "encoding" in kelimeler:
            continue
        mod = None
        if isinstance(f, ast.Attribute) and dugum.args and \
                isinstance(dugum.args[0], ast.Constant):
            # Path.open: mode İLK konumsal-argümandır (self = yol).
            mod = dugum.args[0].value
        elif len(dugum.args) >= 2 and isinstance(dugum.args[1], ast.Constant):
            mod = dugum.args[1].value
        if "mode" in kelimeler:
            mod = next(k.value.value for k in dugum.keywords
                       if k.arg == "mode" and isinstance(k.value, ast.Constant))
        if isinstance(mod, str) and "b" in mod:
            continue
        kalinti.append(f"{Path(dosya).name}:L{dugum.lineno}")
    return kalinti


def test_encoding_siz_text_open_kalmadi():
    assert _text_open_kalinti(v44.__file__) == []
    assert _text_open_kalinti(ma.__file__) == []
    # Düzeltilmiş-site pini (geri-alınırsa görünür olsun)
    assert 'open(json_path, "r", encoding="utf-8")' in MASRC
    # aday-90s: /proc/meminfo-sitesi-silindi — open çağrısı silinen ölü-kod
    # check_available_ram_gb'nin İÇİNDEYDİ (aday-61/62a-kurallarıyla; kullanıcı-
    # onaylı DIŞ-ANALİZ-12 ölü-kod temizliği). Encoding-düzeltmesinin kendisi
    # geri-alınmadı — taşıyıcı-fonksiyon-gitti. json_path-pini-yerinde-kalır.
    assert "/proc/meminfo" not in MASRC
