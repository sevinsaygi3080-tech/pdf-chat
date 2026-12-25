"""aday-90o: SSE-düşen-satır-telemetrisi + intent tr_lower (DIŞ-ANALİZ-12 #4+#12).

#4: _parse_groq_stream_line bozuk JSON/şema satırlarını sessizce None ile
yutuyordu → sayaç (_GROQ_STREAM_DUSUK) + consume-bitişinde log
("aday-90o: Groq stream'de N bozuk satır düşürüldü"); iptal-dalında da
pop — bayat-sayaç sonraki stream'e taşınmaz (aday-85a dersi).
#12: üç intent-parser'ı düz .lower() kullanıyordu; "I"→"i" Türkçe'de
"ı" olmalı — "BELGELERİMİ HAZIRLA" girişinde İngilizce-lower "hazirla"
üretilip RED-deseni ("hazırla") KAÇIRILIYORDU → yanlış panel-açılışı.
Artık _tr_lower_onbellekli (I→ı); deseni-İçin-tutarlı.
"""
import logging
import pathlib

import pytest

app = pytest.importorskip("pdf_chat_app_v44")  # src PYTHONPATH ile gelir

_KOK = pathlib.Path(__file__).resolve().parents[1] / "src"
SRC = (_KOK / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
# aday-210: intent ayrıştırıcıları yaprak modüle taşındı; pin iki kaynağı kapsar.
KOMUT_SRC = (_KOK / "pdfchat_komut_ayristirma.py").read_text(encoding="utf-8")

GUI = pytest.mark.skipif(not __import__("os").environ.get("DISPLAY"),
                         reason="X11 gerekli")


# ════════════════ pinler ════════════════

def test_90o_pinleri():
    assert SRC.count("_GROQ_STREAM_DUSUK") == 4  # holder+helper+parser+2-log... sayım-gerçek
    assert SRC.count("def _log_groq_dusuk") == 1
    assert SRC.count('_GROQ_STREAM_DUSUK["value"] += 1') == 1
    assert SRC.count("_log_groq_dusuk()") >= 3  # def+iptal+normal-bitiş
    # intent: düz-lower YOK; üç-yerde tr_lower
    assert (SRC + KOMUT_SRC).count('lowered = sorgu.lower().replace("i\\u0307", "i")') == 0
    assert (SRC + KOMUT_SRC).count("lowered = tr_lower(sorgu)  # aday-90o") == 3


# ════════════════ parser-sayaç ════════════════

def _caplog_bağla(caplog, fn, *args):
    lg = logging.getLogger("pdfchat")
    eski = lg.level
    lg.addHandler(caplog.handler)
    caplog.handler.setLevel(logging.INFO)
    try:
        sonuc = fn(*args)
    finally:
        lg.removeHandler(caplog.handler)
        lg.setLevel(eski)
    return sonuc


def test_90o_parser_bozuk_satir_sayar(caplog):
    app._GROQ_STREAM_DUSUK["value"] = 0
    assert app._parse_groq_stream_line(b"data: {bozuk json") is None
    assert app._GROQ_STREAM_DUSUK["value"] == 1
    # geçerli-satır-sayacı-artırmaz
    gecerli = (b'data: {"choices":[{"delta":{"content":"x"}}]}')
    assert app._parse_groq_stream_line(gecerli) == "x"
    assert app._GROQ_STREAM_DUSUK["value"] == 1
    # non-data ve boş satırlar DÜŞÜK sayılmaz (normal-keep-alive)
    assert app._parse_groq_stream_line(b": keepalive") is None
    assert app._parse_groq_stream_line(b"") is None
    assert app._GROQ_STREAM_DUSUK["value"] == 1
    # log+reset
    mesajlar = _caplog_bağla(caplog, app._log_groq_dusuk)
    assert app._GROQ_STREAM_DUSUK["value"] == 0
    assert any("bozuk satır düşürüldü" in r.getMessage() for r in caplog.records)
    # sıfır-iken log-YAZMAZ
    caplog.clear()
    _caplog_bağla(caplog, app._log_groq_dusuk)
    assert not any("bozuk satır" in r.getMessage() for r in caplog.records)


def test_90o_consume_bitiste_loglar(caplog):
    class _Yanit:
        status_code = 200
        def __init__(self, satirlar):
            self._satirlar = satirlar
            self.kapandi = False
        def iter_lines(self, **kw):
            return iter(self._satirlar)
        def close(self):
            self.kapandi = True

    app._GROQ_STREAM_DUSUK["value"] = 0
    yanit = _Yanit([
        b'data: {"choices":[{"delta":{"content":"selam"}}]}',
        b"data: {kesik",                      # bozuk → sayaç
        b'data: {"choices":[{"delta":{"content":" dunya"}}]}',
        b"data: [DONE]",
    ])
    tokenler: list[str] = []
    tokens, cancelled = _caplog_bağla(
        caplog, app._consume_groq_stream, yanit, tokenler.append, None)
    assert not cancelled and tokens == ["selam", " dunya"] and yanit.kapandi
    assert any("aday-90o" in r.getMessage() and "1 bozuk satır" in r.getMessage()
               for r in caplog.records)
    # sayaç-resetlendi (bayat-taşıma-yok)
    assert app._GROQ_STREAM_DUSUK["value"] == 0


# ════════════════ intent tr_lower ════════════════

def test_90o_intent_tr_lower():
    # İngilizce-lower'da "hazirla" RED-desenini KAÇIRIYORDU → yanlış-True
    assert app._parse_kutuphane_istegi("BELGELERİMİ HAZIRLA") is False
    assert app._parse_kutuphane_istegi("KÜTÜPHANE") is True
    assert app._parse_kutuphane_istegi("belgelerim") is True
    # quiz: I→ı-ile-RED-şema-tutarlı ("KARŞILAŞTIR" İng-lower'da "karşılaştır"→
    # i-bozulup RED-kaçardı; tr_lower'da yakalanır)
    assert app._parse_quiz_istegi("quiz KARŞILAŞTIR") is None
    assert app._parse_quiz_istegi("quiz oluştur") == (None, None)
    assert app._parse_quiz_istegi("5 soruluk quiz") == (5, None)
    assert app._parse_quiz_istegi("3. sayfadan quiz") == (None, 3)
    # yedek: büyük-harf-düzgün
    assert app._parse_yedek_istegi("GERİ YÜKLE") is True
    assert app._parse_yedek_istegi("yedek oluştur") is True
    # ç[ıi]kar-deseni iki-formu-DA-yakalamaya-devam
    assert app._parse_kutuphane_istegi("kütüphaneden çikar") is False
    assert app._parse_kutuphane_istegi("kütüphaneden çıkar") is False
