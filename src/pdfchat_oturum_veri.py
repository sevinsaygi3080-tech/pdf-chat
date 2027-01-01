"""Oturum mesajı kimlik/revizyon ve mezar taşı yardımcıları.

PDF oturum TOML dosyalarındaki mesajları çoklu örnek birleştirmesine uygun
biçimde normalize eder. Uygulama ve yedek geri yükleme aynı kuralları kullanır.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
import uuid
from datetime import datetime
from contextlib import contextmanager
from pathlib import Path
from typing import Any

try:
    import tomllib
except ImportError:  # pragma: no cover - Python < 3.11
    import tomli as tomllib  # type: ignore[no-redef]

try:
    import tomli_w
except ImportError:  # pragma: no cover - paketlenmiş ortamda bulunur
    tomli_w = None

from pdfchat_oturum_meta import oturum_meta_birlestir
from pdfchat_version import APP_VERSION


OTURUM_SEMA_SURUMU = 2
MESAJ_META_ANAHTARLARI = frozenset(("id", "rev"))
TOMBSTONE_SINIRI = 500


def mesaj_icerik_ozeti(mesaj: dict[str, Any]) -> str:
    govde = {k: v for k, v in mesaj.items() if k not in MESAJ_META_ANAHTARLARI}
    try:
        ham = json.dumps(govde, sort_keys=True, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        ham = repr(sorted(govde.items(), key=lambda kv: str(kv[0])))
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()


def eski_mesaj_kimligi(mesaj: dict[str, Any], sira: int) -> str:
    ozet = mesaj_icerik_ozeti(mesaj)
    return "msg-" + hashlib.sha256(
        f"legacy|{ozet}|{sira}".encode("utf-8")).hexdigest()[:24]


def gecerli_mesaj_revizyonu(deger: Any) -> int:
    if isinstance(deger, bool):
        return 1
    if isinstance(deger, int) and deger >= 1:
        return deger
    return 1


def mesaj_kayitlarini_hazirla(messages: Any) -> list[dict[str, Any]]:
    if not isinstance(messages, list):
        return []
    kayitlar: list[dict[str, Any]] = []
    sayaclar: dict[str, int] = {}
    for mesaj in messages:
        if not isinstance(mesaj, dict):
            continue
        kayit = dict(mesaj)
        kimlik = kayit.get("id")
        if not isinstance(kimlik, str) or not kimlik.strip():
            ozet = mesaj_icerik_ozeti(kayit)
            sira = sayaclar.get(ozet, 0)
            sayaclar[ozet] = sira + 1
            kimlik = eski_mesaj_kimligi(kayit, sira)
        else:
            kimlik = kimlik.strip()
        kayit["id"] = kimlik
        kayit["rev"] = gecerli_mesaj_revizyonu(kayit.get("rev"))
        kayitlar.append(kayit)
    return kayitlar


def oturum_mezarlarini_oku(data: dict[str, Any], session_key: str) -> dict[str, int]:
    ham = data.get("_tombstones")
    if not isinstance(ham, dict):
        return {}
    oturum = ham.get(session_key)
    if not isinstance(oturum, dict):
        return {}
    mezarlar: dict[str, int] = {}
    for kimlik, rev in oturum.items():
        if isinstance(kimlik, str) and kimlik:
            mezarlar[kimlik] = gecerli_mesaj_revizyonu(rev)
    return mezarlar


def oturum_mezarlarini_yaz(data: dict[str, Any], session_key: str,
                            mezarlar: dict[str, int]) -> None:
    tumu = data.get("_tombstones")
    if not isinstance(tumu, dict):
        tumu = {}
    if mezarlar:
        tumu[session_key] = {str(k): int(v) for k, v in mezarlar.items()}
    else:
        tumu.pop(session_key, None)
    if tumu:
        data["_tombstones"] = tumu
    else:
        data.pop("_tombstones", None)


def tombstone_digest(kimlik: str) -> str:
    return hashlib.sha256(kimlik.encode("utf-8")).hexdigest()[:16]


def oturum_tombstone_ozetlerini_oku(data: dict[str, Any],
                                     session_key: str) -> set[str]:
    ham = data.get("_tombstone_digests")
    if not isinstance(ham, dict):
        return set()
    kayitlar = ham.get(session_key)
    if not isinstance(kayitlar, list):
        return set()
    return {k for k in kayitlar if isinstance(k, str) and k}


def oturum_tombstone_ozetlerini_ekle(data: dict[str, Any], session_key: str,
                                     kimlikler) -> None:
    mevcut = oturum_tombstone_ozetlerini_oku(data, session_key)
    yeni = {tombstone_digest(str(k)) for k in kimlikler if str(k)}
    if not yeni - mevcut:
        return
    tumu = data.get("_tombstone_digests")
    if not isinstance(tumu, dict):
        tumu = {}
    sira = tumu.get(session_key)
    if not isinstance(sira, list):
        sira = []
    for ozet in sorted(yeni - mevcut):
        sira.append(ozet)
    tumu[session_key] = sira
    data["_tombstone_digests"] = tumu


def oturum_tombstone_ozetlerini_sil(data: dict[str, Any],
                                    session_key: str) -> None:
    tumu = data.get("_tombstone_digests")
    if not isinstance(tumu, dict):
        return
    tumu.pop(session_key, None)
    if tumu:
        data["_tombstone_digests"] = tumu
    else:
        data.pop("_tombstone_digests", None)


def oturum_mezarlarini_sikistir(mezarlar: dict[str, int],
                                sinir: int = TOMBSTONE_SINIRI) -> dict[str, int]:
    """En yeni silme kayıtlarını koruyarak mezar taşı sayısını sınırlar."""
    if sinir <= 0:
        return {}
    if len(mezarlar) <= sinir:
        return mezarlar
    secili: list[str] = []
    for anahtar in reversed(mezarlar):
        if len(secili) == sinir:
            break
        secili.append(anahtar)
    secili.reverse()
    return {anahtar: mezarlar[anahtar] for anahtar in secili}


def oturum_mezarlarini_sikistir_ve_kaydet(
        data: dict[str, Any], session_key: str,
        mezarlar: dict[str, int],
        sinir: int = TOMBSTONE_SINIRI) -> dict[str, int]:
    korunan = oturum_mezarlarini_sikistir(mezarlar, sinir)
    if len(korunan) < len(mezarlar):
        kayip = [k for k in mezarlar if k not in korunan]
        oturum_tombstone_ozetlerini_ekle(data, session_key, kayip)
    return korunan


def oturum_mesajlarini_oku(data: dict[str, Any], session_key: str) -> list[dict[str, Any]]:
    ham = data.get(session_key)
    if not isinstance(ham, list):
        return []
    mezarlar = oturum_mezarlarini_oku(data, session_key)
    ozetler = oturum_tombstone_ozetlerini_oku(data, session_key)
    return [kayit for kayit in mesaj_kayitlarini_hazirla(ham)
            if kayit["id"] not in mezarlar
            and tombstone_digest(kayit["id"]) not in ozetler]


def yeni_mesaj_kimligi() -> str:
    return f"msg-{uuid.uuid4().hex}"


def mesaj_kimligini_ata(mesaj: Any) -> str | None:
    if not isinstance(mesaj, dict):
        return None
    kimlik = mesaj.get("id")
    if not isinstance(kimlik, str) or not kimlik.strip():
        kimlik = yeni_mesaj_kimligi()
    else:
        kimlik = kimlik.strip()
    mesaj["id"] = kimlik
    mesaj["rev"] = gecerli_mesaj_revizyonu(mesaj.get("rev"))
    return kimlik


CAKISMA_SINIRI = 20


def _mesaj_icerigi(mesaj: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in mesaj.items() if k not in MESAJ_META_ANAHTARLARI}


def oturum_cakismalarini_oku(data: dict[str, Any],
                             session_key: str) -> list[dict[str, Any]]:
    ham = data.get("_conflicts")
    if not isinstance(ham, dict):
        return []
    kayitlar = ham.get(session_key)
    if not isinstance(kayitlar, list):
        return []
    return [k for k in kayitlar if isinstance(k, dict)]


def oturum_cakismalarini_ekle(data: dict[str, Any], session_key: str,
                              cakismalar: list[dict[str, Any]]) -> None:
    if not cakismalar:
        return
    tumu = data.get("_conflicts")
    if not isinstance(tumu, dict):
        tumu = {}
    mevcut = [k for k in tumu.get(session_key, []) if isinstance(k, dict)] \
        if isinstance(tumu.get(session_key), list) else []
    mevcut.extend(cakismalar)
    tumu[session_key] = mevcut[-CAKISMA_SINIRI:]
    data["_conflicts"] = tumu


def oturum_cakismalarini_sil(data: dict[str, Any], session_key: str) -> None:
    tumu = data.get("_conflicts")
    if not isinstance(tumu, dict):
        return
    tumu.pop(session_key, None)
    if tumu:
        data["_conflicts"] = tumu
    else:
        data.pop("_conflicts", None)


def oturum_mesajlarini_birlestir(
    disk_messages: Any,
    gelen_messages: Any,
    tombstones: dict[str, int],
    deleted_ids: Any = None,
    esit_revizyon_yerel_korur: bool = False,
    cakismalar: list[dict[str, Any]] | None = None,
    silinen_ozetler: set[str] | None = None,
    idless_eslestir: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    disk = mesaj_kayitlarini_hazirla(disk_messages)
    disk_by_id = {kayit["id"]: kayit for kayit in disk}
    mezarlar = dict(tombstones)

    silinen = {str(k).strip() for k in (deleted_ids or [])
              if isinstance(k, str) and k.strip()}
    for kimlik in silinen:
        mevcut = disk_by_id.get(kimlik)
        yeni_rev = (mevcut["rev"] if mevcut else 0) + 1
        mezarlar[kimlik] = max(mezarlar.get(kimlik, 0), yeni_rev)

    gelen: list[dict[str, Any]] = []
    gorulen_kimlikler: set[str] = set()
    for ham_mesaj in gelen_messages if isinstance(gelen_messages, list) else []:
        if not isinstance(ham_mesaj, dict):
            continue
        kayit = {k: v for k, v in ham_mesaj.items()
                 if k not in MESAJ_META_ANAHTARLARI}
        ham_kimlik = ham_mesaj.get("id")
        kimlik = (ham_kimlik.strip()
                  if isinstance(ham_kimlik, str) and ham_kimlik.strip()
                  else None)
        if kimlik and kimlik in gorulen_kimlikler:
            kimlik = None
        if kimlik and (kimlik in mezarlar or (
                silinen_ozetler
                and tombstone_digest(kimlik) in silinen_ozetler)):
            continue
        if kimlik and kimlik in disk_by_id:
            eski = disk_by_id[kimlik]
            gelen_rev = gecerli_mesaj_revizyonu(ham_mesaj.get("rev"))
            if mesaj_icerik_ozeti(eski) == mesaj_icerik_ozeti(kayit):
                rev = max(eski["rev"], gelen_rev)
            elif (gelen_rev < eski["rev"] or
                  (esit_revizyon_yerel_korur and gelen_rev == eski["rev"])):
                if cakismalar is not None:
                    cakismalar.append({
                        "id": kimlik,
                        "winner": "yerel",
                        "local": {"rev": eski["rev"],
                                  **_mesaj_icerigi(eski)},
                        "incoming": {"rev": gelen_rev, **_mesaj_icerigi(kayit)},
                        "zaman": datetime.now().isoformat(timespec="seconds"),
                    })
                kayit = {k: v for k, v in eski.items()
                         if k not in MESAJ_META_ANAHTARLARI}
                ham_mesaj.clear()
                ham_mesaj.update(kayit)
                rev = max(eski["rev"] + (gelen_rev == eski["rev"]),
                          gelen_rev)
            else:
                rev = max(eski["rev"] + 1, gelen_rev)
            kayit["id"] = kimlik
            kayit["rev"] = rev
        elif kimlik:
            kayit["id"] = kimlik
            kayit["rev"] = gecerli_mesaj_revizyonu(ham_mesaj.get("rev"))
        else:
            eslesen = None
            if idless_eslestir:
                icerik = mesaj_icerik_ozeti(kayit)
                eslesen = next(
                    (eski for eski in disk
                     if eski["id"] not in gorulen_kimlikler
                     and mesaj_icerik_ozeti(eski) == icerik),
                    None)
            if eslesen is not None:
                kayit["id"] = eslesen["id"]
                kayit["rev"] = max(eslesen["rev"], 1)
            else:
                kayit["id"] = yeni_mesaj_kimligi()
                kayit["rev"] = 1
        if kayit["id"] in gorulen_kimlikler:
            continue
        gorulen_kimlikler.add(kayit["id"])
        ham_mesaj["id"] = kayit["id"]
        ham_mesaj["rev"] = kayit["rev"]
        gelen.append(kayit)

    gelen_by_id = {kayit["id"]: kayit for kayit in gelen}
    sonuc: list[dict[str, Any]] = []
    for eski in disk:
        kimlik = eski["id"]
        if kimlik in mezarlar or (
                silinen_ozetler
                and tombstone_digest(kimlik) in silinen_ozetler):
            continue
        if kimlik in gelen_by_id:
            sonuc.append(gelen_by_id[kimlik])
        else:
            sonuc.append(eski)
    disk_kimlikleri = set(disk_by_id)
    for kayit in gelen:
        if kayit["id"] not in disk_kimlikleri:
            sonuc.append(kayit)

    return mesaj_kayitlarini_hazirla(sonuc), mezarlar


def oturum_dosyasini_yaz(hedef: Path, veri: dict[str, Any]) -> bool:
    """Oturum verisini atomik ve özel izinlerle TOML'a yazar."""
    if tomli_w is None:
        return False
    hedef = Path(hedef)
    gecici = None
    fd = None
    try:
        hedef.parent.mkdir(parents=True, exist_ok=True)
        try:
            mod = hedef.stat().st_mode & 0o777
        except OSError:
            mod = 0o600
        fd, gecici = tempfile.mkstemp(
            dir=str(hedef.parent), prefix=".tmp_", suffix=".toml")
        with os.fdopen(fd, "wb") as f:
            fd = None
            tomli_w.dump(veri, f)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(gecici, mod)
        os.replace(gecici, hedef)
        gecici = None
        return True
    except OSError:
        return False
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:  # gerekçe: fd kapanış hatası temizlik akışını bozmaz
                pass
        if gecici is not None:
            try:
                os.unlink(gecici)
            except OSError:  # gerekçe: geçici dosya zaten yoksa silme hatası yok sayılır
                pass


@contextmanager
def pdf_oturum_kilidi(path: str):
    """Aynı oturum dosyasını okuyup yazan süreçleri sıraya sokar."""
    kilit_yolu = f"{Path(path).resolve()}.lock"
    Path(kilit_yolu).parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        import msvcrt
        with open(kilit_yolu, "a+b") as f:
            f.seek(0, os.SEEK_END)
            if f.tell() == 0:
                f.write(b"0")
                f.flush()
            f.seek(0)
            for _ in range(300):
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                raise OSError(f"Oturum kilidi alınamadı: {kilit_yolu}")
            try:
                yield
            finally:
                try:
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass  # kilit dosya kapanınca da bırakılır
    else:
        import fcntl
        with open(kilit_yolu, "a+b") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def oturum_dosyasini_birlestir(mevcut: Path, gelen_bayt: bytes) -> bool:
    """Yerel oturum TOML'u ile yedekteki TOML'u güvenli biçimde birleştirir.

    Mesajlar kimlik/revizyon kurallarıyla birleştirilir; silme mezar taşları
    iki taraftan da korunur. Yerel dosya bozuk/okunamazsa korunur ve
    birleştirme başarısız sayılır. Farklı doküman kimliklerine ait dosyalar
    birleştirilmeden yerel hâliyle bırakılır.
    """
    mevcut = Path(mevcut)
    if tomli_w is None:
        return False
    try:
        with pdf_oturum_kilidi(str(mevcut)):
            with open(mevcut, "rb") as f:
                disk_veri = tomllib.load(f)
            gelen_veri = tomllib.loads(gelen_bayt.decode("utf-8"))
            if not isinstance(disk_veri, dict) or not isinstance(gelen_veri, dict):
                return False
            disk_meta = disk_veri.get("_meta")
            gelen_meta = gelen_veri.get("_meta")
            disk_meta = disk_meta if isinstance(disk_meta, dict) else {}
            gelen_meta = gelen_meta if isinstance(gelen_meta, dict) else {}
            disk_doc = disk_meta.get("doc_id")
            gelen_doc = gelen_meta.get("doc_id")
            if (isinstance(disk_doc, str) and disk_doc
                    and isinstance(gelen_doc, str) and gelen_doc
                    and disk_doc != gelen_doc):
                return True

            birlesik = dict(disk_veri)
            cakisma_birlestir = {}
            for kaynak_veri in (disk_veri, gelen_veri):
                kaynak_cakisma = kaynak_veri.get("_conflicts")
                if not isinstance(kaynak_cakisma, dict):
                    continue
                for anahtar, kayitlar in kaynak_cakisma.items():
                    if not isinstance(anahtar, str) or not isinstance(kayitlar, list):
                        continue
                    cakisma_birlestir.setdefault(anahtar, []).extend(
                        k for k in kayitlar if isinstance(k, dict))
            if cakisma_birlestir:
                birlesik["_conflicts"] = {
                    k: v[-CAKISMA_SINIRI:] for k, v in cakisma_birlestir.items()}
            ozet_birlestir: dict[str, list[str]] = {}
            ozet_gorulen: dict[str, set[str]] = {}
            for kaynak_veri in (disk_veri, gelen_veri):
                kaynak_ozet = kaynak_veri.get("_tombstone_digests")
                if not isinstance(kaynak_ozet, dict):
                    continue
                for anahtar, kayitlar in kaynak_ozet.items():
                    if not isinstance(anahtar, str) or not isinstance(kayitlar, list):
                        continue
                    hedef = ozet_birlestir.setdefault(anahtar, [])
                    gorulen = ozet_gorulen.setdefault(anahtar, set())
                    for ozet in kayitlar:
                        if (isinstance(ozet, str) and ozet
                                and ozet not in gorulen):
                            gorulen.add(ozet)
                            hedef.append(ozet)
            if ozet_birlestir:
                birlesik["_tombstone_digests"] = ozet_birlestir
            anahtarlar = {
                k for k in (*disk_veri.keys(), *gelen_veri.keys())
                if isinstance(k, str) and k.startswith("session_")
            }
            for veri in (disk_veri, gelen_veri):
                tombstones = veri.get("_tombstones")
                if isinstance(tombstones, dict):
                    anahtarlar.update(
                        k for k in tombstones
                        if isinstance(k, str) and k.startswith("session_"))
            for anahtar in sorted(anahtarlar):
                yerel_mesajlar = oturum_mesajlarini_oku(disk_veri, anahtar)
                gelen_mesajlar = oturum_mesajlarini_oku(gelen_veri, anahtar)
                yerel_mezarlar = oturum_mezarlarini_oku(disk_veri, anahtar)
                gelen_mezarlar = oturum_mezarlarini_oku(gelen_veri, anahtar)
                mezarlar: dict[str, int] = {}
                for kaynak in (yerel_mezarlar, gelen_mezarlar):
                    for kimlik, rev in kaynak.items():
                        yeni = max(mezarlar.get(kimlik, 0), rev)
                        if kimlik in mezarlar and yeni != mezarlar[kimlik]:
                            mezarlar.pop(kimlik)
                        mezarlar[kimlik] = yeni
                cakismalar: list[dict[str, Any]] = []
                silinen_ozetler = (
                    oturum_tombstone_ozetlerini_oku(disk_veri, anahtar)
                    | oturum_tombstone_ozetlerini_oku(gelen_veri, anahtar))
                mesajlar, mezarlar = oturum_mesajlarini_birlestir(
                    yerel_mesajlar, gelen_mesajlar, mezarlar,
                    esit_revizyon_yerel_korur=True, cakismalar=cakismalar,
                    silinen_ozetler=silinen_ozetler,
                    idless_eslestir=True)
                if mesajlar:
                    birlesik[anahtar] = mesajlar
                else:
                    birlesik.pop(anahtar, None)
                oturum_mezarlarini_yaz(
                    birlesik, anahtar,
                    oturum_mezarlarini_sikistir_ve_kaydet(
                        birlesik, anahtar, mezarlar))
                oturum_cakismalarini_ekle(birlesik, anahtar, cakismalar)

            meta = dict(disk_meta or gelen_meta)
            for alan in ("pdf_path", "doc_id"):
                if not meta.get(alan) and gelen_meta.get(alan):
                    meta[alan] = gelen_meta[alan]
            revizyonlar = {}
            for kaynak in (disk_meta, gelen_meta):
                ham = kaynak.get("session_revisions")
                if not isinstance(ham, dict):
                    continue
                for anahtar, deger in ham.items():
                    if (isinstance(anahtar, str) and isinstance(deger, int)
                            and not isinstance(deger, bool)):
                        revizyonlar[anahtar] = max(
                            revizyonlar.get(anahtar, 0), deger)
            for anahtar in anahtarlar:
                mesajlar = birlesik.get(anahtar)
                if isinstance(mesajlar, list) and mesajlar:
                    en_yuksek = max(int(m.get("rev", 1)) for m in mesajlar
                                    if isinstance(m, dict))
                    revizyonlar[anahtar] = max(
                        revizyonlar.get(anahtar, 0), en_yuksek)
            meta["session_revisions"] = revizyonlar
            try:
                meta["schema_version"] = max(
                    int(meta.get("schema_version", 0) or 0), OTURUM_SEMA_SURUMU)
            except (TypeError, ValueError):
                meta["schema_version"] = OTURUM_SEMA_SURUMU
            meta["app_version"] = APP_VERSION
            gecerli_oturumlar = {
                k for k, v in birlesik.items()
                if isinstance(k, str) and k.startswith("session_")
                and isinstance(v, list) and v
            }
            basliklar, etiketler = oturum_meta_birlestir(
                disk_meta, gelen_meta, gecerli_oturumlar)
            if basliklar:
                meta["session_titles"] = basliklar
            else:
                meta.pop("session_titles", None)
            if etiketler:
                meta["session_tags"] = etiketler
            else:
                meta.pop("session_tags", None)
            birlesik["_meta"] = meta

            if not oturum_dosyasini_yaz(mevcut, birlesik):
                return False
    except (OSError, ValueError, TypeError, UnicodeDecodeError):
        return False
    return True
