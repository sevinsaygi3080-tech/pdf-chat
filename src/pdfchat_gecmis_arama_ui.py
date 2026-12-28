"""Geçmiş oturumlarda yerel anahtar kelime arama penceresi."""
from __future__ import annotations

from pathlib import Path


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
