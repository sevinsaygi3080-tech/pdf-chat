"""Sistem sağlığı paneli: bileşen durumları ve onarım düğmeleri."""
from __future__ import annotations

import queue


def saglik_penceresi(self):
    """Sistem sağlığı paneli: bileşen durumları tek tabloda + 'Onar' (2026-11-09 C).

    'sistem sağlığı' ile açılır (PDF gerekmez, Docker/AppImage dahil).
    Denetim disktir — ağa çıkmaz, indirme yapmaz; indirmeli onarımlar
    yalnız kullanıcı düğmeye basınca (açık onay) iş parçacığında çalışır
    ve Tk'ye kuyruk+pompa ile dokunulur (B bölümündeki kural).
    """
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    DATA_DIR = _uygulama.DATA_DIR
    _SAGLIK_RAPORU_SIMGELERI = _uygulama._SAGLIK_RAPORU_SIMGELERI
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _discover_gguf_models = _uygulama._discover_gguf_models
    _saglik_onar = _uygulama._saglik_onar
    _saglik_raporu = _uygulama._saglik_raporu
    log = _uygulama.log
    thread_tracker = _uygulama.thread_tracker
    tk = _uygulama.tk
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "baslik_sistem_sagligi"))
    win.geometry("1040x660")
    win.configure(fg_color=C["surface"])
    win.after(150, lambda: self._safe_grab(win))
    win._saglik_satirlar = []      # (ad, onar_btn|None)
    win._saglik_dolu = False
    win._saglik_yenileme = 0       # her tablo yenilenmede artar (test çapası)
    win._saglik_denetiyor = False

    bar = ctk.CTkFrame(win, fg_color="transparent")
    bar.pack(fill="x", padx=12, pady=(12, 4))
    ctk.CTkLabel(bar, text=_ui_metin(_ui_dili(), "bilesen_durumlari"),
                 font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
    ctk.CTkButton(bar, text=_ui_metin(_ui_dili(), "kapat"), width=70, height=28,
                  fg_color="transparent", hover_color=C["surface3"],
                  text_color=C["muted"], command=win.destroy).pack(side="right")
    yenile_btn = ctk.CTkButton(bar, text=_ui_metin(_ui_dili(), "yenile"), width=92, height=28,
                               fg_color=C["surface2"], hover_color=C["surface3"])
    yenile_btn.pack(side="right", padx=(0, 6))

    head = ctk.CTkFrame(win, fg_color="transparent")
    head.pack(fill="x", padx=12)
    for sutun, ad in enumerate(_ui_metin(_ui_dili(), k) for k in (
            "sutun_bilesen", "sutun_durum", "sutun_ayrinti", "sutun_islem")):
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

    def _satirlari_uygula(satirlar) -> None:
        for w in govde.winfo_children():
            w.destroy()
        win._saglik_satirlar = []
        for i, s in enumerate(satirlar):
            ctk.CTkLabel(govde, text=s.ad, anchor="w", width=215,
                         font=ctk.CTkFont(size=12, weight="bold")
                         ).grid(row=i, column=0, sticky="nw", padx=(0, 8), pady=4)
            simge = _SAGLIK_RAPORU_SIMGELERI.get(s.durum, "?")
            renk = {"ok": C["green"], "uyari": C["warn"],
                    "hata": C["err"]}.get(s.durum, C["muted"])
            ctk.CTkLabel(govde, text=simge, width=26, text_color=renk,
                         font=ctk.CTkFont(size=13, weight="bold")
                         ).grid(row=i, column=1, sticky="nw", pady=4)
            ctk.CTkLabel(govde, text=s.ayrinti, anchor="w", justify="left",
                         wraplength=560, text_color=C["dim"]
                         ).grid(row=i, column=2, sticky="nw", padx=(0, 8), pady=4)
            btn = None
            if s.onarim:
                btn = ctk.CTkButton(govde, text=_ui_metin(_ui_dili(), "onar"), width=70, height=26,
                                    fg_color=C["accent"], hover_color=C["accent_deep"],
                                    command=lambda sid=s.onarim: _onar_baslat(sid))
                btn.grid(row=i, column=3, sticky="nw", padx=(0, 4), pady=2)
            win._saglik_satirlar.append((s.ad, btn))
        win._saglik_dolu = True
        win._saglik_yenileme += 1

    def _dugmeleri_kil(kilitli: bool) -> None:
        for _ad, btn in win._saglik_satirlar:
            if btn is not None:
                btn.configure(state="disabled" if kilitli else "normal")

    def _pomba() -> None:
        # Ana iş parçacığı: kuyruğu boşalt; pencere kapanana dek sürer.
        try:
            while True:
                tip, veri = olaylar.get_nowait()
                if tip == "durum":
                    durum_lbl.configure(text=veri, text_color=C["warn"])
                elif tip == "satirlar":
                    _satirlari_uygula(veri)
                elif tip == "denetim":     # (hata|None) — denetim bitti
                    win._saglik_denetiyor = False
                    if veri:
                        durum_lbl.configure(
                            text=_ui_metin(_ui_dili(), "denetim_basarisiz").format(veri=veri),
                            text_color=C["err"])
                    elif not str(durum_lbl.cget("text")).startswith(("Onar", "✓", "✗")):
                        durum_lbl.configure(text="", text_color=C["dim"])
                elif tip == "onarim":      # (hata|None) — onarım bitti
                    self._saglik_calisiyor = False
                    _dugmeleri_kil(False)
                    if veri:
                        durum_lbl.configure(
                            text=_ui_metin(_ui_dili(), "onarim_basarisiz").format(veri=veri),
                            text_color=C["err"])
                    else:
                        durum_lbl.configure(
                            text=_ui_metin(_ui_dili(), "onarim_tamam"),
                            text_color=C["green"])
        except queue.Empty:
            pass  # kuyruk boş = pompa normalliği
        try:
            win.after(150, _pomba)
        except (RuntimeError, tk.TclError):
            pass  # pencere/uygulama kapanıyor

    def _raporu_al():
        return _uygulama._saglik_raporu(
            data_dir=DATA_DIR,
            gguf_denetleyici=_discover_gguf_models,
            anahtar_denetleyici=self._groq_anahtari_var_mi,
            dnd_denetleyici=self._surukle_birak_durumu)

    def _raporu_iste() -> None:
        if win._saglik_denetiyor:
            return
        win._saglik_denetiyor = True
        durum_lbl.configure(text=_ui_metin(_ui_dili(), "bilesen_denetleniyor"), text_color=C["dim"])

        def calis() -> None:
            try:
                olaylar.put(("satirlar", _raporu_al()))
                olaylar.put(("denetim", None))
            except Exception as exc:
                log.warning("Sağlık denetimi hatası: %s", exc, exc_info=True)
                olaylar.put(("denetim", f"{type(exc).__name__}: {exc}"))

        thread_tracker.start(target=calis, name="saglik_denetim")

    def _onar_baslat(onarim_id: str) -> None:
        if getattr(self, "_saglik_calisiyor", False) or win._saglik_denetiyor:
            return
        self._saglik_calisiyor = True
        _dugmeleri_kil(True)
        durum_lbl.configure(text=_ui_metin(_ui_dili(), "onarim_hazirlaniyor"), text_color=C["warn"])

        def calis() -> None:
            sonuc = ("onarim", None)
            try:
                _uygulama._saglik_onar(onarim_id,
                             durum_bildir=lambda m: olaylar.put(("durum", m)),
                             data_dir=DATA_DIR)
            except Exception as exc:
                log.warning("Sağlık onarımı hatası: %s", exc, exc_info=True)
                sonuc = ("onarim", f"{type(exc).__name__}: {exc}")
            try:
                olaylar.put(("satirlar", _raporu_al()))
            except Exception:
                log.debug("Sağlık yeniden denetimi atlandı", exc_info=True)
            olaylar.put(sonuc)

        thread_tracker.start(target=calis, name="saglik_onarim")

    def _kapandi(_olay=None) -> None:
        # Onarım sürerken pencere kapanırsa kilit kalıcı olmasın; iş
        # parçacığı kendi biter (olaylar ölü kuyruğa gider, zararsız).
        if _olay is None or _olay.widget is win:
            self._saglik_calisiyor = False

    win.bind("<Destroy>", _kapandi)
    yenile_btn.configure(command=_raporu_iste)
    # Test ve erişilebilirlik çapaları
    win._saglik_durum = durum_lbl
    win._saglik_yenile = _raporu_iste
    win.after(150, _pomba)
    _raporu_iste()
