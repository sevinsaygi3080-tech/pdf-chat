"""Görüntüleyici sayfa çevirisi penceresi."""
from __future__ import annotations

import queue

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()


def viewer_ceviri_penceresi(self, pdf_path, toplam_sayfa, page_entry):
    """Görüntüleyicide sayfa çevirisi: hedef dil seç, yerel motorla çevir.

    Çeviri tamamen yereldir (Argos paketleri, ağ erişimi yok); eksik
    paket tek onayla indirilir. Sonuç seçilebilir pencerede açılır.
    """
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    _CEVIRI_DIL_ADLARI = _uygulama._CEVIRI_DIL_ADLARI
    _CEVIRI_PAKETLER = _uygulama._CEVIRI_PAKETLER
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _ceviri_gerekli_ciftler = _uygulama._ceviri_gerekli_ciftler
    _ceviri_metin_dili = _uygulama._ceviri_metin_dili
    _ceviri_paket_durumu = _uygulama._ceviri_paket_durumu
    iscten_after = _uygulama.iscten_after
    log = _uygulama.log
    messagebox = _uygulama.messagebox
    tk = _uygulama.tk
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "baslik_sayfa_cevir"))
    win.geometry("440x240")
    win.configure(fg_color=C["bg"])
    win.after(150, lambda: self._safe_grab(win))

    ctk.CTkLabel(
        win, text=_ui_metin(_ui_dili(), "hedef_dil"), font=ctk.CTkFont(size=12, weight="bold"),
        text_color=C["text"],
    ).pack(anchor="w", padx=16, pady=(14, 2))

    dil_degisken = ctk.StringVar(value="en")
    dil_sati = ctk.CTkFrame(win, fg_color="transparent")
    dil_sati.pack(anchor="w", padx=16)
    for ad, kod in _CEVIRI_DIL_ADLARI.items():
        ctk.CTkRadioButton(
            dil_sati, text=ad, variable=dil_degisken, value=kod,
            font=ctk.CTkFont(size=12), text_color=C["text"],
        ).pack(side="left", padx=(0, 14), pady=6)

    sayfa_sati = ctk.CTkFrame(win, fg_color="transparent")
    sayfa_sati.pack(anchor="w", padx=16, pady=(4, 0))
    ctk.CTkLabel(sayfa_sati, text=_ui_metin(_ui_dili(), "sayfa_etiketi"), font=ctk.CTkFont(size=12),
                 text_color=C["text"]).pack(side="left")
    ham = page_entry.get().strip() if page_entry is not None else ""
    ilk = ham if ham.isdigit() else str(self._viewer_aktif_sayfa(toplam_sayfa))
    sayfa_girdi = ctk.CTkEntry(sayfa_sati, width=70, height=28)
    sayfa_girdi.insert(0, ilk)
    sayfa_girdi.pack(side="left", padx=8)
    if toplam_sayfa:
        ctk.CTkLabel(sayfa_sati, text=f"/ {toplam_sayfa}",
                     font=ctk.CTkFont(size=11), text_color=C["dim"]
                     ).pack(side="left")

    durum_etiket = ctk.CTkLabel(win, text="", font=ctk.CTkFont(size=11),
                                text_color=C["dim"], justify="left",
                                wraplength=400)
    durum_etiket.pack(anchor="w", padx=16, pady=8)

    def _ilerle(yazi: str, hata: bool = False) -> None:
        try:
            durum_etiket.configure(
                text=yazi, text_color=(C["err"] if hata else C["dim"]))
        except tk.TclError:
            pass  # pencere kapatıldı

    def _ilerle_async(yazi: str, hata: bool = False) -> None:
        def _uygula():
            _ilerle(yazi, hata)
        try:
            iscten_after(self, 0, _uygula)
        except (RuntimeError, tk.TclError):
            pass  # işçi→UI köprüsü; pencere kapanınca after reddi normalliği

    def _calistir() -> None:
        ham = sayfa_girdi.get().strip()
        if not ham.isdigit():
            _ilerle(_ui_metin(_ui_dili(), "ceviri_sayfa_no_girin"), True)
            return
        sayfa_no = int(ham)
        if sayfa_no < 1 or (toplam_sayfa and sayfa_no > toplam_sayfa):
            _ilerle(_ui_metin(_ui_dili(), "ceviri_sayfa_aralik").format(
                toplam=toplam_sayfa), True)
            return
        hedef_kod = dil_degisken.get()
        _ilerle(_ui_metin(_ui_dili(), "ceviri_sayfa_okunuyor"))
        try:
            import fitz
            with fitz.open(pdf_path) as doc:
                if sayfa_no > doc.page_count:
                    _ilerle(_ui_metin(_ui_dili(), "ceviri_pdf_sayfa_sayisi").format(
                        adet=doc.page_count), True)
                    return
                metin = doc[sayfa_no - 1].get_text("text").strip()
        except Exception as exc:
            log.warning("Görüntüleyici çevirisi: sayfa okunamadı: %s", exc, exc_info=True)  # aday-66: traceback-koru
            _ilerle(_ui_metin(_ui_dili(), "ceviri_sayfa_okunamadi").format(hata=exc), True)
            return
        if not metin:
            _ilerle(_ui_metin(_ui_dili(), "ceviri_metin_katmani_yok"), True)
            return
        kaynak_kod = _ceviri_metin_dili(metin)
        if kaynak_kod is None:
            kaynak_kod = "en" if hedef_kod == "tr" else "tr"
        if kaynak_kod == hedef_kod:
            _ilerle(_ui_metin(_ui_dili(), "ceviri_zaten_dil").format(dil=hedef_kod), True)
            return
        eksik = [c for c in _ceviri_gerekli_ciftler(kaynak_kod, hedef_kod)
                 if _ceviri_paket_durumu(c) != "yüklü"]
        if eksik:
            toplam_mb = sum(_CEVIRI_PAKETLER[c]["boyut"] for c in eksik) / (1024 * 1024)
            liste = ", ".join(
                f"{c} ({_CEVIRI_PAKETLER[c]['boyut'] // (1024 * 1024)} MB)"
                for c in eksik)
            onay = messagebox.askyesno(
                _ui_metin(_ui_dili(), "ceviri_paket_onay_baslik"),
                _ui_metin(_ui_dili(), "ceviri_paket_onay_govde").format(
                    kaynak=kaynak_kod, hedef=hedef_kod, liste=liste,
                    mb=f"{toplam_mb:.0f}"),
            )
            if not onay:
                _ilerle(_ui_metin(_ui_dili(), "paket_onaylanmadi"), True)
                return
        _ilerle(_ui_metin(_ui_dili(), "ceviri_hazirlaniyor"))
        self._viewer_ceviri_isi(
            pdf_path, sayfa_no, metin, kaynak_kod, hedef_kod, eksik,
            _ilerle_async)
        win.destroy()

    ctk.CTkButton(
        win, text=_ui_metin(_ui_dili(), "cevir"), command=_calistir, width=110, height=32,
        fg_color=C["accent"], hover_color=C["accent_deep"],
    ).pack(anchor="w", padx=16, pady=(2, 12))


def viewer_ceviri_isi(self, pdf_path, sayfa_no, metin, kaynak_kod, hedef_kod, indirilecek, durum_yaz):
    """Görüntüleyici çevirisini işçi evresinde çalıştırır.

    Ağ erişimi yalnız onaylı paket indirmesidir (paket_indir, tek istek);
    çevirinin kendisi tamamen yereldir. Sonuç seçilebilir pencerede
    açılır; hata durum etiketine yazılır.
    """
    import pdf_chat_app_v44 as _uygulama
    _CEVIRI_DIL_ADLARI = _uygulama._CEVIRI_DIL_ADLARI
    _CeviriMotoruHata = _uygulama._CeviriMotoruHata
    _CeviriPaketiHata = _uygulama._CeviriPaketiHata
    _get_spacy_nlp = _uygulama._get_spacy_nlp
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _YerelCeviri = _uygulama._YerelCeviri
    _ceviri_paket_indir = _uygulama._ceviri_paket_indir
    iscten_after = _uygulama.iscten_after
    log = _uygulama.log
    thread_tracker = _uygulama.thread_tracker
    tk = _uygulama.tk
    results: queue.SimpleQueue = queue.SimpleQueue()

    def _indirme_ilermesi(yslenen: int, toplam: int) -> None:
        durum_yaz(_ui_metin(_ui_dili(), "paket_indiriliyor_mb").format(
            yuklenen=f"{yslenen / (1024 * 1024):.0f}",
            toplam=f"{toplam / (1024 * 1024):.0f}"))

    def run() -> None:
        motor = _YerelCeviri()
        try:
            for cift in indirilecek:
                _sonuc = _ceviri_paket_indir(cift, progress=_indirme_ilermesi)
                log.info("Görüntüleyici çevirisi: paket %s → %s", cift, _sonuc)
            ceviri, yol = motor.cevir(
                metin, hedef_kod, kaynak=kaynak_kod,
                spacy_nlp=_get_spacy_nlp())
            baslik = _ui_metin(_ui_dili(), "ceviri_baslik_sayfa").format(
                sayfa=sayfa_no, dil=_CEVIRI_DIL_ADLARI.get(hedef_kod, hedef_kod), yol=yol)
            results.put(("done", (baslik, ceviri)))
        except (_CeviriPaketiHata, _CeviriMotoruHata) as exc:
            results.put(("error", str(exc)))
        except Exception as exc:
            log.warning("Görüntüleyici çevirisi hatası: %s", exc, exc_info=True)
            results.put(("error", f"{type(exc).__name__}: {exc}"))
        finally:
            motor.kapat()

    def finish() -> None:
        try:
            kind, payload = results.get_nowait()
        except queue.Empty:
            kind, payload = "error", _ui_metin(_ui_dili(), "ceviri_sonucu_okunamadi")
        if kind == "error":
            durum_yaz(_ui_metin(_ui_dili(), "ceviri_basarisiz_detay").format(hata=payload), True)
            self._set_status("err", _ui_metin(_ui_dili(), "gor_ceviri_basarisiz"))
        else:
            baslik, icerik = payload
            self._open_message_text_dialog(baslik, icerik, icerik)
            durum_yaz(_ui_metin(_ui_dili(), "ceviri_tamamlandi"))
            self._set_status("ok", _ui_metin(_ui_dili(), "sayfa_cevrildi_kisa").format(sayfa=sayfa_no))

    def run_wrap() -> None:
        run()
        try:
            iscten_after(self, 0, finish)
        except (RuntimeError, tk.TclError):
            pass  # işçi→UI köprüsü; pencere kapanınca after reddi normalliği

    thread_tracker.start(target=run_wrap, name="viewer_translation")
