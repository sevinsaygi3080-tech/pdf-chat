"""PDF'e özel sistem promptu düzenleme penceresi."""
from __future__ import annotations

from pathlib import Path


def open_system_prompt_popup(self, pdf_path=None):
    """PDF'e özel sistem promptu düzenleme penceresi (belge bağlamı)."""
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    messagebox = _uygulama.messagebox
    save_settings = _uygulama.save_settings
    SYSTEM_PROMPT_MAX_LEN = _uygulama.SYSTEM_PROMPT_MAX_LEN
    SYSTEM_PROMPT_WARN_REMAINING = _uygulama.SYSTEM_PROMPT_WARN_REMAINING
    PDF_NAME_DISPLAY_MAX_LEN = _uygulama.PDF_NAME_DISPLAY_MAX_LEN
    active_pdf = pdf_path or self.active_pdf_path
    if not active_pdf:
        messagebox.showwarning(_ui_metin(_ui_dili(), "uyari_baslik"),
                               _ui_metin(_ui_dili(), "once_pdf_secin"))
        return

    pdf_name = Path(active_pdf).name

    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "sistem_prompt_baslik").format(ad=pdf_name[:30]))
    win.geometry("500x420")
    win.configure(fg_color=C["bg"])
    win.after(150, lambda: self._safe_grab(win))

    # Header: Hangi PDF için düzenleniyor
    header_frame = ctk.CTkFrame(win, fg_color=C["surface2"], corner_radius=8)
    header_frame.pack(fill="x", padx=16, pady=(16, 8))

    ctk.CTkLabel(
        header_frame,
        text=f"▤ {pdf_name}",
        font=ctk.CTkFont(size=12, weight="bold"),
        text_color=C["text"],
    ).pack(pady=8)

    ctk.CTkLabel(
        win,
        text=_ui_metin(_ui_dili(), "ozel_prompt_etiket"),
        font=ctk.CTkFont(size=12),
        text_color=C["dim"],
    ).pack(pady=(8, 4))

    prompt_box = ctk.CTkTextbox(
        win,
        height=180,
        fg_color=C["surface2"],
        border_color=C["border"],
        text_color=C["text"],
        font=ctk.CTkFont(size=11),
        scrollbar_button_color=C["border"],
    )
    prompt_box.pack(fill="both", expand=True, padx=16, pady=(0, 8))

    # PDF bazlı prompt yükle
    pdf_prompts = self._settings.get("pdf_system_prompts", {})
    saved_prompt = pdf_prompts.get(active_pdf, "")

    if saved_prompt:
        prompt_box.insert("1.0", saved_prompt)

    counter_lbl = ctk.CTkLabel(
        win, text=f"{len(saved_prompt)}/500", font=ctk.CTkFont(size=10), text_color=C["dim"]
    )
    counter_lbl.pack(pady=(0, 4))

    def update_counter(event=None):
        text = prompt_box.get("1.0", "end").strip()
        char_count = len(text)
        remaining = SYSTEM_PROMPT_MAX_LEN - char_count
        if remaining < 0:
            color = C["err"]
            display = _ui_metin(_ui_dili(), "prompt_sayi_asildi").format(
                n=char_count, maks=SYSTEM_PROMPT_MAX_LEN)
        elif remaining < SYSTEM_PROMPT_WARN_REMAINING:
            color = C["warn"]
            display = f"{char_count}/{SYSTEM_PROMPT_MAX_LEN}"
        else:
            color = C["dim"]
            display = f"{char_count}/{SYSTEM_PROMPT_MAX_LEN}"
        counter_lbl.configure(text=display, text_color=color)

    prompt_box.bind("<KeyRelease>", update_counter)

    # Bilgi metni
    ctk.CTkLabel(
        win,
        text=_ui_metin(_ui_dili(), "ozel_prompt_ipucu"),
        font=ctk.CTkFont(size=9),
        text_color=C["muted"],
    ).pack(pady=(0, 4))

    btn_frame = ctk.CTkFrame(win, fg_color="transparent")
    btn_frame.pack(pady=8)

    def save_prompt() -> None:
        text = prompt_box.get("1.0", "end").strip()
        if len(text) > SYSTEM_PROMPT_MAX_LEN:
            messagebox.showwarning(
                _ui_metin(_ui_dili(), "uyari_baslik"),
                _ui_metin(_ui_dili(), "prompt_limit_uyari").format(maks=SYSTEM_PROMPT_MAX_LEN),
            )
            return

        # PDF bazlı kaydet - yol normalize et (Hata 4 düzeltmesi)
        pdf_key = str(Path(active_pdf).resolve())
        pdf_prompts = self._settings.get("pdf_system_prompts", {})
        if text:
            pdf_prompts[pdf_key] = text
        else:
            # Boşsa sil
            pdf_prompts.pop(pdf_key, None)

        self._settings["pdf_system_prompts"] = pdf_prompts
        save_settings(self._settings)

        ad = (f"{pdf_name[:PDF_NAME_DISPLAY_MAX_LEN]}..."
              if len(pdf_name) > PDF_NAME_DISPLAY_MAX_LEN else pdf_name)
        messagebox.showinfo(_ui_metin(_ui_dili(), "kaydedildi_baslik"),
                            _ui_metin(_ui_dili(), "prompt_kaydedildi").format(ad=ad))
        win.destroy()

    def clear_prompt() -> None:
        prompt_box.delete("1.0", "end")
        pdf_key = str(Path(active_pdf).resolve())
        pdf_prompts = self._settings.get("pdf_system_prompts", {})
        pdf_prompts.pop(pdf_key, None)
        self._settings["pdf_system_prompts"] = pdf_prompts
        save_settings(self._settings)
        messagebox.showinfo(_ui_metin(_ui_dili(), "silindi_baslik"),
                            _ui_metin(_ui_dili(), "prompt_silindi"))
        win.destroy()

    ctk.CTkButton(
        btn_frame,
        text=_ui_metin(_ui_dili(), "kaydet"),
        width=90,
        height=32,
        fg_color=C["accent"],
        hover_color=C["accent_h"],
        command=save_prompt,
    ).pack(side="left", padx=4)

    ctk.CTkButton(
        btn_frame,
        text=_ui_metin(_ui_dili(), "varsayilana_don"),
        width=110,
        height=32,
        fg_color="transparent",
        hover_color="#3a1010",
        text_color=C["err"],
        border_color=C["err"],
        border_width=1,
        command=clear_prompt,
    ).pack(side="left", padx=4)

    ctk.CTkButton(
        btn_frame,
        text=_ui_metin(_ui_dili(), "iptal"),
        width=80,
        height=32,
        fg_color="transparent",
        hover_color=C["surface3"],
        border_color=C["border"],
        border_width=1,
        command=win.destroy,
    ).pack(side="left", padx=4)
