"""Geçmiş görüntüleme penceresi: arama ve eşleşmeler arasında gezinme."""
from __future__ import annotations


def gecmis_goster_penceresi(self, pdf_adi, mesajlar, html_yolu):
    """Geçmiş görüntüleme penceresi: arama + eşleşmeler arasında gezinme.

    2026-11-09: 'geçmişi göster butonu başka bir pencere açmıyor'
    bildirimi üzerine; sistem tarayıcısından BAĞIMSIZZ.
    """
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    messagebox = _uygulama.messagebox
    tk = _uygulama.tk
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "gecmis_pencere_baslik").format(ad=pdf_adi))
    win.geometry("880x640")
    win.configure(fg_color=C["bg"])
    win.after(150, lambda: self._safe_grab(win))

    bar = ctk.CTkFrame(win, fg_color="transparent")
    bar.pack(fill="x", padx=12, pady=(12, 4))
    entry = ctk.CTkEntry(bar, width=280, height=30, placeholder_text=_ui_metin(_ui_dili(), "gecmiste_ara"))
    entry.pack(side="left", padx=(0, 6))
    sayi = ctk.CTkLabel(bar, font=ctk.CTkFont(size=11), text_color=C["dim"], text="")
    sayi.pack(side="left", padx=8)

    is_dark = ctk.get_appearance_mode().lower() == "dark"
    text_bg, text_fg = ("#1B1B22", "#E8E8EA") if is_dark else ("#FFFFFF", "#202024")
    body = tk.Text(
        win, wrap="word", undo=False, relief="flat", borderwidth=0,
        highlightthickness=0, bg=text_bg, fg=text_fg, insertbackground=text_fg,
        padx=14, pady=12, font=("TkDefaultFont", 12),
    )
    body.pack(fill="both", expand=True, padx=12, pady=(4, 8))
    body.tag_configure("baslik", foreground="#7CA4D4", font=("TkDefaultFont", 10, "bold"))
    body.tag_configure("vurgu", background="#FFD54F", foreground="#1A1A2E")
    body.tag_configure("mevcut", background="#FFB347", foreground="#1A1A2E")

    for m in mesajlar:
        kim = _ui_metin(_ui_dili(), "rol_sen") if m.get("role", "user") == "user" else "AI"
        parcalar = [f"── {kim}"]
        if m.get("ts"):
            parcalar.append(str(m["ts"]))
        kaynaklar = m.get("sources")
        if kaynaklar:
            parcalar.append(_ui_metin(_ui_dili(), "sayfa_eki") + ", ".join(str(p) for p in kaynaklar))
        body.insert("end", " · ".join(parcalar) + " ──\n", "baslik")
        body.insert("end", (m.get("content", "") or "") + "\n\n")
    body.configure(state="disabled")

    durum = {"eslesme": [], "pos": -1, "uzunluk": 0}

    def _atla(yon: int) -> None:
        es = durum["eslesme"]
        if not es:
            return
        durum["pos"] = (durum["pos"] + yon) % len(es)
        body.tag_remove("mevcut", "1.0", "end-1c")
        p = es[durum["pos"]]
        body.tag_add("mevcut", p, f"{p}+{max(1, durum['uzunluk'])}c")
        body.see(p)
        sayi.configure(text=_ui_metin(_ui_dili(), "arama_sonuc_konum").format(
            n=len(es), i=durum['pos'] + 1, toplam=len(es)))

    def _ara() -> None:
        body.tag_remove("vurgu", "1.0", "end-1c")
        body.tag_remove("mevcut", "1.0", "end-1c")
        q = entry.get().strip()
        durum["eslesme"] = []
        durum["pos"] = -1
        durum["uzunluk"] = len(q)
        if q:
            pos = "1.0"
            while True:
                pos = body.search(q, pos, stopindex="end-1c", nocase=True)
                if not pos:
                    break
                durum["eslesme"].append(pos)
                body.tag_add("vurgu", pos, f"{pos}+{len(q)}c")
                pos = f"{pos}+{len(q)}c"
        n = len(durum["eslesme"])
        sayi.configure(text=(_ui_metin(_ui_dili(), "arama_sonuc_sayi").format(n=n) if n
                             else (_ui_metin(_ui_dili(), "sonuc_yok") if q else "")))
        if n:
            _atla(1)

    def _enter(_e=None) -> str:
        q = entry.get().strip()
        if q and durum["eslesme"] and len(q) == durum["uzunluk"]:
            _atla(1)
        else:
            _ara()
        return "break"

    ara_btn = ctk.CTkButton(bar, text=_ui_metin(_ui_dili(), "ara"), width=80, height=30, command=_ara)
    ara_btn.pack(side="left")
    onceki_btn = ctk.CTkButton(bar, text="▲", width=36, height=30, command=lambda: _atla(-1))
    onceki_btn.pack(side="left", padx=(6, 0))
    sonraki_btn = ctk.CTkButton(bar, text="▼", width=36, height=30, command=lambda: _atla(1))
    sonraki_btn.pack(side="left", padx=(2, 0))
    entry.bind("<Return>", _enter)

    alt = ctk.CTkFrame(win, fg_color="transparent")
    alt.pack(fill="x", padx=12, pady=(0, 12))

    def _tarayici() -> None:
        if not html_yolu:
            messagebox.showerror(_ui_metin(_ui_dili(), "tarayici_baslik"), _ui_metin(_ui_dili(), "html_kopya_olusmadi"))
            return
        import webbrowser
        try:
            acildi = webbrowser.open(str(html_yolu))
        except Exception:
            acildi = False
        if not acildi:
            messagebox.showinfo(
                _ui_metin(_ui_dili(), "tarayici_baslik"),
                _ui_metin(_ui_dili(), "tarayici_acilamadi_gecmis").format(yol=html_yolu))

    ctk.CTkButton(
        alt, text=_ui_metin(_ui_dili(), "kapat"), width=90, height=28,
        fg_color="transparent", hover_color=C["surface3"],
        text_color=C["muted"], command=win.destroy,
    ).pack(side="right")
    tarayici_btn = ctk.CTkButton(
        alt, text=_ui_metin(_ui_dili(), "tarayicida_ac_html"), width=170, height=28,
        fg_color=C["surface2"], hover_color=C["surface3"], command=_tarayici,
    )
    tarayici_btn.pack(side="right", padx=(0, 8))
    entry.focus_set()

    # Test ve erişilebilirlik çapaları
    win._goster_entry = entry
    win._goster_ara_btn = ara_btn
    win._goster_onceki_btn = onceki_btn
    win._goster_sonraki_btn = sonraki_btn
    win._goster_sayi_lbl = sayi
    win._goster_text = body
    win._goster_tarayici_btn = tarayici_btn
    return win
