"""Notların yerel motorla çevirisi için arka plan işçisi."""
from __future__ import annotations

import queue
import re
from datetime import datetime
from pathlib import Path


def start_not_ceviri_worker(self, doc_adi, kaynak, hedef, satirlar, *, indirilecek=None, onceki_cevrilenler=None, baslangic=0):
    """Notların YEREL Argos motoruyla çevirisi (2026-11-09 E).

    B bölümündeki işçi kuralının aynısı: iş parçacığı Tk'ye DOKUNMAZ;
    ilerleme/sonuç kuyruğa yazılır, ana iş parçacığındaki pompa tüketir.
    Paket indirmesi yalnız çağıranın aldığı açık onayla, çeviriden ÖNCE.
    Tek iş kilidi belge çevirisiyle aynı anda çalışmayı önler; iptal
    edilebilir. Çıktı iki sütunlu HTML'dir (Sayfa | Özgün | Çeviri) ve
    data/user/notlar altına yazılır.
    """
    import pdf_chat_app_v44 as _uygulama
    C = _uygulama.C
    DATA_DIR = _uygulama.DATA_DIR
    _get_spacy_nlp = _uygulama._get_spacy_nlp
    _terim_uygula = _uygulama._terim_uygula
    _terimler_oku = _uygulama._terimler_oku
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _YerelCeviri = _uygulama._YerelCeviri
    _ceviri_paket_indir = _uygulama._ceviri_paket_indir
    belge_ceviri_html_yaz = _uygulama.belge_ceviri_html_yaz
    log = _uygulama.log
    thread_tracker = _uygulama.thread_tracker
    tk = _uygulama.tk
    if getattr(self, "_ceviri_is_sahibi", None):
        return
    toplam = len(satirlar)
    self._ceviri_is_sahibi = "not"
    self._ceviri_devam = None
    self._not_ceviri_iptal = False
    self._not_ceviri_calisiyor = True
    self.send_btn.configure(state="disabled", text="\u25d1")
    baslangic_metin = _ui_metin(_ui_dili(), "notlar_ceviriliyor").format(toplam=toplam)
    self._set_status("info", baslangic_metin)
    self._ceviri_prog_goster(baslangic_metin, 0.0,
                             self._not_ceviri_iptal_et, sahip="not")
    olaylar: queue.SimpleQueue = queue.SimpleQueue()

    def finish(kind: str, notice: str, html_yolu, devam=None) -> None:
        self._not_ceviri_calisiyor = False
        if getattr(self, "_ceviri_is_sahibi", None) == "not":
            self._ceviri_is_sahibi = None
        self._ceviri_devam = devam if kind in ("iptal", "error") else None
        try:
            self._append_local_assistant_notice(notice)
        except Exception:
            log.debug("Not çevirisi bildirisi eklenemedi", exc_info=True)
        try:
            if kind == "done" and html_yolu:
                try:
                    self._belge_ceviri_penceresi(doc_adi, html_yolu)
                except Exception:
                    log.debug("Not çevirisi penceresi açılamadı", exc_info=True)
                self._set_status("ok", _ui_metin(_ui_dili(), "not_ceviri_tamam"))
            elif kind == "iptal":
                self._set_status("warn", _ui_metin(_ui_dili(), "not_ceviri_iptal"))
            else:
                self._set_status("err", _ui_metin(_ui_dili(), "not_ceviri_basarisiz"))
        finally:
            self._hide_prog()
            if not self._shutting_down:
                self.send_btn.configure(
                    state="normal", text="\u27a4", fg_color=C["accent"],
                    hover_color=C["accent_deep"], command=self._send,
                )

    def _pomba() -> None:
        try:
            while True:
                tip, veri = olaylar.get_nowait()
                if tip == "durum":
                    self._set_status("info", veri)
                elif tip == "ilerleme":
                    self._set_status("info", veri[0])
                    self._ceviri_prog_goster(veri[0], veri[1], sahip="not")
                else:  # "bitir"
                    finish(*veri)
                    return
        except queue.Empty:
            pass  # kuyruk boş = pompa normalliği
        try:
            self.after(150, _pomba)
        except (RuntimeError, tk.TclError):
            pass  # uygulama kapanıyor

    self.after(120, _pomba)

    def run() -> None:
        motor = _YerelCeviri()
        cevrilenler: list = list(onceki_cevrilenler or [])
        html_yolu = None
        try:
            try:
                for cift in (indirilecek or []):
                    olaylar.put(("durum", f"Çeviri paketi indiriliyor: {cift}..."))
                    _ceviri_paket_indir(cift)
                yol_bilgi = f"{kaynak}→{hedef}"
                _terim_sozluk = _terimler_oku(DATA_DIR)
                _t_toplam = 0
                iptal_edildi = False
                for i, (sayfa_no, metin) in enumerate(
                        satirlar[baslangic:], baslangic + 1):
                    if self._not_ceviri_iptal:
                        iptal_edildi = True
                        break
                    cevrilen, yol_bilgi = motor.cevir(
                        metin, hedef, kaynak=kaynak, spacy_nlp=_get_spacy_nlp())
                    cevrilen, _t_n = _terim_uygula(metin, cevrilen,
                                                   _terim_sozluk)
                    _t_toplam += _t_n
                    cevrilenler.append((sayfa_no, metin, cevrilen))
                    olaylar.put(("ilerleme", (
                        f"Notlar çeviriliyor: {i}/{toplam}…",
                        i / toplam if toplam else 1.0)))
                    if self._not_ceviri_iptal:
                        iptal_edildi = True
                        break
                html_yolu = None
                if cevrilenler:
                    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
                    guvenli = re.sub(r"[^\w\-]+", "_", Path(doc_adi).stem)[:40] or "notlar"
                    html_yolu = Path(DATA_DIR) / "notlar" / \
                        f"notlar-{guvenli}-{kaynak}-{hedef}-{ts}.html"
                    html_yolu.parent.mkdir(parents=True, exist_ok=True)
                    if not belge_ceviri_html_yaz(
                            f"{Path(doc_adi).stem} (notlar)", kaynak, hedef,
                            cevrilenler, html_yolu):
                        html_yolu = None
                if iptal_edildi:
                    devam = {
                        "tur": "not", "doc_adi": doc_adi,
                        "kaynak": kaynak, "hedef": hedef,
                        "satirlar": satirlar,
                        "cevrilenler": list(cevrilenler),
                        "indirilecek": list(indirilecek or []),
                    }
                    olaylar.put(("bitir", ("iptal",
                        f"⏹ Not çevirisi iptal edildi: "
                        f"{len(cevrilenler)}/{toplam} not çevrilmişti."
                        + (f"\nKısmi çıktı: {html_yolu}" if html_yolu else "")
                        + "\nDevam için: çeviriye devam et",
                        html_yolu, devam)))
                else:
                    olaylar.put(("bitir", ("done",
                        f"◉ Not çevirisi tamamlandı (yerel motor, {yol_bilgi}, "
                        f"{len(cevrilenler)} not).\nDosya: {html_yolu}"
                            + (f"\nS\u00f6zl\u00fck: {_t_toplam} terim uyguland\u0131." if _t_toplam else ""),
                        html_yolu, None)))
            except Exception as exc:
                log.warning("Not çevirisi hatası: %s", exc, exc_info=True)
                devam = {
                    "tur": "not", "doc_adi": doc_adi,
                    "kaynak": kaynak, "hedef": hedef,
                    "satirlar": satirlar,
                    "cevrilenler": list(cevrilenler),
                    "indirilecek": list(indirilecek or []),
                }
                olaylar.put(("bitir", ("error",
                    f"{type(exc).__name__}: {exc}\nDevam için: çeviriye devam et",
                    html_yolu, devam)))
        finally:
            motor.kapat()

    thread_tracker.start(target=run, name="not_ceviri_worker")
