"""PDF dosyaları içinde kelime arama penceresi."""
from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Any

from merged_auxiliary_modules import tr_lower


def _arama_katla(metin: str, ingilizce: bool) -> tuple[str, list[int]]:
    parcalar: list[str] = []
    kaynak: list[int] = []
    i = 0
    while i < len(metin):
        son = i + 1
        while son < len(metin) and unicodedata.combining(metin[son]):
            son += 1
        parca = unicodedata.normalize("NFC", metin[i:son])
        if ingilizce:
            kat = parca.lower().replace("i\u0307", "i")
        else:
            kat = tr_lower(parca)
        parcalar.append(kat)
        kaynak.extend([i] * len(kat))
        i = son
    return "".join(parcalar), kaynak


def _pdf_arama_eslesmeleri(pdfs: dict[str, Any], query: str) -> list[tuple[str, str, int]]:
    sorgu = (query or "").strip()
    if not sorgu:
        return []
    aranacak = [
        (False, _arama_katla(sorgu, False)[0]),
        (True, _arama_katla(sorgu, True)[0]),
    ]
    aranacak = [(ing, needle) for ing, needle in aranacak if needle]
    eslesenler: list[tuple[str, str, int]] = []
    for pdf_path, pdf_data in pdfs.items():
        if not isinstance(pdf_data, dict):
            continue
        metin = pdf_data.get("text", "")
        if not isinstance(metin, str) or not metin:
            continue
        for ingilizce, needle in aranacak:
            hay, kaynak = _arama_katla(metin, ingilizce)
            idx = hay.find(needle)
            if idx != -1:
                eslesenler.append((pdf_path, metin, kaynak[idx]))
                break
    return eslesenler


def search_pdf_by_keyword(self):
    """PDF dosya isimlerinde kelime arama açılır penceresi."""
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    lock_mgr = _uygulama.lock_mgr
    messagebox = _uygulama.messagebox
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    if not self.pdfs:
        messagebox.showinfo(_ui_metin(_ui_dili(), "bilgi_baslik"),
                            _ui_metin(_ui_dili(), "aranacak_pdf_yok"))
        return

    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "pdf_ara_baslik"))
    win.geometry("500x450")
    win.configure(fg_color=C["bg"])
    win.after(150, lambda: self._safe_grab(win))

    ctk.CTkLabel(
        win,
        text=_ui_metin(_ui_dili(), "pdf_dosyalarinda_ara"),
        font=ctk.CTkFont(size=16, weight="bold"),
        text_color=C["text"],
    ).pack(pady=(16, 8))

    search_frame = ctk.CTkFrame(win, fg_color="transparent")
    search_frame.pack(fill="x", padx=16, pady=(0, 8))

    ctk.CTkLabel(
        search_frame, text=_ui_metin(_ui_dili(), "kelime_etiketi"), font=ctk.CTkFont(size=12), text_color=C["text"]
    ).pack(side="left", padx=(0, 8))

    search_entry = ctk.CTkEntry(
        search_frame,
        width=250,
        height=32,
        placeholder_text=_ui_metin(_ui_dili(), "aranacak_kelime_ipucu"),
        font=ctk.CTkFont(size=11),
        corner_radius=6,
    )
    search_entry.pack(side="left")
    search_entry.focus()

    scroll = ctk.CTkScrollableFrame(win, fg_color=C["surface"], corner_radius=10)
    scroll.pack(fill="both", expand=True, padx=16, pady=(0, 8))
    scroll.grid_columnconfigure(0, weight=1)

    result_labels: list[Any] = []

    def do_search(event=None):
        query = search_entry.get().strip()
        if not query:
            return

        for lbl in result_labels:
            lbl.destroy()
        result_labels.clear()

        with lock_mgr.acquire("pdf"):
            matched_pdfs = _pdf_arama_eslesmeleri(self.pdfs, query)

        if not matched_pdfs:
            lbl = ctk.CTkLabel(
                scroll, text=_ui_metin(_ui_dili(), "sonuc_bulunamadi"), font=ctk.CTkFont(size=11), text_color=C["dim"]
            )
            lbl.pack(pady=16)
            result_labels.append(lbl)
            return

        eslesme_uzunlugu = len(tr_lower(query))
        for i, (pdf_path, pdf_text, idx) in enumerate(matched_pdfs):
            pdf_name = Path(pdf_path).name

            # Kelimenin geçtiği ilk ~100 karakterlik snippet'i özgün metinden al
            start = max(0, idx - 30)
            end = min(len(pdf_text), idx + eslesme_uzunlugu + 30)
            snippet = "..." + pdf_text[start:end] + "..."

            rf = ctk.CTkFrame(scroll, fg_color=C["surface2"], corner_radius=8)
            rf.grid(row=i, column=0, sticky="ew", pady=3, padx=4)
            rf.grid_columnconfigure(0, weight=1)

            info_f = ctk.CTkFrame(rf, fg_color="transparent")
            info_f.grid(row=0, column=0, sticky="w", padx=12, pady=6)

            ctk.CTkLabel(
                info_f,
                text=pdf_name,
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=C["text"],
            ).pack(anchor="w")

            if snippet:
                ctk.CTkLabel(
                    info_f,
                    text=snippet[:150],
                    font=ctk.CTkFont(size=9),
                    text_color=C["muted"],
                    wraplength=350,
                ).pack(anchor="w", pady=(2, 0))

            bf = ctk.CTkFrame(rf, fg_color="transparent")
            bf.grid(row=0, column=1, padx=8)

            ctk.CTkButton(
                bf,
                text=_ui_metin(_ui_dili(), "sec_kisa"),
                width=60,
                height=26,
                fg_color=C["accent"],
                hover_color=C["accent_h"],
                font=ctk.CTkFont(size=10),
                command=lambda pp=pdf_path, w=win: self._select_pdf_from_search(pp, w),
            ).pack(side="left", padx=2)

            ctk.CTkButton(
                bf,
                text=_ui_metin(_ui_dili(), "ac"),
                width=60,
                height=26,
                fg_color="transparent",
                hover_color=C["surface3"],
                border_color=C["border"],
                border_width=1,
                font=ctk.CTkFont(size=10),
                command=lambda pp=pdf_path: self._open_pdf_external(pp),
            ).pack(side="left", padx=2)

            result_labels.append(rf)

    search_entry.bind("<KeyRelease>", do_search)
    search_entry.bind("<Return>", do_search)

    btn_frame = ctk.CTkFrame(win, fg_color="transparent")
    btn_frame.pack(pady=8)

    ctk.CTkButton(
        btn_frame,
        text=_ui_metin(_ui_dili(), "ara"),
        width=100,
        height=32,
        fg_color=C["accent"],
        hover_color=C["accent_h"],
        command=do_search,
    ).pack(side="left", padx=6)

    ctk.CTkButton(
        btn_frame,
        text=_ui_metin(_ui_dili(), "kapat"),
        width=100,
        height=32,
        fg_color="transparent",
        hover_color=C["surface3"],
        border_color=C["border"],
        border_width=1,
        command=win.destroy,
    ).pack(side="left", padx=6)
