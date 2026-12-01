"""aday-81: uygulama-hata-tipleri + merkezi ExceptionManager (v44'ten birebir).

KULLANIM-AĞACI (aday-81 kaydı): v44 L4950-5104'ten taşındı; bağımlılıklar
yalnız json/tkinter/logging/typing (CONFIG/DATA_DIR/tk-app: YOK — leaf-modül).
UINotifier v44'te KALIR (iscten_after + UIExceptionHandler bağımlılıkları
v44'e özgü; sürüklenmesi kapsam-patlatır). UI-bildirim kanalı hook ile
bağlanır: v44 import-sırasında set_ui_notify_hook(
    lambda msg, level: UINotifier.notify(msg, level)) çağırır — davranış
birebir korunur (handle → aynı-argümanlı notify). Adlar v44'ten ihrak
edilmeye devam eder (v44.AppError, v44.ExceptionManager … geçerli).

Not: aday-66 hijyen-turu merged'deki sessiz-except'leri zaten kapatmıştı
(2026-11-14 gerçek-sayım: merged=0, v44=33-aday — v44-taraması ayrı-oturum
adayı); bu modül ileride merged tarafından da kullanılmaya hazırdır.
"""
from __future__ import annotations

import json
import logging
import tkinter as tk
from typing import Any

# v44 ile AYNI logger-adı: hiyerarşi ve filtreler değişmez.
log = logging.getLogger("pdfchat")

_ui_notify_hook: Any = None


def set_ui_notify_hook(fn: Any) -> None:
    """UI-bildirim kanalını bağlar (v44 import-sırasında UINotifier.sarmalayıcı)."""
    global _ui_notify_hook
    _ui_notify_hook = fn


class AppError(Exception):
    """Uygulama hatası — temel sınıf (Faz 3 exception hiyerarşisi)."""
    pass


class APIError(AppError):
    """API çağrısı hatası (Groq, Ollama, Cohere)."""
    def __init__(
        self,
        message: str,
        code: str = "API_ERROR",
        user_message: str = "",
        recoverable: bool = False,
    ):
        super().__init__(message)
        self.code = code
        self.user_message = user_message
        self.recoverable = recoverable


class RetryableAPIError(APIError):
    """Retry yapılabilir API hatası (429, 500, 503)."""
    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        retry_after: int | None = None,
    ):
        super().__init__(message, code="RETRYABLE")
        self.status_code = status_code
        self.retry_after = retry_after


class NetworkError(AppError):
    """Ağ bağlantı hatası (timeout, connection refused)."""
    pass


class StreamingError(AppError):
    """Streaming akış hatası."""
    pass


class PDFError(AppError):
    """PDF işleme hatası (fitz, pdfplumber)."""
    pass


class CacheError(AppError):
    """Cache (disk/pickle) hatası."""
    pass


class ExceptionManager:
    """Katman 1: Merkezi hata yönetimi — spesifik exception tipleri.

    Bu sınıf, geniş 'except Exception' bloklarını spesifik exception
    tipleriyle değiştirir. Her exception tipi için önceden tanımlanmış
    bir fallback davranışı ve log seviyesi vardır.

    Kullanım:
        try:
            data = json.loads(line)
        except json.JSONDecodeError as e:
            data = ExceptionManager.handle(e, 'JSON parse', fallback={})
    """

    # Exception tipi → (log_level, fallback_fn)
    # log_level: 'debug', 'info', 'warning', 'error'
    # fallback_fn: exception'ı alır, fallback değer döndürür
    FALLBACK_STRATEGIES: dict[type, tuple[str, Any]] = {
        # JSON parsing hataları — kullanıcı etkisi olabilir
        json.JSONDecodeError: ('warning', lambda e: {}),
        # Key erişim hataları — genelde varsayılan değer ile devam
        KeyError: ('info', lambda e: None),
        # Attribute erişim hataları — None döndür, devam et
        AttributeError: ('warning', lambda e: None),
        # Tip uyumsuzluğu — kritik, log.error
        TypeError: ('error', lambda e: None),
        # Değer uyumsuzluğu — fallback değer döndür
        ValueError: ('warning', lambda e: e.args[0] if e.args else ''),
        # İşletim sistemi hataları — dosya/izin sorunları
        OSError: ('error', lambda e: None),
        # Tkinter hataları — widget yok edilmiş, normal
        tk.TclError: ('debug', lambda e: None),
        # Unicode decode hataları — replace ile devam
        UnicodeDecodeError: ('warning', lambda e: ''),
        # Faz 3: Uygulama exception hiyerarşisi
        APIError: ('error', lambda e: None),
        RetryableAPIError: ('warning', lambda e: None),  # retry yapılacak
        NetworkError: ('warning', lambda e: None),  # ağ geçici olabilir
        StreamingError: ('warning', lambda e: None),
        PDFError: ('error', lambda e: None),
        CacheError: ('warning', lambda e: None),
        AppError: ('error', lambda e: None),  # bilinmeyen app hatası
    }

    # Kullanıcıya bildirilecek exception tipleri (kritik)
    USER_NOTIFY_TYPES = {TypeError, OSError, ValueError, APIError, PDFError, AppError}

    @classmethod
    def handle(
        cls,
        exc: Exception,
        context: str,
        fallback: Any = None,
        notify_user: bool | None = None,
    ) -> Any:
        """Exception'ı handle et, fallback değer döndür.

        Args:
            exc: Yakalanan exception
            context: Hata bağlamı (örn. 'JSON parse', 'Widget destroy')
            fallback: Özel fallback değeri (None ise stratejiden alınır)
            notify_user: Kullanıcıya bildir (None ise stratejiye göre)

        Returns:
            Fallback değer — çağıran kod bunu kullanır
        """
        # aday-66 (dr9-S3): tam-tip .get() alt tipleri kaçırıyordu
        # (kanıt: VerifiedPlanPreflightError→ERROR-miss). MRO-sırasıyla
        # EN-ÖZEL strateji seçilir (FileNotFoundError→OSError dahil).
        log_level, default_fallback_fn = ('error', lambda e: None)
        for _tip in type(exc).__mro__:
            if _tip in cls.FALLBACK_STRATEGIES:
                log_level, default_fallback_fn = cls.FALLBACK_STRATEGIES[_tip]
                break

        # Log message
        msg = f"{context}: {exc}"
        if log_level == 'debug':
            log.debug(msg)
        elif log_level == 'info':
            log.info(msg)
        elif log_level == 'warning':
            log.warning(msg)
        elif log_level == 'error':
            # Aday 20 (#6): except bağlamı dışında çağrılırsa exception() iz kaybeder.
            log.error(msg, exc_info=exc.__traceback__ is not None)

        # Kullanıcı bildirimi
        if notify_user is None:
            notify_user = any(isinstance(exc, t) for t in cls.USER_NOTIFY_TYPES)
        if notify_user:
            ui_level = 'error' if log_level == 'error' else 'warning'
            ui_msg = f"⚠ {context}: {str(exc)[:60]}"
            # aday-81: UI kanalı hook ile (UINotifier v44'te kalır; kanal
            # v44 import-sırasında set edilir — davranış birebir).
            if _ui_notify_hook is not None:
                try:
                    _ui_notify_hook(ui_msg, ui_level)
                except Exception as notify_exc:
                    # aday-85b (dış-analiz-11 #2): bildirim-kanalı hatası asıl
                    # hatayı gölgelemesin; handle() fallback'ine ulaşabilsin.
                    log.warning("UI-bildirim kanalı hata verdi (bildirim: %r): %s",
                                ui_msg, notify_exc)

        # Fallback değer döndür
        if fallback is not None:
            return fallback
        try:
            return default_fallback_fn(exc)
        except Exception as fb_exc:
            # aday-85c (dış-analiz-11 #3): strateji hatası sessiz None'a
            # dönüşmesin — teşhis izi logda kalsın (davranış aynı: None).
            log.exception("Fallback stratejisi hata verdi (%s): %s", context, fb_exc)
            return None
