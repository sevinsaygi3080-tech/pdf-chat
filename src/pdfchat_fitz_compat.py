"""fitz → pymupdf uyum katmanı (PyMuPDF 1.24+ ad değişikliği).

PyMuPDF 1.24'ten itibaren resmî modül adı ``pymupdf``; eski ``fitz`` adı
yalnız uyumluluk takma adıdır ve her process'te bir kez

    warning: The `fitz` API is deprecated and will be removed in future.
    Use `import pymupdf` instead.

uyarısı basar. Kod tabanında 90+ ``import fitz`` noktası vardır; hepsini
değiştirmek yerine bu katman, herhangi bir kod ``import fitz`` yapmadan
ÖNCE çağrıldığında ``sys.modules['fitz']`` doğrudan pymupdf modülüne
bağlanır: uyarı hiç oluşmaz ve tüm ``fitz.*`` çağrıları birebir aynı
modüle gider (sınıflar aynı nesnelerdir; FileDataError gibi istisnalar
iki isimde de aynı türdür).

pymupdf modülü bulunamazsa (çok eski PyMuPDF) hiçbir şey yapılmaz;
davranış bugünkü gibi kalır (uyarılı fitz). uygula() idempotenttir ve
durumu her çağrıda süreçten türetir (önbellek yok). Ağ erişimi yoktur.
"""
from __future__ import annotations

import os
import sys


def uygula() -> str:
    """fitz adını seçilen motora bağlar; idempotent, tek seferlik bağlama.

    aday-91 F1 (AGPL-göçü kapısı): PDFCHAT_PDF_ENGINE=pypdfium2 iken
    ``sys.modules['fitz']`` pypdfium2-arka-yüklü uyum-katmanına
    (pdfchat_pdfium_compat) bağlanır; motor-YOKSA meşru-düşüş-pymupdf'e
    (dönüş-değerinde-görünür). Varsayılan 'pymupdf' = mevcut-davranış.

    Dönen durum: 'fitz → pymupdf bağlandı' / 'fitz → pypdfium2 bağlandı
    (aday-91 F1)' / 'fitz → pypdfium2 düşüldü (aday-91 F6: pymupdf yok)' /
    'atlandı (fitz zaten yüklü; uyarı verilmiş olabilir)' /
    'yok (pymupdf + pypdfium2 bulunamadı; eski fitz kullanılır)'.

    aday-91 F6 (otomatik-geri-düşme; kullanıcı-kararı): pymupdf-istenen-
    motor-AMA-kurulu-değilse (temiz-kurulum; requirements'tan-çıkartıldı)
    pypdfium2-shim'e-düşer — aynı-API-yüzeyi-(F1..F5-parite-kanitli).
    Açıkça PDFCHAT_PDF_ENGINE=pymupdf verilirse düşüş-şeridi-sessiz-çalışır
    (env-değeri-pymupdf-zaten-default; istisna-yok).
    """
    mevcut = sys.modules.get("fitz")
    engine = os.environ.get("PDFCHAT_PDF_ENGINE", "pymupdf").strip().lower()
    if engine == "pypdfium2":  # noqa: SIM114 (iki-şerit-ayrı-dönüş-değerli)
        try:
            import pdfchat_pdfium_compat as uyum
        except ImportError:
            # pypdfium2-kurulu-değil → meşru-düşüş (paket-kararı F6'da)
            pass
        else:
            if mevcut is uyum:
                return "fitz → pypdfium2 bağlı"
            if mevcut is None:
                sys.modules["fitz"] = uyum
                return "fitz → pypdfium2 bağlandı (aday-91 F1)"
            # Kimliği sonradan değiştirmek iki kimlik yaratır.
            return "atlandı (fitz zaten yüklü; uyarı verilmiş olabilir)"
    try:
        import pymupdf
    except ImportError:  # çok eski PyMuPDF: yalnız fitz var
        pass
    else:
        return _pymupdf_bagla(mevcut, pymupdf)
    # ── aday-91 F6: otomatik-geri-düşme (kullanıcı-kararı 2026-11-17) ──
    # pymupdf-YOK (temiz-kurulum) → pypdfium2-shim'e-düş.
    try:
        import pdfchat_pdfium_compat as uyum
    except ImportError:
        return "yok (pymupdf + pypdfium2 bulunamadı; eski fitz kullanılır)"
    if mevcut is uyum:
        return "fitz → pypdfium2 bağlı"
    if mevcut is None:
        sys.modules["fitz"] = uyum
        return "fitz → pypdfium2 düşüldü (aday-91 F6: pymupdf yok)"
    return "atlandı (fitz zaten yüklü; uyarı verilmiş olabilir)"
    return _pymupdf_bagla(mevcut)


def _pymupdf_bagla(mevcut: object, pymupdf: object) -> str:
    """F6-yardımcı: pymupdf-modülünü-bağla (eski-davranış; durum-değerleri-aynı)."""
    if mevcut is pymupdf:
        return "fitz → pymupdf bağlı"
    if mevcut is not None:
        # Gerçek fitz zaten içe aktarıldıysa uyarı verilmiş demektir;
        # modül kimliğini sonradan değiştirmek iki kimlik yaratır.
        return "atlandı (fitz zaten yüklü; uyarı verilmiş olabilir)"
    sys.modules["fitz"] = pymupdf
    return "fitz → pymupdf bağlandı"
