#!/usr/bin/env python3
"""Self-hosted runner kuyruğunda uzun bekleyen işleri bildirir."""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://api.github.com"
BEKLEYEN_DURUMLAR = {"queued", "waiting"}


def _iso_tarih(deger: str) -> datetime:
    return datetime.fromisoformat(deger.replace("Z", "+00:00"))


def kuyruk_sorunlari(isler: list[dict], simdi: datetime,
                     esik: timedelta) -> list[str]:
    sorunlar: list[str] = []
    for is_ in isler:
        if is_.get("status") not in BEKLEYEN_DURUMLAR:
            continue
        olusturma = is_.get("created_at")
        if not olusturma:
            continue
        yas = simdi - _iso_tarih(olusturma)
        if yas <= esik:
            continue
        ad = is_.get("name") or "bilinmeyen iş"
        is_akisi = is_.get("workflow_name") or "bilinmeyen iş akışı"
        adres = is_.get("html_url") or ""
        sorunlar.append(
            f"{is_akisi} / {ad}: {int(yas.total_seconds() // 60)} dk kuyrukta"
            + (f" ({adres})" if adres else "")
        )
    return sorunlar


def _api_get(yol: str) -> dict:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN", "")
    if not token:
        raise RuntimeError("GITHUB_TOKEN veya GH_TOKEN gerekli")
    istek = urllib.request.Request(
        API + yol,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "pdf-chat-runner-saglik",
        },
    )
    try:
        with urllib.request.urlopen(istek, timeout=60) as yanit:
            return json.loads(yanit.read() or b"{}")
    except urllib.error.HTTPError as hata:
        raise RuntimeError(f"GitHub API {hata.code}: {yol}") from None


def _bekleyen_isler(repo: str) -> list[dict]:
    isler: list[dict] = []
    gorulen_calismalar: set[int] = set()
    for durum in ("queued", "in_progress"):
        veri = _api_get(
            f"/repos/{repo}/actions/runs?status={durum}&per_page=100")
        for calisma in veri.get("workflow_runs", []):
            calisma_id = calisma.get("id")
            if calisma_id in gorulen_calismalar:
                continue
            gorulen_calismalar.add(calisma_id)
            is_verisi = _api_get(
                f"/repos/{repo}/actions/runs/{calisma_id}/jobs?per_page=100")
            for is_ in is_verisi.get("jobs", []):
                is_["workflow_name"] = calisma.get("name") or ""
                isler.append(is_)
    return isler


def main() -> int:
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not repo:
        print("HATA: GITHUB_REPOSITORY tanımlı değil", file=sys.stderr)
        return 2
    try:
        esik_dk = float(os.environ.get("RUNNER_KUYRUK_ESIK_DK", "10"))
        isler = _bekleyen_isler(repo)
    except (RuntimeError, ValueError) as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 2
    sorunlar = kuyruk_sorunlari(
        isler, datetime.now(timezone.utc), timedelta(minutes=esik_dk))
    if sorunlar:
        print("Runner kuyruğu uyarısı:")
        for sorun in sorunlar:
            print(f"- {sorun}")
        return 1
    print(
        "Runner kuyruğu normal: "
        f"{int(esik_dk)} dakikadan uzun bekleyen iş yok."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
