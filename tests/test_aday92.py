"""aday-92: KVKK-bulguları D1 (Cohere-deprecated-uyarısı) + D2 (dış-aktarım
tek-seferlik onay-kapısı) — kullanıcı-"devam et"=onay 2026-11-17.

D1: seçilen-sağlayıcı-Cohere → işlem-başına-BİR log.warning (deprekasyon
kanıtı: 2026-11-16-dış-analiz — resmî sayfa; 15.09.2025).
D2: _call_economic_summary_once-tek-chokepoint öncesi kapı: yerel-ollama
(localhost/127.0.0.1/::1) ve mevcut-onay-bayrağı diyalogsuz; UI-hook-None
(test/headless) davranış-korunur; onay → bayrak save_settings ile KALICI;
red → RuntimeError ("KVKK dış-aktarım onayı verilmedi") — istek GÖNDERİLMEZ.
Kaynak-kanıtlar: dogrulama/kvkk-veri-akis-degerlendirme-20261117.md (D1-D5).
"""
import logging
import pathlib
import pytest

KOK = pathlib.Path(__file__).resolve().parents[1]

import pdf_chat_app_v44 as v44


class _Toplayici(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.kayitlar: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.kayitlar.append(record)


@pytest.fixture()
def temiz_ortam(monkeypatch):
    """D2-determinizm: ayar-dosyası-örneklemesi (save→load-DÖNGÜSÜ; gerçek-
    persistence-semantiği) + save-yakalayıcı + hook-None."""
    monkeypatch.setattr(v44, "_test_ortami", lambda: False)   # gate-testi: kaçış-kapalı
    ayar: dict = {}
    kayit: dict = {}

    def _save(d):
        ayar.clear()
        ayar.update(d)
        kayit.update(d)
        return True

    monkeypatch.setattr(v44, "load_settings", lambda: dict(ayar), raising=True)
    monkeypatch.setattr(v44, "save_settings", _save)
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", None, raising=True)
    return kayit


def test_92_d1_cohere_deprecated_uyari_bir_kez(monkeypatch, temiz_ortam):
    monkeypatch.setattr(v44, "_COHERE_UYARILDI", False, raising=False)
    cagri: dict = {"n": 0}

    def _patla(*a, **k):
        cagri["n"] += 1
        raise v44.requests.exceptions.ConnectionError("aday-92-test")

    monkeypatch.setattr(v44.requests, "post", _patla)
    topl = _Toplayici()
    kayitci = logging.getLogger("pdfchat")
    kayitci.addHandler(topl)
    try:
        for _ in range(2):  # İKİ-cağrı → UYARI-BİR-KEZ
            with pytest.raises(v44.RetryableAPIError):
                v44._call_economic_summary_once("cohere", "anahtar", "model",
                                                "soru", "sistem", lambda: False)
    finally:
        kayitci.removeHandler(topl)
    uyari = [r for r in topl.kayitlar if "deprecated" in r.getMessage()]
    assert len(uyari) == 1, [r.getMessage() for r in topl.kayitlar]
    assert "15.09.2025" in uyari[0].getMessage()
    assert cagri["n"] == 2                     # kapı-UI-yok-ORTAMDA-GEÇER (hook-None)


def test_92_d2_yerel_ollama_karari(monkeypatch):
    for url, beklenen in (("http://localhost:11434", True),
                          ("http://127.0.0.1:11434", True),
                          ("https://ollama.com", False),
                          ("http://192.168.1.5:11434", False)):
        monkeypatch.setattr(v44, "_ollama_base_url", lambda u=url: u, raising=True)
        assert v44._ollama_yerel_mi() is beklenen, url


def test_92_d2_gate_kararlari(monkeypatch, temiz_ortam):
    # bayrak-KALICI → diyalogsuz (hook-sentinel-HİÇ-çağrılmaz)
    monkeypatch.setattr(v44, "load_settings",
                        lambda: {v44.DIS_AKTARIM_ONAYI_AYAR: True}, raising=True)

    def _yasak(_s):
        raise AssertionError("bayraklı-halde-diyalog-çağrılmamalı")

    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", _yasak, raising=True)
    assert v44._dis_aktarim_onayi_iste("groq") is True
    # UI-olmayan-ortam (hook-None; temiz_ortam) → davranış-korunur
    monkeypatch.setattr(v44, "load_settings", lambda: {}, raising=True)
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", None, raising=True)
    assert v44._dis_aktarim_onayi_iste("groq") is True
    # diyalog-RED
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", lambda _s: False, raising=True)
    assert v44._dis_aktarim_onayi_iste("groq") is False
    # diyalog-ONAY → bayrak-kaydedilir
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", lambda _s: True, raising=True)
    assert v44._dis_aktarim_onayi_iste("groq") is True
    assert temiz_ortam.get(v44.DIS_AKTARIM_ONAYI_AYAR) is True
    # yerel-ollama → bayrak/olmadan-diyalogsuz
    monkeypatch.setattr(v44, "_ollama_base_url",
                        lambda: "http://localhost:11434", raising=True)
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI",
                        lambda _s: (_ for _ in ()).throw(AssertionError("yerel-sormaz")),
                        raising=True)
    assert v44._dis_aktarim_onayi_iste("ollama") is True


def test_92_d2_red_isteden_once_kesilir(monkeypatch, temiz_ortam):
    def _yasak(*a, **k):
        raise AssertionError("ağ-çağrısı-OLMAMALI")

    monkeypatch.setattr(v44.requests, "post", _yasak)
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", lambda _s: False, raising=True)
    with pytest.raises(RuntimeError, match="KVKK dış-aktarım onayı"):
        v44._call_economic_summary_once("groq", "anahtar", "model",
                                        "soru", "sistem", lambda: False)
    assert v44.DIS_AKTARIM_ONAYI_AYAR not in temiz_ortam   # red → bayrak-YOK


def test_92_d2_onay_kalici_ikinci_sorusuz(monkeypatch, temiz_ortam):
    sayac = {"hook": 0, "post": 0}

    def _onayla(_s):
        sayac["hook"] += 1
        return True

    def _patla(*a, **k):
        sayac["post"] += 1
        raise v44.requests.exceptions.ConnectionError("aday-92-test")

    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", _onayla, raising=True)
    monkeypatch.setattr(v44.requests, "post", _patla)
    for _ in range(2):
        with pytest.raises(v44.RetryableAPIError):
            v44._call_economic_summary_once("groq", "anahtar", "model",
                                            "soru", "sistem", lambda: False)
    assert sayac["hook"] == 1                              # İKİNCİ-sorusuz (bayrak)
    assert sayac["post"] == 2                              # istekler-gitti
    assert temiz_ortam.get(v44.DIS_AKTARIM_ONAYI_AYAR) is True


def test_92_d2_kaynak_pinleri():
    kaynak = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    # D1
    assert "_COHERE_UYARILDI = False" in kaynak
    assert "aday-92 D1: Cohere sağlayıcısı resmî olarak deprecated" in kaynak
    # D2-çekirdek
    assert 'DIS_AKTARIM_ONAYI_AYAR = "kvkk_dis_aktarim_onayi"' in kaynak
    assert "def _dis_aktarim_onayi_iste" in kaynak
    assert "def _ollama_yerel_mi" in kaynak
    assert 'RuntimeError("KVKK dış-aktarım onayı verilmedi; istek gönderilmedi.")' in kaynak
    assert "_DIS_AKTARIM_ONAYI = self._kvkk_dis_aktarim_onayi" in kaynak
    assert "def _test_ortami() -> bool:" in kaynak           # test-kaçışı-yerinde
    assert "if documents and _test_ortami():" not in kaynak
    assert "threading.current_thread() is threading.main_thread():" in kaynak
    # Belge-metni aktarımı açık seçim gerektirir; eski diyalog belgesiz
    # isteklere geriye uyum için kalır.
    assert "def _kvkk_dis_aktarim_onayi(" in kaynak
    assert "messagebox.askyesno" in kaynak
    assert "_ui_metin(_ui_dili(), \"izin_sohbet\")" in kaynak
    assert 'else _ui_metin(_ui_dili(), "belge_hatirla_tek")' in kaynak
    assert "self._iscten_after(0, _sor)" in kaynak
    assert "olay.wait(timeout=600.0)" in kaynak
    assert '_ui_metin(_ui_dili(), "belge_metni_gonderilsin")' in kaynak
    assert "http://localhost:11434" in kaynak
