"""aday-54: dış-rapor-5 KARARLI-SET (önerisi-net maddeler): A3, A7, A9, A12, Y4.

Kaynak: dogrulama/dis-rapor-5-dogrulamasi-20261111.md. Kullanıcı "devam et" =
önerilen default'larla uygulama (A3 STRICT-default-kapalı; A7 loopback/özel-ağ
korunur; A9 yönlendirme-TAKİP + sekme-başı denetim — tam-reddi seçilmedi;
A12 savunma-sarması; Y4 dosya-başı atomik yerleştirme). Y1+Y2 ve A5 özel
kullanıcı-kararı beklemede. Canlı-smoke'lar S1-S5 kayıtlı: localhost-http
pin-uyumu, traversal-raise, /documents-x.pdf serbest, kilit-release.
"""
import io
import json
import types
import zipfile
from pathlib import Path

import pytest

import pdf_chat_app_v44 as app
import pdfchat_yedek as yedek

ROOT = Path(__file__).resolve().parent.parent


# ─────────────── A3: _to_absolute_path ───────────────

def test_a3_traversal_raise(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path))
    with pytest.raises(ValueError, match="DATA_DIR dışına"):
        app._to_absolute_path("../../etc/x.pdf")


def test_a3_goreli_meşru_normpath_ile_ayni(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path))
    r = app._to_absolute_path("user/pdf/kitap.pdf")
    assert r == str(tmp_path / "user" / "pdf" / "kitap.pdf")
    # '..' İÇİNDE kalan göreli yol temizlenir ve kabul edilir
    r2 = app._to_absolute_path("user/../user/kitap.pdf")
    assert r2 == str(tmp_path / "user" / "kitap.pdf")


def test_a3_mutlak_pdf_serbest_txt_reddedilir():
    assert app._to_absolute_path("/documents/kitap.PDF") == "/documents/kitap.PDF"
    with pytest.raises(ValueError, match="yalnız .pdf"):
        app._to_absolute_path("/etc/passwd")


def test_a3_strict_env_mutlagi_data_ice_kilitler(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path))
    monkeypatch.setenv("PDFCHAT_STRICT_PATHS", "1")
    with pytest.raises(ValueError, match="STRICT"):
        app._to_absolute_path("/documents/kitap.pdf")
    # DATA_DIR içindeki mutlak yol STRICT'te bile serbest
    icdeki = tmp_path / "user" / "x.pdf"
    assert app._to_absolute_path(str(icdeki)) == str(icdeki)


def test_a3_null_byte_pin_korunur():
    with pytest.raises(ValueError, match="null byte"):
        app._to_absolute_path("user/x\x00.pdf")


def test_a3_kaynak_pini():
    kaynak = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    # aday-119 pin-evrimi: resolve artık _guvenli_resolve ile fail-closed
    assert 'is_relative_to(_guvenli_resolve(Path(DATA_DIR)))' in kaynak
    assert "_guvenli_resolve" in kaynak
    assert "startswith(data_dir_norm" not in kaynak
    assert 'PDFCHAT_STRICT_PATHS' in kaynak


# ─────────────── A7: Ollama http→https ───────────────

def test_a7_loopback_http_kalir(monkeypatch):
    # test_offline_fallback pin-uyumu: yerel Ollama şemasız → http
    monkeypatch.setattr(app, 'load_settings', lambda: {'ollama_base_url': 'localhost:11434/'})
    assert app._ollama_base_url() == 'http://localhost:11434'


def test_a7_ozel_ag_http_kalir(monkeypatch):
    monkeypatch.setenv("PDFCHAT_OLLAMA_BASE_URL", "http://192.168.1.5:11434")
    assert app._ollama_base_url() == "http://192.168.1.5:11434"
    monkeypatch.setenv("PDFCHAT_OLLAMA_BASE_URL", "http://10.0.0.2:11434")
    assert app._ollama_base_url() == "http://10.0.0.2:11434"


def test_a7_uzak_http_https_yukselir(monkeypatch):
    monkeypatch.setenv("PDFCHAT_OLLAMA_BASE_URL", "http://example.com:11434")
    assert app._ollama_base_url() == "https://example.com:11434"
    monkeypatch.setenv("PDFCHAT_OLLAMA_BASE_URL", "ollama.example.com")
    assert app._ollama_base_url() == "https://ollama.example.com"


def test_a7_https_ve_varsayilan_dokunulmaz(monkeypatch):
    monkeypatch.delenv("PDFCHAT_OLLAMA_BASE_URL", raising=False)
    monkeypatch.setattr(app, 'load_settings', lambda: {})
    assert app._ollama_base_url() == 'https://ollama.com'
    monkeypatch.setenv("PDFCHAT_OLLAMA_BASE_URL", "https://kapim.zaten.tr")
    assert app._ollama_base_url() == "https://kapim.zaten.tr"


def test_a7_yerel_ag_yardimcisi():
    assert app._yerel_ag_url_mu("http://localhost:1")
    assert app._yerel_ag_url_mu("http://127.0.0.1:1")
    assert app._yerel_ag_url_mu("http://192.168.1.1")
    assert app._yerel_ag_url_mu("http://cihaz.local")
    assert not app._yerel_ag_url_mu("http://example.com")


# ─────────────── A9: SSRF + yönlendirme-takip ───────────────

def test_a9_host_denetimi():
    assert not app._url_host_guvenli_mi("http://127.0.0.1:9/x")
    assert not app._url_host_guvenli_mi("http://localhost/x")
    assert not app._url_host_guvenli_mi("http://169.254.169.254/meta")
    assert not app._url_host_guvenli_mi("http://10.0.0.1/x")
    assert app._url_host_guvenli_mi("https://arxiv.org/pdf/x.pdf")
    assert app._url_host_guvenli_mi("http://93.184.216.34/x")


class _Yanit:
    def __init__(self, url, redirect=None):
        self.url = url
        self.is_redirect = redirect is not None
        self.headers = {"Location": redirect} if redirect else {}
        self.status_code = 302 if redirect else 200
        self.kapandi = False

    def close(self):
        self.kapandi = True


def test_a9_yonlendirme_takip_ve_hop_denetimi(monkeypatch):
    cagrilan = []

    def sahte_get(url, **kw):
        cagrilan.append((url, kw.get("allow_redirects")))
        if url.endswith("/vinc"):
            return _Yanit(url, redirect="/gercek.pdf")
        return _Yanit(url)

    import requests
    monkeypatch.setattr(requests, "get", sahte_get)
    yanit = app._guvenli_url_akisi("https://site.example/vinc", timeout=(1, 2))
    assert yanit.url == "https://site.example/gercek.pdf"
    assert all(kw is False for _u, kw in cagrilan)  # requests takibi KAPALI (elle)


def test_a9_hop_loopbacke_duserse_reddedilir(monkeypatch):
    adimlar = {"n": 0}

    def sahte_get(url, **kw):
        adimlar["n"] += 1
        if adimlar["n"] == 1:
            return _Yanit(url, redirect="http://127.0.0.1:9/gizli")
        raise AssertionError("kırmızı-sekmeye istek gitmemeliydi")

    import requests
    monkeypatch.setattr(requests, "get", sahte_get)
    with pytest.raises(ValueError, match="Güvenli olmayan indirme hedefi"):
        app._guvenli_url_akisi("https://site.example/vinc", timeout=(1, 2))
    assert adimlar["n"] == 1


def test_a9_yonlendirme_caprami_asar(monkeypatch):
    def sahte_get(url, **kw):
        return _Yanit(url, redirect="/diger")

    import requests
    monkeypatch.setattr(requests, "get", sahte_get)
    with pytest.raises(ValueError, match="Çok fazla yönlendirme"):
        app._guvenli_url_akisi("https://site.example/a", timeout=(1, 2))


def test_a9_kaynak_pini():
    app_kaynak = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    ui_kaynak = (ROOT / 'src' / 'pdfchat_url_indirme_ui.py').read_text(encoding='utf-8')
    assert '_guvenli_url_akisi(url, timeout=(10, 30))' in ui_kaynak
    assert app_kaynak.count('with requests.get(url, timeout=(10, 30), stream=True)') == 0
    assert ui_kaynak.count('with requests.get(url, timeout=(10, 30), stream=True)') == 0


# ─────────────── A12: pre-try istisnası kilit-sızdırmasın ───────────────

def _sahte_app(kayit):
    return types.SimpleNamespace(
        _shutting_down=False,
        _local_preprocessor=None,
        msg_area=types.SimpleNamespace(remove_widget=lambda w: None),
        _add_msg=lambda *a, **k: None,
        _set_status=lambda *a, **k: None,
        _release_normal_worker=lambda: kayit.append("release"))


def test_a12_normal_worker_on_islem_istisnasi_kilidi_birakir(monkeypatch):
    # aday-57: BÜTÜN modül-değişimleri monkeypatch ile (auto-restore) —
    # eski manuel-atanma tam-koşumda sonraki testlere SIZINTIYORDU.
    kayit = []
    sahte = _sahte_app(kayit)
    monkeypatch.setattr(app, 'parse_page_reference',
                        lambda *a, **k: (_ for _ in ()).throw(
                            RuntimeError("ön-işlem patladı")))
    monkeypatch.setattr(app, 'iscten_after', lambda w, ms, fn, *a: None)
    app.App._worker(sahte, api_key="k", user_text="x", typing_widget=object(),
                    history_snapshot=[], pdf_txt="", pdf_name="a.pdf",
                    pages=1, model="m", provider="groq", active_at_send="")
    assert kayit == ["release"]  # kilit serbest + thread zarif-döndü


def test_a12_streaming_on_islem_istisnasi_kilidi_birakir(monkeypatch):
    # aday-57: manuel-atanma iscten_after'ı no-op bırakıyordu (kök: zincir-6
    # 6. koşumdaki 10 test-sızıntısı) — tamamı monkeypatch'a geçti.
    kayit = []
    monkeypatch.setattr(app, '_ensure_page_markers',
                        lambda *a: (_ for _ in ()).throw(RuntimeError("epm")))
    monkeypatch.setattr(app, 'lock_mgr',
                        types.SimpleNamespace(release=lambda n: kayit.append(n)))
    monkeypatch.setattr(app, 'messagebox',
                        types.SimpleNamespace(showerror=lambda *a, **k: None))
    monkeypatch.setattr(app, 'iscten_after', lambda w, ms, fn, *a: None)
    app.App._worker_streaming(types.SimpleNamespace(_shutting_down=False),
                              types.SimpleNamespace(pdf_txt="",
                                                    librarian_fetched_text=None,
                                                    active_at_send=""))
    assert kayit == ["send"]


def test_a12_kaynak_pini():
    kaynak = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    # iki worker'da da pre-try savunma-sarması + tek-release
    assert kaynak.count("aday-54 (A12)") >= 2
    assert "self._release_normal_worker()  # kilit serbest" in kaynak
    assert "lock_mgr.release(\"send\")\n            iscten_after(self, 0, messagebox.showerror" in kaynak


# ─────────────── Y4: geri-yüklemede dosya-başı atomik ───────────────

def test_y4_crc_hatasi_temiz_durum_birakir(tmp_path, monkeypatch):
    data = tmp_path / "dd"
    (data / "user").mkdir(parents=True)
    (data / "user" / "a.txt").write_text("veri")
    ok, yol, _n = yedek.yedek_olustur(data, tmp_path / "y.zip")
    assert ok
    hedef = tmp_path / "geri"
    hedef.mkdir()

    def patlak(*a, **k):
        raise zipfile.BadZipFile("Bad CRC-32 for file 'user/a.txt'")

    monkeypatch.setattr(yedek.shutil, "copyfileobj", patlak)
    ok2, ileti, n2 = yedek.yedekten_geri_yukle(yol, hedef)
    assert not ok2 and n2 == 0
    assert "yarıda kesildi" in ileti and "Bad CRC-32" in ileti
    assert [p for p in hedef.rglob("*") if p.is_file()] == []   # yarım dosya YOK
    assert not list(hedef.rglob("*.geri.tmp"))   # geçici kalıntı YOK


def test_y4_saglam_geri_yukleme_atomik_yerlesir(tmp_path):
    data = tmp_path / "dd2"
    (data / "user").mkdir(parents=True)
    (data / "user" / "a.txt").write_text("A")
    (data / "user" / "b.txt").write_text("B")
    ok, yol, n = yedek.yedek_olustur(data, tmp_path / "i.zip")
    assert ok and n == 2
    hedef = tmp_path / "geri2"
    hedef.mkdir()
    ok2, _ileti, n2 = yedek.yedekten_geri_yukle(yol, hedef)
    assert ok2 and n2 == 2
    assert (hedef / "user" / "a.txt").read_text() == "A"
    assert not list(hedef.rglob("*.geri.tmp"))


def test_y4_kaynak_pini():
    kaynak = (ROOT / 'src' / 'pdfchat_yedek.py').read_text(encoding='utf-8')
    assert '.geri.tmp' in kaynak and 'os.replace(_gecici, hedef)' in kaynak
    assert 'except (OSError, zipfile.BadZipFile) as e:' in kaynak
