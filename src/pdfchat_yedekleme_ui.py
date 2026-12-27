"""Yedekleme paneli: data/user verisini ZIP'e alır ve geri yükler."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path


def yedekleme_paneli(self):
    """data/user'ı ZIP'e al / ZIP'ten geri yükle (taşınabilir veri kuralı).

    Yedek kapsamı: notlar, sohbet oturumları, belge kopyaları, belge
    çevirileri — data/user'ın TÜMÜ (modeller/çeviri paketleri hariç;
    onlar data/system'dadır ve yeniden indirilebilir).
    """
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    DATA_DIR = _uygulama.DATA_DIR
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _son_yedek_oku = _uygulama._son_yedek_oku
    _son_yedek_yaz = _uygulama._son_yedek_yaz
    _yedek_bilgi = _uygulama._yedek_bilgi
    _yedek_olustur = _uygulama._yedek_olustur
    _yedekten_geri_yukle = _uygulama._yedekten_geri_yukle
    filedialog = _uygulama.filedialog
    log = _uygulama.log
    messagebox = _uygulama.messagebox
    tk = _uygulama.tk
    eski = getattr(self, "_yedek_pencere", None)
    if eski is not None:
        try:
            if eski.winfo_exists():
                eski.lift()
                eski.focus_set()
                return eski
        except (RuntimeError, tk.TclError):
            pass  # önceki pencere bu arada kapanmış olabilir (lift/focus)
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "baslik_yedekleme"))
    win.geometry("640x420")
    win.minsize(560, 360)
    win.configure(fg_color=C["bg"])
    win.transient(self)
    win.after(150, lambda: self._safe_grab(win))
    self._yedek_pencere = win

    ctk.CTkLabel(
        win, text=_ui_metin(_ui_dili(), "tasinabilir_veri"),
        font=ctk.CTkFont(size=14, weight="bold"),
        text_color=C["text"]).pack(anchor="w", padx=16, pady=(14, 2))
    bilgi_lbl = ctk.CTkLabel(
        win, text="", justify="left", anchor="w", wraplength=580,
        text_color=C["dim"])
    bilgi_lbl.pack(fill="x", padx=16, pady=(0, 8))

    def _bilgi_yaz() -> None:
        sayi, bayt = 0, 0
        for p in Path(DATA_DIR).rglob("*"):
            if p.is_file() and p.name != ".son-yedek.json":
                sayi += 1
                try:
                    bayt += p.stat().st_size
                except OSError as exc:
                    # aday-66 (dr9-S1): boyut-sessiz-düşmez (yarış-rare).
                    log.warning("Yedek-boyut sayımında dosya atlandı: %s", exc)
        son = _son_yedek_oku(DATA_DIR)
        son_metin = (_ui_metin(_ui_dili(), "yedek_son_metin").format(
                         zaman=son['zaman'], dosya=son['dosya'], ad=Path(son['yol']).name)
                     if son else _ui_metin(_ui_dili(), "yedek_henuz_yok"))
        bilgi_lbl.configure(
            text=_ui_metin(_ui_dili(), "yedek_bilgi_ozet").format(
                sayi=sayi, mb=f"{bayt / (1024 * 1024):.1f}", son=son_metin))

    def _olustur_tik() -> None:
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        hedef = filedialog.asksaveasfilename(
            parent=win, title=_ui_metin(_ui_dili(), "yedek_sec_kaydet"),
            initialfile=f"pdf-chat-yedek-{ts}.zip",
            defaultextension=".zip",
            filetypes=[(_ui_metin(_ui_dili(), "yedek_arsivi"), "*.zip")])
        if not hedef:
            return
        ok, yol, sayi = _yedek_olustur(DATA_DIR, hedef)
        if not ok:
            messagebox.showerror(_ui_metin(_ui_dili(), "yedek_baslik"), yol, parent=win)
            return
        _son_yedek_yaz(DATA_DIR, yol,
                       datetime.now().strftime("%Y-%m-%d %H:%M:%S"), sayi)
        _bilgi_yaz()
        self._append_local_assistant_notice(
            _ui_metin(_ui_dili(), "yedek_olusturuldu").format(sayi=sayi, yol=yol))
        messagebox.showinfo(
            _ui_metin(_ui_dili(), "yedek_baslik"),
            _ui_metin(_ui_dili(), "yedek_tamam_iletisi").format(sayi=sayi, yol=yol),
            parent=win)

    def _geri_yukle_tik() -> None:
        kaynak = filedialog.askopenfilename(
            parent=win, title=_ui_metin(_ui_dili(), "yedek_sec_ac"),
            filetypes=[(_ui_metin(_ui_dili(), "yedek_arsivi"), "*.zip")])
        if not kaynak:
            return
        bilgi = _yedek_bilgi(kaynak)
        if not bilgi["dosya"] or bilgi["manifest"] is None:
            messagebox.showerror(
                _ui_metin(_ui_dili(), "geri_yukleme_baslik"),
                _ui_metin(_ui_dili(), "yedek_gecersiz"), parent=win)
            return
        zaman = (bilgi["manifest"] or {}).get(
            "zaman", _ui_metin(_ui_dili(), "yedek_zaman_bilinmiyor"))
        if not messagebox.askyesno(
                _ui_metin(_ui_dili(), "geri_yukleme_baslik"),
                _ui_metin(_ui_dili(), "yedek_geri_yukle_onay").format(
                    sayi=bilgi['dosya'], zaman=zaman, kaynak=kaynak), parent=win):
            self._append_local_assistant_notice(
                _ui_metin(_ui_dili(), "yedek_onaylanmadi"))
            return
        ok, ileti, sayi = _yedekten_geri_yukle(kaynak, DATA_DIR)
        if not ok:
            messagebox.showerror(_ui_metin(_ui_dili(), "geri_yukleme_baslik"), ileti, parent=win)
            return
        _bilgi_yaz()
        try:
            self._not_vurgularini_yenile()
        except Exception:
            log.debug("Yedek sonrası vurgu yenileme atlandı", exc_info=True)
        self._append_local_assistant_notice(
            _ui_metin(_ui_dili(), "yedek_geri_yukle_tamam").format(sayi=sayi))
        messagebox.showinfo(
            _ui_metin(_ui_dili(), "geri_yukleme_baslik"),
            _ui_metin(_ui_dili(), "yedek_geri_yukle_bilgi").format(sayi=sayi), parent=win)

    satir = ctk.CTkFrame(win, fg_color="transparent")
    satir.pack(fill="x", padx=16, pady=(4, 6))
    olustur_btn = ctk.CTkButton(satir, text=_ui_metin(_ui_dili(), "yedek_olustur"),
                                width=170, height=32,
                                command=_olustur_tik)
    olustur_btn.pack(side="left")
    geri_btn = ctk.CTkButton(satir, text=_ui_metin(_ui_dili(), "geri_yukle"),
                             width=170, height=32,
                             fg_color=C["surface2"],
                             hover_color=C["surface3"],
                             command=_geri_yukle_tik)
    geri_btn.pack(side="left", padx=(10, 0))
    not_lbl = ctk.CTkLabel(
        win, justify="left", anchor="w", wraplength=580,
        text_color=C["dim"],
        text=_ui_metin(_ui_dili(), "yedek_ipucu"))
    not_lbl.pack(fill="x", padx=16, pady=(6, 14))

    win._yedek_bilgi = bilgi_lbl
    win._yedek_olustur_btn = olustur_btn
    win._geri_yukle_btn = geri_btn
    _bilgi_yaz()
    return win
