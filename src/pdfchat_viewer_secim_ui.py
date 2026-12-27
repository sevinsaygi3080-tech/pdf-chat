"""Görüntüleyici modu seçim penceresi: metin, görsel veya HTML."""
from __future__ import annotations

from pathlib import Path


def open_viewer_dialog(self, pdf_path):
    """Metin, görsel veya HTML görüntüleyici seçim penceresi."""
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    log = _uygulama.log
    messagebox = _uygulama.messagebox
    dialog = ctk.CTkToplevel(self)
    dialog.title(_ui_metin(_ui_dili(), "baslik_goruntuleyici_sec"))
    dialog.geometry("380x280")  # Yükseklik azaltıldı (3 buton için)
    dialog.configure(fg_color=C["surface"])
    dialog.resizable(False, False)
    dialog.after(150, lambda: self._safe_grab(dialog))

    fname = Path(pdf_path).name
    short = fname[:40] + "…" if len(fname) > 40 else fname

    ctk.CTkLabel(
        dialog,
        text=short,
        font=ctk.CTkFont(size=11, weight="bold"),
        text_color=C["text"],
    ).pack(pady=(15, 4))

    ctk.CTkLabel(
        dialog,
        text=_ui_metin(_ui_dili(), "nasil_acilsin"),
        font=ctk.CTkFont(size=11),
        text_color=C["dim"],
    ).pack(pady=(0, 12))

    # Butonları dikey olarak yerleştir (3 buton için daha iyi)
    btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
    btn_frame.pack(pady=4, fill="x", padx=20)

    def open_text() -> None:
        dialog.destroy()
        try:
            self._open_pdf_viewer_window(pdf_path)
        except (OSError, RuntimeError, ValueError) as e:
            log.exception("Metin görüntüleyici açma hatası: %s", e)
            messagebox.showerror(_ui_metin(_ui_dili(), "hata_baslik"), _ui_metin(_ui_dili(), "metin_goruntuleyici_acilamadi").format(e=e))

    def open_visual() -> None:
        dialog.destroy()
        try:
            from merged_auxiliary_modules import open_pdf_visual
            open_pdf_visual(self, pdf_path, C)
        except (OSError, RuntimeError, ValueError) as e:
            log.exception("Görsel görüntüleyici açma hatası: %s", e)
            messagebox.showerror(_ui_metin(_ui_dili(), "hata_baslik"), _ui_metin(_ui_dili(), "goruntuleyici_acilamadi_k").format(e=e))


    # HTML Görünüm butonu fonksiyonu (önce tanımla)
    def open_html() -> None:
        dialog.destroy()
        try:
            self._open_html_viewer(pdf_path)
        except (OSError, RuntimeError, ValueError) as e:
            log.exception("HTML görüntüleyici açma hatası: %s", e)
            messagebox.showerror(_ui_metin(_ui_dili(), "hata_baslik"), _ui_metin(_ui_dili(), "html_goruntuleyici_acilamadi").format(e=e))

    # tkinterweb kontrolü
    try:
        import tkinterweb  # noqa: F401 — kullanılabilirlik sondesi
        has_tkinterweb = True
    except ImportError:
        has_tkinterweb = False

    # 3 butonu dikey olarak yerleştir (tam genişlik)
    btn_width = 200 if has_tkinterweb else 220

    ctk.CTkButton(
        btn_frame,
        text=_ui_metin(_ui_dili(), "metin_gorunumu"),
        width=btn_width,
        height=34,
        fg_color=C["surface2"],
        hover_color=C["surface3"],
        border_color=C["border"],
        border_width=1,
        font=ctk.CTkFont(size=11),
        command=open_text,
    ).pack(pady=3, fill="x")

    ctk.CTkButton(
        btn_frame,
        text=_ui_metin(_ui_dili(), "gorsel_gorunum"),
        width=btn_width,
        height=34,
        fg_color=C["accent"],
        hover_color=C["accent_h"],
        font=ctk.CTkFont(size=11),
        command=open_visual,
    ).pack(pady=3, fill="x")


    if has_tkinterweb:
        ctk.CTkButton(
            btn_frame,
            text=_ui_metin(_ui_dili(), "html_gorunum"),
            width=btn_width,
            height=34,
            fg_color=C["surface2"],
            hover_color=C["surface3"],
            border_color=C["border"],
            border_width=1,
            font=ctk.CTkFont(size=11),
            command=open_html,
        ).pack(pady=3, fill="x")

    ctk.CTkButton(
        dialog,
        text=_ui_metin(_ui_dili(), "iptal"),
        width=80,
        height=28,
        fg_color="transparent",
        hover_color=C["surface3"],
        border_color=C["border"],
        border_width=1,
        font=ctk.CTkFont(size=10),
        command=dialog.destroy,
    ).pack(pady=(10, 0))
