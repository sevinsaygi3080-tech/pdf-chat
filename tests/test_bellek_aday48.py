"""aday-48 pinleri: dış-rapor-4 onaylı yama-seti (1+2+3).

- terim kaynak-sözcük-sınırı (Gestellen-senaryosu negatif-testli)
- tr_lower/_normalize_turkish >1024 kr önbellek-baypası (merged + v44-yedeği)
- FAISS cache-load tek-geçici yardımcısı (build-yeri aday-43'te kalır)
"""
import numpy as np
import pytest

import pdf_chat_app_v44 as app
import merged_auxiliary_modules as aux
import pdfchat_terimler as T


# ── 1) terim kaynak-sözcük-sınırı ────────────────────────────────────

def test_terim_kaynak_sozcuk_siniri():
    d = {"gestell": "SAHA"}
    # kaynakta terim yalnız daha uzun bir sözcüğün parçasıysa uygulanmaz
    assert T.terim_uygula("Gestellen", "GESTELL", d) == ("GESTELL", 0)
    assert T.terim_uygula("Gestellendirme", "GESTELL", d) == ("GESTELL", 0)
    assert T.terim_uygula("GESTELLX", "GESTELL", d) == ("GESTELL", 0)
    # bağımsız kaynak-geçişi hâlâ değişir
    m, n = T.terim_uygula("Das Gestell steht dort.", "Das GESTELL steht.", d)
    assert (m, n) == ("Das SAHA steht.", 1)
    # Türkçe-duyarsız kaynak-koşulu korunur (aday-9 davranışı)
    assert T.terim_uygula("DAS GESTELL", "GESTELL", d) == ("SAHA", 1)


def test_terim_kaynak_siniri_hedef_tarafi_degismedi():
    """Hedef-tarafı sınır-kuralı aynen: bağımsız olmayan hedef-geçişi zaten
    uygulanmıyordu (mevcut fixture) — kaynak-sınırıyla birlikte çift-taraf."""
    d = {"gestell": "SAHA"}
    # hedefte terim bağımsız değil (Gestelle ⊃ Gestell) → yine değişmez
    assert T.terim_uygula("Gestell", "Gestelle dawstwa", d) == ("Gestelle dawstwa", 0)


def test_terim_kaynak_siniri_unicode_sozcuk():
    d = {"deniz": "SEA"}
    # Türkçe harf içeren komşuluk: 'denizlerde' parça; 'denizde' de parça
    assert T.terim_uygula("denizler ve kıyılar", "DENİZLER and shores", d)[1] == 0
    assert T.terim_uygula("bu deniz, o orman", "bu DENİZ, o orman", d) == ("bu SEA, o orman", 1)


# ── 2) tr_lower / _normalize_turkish baypas ──────────────────────────

def test_tr_lower_baypas_merged():
    uzun = "Kitaplar ve deniz hakkında İĞRENç İVme " * 40
    assert len(uzun) > 1024
    assert aux.tr_lower(uzun) == aux.tr_lower_saf(uzun)      # çıktı birebir
    once = aux._tr_lower_onbellekli.cache_info().currsize
    assert aux.tr_lower(uzun) == aux.tr_lower_saf(uzun)      # ikinci çağrı yine ham
    assert aux._tr_lower_onbellekli.cache_info().currsize == once  # önbelleğe girmedi
    assert aux.tr_lower("İğrenç İVme") == "iğrenç ivme"      # kısa → önbellekli
    assert aux._tr_lower_onbellekli.cache_info().currsize == once + 1
    assert aux.tr_lower("") == ""                             # boş güvenli


def test_tr_lower_kimlik_pini_korunur():
    """test_inceleme_yamalari:79 kimlik-pini — yama adları korur."""
    assert app.tr_lower is aux.tr_lower
    assert app.tr_lower_saf is aux.tr_lower_saf


def test_normalize_turkish_baypas_ve_onbellek():
    uzun = "Kitaplar ve deniz hakkında İĞRENç İVme öçşğü " * 40
    assert len(uzun) > 1024
    beklenen = app._normalize_turkish_ham(uzun)
    assert app._normalize_turkish(uzun) == beklenen
    once = app._normalize_turkish_onbellekli.cache_info().currsize
    assert app._normalize_turkish(uzun) == beklenen           # yine ham
    assert app._normalize_turkish_onbellekli.cache_info().currsize == once
    kisa = "İğrenç ÖÇŞĞÜ ıI"
    assert app._normalize_turkish(kisa) == app._normalize_turkish_ham(kisa)
    assert app._normalize_turkish_onbellekli.cache_info().currsize == once + 1


def test_v44_yedek_dal_kaynak_pini():
    """ImportError-dalı (merged yokken) aynı baypası taşımali."""
    import inspect
    src = inspect.getsource(app)
    assert "except ImportError:  # merged yüklenemediyse yerel yedek" in src
    assert src.count("def _ham_tr_kucult") == 1
    assert src.count("> 1024:") == 2   # yedek-tr_lower + _normalize_turkish


# ── 3) FAISS cache-load tek-geçici yardımcısı ────────────────────────

def test_faiss_normlu_kopya():
    girdi = np.array([[3.0, 4.0], [0.0, 0.0], [1.0, 0.0]], dtype=np.float32)
    cikti = app._faiss_normlu_kopya(girdi)
    assert cikti.dtype == np.float32
    assert not np.shares_memory(cikti, girdi)                 # bağımsız kopya
    # girdi DEĞİŞMEDİ (yerinde-normalizasyon build-yoluna özgü)
    np.testing.assert_array_equal(
        girdi, np.array([[3.0, 4.0], [0.0, 0.0], [1.0, 0.0]], dtype=np.float32))
    np.testing.assert_allclose(cikti[0], [0.6, 0.8], rtol=1e-6)
    assert cikti[1][0] == 0.0 and cikti[1][1] == 0.0          # sıfır-satır koruması
    np.testing.assert_allclose(cikti[2], [1.0, 0.0], rtol=1e-7)
    # fp16 girdi fp32'ye yükselir
    cikti16 = app._faiss_normlu_kopya(girdi.astype(np.float16))
    assert cikti16.dtype == np.float32
    np.testing.assert_allclose(cikti16[0], [0.6, 0.8], rtol=1e-3)


def test_faiss_normlu_kopya_eski_yolla_es_deger():
    """Eski iki-adımlı biçimle bit-düzeyinde eş sonuç (reader-davranışı)."""
    rng = np.random.default_rng(5)
    v = rng.standard_normal((50, 16)).astype(np.float32)
    v[7] = 0.0                                                # sıfır-satır
    eski = (v / np.where(np.linalg.norm(v, axis=1, keepdims=True) == 0, 1,
                         np.linalg.norm(v, axis=1, keepdims=True))).astype(np.float32)
    yeni = app._faiss_normlu_kopya(v)
    np.testing.assert_array_equal(yeni, eski)


def test_kaynak_pinleri():
    import inspect
    src = inspect.getsource(app)
    # reader artık tek-geçici yardımcıyı kullanıyor
    assert src.count("normed = _faiss_normlu_kopya(index.embeddings)") == 1
    # eski iki-adımlı reader biçimi KALDIRILDI
    assert "normed = (index.embeddings / norms).astype(np.float32)" not in src
    # build-yeri aday-43 yerinde-normalize olarak KALDI (geriye-gidiş yok)
    assert src.count("self.embeddings /= norms") == 1
    assert "normed = (self.embeddings / norms)" not in src
    # yardımcı tekdefa + girdi-değişmez kopya
    assert src.count("def _faiss_normlu_kopya(") == 1
    assert 'np.array(vektorler, dtype=np.float32, order="C", copy=True)' in src
    # terim kaynak-sınırı
    import inspect as _i
    tsrc = _i.getsource(T)
    assert "if not kaynak_desen.search(kaynak_t):" in tsrc
    assert "if anahtar not in kaynak_t:" not in tsrc
    # tr_lower baypas (merged)
    msrc = inspect.getsource(aux)
    assert msrc.count("> 1024:") == 1
    assert "def _tr_lower_onbellekli" in msrc
