# aday-121 pinleri — DIŞ-ANALİZ-13 düzeltmeleri: (1) finish_reason thread-local,
# (3) handler-seviye-senkronu, (5) veri-dizini-fallback loglu.
# Yama-2 REDDİ (pypdfium2→PyMuPDF önerisi): "pypdfium2" mesajı aday-91 F6'nın
# bilinçli-kararı (fitz→pypdfium2 shim; PyMuPDF-AGPL-reasons-with-çıkartıldı) —
# negatif-pin: karara geri-dönüş yasak. Yama-5: iki-taraf-katılıyla uygulanmadı.
import pathlib
import re

KOK = pathlib.Path(__file__).resolve().parents[1]
APP = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")


def blok(metin: str, fon_adi: str) -> str:
    m = re.search(rf"(?m)^[ \t]*{re.escape(fon_adi)}\(", metin)
    assert m, f"{fon_adi} bulunamadı"
    satirlar = metin[m.start():].splitlines(keepends=True)
    parca = [satirlar[0]]
    for satir in satirlar[1:]:
        if satir and not satir[0].isspace():
            break  # sonraki top-level satır → gövde bitti
        parca.append(satir)
    return "".join(parca)


def test_yama1_thread_local():
    assert "_STREAM_STATE = threading.local()" in APP
    # eski-korumasız-global TAMAMEN gitmiş (kalıntı-reference = runtime-NameError riski)
    assert APP.count("_LAST_STREAM_FINISH_REASON") == 0
    s = blok(APP, "def _set_last_finish_reason")
    assert "_STREAM_STATE.finish_reason = reason" in s
    p = blok(APP, "def _pop_last_finish_reason")
    assert 'getattr(_STREAM_STATE, "finish_reason", None)' in p
    assert "_STREAM_STATE.finish_reason = None" in p
    c = blok(APP, "def _clear_last_finish_reason")
    assert "_STREAM_STATE.finish_reason = None" in c
    # aday-85a docstring-i korunur (tarih-kayıt)
    assert "aday-85a" in c
    # aday-90o sayacı yama-DIŞI — dokunulmadı (pin-uyumu)
    assert APP.count('_GROQ_STREAM_DUSUK["value"] += 1') == 1


def test_yama3_handler_senkron():
    assert "_sh.setLevel(_log_level)" in APP
    assert "_sh.setLevel(logging.INFO)" not in APP  # sabit-seviye kalktı


def test_yama4_fallback_loglu():
    d = blok(APP, "def _get_app_data_dir")
    assert "except OSError as e:" in d  # aday-119-notu korunur
    assert "log.warning(" in d
    assert "geçici dizine düşülüyor" in d  # sessiz-fallback-yok (aday-121)
    assert "kalıcı-veri-kaybı-riski" in d


def test_yama2_red_pini_f6():
    # aday-91 F6 kararı YAŞAMALI: fitz-missing mesajı pypdfium2-önerir (shim-yolu)
    assert 'missing.append("pypdfium2")' in APP
    # ve bu-yamaların-etiketleri kodda
    assert APP.count("aday-121") >= 3
