"""aday-95: B2 (shim _Belge.is_pdf — table_evidence AttributeError) + B3
(D2-kapsam-tamamlama: tüm-LLM-çağrı-yollarına onay-kapısı) — kullanıcı-kararı
"B2+B3 şimdi, B1 ertele" (2026-11-17).

B2: shim-motorunda _Belge.is_pdf yoktu → pdfchat_table_evidence L213/L346
    AttributeError (kullanıcı-log-kanıtı 20:54:05/20:57:29; fallback-düzgündü).
    Yama: is_pdf=True sınıf-özniteliği (shim yalnız-PDF-açar).
B3: aday-92 D2-kapısı yalnız _call_economic_summary_once'daydı; call_groq /
    call_groq_streaming / call_ollama / call_ollama_streaming kapı-DIŞIydı
    (kullanıcı-log-kanıtı: Ollama HTTP-402 diyalogsuz gitti). Yama: 4-çağrı-
    yerinde aynı-kapı-deseni (red → RuntimeError; istek GÖNDERİLMEZ).
B1 (belgelendi-ERTELENDİ): shim-dict kelime-düzeni (baseline-jitter satır-
    gruplaması + x-sort okuma-sırası) — sentetik-fikstür-kanıtı dis-raporda;
    gerçek-tez-PDF ataçması sonrası yama-turu.
"""
import pathlib
import subprocess
import sys
import os

import pytest

KOK = pathlib.Path(__file__).resolve().parents[1]

import pdf_chat_app_v44 as v44


@pytest.fixture()
def temiz_ortam(monkeypatch):
    """aday-92-deseni: gate-testi-kaçış-kapalı + sahte-ayar-döngüsü + hook-None."""
    monkeypatch.setattr(v44, "_test_ortami", lambda: False)
    ayar: dict = {}

    def _save(d):
        ayar.clear()
        ayar.update(d)
        return True

    monkeypatch.setattr(v44, "load_settings", lambda: dict(ayar), raising=True)
    monkeypatch.setattr(v44, "save_settings", _save)
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", None, raising=True)
    return ayar


_KVKK_HATA = "KVKK dış-aktarım onayı verilmedi; istek gönderilmedi."


def test_95_b3_groq_onay_red_istek_yok(monkeypatch, temiz_ortam):
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", lambda sag: False, raising=True)
    cagri: dict = {"n": 0}

    def _patla(*a, **k):
        cagri["n"] += 1
        raise AssertionError("ağ-isteği-kapı-sonrası-olmamalı")

    monkeypatch.setattr(v44, "_post_groq_with_budget", _patla)
    with pytest.raises(RuntimeError, match="KVKK dış-aktarım onayı"):
        v44.call_groq("anahtar", "model",
                      [{"role": "user", "content": "soru"}], "sistem")
    with pytest.raises(RuntimeError, match="KVKK dış-aktarım onayı"):
        v44.call_groq_streaming("anahtar", "model",
                                [{"role": "user", "content": "soru"}],
                                "sistem", lambda t: None, lambda s: None)
    assert cagri["n"] == 0                    # İSTEK-GÖNDERİLMEDİ


def test_95_b3_ollama_onay_red_istek_yok(monkeypatch, temiz_ortam):
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", lambda sag: False, raising=True)
    monkeypatch.setattr(v44, "_ollama_base_url",
                        lambda: "https://ollama.com", raising=True)
    def _patla(*a, **k):
        raise AssertionError("ağ-isteği-kapı-sonrası-olmamalı")
    monkeypatch.setattr(v44, "_get_ollama_session", _patla)
    monkeypatch.setattr(v44, "_enforce_rate_limit", _patla)
    with pytest.raises(RuntimeError, match="KVKK dış-aktarım onayı"):
        v44.call_ollama("anahtar", "model",
                        [{"role": "user", "content": "soru"}], "sistem")
    with pytest.raises(RuntimeError, match="KVKK dış-aktarım onayı"):
        v44.call_ollama_streaming("anahtar", "model",
                                  [{"role": "user", "content": "soru"}],
                                  "sistem", lambda t: None, lambda s: None)


def test_95_b3_yerel_ollama_diyalogsuz_gecer(monkeypatch, temiz_ortam):
    """hook=False BİLE olsa yerel-taban → kapı-GEÇER (aday-92-D2-kararı-korunur);
    kapı-sonrası-ilk-işleme-ulaşma = geçti-kanıtı."""
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", lambda sag: False, raising=True)
    monkeypatch.setattr(v44, "_ollama_base_url",
                        lambda: "http://localhost:11434", raising=True)
    def _patla(*a, **k):
        raise AssertionError("kapı-sonrası-ulaşıldı (yerel-diyalogsuz-✓)")
    monkeypatch.setattr(v44, "_enforce_rate_limit", _patla)
    with pytest.raises(AssertionError):
        v44.call_ollama_streaming("anahtar", "model",
                                  [{"role": "user", "content": "soru"}],
                                  "sistem", lambda t: None, lambda s: None)


def test_95_b3_kapi_site_pinleri_kapidan_once():
    """4-çağrı-yerinde kapı ağ-çağrısından ÖNCE (kaynak-düzeni-pini)."""
    s = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    pairs = (("call_groq", "_post_groq_with_budget"),
             ("call_groq_streaming", "_post_groq_with_budget"),
             ("call_ollama", "_get_ollama_session"),
             ("call_ollama_streaming", "_get_ollama_session"))
    for fonk, ag in pairs:
        bas = s.index(f"def {fonk}(")
        son = s.index("\ndef ", bas + 1)
        bolge = s[bas:son]
        kapi = bolge.index("if not _dis_aktarim_onayi_iste(")
        raise_satiri = bolge.index(f'raise RuntimeError("{_KVKK_HATA}")')
        ag_nokta = bolge.index(ag)
        assert kapi < raise_satiri < ag_nokta, fonk


def test_95_b2_shim_is_pdf_ozniteligi():
    s = (KOK / "src" / "pdfchat_pdfium_compat.py").read_text(encoding="utf-8")
    assert s.count("    is_pdf = True") == 1
    assert "aday-95 B2" in s


def test_95_b2_table_evidence_shimde_cokmez(tmp_path):
    """Fonksiyonel: shim-motorunda add_table_candidates → AttributeError-YOK
    (aday-91-deseni: subprocess-izole-motor-örnekleme)."""
    import fitz as pymupdf_fitz
    pdf = tmp_path / "f95b2.pdf"
    d = pymupdf_fitz.open()
    d.new_page(width=300, height=400).insert_text((40, 60), "aday95 tablo kaniti metni 2026",
                                                  fontsize=12)
    d.save(str(pdf))
    d.close()
    kod = """
import sys
import pdfchat_fitz_compat as fc
fc.uygula()
import fitz
d = fitz.open(sys.argv[1])
assert d.is_pdf is True, "shim is_pdf True-olmalı"
d.close()
from pdfchat_table_evidence import add_table_candidates
sonuc = add_table_candidates(sys.argv[1], "aday95 tablo kaniti metni 2026")
assert isinstance(sonuc, str)
print("F95B2:OK")
"""
    r = subprocess.run(
        [sys.executable, "-c", kod, str(pdf)],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(KOK / "src"),
             "PDFCHAT_PDF_ENGINE": "pypdfium2", "PDFCHAT_AUTO_DOWNLOAD": "0"},
        timeout=120,
    )
    assert r.returncode == 0, r.stderr[-500:]
    assert "F95B2:OK" in r.stdout
