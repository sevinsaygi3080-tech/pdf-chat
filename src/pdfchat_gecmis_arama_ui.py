"""Geçmiş oturumlarda yerel anahtar kelime arama penceresi."""
from __future__ import annotations

from pathlib import Path


def eslesme_hedefi(eslesme):
    """Arama sonucunu yüklenecek oturum hedefiyle eşleştirir."""
    if eslesme is None:
        return None
    if eslesme.source_kind == "pdf" and eslesme.session_id:
        sid = eslesme.session_id
        if sid.startswith("session_"):
            sid = sid[len("session_"):]
        if eslesme.pdf_path:
            return ("pdf", eslesme.pdf_path, sid)
        if eslesme.file:
            return ("pdf_file", eslesme.file, sid)
    if eslesme.source_kind == "main" and eslesme.file:
        return ("main", eslesme.file, None)
    if eslesme.source_kind == "current":
        return ("current", None, None)
    return None


def secim_etiketi(sira, eslesme):
    return f"{sira}. {eslesme.label} — {eslesme.role}"


def secim_indeksi(secim):
    try:
        return int((secim or "").split(".", 1)[0]) - 1
    except ValueError:
        return -1


def open_history_search(self):
    """Kayıtlı tüm oturumlarda anahtar kelime arar (yerel, API'siz; işlik 6)."""
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "baslik_gecmis_arama"))
    win.geometry("760x540")
    win.configure(fg_color=C["bg"])
    win.after(150, lambda: self._safe_grab(win))

    bar = ctk.CTkFrame(win, fg_color="transparent")
    bar.pack(fill="x", padx=12, pady=(12, 4))
    entry = ctk.CTkEntry(
        bar, width=320, height=30,
        placeholder_text=_ui_metin(_ui_dili(), "arama_yer_tutucu"),
    )
    entry.pack(side="left", padx=(0, 8))
    status = ctk.CTkLabel(
        win, font=ctk.CTkFont(size=11), text_color=C["dim"],
        text=_ui_metin(_ui_dili(), "arama_yerel_notu"),
    )
    status.pack(anchor="w", padx=14)
    action_bar = ctk.CTkFrame(win, fg_color="transparent")
    action_bar.pack(fill="x", padx=12, pady=(4, 0))
    secim = ctk.CTkOptionMenu(
        action_bar, width=460, height=30,
        values=[_ui_metin(_ui_dili(), "sonuc_sec")],
        state="disabled",
    )
    secim.pack(side="left", padx=(0, 8))
    ac_btn = ctk.CTkButton(
        action_bar, text=_ui_metin(_ui_dili(), "sonucu_ac"),
        width=110, height=30, state="disabled",
        command=lambda: self._open_selected_history_match(secim, win),
    )
    ac_btn.pack(side="left")
    win._pdfchat_arama_secim = secim
    win._pdfchat_arama_ac = ac_btn
    report = ctk.CTkTextbox(win, wrap="word", font=ctk.CTkFont(size=12))
    report.pack(fill="both", expand=True, padx=12, pady=(6, 4))
    copy_btn = ctk.CTkButton(
        win, text=_ui_metin(_ui_dili(), "raporu_kopyala"), width=120, height=30,
        command=lambda: self._copy_history_report(report),
    )
    copy_btn.pack(anchor="e", padx=12, pady=(0, 10))
    search_btn = ctk.CTkButton(
        bar, text=_ui_metin(_ui_dili(), "ara"), width=90, height=30,
        command=lambda: self._run_history_search(entry, status, report, search_btn),
    )
    search_btn.pack(side="left")
    entry.bind("<Return>", lambda e: self._run_history_search(entry, status, report, search_btn))
    entry.focus_set()

def run_history_search(self, entry, status, report, search_btn):
    """Diyalog aramasını arka planda yürütür; sonuç raporu ana iş parçacığında basılır."""
    import pdf_chat_app_v44 as _uygulama
    C = _uygulama.C
    CONFIG = _uygulama.CONFIG
    HistorySearchResult = _uygulama.HistorySearchResult
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    lock_mgr = _uygulama.lock_mgr
    log = _uygulama.log
    search_all_history = _uygulama.search_all_history
    thread_tracker = _uygulama.thread_tracker
    try:
        if str(search_btn.cget("state")) == "disabled":
            return
    except Exception:
        pass
    keyword = entry.get().strip()
    if not keyword:
        return
    with lock_mgr.acquire("pdf", "history"):
        current = [m for m in self.history if m.get("role") in ("user", "assistant")]
    active = getattr(self, "active_pdf_path", None)
    pdf_name = Path(active).name if active else None
    search_btn.configure(state="disabled")
    status.configure(text=_ui_metin(_ui_dili(), "araniyor").format(kelime=keyword), text_color=C["dim"])

    def worker() -> None:
        try:
            result = search_all_history(
                keyword, CONFIG.SESSION_DIR, CONFIG.PDF_SESSIONS_DIR,
                current_history=current, current_pdf_name=pdf_name,
            )
        except Exception:
            log.exception("Oturum geçmişi arama hatası")
            result = HistorySearchResult(keyword=keyword)
            result.unreadable.append(("*", "arama sırasında hata; günlüğe bakın"))
        self.after(0, lambda: self._show_history_report(status, report, search_btn, result))

    thread_tracker.start(target=worker, name="history-search")

def show_history_report(self, status, report, search_btn, result):
    """Arama raporunu metin kutusuna yazar (seçilebilir ve kopyalanabilir)."""
    import pdf_chat_app_v44 as _uygulama
    C = _uygulama.C
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    format_history_report = _uygulama.format_history_report
    search_btn.configure(state="normal")
    text = format_history_report(result)
    report.delete("1.0", "end")
    report.insert("1.0", text)
    n = len(result.matches)
    try:
        win = report.winfo_toplevel()
    except Exception:
        win = None
    secim = getattr(win, "_pdfchat_arama_secim", None) if win else None
    ac_btn = getattr(win, "_pdfchat_arama_ac", None) if win else None
    if secim is not None:
        secim._pdfchat_eslesmeler = list(result.matches)
    if secim is not None and ac_btn is not None:
        if result.matches:
            etiketler = [secim_etiketi(i + 1, m)
                         for i, m in enumerate(result.matches)]
            secim.configure(values=etiketler, state="normal")
            secim.set(etiketler[0])
            ac_btn.configure(state="normal")
        else:
            bos = _ui_metin(_ui_dili(), "sonuc_sec")
            secim.configure(values=[bos], state="disabled")
            secim.set(bos)
            ac_btn.configure(state="disabled")
    extra = (_ui_metin(_ui_dili(), "dosya_okunamadi_eki").format(n=len(result.unreadable))
             if result.unreadable else "")
    status.configure(
        text=(_ui_metin(_ui_dili(), "mesaj_bulundu").format(n=n) if n
              else _ui_metin(_ui_dili(), "sonuc_yok")) + extra,
        text_color=C["green"] if n else C["err"],
    )

def copy_history_report(self, report):
    import pdf_chat_app_v44 as _uygulama
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    tk = _uygulama.tk
    try:
        text = report.get("1.0", "end-1c")
        self.clipboard_clear()
        self.clipboard_append(text)
        self._set_status("ok", _ui_metin(_ui_dili(), "arama_raporu_kopyalandi"))
    except tk.TclError:
        pass  # pano Tk kapanınca kullanılamaz; rapor zaten üretildi


def open_selected_history_match(self, secim, win):
    """Seçili arama sonucunun oturumunu açar."""
    import pdf_chat_app_v44 as _uygulama
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    matches = getattr(secim, "_pdfchat_eslesmeler", [])
    idx = secim_indeksi(secim.get())
    if idx < 0 or idx >= len(matches):
        return
    eslesme = matches[idx]
    hedef = eslesme_hedefi(eslesme)
    if hedef is None:
        return
    tur, dosya, sid = hedef
    if tur == "pdf":
        self._load_pdf_session_by_id(dosya, sid, win)
    elif tur == "pdf_file":
        pdf_yolu = None
        for yuklu in getattr(self, "pdfs", {}):
            try:
                if Path(_uygulama._get_pdf_session_path(yuklu)).resolve() == Path(dosya).resolve():
                    pdf_yolu = yuklu
                    break
            except Exception:
                continue
        if pdf_yolu is None:
            _uygulama.messagebox.showwarning(
                _ui_metin(_ui_dili(), "hata_baslik"),
                _ui_metin(_ui_dili(), "oturum_verisi_yok"))
            return
        self._load_pdf_session_by_id(pdf_yolu, sid, win)
    elif tur == "main":
        self._load_session_file(dosya, win)
    else:
        win.destroy()
        msg_idx = getattr(eslesme, "message_index", None)
        if msg_idx is not None and hasattr(self, "msg_area"):
            try:
                self.msg_area._all_messages = list(self.history)
                self.msg_area.reveal_message_index(msg_idx)
            except Exception:
                pass
        self._set_status("ok", _ui_metin(_ui_dili(), "gecerli_sohbet_sonucu"))
