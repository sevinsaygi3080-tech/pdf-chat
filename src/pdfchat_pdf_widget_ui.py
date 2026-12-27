"""Kenar çubuğu PDF satırı bileşeni."""
from __future__ import annotations

from pathlib import Path


def add_pdf_widget(self, path):
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    CONFIG = _uygulama.CONFIG
    lock_mgr = _uygulama.lock_mgr
    if path in self.pdf_widgets:
        return

    # aday-87a: kenar-çubuğu yalnız AKTİF dosyanın satırını tutar; tam
    # liste kütüphane panelinde (kullanıcı-talebi 2026-11-15). Aktif
    # yokken hiç satır üretilmez; _set_active_pdf aktifin satırını
    # garantiye alır (aday-87a ensure-blok).
    if path != self.active_pdf_path:
        return

    with lock_mgr.acquire("pdf"):
        # Lazy loading: PDF cache'te yoksa placeholder info
        if path not in self.pdfs:
            info = {
                "name": Path(path).name,
                "pages": 0,
                "words": 0,
                "chars": 0,
            }
        else:
            info = self.pdfs[path].copy()

    with lock_mgr.acquire("history"):
        # Yeni PDF için boş history ekle (history lock altında)
        if path not in self.pdf_histories:
            self.pdf_histories[path] = []

    idx = len(self.pdf_widgets)
    fname = str(info["name"])
    short = (
        fname[: CONFIG.PDF_NAME_MAX_SIDEBAR] + "…"
        if len(fname) > CONFIG.PDF_NAME_MAX_SIDEBAR
        else fname
    )

    user_msgs = self._msg_count_for(path)
    detail_txt = f"{info['pages']} sayfa · {info['words']:,} kelime"
    if user_msgs > 0:
        detail_txt += f"  · ❝ {user_msgs}"

    row_frame = ctk.CTkFrame(
        self.pdf_list_frame,
        fg_color=C["surface2"],
        corner_radius=8,
        border_width=1,
        border_color=C["border"],
    )
    row_frame.grid(row=idx, column=0, sticky="ew", pady=2, padx=2)
    row_frame.grid_columnconfigure(1, weight=1)

    ck = ctk.CTkButton(
        row_frame,
        text="○",
        width=28,
        height=28,
        fg_color="transparent",
        hover_color=C["surface3"],
        text_color=C["muted"],
        font=ctk.CTkFont(size=14),
        command=lambda p=path: self._set_active_pdf(p),
    )
    ck.grid(row=0, column=0, padx=(6, 4), pady=6)

    info_col = ctk.CTkFrame(row_frame, fg_color="transparent")
    info_col.grid(row=0, column=1, sticky="ew", padx=2)

    name_lbl = ctk.CTkLabel(
        info_col,
        text=short,
        font=ctk.CTkFont(size=11, weight="bold"),
        text_color=C["text"],
        anchor="w",
    )
    name_lbl.pack(fill="x")

    detail_lbl = ctk.CTkLabel(
        info_col,
        text=detail_txt,
        font=ctk.CTkFont("Courier", 9),
        text_color=C["dim"],
        anchor="w",
    )
    detail_lbl.pack(fill="x")

    # PDF'e özel sistem promptu — belge bağlamındaki düzenleme girişi
    prompt_btn = ctk.CTkButton(
        row_frame,
        text="⚙",
        width=24,
        height=24,
        fg_color="transparent",
        hover_color=C["surface3"],
        text_color=C["dim"],
        font=ctk.CTkFont(size=13),
        command=lambda p=path: self._open_system_prompt_popup(p),
    )
    prompt_btn.grid(row=0, column=2, padx=(2, 0))

    # Görüntüle butonu — görsel PDF viewer'ı açar
    view_btn = ctk.CTkButton(
        row_frame,
        text="◉",
        width=24,
        height=24,
        fg_color="transparent",
        hover_color=C["surface3"],
        text_color=C["dim"],
        font=ctk.CTkFont(size=13),
        command=lambda p=path: self._open_pdf_external(p),
    )
    view_btn.grid(row=0, column=3, padx=(2, 0))

    rm = ctk.CTkButton(
        row_frame,
        text="✕",
        width=24,
        height=24,
        fg_color="transparent",
        hover_color="#3a1010",
        text_color=C["muted"],
        font=ctk.CTkFont(size=11),
        command=lambda p=path: self._remove_pdf(p),
    )
    rm.grid(row=0, column=4, padx=(0, 6))

    self.pdf_widgets[path] = {
        "frame": row_frame,
        "check": ck,
        "name_lbl": name_lbl,
        "detail_lbl": detail_lbl,
    }
