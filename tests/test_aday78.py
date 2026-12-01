"""aday-78: hata-yakalama kümesi-1 (kullanıcı-getirilen dış-analizden; kod-
kanıtlama + kullanıcı-onayı sonrası).

1) faulthandler → crash.log (native segfault izleri Python-log'a düşmezdi)
2) main() çıkış-kodu koruması (os._exit(_exit_code); eskiden hep 0'dı)
3) _inference_worker except-Exception: dar-tuple dışı istisnalar işçiyi
   sessizce öldürüp çağıranın "sonuç yok" loguna yol açıyordu. 4009
   (_serialize_toml fallback) ve 6177 (IntentTOMLParser graceful) bilinçli
   DOKUNULMADI — bağlamları işçi-değil; genişletme gerçek-bug'ı maskeleyebilirdi.
5) _call_economic_summary_once ağ-çevirisi: ham Timeout/ConnectionError →
   RetryableAPIError (_groq_post ile tutarlı). Zincir-kanıtı: çağrı-zincirlerinde
   RequestException-yakalayıcı yok; uçlar geniş except Exception (UI-komut).
"""
from pathlib import Path

import pytest
import requests

import merged_auxiliary_modules as ma
import pdf_chat_app_v44 as v44

V44 = Path(v44.__file__).read_text(encoding="utf-8")
MA = Path(ma.__file__).read_text(encoding="utf-8")


def test_faulthandler_crash_log():
    assert hasattr(v44, "_crash_log_fh"), "crash.log handle'ı modül-düzeyinde yok"
    assert Path(v44._crash_log_fh.name).name == "crash.log"
    assert "faulthandler.enable(file=_crash_log_fh, all_threads=True)" in V44


def test_cikis_kodu_korumasi():
    assert "_exit_code = 0" in V44
    assert "_exit_code = 1" in V44
    assert "os._exit(_exit_code)" in V44
    assert "os._exit(0)" not in V44, "eski sabit-0 çıkışı kalmamalı"


def test_worker_genisletildi_komsular_korundu():
    # İşçi: geniş-tuple + konteyner + neden-kaydı
    assert 'except Exception as exc:\n                    # aday-78:' in MA
    assert 'log.debug("LLM inference worker istisnası: %s", exc, exc_info=True)' in MA
    assert MA.count("_error_container.append(exc)") == 1
    # Komşular (toml-fallback + parser-graceful) eski dar-tuple ile kalır:
    assert MA.count("except (OSError, ValueError, tomllib.TOMLDecodeError)") == 3
    assert 'log.warning("tomli_w serialize hatası' in MA  # 4009 bağlamı
    assert 'log.warning("IntentTOMLParser hatası' in MA  # 6177 bağlamı


def test_post_cevirisi_pini():
    # Sarma-yapısı: post try-içinde + iki çeviri-dalı (bare-pin substring-
    # olarak sarılı satırı da yakaladığı için yapı-pini kullanılır)
    assert "raise RetryableAPIError(\"Sağlayıcı zaman aşımı\", 0, 5) from e" in V44
    assert "raise RetryableAPIError(f\"Bağlantı hatası: {e}\", 0, 3) from e" in V44
    assert V44.count("response=requests.post(url, headers=headers, json=payload, timeout=timeout, allow_redirects=False)") == 1


@pytest.mark.parametrize("agci_hata,mesaj", [
    (requests.exceptions.Timeout("süre doldu"), "zaman aşımı"),
    (requests.exceptions.ConnectionError("kablu kopuk"), "Bağlantı hatası"),
])
def test_ozet_post_ag_cevirisi_fonksiyonel(monkeypatch, agci_hata, mesaj):
    def patla(*_a, **_k):
        raise agci_hata
    monkeypatch.setattr(v44.requests, "post", patla)
    monkeypatch.setattr(v44, "_enforce_rate_limit", lambda _p: None)
    with pytest.raises(v44.RetryableAPIError) as yakalanan:
        v44._call_economic_summary_once(
            provider="ollama", key="test-anahtar", model="test-model",
            message="merhaba", system="sen bir asistansın",
            cancelled=lambda: False)
    assert mesaj in str(yakalanan.value)
    assert yakalanan.value.status_code == 0
