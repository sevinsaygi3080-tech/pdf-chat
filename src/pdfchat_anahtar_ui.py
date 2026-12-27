"""Anahtar doktoru: sağlayıcı anahtar durumları ve canlı test paneli."""
from __future__ import annotations

import queue


def anahtar_doktoru_penceresi(self):
    """aday-154 anahtar doktoru: beş sağlayıcının anahtar durumu tek pencerede.

    Yalnız okur: anahtar değiştirmez, kaydırmaz, silmez. Açılışta ağa
    çıkmaz; doğrulama yalnız 'Denetle' düğmesiyle (iş parçacığında)
    çalışır ve sonuçlar kuyruk+pompayla ana iş parçacığına gelir.
    aday-155: satırdaki 'Canlı test' yalnız o sağlayıcıya kısa sohbet
    denemesi yapar; durum satırına yazılır, yanıt metni gösterilmez.
    """
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    PROVIDERS = _uygulama.PROVIDERS
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _keyring_durumu = _uygulama._keyring_durumu
    log = _uygulama.log
    thread_tracker = _uygulama.thread_tracker
    tk = _uygulama.tk
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "anahtar_doktoru_baslik"))
    win.geometry("720x420")
    win.configure(fg_color=C["surface"])
    try:
        win.after(150, lambda: self._safe_grab(win))
    except Exception:
        pass  # aday-161: pencere kapanmissa odak alma zararsiz
    win._doktor_satirlar = {}
    win._doktor_calisiyor = False
    win._doktor_bitti = 0

    bar = ctk.CTkFrame(win, fg_color="transparent")
    bar.pack(fill="x", padx=12, pady=(12, 4))
    ctk.CTkLabel(bar, text=_ui_metin(_ui_dili(), "anahtar_durumu_baslik"),
                 font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
    # aday-159: keyring kilitliyse uyari (yalniz durum; deger/anahtar yok)
    _kr_ok, _kr_metin = _keyring_durumu()
    if not _kr_ok:
        ctk.CTkLabel(win, text=_kr_metin, text_color=C["warn"],
                     font=ctk.CTkFont(size=11)).pack(fill="x", padx=12, pady=(0, 2))
    ctk.CTkButton(bar, text=_ui_metin(_ui_dili(), "kapat"), width=70, height=28,
                  fg_color="transparent", hover_color=C["surface3"],
                  text_color=C["muted"], command=win.destroy).pack(side="right")
    denetle_btn = ctk.CTkButton(bar, text=_ui_metin(_ui_dili(), "denetle"), width=92, height=28,
                                fg_color=C["surface2"], hover_color=C["surface3"])
    denetle_btn.pack(side="right", padx=(0, 6))

    head = ctk.CTkFrame(win, fg_color="transparent")
    head.pack(fill="x", padx=12)
    for sutun, ad in enumerate(_ui_metin(_ui_dili(), k) for k in (
            "sutun_saglayici", "sutun_kaynak", "sutun_durum")):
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

    ikonlar = {"ok": ("✓", C["green"]), "err": ("✗", C["err"]),
               "warn": ("⚠", C["warn"]), "yok": ("○", C["muted"])}

    def _satirlari_ciz(satirlar) -> None:
        for w in govde.winfo_children():
            w.destroy()
        win._doktor_satirlar = {}
        for i, (provider, bilgi, _anahtar, _kaynak) in enumerate(satirlar):
            ctk.CTkLabel(govde, text=PROVIDERS[provider]["label"], anchor="w",
                         width=150, font=ctk.CTkFont(size=12, weight="bold")
                         ).grid(row=i, column=0, sticky="nw", padx=(0, 8), pady=4)
            ctk.CTkLabel(govde, text=bilgi, anchor="w", width=170,
                         text_color=C["dim"]
                         ).grid(row=i, column=1, sticky="nw", padx=(0, 8), pady=4)
            durum = ctk.CTkLabel(govde, text=_ui_metin(_ui_dili(), "denetlenmedi"), anchor="w",
                                 text_color=C["muted"])
            durum.grid(row=i, column=2, sticky="nw", pady=4)
            win._doktor_satirlar[provider] = durum
            # aday-155: bu sağlayıcıya canlı sohbet denemesi düğmesi
            dugme = ctk.CTkButton(govde, text=_ui_metin(_ui_dili(), "canli_test"), width=84, height=24,
                                  fg_color=C["surface2"], hover_color=C["surface3"])
            dugme.grid(row=i, column=3, sticky="nw", padx=(8, 0), pady=4)
            dugme.configure(command=lambda p=provider: _canli_isle(p))

    olaylar: queue.SimpleQueue = queue.SimpleQueue()

    def _pomba() -> None:
        try:
            while True:
                tip, veri = olaylar.get_nowait()
                if tip == "durum":
                    durum_lbl.configure(text=veri, text_color=C["warn"])
                elif tip == "satir":
                    provider, kind, msg = veri
                    satir_lbl = win._doktor_satirlar.get(provider)
                    if satir_lbl is not None and satir_lbl.winfo_exists():
                        simge, renk = ikonlar.get(kind, ikonlar["warn"])
                        satir_lbl.configure(text=f"{simge} {msg}", text_color=renk)
                    win._doktor_bitti += 1
                elif tip == "bitir":
                    win._doktor_calisiyor = False
                    denetle_btn.configure(state="normal")
                    durum_lbl.configure(text=veri, text_color=C["dim"])
        except queue.Empty:
            pass  # aday-161: satir kapanmissa metin yazma zararsiz
        try:
            win.after(150, _pomba)
        except (RuntimeError, tk.TclError):
            pass  # aday-161: pencere kapanmissa pompa durur

    def _denetle() -> None:
        if win._doktor_calisiyor:
            return
        win._doktor_calisiyor = True
        win._doktor_bitti = 0
        denetle_btn.configure(state="disabled")
        satirlar = self._anahtar_satirlari()
        _satirlari_ciz(satirlar)
        # Pencere kapanırsa sonuçlar ölü kuyruğa gider; düğme kilidi
        # pencereyle birlikte gider, kalıcı kilit olmaz.
        durum_lbl.configure(text=_ui_metin(_ui_dili(), "anahtarlar_denetleniyor"), text_color=C["dim"])

        def calis() -> None:
            for provider, _bilgi, anahtar, _kaynak in satirlar:
                try:
                    kind, msg = _uygulama._anahtar_kontrolu(provider, anahtar)
                except Exception:
                    log.warning("Anahtar denetimi hatası: %s", provider, exc_info=True)
                    kind, msg = "warn", _ui_metin(_ui_dili(), "dogrulama_yapilamadi_kisa")
                olaylar.put(("satir", (provider, kind, msg)))
            olaylar.put(("bitir", _ui_metin(_ui_dili(), "denetim_tamamlandi")))

        thread_tracker.start(target=calis, name="anahtar_doktoru")

    def _canli_isle(provider: str) -> None:
        """aday-155: yalnız bu sağlayıcıya kısa canlı sohbet denemesi.

        Anahtar ve kayıtlı model tıklama anında taze okunur; bayat
        lambda yakalaması yok. Tek kilit _doktor_calisiyor bayrağıdır.
        """
        if win._doktor_calisiyor:
            return
        win._doktor_calisiyor = True
        win._doktor_bitti = 0
        denetle_btn.configure(state="disabled")
        anahtar = _uygulama._load_api_key_secure(provider, self._settings)
        model = self._settings.get(f"{provider}_model", "") or ""
        etiket = PROVIDERS[provider]["label"]
        durum_lbl.configure(text=_ui_metin(_ui_dili(), "canli_test_calisiyor").format(etiket=etiket), text_color=C["dim"])

        def calis() -> None:
            try:
                kind, msg = _uygulama._canli_sohbet_testi(provider, anahtar, model)
            except Exception as exc:
                log.warning("Canlı test hatası: %s", provider, exc_info=True)
                kind, msg = "err", _ui_metin(_ui_dili(), "canli_test_basarisiz").format(
                    etiket=etiket, tur=type(exc).__name__)
            olaylar.put(("satir", (provider, kind, msg)))
            olaylar.put(("bitir", _ui_metin(_ui_dili(), "canli_test_tamamlandi").format(etiket=etiket)))

        thread_tracker.start(target=calis, name="anahtar_canli_test")

    _satirlari_ciz(self._anahtar_satirlari())
    denetle_btn.configure(command=_denetle)
    win.bind("<Destroy>", lambda e: setattr(win, "_doktor_calisiyor", False)
             if e.widget is win else None)
    # Test çapaları
    win._doktor_durum = durum_lbl
    win._doktor_denetle = _denetle
    win._doktor_canli_test = _canli_isle
    win.after(150, _pomba)
    return win
