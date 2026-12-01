"""aday-85: dış-analiz-11 hata-yönetimi bulguları (kod+çalışma-zamanı-kanıtlı).

Kullanıcı-getirilen statik-denetim (2026-11-15) 4 bulgudan 2'si çalışma-zamanında
kanıtlandı (dis-rapor-8 DIŞ-ANALİZ-11 §):
- #1 (85a): finish_reason modül-geneli tek sözlükte; akış pop'a ulaşmadan
  kesilirse bayat değer sonraki isteğe taşınıp yarım-yanıt uyarısını
  bastırıyordu (kanıt: bayat-'stop' + 33-karakter kesik metin → uyarı False;
  temiz-None → True). Çözüm: _clear_last_finish_reason() +
  _worker_streaming başında istek-başı temizlik.
- #2 (85b): ExceptionManager.handle içinde _ui_notify_hook korumasız —
  fırlatan hook asıl hatayı gölgeliyor, fallback'e ulaşılamıyordu (kanıt:
  RuntimeError fırlatan hook + fallback=42 → handle fırlattı). Çözüm:
  try/except + log.warning, fallback'e sürdür.
- #3 (85c): fallback-stratejisi hatası sessiz None'a dönüşüyordu. Çözüm:
  log.error (davranış aynı: None). Not: mevcut stratejiler guard'lı
  (bugün dead-path; gelecek-stratejiler için teşhis-izi).
- #4: StreamingHealthCheck kelime-heuristiği bilinçli-takas (docstring
  "false positive önle") → KOD DEĞİŞMEDİ, yalnız rapor.

85d (ortam paritesi): ortam-kur.sh pytest pini ">=8,<9" — Dockerfile L23
ile birebir (koşum-25 dersi: Docker/venv pytest-sürüm-farkı sahte-kırmızı
üretir).
"""
import inspect
import logging

import pdfchat_errors as pe
from pdfchat_errors import ExceptionManager

import pdf_chat_app_v44 as app

V44SRC = open(app.__file__, encoding="utf-8").read()


class _Yakala(logging.Handler):
    """pytest-8/9-güvenli log-yakalama (Docker-caplog-deseni, kalıcı)."""

    def __init__(self):
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def test_85a_temizle_bayat_degeri():
    """Bayat finish_reason istek-başı temizlikle silinir; pop None döner."""
    # aday-121 pin-evrimi: holder artık thread-local (kalıntı simülasyonu aynı-thread)
    app._STREAM_STATE.finish_reason = "stop"
    app._clear_last_finish_reason()
    assert app._pop_last_finish_reason() is None
    # pop sonrası da None kalır (çift-tüketim-zaten-güvenliydi)
    assert app._pop_last_finish_reason() is None


def test_85a_istek_basi_cagri_noktasi():
    """Pin: temizlik _worker_streaming'in İLK işi (engine=None'dan önce)."""
    d = V44SRC.index("def _worker_streaming")
    c = V44SRC.index("_clear_last_finish_reason()", d)
    e = V44SRC.index("engine = None", d)
    assert d < c < e
    # helper gerçekten mevcut ve _set'in no-op guard'ından bağımsız:
    src = inspect.getsource(app._clear_last_finish_reason)
    assert "_STREAM_STATE.finish_reason = None" in src  # aday-121 pin-evrimi: thread-local


def test_85b_hook_hatasi_golgelemez(monkeypatch):
    """Fırlatan UI-hook asıl hatayı gölgelemez; fallback'e ulaşılır + loglanır."""
    def kotu_hook(msg, level):
        raise RuntimeError("UI köprüsü ölü")

    monkeypatch.setattr(pe, "_ui_notify_hook", kotu_hook)
    lg = logging.getLogger("pdfchat")
    h = _Yakala()
    lg.addHandler(h)
    try:
        sonuc = ExceptionManager.handle(
            pe.APIError("asıl-API-hatası", code="X"), "bağlam85b", fallback=42
        )
    finally:
        lg.removeHandler(h)
    assert sonuc == 42  # aday-85b ÖNCESİ: handle() RuntimeError fırlatıyordu
    uyarilar = [r for r in h.records
                if "UI-bildirim kanalı hata verdi" in r.getMessage()]
    assert uyarilar, "bildirim-kanalı hatası loglanmalıydı"


def test_85c_strateji_hatasi_loglanir(monkeypatch):
    """Strateji-lambdası fırlatırsa: davranış aynı (None) AMA artık log-var."""
    def kotu_strateji(e):
        raise ZeroDivisionError("strateji-bozuk")

    monkeypatch.setitem(
        ExceptionManager.FALLBACK_STRATEGIES, RuntimeError,
        ("warning", kotu_strateji),
    )
    lg = logging.getLogger("pdfchat")
    h = _Yakala()
    lg.addHandler(h)
    try:
        sonuc = ExceptionManager.handle(RuntimeError("deneme85c"), "bağlam85c")
    finally:
        lg.removeHandler(h)
    assert sonuc is None  # davranış aynen korundu
    hatalar = [r for r in h.records
                if r.levelno == logging.ERROR
                and "Fallback stratejisi hata verdi" in r.getMessage()]
    assert hatalar, "strateji-hatası teşhis-izi loglanmalıydı"
