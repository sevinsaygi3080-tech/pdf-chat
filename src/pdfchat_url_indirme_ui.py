"""URL'den PDF indirme penceresi."""
from __future__ import annotations

from pathlib import Path


def open_url_dialog(self):
    """URL'den PDF yükleme dialog'u aç."""
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    CONFIG = _uygulama.CONFIG
    DATA_DIR = _uygulama.DATA_DIR
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _guvenli_url_akisi = _uygulama._guvenli_url_akisi
    _url_indirme_hedefi = _uygulama._url_indirme_hedefi
    iscten_after = _uygulama.iscten_after
    log = _uygulama.log
    thread_tracker = _uygulama.thread_tracker
    tk = _uygulama.tk
    dialog = ctk.CTkToplevel(self)
    dialog.title(_ui_metin(_ui_dili(), "baslik_url_yukle"))
    dialog.geometry("500x200")
    dialog.configure(fg_color=C["bg"])
    dialog.transient(self)
    dialog.wait_visibility()
    dialog.grab_set()

    dialog.grid_columnconfigure(0, weight=1)
    dialog.grid_rowconfigure(0, weight=1)

    frame = ctk.CTkFrame(dialog, fg_color=C["surface"], corner_radius=12)
    frame.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)
    frame.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(
        frame,
        text="PDF URL'si girin:",
        font=ctk.CTkFont(size=12, weight="bold"),
        text_color=C["text"],
    ).grid(row=0, column=0, sticky="w", pady=(10, 5))

    url_entry = ctk.CTkEntry(
        frame,
        placeholder_text="https://example.com/document.pdf",
        fg_color=C["surface2"],
        border_color=C["border"],
        text_color=C["text"],
        placeholder_text_color=C["muted"],
        font=ctk.CTkFont("Courier", 11),
        height=36,
    )
    url_entry.grid(row=1, column=0, sticky="ew", pady=(0, 10))

    status_lbl = ctk.CTkLabel(frame, text="", font=ctk.CTkFont(size=10), text_color=C["dim"])
    status_lbl.grid(row=2, column=0, sticky="w", pady=(0, 10))

    btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
    btn_frame.grid(row=3, column=0, sticky="ew")
    btn_frame.grid_columnconfigure((0, 1), weight=1)

    def do_load() -> None:
        url = url_entry.get().strip()
        if not url:
            status_lbl.configure(text=_ui_metin(_ui_dili(), "url_bos"), text_color=C["err"])
            return

        if not url.startswith(("http://", "https://")):
            status_lbl.configure(
                text="Hata: Tam URL gerekli (https://example.com/file.pdf)", text_color=C["err"]
            )
            return

        status_lbl.configure(text=_ui_metin(_ui_dili(), "indiriliyor"), text_color=C["dim"])
        indir_btn.configure(state="disabled")
        dialog.update()

        def _durum(metin: str, renk: str) -> None:
            # aday-38: işçi thread'den UI'a yalnız iscten_after köprüsüyle.
            def _uygula() -> None:
                try:
                    status_lbl.configure(text=metin, text_color=renk)
                except Exception:
                    pass  # dialog arada kapatılmış olabilir
            iscten_after(self, 0, _uygula)

        def _isci() -> None:
            # aday-38: indirme ana thread'den çıkarıldı (30 sn donma);
            # gövde bayt-sayaçlı sınırlı (content-length başlığı yoksa bile);
            # content-type denetimli; üzerine-yazmayan _copy_file_to_user_dir.
            import tempfile
            ust_sinir = CONFIG.MAX_PDF_SIZE_MB * 2**20
            tmp_adi = None
            try:
                with _guvenli_url_akisi(url, timeout=(10, 30)) as response:  # aday-54 (A9)
                    response.raise_for_status()
                    _url_indirme_hedefi(
                        str(Path(DATA_DIR) / "pdf"), url,
                        response.headers.get("content-type", ""))
                    content_length = response.headers.get("content-length")
                    if content_length and int(content_length) > ust_sinir:
                        raise ValueError(
                            f"PDF çok büyük ({int(content_length) / 2**20:.1f}MB"
                            f" > {CONFIG.MAX_PDF_SIZE_MB}MB)")
                    with tempfile.NamedTemporaryFile(delete=False,
                                                     suffix=".pdf") as tmp:
                        tmp_adi = tmp.name
                        toplam = 0
                        for chunk in response.iter_content(chunk_size=64 * 1024):
                            if chunk:
                                toplam += len(chunk)
                                if toplam > ust_sinir:
                                    raise ValueError(
                                        f"PDF boyut sınırı aşıldı"
                                        f" (> {CONFIG.MAX_PDF_SIZE_MB}MB)")
                                tmp.write(chunk)
                hedef = _uygulama.App._copy_file_to_user_dir(tmp_adi)
                Path(tmp_adi).unlink(missing_ok=True)
                tmp_adi = None
                _durum("Başarıyla indirildi", C["green"])

                def _yukle() -> None:
                    self._loading_cancelled = False
                    thread_tracker.start(
                        target=self._load_pdfs_sequential,
                        args=([hedef],), name="url_pdf_loader")
                    try:
                        dialog.destroy()
                    except (RuntimeError, tk.TclError):
                        pass  # dialog zaten yok edilmiş olabilir (aday-83-T2)
                iscten_after(self, 0, _yukle)
            except Exception as e:
                log.exception("URL indirme hatası (%s)", url)
                if tmp_adi:
                    try:
                        Path(tmp_adi).unlink(missing_ok=True)
                    except OSError:
                        pass  # indirme-iptali temizliği; tmp zaten yok
                _durum(f"İndirme hatası: {e}", C["err"])

                def _tekrar_aktif() -> None:
                    try:
                        indir_btn.configure(state="normal")
                    except tk.TclError:
                        pass  # buton kapanmış; configure TclError normalliği (aday-83-T2)
                iscten_after(self, 0, _tekrar_aktif)

        thread_tracker.start(target=_isci, args=(), name="url_indirici")

    indir_btn = ctk.CTkButton(
        btn_frame,
        text=_ui_metin(_ui_dili(), "indir"),
        command=do_load,
        fg_color=C["accent"],
        hover_color=C["accent_h"],
        font=ctk.CTkFont(size=11, weight="bold"),
        height=32,
        corner_radius=8,
    ).grid(row=0, column=0, padx=(0, 5), sticky="ew")

    ctk.CTkButton(
        btn_frame,
        text=_ui_metin(_ui_dili(), "iptal"),
        command=dialog.destroy,
        fg_color=C["surface2"],
        hover_color=C["surface3"],
        text_color=C["dim"],
        font=ctk.CTkFont(size=11),
        height=32,
        corner_radius=8,
    ).grid(row=0, column=1, padx=(5, 0), sticky="ew")

    url_entry.focus_set()
