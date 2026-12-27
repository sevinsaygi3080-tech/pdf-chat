"""aday-188: havuz-rerank (e5-large) — kapı, sabit ve yerel-varlık pinleri.

Kural: PDFCHAT_HAVUZ_RERANK=1 ile hizala_cevap ilk-10 uygun adayı e5
kosinüsüyle yeniden sıralar. **Varsayılan AÇIK** (aday-214 onay).
Motor yalnız YEREL model varsa kurulur (ağ ASLA başlamaz); yoksa sıra
aynen korunur. Uçtan-uça etki tests/benchmark_havuz_vektor ile ölçülür
(aday186 faz-2 kanıtı: aynı havuzda e5 çapa-top1 %31→%59).
Kısa özet: aday-214 iki bağımsız 188-çift ölçümde rerank'ın +9 ilk-madde
kazancını doğruladı; varsayılan AÇIK yapıldı.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def test_kapi_varsayilan_acik(monkeypatch):
    monkeypatch.delenv("PDFCHAT_HAVUZ_RERANK", raising=False)
    import pdfchat_yerel_anlam as ya
    assert ya._havuz_rerank_istek() is True
    assert ya._HAVUZ_RERANK_VARSAYILAN is True


def test_kapi_degerleri(monkeypatch):
    import pdfchat_yerel_anlam as ya
    for ham, beklenen in (("1", True), ("true", True), ("0", False),
                          ("off", False), ("hayır", False), ("", True)):
        # boş string → varsayılan (AÇIK, aday-214 onay)
        monkeypatch.setenv("PDFCHAT_HAVUZ_RERANK", ham)
        assert ya._havuz_rerank_istek() is beklenen, ham


def test_sabitler_pinli():
    import pdfchat_yerel_anlam as ya
    # K=5 (aday-190 süpürmesi): K10 sayfa-kazanımını korur, ilk-madde
    # bedelini yarıya indirir; dogrulama/aday190 kaydına bakınız.
    assert ya._RERANK_KESIT_ADEDI == 5
    assert ya._E5_MODEL_ADI == "intfloat/multilingual-e5-large"


def test_e5_yerel_degilse_motor_none(monkeypatch, tmp_path):
    """Model kasası boşken motor kurulmaz ve None döner (ağ-yok sözleşmesi)."""
    import pdfchat_yerel_anlam as ya
    monkeypatch.setenv("PDFCHAT_E5_KASA", str(tmp_path / "bos-kasa"))
    monkeypatch.setattr(ya, "_E5_RERANK_KUTUSU", [None, "denenmedi"])
    assert ya._e5_yerel_mi() is False
    assert ya._e5_motoru() is None
    assert ya._E5_RERANK_KUTUSU[1] == "yok"


def test_benzerlikler_motorsuz_none(monkeypatch, tmp_path):
    """Motor kurulamazsa benzerlik listesi None — sıra korunur."""
    import pdfchat_yerel_anlam as ya
    monkeypatch.setenv("PDFCHAT_E5_KASA", str(tmp_path / "bos-kasa"))
    monkeypatch.setattr(ya, "_E5_RERANK_KUTUSU", [None, "denenmedi"])
    assert ya._e5_benzerlikler("soru", ["cümle"]) is None
