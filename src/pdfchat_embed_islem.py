"""aday-44: FastEmbed embedding-modelini AYRI SÜREÇTE çalıştırır (Y5).

Amaç (dış-rapor §2): ONNX oturum belleği ana sürecin dışında yaşar;
boşta-unload çocuğu sonlandırır (bellek anında bırakılır, ONNX yıkım-
çökmesi sınıfı ana süreci hiç etkilemez).

Hattın şekli:
- Çocuk süreç (`kos`): stdin'den JSON-istek okur, stdout'a (os.write)
  JSON-yanıt yazar; model yüklemesi lazy; embed yanıtları 128'lik
  gruplar hâlinde base64(<f4>) akıtılır.
- Ana süreç (`SurecEmbedding`): fastembed TextEmbedding ördek-türü
  (embed üreteci + .model/.model_name); acquire_embedding havuzuna
  SharedEmbedding sarımıyla girer → kimlik dosya-özetleri + gerçek
  problar ÇOCUKTAKİ modelle doğrulanır (_embedding_identity değişmez).
- Yerleşim: SemanticIndex.__init__ + search_detailed lazy-yolu +
  _unload_semantic_model (kapat_sureci). Anahtar:
  PDFCHAT_EMBED_ISLEM=yerel → eski (süreç-içi) yol.
"""
from __future__ import annotations

import atexit
import base64
import json
import logging
import os
import subprocess
import sys
import threading
import time
import weakref
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from pdfchat_models import MODEL_NAME, fastembed_kwargs

log = logging.getLogger("pdfchat.embed_islem")

# aday-66 (dr9-S4): okuma-zaman-aşımı — büyük-batch yanıtlarını da
# karşılayacak kadar cömert; takılan-çocuk istemciyi sonsuz bloklamaz.
_OKUMA_TIMEOUT = float(os.environ.get("PDFCHAT_EMBED_OKUMA_TIMEOUT", "1800"))  # aday-67: yavaş-çocuk-headroom

# Yanıt-grubu ve istek-grubu büyüklükleri: bellek-tepe sınırlı kalır,
# arama istekleri kurulum akışının grupları ARASINDA kuyruğa girebilir.
_YANIT_GRUBU = 128
_ISTEK_GRUBU = 256


class SurecMusteriHatasi(RuntimeError):
    """Embedding süreci istemci-protokolü bozuldu/yanıt vermedi."""


_TUM_MUSTERILER: "weakref.WeakSet[SurecEmbedding]" = weakref.WeakSet()


def _varsayilan_komut(threads: int | None) -> list[str]:
    komut = [sys.executable, str(Path(__file__).resolve()),
             "--threads", str(int(threads) if threads and int(threads) > 0 else 2)]
    return komut


class SurecEmbedding:
    """Ana süreci ONNX'ten arındıran TextEmbedding yerine-geçer sınıf.

    fastembed TextEmbedding ördek-türü: .embed() üreteci, .model_name,
    .model (tokenizer/_model_dir/model_description taşıyan sığ kabuk —
    _embedding_identity dosya özetlerini ana süreçte hesaplar, probları
    çocukta çalıştırır). Model açılamazsa ŞEFFAF yerel motora düşer
    (kullanılabilirlik > saflık; düşme loglanır).
    """

    def __init__(self, threads: int | None = None, recipe_source: str = "",
                 komut: list[str] | None = None) -> None:
        self.model_name = MODEL_NAME
        self._threads = threads
        self._req_lock = threading.RLock()
        self._surec: subprocess.Popen | None = None
        self._model_shim: SimpleNamespace | None = None
        self._yerel = None
        self._komut = list(komut) if komut else _varsayilan_komut(threads)
        self._hizmette = 0  # aday-67: in-flight istek sayacı (idle-unload-guard)
        self._ham_tampon = bytearray()  # aday-75: ham-fd satır-tamponu
        _TUM_MUSTERILER.add(self)
        try:
            self._surec_ac()
        except Exception as exc:
            log.warning("Embedding süreci açılamadı (%s: %s); yerel motora düşülüyor",
                        type(exc).__name__, exc, exc_info=True)  # aday-66: traceback-koru
            self._yerel = self._yerel_motor_olustur()

    # ── süreç yaşam-döngüsü ──────────────────────────────────────────

    def _surec_ac(self) -> None:
        self._temizle_surec()
        self._surec = subprocess.Popen(
            self._komut, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=None, cwd=str(Path(__file__).resolve().parent),
            env=self._cocuk_ortami())
        self._ham_tampon = bytearray()  # aday-75: taze boru → taze tampon
        self._el_sikisi()
        bilgi = self._oku()
        if bilgi is None or not isinstance(bilgi, dict) or not bilgi.get("ok"):
            # aday-161: çocuk kendi hatasını JSON'la bildirir; eskiden
            # atılıyordu ve geriye yalnız "el sıkışması başarısız" kalıyordu.
            detay = str((bilgi or {}).get("hata") or "").strip() if isinstance(bilgi, dict) else ""
            # Çocuk sessizce öldüyse çıkış kodu izi verir (-11 = yerel çökme).
            # EOF, poll anında ölüm henüz işlenmemişse None dönebilir;
            # kısa bekleme ölümün düşmesini bekler (sinyal kodu görünür olur).
            kod = self._surec.poll() if self._surec is not None else None
            if kod is None and self._surec is not None:
                try:
                    kod = self._surec.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    kod = self._surec.poll()
            self._temizle_surec()
            if detay:
                log.warning("Embedding süreci el sıkışması başarısız: %s", detay)
                raise SurecMusteriHatasi(f"embedding süreci el sıkışması başarısız: {detay}")
            log.warning("Embedding süreci el sıkışması başarısız: yanıt yok (çıkış kodu %s)", kod)
            raise SurecMusteriHatasi(
                f"embedding süreci el sıkışması başarısız: yanıt yok (çıkış kodu {kod})")
        tokenizer_str = bilgi.get("tokenizer")
        tokenizer = None
        if tokenizer_str:
            from tokenizers import Tokenizer
            tokenizer = Tokenizer.from_str(tokenizer_str)
        self._model_shim = SimpleNamespace(
            _model_dir=Path(bilgi["model_dir"]),
            model_description=SimpleNamespace(model_file=bilgi["model_file"]),
            tokenizer=tokenizer,
        )
        log.info("Embedding süreci hazır (pid=%s)", self._surec.pid)

    def _cocuk_ortami(self) -> dict:
        """aday-161: çocuğa çökme-iz dosyası yolu ver (yoksa stderr)."""
        ortam = dict(os.environ)
        try:
            from pdf_chat_app_v44 import DATA_DIR  # tembel: ana süreçte tanımlı
            iz = Path(str(DATA_DIR)) / "logs" / "embed-crash.log"
            if iz.parent.is_dir():
                ortam.setdefault("PDFCHAT_EMBED_CRASH_LOG", str(iz))
        except Exception:
            pass  # aday-161: ana modul yoksa iz yolu verilmez; cocuk stderr kullanir
        return ortam

    def _el_sikisi(self) -> None:
        self._yaz({"op": "hello"})

    def _yaz(self, nesne: dict) -> None:
        if self._surec is None or self._surec.stdin is None:
            raise SurecMusteriHatasi("embedding süreci kapalı")
        try:
            self._surec.stdin.write((json.dumps(nesne) + "\n").encode("utf-8"))
            self._surec.stdin.flush()
        except (BrokenPipeError, OSError, ValueError) as exc:
            raise SurecMusteriHatasi(f"embedding sürecine yazılamadı: {exc}") from exc

    def _oku(self, timeout: float | None = None) -> dict | None:
        if self._surec is None or self._surec.stdout is None:
            return None
        sure = _OKUMA_TIMEOUT if timeout is None else max(0.0, float(timeout))
        # aday-75: HAM-FD satır-okuyucu. Eski yol (aday-66: select +
        # BufferedReader.readline) DESYNC ediyordu: ~260 KB'lik grup-satırı
        # okunurken readline sonraki satırı da userspace-tamponuna çekiyor,
        # sonraki select çekirdek-borusu BOŞ görüp 1800 sn bekliyordu —
        # 11./13. koşum donmaları ve tam-1800s kurbanlarının kökü (iki
        # koşumda da kurban, grup-2-okumasından TAM 1800 sn sonra).
        try:
            import select as _select
            fd = self._surec.stdout.fileno()
        except (OSError, ValueError, AttributeError):
            fd = None
        if fd is None:
            # sahte-akış (test-uyumu): fileno-yok → eski-yol
            try:
                import select as _select
                hazir, _, _ = _select.select([self._surec.stdout], [], [], sure)
            except (OSError, ValueError, AttributeError, TypeError):
                hazir = True  # sahte-akış: fileno-yok (test-uyumu)
            if not hazir:
                return self._kurban(sure)
            try:
                satir = self._surec.stdout.readline()
            except OSError:
                return None
            if not satir:
                return None
            return self._json_coz(satir)
        # gerçek-boru: ham okuma + KENDİ satır-tamponumuz (select doğru
        # katmanda; over-read desync'i kökten yok)
        son_t = time.monotonic()
        ham = self._ham_tampon
        while b"\n" not in ham:
            kalan = sure - (time.monotonic() - son_t)
            if kalan <= 0:
                return self._kurban(sure)
            try:
                hazir, _, _ = _select.select([fd], [], [], kalan)
            except OSError:
                return None
            if not hazir:
                continue  # kalan-süreyi yeniden hesapla; ≤0'da kurban
            try:
                parca = os.read(fd, 65536)
            except OSError:
                return None
            if not parca:
                return None  # EOF (eski readline-davranışı ile aynı)
            ham += parca
        nl = ham.index(b"\n")
        satir = bytes(ham[:nl])
        del ham[:nl + 1]
        return self._json_coz(satir)

    def _kurban(self, sure: float) -> None:
        """aday-67: zaman-aşımında çocuk kurban edilir (aday-75: ortak yol)."""
        log.warning("Embedding süreci %.0f sn'de yanıt vermedi; kurban ediliyor", sure)
        try:
            self._temizle_surec()
        except Exception as temizle_exc:
            log.warning("Süreç kurbanında temizlik hatası: %s", temizle_exc)
        return None

    def _json_coz(self, satir: bytes) -> dict | None:
        try:
            return json.loads(satir.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            # aday-60 (O7): bozuk/protokol-dışı yanıt — süreç kurban edilir;
            # sonraki kullanımda taze-başlatılır (eski davranış aynen).
            log.warning("Embedding süreci bozuk yanıt verdi (%s): %r",
                        type(exc).__name__, satir[:80])
            self._temizle_surec()
            return None

    def _temizle_surec(self) -> None:
        surec, self._surec = self._surec, None
        if surec is None:
            return
        try:
            if surec.stdin is not None:
                surec.stdin.close()
        except OSError:
            pass
        try:
            surec.terminate()
        except OSError:
            pass
        try:
            surec.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                surec.kill()
                surec.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                pass
        try:
            if surec.stdout is not None:
                surec.stdout.close()
        except OSError:
            pass

    def kapat_sureci(self) -> None:
        """Çocuk süreci sonlandırır — ONNX belleği anında bırakılır."""
        self._temizle_surec()

    def __del__(self) -> None:
        try:
            self.kapat_sureci()
        except Exception:
            pass

    def hizmette_mi(self) -> bool:
        """aday-67: çocuk-sürece havada istek var mı (idle-unload guard'ı)."""
        return self._hizmette > 0

    def kimlik(self, recipe_source: str = "") -> tuple[str, int]:
        """Kimliği ÇOCUKTAKİ gerçek modelle hesaplar (yerel yol ile birebir)."""
        with self._req_lock:
            self._hizmette += 1
            try:
                return self._kimlik_icerde(recipe_source)
            finally:
                self._hizmette -= 1

    def _kimlik_icerde(self, recipe_source: str = "") -> tuple[str, int]:
        with self._req_lock:
            if self._yerel is not None:
                from pdfchat_semantic_compat import _embedding_identity
                return _embedding_identity(self._yerel, recipe_source=recipe_source)
            self._yaz({"op": "identity", "recipe_source": recipe_source})
            yanit = self._oku()
            if yanit is None or not yanit.get("ok"):
                detay = (yanit or {}).get("hata", "süreç EOF/zaman-aşımı")  # aday-66
                raise SurecMusteriHatasi(f"kimlik hesaplanamadı: {detay}")
            try:
                sig, boyut = yanit["kimlik"]
            except (TypeError, ValueError, KeyError) as exc:
                # aday-66 (dr9-S4): dizi/eksik-kimlik → müşteri-hatası.
                raise SurecMusteriHatasi("kimlik yanıtı biçimi geçersiz") from exc
            if (not isinstance(sig, str) or len(sig) != 64
                    or type(boyut) is not int or not 1 <= boyut <= 65536):
                raise SurecMusteriHatasi("kimlik biçimi geçersiz")
            return sig, boyut

    # ── fastembed ördek-türü ─────────────────────────────────────────

    @property
    def model(self):
        """_embedding_identity ve tokenizer-yolunun beklediği kabuk."""
        if self._yerel is not None:
            return self._yerel.model
        return self._model_shim

    def _yerel_motor_olustur(self):
        import warnings as _fe_warn
        with _fe_warn.catch_warnings():
            _fe_warn.simplefilter("ignore", UserWarning)
            from fastembed import TextEmbedding
            return TextEmbedding(**fastembed_kwargs(threads=self._threads))

    def embed(self, documents, *args, **kwargs):
        if self._yerel is not None:
            return self._yerel.embed(documents, *args, **kwargs)
        metinler = [str(t) for t in documents]
        batch = kwargs.get("batch_size")
        if batch is None and args and isinstance(args[0], int):
            batch = args[0]
        return self._embed_akis(metinler, max(1, int(batch or 16)))

    def _embed_akis(self, metinler: list[str], batch: int):
        """İstekleri _ISTEK_GRUBU parçalara böler; yeniden-başlatma bir kez."""
        if not metinler:
            return
        self._hizmette += 1
        try:
            return self._embed_akis_icerde(metinler, batch)
        finally:
            self._hizmette -= 1

    def _embed_akis_icerde(self, metinler: list[str], batch: int):
        with self._req_lock:
            _dilim_sayisi = (len(metinler) + _ISTEK_GRUBU - 1) // _ISTEK_GRUBU
            for _dilim_no, baslangic in enumerate(range(0, len(metinler), _ISTEK_GRUBU), 1):
                dilim = metinler[baslangic:baslangic + _ISTEK_GRUBU]
                # aday-71 teşhis: 11.-koşum kanıtı — çocuk canlı-ama-sessiz
                # kaldı; dilim-başı kayıt durağı kesin gösterir.
                log.info("Embed isteği: %d metin (dilim %d/%d)",
                         len(dilim), _dilim_no, _dilim_sayisi)
                teslim = 0
                denendi_yeniden = False
                while True:
                    try:
                        for vektor in self._embed_tek(dilim, batch):
                            teslim += 1
                            yield vektor
                        break
                        # aday-74 teşhis: dilim kapanışı kesin marker
                        log.info("Embed dilim tamamlandı: %d vektör", teslim)
                        break
                    except SurecMusteriHatasi:
                        # Yarım-teslimden sonra yeniden deneme vektör
                        # TEKRARLAR — yalnız boş-elde çökmede bir kez.
                        if teslim > 0 or denendi_yeniden:
                            raise
                        denendi_yeniden = True
                        log.warning("Embedding süreci çöktü; bir kez yeniden başlatılıyor")
                        self._surec_ac()

    def _embed_tek(self, metinler: list[str], batch: int):
        self._yaz({"op": "embed", "texts": metinler, "batch": batch})
        while True:
            yanit = self._oku()
            if yanit is None:
                raise SurecMusteriHatasi("embedding süreci yanıt vermedi (EOF/zaman-aşımı)")  # aday-66
            if not yanit.get("ok"):
                raise SurecMusteriHatasi(str(yanit.get("hata", "bilinmeyen hata")))
            try:
                ham = base64.b64decode(yanit["b64"]) if yanit["b64"] else b""
            except (ValueError, TypeError) as exc:
                raise SurecMusteriHatasi("embedding yanıtı b64 bozuk") from exc
            adet = yanit.get("adet")
            boyut = yanit.get("boyut")
            # aday-73: boş-son grubu GEÇERLİDİR — dilim boyu _YANIT_GRUBU'nun
            # katına denk gelince çocukta final-tamponu boş kalır ve
            # {adet:0, boyut:0, b64:"", son:True} gönderilir. aday-60'ın sıkı
            # doğrulaması bunu reddediyordu → 256'lık her dilimde build
            # ölüyordu (12.-koşum kanıtı: "Semantik build: 256/4373" → hemen
            # "biçimi geçersiz"; tüm başarısız semantik koşumlarının kökü).
            if adet == 0:
                if (type(adet) is int and type(boyut) is int and boyut == 0
                        and bool(yanit.get("son")) and ham == b""):
                    # aday-74 teşhis: boş-son OKUNDU — dilim-kapanışı kesin
                    log.info("Embed boş-son grubu alındı; dilim bitti")
                    return  # boş-son: dilim tamam; akış bir sonraki dilime geçer
                raise SurecMusteriHatasi("embedding yanıtı biçimi geçersiz")
            # aday-66 (dr9-S4): bozuk-ama-geçerli-JSON → müşteri-hatası
            # (yoksa KeyError/ValueError restart-mantığını atlıyordu).
            if (type(adet) is not int or type(boyut) is not int
                    or adet < 0 or boyut <= 0 or boyut > 65536
                    or adet * boyut * 4 != len(ham)):
                raise SurecMusteriHatasi("embedding yanıtı biçimi geçersiz")
            vektorler = np.frombuffer(ham, dtype="<f4").reshape(adet, boyut)
            # aday-76: grup-yanıtı DEBUG'e indi (aday-71 kanıt-görevi bitti)
            log.debug("Embed yanıtı: %d vektör (son=%s)", adet, yanit.get("son"))
            for i in range(vektorler.shape[0]):
                yield vektorler[i]
            if yanit.get("son"):
                return


def kos(threads: int | None = None) -> None:
    """Çocuk-süreç gövdesi: JSON-istek döngüsü (stdout = protokol kanalı)."""
    sys.stdout = sys.stderr  # kütüphane çıktıları protokolü bozmasın
    # aday-161: yerel (native) çökme Python-log'una düşmez; iz bırak.
    # Dosya yolu ana süreçten gelir; yoksa stderr'e yazılır.
    try:
        import faulthandler
        _iz_yolu = os.environ.get("PDFCHAT_EMBED_CRASH_LOG", "").strip()
        _iz_dosya = open(_iz_yolu, "a", encoding="utf-8") if _iz_yolu else sys.stderr
        faulthandler.enable(file=_iz_dosya, all_threads=True)
    except (OSError, ValueError):
        pass  # aday-161: iz yazilamazsa cocuk yine calisir (iz istege bagli)
    model = None

    def _model():
        nonlocal model
        if model is None:
            import warnings as _fe_warn
            with _fe_warn.catch_warnings():
                _fe_warn.simplefilter("ignore", UserWarning)
                from fastembed import TextEmbedding
                model = TextEmbedding(**fastembed_kwargs(threads=threads))
        return model

    def yaz(nesne: dict) -> None:
        os.write(1, (json.dumps(nesne) + "\n").encode("utf-8"))

    def grup_yaz(vektorler: list[np.ndarray], son: bool) -> None:
        if vektorler:
            matris = np.stack(vektorler).astype("<f4", copy=False)
            yaz({"ok": True, "op": "embed", "adet": int(matris.shape[0]),
                 "boyut": int(matris.shape[1]),
                 "b64": base64.b64encode(matris.tobytes()).decode("ascii"),
                 "son": son})
        else:
            yaz({"ok": True, "op": "embed", "adet": 0, "boyut": 0, "b64": "",
                 "son": son})
        # aday-71 teşhis: grup-yazma kaydı (boru-akışı kanıtı)
        print(f"[embed-çocuk] grup yazıldı: {len(vektorler)} vektör (son={son})",
              file=sys.stderr, flush=True)

    for satir in sys.stdin.buffer:
        try:
            istek = json.loads(satir.decode("utf-8"))
            op = istek.get("op")
            if op == "hello":
                ic = _model().model
                tokenizer = getattr(ic, "tokenizer", None)
                yaz({"ok": True,
                     "model_dir": str(ic._model_dir),
                     "model_file": ic.model_description.model_file,
                     "model_name": MODEL_NAME,
                     "tokenizer": tokenizer.to_str() if tokenizer is not None else None})
            elif op == "embed":
                motor = _model()
                metinler = [str(t) for t in istek.get("texts", [])]
                batch = max(1, int(istek.get("batch") or 16))
                tampon: list[np.ndarray] = []
                _adim = 0
                _t0 = time.monotonic()
                for vektor in motor.embed(metinler, batch_size=batch):
                    _adim += 1
                    if _adim % max(64, batch) == 0 or _adim == len(metinler):
                        # aday-71 teşhis: batch-başı stderr kaydı — hangi
                        # batch'te takıldığı görünür. aday-76: 64'te bir
                        # (kanıt görevini tamamladı; gürültü 4×aşağı).
                        print(f"[embed-çocuk] batch {_adim}/{len(metinler)} "
                              f"({time.monotonic() - _t0:.1f} sn)",
                              file=sys.stderr, flush=True)
                    tampon.append(np.asarray(vektor, dtype="<f4"))
                    if len(tampon) >= _YANIT_GRUBU:
                        grup_yaz(tampon, son=False)
                        tampon = []
                grup_yaz(tampon, son=True)
            elif op == "identity":
                # Kimliği GERÇEK modelle hesapla — ana süreçteki kabuk-nesne
                # farklı type(inner) özetleyecekti (önbellek-uyumu bozulurdu).
                from pdfchat_semantic_compat import embedding_identity as _ei
                sig, boyut = _ei(_model(), recipe_source=istek.get("recipe_source", ""))
                yaz({"ok": True, "kimlik": [sig, boyut]})
            elif op == "bye":
                break
        except Exception as exc:  # tek istek hatası döngüyü öldürmez
            try:
                yaz({"ok": False, "hata": f"{type(exc).__name__}: {exc}"})
            except OSError:
                break
    try:
        sys.stdin.close()
    except Exception:
        pass


@atexit.register
def _hepsini_kapat() -> None:
    for musteri in list(_TUM_MUSTERILER):
        try:
            musteri.kapat_sureci()
        except Exception:
            pass


if __name__ == "__main__":
    _threads = None
    if "--threads" in sys.argv:
        try:
            _threads = int(sys.argv[sys.argv.index("--threads") + 1])
        except (ValueError, IndexError):
            _threads = None
    kos(_threads)
