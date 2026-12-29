import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "scripts"))

import runner_kuyruk_kontrol as mod  # noqa: E402

SIMDI = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)


def _is(ad, durum, dakika_once):
    return {
        "name": ad,
        "status": durum,
        "created_at": (SIMDI - timedelta(minutes=dakika_once)).isoformat(),
        "workflow_name": "CI",
        "html_url": "https://example.invalid/job",
    }


def test_esik_ustu_bekleyen_isler_bildirilir():
    sorunlar = mod.kuyruk_sorunlari(
        [_is("validate", "queued", 11), _is("build", "waiting", 25)],
        SIMDI,
        timedelta(minutes=10),
    )
    assert len(sorunlar) == 2
    assert "validate" in sorunlar[0]
    assert "25 dk kuyrukta" in sorunlar[1]


def test_esik_alti_ve_tamamlanmis_isler_bildirilmez():
    sorunlar = mod.kuyruk_sorunlari(
        [
            _is("validate", "queued", 9),
            _is("set-up", "in_progress", 30),
            _is("eski", "completed", 60),
        ],
        SIMDI,
        timedelta(minutes=10),
    )
    assert sorunlar == []
