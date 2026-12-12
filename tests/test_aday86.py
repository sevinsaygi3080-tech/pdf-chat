"""aday-86: sayfa-başı OCR netleştirme + Sürüm-2.2 filtre portu testleri.

Filtre-testleri Drive "Sürüm 2.2 - OCR Filtresi/tests_ocr_filter.py"nin
uyarlanmış portudur (aynı-senaryolar; bizim-modül-şekilleriyle). Entegrasyon
testi gerçek-tesseract ister (yoksa-atlanır; Docker'da-olmayabilir).
aday-86c: belge-doğrulama (IBAN/TCKN/tutar/tarih — yalnız-bayrak) +
fallback_filtrele (sys.modules-sahtesiyle; pytesseract opsiyonel-paket).
"""
import shutil
import sys
import types
from copy import deepcopy
from pathlib import Path

import pytest

import pdfchat_ocr_filtre as filt


def native(ident="obj:1", box=(100, 100, 180, 110), text="Example label"):
    return {"id": ident, "kind": "text", "bbox_pdf": list(box), "text": text}


def word(index, text, box, confidence=90):
    return {"id": f"ocr:{index}", "kind": "ocr_text", "origin": "tesseract_ocr",
            "text": text, "bbox_pdf": list(box), "bbox_px": [1, 2, 3, 4],
            "confidence": confidence}


def page(elements=None):
    return {"page_bbox_pdf": [0, 0, 500, 500], "elements": list(elements or []),
            "counts": {}, "warnings": []}


def test_pdf_text_area_hides_graphics_without_hiding_letters():
    pg = page([native()])
    candidates = [
        word(1, "Example", (105, 102, 135, 109), 90),
        word(2, "L", (137, 102, 140, 109), 85),  # tek harf her zaman çöp sayılmaz
        word(3, "XX", (250, 250, 270, 270), 98),  # yüksek güvenli grafik yanılgısı
        word(4, "|", (160, 103, 161, 109), 97),  # yalnız sembol
        word(5, "Z", (142, 102, 146, 109), 20),  # gerçek yazı da düşük güvenli olabilir
    ]
    before = deepcopy((pg, candidates))
    shown, hidden, report = filt.filter_candidates(pg, candidates)
    assert [item["text"] for item in shown] == ["Example", "L"]
    assert report["effective_scope"] == "pdf_text"
    assert report["candidate_count"] == 5
    assert report["hidden_count"] == 3
    reasons = {item["text"]: item["ocr_filter_reasons"] for item in hidden}
    assert "outside_pdf_text" in reasons["XX"]
    assert "symbol_only" in reasons["|"]
    assert "low_confidence" in reasons["Z"]
    assert (pg, candidates) == before, "Filtre girdi verilerini değiştirmemeli"


def test_near_text_offset_retains_label_but_tall_diagram_line_is_rejected():
    pg = page([native("sample", (100, 100, 140, 105), "Example"),
               native("caption", (50, 50, 90, 56), "Caption")])
    candidates = [word(1, "Example", (101, 95.5, 120, 100.5), 96),
                  word(2, "I", (48, 47, 50.5, 63), 96)]
    shown, hidden, _ = filt.filter_candidates(pg, candidates, filt.SCOPE_NATIVE, 50, False)
    assert [item["text"] for item in shown] == ["Example"]
    assert hidden[0]["text"] == "I"
    assert "outside_pdf_text" in hidden[0]["ocr_filter_reasons"]


def test_scanned_page_auto_falls_back_and_strict_native_is_explicit():
    pg = page([{"id": "image:0", "kind": "image", "bbox_pdf": [0, 0, 400, 400]}])
    candidates = [word(1, "ABC", (10, 10, 35, 20), 91), word(2, "A", (50, 40, 60, 50), 89)]
    shown, hidden, report = filt.filter_candidates(pg, candidates)
    assert report["effective_scope"] == "whole_page"
    assert len(shown) == 2  # Grafik sanılan A'yı taramada garantiyle ayıramaz.
    assert any("tüm sayfa" in w for w in report["warnings"])
    shown, hidden, report = filt.filter_candidates(pg, candidates, filt.SCOPE_NATIVE)
    assert len(shown) == 0
    assert len(hidden) == 2
    assert any("metin kutusu bulunmadı" in w for w in report["warnings"])
    shown, _, report = filt.filter_candidates(pg, candidates, filt.SCOPE_ALL)
    assert len(shown) == 2
    assert report["effective_scope"] == "whole_page"


def test_mixed_page_auto_avoids_silently_hiding_all_image_text():
    pg = page([native(box=(10, 10, 50, 20), text="header")])
    candidates = [word(1, "header", (12, 12, 38, 18))]
    candidates.extend(word(n, "image", (60 + n * 5, 50, 64 + n * 5, 58)) for n in range(2, 22))
    shown, _, report = filt.filter_candidates(pg, candidates)
    assert report["effective_scope"] == "whole_page"
    assert len(shown) == len(candidates)
    shown, _, report = filt.filter_candidates(pg, candidates, filt.SCOPE_NATIVE)
    assert len(shown) == 1
    assert report["effective_scope"] == "pdf_text"


def test_auto_scope_threshold_and_caution():
    pg = page([native(box=(10, 10, 50, 20), text="Header")])
    candidates = [word(1, "Header", (12, 12, 28, 18)),
                  word(2, "Title", (30, 12, 45, 18))]
    candidates.extend(word(n, "Text", (100 + n * 10, 80, 108 + n * 10, 88)) for n in range(3, 7))
    shown, hidden, report = filt.filter_candidates(pg, candidates)
    assert report["effective_scope"] == "whole_page"
    assert len(shown) == 6
    assert any("tüm sayfa" in w for w in report["warnings"])
    shown, hidden, report = filt.filter_candidates(pg, candidates[:4])
    assert report["effective_scope"] == "pdf_text"
    assert len(hidden) == 2
    assert any("gerçek yazılar" in w for w in report["warnings"])
    assert report["auto_match_ratio"] == .5


def test_symbols_threshold_and_manual_overrides():
    pg = page([native()])
    candidates = [word(1, "+", (105, 102, 110, 109), 94),
                  word(2, "L", (115, 102, 120, 109), 72),
                  word(3, "low", (125, 102, 145, 109), 20)]
    shown, hidden, _ = filt.filter_candidates(pg, candidates, filt.SCOPE_NATIVE)
    assert [item["text"] for item in shown] == ["L"]
    shown, hidden, _ = filt.filter_candidates(pg, candidates, filt.SCOPE_NATIVE, 0, False)
    assert [item["text"] for item in shown] == ["+", "L", "low"]
    candidates[0]["ocr_manual"] = "show"
    candidates[1]["ocr_manual"] = "hide"
    shown, hidden, _ = filt.filter_candidates(pg, candidates, filt.SCOPE_NATIVE)
    assert [item["text"] for item in shown] == ["+"]
    assert "symbol_only" in shown[0]["ocr_filter_reasons"]  # elle gösterildiği belirtilir
    assert "manual_hide" in next(item for item in hidden if item["text"] == "L")["ocr_filter_reasons"]


def test_huge_native_box_invalid_bbox_and_invalid_threshold():
    pg = page([native(box=(0, 0, 500, 500))])
    invalid = word(1, "bad", (1, 1, 1, 9), 90)
    shown, hidden, report = filt.filter_candidates(pg, [invalid])
    assert report["native_text_boxes"] == 0
    assert any("büyük" in item for item in report["warnings"])
    assert shown == []
    assert "invalid_bbox" in hidden[0]["ocr_filter_reasons"]
    for value in (-1, 101, "abc", float("nan")):
        with pytest.raises(ValueError):
            filt.filter_candidates(pg, [invalid], min_confidence=value)


def test_metin_uret_satir_gruplama():
    gorunen = [
        {"text": "Toplam", "block": 2, "par": 1, "line": 1},
        {"text": "1.250,00", "block": 2, "par": 1, "line": 1},
        {"text": "FATURA", "block": 1, "par": 1, "line": 1},
        {"text": "2026", "block": 2, "par": 1, "line": 2},
    ]
    metin = filt.metin_uret(gorunen)
    satirlar = metin.split("\n")
    assert satirlar[0] == "FATURA"
    assert satirlar[1] == "Toplam 1.250,00"
    assert satirlar[2] == "2026"


def test_tsv_oku_punto_donusumu():
    # tesseract-TSV-başlığı + 2-seviye-5-satır (10px @ scale=2 → 5 punto)
    tsv = (b"level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\t"
           b"width\theight\tconf\ttext\n"
           b"5\t1\t1\t1\t1\t1\t100\t40\t60\t20\t92.5\tFATURA\n"
           b"5\t1\t1\t1\t1\t2\t170\t40\t40\t20\t88.0\t2026\n")
    kelimeler = filt.tsv_oku(tsv, 2.0)
    assert len(kelimeler) == 2
    assert kelimeler[0]["text"] == "FATURA"
    assert kelimeler[0]["bbox_pdf"] == [50.0, 20.0, 80.0, 30.0]
    assert kelimeler[1]["confidence"] == 88.0


TESSERACT_VAR = shutil.which("tesseract") is not None


@pytest.mark.skipif(not TESSERACT_VAR, reason="tesseract yok")
def test_netlestir_entegrasyon_fitz_pdf(tmp_path):
    """86a+86b-entegrasyon: fitz ile üretilmiş PDF'te tek-sayfa netleştirme.
    (aday-106: taşınabilir tmp_path — sabit '/home/user/pytest-tmp' Docker
    konteynerinde yoktu → FzErrorSystem; kullanıcı --test bulgusu.)"""
    import fitz
    import os
    belge = fitz.open()
    sayfa = belge.new_page(width=420, height=200)
    sayfa.insert_text((40, 60), "FATURA 2026", fontsize=18)
    sayfa.insert_text((40, 110), "Toplam: 1.250,00 TL", fontsize=12)
    yol = str(tmp_path / "netlestir-dnm.pdf")
    belge.save(yol)
    belge.close()
    try:
        sonuc, hata = filt.sayfa_ocr_netlestir(yol, ["---"], 1)
        assert hata == "", hata
        assert sonuc is not None and sonuc.ocr.strip()
        assert "2026" in sonuc.ocr
        assert sonuc.rapor["native_text_boxes"] >= 1  # yerel-çapa-bulundu
        assert sonuc.gorunen_n >= 1 and sonuc.aday_n >= sonuc.gorunen_n
        # compare_page-sözleşmesi: .ocr-alanı-build_index-uyumlu
        assert sonuc.ocr == sonuc.metin
        # aday-86c: doğrulama-alanları bağlı (yalnız-bayrak)
        assert hasattr(sonuc, "supheli") and sonuc.dogrulama["şüpheli"] == sonuc.supheli
    finally:
        if os.path.exists(yol):
            os.unlink(yol)


# ════════════════ aday-86c: belge-doğrulama katmanı ════════════════


def test_iban_tckn_vektorleri():
    assert filt.iban_gecerli("TR33 0006 1005 1978 6457 8413 26") == (True, "")
    assert filt.iban_gecerli("DE89370400440532013000") == (True, "")
    ok, neden = filt.iban_gecerli("TR33 0006 1005 1978 6457 8413 27")
    assert not ok and "mod-97" in neden
    ok, neden = filt.iban_gecerli("TR99 0006 1005 1978 6457 8413 26")
    assert not ok and "mod-97" in neden
    ok, neden = filt.iban_gecerli("TR33 0006 1005 1978 6457 841")  # 22 hane
    assert not ok and "26 karakter" in neden
    assert filt.tckn_gecerli("10000000146") == (True, "")
    ok, neden = filt.tckn_gecerli("10000000147")
    assert not ok and "11. hane" in neden
    ok, neden = filt.tckn_gecerli("02345678901")
    assert not ok and "0 ile başlamamalı" in neden


def test_tutar_bicimleri():
    for deger in ("1.250,00", "1250,00", "1.250.000,00", "1250", "1,250.00"):
        assert filt._tutar_durumu(deger) == ("ok", ""), deger
    for deger in ("1.250.00", "1,250,00", "1250,005", "1.250,000"):
        durum, neden = filt._tutar_durumu(deger)
        assert durum == "şüpheli", deger
        assert neden


def test_tarih_mantigi():
    for deger in ("31.12.2025", "29.02.2024", "1/2/2026"):
        assert filt._tarih_durumu(deger) == ("ok", ""), deger
    for deger, parca in (("31.04.2025", "gün"), ("29.02.2025", "gün"),
                         ("13.13.2025", "ay"), ("01.01.1899", "yıl")):
        durum, neden = filt._tarih_durumu(deger)
        assert durum == "şüpheli" and parca in neden, deger


def test_belge_dogrula_rapor():
    metin = ("FATURA 2026\n"
             "IBAN: TR33 0006 1005 1978 6457 8413 26\n"
             "T.C. Kimlik No: 10000000147\n"
             "Tutar: 1.250.00 TL\n"
             "Tarih: 31.04.2025")
    rapor = filt.belge_dogrula(metin)
    supheli = {k["tür"] for k in rapor["kayitlar"] if k["durum"] == "şüpheli"}
    assert supheli == {"TCKN", "TUTAR", "TARİH"}
    assert rapor["şüpheli"] == 3
    iban = next(k for k in rapor["kayitlar"] if k["tür"] == "IBAN")
    assert iban["durum"] == "ok"
    tckn = next(k for k in rapor["kayitlar"] if k["tür"] == "TCKN")
    assert "11. hane" in tckn["neden"]


def test_tckn_baglamsiz_gurultu():
    rapor = filt.belge_dogrula("Sipariş numarası 10000000147 geçersiz uzunlukta da olsa kayda girmez")
    assert rapor["kayitlar"] == [] and rapor["şüpheli"] == 0


def test_sari_bayrak_toplam_ve_rapor(tmp_path, monkeypatch):
    """aday-86c sarı bayrak: build_index şüpheli toplamını taşır;
    format_build sarı bayrak satırını gösterir (sıfırda 'yok' der)."""
    import pdfchat_ocr_index as ix
    import pdfchat_ocr_compare as ocr_cmp
    from test_ocr_compare import create_pdf
    from test_ocr_index import setup_fake
    path = create_pdf(tmp_path, 2)
    setup_fake(monkeypatch)

    def fake(p, ps, n):
        from pdfchat_ocr_filtre import NetlestirSonuc
        return NetlestirSonuc(number=n, original=ps[n-1], metin=f"metin sayfa {n}",
                              rapor={"effective_scope": "whole_page"}, gorunen_n=3, aday_n=4,
                              supheli=2 if n == 1 else 0), ""
    monkeypatch.setattr(ix, "compare_page", fake)
    r, e = ix.build_index(path, ["a", "b"], str(tmp_path))
    assert not e and r.supheli == 2
    out, _ = ix.format_build(r, e)
    assert "Sarı bayrak: bu koşumda 2 şüpheli alan bulundu" in out
    # sıfır dalı
    r2, e2 = ix.build_index(path, ["a", "b"], str(tmp_path))
    assert not e2 and r2.supheli == 0
    assert "Sarı bayrak: şüpheli alan yok" in ix.format_build(r2, e2)[0]


def test_sari_bayrak_yalniz_kaydedilen_sayfada_sayilir(tmp_path, monkeypatch):
    """Failed / empty pages do not add to the run yellow-flag total.
    Only a page saved with status 'ok' counts. (cancel-before-save: the
    count sits after commit_page, so an uncommitted page adds nothing.)"""
    import pdfchat_ocr_index as ix
    from pdfchat_ocr_filtre import NetlestirSonuc
    from test_ocr_compare import create_pdf
    from test_ocr_index import setup_fake
    path = create_pdf(tmp_path, 3)
    setup_fake(monkeypatch)

    def sonuc(n, metin, supheli):
        return NetlestirSonuc(number=n, original="a", metin=metin,
                              rapor={"effective_scope": "whole_page"}, gorunen_n=1, aday_n=1,
                              supheli=supheli)

    def fake(p, ps, n):
        if n == 1:
            return sonuc(1, "metin sayfa 1", 2), ""
        if n == 2:
            return sonuc(2, "", 4), ""
        return sonuc(3, "metin", 3), "genel OCR hatası; işlem durur"
    monkeypatch.setattr(ix, "compare_page", fake)
    r, e = ix.build_index(path, ["a"] * 3, str(tmp_path))
    assert not e and r.supheli == 2 and r.count == 1 and r.empty == 1 and r.failed == 1


def _pytesseract_sahte(monkeypatch, tsv):
    sahte = types.SimpleNamespace(
        image_to_data=lambda *a, **k: tsv,
        Output=types.SimpleNamespace(STRING="str"),
    )
    monkeypatch.setitem(sys.modules, "pytesseract", sahte)


def _tesseract_tsv(kelimekutular):
    baslik = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
    satirlar = [baslik]
    for i, (metin, kutu) in enumerate(kelimekutular, 1):
        sol, ust, sag, alt = kutu
        satirlar.append(f"5\t1\t1\t1\t{i}\t{i}\t{sol:.0f}\t{ust:.0f}\t"
                        f"{sag - sol:.0f}\t{alt - ust:.0f}\t90\t{metin}")
    return "\n".join(satirlar)


def _ornek_pdf_yolu(tmp_dir):
    import fitz
    belge = fitz.open()
    sayfa = belge.new_page(width=420, height=200)
    sayfa.insert_text((40, 60), "FATURA 2026", fontsize=18)
    sayfa.insert_text((40, 110), "Toplam: 1.250,00 TL", fontsize=12)
    yol = str(Path(tmp_dir) / "ornek86c.pdf")
    belge.save(yol)
    belge.close()
    return yol


def test_fallback_filtrele_mutlu_yol(monkeypatch, tmp_path):
    yol = _ornek_pdf_yolu(tmp_path)
    try:
        import fitz
        with fitz.open(yol) as belge:
            kelimeler = [(w[4], (w[0], w[1], w[2], w[3])) for w in belge[0].get_text("words")]
        tsv = _tesseract_tsv(kelimeler)
        _pytesseract_sahte(monkeypatch, tsv)
        ham = "FATURA 2026 garbage-sembol-örn"
        sonuc = filt.fallback_filtrele(yol, 0, None, 72, ham)
        assert "FATURA" in sonuc and "2026" in sonuc
        assert "garbage" not in sonuc  # TSV'de olmayan ham-kelime filtrede-yok
    finally:
        Path(yol).unlink(missing_ok=True)


def test_fallback_filtrele_asiri_gizleme_guvenligi(monkeypatch, tmp_path):
    yol = _ornek_pdf_yolu(tmp_path)
    try:
        tsv = _tesseract_tsv([("X", (300, 150, 310, 160))])  # tek-çöp-aday
        _pytesseract_sahte(monkeypatch, tsv)
        ham = "FATURA 2026 Toplam 1.250,00 TL ile ilgili uzun bir cümle burada"
        sonuc = filt.fallback_filtrele(yol, 0, None, 72, ham)
        assert sonuc == ham  # %-60-oran-guard: ham asla-daha-kötü-değil
        assert filt.fallback_filtrele(yol, 0, None, 72, "") == ""  # boş-ham → boş
    finally:
        Path(yol).unlink(missing_ok=True)
