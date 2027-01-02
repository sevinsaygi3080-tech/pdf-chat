#!/usr/bin/env python3
"""Kurulu Python ortamını bilinen güvenlik açıklarına karşı tarar.

`pip-audit` çıktısındaki açıkları OSV şiddet bilgisiyle zenginleştirir ve
HIGH/CRITICAL bulgularda CI'yı kırar.

Kullanım:
    python3 scripts/bagimlilik_guvenlik_taramasi.py
"""
from __future__ import annotations

import json
import math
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


class OsvHatasi(RuntimeError):
    """OSV sorgusu başarısız oldu; şiddet belirlenemedi."""


def _cvss3_puan(vektor: str) -> float | None:
    """CVSS v3.x taban puanını hesaplar; desteklenmeyen vektörde None döner."""
    parcalar = vektor.split("/")
    if not parcalar or not parcalar[0].startswith("CVSS:3"):
        return None
    metrik = dict(p.split(":", 1) for p in parcalar[1:] if ":" in p)
    try:
        kapsam_degisti = metrik["S"] == "C"
        av = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}[metrik["AV"]]
        ac = {"L": 0.77, "H": 0.44}[metrik["AC"]]
        pr = {"N": 0.85,
              "L": 0.68 if kapsam_degisti else 0.62,
              "H": 0.5 if kapsam_degisti else 0.27}[metrik["PR"]]
        ui = {"N": 0.85, "R": 0.62}[metrik["UI"]]
        etki_degeri = {"H": 0.56, "L": 0.22, "N": 0.0}
        c = etki_degeri[metrik["C"]]
        i = etki_degeri[metrik["I"]]
        a = etki_degeri[metrik["A"]]
    except KeyError:
        return None
    iss = 1 - (1 - c) * (1 - i) * (1 - a)
    if kapsam_degisti:
        etki = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
    else:
        etki = 6.42 * iss
    somut = 8.22 * av * ac * pr * ui
    if etki <= 0:
        return 0.0
    ham = min(1.08 * (etki + somut), 10) if kapsam_degisti else min(etki + somut, 10)
    # CVSS 3.1 Roundup: kayan nokta hatalarına karşı 1 ondalık yukarı yuvarlama
    tam = round(ham * 100000)
    if tam % 10000 == 0:
        return tam / 100000
    return (math.floor(tam / 10000) + 1) / 10


def _cvss_siddeti(vektor: str) -> str:
    puan = _cvss3_puan(vektor)
    if puan is None:
        return ""
    if puan >= 9.0:
        return "CRITICAL"
    if puan >= 7.0:
        return "HIGH"
    if puan >= 4.0:
        return "MEDIUM"
    if puan > 0:
        return "LOW"
    return "NONE"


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
                            siddet = _cvss_siddeti(item.get("score", ""))
                            if siddet:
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
    except urllib.error.HTTPError as hata:
        if hata.code == 404:
            return None
        raise OsvHatasi(f"{vid}: HTTP {hata.code}") from hata
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as hata:
        raise OsvHatasi(f"{vid}: {hata}") from hata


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
    try:
        yuksek, bilinmeyen = tara(veri)
    except OsvHatasi as hata:
        print(f"HATA: OSV şiddet sorgusu başarısız, tarama tamamlanamadı: {hata}",
              file=sys.stderr)
        return 2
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
