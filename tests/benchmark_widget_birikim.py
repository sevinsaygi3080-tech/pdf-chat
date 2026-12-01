"""aday-45 S12: canlı-sohbet widget-birikimi ölçümü (xvfb altında koş).

    xvfb-run -a ../..venv/bin/python ../tests/benchmark_widget_birikim.py

Canlı yol (App._add_msg → ScrollableChatFrame.add_message) pencere-sanallaştırma-
sının (set_messages yalnız geçmiş-yüklemelerde) widget'ları tavana kadar
biriktirir; ölçüm: N ileti-mesajı ekle → widget-sayısı + tracemalloc-tepe.
"""
from __future__ import annotations

import sys
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

N = 150          # canlı mesaj sayısı (dış-rapor senaryosunun küçültülmüşü)
ILETI = ("Bu bir ölçüm cümlesidir; tablo ve kaynak satırlarıyla bir sohbet "
         "ileti bileşenini temsil eder. ")


def _kur():
    import customtkinter as ctk
    import pdf_chat_app_v44 as app
    root = ctk.CTk()
    root.withdraw()
    area = app.ScrollableChatFrame(root)
    return root, area


def _ileti_widgeti(area, app, i):
    """_add_msg'un kurduğu yapıyı birebir küçültülmüş kuran yardımcı."""
    import customtkinter as ctk
    outer = ctk.CTkFrame(area, fg_color="transparent")
    outer.grid_columnconfigure(1, weight=1)
    ctk.CTkLabel(outer, text="AI" if i % 2 else "Sen",
                 width=32, height=32, corner_radius=8).grid(row=0, column=0)
    bubble = ctk.CTkFrame(outer, border_width=1, corner_radius=12)
    bubble.grid(row=0, column=1)
    ctk.CTkLabel(bubble, text=ILETI * 3, justify="left",
                 wraplength=560).pack(padx=10, pady=8)
    alt = ctk.CTkFrame(bubble, height=20)
    alt.pack(fill="x")
    ctk.CTkLabel(alt, text=f"{i:02d}:00", font=ctk.CTkFont(size=9)).pack(side="left")
    ctk.CTkButton(alt, text="Kopyala", width=60, height=22).pack(side="right")
    area.add_message(outer, scroll=False)
    return outer


def main() -> None:
    import resource
    root, area = _kur()
    root.update_idletasks()
    rss_baslangic = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    kayit = {}
    tracemalloc.start()
    for i in range(N):
        _ileti_widgeti(area, app := sys.modules.get("pdf_chat_app_v44"), i)
        if (i + 1) % 50 == 0:
            cur, peak = tracemalloc.get_traced_memory()
            kayit[i + 1] = (len(area._msg_widgets), peak / 2**20)
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"widget sayısı (N={N}): {len(area._msg_widgets)}")
    for n, (w, mb) in kayit.items():
        print(f"  {n:3d} ileti → {w} widget, tepe {mb:.1f} MB")
    print(f"widget/ileti ≈ {len(area._msg_widgets)/N:.1f}")
    rss_son = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"toplam tepe {peak/2**20:.1f} MB; 500-ileti ekstrapolasyon ≈ "
          f"{peak/2**20 * 500/N:.0f} MB (Python-tarafı)")
    print(f"süreç RSS artışı: {rss_baslangic:.0f} → {rss_son:.0f} MB "
          f"(+{rss_son-rss_baslangic:.0f} MB; Tk C-tarafı dahil)")
    root.destroy()


if __name__ == "__main__":
    main()
