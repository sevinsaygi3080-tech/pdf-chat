"""Açılışta oturum/veri yükleme hataları sessiz kalmamalı."""
from __future__ import annotations

import pytest

import pdfchat_ui_text as ui_metin

app = pytest.importorskip("pdf_chat_app_v44")

_BASLANGIC_ANAHTARLARI = (
    "baslangic_oturum_yukleme_hatasi",
    "baslangic_veri_uyarisi",
    "baslangic_veri_denetimi_hatasi",
    "baslangic_uyarilari",
)


def _uyari_toplayici():
    kayit = []
    pencere = object.__new__(app.App)
    pencere._baslangic_uyarisi_bildir = lambda tur, mesaj: kayit.append((tur, mesaj))
    return pencere, kayit


def _durum_toplayici():
    class _Pencere:
        _shutting_down = False
        _status_version = 0

        def __init__(self):
            self.durumlar = []

        def _set_status(self, tur, mesaj, toast=False):
            self.durumlar.append((tur, mesaj, toast))

        def _baslangic_uyarilarini_goster(self, zorla=False):
            app.App._baslangic_uyarilarini_goster(self, zorla)

    return _Pencere()


def _patlat(_yol):
    raise RuntimeError("yükleme patlaması")


def _os_hatasi(_yol):
    raise OSError("disk hatası")


def _bos_oturum(_yol):
    return None


def test_baslangic_yukleme_metinleri_uc_dilde():
    for anahtar in _BASLANGIC_ANAHTARLARI:
        metinler = {ui_metin.metin(dil, anahtar) for dil in ("tr", "en", "de")}
        assert all(metinler), anahtar
        assert len(metinler) == 3, anahtar


@pytest.mark.parametrize("yukleyici", [_patlat, _os_hatasi, _bos_oturum])
def test_startup_oturum_hatasi_kullaniciya_bildirilir(monkeypatch, yukleyici):
    pencere, kayit = _uyari_toplayici()
    monkeypatch.setattr(
        app.App, "_list_session_files_by_mtime",
        staticmethod(lambda: ["oturum.toml"]),
    )
    monkeypatch.setattr(app, "load_session_compressed", yukleyici)

    hist, sid = app.App._load_startup_pdf_histories(pencere, [])

    assert hist is None and sid is None
    assert kayit == [(
        "error",
        ui_metin.metin(app._ui_dili(), "baslangic_oturum_yukleme_hatasi"),
    )]


def test_bozuk_son_oturum_dosyasi_kullaniciya_bildirilir(monkeypatch):
    pencere, kayit = _uyari_toplayici()
    monkeypatch.setattr(app, "load_session_compressed", _bos_oturum)

    assert app.App._try_restore_session(
        pencere, "/tmp/oturum.toml", "oturum") is False
    assert kayit == [(
        "error",
        ui_metin.metin(app._ui_dili(), "baslangic_oturum_yukleme_hatasi"),
    )]


def test_son_oturum_yukleme_hatasi_kullaniciya_bildirilir(monkeypatch):
    pencere, kayit = _uyari_toplayici()
    pencere._settings = {}
    pencere._try_restore_session = lambda *_a, **_k: (_ for _ in ()).throw(
        RuntimeError("son oturum bozuk")
    )
    monkeypatch.setattr(app.os, "listdir", lambda _dizin: ["oturum.toml"])

    app.App._check_last_session(pencere)

    assert kayit == [(
        "error",
        ui_metin.metin(app._ui_dili(), "baslangic_oturum_yukleme_hatasi"),
    )]


def test_sistem_preloader_basarisiz_paketleri_bildirir():
    pencere, kayit = _uyari_toplayici()
    results = {
        "NLTK punkt_tab": "yüklü",
        "FastEmbed ONNX": "başarısız (disk dolu)",
        "SpaCy xx_sent_ud_sm": "başarısız (izin yok)",
        "Çeviri paketleri (Argos)": "başarısız (isteğe bağlı)",
    }

    app.App._sistem_preloader_sonuc_isle(pencere, results)

    assert kayit == [(
        "warn",
        ui_metin.metin(app._ui_dili(), "baslangic_veri_uyarisi").format(n=2),
    )]


def test_sistem_preloader_istege_bagli_hatayi_saymaz():
    pencere, kayit = _uyari_toplayici()
    results = {
        "NLTK punkt_tab": "yüklü",
        "GGUF model": "başarısız (isteğe bağlı)",
        "Çeviri paketleri (Argos)": "başarısız (isteğe bağlı)",
        "tiktoken blob": "başarısız (isteğe bağlı)",
    }

    app.App._sistem_preloader_sonuc_isle(pencere, results)

    assert kayit == []


def test_bos_pdf_kullaniciya_bildirilir(monkeypatch):
    pencere, kayit = _uyari_toplayici()
    monkeypatch.setattr(app, "read_pdf_cached", lambda _hedef: ("   ", 0))

    app.App._cache_active_pdf(pencere, "/tmp/bos.pdf")

    assert kayit == [(
        "error",
        ui_metin.metin(app._ui_dili(), "pdf_bos"),
    )]


def test_baslangic_uyarisi_durum_satirina_yazilir(monkeypatch):
    pencere = _durum_toplayici()
    monkeypatch.setattr(
        app, "iscten_after",
        lambda _pencere, _ms, fn, *args: fn(*args),
    )

    app.App._baslangic_uyarisi_bildir(pencere, "error", "deneme")

    assert pencere.durumlar == [("err", "deneme", False)]


def test_birden_fazla_baslangic_uyarisi_birlikte_gosterilir(monkeypatch):
    pencere = _durum_toplayici()
    monkeypatch.setattr(app, "iscten_after", lambda *_a, **_k: None)

    app.App._baslangic_uyarisi_bildir(pencere, "error", "birinci")
    app.App._baslangic_uyarisi_bildir(pencere, "warn", "ikinci")
    app.App._baslangic_uyarilarini_goster(pencere, True)

    assert pencere.durumlar == [(
        "err",
        ui_metin.metin(app._ui_dili(), "baslangic_uyarilari").format(n=2),
        False,
    )]


def test_yeni_durum_eski_baslangic_uyarisini_gizler(monkeypatch):
    pencere = _durum_toplayici()
    monkeypatch.setattr(app, "iscten_after", lambda *_a, **_k: None)

    app.App._baslangic_uyarisi_bildir(pencere, "error", "eski")
    pencere._status_version = 1
    app.App._baslangic_uyarilarini_goster(pencere)

    assert pencere.durumlar == []
