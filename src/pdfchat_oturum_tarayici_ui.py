"""Geçmiş oturum tarayıcısı: kayıtlı PDF oturumları ve eski dosyalar."""
from __future__ import annotations

import os
import tomllib
from datetime import datetime
from pathlib import Path

from pdfchat_oturum_meta import oturum_basligi_oku, oturum_etiketleri_oku


def open_session_browser(self):
    import pdf_chat_app_v44 as _uygulama
    ctk = _uygulama.ctk
    C = _uygulama.C
    CONFIG = _uygulama.CONFIG
    ExceptionManager = _uygulama.ExceptionManager
    SESSION_BROWSER_VISIBLE_LIMIT = _uygulama.SESSION_BROWSER_VISIBLE_LIMIT
    _legacy_session_dosyalari = _uygulama._legacy_session_dosyalari
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    messagebox = _uygulama.messagebox
    # PDF_SESSIONS_DIR'den oturum dosyalarını listele
    try:
        if not Path(CONFIG.PDF_SESSIONS_DIR).exists():
            os.makedirs(CONFIG.PDF_SESSIONS_DIR, exist_ok=True)

        pdf_files = sorted(
            [f for f in os.listdir(CONFIG.PDF_SESSIONS_DIR) if f.endswith(".toml")],
            key=lambda x: (Path(CONFIG.PDF_SESSIONS_DIR) / x).stat().st_mtime,
            reverse=True,
        )
    except OSError:
        pdf_files = []

    legacy_files = _legacy_session_dosyalari()

    def _meta_duzenle(pdf_path, session_id, baslik, etiketler):
        dlg = ctk.CTkToplevel(win)
        dlg.title(_ui_metin(_ui_dili(), "oturum_duzenle_baslik"))
        dlg.geometry("460x220")
        dlg.configure(fg_color=C["surface"])
        ctk.CTkLabel(dlg, text=_ui_metin(_ui_dili(), "oturum_basligi"),
                     anchor="w").pack(fill="x", padx=12, pady=(12, 2))
        baslik_giris = ctk.CTkEntry(dlg, height=30)
        baslik_giris.insert(0, baslik or "")
        baslik_giris.pack(fill="x", padx=12)
        ctk.CTkLabel(dlg, text=_ui_metin(_ui_dili(), "oturum_etiketleri"),
                     anchor="w").pack(fill="x", padx=12, pady=(10, 2))
        etiket_giris = ctk.CTkEntry(dlg, height=30)
        etiket_giris.insert(0, ", ".join(etiketler or ()))
        etiket_giris.pack(fill="x", padx=12)
        hata_lbl = ctk.CTkLabel(dlg, text="", text_color=C["err"], anchor="w")
        hata_lbl.pack(fill="x", padx=12, pady=(4, 0))

        def _kaydet():
            ok = _uygulama.update_pdf_session_meta(
                pdf_path, session_id, baslik=baslik_giris.get(),
                etiketler=etiket_giris.get())
            if not ok:
                hata_lbl.configure(text=_ui_metin(_ui_dili(), "oturum_meta_kaydedilemedi"))
                return
            win.destroy()
            self._open_session_browser()

        ctk.CTkButton(dlg, text=_ui_metin(_ui_dili(), "kaydet"), width=90, height=30,
                      fg_color=C["accent"], hover_color=C["accent_h"],
                      command=_kaydet).pack(anchor="e", padx=12, pady=(10, 8))

    if not pdf_files and not legacy_files:
        messagebox.showinfo(_ui_metin(_ui_dili(), "gecmis_baslik"),
                            _ui_metin(_ui_dili(), "oturum_bulunamadi"))
        return

    win = ctk.CTkToplevel(self)
    win.title(_ui_metin(_ui_dili(), "baslik_gecmis_oturumlar"))
    win.geometry("650x600")
    win.configure(fg_color=C["bg"])
    win.after(150, lambda: self._safe_grab(win))

    ctk.CTkLabel(
        win,
        text=_ui_metin(_ui_dili(), "gecmis_oturumlar_baslik"),
        font=ctk.CTkFont(size=16, weight="bold"),
        text_color=C["text"],
    ).pack(pady=(16, 8))

    ctk.CTkButton(
        win,
        text=_ui_metin(_ui_dili(), "tum_oturumlarda_ara"),
        width=170,
        height=28,
        font=ctk.CTkFont(size=11),
        fg_color=C["surface2"],
        hover_color=C["surface3"],
        command=self._open_history_search,
    ).pack(pady=(0, 6))

    # ... (kalan kod aynı kalacak şekilde devam eder)

    ctk.CTkLabel(
        win,
        text=_ui_metin(_ui_dili(), "kayitli_oturumlar"),
        font=ctk.CTkFont(size=11),
        text_color=C["dim"],
    ).pack(pady=(0, 8))

    scroll = ctk.CTkScrollableFrame(win, fg_color=C["surface"], corner_radius=10)
    scroll.pack(fill="both", expand=True, padx=16, pady=(0, 8))
    scroll.grid_columnconfigure(0, weight=1)

    row_idx = 0
    for pdf_fname in pdf_files:
        pdf_path = str(Path(CONFIG.PDF_SESSIONS_DIR) / pdf_fname)
        try:
            with open(pdf_path, "rb") as f:
                data = tomllib.load(f)
        except (OSError, tomllib.TOMLDecodeError) as e:
            ExceptionManager.handle(e, "PDF okuma")
            continue

        # PDF adını al (orijinal dosya adı)
        pdf_name = data.get("_meta", {}).get("pdf_path", pdf_fname.replace(".toml", ""))
        pdf_display_name = Path(pdf_name).name

        # Oturumları bul (session_* key'leri)
        sessions = []
        for key, messages in data.items():
            if key.startswith("session_") and isinstance(messages, list) and messages:
                session_id = key.replace("session_", "")
                msg_count = len(messages)
                user_count = sum(1 for m in messages if m.get("role") == "user")
                last_msg = messages[-1].get("content", "")[:30] if messages else ""
                session_key = f"session_{session_id}"
                sessions.append(
                    {
                        "id": session_id,
                        "msg_count": msg_count,
                        "user_count": user_count,
                        "last_msg": last_msg,
                        "messages": messages,
                        "title": oturum_basligi_oku(data, session_key),
                        "tags": oturum_etiketleri_oku(data, session_key),
                    }
                )

        if not sessions:
            continue  # Boş PDF'leri gösterme

        # PDF başlık kartı
        pdf_frame = ctk.CTkFrame(scroll, fg_color=C["surface2"], corner_radius=10)
        pdf_frame.grid(row=row_idx, column=0, sticky="ew", pady=6, padx=4)
        pdf_frame.grid_columnconfigure(0, weight=1)
        row_idx += 1

        # PDF adı ve toplam oturum
        total_sessions = len(sessions)
        total_msgs = sum(s["msg_count"] for s in sessions)

        header = ctk.CTkFrame(pdf_frame, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text=f"▤ {pdf_display_name}",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=C["text"],
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            header,
            text=_ui_metin(_ui_dili(), "oturum_mesaj_ozeti").format(
                oturum=total_sessions, mesaj=total_msgs),
            font=ctk.CTkFont(size=9),
            text_color=C["dim"],
        ).grid(row=1, column=0, sticky="w")

        # Oturum listesi
        for j, session in enumerate(sessions[:5]):  # Max 5 oturum göster
            sess_frame = ctk.CTkFrame(pdf_frame, fg_color=C["surface3"], corner_radius=6)
            sess_frame.grid(row=j + 1, column=0, sticky="ew", padx=12, pady=2)
            sess_frame.grid_columnconfigure(0, weight=1)

            # Session ID'den tarih al (YYYYmmdd_HHMMSS_xxxx)
            session_date = session["id"][:13]  # YYYYmmdd_HHMM
            formatted_date = f"{session_date[:4]}-{session_date[4:6]}-{session_date[6:8]} {session_date[9:11]}:{session_date[11:13]}"

            info_text = _ui_metin(_ui_dili(), "oturum_satiri").format(
                tarih=formatted_date, soru=session['user_count'], mesaj=session['msg_count'])
            if session.get("title"):
                info_text += f" · {session['title']}"
            if session.get("tags"):
                info_text += " · " + " ".join(f"#{e}" for e in session["tags"])

            ctk.CTkLabel(
                sess_frame, text=info_text, font=ctk.CTkFont(size=9), text_color=C["text"]
            ).pack(anchor="w", padx=8, pady=4)

            # Buton frame
            btn_frame = ctk.CTkFrame(sess_frame, fg_color="transparent")
            btn_frame.pack(anchor="e", padx=8, pady=(0, 4))

            ctk.CTkButton(
                btn_frame,
                text=_ui_metin(_ui_dili(), "duzenle"),
                width=72,
                height=24,
                font=ctk.CTkFont(size=9),
                fg_color=C["surface2"],
                hover_color=C["surface3"],
                command=lambda sid=session["id"], pdf=pdf_name, bas=session.get("title", ""),
                et=session.get("tags", ()): _meta_duzenle(pdf, sid, bas, et),
            ).pack(side="left", padx=(0, 4))

            def make_loader(sid=session["id"], pdf=pdf_name):
                return lambda: self._load_pdf_session_by_id(pdf, sid, win)

            ctk.CTkButton(
                btn_frame,
                text=_ui_metin(_ui_dili(), "yukle"),
                width=60,
                height=24,
                font=ctk.CTkFont(size=9),
                fg_color=C["accent"],
                hover_color=C["accent_h"],
                command=make_loader(),
            ).pack(side="right", padx=(4, 0))

            def make_shower(sid=session["id"], ad=pdf_display_name,
                            mesajlar=session["messages"]):
                return lambda: self._oturumu_html_goster(ad, mesajlar, sid)

            ctk.CTkButton(
                btn_frame,
                text=_ui_metin(_ui_dili(), "goster"),
                width=60,
                height=24,
                font=ctk.CTkFont(size=9),
                fg_color=C["surface2"],
                hover_color=C["surface3"],
                command=make_shower(),
            ).pack(side="right", padx=(4, 0))

        if len(sessions) > SESSION_BROWSER_VISIBLE_LIMIT:
            ctk.CTkLabel(
                pdf_frame,
                text=_ui_metin(_ui_dili(), "daha_fazla_oturum").format(
                    n=len(sessions) - SESSION_BROWSER_VISIBLE_LIMIT),
                font=ctk.CTkFont(size=9),
                text_color=C["dim"],
            ).grid(row=6, column=0, padx=12, pady=(4, 8))

    # ── Eski oturum dosyaları (aday-62: özellik-geri-geldi) ──
    if legacy_files:
        ctk.CTkLabel(
            win,
            text=_ui_metin(_ui_dili(), "eski_oturumlar"),
            font=ctk.CTkFont(size=11),
            text_color=C["dim"],
        ).pack(pady=(10, 4))

        eski_frame = ctk.CTkScrollableFrame(
            win, height=140, fg_color=C["surface"], corner_radius=10
        )
        eski_frame.pack(fill="x", padx=16, pady=(0, 6))

        for fpath in legacy_files:
            row_frame = ctk.CTkFrame(eski_frame, fg_color=C["surface3"], corner_radius=6)
            row_frame.pack(fill="x", padx=6, pady=2)
            row_frame.grid_columnconfigure(0, weight=1)

            try:
                st = Path(fpath).stat()
                etiket = (f"{Path(fpath).name} · {st.st_size / 1024:.0f} KB · "
                          f"{datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M')}")
            except OSError:
                etiket = Path(fpath).name

            ctk.CTkLabel(
                row_frame, text=etiket, font=ctk.CTkFont(size=9),
                text_color=C["text"], anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=8)

            ctk.CTkButton(
                row_frame, text=_ui_metin(_ui_dili(), "yukle"), width=60, height=24,
                font=ctk.CTkFont(size=9), fg_color=C["accent"], hover_color=C["accent_h"],
                command=lambda f=fpath: self._load_session_file(f, win),
            ).grid(row=0, column=1, padx=(4, 0))

            ctk.CTkButton(
                row_frame, text=_ui_metin(_ui_dili(), "sil"), width=60, height=24,
                font=ctk.CTkFont(size=9), fg_color="#E53935", hover_color="#C62828",
                command=lambda f=fpath, rf=row_frame: self._delete_session(f, rf),
            ).grid(row=0, column=2, padx=(4, 0))

        ctk.CTkButton(
            win, text=_ui_metin(_ui_dili(), "eski_oturumlari_sil"), width=200, height=26,
            font=ctk.CTkFont(size=10), fg_color="#E53935", hover_color="#C62828",
            command=lambda: self._delete_all_sessions(win),
        ).pack(pady=(4, 0))

    # Kapat butonu
    ctk.CTkButton(
        win,
        text=_ui_metin(_ui_dili(), "kapat"),
        width=100,
        height=32,
        fg_color=C["surface2"],
        hover_color=C["surface3"],
        command=win.destroy,
    ).pack(pady=16)
