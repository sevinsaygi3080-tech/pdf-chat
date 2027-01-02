#!/usr/bin/env python3
"""Kurulu Python ortamını veya verilen requirements dosyalarını güvenlik açığına karşı tarar.

`pip-audit` çıktısındaki açıkları OSV şiddet bilgisiyle zenginleştirir ve
HIGH/CRITICAL bulgularda CI'yı kırar. Şiddeti belirlenemeyen veya `pip-audit`
tarafından atlanan bağımlılıklar güvenli sayılmaz; tarama başarısız olur.

Kullanım:
    python3 scripts/bagimlilik_guvenlik_taramasi.py
    python3 scripts/bagimlilik_guvenlik_taramasi.py --gereksinim requirements-optional.txt
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

OSV_URL = "https://api.osv.dev/v1/vulns/"
YUKSEK = {"HIGH", "CRITICAL"}
_SIDDET_SIRASI = {
    "UNKNOWN": -1,
    "NONE": 0,
    "LOW": 1,
    "MODERATE": 2,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}
_OSV_CACHE: dict[str, str] = {}


def _puan_siddeti(puan: float, *, kritik: bool) -> str:
    if puan >= 9.0 and kritik:
        return "CRITICAL"
    if puan >= 7.0:
        return "HIGH"
    if puan >= 4.0:
        return "MODERATE"
    if puan > 0:
        return "LOW"
    return "NONE"


def _cvss_siddeti(vektor: str) -> str:
    try:
        import cvss
    except ImportError:
        return "UNKNOWN"
    try:
        if vektor.startswith("CVSS:4"):
            return _puan_siddeti(
                float(cvss.CVSS4(vektor).base_score), kritik=True)
        if vektor.startswith("CVSS:3"):
            return _puan_siddeti(
                float(cvss.CVSS3(vektor).base_score), kritik=True)
        if vektor.startswith("CVSS:2") or (
                vektor.startswith("AV:") and "/" in vektor):
            return _puan_siddeti(
                float(cvss.CVSS2(vektor).base_score), kritik=False)
    except Exception:
        return "UNKNOWN"
    return "UNKNOWN"


def _osv_siddeti(ids: list[str],
                 getir: Callable[[str], dict | None] | None = None) -> str:
    if getir is None:
        getir = _osv_getir
    en_iyi = "UNKNOWN"
    for vid in ids:
        if vid in _OSV_CACHE:
            siddet = _OSV_CACHE[vid]
        else:
            veri = getir(vid)
            siddet = "UNKNOWN"
            if veri:
                adaylar: list[str] = []
                veritabani = (veri.get("database_specific") or {}).get("severity")
                if veritabani:
                    adaylar.append(str(veritabani).upper())
                for item in veri.get("severity") or []:
                    vektor = item.get("score") or ""
                    if vektor:
                        puan_siddeti = _cvss_siddeti(vektor)
                        if puan_siddeti != "UNKNOWN":
                            adaylar.append(puan_siddeti)
                if adaylar:
                    siddet = max(adaylar, key=lambda x: _SIDDET_SIRASI.get(x, -1))
            _OSV_CACHE[vid] = siddet
        if _SIDDET_SIRASI.get(siddet, -1) > _SIDDET_SIRASI.get(en_iyi, -1):
            en_iyi = siddet
        if en_iyi == "CRITICAL":
            return "CRITICAL"
    return en_iyi


def _osv_getir(vid: str) -> dict | None:
    istek = urllib.request.Request(
        OSV_URL + urllib.parse.quote(vid),
        headers={"User-Agent": "pdf-chat-dependency-audit"},
    )
    try:
        with urllib.request.urlopen(istek, timeout=30) as yanit:
            return json.loads(yanit.read())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None


def _vuln_siddeti(vuln: dict,
                  getir: Callable[[str], dict | None] | None = None) -> str:
    ids = [vuln.get("id", "")]
    ids.extend(vuln.get("aliases") or [])
    ids = [i for i in ids if i]
    ids = sorted(ids, key=lambda i: (
        0 if i.startswith("GHSA-") else 1 if i.startswith("CVE-") else 2, i))
    return _osv_siddeti(ids, getir)


def _pip_audit_json(python: str | None = None,
                    gereksinimler: tuple[str, ...] = ()) -> dict:
    python = python or sys.executable
    komut = [python, "-m", "pip_audit", "--strict", "--format", "json",
             "--progress-spinner", "off"]
    for yol in gereksinimler:
        komut.extend(["-r", yol])
    sonuc = subprocess.run(
        komut, capture_output=True, text=True, timeout=900)
    if sonuc.returncode not in (0, 1):
        raise RuntimeError(
            "pip-audit çalıştırılamadı: "
            + (sonuc.stderr or sonuc.stdout).strip()[:500])
    try:
        return json.loads(sonuc.stdout)
    except json.JSONDecodeError as hata:
        raise RuntimeError(
            "pip-audit JSON çıktısı okunamadı: "
            + (sonuc.stderr or sonuc.stdout).strip()[:500]) from hata


def _onceden_yukle(veri: dict,
                   getir: Callable[[str], dict | None] | None) -> None:
    if getir is not None:
        return
    ids = set()
    for paket in veri.get("dependencies", []):
        for vuln in paket.get("vulns") or []:
            ids.add(vuln.get("id", ""))
            ids.update(vuln.get("aliases") or [])
    eksik = sorted(i for i in ids if i and i not in _OSV_CACHE)
    if eksik:
        with ThreadPoolExecutor(max_workers=8) as havuz:
            list(havuz.map(lambda vid: _osv_siddeti([vid]), eksik))


def tara(veri: dict,
         getir: Callable[[str], dict | None] | None = None) -> tuple[list[dict], list[dict]]:
    _onceden_yukle(veri, getir)
    yuksek: list[dict] = []
    bilinmeyen: list[dict] = []
    for paket in veri.get("dependencies", []):
        for vuln in paket.get("vulns") or []:
            siddet = _vuln_siddeti(vuln, getir=getir)
            kayit = {
                "paket": paket.get("name"),
                "surum": paket.get("version"),
                "id": vuln.get("id"),
                "aliases": vuln.get("aliases") or [],
                "duzeltme": vuln.get("fix_versions") or [],
                "siddet": siddet,
            }
            if siddet in YUKSEK:
                yuksek.append(kayit)
            elif siddet == "UNKNOWN":
                bilinmeyen.append(kayit)
    return yuksek, bilinmeyen


def _kayitlari_yazdir(kayitlar: list[dict]) -> None:
    for k in sorted(kayitlar, key=lambda x: (x["paket"] or "", x["id"] or "")):
        duzelt = ", ".join(k["duzeltme"]) or "bilinmiyor"
        print(
            f"  - {k['paket']} {k['surum']}: {k['id']} "
            f"[{k['siddet']}] (düzeltme: {duzelt})", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument(
        "--gereksinim", action="append", default=[], metavar="YOL",
        help="kurulu ortam yerine verilen requirements dosyasını tara; "
             "birden çok kez verilebilir")
    args = ayristirici.parse_args(argv)
    try:
        veri = _pip_audit_json(gereksinimler=tuple(args.gereksinim))
    except (RuntimeError, subprocess.TimeoutExpired) as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 2
    yuksek, bilinmeyen = tara(veri)
    if yuksek or bilinmeyen:
        if yuksek:
            print(f"HATA: {len(yuksek)} yüksek/kritik güvenlik açığı bulundu:",
                  file=sys.stderr)
            _kayitlari_yazdir(yuksek)
        if bilinmeyen:
            print(
                f"HATA: {len(bilinmeyen)} açıklamanın şiddeti belirlenemedi; "
                "güvenlik kapısı bunları geçirmez:", file=sys.stderr)
            _kayitlari_yazdir(bilinmeyen)
        return 1
    print("Bağımlılık güvenlik taraması OK: yüksek/kritik bulgu yok.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
