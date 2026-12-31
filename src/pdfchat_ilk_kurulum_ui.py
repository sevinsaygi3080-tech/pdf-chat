"""İlk kurulum/sağlık tanılaması penceresi."""
from __future__ import annotations

import queue


def ilk_kurulum_penceresi(self):
    """Kurulum özeti, çevrimdışı nedenleri ve bileşen durumlarını tek pencerede gösterir."""
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    log = _uygulama.log
    thread_tracker = _uygulama.thread_tracker
    tk = _uygulama.tk

    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "ilk_kurulum_tanilama"))
    win.geometry("1040x720")
    win.configure(fg_color=C["surface"])
    win.after(150, lambda: self._safe_grab(win))
    win._ilk_satirlar = []
    win._ilk_dolu = False
    win._ilk_yenileme = 0
    win._ilk_denetiyor = False

    bar = ctk.CTkFrame(win, fg_color="transparent")
    bar.pack(fill="x", padx=12, pady=(12, 4))
    ctk.CTkLabel(bar, text=_ui_metin(_ui_dili(), "ilk_kurulum_tanilama"),
                 font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
    ctk.CTkButton(bar, text=_ui_metin(_ui_dili(), "kapat"), width=70, height=28,
                  fg_color="transparent", hover_color=C["surface3"],
                  text_color=C["muted"], command=win.destroy).pack(side="right")
    yenile_btn = ctk.CTkButton(bar, text=_ui_metin(_ui_dili(), "yenile"), width=92, height=28,
                               fg_color=C["surface2"], hover_color=C["surface3"])
    yenile_btn.pack(side="right", padx=(0, 6))
    ctk.CTkButton(bar, text=_ui_metin(_ui_dili(), "baslik_sistem_sagligi"), width=150, height=28,
                  fg_color=C["surface2"], hover_color=C["surface3"],
                  command=self._saglik_penceresi).pack(side="right", padx=(0, 6))
    ctk.CTkButton(bar, text=_ui_metin(_ui_dili(), "anahtar_doktoru_baslik"), width=140, height=28,
                  fg_color=C["accent"], hover_color=C["accent_deep"],
                  command=self._anahtar_doktoru_penceresi).pack(side="right", padx=(0, 6))

    ozet_lbl = ctk.CTkLabel(win, text="", anchor="w", justify="left",
                            font=ctk.CTkFont(size=13, weight="bold"),
                            text_color=C["dim"])
    ozet_lbl.pack(fill="x", padx=12, pady=(0, 2))
    neden_lbl = ctk.CTkLabel(win, text="", anchor="w", justify="left",
                             wraplength=990, text_color=C["warn"])
    neden_lbl.pack(fill="x", padx=12, pady=(0, 6))

    head = ctk.CTkFrame(win, fg_color="transparent")
    head.pack(fill="x", padx=12)
    for sutun, ad in enumerate(_ui_metin(_ui_dili(), k) for k in (
            "sutun_bilesen", "sutun_durum", "sutun_ayrinti")):
        ctk.CTkLabel(head, text=ad, anchor="w", text_color=C["dim"],
                     font=ctk.CTkFont(size=11, weight="bold")
                     ).grid(row=0, column=sutun, sticky="w", padx=(0, 10))
    head.grid_columnconfigure(2, weight=1)

    govde = ctk.CTkFrame(win, fg_color="transparent")
    govde.pack(fill="both", expand=True, padx=12, pady=(2, 4))
    govde.grid_columnconfigure(2, weight=1)

    durum_lbl = ctk.CTkLabel(win, text="", anchor="w", height=24,
                             text_color=C["dim"])
    durum_lbl.pack(fill="x", padx=12, pady=(0, 10))
    olaylar: queue.SimpleQueue = queue.SimpleQueue()

    def _ozet_metni(kod: str) -> str:
        return _ui_metin(_ui_dili(), {
            "ok": "ilk_kurulum_hazir",
            "eksik": "ilk_kurulum_uyari",
            "anahtar_yok": "ilk_kurulum_anahtar_yok",
            "hata": "ilk_kurulum_hata",
        }.get(kod, "ilk_kurulum_uyari"))

    def _neden_metni(rapor) -> str:
        satirlar = []
        for kod in rapor.neden_kodlari:
            if kod == "anahtar_yok":
                satirlar.append(_ui_metin(_ui_dili(), "ilk_kurulum_neden_anahtar_yok"))
            elif kod == "yalniz_yerel":
                satirlar.append(_ui_metin(_ui_dili(), "ilk_kurulum_neden_yalniz_yerel").format(
                    kaynak=rapor.yalniz_yerel_kaynak))
        return "\n".join(satirlar)

    def _satirlari_uygula(rapor) -> None:
        ozet_lbl.configure(text=_ozet_metni(rapor.ozet_kodu),
                           text_color={"ok": C["green"], "uyari": C["warn"],
                                       "hata": C["err"]}.get(rapor.ozet_durum, C["dim"]))
        neden_lbl.configure(text=_neden_metni(rapor))
        for w in govde.winfo_children():
            w.destroy()
        win._ilk_satirlar = []
        for i, s in enumerate(rapor.satirlar):
            ctk.CTkLabel(govde, text=s.ad, anchor="w", width=215,
                         font=ctk.CTkFont(size=12, weight="bold")
                         ).grid(row=i, column=0, sticky="nw", padx=(0, 8), pady=4)
            simge = _uygulama._SAGLIK_RAPORU_SIMGELERI.get(s.durum, "?")
            renk = {"ok": C["green"], "uyari": C["warn"],
                    "hata": C["err"]}.get(s.durum, C["muted"])
            ctk.CTkLabel(govde, text=simge, width=26, text_color=renk,
                         font=ctk.CTkFont(size=13, weight="bold")
                         ).grid(row=i, column=1, sticky="nw", pady=4)
            ctk.CTkLabel(govde, text=s.ayrinti, anchor="w", justify="left",
                         wraplength=700, text_color=C["dim"]
                         ).grid(row=i, column=2, sticky="nw", padx=(0, 8), pady=4)
            win._ilk_satirlar.append((s.ad, simge))
        win._ilk_dolu = True
        win._ilk_yenileme += 1

    def _pompa() -> None:
        try:
            while True:
                tip, veri = olaylar.get_nowait()
                if tip == "rapor":
                    _satirlari_uygula(veri)
                    win._ilk_denetiyor = False
                    durum_lbl.configure(text="", text_color=C["dim"])
                elif tip == "hata":
                    win._ilk_denetiyor = False
                    durum_lbl.configure(
                        text=_ui_metin(_ui_dili(), "denetim_basarisiz").format(veri=veri),
                        text_color=C["err"])
        except queue.Empty:  # gerekçe: arka plan denetimi henüz sonuç üretmedi
            pass
        try:
            win.after(150, _pompa)
        except (RuntimeError, tk.TclError):  # gerekçe: pencere kapandıysa yoklama durur
            pass

    def _raporu_iste() -> None:
        if win._ilk_denetiyor:
            return
        win._ilk_denetiyor = True
        durum_lbl.configure(text=_ui_metin(_ui_dili(), "bilesen_denetleniyor"),
                            text_color=C["dim"])

        def calis() -> None:
            try:
                olaylar.put(("rapor", self._ilk_kurulum_raporu()))
            except Exception as exc:
                log.warning("İlk kurulum tanılaması hatası: %s", exc, exc_info=True)
                olaylar.put(("hata", f"{type(exc).__name__}: {exc}"))

        thread_tracker.start(target=calis, name="ilk_kurulum_tanilama")

    win.bind("<Destroy>", lambda e: setattr(win, "_ilk_denetiyor", False)
             if e.widget is win else None)
    yenile_btn.configure(command=_raporu_iste)
    win._ilk_ozet = ozet_lbl
    win._ilk_neden = neden_lbl
    win._ilk_yenile = _raporu_iste
    win.after(150, _pompa)
    _raporu_iste()
    return win
