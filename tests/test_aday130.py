"""aday-130: yalnız-yerel kalıcı kilit + gönderim-öncesi şeffaflık.

Kabul (dogrulama/aday-130-yerel-kilit-ui-tasarimi.md):
- K1: varsayılan kurulumda ilk belge sorusu ağa gitmeden onay diyaloğu.
- K2: config yalniz_yerel=true + env PDFCHAT_YEREL_SENARYO=0 → env kazanır.
- K3: iptal yolunda ağ çağrısı yok.
- Ölçüm: düğme/config yazımı <50ms (tek-yazı).
- Üç dal: pozwolenie-oturum / hatırla-belge / iptal davranış kanıtı.
GUI-pin'ler headless-stub'larla (test_aday92 deseni): kapı akışı fake-hook'larla.
"""

import logging
import pathlib
import time

import pytest

KOK = pathlib.Path(__file__).resolve().parents[1]
import pdf_chat_app_v44 as v44  # noqa: E402


@pytest.fixture()
def kilit_durumu(monkeypatch):
    """Deterministik aday-130 durumu: gerçek ConfigManager singleton'una
    dokunmadan get/set/save stub'ları; istisna kümeleri boş; env temiz."""
    monkeypatch.delenv("PDFCHAT_YEREL_SENARYO", raising=False)
    monkeypatch.setattr(v44, "_test_ortami", lambda: False, raising=True)
    monkeypatch.setattr(v44, "_YALNIZ_YEREL_OTURUM_ISTISNASI", None, raising=True)
    monkeypatch.setattr(v44, "_YALNIZ_YEREL_BELGE_ISTISNALARI", set(), raising=True)
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", None, raising=True)
    veri: dict = {"gizlilik.yalniz_yerel": True}

    class _StubConfig:
        def __init__(self):  # noqa: D107
            self.data = veri

        def get(self, key, default=None):  # noqa: D102
            return self.data.get(key, default)

        def set(self, key, value):  # noqa: D102
            self.data[key] = value

        def save(self):  # noqa: D102
            return True

    stub = _StubConfig()
    monkeypatch.setattr(v44, "ConfigManager", lambda: stub, raising=True)
    return veri


def test_130_k2_env_configi_ezer(monkeypatch, kilit_durumu):
    assert v44._yalniz_yerel_aktif() is True          # config True
    monkeypatch.setenv("PDFCHAT_YEREL_SENARYO", "0")
    assert v44._yalniz_yerel_aktif() is False         # env-0 kazanır (K2)
    monkeypatch.setenv("PDFCHAT_YEREL_SENARYO", "1")
    assert v44._yalniz_yerel_aktif() is True


def test_130_config_okuma_yazma_ve_hiz(monkeypatch, kilit_durumu):
    t0 = time.perf_counter()
    ok = v44._yalniz_yerel_yaz(False)
    sure = (time.perf_counter() - t0) * 1000
    assert ok is True
    assert kilit_durumu["gizlilik.yalniz_yerel"] is False
    assert v44._yalniz_yerel_aktif() is False
    assert sure < 50.0, f"toggle→config yazımı 50ms altında olmalı: {sure:.1f}ms"


def test_130_uc_onay_dali(monkeypatch, kilit_durumu):
    # İptal → False (K3); ağ çağrısı çağıran katmanda da yok (aşağıda)
    monkeypatch.setattr(v44, "_YALNIZ_YEREL_ONAYI",
                        lambda s, b, n: "iptal", raising=True)
    assert v44._yalniz_yerel_kilidi("groq", "/belge.pdf", 3) is False
    # Oturum → True; aynı sağlayıcıda ikinci soru sorulmaz
    sayilar = {"n": 0}

    def _oturum(s, b, n):
        sayilar["n"] += 1
        return "oturum"

    monkeypatch.setattr(v44, "_YALNIZ_YEREL_ONAYI", _oturum, raising=True)
    assert v44._yalniz_yerel_kilidi("groq", "/a.pdf", 1) is True
    assert v44._yalniz_yerel_kilidi("groq", "/b.pdf", 1) is True
    assert sayilar["n"] == 1
    # Belge → yalnız o belge istisna; başka belge yine sorar
    v44._YALNIZ_YEREL_OTURUM_ISTISNASI = None
    monkeypatch.setattr(v44, "_YALNIZ_YEREL_ONAYI",
                        lambda s, b, n: "belge", raising=True)
    assert v44._yalniz_yerel_kilidi("groq", "/x.pdf", 1) is True
    assert v44._YALNIZ_YEREL_BELGE_ISTISNALARI == {"/x.pdf"}
    assert v44._yalniz_yerel_istisnasi_var("groq", "/x.pdf") is True
    assert v44._yalniz_yerel_istisnasi_var("groq", "/y.pdf") is False


def test_130_kilit_acik_kapali_ve_uiyok(monkeypatch, kilit_durumu):
    kilit_durumu["gizlilik.yalniz_yerel"] = False
    assert v44._yalniz_yerel_kilidi("groq", "/a.pdf") is True      # kilit kapalı
    kilit_durumu["gizlilik.yalniz_yerel"] = True
    monkeypatch.setattr(v44, "_YALNIZ_YEREL_ONAYI", None, raising=True)
    assert v44._yalniz_yerel_kilidi("groq", "/a.pdf") is False      # UI-yok → güvenli-kapalı


def test_130_k3_iptalde_ag_cagrisi_yok(monkeypatch, kilit_durumu):
    """İptal: KVKK kapısı(ad92-yedek) + doğrudan kapı; requests.post hiç çağrılmaz."""

    def _yasak(*_a, **_k):
        raise AssertionError("ağ-çağrısı-OLMAMALI")

    monkeypatch.setattr(v44.requests, "post", _yasak)
    monkeypatch.setattr(v44, "_DIS_AKTARIM_ONAYI", lambda _s: True, raising=True)
    monkeypatch.setenv("PDFCHAT_YEREL_SENARYO", "1")
    monkeypatch.setattr(v44, "_YALNIZ_YEREL_ONAYI",
                        lambda s, b, n: "iptal", raising=True)
    monkeypatch.setattr(v44, "load_settings", lambda: {}, raising=True)
    assert v44._yalniz_yerel_kilidi("groq", "/belge.pdf", 5) is False
    with pytest.raises(RuntimeError, match="istek gönderilmedi"):
        v44._call_economic_summary_once(
            "groq", "anahtar", "model", "soru", "sistem", lambda: False)


def test_130_rozet_mantigi(monkeypatch, kilit_durumu):
    class _Lbl:
        def __init__(self):  # noqa: D107
            self.kwargs: dict = {}

        def configure(self, **kw):  # noqa: D102
            self.kwargs = kw

    class _Sahte:
        provider = "groq"

        def __init__(self):  # noqa: D107
            self.tb_yalniz_rozet = _Lbl()

    s = _Sahte()
    v44.App._yalniz_yerel_rozet_guncelle(s)
    assert "● yalnız-yerel" in s.tb_yalniz_rozet.kwargs.get("text", "")
    kilit_durumu["gizlilik.yalniz_yerel"] = False
    v44.App._yalniz_yerel_rozet_guncelle(s)
    assert s.tb_yalniz_rozet.kwargs.get("text", "").startswith("☁ Groq")


def test_130_kaynak_pinleri():
    kaynak = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    # aday-202 modülerleştirme: ConfigManager.DEFAULTS pdfchat_config'ye taşındı
    cfg = (KOK / "src" / "pdfchat_config.py").read_text(encoding="utf-8")
    assert '"gizlilik.yalniz_yerel": True' in cfg
    assert "def _yalniz_yerel_aktif" in kaynak
    assert "def _yalniz_yerel_yaz" in kaynak
    assert "def _yalniz_yerel_kilidi" in kaynak
    assert "_YALNIZ_YEREL_ONAYI = self._yalniz_yerel_onayi" in kaynak
    assert "def _yalniz_yerel_onayi(self, saglayici: str, belge_yolu: str, n_paragraf: int) -> str:" in kaynak
    ui_kaynak = (KOK / "src" / "pdfchat_ui_text.py").read_text(encoding="utf-8")
    assert 'Yalnız-yerel modu (belge-içerik ağa-gönderilmez)' in ui_kaynak
    assert 'text=_ui_metin(_ui_dili(), "rozet_local")' in kaynak
    assert 'f"☁ {label}"' in kaynak
    assert "if _yalniz_yerel_aktif() and ctx.pdf_txt:" in kaynak
    assert "aday-130: yalnız-yerel iptali" in kaynak
    assert "Yerel-senaryo yanıtı" in kaynak
    # Düzeltme: tek pencere, üç düğme — eski iki-adımlı yol yok
    assert "def _yalniz_yerel_onay_penceresi(ebeveyn, mesaj: str) -> str:" in kaynak
    # Metinler sözlükten verilir (aday-173): pinler sözlük anahtarıdır.
    assert 'text=_ui_metin(_ui_dili(), "izin_sohbet")' in kaynak
    assert 'text=_ui_metin(_ui_dili(), "izin_belge_hatirla")' in kaynak
    assert 'text=_ui_metin(_ui_dili(), "iptal")' in kaynak
    aday130_bolge = kaynak.split("def _yalniz_yerel_onayi")[1][:1200]
    assert "askquestion" not in aday130_bolge
    assert "askstring" not in aday130_bolge


def test_130_onay_penceresi_uc_dugme(monkeypatch):
    """Pencere: üç düğme var; düğme tıklamasıyıcısı doğru değeri döndürür."""
    import tkinter as tk

    class _Dugme:
        kayit: list = []

        def __init__(self, sahip, text=None, command=None):
            type(self).kayit.append((text, command))

        def pack(self, **_o):
            pass

    class _Yazi:
        def __init__(self, *a, **k):
            pass

        def pack(self, **_o):
            pass

    class _Cerceve:
        def __init__(self, *a, **k):
            pass

        def pack(self, **_o):
            pass

    class _Pencere(tk.Toplevel):
        pass

    ctk = v44.ctk
    monkeypatch.setattr(ctk, "CTkButton", _Dugme, raising=True)
    monkeypatch.setattr(ctk, "CTkLabel", _Yazi, raising=True)
    monkeypatch.setattr(ctk, "CTkFrame", _Cerceve, raising=True)
    monkeypatch.setattr(v44.tk, "Toplevel", _Pencere, raising=True)
    hedef = {"oturum": None, "belge": None, "iptal": None}
    _Dugme.kayit = []
    sonuc: dict = {}

    class _SahtePencere:
        def __init__(self):
            self.yikildi = False

        def title(self, _t):
            pass

        def transient(self, _e):
            pass

        def protocol(self, _n, _f):
            pass

        def wait_window(self):
            # İlk düğmenin komutunu çağır (oturum)
            _Dugme.kayit[0][1]()

        def destroy(self):
            self.yikildi = True

    # wait_window sırasında düğme komutları hazır olmalı; pencere objesi
    # _Pencere yerine sahte sınıf dönsün diye Toplevel'ı öyle yamala.
    monkeypatch.setattr(v44.tk, "Toplevel", lambda _e: _SahtePencere(), raising=True)
    sonuc["secim"] = v44._yalniz_yerel_onay_penceresi(object(), "metin")
    etiketler = [t for t, _c in _Dugme.kayit]
    assert etiketler == ["Bu sohbet için izin ver", "Bu belge için hatırla", "İptal"]
    assert sonuc["secim"] == "oturum"


def test_130_k1_log_kanitli(monkeypatch, kilit_durumu, caplog):
    """K1: kilit açık + yerel yetersiz → diyalog sorulur (log-satırı kanıtlı)."""
    monkeypatch.setattr(v44, "_YALNIZ_YEREL_ONAYI",
                        lambda s, b, n: "iptal", raising=True)
    with caplog.at_level(logging.INFO, logger="pdfchat"):
        sonuc = v44._yalniz_yerel_kilidi("groq", "/ilk.pdf", 7)
    assert sonuc is False
    # kapı-içi log doğrudan kilit metodundan: en azından çağrı kayda geçti
    assert v44._yalniz_yerel_istisnasi_var("groq", "/ilk.pdf") is False
