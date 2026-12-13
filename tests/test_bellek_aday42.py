"""aday-42 bellek-pinleri: BM25/semantik parça-dizgisi paylaşımı.

Kurallar:
- _dizgi_paylas eş-icerikli dizgileri nesne-düzeyinde paylaşır; içerik birebir
  korunur; kaynak-içi tekrarlar da tekilleşir (ilk-örnek); boş/None/karışık
  tip güvenli.
- İki hook da install ÖNCESİ çalışır ve yalnız kendi yayımlanmamış listesini
  değiştirir (kaynak-pin'leri sıra-kanıtlı).
- Paylaşım _pages önbelleğini (aday-41) bozmaz: içerik değişmediği için
  önbellek-girdileri geçerli kalır.
"""
from types import SimpleNamespace

import pytest

import pdf_chat_app_v44 as app
import merged_auxiliary_modules as aux


def _kopya_liste(kaynak):
    """İçerik-eş, NESNE-ayrı dizgi listesi üretir (ikinci motoru simüle eder)."""
    return [(s + " ")[:-1] for s in kaynak]


# ── _dizgi_paylas birim-testleri ─────────────────────────────────────

def test_dizgi_paylas_es_icerigi_paylasir():
    kaynak = ["birinci parça metni", "ikinci parça metni"]
    hedef = _kopya_liste(kaynak)
    assert all(a is not b for a, b in zip(kaynak, hedef))
    n = app._dizgi_paylas(kaynak, hedef)
    assert n == 2
    assert all(a is b for a, b in zip(kaynak, hedef))
    assert hedef == kaynak  # içerik birebir


def test_dizgi_paylas_kaynak_ici_tekrari_tekillestirir():
    """Kaynakta tekrar eden içerikler tek nesneye iner (bonus dedup)."""
    tekrar = "aynı tablo satırı içeriği"
    kaynak = [tekrar, "farklı", (tekrar + " ")[:-1]]  # 0 ve 2 içerik-eş, nesne-ayrı
    hedef = _kopya_liste(kaynak)
    n = app._dizgi_paylas(kaynak, hedef)
    assert n == 3
    assert hedef[0] is hedef[2]  # ilk-örnek nesne paylaşıldı
    assert hedef[0] is kaynak[0]


def test_dizgi_paylas_bos_ve_tipler_guvenli():
    assert app._dizgi_paylas([], []) == 0
    assert app._dizgi_paylas(None, ["x"]) == 0
    assert app._dizgi_paylas(["x"], None) == 0
    karisik_kaynak = ["uzun ve benzersiz bir dizgi içeriği A", 5, None]
    karisik_hedef = [(karisik_kaynak[0] + " ")[:-1], 7, None, "b"]
    n = app._dizgi_paylas(karisik_kaynak, karisik_hedef)
    assert n == 1 and karisik_hedef[0] is karisik_kaynak[0]
    assert karisik_hedef[1:] == [7, None, "b"]  # str olmayanlara dokunulmaz


def test_dizgi_paylas_gercek_bm25_parcalari_ile():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    lemma = app.TurkishLemmatizer()
    assert lemma._ensure_loaded()
    idx = app.BM25PageIndex(lemma)
    metin = ("--- Sayfa 1 ---\nKitaplar ve kitapların dünyası hakkında yazılar.\f"
             "--- Sayfa 2 ---\nDeniz ve orman hakkında farklı bilgiler.\f"
             "--- Sayfa 3 ---\nDağ köylerinde yaşam farklıdır.")
    idx.build(metin)
    assert idx.is_ready
    once_pages = idx._pages
    hedef = _kopya_liste(idx._chunks)
    n = app._dizgi_paylas(idx._chunks, hedef)
    assert n == len(idx._chunks)
    assert hedef == list(idx._chunks)
    # aday-41 _pages önbelleği paylaşım-saatronunda geçerliliğini korur
    assert idx._pages == once_pages


def test_dizgi_paylas_benzer_ama_es_olmayan_dizgiyi_dokunmaz():
    kaynak = ["kitaplar hakkında"]
    hedef = ["kitaplar hakkında "]  # fazladan boşluk — eş değil
    n = app._dizgi_paylas(kaynak, hedef)
    assert n == 0
    assert hedef == ["kitaplar hakkında "]


# ── kaynak-pin'leri: hook yerleşimi ve tekdefalık ────────────────────

def test_yardimci_tekdefa_ve_hook_kaynak_pinleri():
    import inspect
    src = inspect.getsource(app)
    assert src.count("def _dizgi_paylas(kaynak_parcalar, hedef_parcalar)") == 1
    # semantik hook: BM25'ten paylaşır
    assert src.count('_bm25_indeksi = expected_record.get("bm25_index")') == 1
    assert 'log.info("Semantik: %d parça dizgisi BM25 ile paylaşıldı", _paylasilan)' in src
    # BM25 hook: semantikten paylaşır
    assert src.count('_sem_indeksi = expected_record.get("semantic_index")') == 1
    assert 'log.info("BM25: %d parça dizgisi semantik ile paylaşıldı", _paylasilan)' in src
    # iki hook da _dizgi_paylas'ı tam iki kez çağırır
    assert src.count("_dizgi_paylas(\n") == 2


def test_hooklar_install_oncesi_sirali():
    """Paylaşım yalnız yayımlanmamış (install-öncesi) listeyle çalışmalı."""
    import inspect
    src = inspect.getsource(app)
    # semantik: paylaşım bloğu install(semantic_index) çağrısından ÖNCE gelmeli
    sem_baslangic = src.index("_build_semantic_index(self, path")
    paylasim = src.index('_bm25_indeksi = expected_record.get("bm25_index")', sem_baslangic)
    install = src.index("if install(semantic_index):", paylasim)
    assert paylasim < install
    # BM25: paylaşım bloğu kayıt-yayımı (installed=False) bloğundan ÖNCE gelmeli
    bm25_baslangic = src.index("_build_bm25_index(self, path")
    paylasim_b = src.index('_sem_indeksi = expected_record.get("semantic_index")', bm25_baslangic)
    yayim_b = src.index("installed=False\n", paylasim_b)
    assert paylasim_b < yayim_b
