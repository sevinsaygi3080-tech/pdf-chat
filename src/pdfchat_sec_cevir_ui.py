"""Görüntüleyici seçimini yerel motorla çeviren popup."""
from __future__ import annotations


def sec_cevir_penceresi(self, secim_metni):
    """Görüntüleyici seçimini YEREL Argos motoruyla çeviren popup (2026-11-09).

    Serbest çeviridir: ekstraktif yanıta asla düşmez, yalnız seçili metin
    yerel motorla çevrilir (tr/en/it). Paket eksikse TEK onay sorulur;
    indirme data/system/translate altına kalıcı iner (taşınabilir data).
    """
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    _CEVIRI_DIL_ADLARI = _uygulama._CEVIRI_DIL_ADLARI
    _CEVIRI_PAKETLER = _uygulama._CEVIRI_PAKETLER
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _ceviri_dil_kodu = _uygulama._ceviri_dil_kodu
    _ceviri_gerekli_ciftler = _uygulama._ceviri_gerekli_ciftler
    _ceviri_metin_dili = _uygulama._ceviri_metin_dili
    _ceviri_paket_durumu = _uygulama._ceviri_paket_durumu
    messagebox = _uygulama.messagebox
    metin_ilk = " ".join((secim_metni or "").split())
    if len(metin_ilk) > 4000:
        metin_ilk = metin_ilk[:4000]
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "baslik_sec_cevir"))
    win.geometry("680x480")
    win.minsize(560, 400)
    win.configure(fg_color=C["bg"])
    win.transient(self)
    win.after(150, lambda: self._safe_grab(win))

    ctk.CTkLabel(win, text=_ui_metin(_ui_dili(), "cevrilecek_metin"),
                 font=ctk.CTkFont(size=12), text_color=C["dim"]
                 ).pack(anchor="w", padx=14, pady=(12, 2))
    metin_kutu = ctk.CTkTextbox(win, height=110)
    metin_kutu.pack(fill="both", padx=14, pady=(0, 8))
    metin_kutu.insert("1.0", metin_ilk)

    satir = ctk.CTkFrame(win, fg_color="transparent")
    satir.pack(fill="x", padx=14, pady=(0, 4))
    ctk.CTkLabel(satir, text=_ui_metin(_ui_dili(), "hedef_dil"), text_color=C["dim"]
                 ).pack(side="left", padx=(0, 6))
    _tahmin = _ceviri_metin_dili(metin_ilk) or ""
    _ilk_hedef = "İngilizce" if _tahmin != "en" else "Türkçe"
    hedef_menu = ctk.CTkOptionMenu(
        satir, width=130, height=28,
        values=[_CEVIRI_DIL_ADLARI[k] for k in ("tr", "en", "it")])
    hedef_menu.set(_ilk_hedef)
    hedef_menu.pack(side="left")
    cift_etiket = ctk.CTkLabel(satir, text="", font=ctk.CTkFont(size=11),
                               text_color=C["dim"])
    cift_etiket.pack(side="left", padx=(12, 0))

    dugme_satiri = ctk.CTkFrame(win, fg_color="transparent")
    dugme_satiri.pack(fill="x", padx=14, pady=(2, 4))
    cevir_btn = ctk.CTkButton(dugme_satiri, text=_ui_metin(_ui_dili(), "cevir_buton"), width=110,
                              height=30, command=lambda: _cevir_tik())
    cevir_btn.pack(side="left")
    kopyala_btn = ctk.CTkButton(
        dugme_satiri, text=_ui_metin(_ui_dili(), "kopyala_dugme_sec"), width=100, height=30,
        state="disabled", command=lambda: self._copy_to_clipboard(
            sonuc_kutu.get("1.0", "end-1c").strip()))
    kopyala_btn.pack(side="left", padx=(8, 0))
    durum_lbl = ctk.CTkLabel(dugme_satiri, text="", justify="left",
                             wraplength=380, text_color=C["dim"])
    durum_lbl.pack(side="left", padx=(12, 0))

    ctk.CTkLabel(win, text=_ui_metin(_ui_dili(), "ceviri_etiket"), font=ctk.CTkFont(size=12),
                 text_color=C["dim"]).pack(anchor="w", padx=14, pady=(2, 2))
    sonuc_kutu = ctk.CTkTextbox(win)
    sonuc_kutu.pack(fill="both", expand=True, padx=14, pady=(0, 14))
    sonuc_kutu.configure(state="disabled")

    def _cevir_tik() -> None:
        metin = metin_kutu.get("1.0", "end-1c").strip()
        if not metin:
            durum_lbl.configure(text=_ui_metin(_ui_dili(), "once_metin_secin"))
            return
        if getattr(self, "_sec_cevir_calisiyor", False):
            durum_lbl.configure(text=_ui_metin(_ui_dili(), "ceviri_suruyor"))
            return
        hedef_ad = hedef_menu.get()
        hedef = _ceviri_dil_kodu(hedef_ad)
        kaynak = _ceviri_metin_dili(metin) or \
            ("en" if hedef != "en" else "tr")
        if hedef is None or kaynak == hedef:
            durum_lbl.configure(
                text=_ui_metin(_ui_dili(), "sec_cevir_zaten_dil").format(
                    dil=_CEVIRI_DIL_ADLARI.get(hedef, hedef_ad)))
            return
        eksik = [c for c in _ceviri_gerekli_ciftler(kaynak, hedef)
                 if _ceviri_paket_durumu(c) != "yüklü"]
        indirilecek: list = []
        if eksik:
            _mb = sum(_CEVIRI_PAKETLER[c]["boyut"]
                      for c in eksik) / (1024 * 1024)
            _detay = ", ".join(
                f"{c} ({_CEVIRI_PAKETLER[c]['boyut'] // (1024 * 1024)} MB)"
                for c in eksik)
            if not messagebox.askyesno(
                    _ui_metin(_ui_dili(), "sec_cevir_paket_onay_baslik"),
                    _ui_metin(_ui_dili(), "sec_cevir_paket_onay_govde").format(
                        detay=_detay, mb=f"{_mb:.0f}")):
                durum_lbl.configure(
                    text=_ui_metin(_ui_dili(), "paket_onaylanmadi"))
                return
            indirilecek = eksik
        cevir_btn.configure(state="disabled")
        durum_lbl.configure(text=_ui_metin(_ui_dili(), "hazirlaniyor"))
        self._start_sec_cevir_worker(
            win, metin, kaynak, hedef,
            indirilecek=indirilecek, sonuc_kutu=sonuc_kutu,
            kopyala_btn=kopyala_btn, cift_etiket=cift_etiket,
            cevir_btn=cevir_btn, durum_lbl=durum_lbl)

    # Test çapaları
    win._sec_metin_t = metin_kutu
    win._sec_hedef_menu = hedef_menu
    win._sec_cevir_btn = cevir_btn
    win._sec_sonuc_t = sonuc_kutu
    win._sec_kopyala_btn = kopyala_btn
    win._sec_durum = durum_lbl
    win._sec_cift = cift_etiket
