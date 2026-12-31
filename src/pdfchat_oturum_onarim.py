"""Oturum TOML doğrulama ve güvenli onarım aracı.

`--oturum-dogrula` yalnız raporlar; `--oturum-onar` güvenli düzeltmeleri
uygular ve dosyaların yedeğini `.onarim-yedek` uzantısıyla saklar. Daha yeni
şema sürümüne veya bozuk mezar taşı verisine sahip dosyalara dokunulmaz.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path
from typing import Any

try:
    import tomllib
except ImportError:  # pragma: no cover - Python < 3.11
    import tomli as tomllib  # type: ignore[no-redef]

from pdfchat_oturum_veri import (
    OTURUM_SEMA_SURUMU,
    eski_mesaj_kimligi,
    gecerli_mesaj_revizyonu,
    mesaj_icerik_ozeti,
    oturum_dosyasini_yaz,
    pdf_oturum_kilidi,
    tombstone_digest,
    yeni_mesaj_kimligi,
)


def _mesajlari_duzelt(mesajlar: Any, sorunlar: list[str],
                      yasak: dict[str, int] | None = None,
                      yasak_ozetler: set[str] | None = None) -> list[dict[str, Any]]:
    if not isinstance(mesajlar, list):
        sorunlar.append("oturum mesaj listesi değil")
        return []
    sonuc: list[dict[str, Any]] = []
    gorulen: set[str] = set()
    sayaclar: dict[str, int] = {}
    yasak = yasak or {}
    yasak_ozetler = yasak_ozetler or set()
    for sira, ham in enumerate(mesajlar):
        if not isinstance(ham, dict):
            sorunlar.append(f"mesaj #{sira} sözlük değil")
            continue
        mesaj = dict(ham)
        ham_kimlik = mesaj.get("id")
        kimlik = ham_kimlik.strip() if isinstance(ham_kimlik, str) else None
        if kimlik:
            if kimlik != ham_kimlik:
                sorunlar.append(
                    f"mesaj #{sira} kimliği başında/sonunda boşluk içeriyor")
        else:
            ozet = mesaj_icerik_ozeti(mesaj)
            eski_sira = sayaclar.get(ozet, 0)
            sayaclar[ozet] = eski_sira + 1
            kimlik = eski_mesaj_kimligi(mesaj, eski_sira)
            sorunlar.append(f"mesaj #{sira} kimliği eksik")
        if kimlik in yasak:
            sorunlar.append(
                f"mesaj #{sira} mezar taşıyla silinmiş: {kimlik}")
            continue
        if tombstone_digest(kimlik) in yasak_ozetler:
            sorunlar.append(
                f"mesaj #{sira} mezar taşı özetiyle silinmiş: {kimlik}")
            continue
        if kimlik in gorulen:
            yeni = yeni_mesaj_kimligi()
            sorunlar.append(f"mesaj #{sira} kimliği yineleniyor: {kimlik}")
            kimlik = yeni
        gorulen.add(kimlik)
        mesaj["id"] = kimlik
        rev = mesaj.get("rev")
        if isinstance(rev, bool) or not isinstance(rev, int) or rev < 1:
            sorunlar.append(f"mesaj {kimlik} revizyonu geçersiz: {rev!r}")
        mesaj["rev"] = gecerli_mesaj_revizyonu(rev)
        sonuc.append(mesaj)
    return sonuc


def _mezarlari_duzelt(ham: Any,
                      sorunlar: list[str]) -> tuple[dict[str, dict[str, int]] | None, bool]:
    if ham is None:
        return None, True
    if not isinstance(ham, dict):
        sorunlar.append("_tombstones sözlük değil")
        return None, False
    sonuc: dict[str, dict[str, int]] = {}
    guvenli = True
    for anahtar, oturum in ham.items():
        if not isinstance(anahtar, str) or not anahtar.startswith("session_"):
            sorunlar.append(f"geçersiz mezar taşı oturum anahtarı: {anahtar!r}")
            continue
        if not isinstance(oturum, dict):
            sorunlar.append(f"{anahtar} mezar taşı tablosu sözlük değil")
            guvenli = False
            continue
        temiz: dict[str, int] = {}
        for kimlik, rev in oturum.items():
            if not isinstance(kimlik, str) or not kimlik.strip():
                sorunlar.append(f"{anahtar} geçersiz mezar taşı kimliği: {kimlik!r}")
                continue
            kimlik = kimlik.strip()
            if isinstance(rev, bool) or not isinstance(rev, int) or rev < 1:
                sorunlar.append(f"{anahtar}/{kimlik} mezar taşı revizyonu geçersiz: {rev!r}")
            temiz[kimlik] = gecerli_mesaj_revizyonu(rev)
        if temiz:
            sonuc[anahtar] = temiz
    return sonuc or None, guvenli


def _ozetleri_duzelt(ham: Any, sorunlar: list[str]
                     ) -> tuple[dict[str, set[str]] | None, bool]:
    if ham is None:
        return None, True
    if not isinstance(ham, dict):
        sorunlar.append("_tombstone_digests sözlük değil")
        return None, False
    sonuc: dict[str, set[str]] = {}
    guvenli = True
    for anahtar, kayitlar in ham.items():
        if not isinstance(anahtar, str) or not anahtar.startswith("session_"):
            sorunlar.append(f"geçersiz mezar taşı özeti anahtarı: {anahtar!r}")
            continue
        if not isinstance(kayitlar, list):
            sorunlar.append(f"{anahtar} mezar taşı özetleri liste değil")
            guvenli = False
            continue
        temiz: set[str] = set()
        for ozet in kayitlar:
            if not isinstance(ozet, str) or not ozet:
                sorunlar.append(
                    f"{anahtar} geçersiz mezar taşı özeti: {ozet!r}")
                continue
            temiz.add(ozet)
        if temiz:
            sonuc[anahtar] = temiz
    return sonuc or None, guvenli


def _dosyayi_duzelt(veri: dict[str, Any], sorunlar: list[str],
                    uyarilar: list[str]) -> tuple[dict[str, Any], bool]:
    """Dosya verisini normalize eder; ikinci değer onarılabilir mi?"""
    ham_meta = veri.get("_meta")
    meta = dict(ham_meta) if isinstance(ham_meta, dict) else {}
    if not isinstance(ham_meta, dict):
        sorunlar.append("_meta eksik veya sözlük değil")
    sema = meta.get("schema_version")
    if isinstance(sema, bool) or not isinstance(sema, int) or sema < 1:
        sorunlar.append(f"schema_version geçersiz: {sema!r}")
        sema = 0
    if sema > OTURUM_SEMA_SURUMU:
        sorunlar.append(
            f"ileri şema sürümü desteklenmiyor ({sema} > {OTURUM_SEMA_SURUMU})")
        return veri, False
    if sema != OTURUM_SEMA_SURUMU:
        sorunlar.append(f"schema_version {sema!r} → {OTURUM_SEMA_SURUMU}")

    oturum_anahtarlari = [k for k in veri if isinstance(k, str)
                          and k.startswith("session_")]
    mezarlar, mezarlar_guvenli = _mezarlari_duzelt(
        veri.get("_tombstones"), sorunlar)
    ozetler, ozetler_guvenli = _ozetleri_duzelt(
        veri.get("_tombstone_digests"), sorunlar)
    if not mezarlar_guvenli or not ozetler_guvenli:
        return veri, False

    oturumlar: dict[str, list[dict[str, Any]]] = {}
    for anahtar in oturum_anahtarlari:
        oturumlar[anahtar] = _mesajlari_duzelt(
            veri.get(anahtar), sorunlar,
            yasak=mezarlar.get(anahtar, {}) if mezarlar else None,
            yasak_ozetler=ozetler.get(anahtar) if ozetler else None)
    for anahtar in sorted(set(mezarlar or {}) - set(oturum_anahtarlari)):
        uyarilar.append(f"{anahtar} için etkin oturum yok; mezar taşı korundu")
    ham_cakismalar = veri.get("_conflicts")
    if isinstance(ham_cakismalar, dict):
        sayi = sum(
            1 for kayitlar in ham_cakismalar.values()
            if isinstance(kayitlar, list)
            for kayit in kayitlar if isinstance(kayit, dict))
        if sayi:
            uyarilar.append(f"{sayi} kurtarılabilir oturum çakışması kaydı var")

    eski_revizyonlar = meta.get("session_revisions")
    revizyonlar: dict[str, int] = {}
    if eski_revizyonlar is not None and not isinstance(eski_revizyonlar, dict):
        sorunlar.append("session_revisions sözlük değil")
    elif isinstance(eski_revizyonlar, dict):
        for anahtar, deger in eski_revizyonlar.items():
            if (not isinstance(anahtar, str) or isinstance(deger, bool)
                    or not isinstance(deger, int) or deger < 1):
                sorunlar.append(
                    f"session_revisions/{anahtar!r} geçersiz: {deger!r}")
                continue
            revizyonlar[anahtar] = deger
    for anahtar in set(oturumlar) | set(mezarlar or {}):
        revs = [m["rev"] for m in oturumlar.get(anahtar, [])]
        ham_mesajlar = veri.get(anahtar)
        if isinstance(ham_mesajlar, list):
            revs.extend(
                gecerli_mesaj_revizyonu(m.get("rev"))
                for m in ham_mesajlar if isinstance(m, dict))
        if mezarlar and anahtar in mezarlar:
            revs.extend(mezarlar[anahtar].values())
        if revs:
            revizyonlar[anahtar] = max(
                revizyonlar.get(anahtar, 0), max(revs))
    if eski_revizyonlar != revizyonlar:
        sorunlar.append("session_revisions eksik veya güncel değil")

    meta["schema_version"] = OTURUM_SEMA_SURUMU
    meta["session_revisions"] = revizyonlar
    temiz_veri = dict(veri)
    for anahtar in [k for k in temiz_veri if isinstance(k, str)
                    and k.startswith("session_")]:
        temiz_veri.pop(anahtar)
    for anahtar, mesajlar in oturumlar.items():
        if mesajlar:
            temiz_veri[anahtar] = mesajlar
    if mezarlar:
        temiz_veri["_tombstones"] = mezarlar
    else:
        temiz_veri.pop("_tombstones", None)
    temiz_veri["_meta"] = meta
    return temiz_veri, True


def _yedekle(yol: Path) -> bool:
    yedek = yol.with_name(yol.name + ".onarim-yedek")
    if yedek.exists():
        return True
    gecici = yedek.with_name(yedek.name + ".tmp")
    try:
        shutil.copy2(yol, gecici)
        os.replace(gecici, yedek)
        return True
    except OSError:
        try:
            gecici.unlink()
        except OSError:  # gerekçe: geçici dosya temizliği; asıl hata çağırana döner
            pass
        return False


def dosyayi_islem(yol: Path, *, onar: bool
                  ) -> tuple[bool, bool, list[str], list[str]]:
    """Dosyayı doğrular/onarır → (okundu, değişti, sorunlar, uyarılar)."""
    try:
        with pdf_oturum_kilidi(str(yol)):
            with open(yol, "rb") as f:
                veri = tomllib.load(f)
            if not isinstance(veri, dict):
                return False, False, [f"{yol}: TOML kökü sözlük değil"], []
            sorunlar: list[str] = []
            uyarilar: list[str] = []
            temiz_veri, onarilabilir = _dosyayi_duzelt(veri, sorunlar, uyarilar)
            if not sorunlar:
                return True, False, [], uyarilar
            if onar and onarilabilir:
                if not _yedekle(yol):
                    return False, False, sorunlar + [
                        f"{yol}: onarım yedeği yazılamadı"], uyarilar
                if not oturum_dosyasini_yaz(yol, temiz_veri):
                    return False, False, sorunlar + [
                        f"{yol}: onarım yazılamadı"], uyarilar
                return True, True, sorunlar, uyarilar
            return True, False, sorunlar, uyarilar
    except (OSError, ValueError, TypeError, UnicodeDecodeError) as exc:
        return False, False, [f"{yol}: okunamadı: {exc}"], []


def calistir(dizin: Path, *, onar: bool) -> int:
    if not dizin.is_dir():
        print(f"Oturum dizini yok: {dizin}")
        return 0
    dosyalar = sorted(dizin.glob("*.toml"))
    sorunlu = 0
    onarilan = 0
    kalan = 0
    for yol in dosyalar:
        okundu, degisti, sorunlar, uyarilar = dosyayi_islem(yol, onar=onar)
        if sorunlar:
            sorunlu += 1
        if degisti:
            onarilan += 1
        elif onar and sorunlar:
            kalan += 1
        if not sorunlar and not uyarilar:
            continue
        print(f"{yol}:")
        for satir in sorunlar:
            print(f"  - {satir}")
        for satir in uyarilar:
            print(f"  - UYARI: {satir}")
    print(
        f"Oturum doğrulama: {len(dosyalar)} dosya, {sorunlu} sorunlu, "
        f"{onarilan} onarıldı, {kalan} çözülemedi.")
    if kalan:
        return 1
    if not onar and sorunlu:
        return 1
    return 0


def main(argv: list[str] | None = None, *,
         varsayilan_dizin: str | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pdf_chat_app")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--oturum-dogrula", action="store_true")
    g.add_argument("--oturum-onar", action="store_true")
    ap.add_argument("--oturum-dizini")
    a = ap.parse_args(argv)
    dizin = Path(a.oturum_dizini or varsayilan_dizin or ".")
    return calistir(dizin, onar=bool(a.oturum_onar))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main(sys.argv[1:]))
