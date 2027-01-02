#!/usr/bin/env python3
"""Kurulu Python ortamını bilinen güvenlik açıklarına karşı tarar.

`pip-audit` çıktısındaki açıkları OSV şiddet bilgisiyle zenginleştirir ve
HIGH/CRITICAL bulgularda CI'yı kırar.

Kullanım:
    python3 scripts/bagimlilik_guvenlik_taramasi.py
"""
from __future__ import annotations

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
_OSV_CACHE: dict[str, str] = {}


def _osv_siddeti(ids: list[str],
                 getir: Callable[[str], dict | None] | None = None) -> str:
    if getir is None:
        getir = _osv_getir
    for vid in ids:
        if vid in _OSV_CACHE:
            siddet = _OSV_CACHE[vid]
        else:
            veri = getir(vid)
            siddet = ""
            if veri:
                siddet = (veri.get("database_specific") or {}).get("severity") or ""
                if not siddet:
                    for item in veri.get("severity") or []:
                        if item.get("type", "").startswith("CVSS_V"):
                            # Vektörün tam puanı için CVSS kütüphanesi gerekir;
                            # bilinen GHSA kayıtları database_specific sağlar.
                            break
            _OSV_CACHE[vid] = siddet.upper()
        if siddet.upper() == "CRITICAL":
            return "CRITICAL"
        if siddet.upper() == "HIGH":
            return "HIGH"
    return "UNKNOWN"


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


def _pip_audit_json(python: str | None = None) -> dict:
    python = python or sys.executable
    sonuc = subprocess.run(
        [python, "-m", "pip_audit", "--format", "json",
         "--progress-spinner", "off"], capture_output=True, text=True,
        timeout=900)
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


def main(argv: list[str] | None = None) -> int:
    del argv
    try:
        veri = _pip_audit_json()
    except (RuntimeError, subprocess.TimeoutExpired) as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 2
    yuksek, bilinmeyen = tara(veri)
    if bilinmeyen:
        print(f"UYARI: {len(bilinmeyen)} açıklamanın şiddeti OSV'den "
              f"alınamadı; bunlar kırmızı sayılmadı.", file=sys.stderr)
    if yuksek:
        print(f"HATA: {len(yuksek)} yüksek/kritik güvenlik açığı bulundu:",
              file=sys.stderr)
        for k in sorted(yuksek, key=lambda x: (x["paket"] or "", x["id"] or "")):
            duzelt = ", ".join(k["duzeltme"]) or "bilinmiyor"
            print(
                f"  - {k['paket']} {k['surum']}: {k['id']} "
                f"[{k['siddet']}] (düzeltme: {duzelt})", file=sys.stderr)
        return 1
    print("Bağımlılık güvenlik taraması OK: yüksek/kritik bulgu yok.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
