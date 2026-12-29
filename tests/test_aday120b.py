# aday-120b pinleri — Aşama-1 ölçüm-altyapısı (bench + VmRSS hattı).
# Ölçüm-SONUÇ (2026-11-19, sandbox, gerçek-tez-PDF 130 sayfa/499k-karakter):
# BM25-rebuild ort=19837 ms — harici-raporun "~50 ms" iddiası ~400× yanlış;
# bırakma-kararı disk-imzası-ŞART kuralıyla güncellendi (tasarım-belgesi).
import pathlib
import re

KOK = pathlib.Path(__file__).resolve().parents[1]
APP = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
RAPOR = (KOK / "dogrulama" / "dis-rapor-8-dogrulamasi-20261112.md").read_text(
    encoding="utf-8")


def blok(metin: str, fon_adi: str) -> str:
    m = re.search(rf"(?m)^[ \t]*{re.escape(fon_adi)}\(", metin)
    assert m, f"{fon_adi} bulunamadı"
    satirlar = metin[m.start():].splitlines(keepends=True)
    parca = [satirlar[0]]
    for satir in satirlar[1:]:
        if satir and not satir[0].isspace():
            break  # sonraki top-level satır → gövde bitti
        parca.append(satir)
    return "".join(parca)


def test_bench_script_yapisal():
    bench = (KOK / "scripts" / "bm25_bench.py").read_text(encoding="utf-8")
    assert "BM25PageIndex(lemma)" in bench
    assert "perf_counter" in bench
    # aday-120b pin-evrimi (5): argümansız-fallback kalktı → tp.close() geldi
    assert "get_text_range" in bench and "tp.close()" in bench
    assert "RESULT ort=" in bench  # ayrıştırılabilir-çıktı
    # Aşama-3: --disk-rejimi (kanıt-betikten-tekrar-üretilebilir) + yol-adayları
    assert "--disk" in bench and "load_index_from_disk" in bench
    assert "_uygulama_modulu" in bench
    assert "app._lemmatizer" in bench  # loader-global-dersi-gömülü


def test_vmrss_helper_ve_uc_gate():
    h = blok(APP, "def _vmrss_mb")
    assert "/proc/self/status" in h and "VmRSS:" in h
    assert "aday-120b: Linux-dışı/okunamaz" in h  # hijye-uyumlu-pass
    assert APP.count("PDFCHAT_MEMORY_DEBUG") == 3
    # tick-gate VmRSS+available çift-değer
    t = blok(APP, "def _memory_watch_tick")
    assert "Bellek-izleme: VmRSS=" in t
    # release-ve-unload-gate
    r = blok(APP, "def _release_native_memory")
    assert "Native bellek iadesi sonrası VmRSS=" in r
    u = blok(APP, "def _unload_semantic_model")
    assert "Boşaltma sonrası VmRSS=" in u


def test_olcum_sonucu_ve_kisit_rapor_kayitli():
    duz = " ".join(RAPOR.split())
    assert "19837" in duz  # BM25-rebuild ort-ms (gerçek-ölçüm)
    assert "50 ms" in duz  # analist-iddiasının-yanlışlığı kaydı
    # aday-120b-FINAL: disk-load bench → 33× (bırakma-kararı kilitli)
    assert "595.7" in duz
    assert "33×" in duz
    assert "MALESEF OLMUYOR" in duz  # Codespace-kısıt kaydı (aday-117)
    assert "Docker-native" in duz  # kalan-tek-canlı-yol


def test_asama2_yardimcilar():
    # bırakıcı: imza-kapısı + TOCTOU-güvenli-yeniden-doğrulama + sessiz-düşme-yok
    r = blok(APP, "def _release_passive_indexes")
    assert "ERTELENDİ" in r
    assert "kayit.get(\"_bm25_build_active\")" in r
    # aday-120b Aşama-3: glob-kapısı → imza-kapısı; kimlik-2× + aktiflik-son-kontrol
    assert "_bm25_disk_identity_ok(yol, _nesne)" in r
    assert "_bm25_cache_file_exists" not in r
    assert r.count("is not _nesne") == 2
    assert "yol == self.active_pdf_path" in r
    for anahtar in ("bm25_index", "_bm25_bound_index", "_bm25_bound_text", "_bm25_bound_record_id"):
        assert f'kayit.pop("{anahtar}", None)' in r
    assert "aktif-belge asla bırakılmaz" in r and "sessiz-düşme-yok" in r


def test_asama2_hooklar():
    a = blok(APP, "def _set_active_pdf")
    assert '_release_passive_indexes("gecis", hedef=old_active)' in a
    assert "if not newly_loaded:" in a  # çift-build-koru: restore-yoluna-dokunma
    assert "_start_document_indexes(path, geri_text)" in a
    assert "pasif belge yeniden aktif" in a
    t = blok(APP, "def _memory_watch_tick")
    assert "_release_passive_indexes('dusuk-ram')" in t
    st = blok(APP, "def _start_document_indexes")
    assert 'index_record["_bm25_build_active"]=True  # aday-120b: in-flight-guard' in st
    b = blok(APP, "def _build_bm25_index")
    assert b.count('_bm25_build_active"] = False  # aday-120b: guard-sonu') == 2
    assert "rebuild başlıyor (büyük belgelerde ~20 s)" in b  # LOUD: sessiz-20s-yasak


def test_asama2_docstring_gercekler():
    # bayat-50ms-docstring'leri kalmamalı — ölçümle-uyum (~0.6 s)
    assert "~50ms" not in APP
    assert "~0.6 s" in APP and "33×-kazanç" in APP


def test_semantik_birakma_adayi_kapandi():
    # Aşama-5 hükmü: kazanç ~4-5 MB/belge, restore soğuk-ilk ~3 s ve düşük-RAM
    # tetikleyicisiyle çelişir — aday kapatıldı. Kapatmanın kodu: bırakıcı
    # yalnız BM25 indeksini/pop anahtarlarını temizler; semantic_index'e
    # dokunmaz (blok() burada gövdeyi yanlış-yakalar — aşağıda düz metin-pin).
    assert 'kayit.pop("semantic_index", None)' not in APP
    assert 'rec.pop("semantic_index"' not in APP
    assert "Açık-aday: semantik-bırakma" not in APP
    assert "Açık-aday: semantik-bırakma" not in (KOK / "README.md").read_text(encoding="utf-8")
    duz = " ".join((KOK / "dogrulama" / "README-gelistirme-arsivi.md")
                   .read_text(encoding="utf-8").split())
    assert "Semantik-bırakma adayı Aşama-5 ölçümüyle DÜŞÜK-DEĞERLİ bulundu ve KAPATILDI" in duz


def test_asama3_imza_kapisi_ve_loud():
    # imza-kapısı: in-memory-index'ten pipeline imzası + disk-dict eşleşmesi
    g = blok(APP, "def _bm25_disk_identity_ok")
    assert "pipeline_signature(index_obj, lemmatizer)" in g
    assert "_stemmer" in g and "_bm25_pipeline_signature" in g
    assert "_KisitliUnpickler" in g
    assert "bozuk-dosya bırakma-İZNİ-vermez" in g  # hijye-gerekçe-gömülü
    # LOUD: bm25-dalı tüm None-dönüşleri gerekçeli (sessiz-None→miss yasak)
    d = blok(APP, "def _deserialize_index")
    assert d.count("aday-120b") >= 6
    assert d.count("log.warning") >= 6
    # ölü-kapı modülden tamamen kalktı
    assert APP.count("_bm25_cache_file_exists") == 0
