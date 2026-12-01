"""aday-66: istisna-işleme hijyeni (dr9-S1/S2/S3/S4/S5) — guard + canlı-pinler.

Kanıt-dosyası: dogrulama/dis-rapor-9-dogrulamasi-20261112.md.
- Gerekçesiz bare-pass envanteri aşılırsa test-kırılır (yeni-sessiz-except
  ya gerekçe-yorumu alır ya bilinçli-allowance'a girer).
- ExceptionManager MRO-stratejisi (alt-tip artık üst-tip stratejisini alır).
- embed_islem yanıt-doğrulama + select-zaman-aşımı-fallback pini.
- yedek_bilgi 'hata' alanı; okuma-bozuk-JSON uyarısı; document_map-log;
  budget ValueError (-O güvenliği).
"""
import ast
import base64
import io
import json
import threading
import tokenize
import zipfile
from pathlib import Path

import pytest

import pdf_chat_app_v44 as app
import pdfchat_embed_islem as ei
import pdfchat_local_actions as la
import pdfchat_okuma as okuma
import pdfchat_yedek as yedek

ROOT = Path(__file__).resolve().parent.parent
IZINLI = json.loads(
    (ROOT / "tests" / "aday66_sessiz_except_izinli.json").read_text(encoding="utf-8"))


def test_yeni_sessiz_except_gerekceli():
    """Gerekçesiz bare-pass envanteri AŞILAMAZ (aday-66 guard'ı)."""
    from itertools import chain  # noqa: F401  (tutarlılık)
    envanter = {}
    for d in sorted((ROOT / "src").glob("*.py")):
        if d.name == "zeyrek_combined.py":
            continue
        metin = d.read_text(encoding="utf-8")
        yorum = {t.start[0] for t in tokenize.generate_tokens(io.StringIO(metin).readline)
                 if t.type == tokenize.COMMENT}
        sayac = 0
        for node in ast.walk(ast.parse(metin)):
            if (isinstance(node, ast.ExceptHandler) and len(node.body) == 1
                    and isinstance(node.body[0], ast.Pass)):
                if node.body[0].lineno in yorum or (node.body[0].lineno - 1) in yorum:
                    continue
                sayac += 1
        if sayac:
            envanter[d.name] = sayac
    izin = IZINLI["izinli"]
    asilan = {f: (envanter.get(f, 0), izin.get(f, 0))
              for f in envanter if envanter.get(f, 0) > izin.get(f, 0)}
    assert not asilan, (
        f"yeni-gerekçesiz-sessiz-except: {asilan} — gerekçe yorumu ekleyin "
        f"veya aday66_sessiz_except_izinli.json'a bilinçli-girin")


def test_exception_manager_alttip_stratejisi():
    # alt-tip → üst-tip-stratejisi (aday-66 MRO; dr9-canlı-kanıtın-fix'i)
    with _pdfchat_log_yakala(10) as kayitlar:
        donen = app.ExceptionManager.handle(
            app.VerifiedPlanPreflightError("bütçe-uyarısı"), "aday66-test")
    assert donen == "bütçe-uyarısı"  # ValueError-fallback (args[0])
    assert any(r.levelname == "WARNING" and "aday66-test" in r.message
               for r in kayitlar)
    # FileNotFoundError → OSError-stratejisi ('error') artık yakalanır
    with _pdfchat_log_yakala(10) as kayitlar2:
        app.ExceptionManager.handle(FileNotFoundError("yok"), "aday66-test-2")
    assert any(r.levelname == "ERROR" for r in kayitlar2)


def _sahte_musteri():
    m = ei.SurecEmbedding.__new__(ei.SurecEmbedding)
    m._req_lock = threading.RLock()
    m._surec = None
    m._yerel = None
    m._hizmette = 0  # aday-67: in-flight-sayacı
    return m


def test_embed_yanit_dogrulama_musteri_hatasi(monkeypatch):
    m = _sahte_musteri()
    monkeypatch.setattr(m, "_yaz", lambda nesne: None)
    # adet*boyut*4 != bayt-uzunluğu → SurecMusteriHatasi (eski-hâl: KeyError)
    monkeypatch.setattr(m, "_oku", lambda timeout=None: {
        "ok": True, "b64": base64.b64encode(b"\x01" * 5).decode(), "adet": 2, "boyut": 2})
    with pytest.raises(ei.SurecMusteriHatasi, match="biçimi geçersiz"):
        list(m._embed_tek(["x"], 16))
    # b64-bozuk → SurecMusteriHatasi
    monkeypatch.setattr(m, "_oku", lambda timeout=None: {
        "ok": True, "b64": "!!!bozuk!!!", "adet": 1, "boyut": 2})
    with pytest.raises(ei.SurecMusteriHatasi, match="b64 bozuk"):
        list(m._embed_tek(["x"], 16))
    # kimlik: dizi-değil → SurecMusteriHatasi (eski-hâl: TypeError-kaçağı)
    monkeypatch.setattr(m, "_oku", lambda timeout=None: {"ok": True, "kimlik": 5})
    with pytest.raises(ei.SurecMusteriHatasi, match="kimlik yanıtı biçimi geçersiz"):
        m.kimlik()
    # EOF/zaman-aşımı mesajı
    monkeypatch.setattr(m, "_oku", lambda timeout=None: None)
    with pytest.raises(ei.SurecMusteriHatasi, match="EOF/zaman-aşımı"):
        m.kimlik()


def test_embed_okuma_select_fallback(monkeypatch):
    """Sahte-akış (fileno-yok) → select-fallback eski-yol (test-uyumu pini)."""
    m = _sahte_musteri()
    class SahteAkis:
        def readline(self):
            return b'{"ok": true}'
    class SahteSurec:
        stdout = SahteAkis()
    m._surec = SahteSurec()
    assert m._oku() == {"ok": True}
    # kaynak-pini: select + zaman-aşımı sabiti
    kaynak = Path(ei.__file__).read_text(encoding="utf-8")
    assert "_select.select([self._surec.stdout], [], [], sure)" in kaynak
    assert "_OKUMA_TIMEOUT" in kaynak


def test_yedek_bilgi_bozuk_arsiv_hata_alani(tmp_path):
    kotu = tmp_path / "kotu.zip"
    kotu.write_bytes(b"bu-zip-degil")
    bilgi = yedek.yedek_bilgi(kotu)
    assert bilgi["manifest"] is None
    assert "bozuk" in bilgi.get("hata", "")  # aday-66: teşhis-doğru


def test_okuma_bozuk_json_uyari(tmp_path):
    klasor = okuma._klasor(tmp_path)
    klasor.mkdir(parents=True, exist_ok=True)
    (klasor / "konum-kitap.json").write_bytes(b"\xff\xfe{bozuk")
    with _pdfchat_log_yakala() as kayitlar:
        sonuc = okuma.tum_konumlar(tmp_path)
    assert sonuc == {}  # bozuk-atlandı
    assert any("okunamadı" in r.message for r in kayitlar)


def test_document_map_yazma_hatasi_loglanir(tmp_path, monkeypatch):
    import pdfchat_document_map as dm
    monkeypatch.setattr(dm, "save_document_map",
                        lambda *a: (_ for _ in ()).throw(OSError("disk dolu")))
    sayfalar = ["paragraf " + "x" * 200] * 3
    with _pdfchat_log_yakala() as kayitlar:
        docmap, kaynak = dm.get_or_build_document_map("\f".join(sayfalar), sayfalar, str(tmp_path))
    assert kaynak == "build"
    assert any("haritası yazılamadı" in r.message for r in kayitlar)


def test_build_page_context_butce_asiminda_deger_hatasi():
    # aday-66 (dr9-S5): assert yerine ValueError (python -O ile de geçerli)
    metin = "\f".join("--- Sayfa %d ---\n%s" % (i, "kelime " * 400)
                      for i in range(1, 4))
    ref = la.PageReference(pages=(1, 2, 3), error="", include_document=False)
    try:
        sonuc = la.build_page_context(metin, 3, ref, 10_000)
        # aşım-gerçekleştiyse ValueError; gerçekleşmediyse sonuç-bütçede-kalır
        if len(sonuc) > 10_000:
            raise AssertionError("bütçe-aşımı sessizce döndü")
    except ValueError as exc:
        assert "bütçesi aşıldı" in str(exc) or "bütçe" in str(exc)


def test_raise_from_tam():
    """aday-68 (dr9-7): except-içinde raise'lerin TÜMÜ explicit zincirli
    (from e / from None) — kalan 0 (AST-kapısı; merged dahil)."""
    import ast as _ast
    eksik = []
    for d in sorted((ROOT / "src").glob("*.py")):
        if d.name == "zeyrek_combined.py":
            continue
        agac = _ast.parse(d.read_text(encoding="utf-8"))
        for node in _ast.walk(agac):
            if not isinstance(node, _ast.ExceptHandler):
                continue
            for x in _ast.walk(node):
                if isinstance(x, _ast.Raise) and x.exc is not None and x.cause is None:
                    eksik.append(f"{d.name}:{x.lineno}")
    assert not eksik, f"from-eksik raise'ler: {eksik}"

# ── aday-66-düzeltme (8.-koşum-4F): caplog root-propagation'a-bağımlı;
# Docker-pytest-sürümünde records boş kalıyordu. Kaynak-logger'a doğrudan
# handler → tüm ortamlarda deterministik yakalama.
import logging as _logging
from contextlib import contextmanager as _contextmanager


class _KayitYakala(_logging.Handler):
    def __init__(self):
        super().__init__()
        self.kayitlar = []

    def emit(self, record):
        self.kayitlar.append(record)


@_contextmanager
def _pdfchat_log_yakala(seviye=_logging.WARNING):
    logger = _logging.getLogger("pdfchat")
    yakala = _KayitYakala()
    eski = logger.level
    logger.addHandler(yakala)
    logger.setLevel(seviye)
    try:
        yield yakala.kayitlar
    finally:
        logger.removeHandler(yakala)
        logger.setLevel(eski)
