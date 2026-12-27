"""Kütüphane paneli: oturum belgeleri ve kalıcı PDF kopyaları."""
from __future__ import annotations

from pathlib import Path


def kutuphane_paneli(self):
    """Kütüphane paneli (2026-11-09, aday 3): oturumdaki belgeler + kalıcı
    data/pdf kopyaları tek pencerede. Satır eylemleri kanonik yöntemlere
    delege eder (_set_active_pdf / _remove_pdf / _dosyalari_yuklemeye_basla
    / _open_html_viewer) — panel yeni bir durum makinesi değildir.
    """
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    DATA_DIR = _uygulama.DATA_DIR
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    lock_mgr = _uygulama.lock_mgr
    messagebox = _uygulama.messagebox
    tk = _uygulama.tk
    _notlari_oku = _uygulama._notlari_oku
    _tum_notlar = _uygulama._tum_notlar
    eski = getattr(self, "_kutuphane_pencere", None)
    if eski is not None:
        try:
            if eski.winfo_exists():
                eski.lift()
                eski.focus_set()
                return eski
        except (RuntimeError, tk.TclError):
            pass  # önceki pencere bu arada kapanmış olabilir (lift/focus)
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "baslik_kutuphane"))
    win.geometry("800x580")
    win.minsize(660, 440)
    win.configure(fg_color=C["bg"])
    win.transient(self)
    win.after(150, lambda: self._safe_grab(win))
    self._kutuphane_pencere = win

    ozet_lbl = ctk.CTkLabel(win, text="", justify="left", anchor="w",
                            font=ctk.CTkFont(size=13, weight="bold"),
                            text_color=C["text"])
    ozet_lbl.pack(fill="x", padx=16, pady=(12, 2))
    govde = ctk.CTkScrollableFrame(win, fg_color="transparent")
    govde.pack(fill="both", expand=True, padx=10, pady=(2, 8))
    win._kutuphane_satirlar = {}
    win._kalici_satirlar = {}

    def _bolum(etiket):
        ctk.CTkLabel(govde, text=etiket,
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=C["dim"]).pack(anchor="w", padx=6, pady=(8, 2))

    def _satir_cercevesi():
        satir = ctk.CTkFrame(govde, fg_color=C["surface2"], corner_radius=8)
        satir.pack(fill="x", padx=6, pady=3)
        sag = ctk.CTkFrame(satir, fg_color="transparent")
        sag.pack(side="right", padx=6, pady=6)
        sol = ctk.CTkFrame(satir, fg_color="transparent")
        sol.pack(side="left", fill="x", expand=True, padx=(10, 4), pady=6)
        return sol, sag

    def _kaldir_tik(path, ad):
        if not messagebox.askyesno(
                _ui_metin(_ui_dili(), "kutuphane_kaldir_baslik"),
                _ui_metin(_ui_dili(), "kutuphane_kaldir_soru").format(ad=ad)):
            return
        self._remove_pdf(path)
        _doldur()

    def _oturum_satiri(path, bilgi):
        ad = bilgi.get("name") or Path(path).name
        aktif = path == self.active_pdf_path
        not_sayisi = len(_notlari_oku(
            DATA_DIR, ad, kimlik=self._not_kimligi(path)))
        ileti = len(self.pdf_histories.get(path, []))
        sol, sag = _satir_cercevesi()
        ctk.CTkLabel(
            sol, text=("✓ " if aktif else "○ ") + ad, anchor="w",
            justify="left", font=ctk.CTkFont(
                size=13, weight="bold" if aktif else "normal"),
            text_color=C["green"] if aktif else C["text"]).pack(anchor="w")
        ctk.CTkLabel(
            sol, anchor="w", justify="left", text_color=C["dim"],
            text=_ui_metin(_ui_dili(), "kutuphane_satir_ozet").format(
                sayfa=bilgi.get('pages') or 0,
                kelime=bilgi.get('words') or 0,
                not_sayisi=not_sayisi, ileti=ileti)).pack(anchor="w")
        ozet_lbl = sol.winfo_children()[-1]
        aktif_btn = ctk.CTkButton(
            sag, text=_ui_metin(_ui_dili(), "kutuphane_aktif_yap"), width=78, height=26,
            state="disabled" if aktif else "normal",
            command=lambda p=path: (self._set_active_pdf(p), _doldur()))
        aktif_btn.pack(side="left", padx=(0, 4))
        ctk.CTkButton(
            sag, text=_ui_metin(_ui_dili(), "goruntule"), width=78, height=26,
            command=lambda p=path: self._open_viewer_dialog(p)  # aday-87b: seçim-diyaloğu (Metin/Görsel/HTML)
        ).pack(side="left", padx=(0, 4))
        kaldir_btn = ctk.CTkButton(
            sag, text=_ui_metin(_ui_dili(), "kaldir"), width=64, height=26,
            fg_color="transparent", hover_color=C["surface3"],
            text_color=C["err"],
            command=lambda p=path, a=ad: _kaldir_tik(p, a))
        kaldir_btn.pack(side="left")
        goruntule_btn = sag.winfo_children()[-2]
        win._kutuphane_satirlar[path] = {
            "aktif": aktif_btn, "goruntule": goruntule_btn,
            "kaldir": kaldir_btn, "ozet": ozet_lbl}

    def _kalici_satiri(yol):
        ad = yol.name
        mb = yol.stat().st_size / (1024 * 1024)
        sol, sag = _satir_cercevesi()
        ctk.CTkLabel(sol, text=ad, anchor="w", font=ctk.CTkFont(size=13),
                     text_color=C["text"]).pack(anchor="w")
        ctk.CTkLabel(sol, anchor="w", text_color=C["dim"],
                     text=_ui_metin(_ui_dili(), "kutuphane_kalici_satir").format(
                         mb=f"{mb:.1f}")
                     ).pack(anchor="w")
        yukle_btn = ctk.CTkButton(
            sag, text=_ui_metin(_ui_dili(), "yukle"), width=64, height=26,
            command=lambda p=str(yol): self._dosyalari_yuklemeye_basla([p]))
        yukle_btn.pack(side="left")
        win._kalici_satirlar[ad] = {"yukle": yukle_btn}

    def _doldur() -> None:
        for c in govde.winfo_children():
            c.destroy()
        win._kutuphane_satirlar.clear()
        win._kalici_satirlar.clear()
        with lock_mgr.acquire("pdf"):
            oturum = sorted(self.pdfs.items(),
                            key=lambda o: (o[1].get("name") or Path(o[0]).name).lower())
        toplam_not = sum(len(k["notlar"]) for k in _tum_notlar(DATA_DIR))
        toplam_sayfa = sum((b.get("pages") or 0) for _p, b in oturum)
        ozet_lbl.configure(text=_ui_metin(_ui_dili(), "kutuphane_ozet").format(
            belge=len(oturum), sayfa=toplam_sayfa, not_sayisi=toplam_not))
        if oturum:
            _bolum(_ui_metin(_ui_dili(), "kutuphane_oturum_baslik"))
            for path, bilgi in oturum:
                _oturum_satiri(path, bilgi)
        else:
            ctk.CTkLabel(
                govde, text=_ui_metin(_ui_dili(), "kutuphane_belge_yok"),
                justify="left", text_color=C["dim"]).pack(anchor="w", padx=6, pady=6)
        kalici_klasor = Path(DATA_DIR) / "pdf"
        oturum_adlari = {Path(p).name.lower() for p, _b in oturum}
        kalici = []
        try:
            kalici = sorted(
                (y for y in kalici_klasor.iterdir()
                 if y.is_file() and y.name.lower() not in oturum_adlari),
                key=lambda y: y.name.lower())
        except OSError:
            kalici = []
        if kalici:
            _bolum(_ui_metin(_ui_dili(), "kutuphane_kalici_baslik"))
            for yol in kalici:
                _kalici_satiri(yol)
        else:
            ctk.CTkLabel(
                govde, text=_ui_metin(_ui_dili(), "kalici_kopya_yok"),
                justify="left", text_color=C["dim"]).pack(anchor="w", padx=6, pady=(10, 6))

    win._kutuphane_yenile = _doldur
    # aday-124 (H8): canlı-tazeleme kancası — ölü/kapalı pencere güvenli
    # (winfo_exists koruyucusu; 14951-157 ölü-pencere-idiomi ile aynı).
    def _tazele_koruyucu() -> None:
        try:
            if win.winfo_exists():
                _doldur()
        except (RuntimeError, tk.TclError):
            pass  # pencere bu arada kapatıldı; tazeleme no-op (aday-124)
    self._kutuphane_tazele = _tazele_koruyucu
    _doldur()
    return win
