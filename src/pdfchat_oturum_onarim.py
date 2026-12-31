"""Oturum TOML doğrulama ve güvenli onarım aracı.

`--oturum-dogrula` yalnız raporlar; `--oturum-onar` güvenli düzeltmeleri
uygular ve dosyaların yedeğini `.onarim-yedek` uzantısıyla saklar. Daha yeni
şema sürümüne sahip dosyalara dokunulmaz.
"""
from __future__ import annotations

import argparse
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
    yeni_mesaj_kimligi,
)


def _mesajlari_duzelt(mesajlar: Any, sorunlar: list[str]) -> list[dict[str, Any]]:
    if not isinstance(mesajlar, list):
        sorunlar.append("oturum mesaj listesi değil")
        return []
    sonuc: list[dict[str, Any]] = []
    gorulen: set[str] = set()
    sayaclar: dict[str, int] = {}
    for sira, ham in enumerate(mesajlar):
        if not isinstance(ham, dict):
            sorunlar.append(f"mesaj #{sira} sözlük değil")
            continue
        mesaj = dict(ham)
        kimlik = mesaj.get("id")
        if not isinstance(kimlik, str) or not kimlik.strip():
            ozet = mesaj_icerik_ozeti(mesaj)
            eski_sira = sayaclar.get(ozet, 0)
            sayaclar[ozet] = eski_sira + 1
            kimlik = eski_mesaj_kimligi(mesaj, eski_sira)
            sorunlar.append(f"mesaj #{sira} kimliği eksik")
        else:
            kimlik = kimlik.strip()
            if kimlik != mesaj.get("id"):
                sorunlar.append(f"mesaj #{sira} kimliği baştaki/sondaki boşluk içeriyor")
        if kimlik in gorulen:
            yeni = yeni_mesaj_kimligi()
            sorunlar.append(f"mesaj #{sira} kimliği yineleniyor: {kimlik}")
            kimlik = yeni
        gorulen.add(kimlik)
        mesaj["id"] = kimlik
        rev = mesaj.get("rev")
        if (isinstance(rev, bool) or not isinstance(rev, int) or rev < 1):
            sorunlar.append(f"mesaj {kimlik} revizyonu geçersiz: {rev!r}")
        mesaj["rev"] = gecerli_mesaj_revizyonu(rev)
        sonuc.append(mesaj)
    return sonuc


def _mezarlari_duzelt(ham: Any, sorunlar: list[str]) -> dict[str, dict[str, int]] | None:
    if ham is None:
        return None
    if not isinstance(ham, dict):
        sorunlar.append("_tombstones sözlük değil")
        return None
    sonuc: dict[str, dict[str, int]] = {}
    for anahtar, oturum in ham.items():
        if not isinstance(anahtar, str) or not anahtar.startswith("session_"):
            sorunlar.append(f"geçersiz mezar taşı oturum anahtarı: {anahtar!r}")
            continue
        if not isinstance(oturum, dict):
            sorunlar.append(f"{anahtar} mezar taşı tablosu sözlük değil")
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
    return sonuc or None


def _dosyayi_duzelt(veri: dict[str, Any], sorunlar: list[str]) -> tuple[dict[str, Any], bool]:
    """Dosya verisini normalize eder; ikinci değer onarılabilir mi?"""
    ham_meta = veri.get("_meta")
    meta = dict(ham_meta) if isinstance(ham_meta, dict) else {}
    eski_revizyonlar = meta.get("session_revisions")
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

    oturumlar: dict[str, list[dict[str, Any]]] = {}
    for anahtar in [k for k in veri if isinstance(k, str)
                    and k.startswith("session_")]:
        oturumlar[anahtar] = _mesajlari_duzelt(veri.get(anahtar), sorunlar)

    mezarlar = _mezarlari_duzelt(veri.get("_tombstones"), sorunlar)
    if mezarlar:
        for anahtar in list(oturumlar):
            gizli = mezarlar.get(anahtar, {})
            if not gizli:
                continue
            temiz = [m for m in oturumlar[anahtar] if m["id"] not in gizli]
            if len(temiz) != len(oturumlar[anahtar]):
                sorunlar.append(
                    f"{anahtar} mezar taşıyla gölgelenen mesajlar temizlendi")
            oturumlar[anahtar] = temiz

    revizyonlar: dict[str, int] = {}
    for anahtar in set(oturumlar) | set(mezarlar or {}):
        revs = [m["rev"] for m in oturumlar.get(anahtar, [])]
        if mezarlar and anahtar in mezarlar:
            revs.extend(mezarlar[anahtar].values())
        if revs:
            revizyonlar[anahtar] = max(revs)
    meta["schema_version"] = OTURUM_SEMA_SURUMU
    meta["session_revisions"] = revizyonlar
    if eski_revizyonlar != revizyonlar:
        sorunlar.append("session_revisions eksik veya güncel değil")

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


def dosyayi_islem(yol: Path, *, onar: bool) -> tuple[bool, bool, list[str]]:
    """Dosyayı doğrular/onarır → (okundu, değişti, sorunlar)."""
    try:
        with pdf_oturum_kilidi(str(yol)):
            with open(yol, "rb") as f:
                veri = tomllib.load(f)
            if not isinstance(veri, dict):
                return False, False, [f"{yol}: TOML kökü sözlük değil"]
            sorunlar: list[str] = []
            temiz_veri, onarilabilir = _dosyayi_duzelt(veri, sorunlar)
            if not sorunlar:
                return True, False, []
            if onar and onarilabilir:
                yedek = yol.with_name(yol.name + ".onarim-yedek")
                if not yedek.exists():
                    shutil.copy2(yol, yedek)
                if not oturum_dosyasini_yaz(yol, temiz_veri):
                    return False, False, sorunlar + [f"{yol}: onarım yazılamadı"]
                return True, True, sorunlar
            return True, False, sorunlar
    except (OSError, ValueError, TypeError, UnicodeDecodeError) as exc:
        return False, False, [f"{yol}: okunamadı: {exc}"]


def calistir(dizin: Path, *, onar: bool) -> int:
    if not dizin.is_dir():
        print(f"Oturum dizini yok: {dizin}")
        return 0
    dosyalar = sorted(dizin.glob("*.toml"))
    sorunlu = 0
    onarilan = 0
    kalan = 0
    for yol in dosyalar:
        okundu, degisti, sorunlar = dosyayi_islem(yol, onar=onar)
        if not sorunlar:
            continue
        sorunlu += 1
        if degisti:
            onarilan += 1
        elif onar:
            kalan += 1
        if not okundu:
            kalan += 1
        print(f"{yol}:")
        for satir in sorunlar:
            print(f"  - {satir}")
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
