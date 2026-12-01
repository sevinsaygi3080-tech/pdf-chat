"""aday-41: bellek-kullanım senaryoları — ölçüm betiği (§1/§12 'önce ölç').

Standalone: pytest toplamaz (benchmark_ öneki). src cwd'sinde koş:
    cd src && ../..venv/bin/python ../tests/benchmark_bellek_senaryolari.py

Senaryolar (tepe = tracemalloc Python-yığını; RSS = süreç ikamet-artışı):
  S1  Belge-okuma (read_pdf) — sentetik 200 sayfa
  S2  BM25 kurulumu (BM25PageIndexFast.build) — sentetik 60 sayfa
  S3  Semantik FAISS 'normed' geçici-kopyası — sentetik 20k×384 float32
  S4  OCR tek-sayfa raster (convert_from_path 300 DPI + tesseract çocuğu)
  S5  Belge-çeviri: ESKİ biriktirmeli vs YENİ akış-yazıcı — 300 sayfa
  S6  Görüntüleyici render hattı (pixmap→png→b64) + BaytLRU 64 MB bütçe
  S7  Oturum-kaydı kopyası + JSON (5 belge × 500 ileti)
  S8  _pages erişim maliyeti: ilk (kurulum) vs ikinci (önbellek) — 300 sayfa
  S9  Sözlük-modeli (Zeyrek/vnlp) yerleşik RSS
"""
from __future__ import annotations

import json
import resource
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

import fitz

sys.path.insert(0, str(Path.cwd()))  # src cwd'sinden koşulur (modül-içe-aktarımlar için)

SONUC: list[tuple[str, str, str]] = []


def kaydet(ad, olcu, deger):
    SONUC.append((ad, olcu, deger))
    print(f"  {olcu:<38} {deger}")


def tepe_mb(fn):
    """fn'i tracemalloc altında koşturur → (python-yığını tepe MB, sonuç)."""
    tracemalloc.start()
    sonuc = fn()
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak / 2**20, sonuc


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**10


def cocuk_rss_mb():
    return resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 2**10


def sentetik_pdf(yol: Path, sayfa: int, kelime: int = 150) -> None:
    doc = fitz.open()
    cumle = ("Kitaplar ve kitapların dünyası hakkında ayrıntılı yazılar; "
             "deniz, orman ve dağ köylerinde yaşam üzerine notlar. ")
    for i in range(sayfa):
        sayfa_metni = (cumle * kelime)[: kelime * 12]
        sayfa_obj = doc.new_page()
        sayfa_obj.insert_textbox(fitz.Rect(50, 50, 545, 780),
                                 f"--- Sayfa {i+1} ---\n" + sayfa_metni,
                                 fontsize=10)
    doc.save(str(yol))
    doc.close()


def bm25_metni(sayfa: int) -> str:
    cumle = ("Kitaplar ve kitapların dünyası hakkında yazılar.\n\n"
             "Deniz ve orman hakkında farklı bilgiler. ")
    return "\f".join(f"--- Sayfa {i+1} ---\n{cumle * 8}" for i in range(sayfa))


# ── S1: belge-okuma ───────────────────────────────────────────────────
def s1():
    print("S1 Belge-okuma (read_pdf, 200 sayfa × ~1.2k kr):")
    import pdf_chat_app_v44 as app
    with tempfile.TemporaryDirectory() as d:
        pdf = Path(d) / "s1.pdf"
        sentetik_pdf(pdf, 200)
        bayt = pdf.stat().st_size / 2**20
        kaydet("S1", "dosya-boyutu", f"{bayt:.1f} MB")
        peak, (metin, sayfa) = tepe_mb(lambda: app.read_pdf(str(pdf)))
        kaydet("S1", "metin-uzunluğu", f"{len(metin)/2**20:.1f} MB ({sayfa} sayfa)")
        kaydet("S1", "python-tepe", f"{peak:.1f} MB")
        kaydet("S1", "tepe/dosya oranı", f"{peak / max(bayt, 1e-9):.1f}×")


# ── S2: BM25 kurulumu ────────────────────────────────────────────────
def s2():
    print("S2 BM25 kurulumu (60 sayfa, gerçek Zeyrek):")
    import pdf_chat_app_v44 as app
    metin = bm25_metni(60)
    kaydet("S2", "metin-uzunluğu", f"{len(metin)/2**20:.2f} MB")
    lemma = app.TurkishLemmatizer()
    assert lemma._ensure_loaded()
    idx = app.BM25PageIndex(lemma)
    basla = time.perf_counter()
    peak, _ = tepe_mb(lambda: idx.build(metin))
    kaydet("S2", "python-tepe (build)", f"{peak:.1f} MB ({time.perf_counter()-basla:.1f} s)")
    tok = sum(len(t) for t in idx._corpus_tokens)
    kaydet("S2", "_corpus_tokens toplam-token", f"{tok:,}")
    kaydet("S2", "chunk sayısı", f"{len(idx._chunks)}")


# ── S3: normed geçici-kopyası ────────────────────────────────────────
def s3():
    print("S3 Semantik FAISS 'normed' kopyası (20.000×384 f32):")
    import numpy as np
    emb = np.random.default_rng(7).standard_normal((20_000, 384), dtype=np.float32)
    temel = emb.nbytes / 2**20

    def islem():
        norms = np.linalg.norm(emb, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        normed = (emb / norms).astype(np.float32)
        return normed.nbytes

    peak, normed_b = tepe_mb(islem)
    kaydet("S3", "embeddings", f"{temel:.1f} MB")
    kaydet("S3", "python-tepe (norms+normed)", f"{peak:.1f} MB")
    kaydet("S3", "tepe/embeddings oranı", f"{peak / temel:.2f}× (geçici ~2×)")
    kaydet("S3", "normed boyutu", f"{normed_b/2**20:.1f} MB")


# ── S4: OCR tek-sayfa raster ─────────────────────────────────────────
def s4():
    print("S4 OCR tek-sayfa (pypdfium2 render 300 DPI + tesseract):")
    import pypdfium2 as pdfium  # aday-82
    with tempfile.TemporaryDirectory() as d:
        pdf = Path(d) / "s4.pdf"
        doc = fitz.open()
        sayfa = doc.new_page(width=595, height=842)
        # gürültülü tam-sayfa görüntü → gerçek raster işi
        pik = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 1190, 1684), False)
        pik.clear_with(90)
        sayfa.insert_image(fitz.Rect(0, 0, 595, 842), pixmap=pik)
        sayfa.insert_textbox(fitz.Rect(50, 50, 545, 780), "Merhaba dünya " * 400,
                             fontsize=12)
        doc.save(str(pdf))
        doc.close()
        once = cocuk_rss_mb()
        def _render():
            belge = pdfium.PdfDocument(str(pdf))
            try:
                return [belge[0].render(scale=300 / 72.0).to_pil()]
            finally:
                belge.close()
        peak, resimler = tepe_mb(_render)
        resim = resimler[0]
        kaydet("S4", "PIL görüntü", f"{resim.width}×{resim.height}, "
               f"{resim.width*resim.height*3/2**20:.1f} MB (RGB eşdeğeri)")
        kaydet("S4", "python-tepe (raster)", f"{peak:.1f} MB")
        try:
            import pytesseract
            pytesseract.get_tesseract_version()
            metin = pytesseract.image_to_string(
                resim, lang="eng", timeout=60, config="--oem 3 --psm 6")
            kaydet("S4", "tesseract çocuğu peak-RSS", f"{cocuk_rss_mb()-once:.1f} MB")
            kaydet("S4", "OCR metni", f"{len(metin.strip())} kr")
        except ModuleNotFoundError:
            # pytesseract yoksa ikili tesseract'ı doğrudan ölç (aynı zaman-aşımı yok)
            gecici = Path(d) / "s4.png"
            resim.save(gecici)
            once_c = cocuk_rss_mb()
            import subprocess
            cikti = subprocess.run(
                ["tesseract", str(gecici), str(Path(d) / "out"), "--oem", "3", "--psm", "6"],
                capture_output=True, timeout=90)
            kaydet("S4", "tesseract çocuğu peak-RSS", f"{cocuk_rss_mb()-once_c:.1f} MB")
            metin = (Path(d) / "out.txt").read_text(encoding="utf-8")
            kaydet("S4", "OCR metni", f"{len(metin.strip())} kr (rc={cikti.returncode})")
        except Exception as e:
            kaydet("S4", "tesseract", f"atlandı: {type(e).__name__}")
        for r in resimler:
            try:
                r.close()
            except (AttributeError, OSError):
                pass


# ── S5: belge-çeviri — eski vs akış ──────────────────────────────────
def s5():
    print("S5 Belge-çeviri bellek-tepesi (300 sayfa × ~1.2k kr, kimlik-çeviri):")
    import pdf_chat_app_v44 as app
    metinler = [(i + 1, f"--- Sayfa {i+1} ---\n" + "Deniz ve orman hakkında bilgiler. " * 30)
                for i in range(300)]
    tam_metin = "\n".join(m for _n, m in metinler)

    def eski_yol():
        satirlar = []
        for sayfa_no, m in metinler:
            satirlar.append((sayfa_no, m, m.upper()))  # kimlik-çeviri
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "eski.html"
            app.belge_ceviri_html_yaz("S5.pdf", "tr", "en", satirlar, yol)
            return yol.stat().st_size

    def akis_yol():
        yaz = app.BelgeCeviriAkisYazici()
        for sayfa_no, m in metinler:
            yaz.satir_ekle(sayfa_no, m, m.upper())
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "akis.html"
            yaz.bitir("S5.pdf", "tr", "en", yol)
            return yol.stat().st_size

    kaydet("S5", "girdi metin (sayfa_metinleri)", f"{len(tam_metin)/2**20:.1f} MB")
    peak_e, boyut = tepe_mb(eski_yol)
    kaydet("S5", "ESKİ python-tepe (satirlar+govde+icerik)", f"{peak_e:.1f} MB")
    peak_a, boyut2 = tepe_mb(akis_yol)
    kaydet("S5", "YENİ akış python-tepe", f"{peak_a:.1f} MB")
    kaydet("S5", "HTML çıktısı", f"{boyut/2**20:.1f} MB (iki yol eşit: {boyut == boyut2})")
    kaydet("S5", "kazanç", f"{peak_e/max(peak_a, 1e-9):.1f}×")


# ── S6: render hattı + BaytLRU ───────────────────────────────────────
def s6():
    print("S6 Görüntüleyici render hattı (A4, zoom 1.5):")
    from merged_auxiliary_modules import BaytLRU
    import base64 as b64mod
    with tempfile.TemporaryDirectory() as d:
        pdf = Path(d) / "s6.pdf"
        sentetik_pdf(pdf, 3, kelime=60)
        doc = fitz.open(str(pdf))
        sayfa = doc[0]
        mat = fitz.Matrix(1.5, 1.5)
        peak, boyutlar = tepe_mb(lambda: (
            (p := sayfa.get_pixmap(matrix=mat, alpha=False)),
            (png := p.tobytes("png")), len(b64mod.b64encode(png))))
        pik, png_b, b64_b = boyutlar
        pik_b = len(pik.samples)
        kaydet("S6", "pixmap RGB", f"{pik_b/2**20:.1f} MB")
        kaydet("S6", "PNG bayt", f"{len(png_b)/2**20:.2f} MB")
        kaydet("S6", "b64 dizge", f"{b64_b/2**20:.2f} MB (cache'e giren)")
        kaydet("S6", "python-tepe (tek render)", f"{peak:.1f} MB")
        doc.close()
        lru = BaytLRU(64 * 2**20)
        giris = b64mod.b64encode(png_b).decode("ascii") if isinstance(png_b, bytes) else "x"
        dolu = 0
        n = 0
        while dolu < 64 * 2**20 and n < 5000:
            lru.put((n,), giris)
            dolu += b64_b
            n += 1
        kaydet("S6", "64 MB bütçe → bu tip sayfada", f"~{n} b64-girişi (dolu={dolu/2**20:.0f} MB)")


# ── S7: oturum-kaydı ─────────────────────────────────────────────────
def s7():
    print("S7 Oturum-kaydı kopyası + JSON (5 belge × 500 ileti × ~1.5k kr):")
    ileti = {"role": "assistant", "content": "Yanıt metni " * 100,
             "sources": [1, 2, 3], "confidence": "yüksek",
             "model": "test", "ts": "12:00", "response_num": 1}
    gecmisler = {f"/belge/{i}.pdf": [dict(ileti) for _ in range(500)]
                 for i in range(5)}
    toplam = sum(len(v) for v in gecmisler.values())
    kaydet("S7", "ileti sayısı", f"{toplam}")

    def kopyala_json():
        kopya = {k: list(v) for k, v in gecmisler.items() if v}
        return len(json.dumps(kopya, ensure_ascii=False))

    peak, json_b = tepe_mb(kopyala_json)
    kaydet("S7", "python-tepe (kopya+dumps)", f"{peak:.1f} MB")
    kaydet("S7", "JSON bayt", f"{json_b/2**20:.1f} MB")


# ── S8: _pages erişim maliyeti ───────────────────────────────────────
def s8():
    print("S8 _pages erişimi (300 sayfa BM25):")
    import pdf_chat_app_v44 as app
    metin = bm25_metni(300)
    lemma = app.TurkishLemmatizer()
    assert lemma._ensure_loaded()
    idx = app.BM25PageIndex(lemma)
    idx.build(metin)
    kaydet("S8", "chunk sayısı", f"{len(idx._chunks)}")
    basla = time.perf_counter()
    peak1, ilk = tepe_mb(lambda: idx._pages)
    sure1 = time.perf_counter() - basla
    kaydet("S8", "İLK erişim (kurulum)", f"{peak1:.1f} MB tepe, {sure1*1000:.0f} ms")
    basla = time.perf_counter()
    peak2, _ = tepe_mb(lambda: idx._pages)
    sure2 = time.perf_counter() - basla
    kaydet("S8", "İKİNCİ erişim (önbellek)", f"{peak2:.2f} MB tepe, {sure2*1000:.0f} ms")
    kaydet("S8", "sayfa-dizisi boyutu", f"{sum(len(p) for p in ilk)/2**20:.1f} MB")


# ── S9: sözlük-modeli yerleşik bellek (Zeyrek/vnlp) ──────────────────
def s9():
    print("S9 Sözlük-modeli RAM (TurkishLemmatizer yüklü):")
    import pdf_chat_app_v44 as app
    once = rss_mb()
    lemma = app.TurkishLemmatizer()
    assert lemma._ensure_loaded()
    lemma.get_stem("kitapların")
    sonra = rss_mb()
    kaydet("S9", "model-yüklü RSS artışı", f"{sonra-once:.0f} MB (toplam {sonra:.0f} MB)")
    birim = time.perf_counter()
    for w in ("kitapların", "denizlerin", "ormanlık", "dağları", "yazılar"):
        lemma.get_stem(w)
    kaydet("S9", "5 get_stem", f"{(time.perf_counter()-birim)*1000:.0f} ms")


# ── S10: BM25/semantik parça-dizgisi paylaşımı ───────────────────────
def s10():
    print("S10 Parça-dizgisi paylaşımı (60 sayfa, gerçek BM25 build):")
    import pdf_chat_app_v44 as app
    # Sayfa gövdelerini benzersiz yap (gerçek belge davranışı); paylaşım
    # sayacı kaynak-içi tekrarlarla karışmasın.
    cumle = ("Kitaplar ve kitapların dünyası hakkında yazılar.\n\n"
             "Deniz ve orman hakkında farklı bilgiler. ")
    metin = "\f".join(
        f"--- Sayfa {i+1} ---\n{cumle * 8}Sayfa {i+1} için ayrı bir kapanış cümlesi."
        for i in range(60))
    lemma = app.TurkishLemmatizer()
    assert lemma._ensure_loaded()
    idx = app.BM25PageIndex(lemma)
    idx.build(metin)
    # İkinci motorun kopyasını simüle et: içerik-eş, NESNE-ayrı dizgiler
    kopya = [(s + " ")[:-1] for s in idx._chunks]
    assert all(a is not b for a, b in zip(idx._chunks, kopya))
    bayt = lambda liste: sum(len(s.encode("utf-8")) for s in liste if isinstance(s, str))
    kaydet("S10", "parça sayısı", f"{len(idx._chunks)}")
    kaydet("S10", "parça-baytı (motor-başı)", f"{bayt(idx._chunks)/2**20:.2f} MB")
    peak, paylasilan = tepe_mb(lambda: app._dizgi_paylas(idx._chunks, kopya))
    kaydet("S10", "paylaşılan nesne", f"{paylasilan}/{len(idx._chunks)}")
    ort_bayt = bayt(idx._chunks) / max(len(idx._chunks), 1)
    kaydet("S10", "kazanılan bellek", f"~{paylasilan*ort_bayt/2**20:.2f} MB (motor-başı çift kopyadan kurtulma)")
    kaydet("S10", "helper python-tepe", f"{peak:.2f} MB (geçici sözlük)")
    kaydet("S10", "içerik korundu", f"{kopya == list(idx._chunks)}")


def main():
    secilen = sys.argv[1:] or ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10"]
    kaydet("S0", "süreç RSS (başlangıç)", f"{rss_mb():.0f} MB")
    for ad in secilen:
        globals()[ad]()
    kaydet("S0", "süreç RSS (son)", f"{rss_mb():.0f} MB")
    print("\n== ÖZET ==")
    for ad, olcu, deger in SONUC:
        print(f"{ad}\t{olcu}\t{deger}")


if __name__ == "__main__":
    main()
