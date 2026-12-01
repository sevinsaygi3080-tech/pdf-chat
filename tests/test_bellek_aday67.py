"""aday-67: embedding süreci dayanıklılık — 8.-koşum-kanıtı üzerine 3-madde.

Kanıt-dosyası: dogrulama/dis-rapor-8 (8.-koşum-kullanıcı-çıktısı).
1. Zaman-aşımı → çocuk-KURBAN (stale-yanıt-tahliyesi: 8.-koşumda geç-yetişen
   embed-yanıtı kimlik-doğrulamasını zehirlemişti — KeyError 'kimlik').
2. idle-unload in-flight-guard (havada-istek-varken çocuk-kurban-edilmez).
3. varsayılan-okuma-zaman-aşımı 900→1800 s (yavaş-çocuk-headroom;
   PDFCHAT_EMBED_OKUMA_TIMEOUT levieri aynen geçerli).
"""
import logging
import os
import threading
import types

import pytest

import pdfchat_embed_islem as ei


class _SahteSurec:
    """_temizle_surec'in beklediği arayüzü taşıyan minimal-fake."""

    def __init__(self, okuyucu):
        self.pid = 4242
        self.stdin = None
        self.stdout = okuyucu
        self.terminate = lambda: None
        self.kill = lambda: None
        self.wait = lambda timeout=None: 0
        self.poll = lambda: 0

    def close_fds(self):
        return None

    _shutting_down = False


def _musteri(okuyucu):
    m = ei.SurecEmbedding.__new__(ei.SurecEmbedding)
    m._req_lock = threading.RLock()
    m._surec = _SahteSurec(okuyucu)
    m._yerel = None
    m._hizmette = 0
    m._ham_tampon = bytearray()  # aday-75: ham-fd satır-tamponu
    return m


def test_zaman_asimi_cocugu_kurban_edir_stale_yanit_tahliye(monkeypatch, tmp_path):
    import io
    # gerçek-os-pipe: select-gerçek-davranır (boş → timeout)
    oku_fd, yaz_fd = os.pipe()
    okuyucu = io.open(oku_fd, "rb", buffering=0)
    m = _musteri(okuyucu)
    monkeypatch.setattr(m, "_yaz", lambda nesne: None)
    monkeypatch.setattr(ei, "_OKUMA_TIMEOUT", 0.05)
    # kimlik-isteği: yanıt-yok → select-timeout → ÇOCUK-KURBAN
    with pytest.raises(ei.SurecMusteriHatasi, match="EOF/zaman-aşımı"):
        m.kimlik()
    assert m._surec is None  # kurban-edildi
    assert okuyucu.closed     # okuma-uçu temizlendi (temizle-kapanışı)
    # stale-yanıt yazılamaz bile: okuma-uçu kapalı → EPIPE (boru-YOK —
    # zehirlenme mekanik-olarak-imkânsız; 8.-koşum-KeyError'ının-tam-ilacı)
    with pytest.raises(OSError):
        os.write(yaz_fd, b'{"ok": true, "embed": "stale"}\n')
    assert m._oku() is None   # surec-None-guard: temiz-EOF
    os.close(yaz_fd)


def test_hizmette_mi_kimlik_akisinda_guncel():
    m = ei.SurecEmbedding.__new__(ei.SurecEmbedding)
    m._req_lock = threading.RLock()
    m._surec = None
    m._yerel = None
    m._hizmette = 0
    assert m.hizmette_mi() is False
    # kimlik-exchange SIRASINDA sayaç-havada (fake-_oku-bunu-denetler)
    def _oku_fake(timeout=None):
        assert m.hizmette_mi() is True  # exchange-içinde
        return {"ok": True, "kimlik": ["a" * 64, 384]}
    m._yaz = lambda nesne: None  # gerçek-_yaz stdin-None → 'kapalı' atardı
    m._oku = _oku_fake
    sig, boyut = m.kimlik()
    assert sig == "a" * 64 and boyut == 384
    assert m.hizmette_mi() is False  # exchange-sonrası-sıfır


def test_unload_guard_havada_istekte_kurban_etmez():
    import pdf_chat_app_v44 as app
    # aday-67-not: caplog KULLANILMAZ — pdfchat logger'ı propagate=False
    # (8.-koşum-4F'nin-gerçek-kökü); direct-handler deterministik.
    kayitlar = []

    class _Yakala(logging.Handler):
        def emit(self, record):
            kayitlar.append(record)

    _yakala = _Yakala(level=logging.INFO)
    logging.getLogger("pdfchat").addHandler(_yakala)
    kurban = {"adet": 0}

    class Motor:
        def hizmette_mi(self):
            return self.havada

        def kapat_sureci(self):
            kurban["adet"] += 1

    motor = Motor()
    motor.havada = True
    index = types.SimpleNamespace(model=types.SimpleNamespace(_engine=motor))
    w = types.SimpleNamespace(pdfs={"f.pdf": {"semantic_index": index}},
                              _shutting_down=False)
    try:
        app.App._unload_semantic_model(w)
    finally:
        logging.getLogger("pdfchat").removeHandler(_yakala)
    assert kurban["adet"] == 0  # havada-istek → KURBAN-EDİLMEDİ
    assert index.model is not None  # model-dokunulmadı (bir-sonraki-turda)
    assert any("ertelendi" in r.message for r in kayitlar)
    # istekler-bitti → artık-kurban-edilir
    motor.havada = False
    app.App._unload_semantic_model(w)
    assert kurban["adet"] == 1 and index.model is None


def test_varsayilan_zaman_asimi_1800_ve_kaynak_pini():
    import os as _os
    kaynak = open(ei.__file__, encoding="utf-8").read()
    assert '"PDFCHAT_EMBED_OKUMA_TIMEOUT", "1800"' in kaynak  # aday-67
    assert '"PDFCHAT_EMBED_OKUMA_TIMEOUT", "900"' not in kaynak
    if _os.environ.get("PDFCHAT_EMBED_OKUMA_TIMEOUT"):
        pytest.skip("env-override açık; modül-attr-varsayılan-sadece-envsiz")
    assert ei._OKUMA_TIMEOUT == 1800.0
    # kurban-mesajı-ve-guard-kaynak-pini
    assert "kurban ediliyor" in kaynak
    assert "hizmette_mi" in kaynak
    v44 = open("pdf_chat_app_v44.py" if os.path.isdir("pdf_chat_app_v44.py")
               else __import__("pdf_chat_app_v44").__file__,
               encoding="utf-8").read()
    assert "bırakma bu turda ertelendi" in v44
