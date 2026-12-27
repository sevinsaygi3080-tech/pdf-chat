"""Belge geneli yerel çeviri için arka plan işçisi."""
from __future__ import annotations

import queue
import re
from datetime import datetime
from pathlib import Path


def start_belge_ceviri_worker(self, kaynak, hedef, hedef_adi, sayfa_metinleri,
                             *, indirilecek=None, onceki_satirlar=None, baslangic=0):
    """T\u00fcm belgeyi YEREL Argos motoruyla sayfa sayfa \u00e7evirir (2026-11-09 B).

    \u0130lerleme durum \u00e7ubu\u011funda ('Belge \u00e7eviriliyor: sayfa i/N...'); sayfalar
    aras\u0131nda 'belge \u00e7evirisini iptal et' ile durdurulabilir \u2014 k\u0131smi sonu\u00e7
    HTML'e yaz\u0131l\u0131r. \u00c7\u0131kt\u0131 iki s\u00fctunlu (\u00d6zg\u00fcn | \u00c7eviri) HTML'dir ve uygulama
    i\u00e7i pencerede a\u00e7\u0131l\u0131r (sistem taray\u0131c\u0131s\u0131 olmadan da \u00e7al\u0131\u015f\u0131r). Paket
    indirmesi yaln\u0131z \u00e7a\u011f\u0131ran\u0131n ald\u0131\u011f\u0131 a\u00e7\u0131k onayla, \u00e7eviriden \u00d6NCE yap\u0131l\u0131r.

    \u0130\u015f par\u00e7ac\u0131\u011f\u0131 Tk'ye DOKUNMAZ: ilerleme/sonu\u00e7 bir kuyru\u011fa yaz\u0131l\u0131r;
    ana i\u015f par\u00e7ac\u0131\u011f\u0131ndaki pompa (after zamanlay\u0131c\u0131s\u0131) kuyru\u011fu bo\u015falt\u0131p
    durum/finish'i y\u00f6netir \u2014 'main thread is not in main loop' hatas\u0131n\u0131n
    k\u00f6k\u00fc budur (2026-11-09 ko\u015fum bulgusu).
    """
    import pdf_chat_app_v44 as _uygulama
    C = _uygulama.C
    CONFIG = _uygulama.CONFIG
    DATA_DIR = _uygulama.DATA_DIR
    BelgeCeviriAkisYazici = _uygulama.BelgeCeviriAkisYazici
    _belge_ceviri_klasoru = _uygulama._belge_ceviri_klasoru
    _get_spacy_nlp = _uygulama._get_spacy_nlp
    _terim_uygula = _uygulama._terim_uygula
    _terimler_oku = _uygulama._terimler_oku
    _ui_dili = _uygulama._ui_dili
    _ui_metin = _uygulama._ui_metin
    _YerelCeviri = _uygulama._YerelCeviri
    _ceviri_paket_indir = _uygulama._ceviri_paket_indir
    lock_mgr = _uygulama.lock_mgr
    log = _uygulama.log
    thread_tracker = _uygulama.thread_tracker
    tk = _uygulama.tk
    if getattr(self, "_ceviri_is_sahibi", None):
        return
    toplam = len(sayfa_metinleri)
    target_path = self.active_pdf_path
    self._ceviri_is_sahibi = "belge"
    self._ceviri_devam = None
    self._belge_ceviri_iptal = False
    self._belge_ceviri_calisiyor = True
    self.send_btn.configure(state="disabled", text="\u25d4")
    baslangic_metin = _ui_metin(_ui_dili(), "belge_ceviriliyor").format(toplam=toplam)
    self._set_status("info", baslangic_metin)
    self._ceviri_prog_goster(baslangic_metin, 0.0,
                             self._belge_ceviri_iptal_et, sahip="belge")
    olaylar: queue.SimpleQueue = queue.SimpleQueue()

    def finish(kind: str, notice: str, html_yolu, devam=None) -> None:
        self._belge_ceviri_calisiyor = False
        if getattr(self, "_ceviri_is_sahibi", None) == "belge":
            self._ceviri_is_sahibi = None
        self._ceviri_devam = devam if kind in ("iptal", "error") else None
        try:
            with lock_mgr.acquire("history"):
                history = list(self.pdf_histories.get(target_path, []))
                self._response_counter += 1
                history.append({
                    "role": "assistant", "content": notice,
                    "sources": [], "confidence": "",
                    "model": "yerel-ceviri",
                    "ts": datetime.now().strftime("%H:%M"),
                    "response_num": self._response_counter,
                })
                history = history[-CONFIG.SESSION_HISTORY_MAX:]
                if target_path:
                    self.pdf_histories[target_path] = history
                active_now = self.active_pdf_path == target_path
                if active_now:
                    self.history = list(history)
            if active_now:
                self._add_msg("assistant", notice)
            self._autosave_async()
            if kind == "done" and html_yolu:
                try:
                    self._belge_ceviri_penceresi(
                        Path(target_path).name if target_path else "belge",
                        html_yolu)
                except Exception:
                    log.debug("Belge \u00e7evirisi penceresi a\u00e7\u0131lamad\u0131", exc_info=True)
                self._set_status("ok", _ui_metin(_ui_dili(), "belge_ceviri_tamam"))
            elif kind == "iptal":
                self._set_status("warn", _ui_metin(_ui_dili(), "belge_ceviri_iptal"))
            else:
                self._set_status(
                    "err", _ui_metin(_ui_dili(), "belge_ceviri_basarisiz"))
        finally:
            self._hide_prog()
            if not self._shutting_down:
                self.send_btn.configure(
                    state="normal", text="\u27a4", fg_color=C["accent"],
                    hover_color=C["accent_deep"], command=self._send,
                )
            lock_mgr.release("send")

    def _pomba() -> None:
        # Ana i\u015f par\u00e7ac\u0131\u011f\u0131: kuyru\u011fu bo\u015falt; 'bitir' gelince finish.
        try:
            while True:
                tip, veri = olaylar.get_nowait()
                if tip == "durum":
                    self._set_status("info", veri)
                elif tip == "ilerleme":
                    self._set_status("info", veri[0])
                    self._ceviri_prog_goster(veri[0], veri[1], sahip="belge")
                else:  # "bitir"
                    kind, notice, html_yolu, devam = veri
                    finish(kind, notice, html_yolu, devam)
                    return
        except queue.Empty:
            pass  # kuyruk boş = pompa normalliği
        try:
            self.after(150, _pomba)
        except (RuntimeError, tk.TclError):
            pass  # uygulama kapan\u0131yor

    self.after(120, _pomba)


    def run() -> None:
        motor = _YerelCeviri()
        yazici = None
        html_yolu = None
        try:
            try:
                # Onaylanmış eksik paketler ÇEVİRİDEN ÖNCE indirilir
                # (aynı pinli zincir: birincil + Drive aynası, SHA-256).
                for cift in (indirilecek or []):
                    olaylar.put(("durum", f"Çeviri paketi indiriliyor: {cift}..."))
                    _ceviri_paket_indir(cift)
                # aday-41: sayfa satırları RAM'de biriktirilmez; her sayfa
                # çevrildikçe diske akış-yazılır (eski yolda tepe bellek
                # ~4× belge-metniydi: satirlar + govde + icerik).
                yazici = BelgeCeviriAkisYazici()
                for _eski in (onceki_satirlar or []):
                    yazici.satir_ekle(*_eski)
                _terim_sozluk = _terimler_oku(DATA_DIR)
                _t_toplam = 0
                yol_bilgi = f"{kaynak}→{hedef}"
                iptal_edildi = False
                for i, (sayfa_no, metin) in enumerate(
                        sayfa_metinleri[baslangic:], baslangic + 1):
                    if self._belge_ceviri_iptal:
                        iptal_edildi = True
                        break
                    cevirilen, yol_bilgi = motor.cevir(
                        metin, hedef, kaynak=kaynak, spacy_nlp=_get_spacy_nlp())
                    cevirilen, _t_n = _terim_uygula(metin, cevirilen,
                                                   _terim_sozluk)
                    _t_toplam += _t_n
                    yazici.satir_ekle(sayfa_no, metin, cevirilen)
                    olaylar.put(("ilerleme", (
                        f"Belge çeviriliyor: sayfa {i}/{toplam}...",
                        i / toplam if toplam else 1.0)))
                ts = datetime.now().strftime("%Y%m%d-%H%M%S")
                guvenli = re.sub(r"[^\w\-]+", "_",
                                 Path(target_path or "belge").stem)[:60] or "belge"
                html_yolu = _belge_ceviri_klasoru() / f"{guvenli}-{kaynak}-{hedef}-{ts}.html"
                if not yazici.bitir(
                        Path(target_path).name if target_path else "belge",
                        kaynak, hedef, html_yolu):
                    html_yolu = None
                if iptal_edildi:
                    devam = {
                        "tur": "belge", "kaynak": kaynak, "hedef": hedef,
                        "hedef_adi": hedef_adi, "target_path": target_path,
                        "sayfa_metinleri": sayfa_metinleri,
                        "html_yolu": str(html_yolu) if html_yolu else "",
                        "tamamlanan": yazici.satir_sayisi,
                        "indirilecek": list(indirilecek or []),
                    }
                    olaylar.put(("bitir", ("iptal",
                        f"\u23f9 Belge çevirisi iptal edildi: "
                        f"{yazici.satir_sayisi}/{toplam} sayfa çevrilmişti."
                        + (f"\nKısmi çıktı: {html_yolu}" if html_yolu
                           else "\nKısmi çıktı yazılamadı.")
                        + "\nDevam için: çeviriye devam et",
                        html_yolu, devam)))
                else:
                    olaylar.put(("bitir", ("done",
                        f"◉ Belge çevirisi tamamlandı (yerel motor, {yol_bilgi}, "
                        f"{toplam} sayfa).\nDosya: {html_yolu}"
                        + (f"\nSözlük: {_t_toplam} terim uygulandı." if _t_toplam else ""),
                        html_yolu, None)))
            except Exception as exc:
                log.warning("Belge çevirisi hatası: %s", exc, exc_info=True)
                if yazici is not None and yazici.satir_sayisi:
                    try:
                        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
                        guvenli = re.sub(
                            r"[^\w\-]+", "_",
                            Path(target_path or "belge").stem)[:60] or "belge"
                        html_yolu = (_belge_ceviri_klasoru()
                                     / f"{guvenli}-{kaynak}-{hedef}-{ts}.html")
                        if not yazici.bitir(
                                Path(target_path).name if target_path else "belge",
                                kaynak, hedef, html_yolu):
                            html_yolu = None
                    except Exception:
                        html_yolu = None
                if yazici is not None and html_yolu is None:
                    yazici.vazgec()
                devam = {
                    "tur": "belge", "kaynak": kaynak, "hedef": hedef,
                    "hedef_adi": hedef_adi, "target_path": target_path,
                    "sayfa_metinleri": sayfa_metinleri,
                    "html_yolu": str(html_yolu) if html_yolu else "",
                    "tamamlanan": yazici.satir_sayisi if yazici is not None else 0,
                    "indirilecek": list(indirilecek or []),
                }
                olaylar.put(("bitir", ("error",
                    f"{type(exc).__name__}: {exc}\nDevam için: çeviriye devam et",
                    html_yolu, devam)))
        finally:
            motor.kapat()

    thread_tracker.start(target=run, name="belge_ceviri_worker")
