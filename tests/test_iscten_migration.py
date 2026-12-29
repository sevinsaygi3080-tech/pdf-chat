"""aday-39 pinleri: worker-yolu self.after çağrılarının iscten_after köprüsüne
geçişi (dış-rapor #1 — sistematik düzeltme, AST-doğrulamalı).

Kural: işçi-parçacığında çalışan fonksiyonlar UI'a yalnız iscten_after ile
dokunur (aday-21 köprüsü: ana-thread'de doğrudan after, işçide kuyruk+pompa).
Ana-thread UI fonksiyonları ve karışık-yollu finish iç-def'leri bilinçli
dokunulmadı.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pdf_chat_app_v44 as app

REPO_KOK = Path(__file__).resolve().parents[1]

# aday-39'da köprüye geçirilen fonksiyonlar (beklenen minimum iscten_after)
MIGRE = {
    "_convert_file_to_pdf_background": 6,
    "_check_document_size_or_warn": 3,
    "_check_pdf_size_or_warn": 2,
    "_check_pdf_pages_or_warn": 3,
    "_warn_if_scanned_pdf": 1,
    "_try_ocr_fallback": 1,
    "_on_retry": 1,
    "_autosave_async": 1,
    "_load_all_pdfs_restore": 1,
    "_start_translation_worker": 1,
    "_start_local_translation_worker": 2,
    "_start_serbest_ceviri_worker": 2,
    "_viewer_ceviri_isi": 1,
    "_viewer_ceviri_penceresi": 1,
}


def _app_fonksiyonlari():
    src = (REPO_KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for dugum in ast.walk(tree):
        if isinstance(dugum, ast.ClassDef) and dugum.name == "App":
            return {m.name: m for m in dugum.body if isinstance(m, ast.FunctionDef)}
    raise AssertionError("App sınıfı bulunamadı")


def test_migrasyonlu_fonksiyonlarda_dogrudan_self_after_kalmadi():
    fonks = _app_fonksiyonlari()
    for ad in MIGRE:
        assert ad in fonks, f"fonksiyon yok: {ad}"
        kaynak = ast.unparse(fonks[ad])
        # doğrudan self.after çağrısı kalmadı (iç def'ler dahil — hepsi köprüde)
        agac = ast.parse(kaynak)
        for dugum in ast.walk(agac):
            if isinstance(dugum, ast.Call) and isinstance(dugum.func, ast.Attribute) \
               and dugum.func.attr == "after":
                deger = dugum.func.value
                assert not (isinstance(deger, ast.Name) and deger.id == "self"), \
                    f"{ad}: doğrudan self.after kaldı"


def test_migrasyonlu_fonksiyonlarda_iscten_after_beklenen_adette():
    fonks = _app_fonksiyonlari()
    ui_modul = (REPO_KOK / "src" / "pdfchat_viewer_cevir_ui.py").read_text(
        encoding="utf-8")
    for ad, en_az in MIGRE.items():
        sayi = ast.unparse(fonks[ad]).count("iscten_after(self,")
        if sayi < en_az and ad in ("_viewer_ceviri_penceresi", "_viewer_ceviri_isi"):
            sayi = ui_modul.count("iscten_after(self,")
        assert sayi >= en_az, f"{ad}: iscten_after {sayi} < {en_az}"


def test_ana_thread_ui_fonksiyonlari_dokunulmadi():
    # ScrollableChatFrame ve UI-zamanlayıcıları doğal after kullanmaya devam eder
    src = (REPO_KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert "self.after(CONFIG.STATUS_TOAST_MS, _revert)" in src
    assert "self.after(CONFIG.STARTUP_DELAY_MS, self._startup_load)" in src


# ── aday-40: OCR/özet/yerel-eilem ailesi planlama + UINotifier ──

def test_pompa_ailesi_ilk_planlamalar_koprude_pompalar_dogal_after():
    src = (REPO_KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    # ilk-planlama 6 site köprüde:
    ozet = (REPO_KOK / "src" / "pdfchat_ozet_worker.py").read_text(encoding="utf-8")
    assert src.count("iscten_after(self, 75, finish)") + ozet.count("iscten_after(self, 75, finish)") == 3   # document_summary, ocr_index, ocr_index_question
    assert src.count("iscten_after(self, 50, finish)") == 3   # ocr_question, two_pdf_comparison, local_action
    # finish-içi yeniden-planlamalar bilinçli DOĞAL after (ana-thread pompa):
    assert src.count("self.after(75, finish)") + ozet.count("self.after(75, finish)") == 1   # ozet worker
    assert src.count("self.after(75,finish)") == 2            # 17790, 17877
    assert src.count("self.after(50, finish)") == 3           # 17942, 18100, 18214


def test_uinotifier_iscten_after_ile_gecer_ve_calisir():
    src = (REPO_KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert "iscten_after(cls._app, 0, UIExceptionHandler.safe_callback(" in src
    # eski doğrudan app.after sarmalayıcısı notify'dan kalktı:
    assert "UIExceptionHandler.safe_after(\n                cls._app," not in src


def test_uinotifier_ana_threadde_after_planlar_ve_geri_cagri_calisir():
    class SahteApp:
        def __init__(self):
            self.planlar = []
            self.durumlar = []
        def _set_status(self, kind, msg):
            self.durumlar.append((kind, msg))
        def after(self, ms, fn, *args):
            self.planlar.append((ms, fn, args))
            return f"timer{len(self.planlar)}"

    sahte = SahteApp()
    eski_app, eski_durum = app.UINotifier._app, app.UINotifier._status_method
    try:
        app.UINotifier.set_app(sahte)
        app.UINotifier.notify("deneme bildirimi", "error")
        # ana thread'de: iscten_after → doğrudan after(0, fn)
        assert len(sahte.planlar) == 1 and sahte.planlar[0][0] == 0
        sahte.planlar[0][1]()  # planlanan callback'i çalıştır
        assert sahte.durumlar and sahte.durumlar[-1][0] == "err"
    finally:
        app.UINotifier._app, app.UINotifier._status_method = eski_app, eski_durum
