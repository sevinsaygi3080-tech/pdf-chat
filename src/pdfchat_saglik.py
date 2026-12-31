"""Sistem sağlığı denetimi ve onarım kaydı (2026-11-09 C).

Kullanıcı isteği: uygulama bileşenlerinin durumu TEK tabloda görünsün ve
onarılabilecek bileşenlerin yanında 'Onar' düğmesi olsun. Sohbette
"sistem sağlığı" / "sistem durumu" ile açılan uygulama içi pencere bu
modülün raporunu gösterir.

Kurallar:
- `saglik_raporu` TAMAMEN disktir: ağa çıkmaz, model indirmez, oturum
  açmaz. Eksik bileşen 'uyari/hata' satırıdır; indirme yalnız kullanıcının
  penceredeki Onar düğmesine basmasıyla (açık onay) `saglik_onar` ile yapılır.
- Onarımlar `ONARIMLAR` kaydındadır; her biri pinli kaynak zincirini
  (birincil + Drive aynası, SHA-256) yeniden kullanır — yeni URL yazılmaz.
- API anahtarı ASLA metne konmaz; yalnız var/yok bildirilir.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

import pdfchat_models as _modeller

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()


# ── Satır modeli ────────────────────────────────────────────────────────

@dataclass
class SaglikSatiri:
    """Tek bileşenin tablo satırı: ad, durum, ayrıntı ve opsiyonel onarım."""
    ad: str
    durum: str          # "ok" | "uyari" | "hata"
    ayrinti: str
    onarim: str | None = None   # ONARIMLAR anahtarı; None → düğme yok


DURUM_SIMGELERI = {"ok": "✓", "uyari": "⚠", "hata": "✗"}


# ── Denetimler (yalnız disk) ────────────────────────────────────────────

def _denetle_data(ctx: dict) -> SaglikSatiri:
    user = Path(ctx["data_dir"])
    system = _modeller.system_dir()
    eksik, yazilmiyor = [], []
    for p, ad in ((user, "user"), (system, "system")):
        if not p.exists():
            eksik.append(ad)
        elif not os.access(p, os.W_OK):
            yazilmiyor.append(ad)
    ayrinti = f"user: {user} · system: {system}"
    if yazilmiyor:
        # Aday 10: _onar_data yalnız mkdir yapar; izin sorununu ÇÖZEMEZ.
        # Yanlış "Onar" düğmesi yerine elle müdahale talimatı gösterilir.
        return SaglikSatiri("Data klasörü", "hata",
                            f"yazılabilir değil: {', '.join(yazilmiyor)} — {ayrinti} — "
                            "uygulama içi onarım bunu çözemez; klasör izinlerini elle düzeltin "
                            "(sahibi: chown $USER, yetki: chmod u+rwx)")
    if eksik:
        return SaglikSatiri("Data klasörü", "uyari",
                            f"eksik: {', '.join(eksik)} — {ayrinti}", "data")
    return SaglikSatiri("Data klasörü", "ok", ayrinti)


def _denetle_pdf_motoru(ctx: dict) -> SaglikSatiri:
    try:
        import pdfchat_fitz_compat as _fc

        _fc.uygula()  # idempotent (aday-91 F6: tek-başına-denetimde-bağla)
        import fitz
    except Exception as exc:  # ImportError ve PyMuPDF iç hataları
        return SaglikSatiri("PDF motoru (PyMuPDF)", "hata", f"yüklenemedi: {exc}")
    if getattr(fitz, "__name__", "") == "pdfchat_pdfium_compat":
        return SaglikSatiri("PDF motoru (PyMuPDF)", "ok",
                            "pypdfium2-uyum-katmanı (aday-91 F6; AGPL-bağımlılığı-yok)")
    surum = getattr(fitz, "VersionBind", None) or getattr(fitz, "__version__", "?")
    return SaglikSatiri("PDF motoru (PyMuPDF)", "ok", f"sürüm {surum}")


def _denetle_nltk(ctx: dict) -> SaglikSatiri:
    from pdfchat_models import ensure_nltk, ensure_stopwords
    eksik, ayrintilar = [], []
    for ad, oku, _kaynak in (
        ("punkt_tab", ensure_nltk, "tokenizers/punkt_tab/turkish/"),
        ("stopwords", ensure_stopwords, "corpora/stopwords/turkish"),
    ):
        try:
            durum = oku(False)
        except Exception as exc:
            # Aday 10: bozuk veri ile hiç indirilmemiş veri aynı görünmesin.
            durum = f"yok (okuma hatası: {type(exc).__name__}: {exc})"
        ayrintilar.append(f"{ad}: {durum}")
        if durum.startswith("yok"):
            eksik.append(ad)
    if eksik:
        return SaglikSatiri("NLTK verileri", "uyari",
                            "eksik: " + ", ".join(eksik) + " — " + " · ".join(ayrintilar), "nltk")
    return SaglikSatiri("NLTK verileri", "ok", "punkt_tab + stopwords hazır")


def _denetle_spacy(ctx: dict) -> SaglikSatiri:
    try:
        import spacy
    except Exception:
        return SaglikSatiri("SpaCy modeli (xx_sent_ud_sm)", "uyari",
                            "spaCy paketi yok (isteğe bağlı; cümle bölme regex'e düşer)")
    from pdfchat_models import resolve_spacy_model
    yol, durum = resolve_spacy_model()
    if durum in ("yüklü", "kopyalandı", "yerleşik"):
        return SaglikSatiri("SpaCy modeli (xx_sent_ud_sm)", "ok", f"{durum}: {yol}")
    try:
        kurulu = spacy.util.get_installed_models()
    except Exception:
        kurulu = []
    if "xx_sent_ud_sm" in kurulu:
        return SaglikSatiri("SpaCy modeli (xx_sent_ud_sm)", "ok", "pip kurulumu (xx_sent_ud_sm)")
    return SaglikSatiri("SpaCy modeli (xx_sent_ud_sm)", "uyari",
                        "yok (isteğe bağlı; cümle bölme regex'e düşer)", "spacy")


def _denetle_fastembed(ctx: dict) -> SaglikSatiri:
    try:
        import fastembed  # noqa: F401
    except Exception:
        return SaglikSatiri("FastEmbed ONNX", "uyari",
                            "fastembed paketi yok (semantic search devre dışı; requirements-optional.txt)")
    from pdfchat_models import fastembed_dir, resolve_bundled_fastembed
    if os.environ.get("PDFCHAT_BUNDLED_FASTEMBED"):
        yol, durum = resolve_bundled_fastembed()
        if durum in ("yüklü", "kopyalandı", "yerleşik"):
            return SaglikSatiri("FastEmbed ONNX", "ok", f"{durum}: {yol}")
        return SaglikSatiri("FastEmbed ONNX", "uyari", f"yerleşik model {durum}", "fastembed")
    cache = fastembed_dir()
    # Aday 10: büyük önbellekte tam rglob sayımı sağlık taramasını yavaşlatırdı;
    # varlık bilgisi yeterli — ilk dosyada dur.
    ornek = next((p for p in cache.rglob("*") if p.is_file()), None) if cache.is_dir() else None
    if ornek is not None:
        return SaglikSatiri("FastEmbed ONNX", "ok", f"model önbelleği {cache} (dosyalar var)")
    return SaglikSatiri("FastEmbed ONNX", "uyari",
                        "model önbelleği boş (ilk kullanımda indirilir)", "fastembed")


def _denetle_tiktoken(ctx: dict) -> SaglikSatiri:
    from pdfchat_models import ensure_tiktoken_blob
    durum = ensure_tiktoken_blob(False)
    if durum == "yüklü":
        return SaglikSatiri("tiktoken blob (cl100k_base)", "ok", "blob data klasöründe")
    return SaglikSatiri("tiktoken blob (cl100k_base)", "uyari", durum, "tiktoken")


# Katalog (pdfchat_translate.PAKETLER) en_it'i de içerir; varsayılan küme
# kullanıcı kararıyla tr_en+en_tr+it_en'dir (2026-11-09: "en-it gerek yok")
# ve install_translate_paketleri.py'deki VARSAYILAN_PAKETLER ile aynıdır.
VARSAYILAN_CIFTLER = ("tr_en", "en_tr", "it_en")


def _denetle_ceviri(ctx: dict) -> SaglikSatiri:
    from pdfchat_translate import paket_durumu
    durumlar = {c: paket_durumu(c) for c in VARSAYILAN_CIFTLER}

    yuklu = sorted(c for c, d in durumlar.items() if d == "yüklü")
    bozuk = sorted(c for c, d in durumlar.items() if d == "bozuk")
    eksik = sorted(c for c, d in durumlar.items() if d == "yok")
    if bozuk:
        ayrinti = "bozuk: " + ", ".join(bozuk)
        if eksik:
            ayrinti += " · eksik: " + ", ".join(eksik)
        return SaglikSatiri("Çeviri paketleri (Argos)", "hata", ayrinti, "ceviri")
    if eksik:
        on = f"yüklü: {', '.join(yuklu)} · " if yuklu else ""
        return SaglikSatiri("Çeviri paketleri (Argos)", "uyari",
                            on + "eksik: " + ", ".join(eksik), "ceviri")
    return SaglikSatiri("Çeviri paketleri (Argos)", "ok", "yüklü: " + ", ".join(yuklu))


def _varsayilan_gguf_denetleyici() -> list:
    kok = _modeller.system_dir() / "models"
    if not kok.is_dir():
        return []
    bulunan = []
    for p in sorted(kok.glob("*.gguf")):
        try:
            bulunan.append((str(p), p.stat().st_size))
        except OSError:
            continue
    return bulunan


def _denetle_gguf(ctx: dict) -> SaglikSatiri:
    denetleyici = ctx["gguf_denetleyici"] or _varsayilan_gguf_denetleyici
    try:
        bulunan = list(denetleyici() or [])
    except Exception as exc:
        return SaglikSatiri("GGUF modeli", "uyari", f"denetlenemedi: {exc}")
    if not bulunan:
        return SaglikSatiri("GGUF modeli", "uyari",
                            "yok (isteğe bağlı; otomatik indirme kapalı, regex fallback aktif)")
    liste = ", ".join(f"{Path(p).name} ({s / 1048576:.0f} MB)" for p, s in bulunan[:3])
    if len(bulunan) > 3:
        liste += f" · +{len(bulunan) - 3} dosya"
    return SaglikSatiri("GGUF modeli", "ok", liste)


def _denetle_ocr(ctx: dict) -> SaglikSatiri:
    exe = shutil.which("tesseract")
    if not exe:
        return SaglikSatiri("OCR (Tesseract)", "uyari",
                            "tesseract yok (taranmış PDF'ler için: apt install "
                            "tesseract-ocr tesseract-ocr-tur)")
    try:
        import pytesseract  # noqa: F401
    except Exception:
        return SaglikSatiri("OCR (Tesseract)", "uyari", f"{exe} var; pytesseract paketi yok")
    # Aday 10: binary tek başına yetmez; Türkçe dil paketi (tur) yoksa Türkçe
    # OCR sessizce bozuk sonuç üretir. --list-langs ile açıkça denetlenir.
    # Aday 20 (#9): --list-langs başarısızsa sessiz 'ok' yerine açık uyarı.
    try:
        _lr = subprocess.run([exe, "--list-langs"], capture_output=True,
                             text=True, timeout=5)
    except Exception:
        return SaglikSatiri("OCR (Tesseract)", "uyari",
                            f"{exe} var ama --list-langs çalışmadı; Türkçe OCR "
                            "doğrulanamadı")
    if _lr.returncode != 0:
        return SaglikSatiri("OCR (Tesseract)", "uyari",
                            f"{exe} --list-langs hata verdi (kod {_lr.returncode}); "
                            "kurulum bozuk olabilir")
    diller = _lr.stdout or ""
    if diller and "tur" not in diller.split():
        return SaglikSatiri("OCR (Tesseract)", "uyari",
                            f"{exe} var ama Türkçe dil paketi yok "
                            "(apt install tesseract-ocr-tur); Türkçe OCR hatalı sonuç üretebilir")
    return SaglikSatiri("OCR (Tesseract)", "ok", exe)


def _denetle_anahtar(ctx: dict) -> SaglikSatiri:
    denetleyici = ctx["anahtar_denetleyici"]
    if denetleyici is not None:
        try:
            var = bool(denetleyici())
        except Exception:
            var = False
    else:
        var = bool(os.environ.get("GROQ_API_KEY"))
    if var:
        # Anahtarın kendisi ASLA gösterilmez (gizlilik kuralı).
        return SaglikSatiri("Groq API anahtarı", "ok", "tanımlı (gizli tutulur)")
    return SaglikSatiri("Groq API anahtarı", "uyari",
                        "tanımlı değil (çevrimdışı mod; Ayarlar'dan Groq anahtarı eklenebilir)")


def _denetle_dnd(ctx: dict) -> SaglikSatiri:
    """Sürükle-bırak satırı: aktifse ok, paket/ikili yoksa isteğe bağlı uyarısı."""
    denetleyici = ctx.get("dnd_denetleyici")
    if denetleyici is not None:
        try:
            aktif, bilgi = denetleyici()
        except Exception as exc:
            return SaglikSatiri("Sürükle-bırak (tkdnd)", "uyari", f"denetlenemedi: {exc}")
        if aktif:
            return SaglikSatiri("Sürükle-bırak (tkdnd)", "ok", str(bilgi))
        return SaglikSatiri("Sürükle-bırak (tkdnd)", "uyari", str(bilgi))
    try:
        import tkinterdnd2  # noqa: F401
    except Exception:
        return SaglikSatiri("Sürükle-bırak (tkdnd)", "uyari",
                            "tkinterdnd2 paketi yok (isteğe bağlı; dosya düğmesi kullanılır)")
    return SaglikSatiri("Sürükle-bırak (tkdnd)", "ok",
                        "tkinterdnd2 kurulu (uygulama açılışında etkinleşir)")


_RAPOR_KILIDI = threading.Lock()

_SIRA = (
    _denetle_data, _denetle_pdf_motoru, _denetle_ceviri, _denetle_nltk,
    _denetle_spacy, _denetle_fastembed, _denetle_tiktoken, _denetle_gguf,
    _denetle_ocr, _denetle_anahtar, _denetle_dnd,
)


def saglik_raporu(data_dir=None, gguf_denetleyici=None, anahtar_denetleyici=None,
                  dnd_denetleyici=None) -> list:
    """Tüm bileşen satırlarını diski okuyarak üretir (ağ YOK, indirme YOK)."""
    ctx = {
        # Aday 10: varsayılan çalışma dizini değil, uygulamanın gerçek data kökü.
        "data_dir": Path(data_dir) if data_dir else Path(_modeller.system_dir()).parent,
        "gguf_denetleyici": gguf_denetleyici,
        "anahtar_denetleyici": anahtar_denetleyici,
        "dnd_denetleyici": dnd_denetleyici,
    }
    with _RAPOR_KILIDI:
        return [b(ctx) for b in _SIRA]


# ── Onarım kaydı (yalnız açık kullanıcı onayıyla çağrılır) ─────────────

def _onar_data(durum_bildir, data_dir) -> None:
    from pdfchat_translate import translate_kok
    durum_bildir("Data klasörleri oluşturuluyor…")
    hedefler = [
        Path(data_dir) if data_dir else Path("."),
        _modeller.system_dir(),
        translate_kok(),
        _modeller.nltk_dir(),
        _modeller.spacy_model_dir(),
        _modeller.fastembed_dir(),
        _modeller.tiktoken_cache_dir(),
        _modeller.system_dir() / "models",
        _modeller.system_dir() / "config",
    ]
    for p in hedefler:
        p.mkdir(parents=True, exist_ok=True)
    durum_bildir("Data klasörleri hazır")


def _onar_nltk(durum_bildir, data_dir) -> None:
    from pdfchat_models import ensure_nltk, ensure_stopwords
    durum_bildir("NLTK punkt_tab indiriliyor (pinli zincir)…")
    ensure_nltk(True)
    durum_bildir("NLTK stopwords indiriliyor (pinli zincir)…")
    ensure_stopwords(True)


def _onar_spacy(durum_bildir, data_dir) -> None:
    from pdfchat_models import ensure_spacy
    durum_bildir("SpaCy modeli hazırlanıyor (kopya/indirme)…")
    ensure_spacy()


def _onar_fastembed(durum_bildir, data_dir) -> None:
    from pdfchat_models import ensure_fastembed
    durum_bildir("FastEmbed modeli indiriliyor (pinli HF revizyonu)…")
    ensure_fastembed(True)


# Aday 10: ensure_* üreticisinin başarı önekleri tek sabitte; yazım değişirse
# üretici ve tüketicisi birlikte güncellenir.
_TIKTOKEN_OK_ONEKLERI = ("yüklü", "indirildi")


def _onar_tiktoken(durum_bildir, data_dir) -> None:
    from pdfchat_models import ensure_tiktoken_blob
    durum_bildir("tiktoken blob indiriliyor (pinli kaynak + ayna)…")
    sonuc = ensure_tiktoken_blob(True)
    if not sonuc.startswith(_TIKTOKEN_OK_ONEKLERI):
        raise RuntimeError(f"tiktoken blob indirilemedi: {sonuc}")


def _onar_ceviri(durum_bildir, data_dir) -> None:
    from pdfchat_translate import paket_durumu, paket_indir
    eksikler = [c for c in VARSAYILAN_CIFTLER if paket_durumu(c) != "yüklü"]
    if not eksikler:
        durum_bildir("Çeviri paketleri zaten tam")
        return
    for c in eksikler:
        durum_bildir(f"Çeviri paketi indiriliyor: {c}…")
        paket_indir(c)


ONARIMLAR = {
    "data": _onar_data,
    "nltk": _onar_nltk,
    "spacy": _onar_spacy,
    "fastembed": _onar_fastembed,
    "tiktoken": _onar_tiktoken,
    "ceviri": _onar_ceviri,
}


def saglik_onar(onarim_id: str, durum_bildir=None, data_dir=None) -> None:
    """Tek onarımı çalıştırır; başarısızlıkta exception yükseltir.

    `durum_bildir(mesaj)` ilerlemeyi arayüze taşır (iş parçacığı → kuyruk).
    İndirme içeren onarımlar YALNIZ penceredeki Onar düğmesinin açık
    onayıyla çağrılmalıdır; bu işlev kendi başına onay sormaz.
    """
    fn = ONARIMLAR.get(onarim_id)
    if fn is None:
        raise ValueError(f"bilinmeyen onarım: {onarim_id}")
    bildir = durum_bildir or (lambda m: None)
    fn(bildir, Path(data_dir) if data_dir else None)
