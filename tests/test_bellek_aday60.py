"""aday-60: dış-rapor-7'den kanıtla-doğrulanmış küçük-düzeltmeler.

- O7: SurecEmbedding._oku bozuk-çocuk-yanıtında ana-süreci çökertmesin
  (canlı-repro: JSONDecodeError FIRLATIYORDU; şimdi None + süreç-kurban)
- O8: geçici-dizin guard'ı startswith → is_relative_to (kardeş-önek)
- O9: okuma-yolu mkdir'siz (salt-okunur veri dizininde okuma çökmez)
- Y2: LockManager._sahip defteri — çapraz-thread salımda _held doğru temizlenir
  (canlı-kanıt: is_held VAR ve stale-girdi ile yanlış-cevap veriyordu)
- Y3: _split_pdf_into_chunks + MIN/MAX/CHUNK sabitleri ölü-tanım (iki-dosya) kalktı
AYNI-process kuralı: 59 + markdown_xss + okuma ile birlikte koşulmalı.
aday-62a/61x dersi: LockManager __new__-SINGLETON'dur (app.lock_mgr'in
kendisi) — gerçek 'send' gibi canlı-adlara dokunmak uygulama-kilidini kirletir
(okuma-GUI-testlerinin _send()'ini bloklamıştı); testler özel-ad kullanır.
Kanıt-dosyası: dogrulama/dis-rapor-7-dogrulamasi-20261112.md
"""
import threading
import types
from pathlib import Path

import pdf_chat_app_v44 as app
import pdfchat_embed_islem as emb_mod
import pdfchat_okuma as okuma

ROOT = Path(__file__).resolve().parent.parent


# ─────────────── O7 ───────────────

class _FakeStd:
    def __init__(self, satirlar):
        self.satirlar = list(satirlar)

    def readline(self):
        return self.satirlar.pop(0) if self.satirlar else b""

    def close(self):
        pass  # _temizle_surec stdout.close() çağırır


def _emb(satirlar):
    """SurecEmbedding __init__'siz; süreç-sahtesi _temizle_surec'e uygun."""
    surec = types.SimpleNamespace(
        stdout=_FakeStd(satirlar), stdin=None, pid=4242,
        terminate=lambda: None, kill=lambda: None, wait=lambda timeout=5: 0)
    m = emb_mod.SurecEmbedding.__new__(emb_mod.SurecEmbedding)
    m._surec = surec
    return m


def test_o7_bozuk_json_none_doner_ve_surec_kurban():
    m = _emb([b"{BOZUK-JSON"])
    assert m._oku() is None          # önceden: JSONDecodeError fırlatıyordu
    assert m._surec is None          # desync → süreç kurban; sonraki kullanım taze


def test_o7_bozuk_utf8_none_doner():
    assert _emb([b"\xff\xfe{}"])._oku() is None


def test_o7_gecerli_satir_doner():
    assert _emb([b'{"ok": 1}'])._oku() == {"ok": 1}


def test_o7_bos_stdout_none():
    assert _emb([])._oku() is None


# ─────────────── O9 ───────────────

def test_o9_salt_okunur_ana_dizin_okuma_cokmez(tmp_path):
    tmp_path.chmod(0o500)
    try:
        assert okuma.konum_oku(tmp_path, "x.pdf") is None
        assert okuma.yer_imleri_oku(tmp_path, "x.pdf") == []
        assert okuma.konum_sil(tmp_path, "x.pdf") is False
        assert okuma.tum_konumlar(tmp_path) == {}
    finally:
        tmp_path.chmod(0o700)


def test_o9_yazma_yolu_mkdir_kurur_okuma_doner(tmp_path):
    okuma.konum_yaz(tmp_path, "x.pdf", 3)
    assert okuma.konum_oku(tmp_path, "x.pdf")["sayfa"] == 3
    okuma.yer_imi_ekle(tmp_path, "x.pdf", 5, "et")
    assert okuma.yer_imleri_oku(tmp_path, "x.pdf")[0]["sayfa"] == 5


# ─────────────── Y2 ───────────────

def test_y2_capraz_thread_salim_defteri_temizler():
    # aday-62a: LockManager SINGLETON — app.lock_mgr'in kendisi döner! Gerçek
    # 'send' adını kullanmak uygulama-kilidini kirletiyordu (7. koşum F2);
    # test özel-ad kullanır (koşumlar-arası izolasyon geri geldi).
    lm = app.LockManager()
    assert lm.try_acquire("aday60-y2-test") is True  # ana-thread alır
    t = threading.Thread(target=lambda: lm.release("aday60-y2-test"))
    t.start(); t.join()                            # worker bırakır (gerçek-akış)
    with lm._held_lock:
        assert lm._held == {}, "stale-defter girdisi kaldı"
        assert lm._sahip == {}
    assert lm.try_acquire("aday60-y2-test") is True  # kilit+defter temiz/kullanılabilir
    lm.release("aday60-y2-test")                     # test-bitti-temiz
    # aday-61x guard: rezerve-uygulama-adları asla dokunulmamış kalmalı
    assert not ({"send", "pdf", "history", "ui"} & set(lm._sahip))


def test_y2_ayni_thread_is_held_tutarli():
    lm = app.LockManager()
    with lm.acquire("aday60-y2-test-2"):
        assert lm.is_held("aday60-y2-test-2") is True
        assert lm._sahip.get("aday60-y2-test-2") == threading.get_ident()
    assert lm.is_held("aday60-y2-test-2") is False
    # aday-61x guard: rezerve-uygulama-adları asla dokunulmamış kalmalı
    assert not ({"send", "pdf", "history", "ui"} & set(lm._sahip))


# ─────────────── kaynak-pinleri ───────────────

def test_pinler():
    v44 = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    # aday-202 modülerleştirme: LockManager pdfchat_concurrency'ye taşındı;
    # v44 hâlâ adı import edip ihrak eder (v44.LockManager geçerli).
    cc = (ROOT / "src" / "pdfchat_concurrency.py").read_text(encoding="utf-8")
    assert "from pdfchat_concurrency import CancelSignal, LockManager, LRUCache" in v44
    assert "self._sahip: dict[str, int] = {}" in cc
    assert cc.count("self._sahip[name] = thread_id") == 2      # acquire + try_acquire
    assert "sahip = self._sahip.pop(name" in cc                # 2 salım-yolu
    assert "Path(_temp_dir).is_relative_to(_sys_tmp)" in v44
    assert "_temp_dir.startswith(_sys_tmp)" not in v44
    assert cc.count("def is_held(") == 1                        # dokunulmadı
    o = (ROOT / "src" / "pdfchat_okuma.py").read_text(encoding="utf-8")
    assert "def _klasor_oku(" in o
    assert o.count("_yaz_atomik(_klasor(data_dir)") == 5         # yazma-yolları mkdir'li kalır (aday-70: +yer_imi_duzenle)
    e = (ROOT / "src" / "pdfchat_embed_islem.py").read_text(encoding="utf-8")
    assert "except (UnicodeDecodeError, json.JSONDecodeError) as exc:" in e
    assert "self._temizle_surec()" in e


def test_y3_olu_tanimlar_kalkti():
    for ad in ("pdf_chat_app_v44.py", "merged_auxiliary_modules.py"):
        kaynak = (ROOT / "src" / ad).read_text(encoding="utf-8")
        for desen in ("_split_pdf_into_chunks", "MIN_CHUNK_LEN",
                      "MAX_CHUNK_LEN", "CHUNK_OVERLAP_LEN"):
            assert desen not in kaynak, (ad, desen)
    chunking = (ROOT / "src" / "pdfchat_chunking.py").read_text(encoding="utf-8")
    assert "def split_document_chunks" in chunking               # gerçek-bölücü duruyor
