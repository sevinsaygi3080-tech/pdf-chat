"""Sohbet geçmişini TXT, TOML, Markdown veya HTML olarak dışa aktarır."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path


def export_history(self):
    import pdf_chat_app_v44 as _uygulama
    DATA_DIR = _uygulama.DATA_DIR
    _chat_history_to_markdown = _uygulama._chat_history_to_markdown
    _notlari_oku = _uygulama._notlari_oku
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    export_chat_to_html = _uygulama.export_chat_to_html
    filedialog = _uygulama.filedialog
    lock_mgr = _uygulama.lock_mgr
    log = _uygulama.log
    messagebox = _uygulama.messagebox
    tomli_w = _uygulama.tomli_w
    with lock_mgr.acquire("history"):
        hist_snap = list(self.history)

    if not hist_snap:
        messagebox.showinfo(_ui_metin(_ui_dili(), "disa_aktar_baslik"),
                            _ui_metin(_ui_dili(), "disa_aktarilacak_yok"))
        return

    path = filedialog.asksaveasfilename(
        defaultextension=".txt",
        filetypes=[
            (_ui_metin(_ui_dili(), "dosya_turu_metin"), "*.txt"),
            ("TOML", "*.toml"),
            ("Markdown", "*.md"),
            ("HTML", "*.html"),
        ],
        initialfile=f"pdfchat_{self.session_id}",
    )
    if not path:
        return

    try:
        ext = Path(path).suffix.lower()
        with lock_mgr.acquire("pdf"):
            active = self.active_pdf_path
            pdf_info = self.pdfs.get(active, {})
            pdf_name = str(pdf_info.get("name", "") or "")
            pdf_pages = pdf_info.get("pages", 0)
            pdf_kayitlari = list(self.pdfs.items())
        notlar = []
        cok_belge = len(pdf_kayitlari) > 1
        for _yol, _bilgi in pdf_kayitlari:
            _ad = str((_bilgi or {}).get("name") or Path(_yol).name)
            for _n in _notlari_oku(
                    DATA_DIR, _ad, kimlik=self._not_kimligi(_yol)):
                if not isinstance(_n, dict):
                    continue
                if cok_belge:
                    _n["belge"] = _ad
                notlar.append(_n)

        if ext == ".toml":
            if tomli_w is None:
                log.error("tomli_w yüklü değil - TOML dışa aktarılamıyor")
                return

            # MEDIUM-4 FIX: Filter out None values before TOML serialization
            def _clean_for_toml(msg):
                return {k: v for k, v in msg.items() if v is not None}

            export_data = {
                "session_id": self.session_id,
                "exported_at": datetime.now().isoformat(),
                "provider": self.provider,
                "model": self.model_var.get(),
                "messages": [_clean_for_toml(m) for m in hist_snap],
                "notes": [_clean_for_toml(n) for n in notlar],
            }
            with open(path, "wb") as fh:
                tomli_w.dump(export_data, fh)

        elif ext == ".html":
            result = export_chat_to_html(hist_snap, path, pdf_name, notes=notlar)
            if not result:
                messagebox.showerror(_ui_metin(_ui_dili(), "hata_baslik"), _ui_metin(_ui_dili(), "html_aktarim_basarisiz"))

        elif ext == ".md":
            markdown = _chat_history_to_markdown(
                hist_snap,
                pdf_name=pdf_name,
                pdf_pages=pdf_pages,
                session_id=self.session_id,
                provider=self.provider,
                model=self.model_var.get(),
                notes=notlar,
            )
            with open(path, "w", encoding="utf-8") as fh_text:
                fh_text.write(markdown)

        else:  # .txt
            with open(path, "w", encoding="utf-8") as fh_text:
                for m in hist_snap:
                    tag = "SİZ" if m["role"] == "user" else "AI"
                    fh_text.write(f"[{tag}]\n{m['content']}\n\n")
                if notlar:
                    fh_text.write(
                        f"{_ui_metin(_ui_dili(), 'disa_aktar_notlar_baslik')}\n\n")
                    for n in notlar:
                        _ns = f"{n.get('belge')} · S.{n.get('sayfa', '?')}" if n.get("belge") else f"S.{n.get('sayfa', '?')}"
                        satir = f"[{_ns}] {n.get('metin') or ''}".rstrip()
                        if n.get("not"):
                            satir += f" — {n.get('not')}"
                        fh_text.write(satir + "\n\n")

        self._set_status("ok", _ui_metin(_ui_dili(), "disa_aktarildi").format(adi=Path(path).name))
    except (OSError, ValueError, TypeError, UnicodeError) as e:
        # OSError: dosya yazma; ValueError/TypeError: tomli_w veri;
        # UnicodeError: encoding hatası.
        log.exception("Dışa aktarma hatası: %s", e)
        messagebox.showerror(_ui_metin(_ui_dili(), "hata_baslik"), str(e))
