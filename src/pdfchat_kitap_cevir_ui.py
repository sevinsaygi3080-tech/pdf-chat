"""Kitap Çevir arayüzü: çeviri diyaloğu ve parça önizlemesi.

Uygulama çekirdeğindeki CTk bileşenlerine ve sağlayıcı ayarlarına çalışma
zamanında bağlanır; böylece testlerdeki `pdf_chat_app_v44` yamaları korunur.
"""
from __future__ import annotations

import hashlib
import queue
import re
import threading
import time
from pathlib import Path

import pdfchat_kitap_cevirisi as _kitap_cevirisi
import pdfchat_tarama_kalitesi as _tarama_kalitesi


def kitap_cevir_penceresi(self):
    """Kitap Çevir aracı — uzun belgeler için harita-indirgeme çevirisi.

    Parçalama, sözlük ve iş kaydı `pdfchat_kitap_cevirisi` modülündedir.
    Ağ çağrıları mevcut sağlayıcı/kredi altyapısını (`call_api`) kullanır;
    işçi parçacığı Tk'ye dokunmaz, ilerleme kuyruk+pompayla gelir.
    """
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    DATA_DIR = _uygulama.DATA_DIR
    DIS_AKTARIM_ONAYI_AYAR = _uygulama.DIS_AKTARIM_ONAYI_AYAR
    PROVIDERS = _uygulama.PROVIDERS
    _load_api_key_secure = _uygulama._load_api_key_secure
    _ollama_yerel_mi = _uygulama._ollama_yerel_mi
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _yalniz_yerel_kilidi = _uygulama._yalniz_yerel_kilidi
    call_api = _uygulama.call_api
    filedialog = _uygulama.filedialog
    load_settings = _uygulama.load_settings
    messagebox = _uygulama.messagebox
    read_pdf = _uygulama.read_pdf
    save_settings = _uygulama.save_settings
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "kitap_cevir_baslik"))
    win.geometry("920x780")
    win.configure(fg_color=C["surface"])
    try:
        win.after(150, lambda: self._safe_grab(win))
    except Exception:
        pass  # pencere kapanmissa odak alma zararsiz
    win._kitap_calisiyor = False
    win._kitap_stop = None
    win._kitap_pause = None
    win._kitap_son_cikti = None
    win._kitap_job_dir = None
    win._kitap_kuyruk: queue.SimpleQueue = queue.SimpleQueue()

    dil = _ui_dili()
    dil_auto = _ui_metin(dil, "kitap_dil_auto")
    dil_haritasi = {
        "English": "English", "Türkçe": "Turkish", "Deutsch": "German",
        "Français": "French", "Español": "Spanish", "Italiano": "Italian",
        "Русский": "Russian", "العربية": "Arabic",
    }
    kaynak_secenekleri = [dil_auto] + [k for k in dil_haritasi]
    hedef_secenekleri = ["Türkçe", "English", "Deutsch", "Français",
                         "Español", "Italiano"]

    bar = ctk.CTkFrame(win, fg_color="transparent")
    bar.pack(fill="x", padx=14, pady=(12, 4))
    ctk.CTkLabel(bar, text=_ui_metin(dil, "kitap_cevir_baslik"),
                 font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
    _kapat_btn_grid = ctk.CTkButton(
        bar, text=_ui_metin(dil, "kapat"), width=70, height=28,
        fg_color="transparent", hover_color=C["surface3"],
        text_color=C["muted"])
    _kapat_btn_grid.pack(side="right")

    form = ctk.CTkFrame(win, fg_color="transparent")
    form.pack(fill="x", padx=14, pady=(4, 0))
    form.grid_columnconfigure(1, weight=1)

    ctk.CTkLabel(form, text=_ui_metin(dil, "kitap_kaynak_dosya"),
                 text_color=C["dim"]).grid(row=0, column=0, sticky="w", padx=(0, 8))
    dosya_var = ctk.StringVar(value="")
    dosya_entry = ctk.CTkEntry(form, textvariable=dosya_var, height=30,
                               placeholder_text=_ui_metin(dil, "kitap_dosya_sec"))
    dosya_entry.grid(row=0, column=1, sticky="ew")

    secim_satiri = ctk.CTkFrame(form, fg_color="transparent")
    secim_satiri.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 0))
    for _i in range(4):
        secim_satiri.grid_columnconfigure(_i, weight=1)

    kaynak_var = ctk.StringVar(value=kaynak_secenekleri[0])
    hedef_var = ctk.StringVar(value="Türkçe")
    saglayici_etiketleri = [PROVIDERS[k]["label"] for k in PROVIDERS]
    etiket_to_key = {PROVIDERS[k]["label"]: k for k in PROVIDERS}
    varsayilan_provider = self.provider if self.provider in PROVIDERS else "groq"
    saglayici_var = ctk.StringVar(value=PROVIDERS[varsayilan_provider]["label"])
    varsayilan_modeller = list(PROVIDERS[varsayilan_provider]["models"])
    kayitli_model = self._settings.get(f"{varsayilan_provider}_model", "")
    if kayitli_model in varsayilan_modeller:
        model_var = ctk.StringVar(value=kayitli_model)
    else:
        model_var = ctk.StringVar(value=varsayilan_modeller[0] if varsayilan_modeller else "")
    parca_var = ctk.StringVar(value=str(_kitap_cevirisi.DEFAULT_CHUNK_TOKENS))

    def _secim_kutusu(sutun: int, baslik: str, degisken, secenekler, komut=None):
        hucre = ctk.CTkFrame(secim_satiri, fg_color="transparent")
        hucre.grid(row=0, column=sutun, sticky="ew", padx=(0 if sutun == 0 else 6, 0))
        ctk.CTkLabel(hucre, text=baslik, text_color=C["dim"],
                     font=ctk.CTkFont(size=11)).pack(anchor="w")
        kutu = ctk.CTkOptionMenu(hucre, variable=degisken, values=secenekler,
                                 height=30, command=komut)
        kutu.pack(fill="x", pady=(2, 0))
        return kutu

    _secim_kutusu(0, _ui_metin(dil, "kitap_kaynak_dil"), kaynak_var,
                  kaynak_secenekleri)
    _secim_kutusu(1, _ui_metin(dil, "kitap_hedef_dil"), hedef_var,
                  hedef_secenekleri)
    saglayici_menu = _secim_kutusu(2, _ui_metin(dil, "kitap_saglayici"),
                                   saglayici_var, saglayici_etiketleri)
    model_menu = _secim_kutusu(3, _ui_metin(dil, "kitap_model"), model_var,
                               varsayilan_modeller)

    def _saglayici_degisti(secim: str) -> None:
        pkey = etiket_to_key.get(secim)
        if not pkey:
            return
        modeller = list(PROVIDERS[pkey]["models"])
        model_menu.configure(values=modeller)
        kayitli = self._settings.get(f"{pkey}_model", "")
        model_var.set(kayitli if kayitli in modeller
                      else (modeller[0] if modeller else ""))

    saglayici_menu.configure(command=_saglayici_degisti)

    ctk.CTkLabel(form, text=_ui_metin(dil, "kitap_parca_boyutu"),
                 text_color=C["dim"]).grid(row=2, column=0, sticky="w", pady=(8, 0))
    parca_frame = ctk.CTkFrame(form, fg_color="transparent")
    parca_frame.grid(row=2, column=1, columnspan=2, sticky="ew", pady=(8, 0))
    ctk.CTkOptionMenu(parca_frame, variable=parca_var,
                      values=[str(t) for t in _kitap_cevirisi.SECENEK_PARCA_TOKEN],
                      height=30, width=150).pack(side="left")
    uslup_entry = ctk.CTkEntry(
        parca_frame, height=30,
        placeholder_text=_ui_metin(dil, "kitap_uslup"))
    uslup_entry.pack(side="left", fill="x", expand=True, padx=(8, 0))

    terim_baslik = ctk.CTkFrame(form, fg_color="transparent")
    terim_baslik.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(8, 2))
    ctk.CTkLabel(terim_baslik, text=_ui_metin(dil, "kitap_terim_sozlugu"),
                 text_color=C["dim"]).pack(side="left")
    terim_btn = ctk.CTkButton(
        terim_baslik, text=_ui_metin(dil, "kitap_terim_cikar"), width=110,
        height=26, fg_color=C["surface2"], hover_color=C["surface3"])
    terim_btn.pack(side="right")
    sozluk_box = ctk.CTkTextbox(form, height=72, wrap="word")
    sozluk_box.grid(row=4, column=0, columnspan=3, sticky="ew")
    zorla_var = ctk.BooleanVar(value=False)
    ctk.CTkCheckBox(form, text=_ui_metin(dil, "kitap_dusuk_kalite_devam"),
                    variable=zorla_var
                    ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(8, 0))

    eylem = ctk.CTkFrame(win, fg_color="transparent")
    eylem.pack(fill="x", padx=14, pady=(10, 4))
    baslat_btn = ctk.CTkButton(eylem, text=_ui_metin(dil, "kitap_baslat"),
                               width=110, height=32,
                               fg_color=C["accent"], hover_color=C["accent_h"])
    baslat_btn.pack(side="left")
    duraklat_btn = ctk.CTkButton(eylem, text=_ui_metin(dil, "kitap_duraklat"),
                                 width=110, height=32, state="disabled",
                                 fg_color=C["surface2"], hover_color=C["surface3"])
    duraklat_btn.pack(side="left", padx=(6, 0))
    iptal_btn = ctk.CTkButton(eylem, text=_ui_metin(dil, "kitap_iptal"),
                              width=90, height=32, state="disabled",
                              fg_color=C["surface2"], hover_color=C["surface3"])
    iptal_btn.pack(side="left", padx=(6, 0))
    onizle_btn = ctk.CTkButton(eylem, text=_ui_metin(dil, "kitap_onizle"),
                               width=110, height=32, state="disabled",
                               fg_color=C["surface2"], hover_color=C["surface3"])
    onizle_btn.pack(side="left", padx=(6, 0))
    canli_btn = ctk.CTkButton(eylem, text=_ui_metin(dil, "kitap_canli_test"),
                              width=110, height=32,
                              fg_color=C["surface2"], hover_color=C["surface3"])
    canli_btn.pack(side="left", padx=(6, 0))
    disa_btn = ctk.CTkButton(eylem, text=_ui_metin(dil, "kitap_disa_aktar"),
                             width=130, height=32, state="disabled",
                             fg_color=C["surface2"], hover_color=C["surface3"])
    disa_btn.pack(side="right")
    ikidilli_btn = ctk.CTkButton(eylem, text=_ui_metin(dil, "kitap_ikidilli_aktar"),
                                 width=110, height=32, state="disabled",
                                 fg_color=C["surface2"], hover_color=C["surface3"])
    ikidilli_btn.pack(side="right", padx=(0, 6))

    ilerleme = ctk.CTkProgressBar(win, height=10)
    ilerleme.pack(fill="x", padx=14, pady=(4, 2))
    ilerleme.set(0)
    durum_lbl = ctk.CTkLabel(win, text=_ui_metin(dil, "kitap_hazir"),
                             anchor="w", text_color=C["dim"])
    durum_lbl.pack(fill="x", padx=14, pady=(0, 4))
    ctk.CTkLabel(win, text=_ui_metin(dil, "kitap_log"), anchor="w",
                 text_color=C["dim"], font=ctk.CTkFont(size=11)
                 ).pack(fill="x", padx=14, pady=(2, 0))
    log_box = ctk.CTkTextbox(win, height=150, wrap="word")
    log_box.pack(fill="both", expand=True, padx=14, pady=(2, 10))

    def _dosya_sec() -> None:
        yol = filedialog.askopenfilename(
            parent=win, title=_ui_metin(dil, "kitap_dosya_sec_baslik"),
            filetypes=[
                (_ui_metin(dil, "kitap_dosya_turu"),
                 "*.pdf *.epub *.docx *.odt *.rtf *.txt *.md *.markdown"),
                (_ui_metin(dil, "kitap_tum_dosyalar"), "*.*"),
            ])
        if yol:
            dosya_var.set(yol)

    ctk.CTkButton(form, text=_ui_metin(dil, "kitap_dosya_sec"), width=110,
                  height=30, command=_dosya_sec
                  ).grid(row=0, column=2, sticky="e", padx=(8, 0))

    def _dosya_metni(path: str) -> str:
        uzanti = Path(path).suffix.lower()
        if uzanti == ".pdf":
            metin, _ = read_pdf(path)
        elif uzanti in (".txt", ".md", ".markdown"):
            metin = Path(path).read_text(encoding="utf-8", errors="replace")
        else:
            from merged_auxiliary_modules import read_document_universal
            metin, _ = read_document_universal(path)
        metin = (metin or "").replace("\f", "\n")
        metin = re.sub(r"(?m)^\s*--- Sayfa \d+ ---\s*$", "", metin)
        return re.sub(r"\n{3,}", "\n\n", metin).strip()

    def _saglayici_hata_metni(hata_metni: str) -> str:
        aktif = getattr(win, "_kitap_aktif", None) or {}
        etiket = PROVIDERS.get(aktif.get("pkey", ""), {}).get(
            "label", aktif.get("pkey", "Sağlayıcı"))
        metin = str(hata_metni or "").lower()
        if "kvkk" in metin:
            return _ui_metin(dil, "kitap_kvkk_engeli")
        if any(k in metin for k in ("credit_required", "insufficient_credits",
                                    "credit balance", "http 402", "402", "kredi")):
            return _ui_metin(dil, "kitap_saglayici_kredi_yok").format(etiket=etiket)
        if any(k in metin for k in ("auth_failed", "http 401", "http 403",
                                    "unauthorized", "anahtar", "authentication")):
            return _ui_metin(dil, "kitap_saglayici_anahtar_gecersiz").format(etiket=etiket)
        return _ui_metin(dil, "kitap_saglayici_erisilemedi").format(hata=str(hata_metni))

    def _kvkk_kapisi(pkey: str, yol: str) -> bool:
        if pkey == "ollama" and _ollama_yerel_mi():
            return True
        etiket = PROVIDERS[pkey]["label"]
        try:
            ayar = load_settings()
        except Exception:
            ayar = dict(self._settings)
        if not bool(ayar.get(DIS_AKTARIM_ONAYI_AYAR)):
            if not messagebox.askyesno(
                    _ui_metin(dil, "kitap_kvkk_baslik"),
                    _ui_metin(dil, "kitap_kvkk_sorusu").format(etiket=etiket),
                    parent=win):
                messagebox.showinfo(_ui_metin(dil, "kitap_cevir_baslik"),
                                    _ui_metin(dil, "kitap_kvkk_red"), parent=win)
                return False
            ayar[DIS_AKTARIM_ONAYI_AYAR] = True
            if not save_settings(ayar):
                messagebox.showerror(_ui_metin(dil, "kitap_cevir_baslik"),
                                     _ui_metin(dil, "kitap_kvkk_kaydedilemedi"),
                                     parent=win)
                return False
            self._settings[DIS_AKTARIM_ONAYI_AYAR] = True
        if not _yalniz_yerel_kilidi(pkey, yol or "", 1):
            messagebox.showwarning(_ui_metin(dil, "kitap_cevir_baslik"),
                                   _ui_metin(dil, "kitap_yalniz_yerel_engel"),
                                   parent=win)
            return False
        return True

    def _saglayici_kapisi(pkey: str, anahtar: str, model: str) -> bool:
        durum_lbl.configure(text=_ui_metin(dil, "kitap_saglayici_on_kontrol"))
        try:
            win.update_idletasks()
        except Exception:
            pass  # pencere kapanmışsa arayüz tazeleme zararsız
        try:
            call_api(pkey, anahtar, model,
                     [{"role": "user", "content": "OK"}],
                     "You are a connection test. Reply with the single word OK.",
                     16)
            return True
        except Exception as exc:
            ham = f"{getattr(exc, 'code', '') or type(exc).__name__}: {exc}"
            mesaj = _saglayici_hata_metni(ham)
            durum_lbl.configure(text=mesaj)
            log_box.insert("end", mesaj + "\n")
            log_box.see("end")
            messagebox.showerror(_ui_metin(dil, "kitap_cevir_baslik"),
                                 mesaj, parent=win)
            return False

    def _calismayi_durdur() -> None:
        win._kitap_calisiyor = False
        win._kitap_stop = None
        win._kitap_pause = None
        baslat_btn.configure(state="normal")
        duraklat_btn.configure(state="disabled",
                               text=_ui_metin(dil, "kitap_duraklat"))
        iptal_btn.configure(state="disabled")

    def _bitir(ozet: dict) -> None:
        _calismayi_durdur()
        toplam = int(ozet.get("total", 0))
        tamam = int(ozet.get("done", 0))
        if toplam:
            ilerleme.set(tamam / toplam)
        if tamam > 0 and win._kitap_job_dir is not None:
            try:
                win._kitap_son_cikti = _kitap_cevirisi.cikti_yaz(
                    win._kitap_job_dir)
            except Exception:
                pass  # çıktı yazılamazsa özet yine de raporlanır
        fatal = ozet.get("fatal")
        if fatal:
            metin_hata = _saglayici_hata_metni(str(fatal))
            durum_lbl.configure(text=metin_hata)
            log_box.insert("end", metin_hata + "\n")
        elif toplam and tamam == toplam:
            cikti_yolu = (win._kitap_son_cikti or {}).get("md", "")
            tamam_metni = _ui_metin(dil, "kitap_tamam").format(yol=cikti_yolu)
            bayrak = int(ozet.get("flagged", 0))
            if bayrak:
                uyari = _ui_metin(dil, "kitap_kalite_uyari").format(sayi=bayrak)
                durum_lbl.configure(text=tamam_metni + " " + uyari)
                log_box.insert("end", uyari + "\n")
            else:
                durum_lbl.configure(text=tamam_metni)
        elif ozet.get("stopped"):
            durum_lbl.configure(text=_ui_metin(dil, "kitap_iptal_edildi"))
        else:
            durum_lbl.configure(text=_ui_metin(dil, "kitap_kismi").format(
                tamam=tamam, toplam=toplam))
        tm_sayi = int(ozet.get("tm_reused", 0))
        if tm_sayi:
            log_box.insert("end", _ui_metin(dil, "kitap_tm_uyari").format(
                sayi=tm_sayi) + "\n")
            log_box.see("end")
        if win._kitap_son_cikti:
            disa_btn.configure(state="normal")
            ikidilli_btn.configure(state="normal")

    def _ceviri_baslat(metin: str, yol: str, pkey: str, model: str,
                       anahtar: str) -> None:
        win._kitap_aktif = {"yol": yol, "pkey": pkey,
                            "model": model, "anahtar": anahtar}
        kaynak_dil_gosterim = kaynak_var.get()
        kaynak_dil = ("auto" if kaynak_dil_gosterim == dil_auto
                      else dil_haritasi.get(kaynak_dil_gosterim, "auto"))
        hedef_dil = dil_haritasi.get(hedef_var.get(), "Turkish")
        kok = Path(DATA_DIR) / "translations"
        sha = hashlib.sha256(metin.encode("utf-8", "replace")).hexdigest()
        job_dir = _kitap_cevirisi.devam_edilebilir_is(
            kok, kaynak_sha256=sha, target_lang=hedef_dil,
            provider=pkey, model=model)
        yeniden_kullan = bool(job_dir is not None and messagebox.askyesno(
            _ui_metin(dil, "kitap_devam_baslik"),
            _ui_metin(dil, "kitap_devam_sorusu"), parent=win))
        if not yeniden_kullan:
            try:
                tahmin = _kitap_cevirisi.tahmini_maliyet(
                    metin, chunk_tokens=int(parca_var.get()),
                    glossary=_kitap_cevirisi.parse_glossary(
                        sozluk_box.get("1.0", "end")),
                    style_note=uslup_entry.get().strip())
                tahmin_metni = "\n".join([
                    _ui_metin(dil, "kitap_tahmin_ozet").format(
                        parca=tahmin["parca"], giris=tahmin["giris_token"],
                        cikis=tahmin["cikis_token"], toplam=tahmin["toplam_token"],
                        dakika=tahmin["tahmini_dakika"]),
                    _ui_metin(dil, "kitap_tahmin_not"),
                    "",
                    _ui_metin(dil, "kitap_tahmin_soru"),
                ])
                if not messagebox.askyesno(
                        _ui_metin(dil, "kitap_tahmin_baslik"), tahmin_metni,
                        parent=win):
                    _calismayi_durdur()
                    durum_lbl.configure(text=_ui_metin(dil, "kitap_hazir"))
                    return
            except Exception as exc:
                log_box.insert("end", _ui_metin(dil, "kitap_baslat_hata").format(
                    hata=exc) + "\n")
        try:
            if yeniden_kullan:
                proje, mevcut_parcalar = _kitap_cevirisi.isi_yukle(job_dir)
            else:
                job_dir, proje, mevcut_parcalar = _kitap_cevirisi.yeni_is(
                    kok, Path(yol).name, metin,
                    source_lang=kaynak_dil, target_lang=hedef_dil,
                    provider=pkey, model=model,
                    glossary=_kitap_cevirisi.parse_glossary(
                        sozluk_box.get("1.0", "end")),
                    style_note=uslup_entry.get().strip(),
                    chunk_tokens=int(parca_var.get()), max_workers=3)
        except Exception as exc:
            _calismayi_durdur()
            messagebox.showerror(
                _ui_metin(dil, "kitap_cevir_baslik"),
                _ui_metin(dil, "kitap_baslat_hata").format(hata=exc), parent=win)
            return
        job_dir = Path(job_dir)
        win._kitap_job_dir = job_dir
        onizle_btn.configure(state="normal")
        toplam = len(mevcut_parcalar)
        tamam = sum(1 for p in mevcut_parcalar if p.get("status") == "done")
        ilerleme.set(tamam / toplam if toplam else 0)
        durum_lbl.configure(text=_ui_metin(dil, "kitap_ilerleme").format(
            tamam=tamam, toplam=toplam))
        win._kitap_calisiyor = True
        win._kitap_son_cikti = None
        durdur = threading.Event()
        duraklat = threading.Event()
        win._kitap_stop = durdur
        win._kitap_pause = duraklat
        baslat_btn.configure(state="disabled")
        duraklat_btn.configure(state="normal")
        iptal_btn.configure(state="normal")
        disa_btn.configure(state="disabled")
        ikidilli_btn.configure(state="disabled")

        def _ceviri_fn(sistem: str, mesajlar: list, max_completion: int) -> str:
            try:
                return call_api(pkey, anahtar, model, mesajlar, sistem,
                                max_completion)
            except Exception as exc:
                kod = getattr(exc, "code", "") or ""
                hata_metni = f"{kod}: {type(exc).__name__}: {exc}".lower()
                if any(k in hata_metni for k in (
                        "credit_required", "insufficient_credits",
                        "credit balance", "http 402", "auth_failed",
                        "http 401", "http 403", "unauthorized", "kvkk")):
                    raise _kitap_cevirisi.KitapCeviriFatalHata(
                        f"{kod}: {exc}".strip(": ")) from exc
                raise

        def _isci() -> None:
            try:
                ozet = _kitap_cevirisi.parcalari_cevir(
                    job_dir, _ceviri_fn, stop_event=durdur,
                    pause_event=duraklat, on_event=win._kitap_kuyruk.put,
                    max_workers=3)
            except Exception as exc:
                ozet = {"total": len(mevcut_parcalar), "done": 0,
                        "failed": 0, "stopped": False,
                        "fatal": f"{type(exc).__name__}: {exc}"}
            win._kitap_kuyruk.put({"tip": "bitti", "ozet": ozet})

        threading.Thread(target=_isci, name="kitap_cevirisi", daemon=True).start()
        win.after(120, _pompa)

    def _pompa(_win=win) -> None:
        try:
            if not _win.winfo_exists():
                return
        except Exception:
            return
        while True:
            try:
                olay = _win._kitap_kuyruk.get_nowait()
            except queue.Empty:
                break
            tip = olay.get("tip")
            if tip == "ocr_ilerleme":
                t, top = int(olay.get("tamam", 0)), int(olay.get("toplam", 1)) or 1
                ilerleme.set(t / top)
                durum_lbl.configure(text=_ui_metin(dil, "kitap_ocr_ilerleme").format(
                    tamam=t, toplam=top))
            elif tip == "ocr_bitti":
                if olay.get("durduruldu"):
                    _calismayi_durdur()
                    durum_lbl.configure(text=_ui_metin(dil, "kitap_ocr_durduruldu"))
                elif olay.get("hata"):
                    _calismayi_durdur()
                    hata_m = _ui_metin(dil, "kitap_ocr_hata").format(
                        hata=olay.get("hata"))
                    durum_lbl.configure(text=hata_m)
                    messagebox.showerror(_ui_metin(dil, "kitap_cevir_baslik"),
                                         hata_m, parent=win)
                else:
                    rapor = olay.get("rapor")
                    if rapor is not None:
                        log_box.insert("end", _ui_metin(dil, "kitap_ocr_ozet").format(
                            ok=rapor.ok_sayfa, hedef=rapor.hedef_sayfa,
                            guven=rapor.ortalama_guven,
                            kapsama=rapor.kapsama * 100) + "\n")
                        for uyari in rapor.uyarilar:
                            log_box.insert("end", _ui_metin(dil, "kitap_ocr_uyari").format(
                                uyari=uyari) + "\n")
                        log_box.see("end")
                    if (rapor is not None and rapor.durum == "dusuk"
                            and not bool(zorla_var.get())):
                        _calismayi_durdur()
                        mesaj = _ui_metin(dil, "kitap_ocr_dusuk").format(
                            ok=rapor.ok_sayfa, hedef=rapor.hedef_sayfa,
                            guven=rapor.ortalama_guven)
                        durum_lbl.configure(text=mesaj)
                        messagebox.showwarning(_ui_metin(dil, "kitap_cevir_baslik"),
                                               mesaj, parent=win)
                    else:
                        aktif = getattr(win, "_kitap_aktif", None) or {}
                        _ceviri_baslat(olay.get("metin", ""),
                                       aktif.get("yol", ""),
                                       aktif.get("pkey", ""),
                                       aktif.get("model", ""),
                                       aktif.get("anahtar", ""))
            elif tip == _kitap_cevirisi.OZET_TIP_CEVIRI:
                t, top = int(olay.get("tamam", 0)), int(olay.get("toplam", 1)) or 1
                ilerleme.set(t / top)
                durum_lbl.configure(text=_ui_metin(dil, "kitap_ilerleme").format(
                    tamam=t, toplam=top))
                if olay.get("tm"):
                    log_box.insert("end", _ui_metin(dil, "kitap_tm_log").format(
                        no=int(olay.get("id", 0)) + 1) + "\n")
                elif olay.get("needs_review"):
                    log_box.insert("end", _ui_metin(dil, "kitap_parca_uyari").format(
                        no=int(olay.get("id", 0)) + 1,
                        uyari="; ".join(map(str, olay.get("uyari") or []))) + "\n")
                else:
                    log_box.insert("end", f"✓ {int(olay.get('id', 0)) + 1}\n")
                log_box.see("end")
            elif tip == _kitap_cevirisi.OZET_TIP_HATA:
                log_box.insert("end", _ui_metin(dil, "kitap_parca_hata").format(
                    no=int(olay.get("id", 0)) + 1,
                    hata=str(olay.get("hata", ""))) + "\n")
                log_box.see("end")
            elif tip == "bitti":
                ozet = dict(olay.get("ozet") or {})
                win._kitap_job_bitis = ozet
                _bitir(ozet)
        if getattr(_win, "_kitap_calisiyor", False):
            try:
                _win.after(120, _pompa)
            except Exception:
                pass  # pencere kapanmışsa pompa zamanlaması zararsız

    def _baslat() -> None:
        if win._kitap_calisiyor:
            return
        yol = dosya_var.get().strip()
        if not yol or not Path(yol).is_file():
            messagebox.showerror(_ui_metin(dil, "kitap_cevir_baslik"),
                                 _ui_metin(dil, "kitap_dosya_yok"), parent=win)
            return
        pkey = etiket_to_key.get(saglayici_var.get(), self.provider)
        model = model_var.get().strip()
        anahtar = _load_api_key_secure(pkey, self._settings)
        if not anahtar:
            messagebox.showerror(
                _ui_metin(dil, "kitap_cevir_baslik"),
                _ui_metin(dil, "kitap_anahtar_yok").format(
                    etiket=PROVIDERS[pkey]["label"]), parent=win)
            return
        if not _kvkk_kapisi(pkey, yol):
            return
        if not _saglayici_kapisi(pkey, anahtar, model):
            return
        log_box.delete("1.0", "end")
        log_box.insert("end", _ui_metin(dil, "kitap_dosya").format(
            ad=Path(yol).name) + "\n")
        if Path(yol).suffix.lower() == ".pdf":
            try:
                sayfa_sayisi, sayfa_metinleri, taranmis = (
                    _tarama_kalitesi.pdf_sayfa_dokumu(yol))
            except Exception as exc:
                messagebox.showerror(
                    _ui_metin(dil, "kitap_cevir_baslik"),
                    _ui_metin(dil, "kitap_okunamadi").format(hata=exc), parent=win)
                return
            if taranmis:
                try:
                    rapor = _tarama_kalitesi.tarama_raporu(
                        yol, pages=taranmis, max_pages=6)
                except Exception as exc:
                    messagebox.showerror(
                        _ui_metin(dil, "kitap_cevir_baslik"),
                        _ui_metin(dil, "kitap_okunamadi").format(hata=exc), parent=win)
                    return
                durum_adlari = {
                    "iyi": _ui_metin(dil, "kitap_durum_iyi"),
                    "orta": _ui_metin(dil, "kitap_durum_orta"),
                    "dusuk": _ui_metin(dil, "kitap_durum_dusuk"),
                }
                durum_metni = durum_adlari.get(rapor.status, rapor.status)
                log_box.insert("end", _ui_metin(dil, "kitap_tarama_gecerli").format(
                    durum=durum_metni, skor=rapor.score) + "\n")
                if rapor.status != "iyi":
                    sorunlar = sorted({s for p in rapor.pages for s in p.issues})
                    mesaj = "\n\n".join([
                        _ui_metin(dil, "kitap_tarama_ozet").format(
                            taranmis=len(taranmis), toplam=sayfa_sayisi,
                            durum=durum_metni, skor=rapor.score),
                        _ui_metin(dil, "kitap_tarama_sorunlar").format(
                            sorunlar="; ".join(sorunlar) if sorunlar
                            else _ui_metin(dil, "kitap_tarama_sorun_yok")),
                        _ui_metin(dil, "kitap_tarama_tavsiye").format(
                            tavsiye=rapor.advice),
                        _ui_metin(dil, "kitap_tarama_devam_sorusu"),
                    ])
                    if not messagebox.askyesno(
                            _ui_metin(dil, "kitap_tarama_baslik"), mesaj,
                            parent=win):
                        return
                win._kitap_aktif = {"yol": yol, "pkey": pkey,
                                    "model": model, "anahtar": anahtar}
                win._kitap_calisiyor = True
                win._kitap_son_cikti = None
                durdur = threading.Event()
                win._kitap_stop = durdur
                win._kitap_pause = None
                baslat_btn.configure(state="disabled")
                duraklat_btn.configure(state="disabled")
                iptal_btn.configure(state="normal")
                disa_btn.configure(state="disabled")
                ikidilli_btn.configure(state="disabled")
                onizle_btn.configure(state="disabled")
                ilerleme.set(0)
                durum_lbl.configure(text=_ui_metin(dil, "kitap_ocr_ilerleme").format(
                    tamam=0, toplam=len(taranmis)))
                kuyruk = win._kitap_kuyruk

                def _ocr_isci() -> None:
                    try:
                        metin, ocr_rap = _tarama_kalitesi.ocr_ve_metin_birlestir(
                            yol, sayfa_metinleri, taranmis,
                            progress=lambda t, top: kuyruk.put(
                                {"tip": "ocr_ilerleme", "tamam": t, "toplam": top}),
                            iptal=durdur.is_set)
                        kuyruk.put({"tip": "ocr_bitti", "metin": metin,
                                    "rapor": ocr_rap,
                                    "durduruldu": durdur.is_set()})
                    except Exception as exc:
                        kuyruk.put({"tip": "ocr_bitti",
                                    "hata": f"{type(exc).__name__}: {exc}"})

                threading.Thread(target=_ocr_isci, name="kitap_ocr",
                                 daemon=True).start()
                win.after(120, _pompa)
                return
            metin = "\n\n".join(p.strip() for p in sayfa_metinleri if p.strip())
            if not metin:
                messagebox.showerror(_ui_metin(dil, "kitap_cevir_baslik"),
                                     _ui_metin(dil, "kitap_metin_yok"), parent=win)
                return
        else:
            try:
                metin = _dosya_metni(yol)
            except Exception as exc:
                messagebox.showerror(
                    _ui_metin(dil, "kitap_cevir_baslik"),
                    _ui_metin(dil, "kitap_okunamadi").format(hata=exc), parent=win)
                return
            if not metin:
                messagebox.showerror(_ui_metin(dil, "kitap_cevir_baslik"),
                                     _ui_metin(dil, "kitap_metin_yok"), parent=win)
                return
        _ceviri_baslat(metin, yol, pkey, model, anahtar)

    def _duraklat() -> None:
        if not win._kitap_calisiyor or win._kitap_pause is None:
            return
        if win._kitap_pause.is_set():
            win._kitap_pause.clear()
            duraklat_btn.configure(text=_ui_metin(dil, "kitap_duraklat"))
        else:
            win._kitap_pause.set()
            duraklat_btn.configure(text=_ui_metin(dil, "kitap_devam"))

    def _iptal() -> None:
        if win._kitap_stop is not None:
            win._kitap_stop.set()
            iptal_btn.configure(state="disabled")

    def _kaydet_hedef(hedef_yol: str, yazici) -> None:
        try:
            yazici(hedef_yol)
        except Exception as exc:
            messagebox.showerror(
                _ui_metin(dil, "kitap_kaydet_baslik"),
                _ui_metin(dil, "kitap_kaydet_hata").format(hata=exc), parent=win)
            return
        durum_lbl.configure(text=_ui_metin(dil, "kitap_kaydedildi").format(
            yol=hedef_yol))

    def _disa_aktar() -> None:
        cikti = win._kitap_son_cikti
        if not cikti:
            return
        hedef_yol = filedialog.asksaveasfilename(
            parent=win, title=_ui_metin(dil, "kitap_kaydet_baslik"),
            initialfile=f"{Path(dosya_var.get()).stem or 'kitap'}-ceviri.md",
            defaultextension=".md",
            filetypes=[
                (_ui_metin(dil, "kitap_kaydet_md"), "*.md"),
                (_ui_metin(dil, "kitap_kaydet_txt"), "*.txt"),
                (_ui_metin(dil, "kitap_kaydet_docx"), "*.docx"),
                (_ui_metin(dil, "kitap_kaydet_epub"), "*.epub"),
            ])
        if not hedef_yol:
            return

        def _yaz(hedef: str) -> None:
            alt = hedef.lower()
            if alt.endswith(".docx"):
                _kitap_cevirisi.docx_yaz(win._kitap_job_dir, hedef)
            elif alt.endswith(".epub"):
                _kitap_cevirisi.epub_yaz(win._kitap_job_dir, hedef)
            else:
                kaynak_yol = cikti["txt"] if alt.endswith(".txt") else cikti["md"]
                Path(hedef).write_text(
                    Path(kaynak_yol).read_text(encoding="utf-8"), encoding="utf-8")

        _kaydet_hedef(hedef_yol, _yaz)

    def _ikidilli_aktar() -> None:
        cikti = win._kitap_son_cikti
        if not cikti:
            return
        hedef_yol = filedialog.asksaveasfilename(
            parent=win, title=_ui_metin(dil, "kitap_kaydet_baslik"),
            initialfile=f"{Path(dosya_var.get()).stem or 'kitap'}-iki-dilli.md",
            defaultextension=".md",
            filetypes=[(_ui_metin(dil, "kitap_kaydet_ikidilli"), "*.md")])
        if not hedef_yol:
            return
        _kaydet_hedef(hedef_yol, lambda hedef: Path(hedef).write_text(
            Path(cikti["bilingual"]).read_text(encoding="utf-8"),
            encoding="utf-8"))

    def _terim_cikar() -> None:
        yol = dosya_var.get().strip()
        if not yol or not Path(yol).is_file():
            messagebox.showerror(_ui_metin(dil, "kitap_cevir_baslik"),
                                 _ui_metin(dil, "kitap_terim_dosya_yok"),
                                 parent=win)
            return
        try:
            if Path(yol).suffix.lower() == ".pdf":
                _, sayfa_metinleri, taranmis = _tarama_kalitesi.pdf_sayfa_dokumu(
                    yol)
                metin = "\n\n".join(p.strip() for p in sayfa_metinleri
                                      if p.strip())
                if not metin and taranmis:
                    messagebox.showinfo(
                        _ui_metin(dil, "kitap_terim_aday_baslik"),
                        _ui_metin(dil, "kitap_terim_taranmis_uyari"), parent=win)
                    return
            else:
                metin = _dosya_metni(yol)
        except Exception as exc:
            messagebox.showerror(
                _ui_metin(dil, "kitap_terim_aday_baslik"),
                _ui_metin(dil, "kitap_terim_okunamadi").format(hata=exc),
                parent=win)
            return
        adaylar = _kitap_cevirisi.terim_adaylari(metin, max_aday=40)
        if not adaylar:
            messagebox.showinfo(_ui_metin(dil, "kitap_terim_aday_baslik"),
                                _ui_metin(dil, "kitap_terim_bulunamadi"),
                                parent=win)
            return
        t_win = ctk.CTkToplevel(win)
        t_win.title(_ui_metin(dil, "kitap_terim_aday_baslik"))
        t_win.geometry("760x580")
        t_win.configure(fg_color=C["surface"])
        try:
            t_win.after(150, lambda: self._safe_grab(t_win))
        except Exception:
            pass  # pencere kapanmışsa odak alma zararsız
        ctk.CTkLabel(t_win, text=_ui_metin(dil, "kitap_terim_aday_baslik"),
                     font=ctk.CTkFont(size=15, weight="bold")
                     ).pack(anchor="w", padx=14, pady=(12, 2))
        ctk.CTkLabel(t_win, text=_ui_metin(dil, "kitap_terim_aday_aciklama"),
                     text_color=C["dim"], justify="left", wraplength=720
                     ).pack(fill="x", padx=14, pady=(0, 8))
        liste = ctk.CTkScrollableFrame(t_win, fg_color="transparent")
        liste.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        tur_adlari = {
            "özel ad": _ui_metin(dil, "kitap_terim_tur_ozel"),
            "kısaltma": _ui_metin(dil, "kitap_terim_tur_kisaltma"),
            "terim": _ui_metin(dil, "kitap_terim_tur_terim"),
        }
        satirlar = []
        for aday in adaylar:
            satir = ctk.CTkFrame(liste, fg_color="transparent")
            satir.pack(fill="x", pady=2)
            sec = ctk.BooleanVar(value=False)
            ctk.CTkCheckBox(satir, text="", variable=sec, width=24
                            ).pack(side="left")
            ctk.CTkLabel(
                satir,
                text=(f"{aday['terim']} ({tur_adlari.get(aday['tur'], aday['tur'])}, "
                      + _ui_metin(dil, "kitap_terim_sayi").format(
                          sayi=aday["sayi"]) + ")"),
                anchor="w", width=380).pack(side="left", padx=(4, 6))
            hedef_kutu = ctk.CTkEntry(
                satir, height=28,
                placeholder_text=_ui_metin(dil, "kitap_terim_hedef"))
            hedef_kutu.pack(side="left", fill="x", expand=True)
            satirlar.append((sec, aday["terim"], hedef_kutu))

        def _terimleri_ekle() -> None:
            mevcut = _kitap_cevirisi.parse_glossary(
                sozluk_box.get("1.0", "end"))
            var_olan = {_kitap_cevirisi.tr_kucuk(k) for k in mevcut}
            eklenecek = []
            for sec, terim, hedef_kutu in satirlar:
                if not sec.get():
                    continue
                hedef = hedef_kutu.get().strip()
                if not hedef:
                    continue
                anahtar = _kitap_cevirisi.tr_kucuk(terim)
                if anahtar in var_olan:
                    continue
                eklenecek.append(f"{terim} = {hedef}")
                var_olan.add(anahtar)
            if not eklenecek:
                messagebox.showinfo(
                    _ui_metin(dil, "kitap_terim_aday_baslik"),
                    _ui_metin(dil, "kitap_terim_secim_yok"), parent=t_win)
                return
            onceki = sozluk_box.get("1.0", "end").rstrip()
            sozluk_box.insert(
                "end", ("\n" if onceki else "") + "\n".join(eklenecek) + "\n")
            durum_lbl.configure(text=_ui_metin(
                dil, "kitap_terim_eklendi").format(sayi=len(eklenecek)))
            t_win.destroy()

        alt = ctk.CTkFrame(t_win, fg_color="transparent")
        alt.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkButton(alt, text=_ui_metin(dil, "kitap_terim_ekle"),
                      command=_terimleri_ekle).pack(side="right")
        ctk.CTkButton(alt, text=_ui_metin(dil, "kapat"), width=80,
                      fg_color=C["surface2"], hover_color=C["surface3"],
                      command=t_win.destroy).pack(side="right", padx=(0, 6))

    def _onizle() -> None:
        if win._kitap_job_dir is not None:
            self._kitap_onizleme_penceresi(win._kitap_job_dir)

    def _canli_test() -> None:
        if win._kitap_calisiyor:
            messagebox.showinfo(_ui_metin(dil, "kitap_cevir_baslik"),
                                _ui_metin(dil, "kitap_canli_test_kapali"),
                                parent=win)
            return
        pkey = etiket_to_key.get(saglayici_var.get(), self.provider)
        model = model_var.get().strip()
        anahtar = _load_api_key_secure(pkey, self._settings)
        if not anahtar:
            messagebox.showerror(
                _ui_metin(dil, "kitap_cevir_baslik"),
                _ui_metin(dil, "kitap_anahtar_yok").format(
                    etiket=PROVIDERS[pkey]["label"]), parent=win)
            return
        if not _kvkk_kapisi(pkey, ""):
            return
        win._kitap_aktif = {"pkey": pkey, "model": model}
        kaynak_gosterim = kaynak_var.get()
        kaynak_dil = ("auto" if kaynak_gosterim == dil_auto
                      else dil_haritasi.get(kaynak_gosterim, "auto"))
        hedef_dil = dil_haritasi.get(hedef_var.get(), "Turkish")
        sistem = _kitap_cevirisi.build_system_prompt(
            kaynak_dil, hedef_dil, {}, "")
        mesajlar = [{"role": "user", "content": "Hello world. This is a short test."}]

        def _sonuc(ceviri: str, hata: str, sure: float) -> None:
            try:
                if not win.winfo_exists():
                    return
            except Exception:
                return
            canli_btn.configure(state="normal")
            if hata:
                metin_hata = _ui_metin(dil, "kitap_canli_test_hata").format(
                    hata=_saglayici_hata_metni(hata))
                durum_lbl.configure(text=metin_hata)
                log_box.insert("end", metin_hata + "\n")
            else:
                metin_ok = _ui_metin(dil, "kitap_canli_test_sonuc").format(
                    sure=sure, ceviri=ceviri.strip())
                durum_lbl.configure(text=metin_ok)
                log_box.insert("end", metin_ok + "\n")
            log_box.see("end")

        def _isci() -> None:
            bas = time.monotonic()
            try:
                ceviri = call_api(pkey, anahtar, model, mesajlar, sistem, 256)
                self._iscten_after(0, _sonuc, ceviri, "", time.monotonic() - bas)
            except Exception as exc:
                self._iscten_after(0, _sonuc, "",
                                   f"{type(exc).__name__}: {exc}",
                                   time.monotonic() - bas)

        canli_btn.configure(state="disabled")
        durum_lbl.configure(text=_ui_metin(dil, "kitap_canli_test_basliyor"))
        threading.Thread(target=_isci, name="kitap_canli_test", daemon=True).start()

    def _kapat() -> None:
        if win._kitap_calisiyor and not messagebox.askyesno(
                _ui_metin(dil, "kitap_cevir_baslik"),
                _ui_metin(dil, "kitap_kapatma_sorusu"), parent=win):
            return
        if win._kitap_stop is not None:
            win._kitap_stop.set()
        win.destroy()

    baslat_btn.configure(command=_baslat)
    duraklat_btn.configure(command=_duraklat)
    iptal_btn.configure(command=_iptal)
    disa_btn.configure(command=_disa_aktar)
    ikidilli_btn.configure(command=_ikidilli_aktar)
    onizle_btn.configure(command=_onizle)
    canli_btn.configure(command=_canli_test)
    terim_btn.configure(command=_terim_cikar)
    _kapat_btn_grid.configure(command=_kapat)
    win.protocol("WM_DELETE_WINDOW", _kapat)
    win._kitap_dosya_var = dosya_var
    win._kitap_baslat_btn = baslat_btn
    win._kitap_duraklat_btn = duraklat_btn
    win._kitap_iptal_btn = iptal_btn
    win._kitap_durum_lbl = durum_lbl
    win._kitap_ilerleme = ilerleme
    return win

def kitap_onizleme_penceresi(self, job_dir):
    """Tamamlanan/kısmi çeviri parçalarını kaynakla yan yana gösterir."""
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    messagebox = _uygulama.messagebox
    dil = _ui_dili()
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(dil, "kitap_onizle_baslik"))
    win.geometry("980x640")
    win.configure(fg_color=C["surface"])
    try:
        win.after(150, lambda: self._safe_grab(win))
    except Exception:
        pass  # pencere kapanmışsa odak alma zararsız
    try:
        proje, parcalar = _kitap_cevirisi.isi_yukle(job_dir)
    except Exception as exc:
        messagebox.showerror(
            _ui_metin(dil, "kitap_onizle_baslik"),
            _ui_metin(dil, "kitap_onizle_hata").format(hata=exc), parent=win)
        win.destroy()
        return win
    if not parcalar:
        ctk.CTkLabel(win, text=_ui_metin(dil, "kitap_parca_yok")).pack(pady=40)
        return win
    bar = ctk.CTkFrame(win, fg_color="transparent")
    bar.pack(fill="x", padx=12, pady=(10, 4))
    ctk.CTkButton(bar, text=_ui_metin(dil, "kapat"), width=70, height=28,
                  fg_color="transparent", hover_color=C["surface3"],
                  text_color=C["muted"], command=win.destroy).pack(side="right")
    onceki_btn = ctk.CTkButton(bar, text=_ui_metin(dil, "kitap_onceki"),
                               width=88, height=28, fg_color=C["surface2"],
                               hover_color=C["surface3"])
    onceki_btn.pack(side="left")
    sonraki_btn = ctk.CTkButton(bar, text=_ui_metin(dil, "kitap_sonraki"),
                                width=88, height=28, fg_color=C["surface2"],
                                hover_color=C["surface3"])
    sonraki_btn.pack(side="left", padx=(6, 0))
    parca_lbl = ctk.CTkLabel(bar, text="", text_color=C["dim"])
    parca_lbl.pack(side="left", padx=(12, 0))
    durum_lbl = ctk.CTkLabel(bar, text="", text_color=C["dim"])
    durum_lbl.pack(side="left", padx=(12, 0))

    govde = ctk.CTkFrame(win, fg_color="transparent")
    govde.pack(fill="both", expand=True, padx=12, pady=(4, 12))
    govde.grid_columnconfigure(0, weight=1)
    govde.grid_columnconfigure(1, weight=1)
    govde.grid_rowconfigure(1, weight=1)
    ctk.CTkLabel(govde, text=_ui_metin(dil, "kitap_kaynak_kolon"),
                 text_color=C["dim"], anchor="w").grid(
        row=0, column=0, sticky="w", padx=(0, 6))
    ctk.CTkLabel(govde, text=_ui_metin(dil, "kitap_ceviri_kolon"),
                 text_color=C["dim"], anchor="w").grid(
        row=0, column=1, sticky="w", padx=(6, 0))
    kaynak_box = ctk.CTkTextbox(govde, wrap="word")
    kaynak_box.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(2, 0))
    ceviri_box = ctk.CTkTextbox(govde, wrap="word")
    ceviri_box.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(2, 0))
    sira = [0]
    durum_adlari = {"done": _ui_metin(dil, "kitap_durum_tamam"),
                    "failed": _ui_metin(dil, "kitap_durum_hata")}

    def _goster(idx: int) -> None:
        idx = max(0, min(len(parcalar) - 1, idx))
        sira[0] = idx
        parca = parcalar[idx]
        parca_lbl.configure(text=_ui_metin(dil, "kitap_parca_no").format(
            no=idx + 1, toplam=len(parcalar)))
        durum_metni = _ui_metin(dil, "kitap_parca_durum").format(
            durum=durum_adlari.get(parca.get("status"),
                                   _ui_metin(dil, "kitap_durum_bekliyor")))
        if parca.get("quality_issues"):
            durum_metni += " | " + "; ".join(map(str, parca["quality_issues"]))
        durum_lbl.configure(text=durum_metni)
        for kutu, metin in ((kaynak_box, parca.get("source", "")),
                            (ceviri_box, parca.get("translated", ""))):
            kutu.configure(state="normal")
            kutu.delete("1.0", "end")
            kutu.insert("1.0", metin or "")
            kutu.configure(state="disabled")

    onceki_btn.configure(command=lambda: _goster(sira[0] - 1))
    sonraki_btn.configure(command=lambda: _goster(sira[0] + 1))
    _goster(0)
    return win
