"""Çeviri geçmişi paneli: kayıtlı belge ve not çıktılarını listeler."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path


def ceviri_gecmisi_paneli(self):
    """Kayıtlı belge ve not çevirisi HTML çıktılarını listeler; aç/sil."""
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    DATA_DIR = _uygulama.DATA_DIR
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _belge_ceviri_klasoru = _uygulama._belge_ceviri_klasoru
    log = _uygulama.log
    messagebox = _uygulama.messagebox
    tk = _uygulama.tk
    eski = getattr(self, "_ceviri_gecmisi_pencere", None)
    if eski is not None:
        try:
            if eski.winfo_exists():
                eski.lift()
                eski.focus_set()
                return eski
        except (RuntimeError, tk.TclError):
            pass  # önceki pencere bu arada kapanmış olabilir (lift/focus)
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "ceviri_gecmisi_baslik"))
    win.geometry("760x560")
    win.minsize(620, 420)
    win.configure(fg_color=C["bg"])
    win.transient(self)
    win.after(150, lambda: self._safe_grab(win))
    self._ceviri_gecmisi_pencere = win

    baslik = ctk.CTkLabel(
        win, text="", justify="left", anchor="w",
        font=ctk.CTkFont(size=13, weight="bold"), text_color=C["text"])
    baslik.pack(fill="x", padx=16, pady=(12, 4))
    govde = ctk.CTkScrollableFrame(win, fg_color="transparent")
    govde.pack(fill="both", expand=True, padx=10, pady=(2, 8))
    win._ceviri_gecmisi_satirlar = {}
    win._ceviri_gecmisi_kayitlar = []

    def _kayitlar():
        kayitlar = []
        for p in sorted(_belge_ceviri_klasoru().glob("*.html")):
            if p.is_file():
                kayitlar.append(("belge", p))
        for p in sorted((Path(DATA_DIR) / "notlar").glob("notlar-*.html")):
            if p.is_file():
                kayitlar.append(("not", p))

        def _zaman(p):
            try:
                return p.stat().st_mtime
            except OSError:
                return 0.0

        kayitlar.sort(key=lambda k: _zaman(k[1]), reverse=True)
        return kayitlar

    def _ac(yol, tur):
        baslik_metni = (
            _ui_metin(_ui_dili(), "notlar_baslik").format(ad=yol.stem)
            if tur == "not" else
            _ui_metin(_ui_dili(), "belge_ceviri_baslik").format(ad=yol.stem))
        try:
            self._belge_ceviri_penceresi(yol.stem, yol, baslik=baslik_metni)
        except Exception as exc:
            log.warning("Çeviri çıktısı açılamadı: %s", exc, exc_info=True)
            messagebox.showerror(
                _ui_metin(_ui_dili(), "hata_baslik"), str(exc), parent=win)

    def _sil(yol):
        if not messagebox.askyesno(
                _ui_metin(_ui_dili(), "ceviri_gecmisi_sil_baslik"),
                _ui_metin(_ui_dili(), "ceviri_gecmisi_sil_soru").format(
                    ad=yol.name),
                parent=win):
            return
        try:
            yol.unlink(missing_ok=True)
        except OSError as exc:
            log.warning("Çeviri çıktısı silinemedi: %s", exc)
            messagebox.showerror(
                _ui_metin(_ui_dili(), "hata_baslik"), str(exc), parent=win)
            return
        _doldur()

    def _doldur():
        for c in govde.winfo_children():
            c.destroy()
        win._ceviri_gecmisi_satirlar.clear()
        kayitlar = _kayitlar()
        win._ceviri_gecmisi_kayitlar = [(t, str(p)) for t, p in kayitlar]
        baslik.configure(text=_ui_metin(
            _ui_dili(), "ceviri_gecmisi_sayi").format(n=len(kayitlar)))
        if not kayitlar:
            ctk.CTkLabel(
                govde, text=_ui_metin(_ui_dili(), "ceviri_gecmisi_yok"),
                justify="left", text_color=C["dim"]).pack(
                    anchor="w", padx=6, pady=10)
            return
        for tur, yol in kayitlar:
            satir = ctk.CTkFrame(govde, fg_color=C["surface2"], corner_radius=8)
            satir.pack(fill="x", padx=6, pady=3)
            sag = ctk.CTkFrame(satir, fg_color="transparent")
            sag.pack(side="right", padx=6, pady=6)
            sol = ctk.CTkFrame(satir, fg_color="transparent")
            sol.pack(side="left", fill="x", expand=True, padx=(10, 4), pady=6)
            tur_metin = _ui_metin(
                _ui_dili(),
                "ceviri_gecmisi_belge" if tur == "belge" else "ceviri_gecmisi_not")
            ctk.CTkLabel(
                sol, text=f"{tur_metin} · {yol.name}", anchor="w",
                justify="left", font=ctk.CTkFont(size=12, weight="bold"),
                text_color=C["text"]).pack(anchor="w")
            try:
                tarih = datetime.fromtimestamp(
                    yol.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            except OSError:
                tarih = ""
            ctk.CTkLabel(
                sol, text=tarih, anchor="w", justify="left",
                text_color=C["dim"]).pack(anchor="w")
            ac_btn = ctk.CTkButton(
                sag, text=_ui_metin(_ui_dili(), "ac"), width=64, height=26,
                command=lambda y=yol, t=tur: _ac(y, t))
            ac_btn.pack(side="left", padx=(0, 4))
            sil_btn = ctk.CTkButton(
                sag, text=_ui_metin(_ui_dili(), "sil"), width=64, height=26,
                fg_color="transparent", hover_color=C["surface3"],
                text_color=C["err"], command=lambda y=yol: _sil(y))
            sil_btn.pack(side="left")
            win._ceviri_gecmisi_satirlar[str(yol)] = {
                "ac": ac_btn, "sil": sil_btn}

    win._ceviri_gecmisi_yenile = _doldur
    _doldur()
    return win
