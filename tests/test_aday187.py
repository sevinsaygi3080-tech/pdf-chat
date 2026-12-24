"""aday-187: sayfa-çapa kuyruğu (kural-B) — kapı ve sabit pinleri.

Kural-B hizala_cevap'a PDFCHAT_HAVUZ_SAYFA_CAPA=1 ile girer; varsayılan
KAPALI (aday186 EK-3: skor-0 adayların sıralama-sinyali zayıf). Bu testler
yalnız kapı-sözleşmesini ve sabitleri pinler; uçtan-uca havuz etkisi
tests/benchmark_havuz_vektor ile ölçülür.
"""
import importlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def _temiz_env(monkeypatch):
    monkeypatch.delenv("PDFCHAT_HAVUZ_SAYFA_CAPA", raising=False)


def test_kapi_varsayilan_kapali(monkeypatch):
    _temiz_env(monkeypatch)
    import pdfchat_yerel_anlam as ya
    # aday-193: buradaki importlib.reload KALDIRILDI. Reload modülü yerinde
    # yeniden çalıştırır; SoruTipi enum sınıfı yeniden yaratılır ve alfabetik
    # olarak sonra koşan test_yerel_anlam'ın `SoruTipi is` kimlik
    # karşılaştırmaları kırılır (tam-suite'te 25 FAILED, 2026-12-17).
    # Reload gereksizdi: varsayılan düz sabittir (_HAVUZ_SAYFA_CAPA_VARSAYILAN
    # env'den okunmaz), kapı env'i çağrı-anında okur — temiz env yeterli.
    assert ya._havuz_sayfa_capa_istek() is False
    assert ya._HAVUZ_SAYFA_CAPA_VARSAYILAN is False


def test_kapi_acik_kapali_gecerli(monkeypatch):
    import pdfchat_yerel_anlam as ya
    for ham, beklenen in (("1", True), ("true", True), ("on", True),
                          ("0", False), ("off", False), ("hayır", False),
                          ("", False)):
        monkeypatch.setenv("PDFCHAT_HAVUZ_SAYFA_CAPA", ham)
        assert ya._havuz_sayfa_capa_istek() is beklenen, ham


def test_sabitler_pinli():
    import pdfchat_yerel_anlam as ya
    assert ya._SAYFA_CAPA_SAYFA_ADEDI == 10
    assert ya._SAYFA_CAPA_CUMLE_KESITI == 8
    # vektör-kanalı sabitleri dokunulmadı (aday-179/187 ayrımı)
    assert ya._VEKTOR_PARCA_ADEDI == 10
    assert ya._VEKTOR_PARCA_BENZ_TABANI == 0.45  # aday-204: dilüvasyon engeli
