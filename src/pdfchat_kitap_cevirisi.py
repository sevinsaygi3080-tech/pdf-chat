"""Kitap Çevir — harita-indirgeme (map-reduce) ile uzun belge çevirisi.

Uzun kitaplar tek isteğin bağlamına sığmadığı için metin parçalara ayrılır.
Her parça, önceki parçanın son bağlam cümleleri ve terim sözlüğüyle birlikte
çevrilir (map). İkinci aşama özetleme değildir: parçalar sırayla birleştirilir
(reduce); bağlam ayrı alanda taşındığı için çakışma/tekrar oluşmaz, eksik
parçalar raporda görünür.

İş durumu diskte `project.json` + `chunks.jsonl` olarak tutulur; uygulama
kapansa bile yarım kalan çeviri kaldığı yerden sürdürülebilir.

Bu modül ağa çıkmaz ve UI bilmez; model çağrısı `translate_fn` ile dışarıdan
verilir. Testler için sahte `translate_fn` yeterlidir.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sqlite3
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

CHARS_PER_TOKEN = 4
DEFAULT_CHUNK_TOKENS = 2000
SECENEK_PARCA_TOKEN = (1000, 2000, 4000)
CONTEXT_CHARS = 600
MAX_DENEME = 2
OZET_TIP_CEVIRI = "ceviri"
OZET_TIP_HATA = "hata"
OZET_TIP_DUR = "dur"


class KitapCeviriHatasi(RuntimeError):
    """İş oluşturma/yükleme veya doğrulama hatası."""


class KitapCeviriFatalHata(RuntimeError):
    """Anahtar/kredi gibi tekrar denemeye değmeyen hata."""


def _simdi() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _metin_ozeti(metin: str) -> str:
    return hashlib.sha256(metin.encode("utf-8", "replace")).hexdigest()


def _guvenli_slug(ad: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", ad or "belge").strip("-")
    return (slug or "belge")[:40].lower()


def tahmini_token(metin: str) -> int:
    return max(1, len(metin) // CHARS_PER_TOKEN)


def parse_glossary(metin: str) -> dict[str, str]:
    """Satır satır `kaynak = hedef` / `kaynak: hedef` / `kaynak -> hedef`."""
    sozluk: dict[str, str] = {}
    for satir in (metin or "").splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#"):
            continue
        ayirici = "->" if "->" in satir else ("\t" if "\t" in satir else None)
        if ayirici:
            sol, sag = satir.split(ayirici, 1)
        elif "=" in satir:
            sol, sag = satir.split("=", 1)
        elif ":" in satir:
            sol, sag = satir.split(":", 1)
        else:
            continue
        sol, sag = sol.strip(), sag.strip()
        if sol and sag:
            sozluk[sol] = sag
    return sozluk


_TERIM_STOP = frozenset({
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "at", "for",
    "with", "from", "by", "as", "is", "are", "was", "were", "be", "this",
    "that", "these", "those", "he", "she", "it", "they", "his", "her", "their",
    "we", "you", "i", "not", "no", "if", "when", "while", "after", "before",
    "ve", "bir", "bu", "şu", "için", "ile", "de", "da", "ki", "mi", "mı",
    "mu", "mü", "olan", "olarak", "gibi", "kadar", "ama", "veya", "fakat",
    "çok", "daha", "sonra", "önce", "her", "ne", "nasıl", "neden", "ki",
    "bir", "en", "çok", "ise", "ancak", "yalnız", "hem", "ya", "veya",
})
_TERIM_BAGLAC = frozenset({
    "of", "the", "de", "van", "von", "der", "den", "la", "le", "el",
    "bin", "ibn", "&",
})
_TERIM_BASLIK_AT = frozenset({"the", "a", "an", "ve", "bir"})


def terim_adaylari(metin: str, max_aday: int = 40) -> list[dict[str, Any]]:
    """Metinden özel ad, kısaltma ve tekrar eden terim adayları çıkarır.

    Sezgisel bir ön seçimdir; adaylar kullanıcı onayı olmadan sözlüğe
    eklenmez. Amaç, elle sözlük yazma yükünü azaltıp tutarlılığı artırmaktır.
    """
    if not isinstance(metin, str) or not metin.strip():
        return []
    ornek = metin[:200_000]
    token_re = re.compile(r"[^\W\d_][\w'’\-]*", re.UNICODE)
    eslesmeler = list(token_re.finditer(ornek))
    if not eslesmeler:
        return []
    tokens = [(m.group(0), m.start(), m.end()) for m in eslesmeler]

    def _cumle_basi(pos: int) -> bool:
        i = pos - 1
        while i >= 0 and ornek[i].isspace():
            i -= 1
        if i < 0:
            return True
        return ornek[i] in ".!?…;:—\"'“”‘’(\n-"

    sayac: dict[str, dict[str, Any]] = {}

    def _ekle(terim: str, tur: str, puan: float) -> None:
        anahtar = _tr_kucuk(terim).strip()
        if not anahtar or anahtar in _TERIM_STOP:
            return
        if len(anahtar.replace(" ", "").replace("-", "")) < 2:
            return
        kayit = sayac.get(anahtar)
        if kayit is None:
            sayac[anahtar] = {"terim": terim.strip(), "sayi": 1,
                              "puan": float(puan), "tur": tur}
        else:
            kayit["sayi"] += 1
            kayit["puan"] += float(puan)
            if len(terim) > len(kayit["terim"]):
                kayit["terim"] = terim.strip()

    i = 0
    while i < len(tokens):
        tok, bas, son = tokens[i]
        if tok[:1].isupper():
            parca = [tok]
            j = i + 1
            son_son = son
            while j < len(tokens):
                t2, b2, s2 = tokens[j]
                ara = ornek[son_son:b2]
                if ara.strip() not in ("", "-", "–"):
                    break
                if t2[:1].isupper() or _tr_kucuk(t2) in _TERIM_BAGLAC:
                    parca.append(t2)
                    son_son = s2
                    j += 1
                    if len(parca) >= 5:
                        break
                else:
                    break
            while parca and _tr_kucuk(parca[-1]) in _TERIM_BAGLAC:
                parca.pop()
            while parca and _tr_kucuk(parca[0]) in _TERIM_BASLIK_AT:
                parca.pop(0)
            if parca:
                terim = " ".join(parca)
                puan = 1.0 if _cumle_basi(bas) else 2.0
                if not _cumle_basi(bas):
                    _ekle(terim, "özel ad", puan)
                elif len(parca) >= 2:
                    _ekle(terim, "özel ad", puan)
            i = j
            continue
        i += 1

    orijinal = [(m.group(0), m.start()) for m in eslesmeler]
    for tok, _bas, _son in tokens:
        if re.fullmatch(r"[A-ZÇĞİÖŞÜ]{2,6}", tok) and len(tok) >= 2:
            anahtar = _tr_kucuk(tok)
            if anahtar not in sayac:
                _ekle(tok, "kısaltma", 1.5)

    kucuk = [_tr_kucuk(t[0]) for t in tokens]
    for n in (2, 3):
        for i in range(len(kucuk) - n + 1):
            parca = kucuk[i:i + n]
            if parca[0] in _TERIM_STOP or parca[-1] in _TERIM_STOP:
                continue
            if any(len(w) < 3 for w in parca):
                continue
            if all(w in _TERIM_STOP for w in parca):
                continue
            if any(not re.search(r"[^\W\d_]", w) for w in parca):
                continue
            terim = " ".join(orijinal[i:i + n][x][0] for x in range(n))
            if _tr_kucuk(terim) in sayac:
                continue
            _ekle(terim, "terim", 0.6)

    for kayit in sayac.values():
        if kayit["tur"] == "terim" and kayit["sayi"] < 3:
            kayit["puan"] = 0
    sirali = sorted(
        (k for k in sayac.values() if k["puan"] > 0),
        key=lambda k: (-k["puan"], -k["sayi"], k["terim"].casefold()))
    return [{"terim": k["terim"], "sayi": k["sayi"], "tur": k["tur"]}
            for k in sirali[:max_aday]]


def _cumlelere_bol(metin: str) -> list[str]:
    parcalar = re.split(r"(?<=[.!?…])[\"'”’)\]]*\s+", metin)
    return [p for p in parcalar if p.strip()]


def _baglam_kes(metin: str, sinir: int) -> str:
    if sinir <= 0 or not metin:
        return ""
    if len(metin) <= sinir:
        return metin
    kesit = metin[-sinir:]
    bosluk = kesit.find(" ")
    if bosluk > 0:
        kesit = kesit[bosluk + 1:]
    return kesit.strip()


def _bloklara_ayir(metin: str, max_chars: int) -> list[str]:
    """Paragraf blokları; sınırı aşan blok cümle/sert kesimle bölünür."""
    bloklar: list[str] = []
    for paragraf in re.split(r"\n\s*\n", metin):
        paragraf = paragraf.strip("\n")
        if not paragraf.strip():
            continue
        if len(paragraf) <= max_chars:
            bloklar.append(paragraf)
            continue
        for cumle in _cumlelere_bol(paragraf) or [paragraf]:
            cumle = cumle.strip()
            if not cumle:
                continue
            while len(cumle) > max_chars:
                kes = cumle.rfind(" ", 0, max_chars)
                if kes <= max_chars // 2:
                    kes = max_chars
                bloklar.append(cumle[:kes].strip())
                cumle = cumle[kes:].strip()
            if cumle:
                bloklar.append(cumle)
    return bloklar


def metni_parcala(metin: str, chunk_tokens: int = DEFAULT_CHUNK_TOKENS,
                  context_chars: int = CONTEXT_CHARS) -> list[dict[str, Any]]:
    """Metni bağlam taşıyan çeviri parçalarına böler.

    Parçalar `source` metnini tek kez içerir; önceki parçanın son bağlamı
    ayrı `context` alanında taşınır. Böylece birleştirmede çakışma/tekrar
    olmaz, model yine de bağlamı görür.
    """
    if not isinstance(metin, str):
        raise KitapCeviriHatasi("Çevrilecek metin metin türünde değil.")
    metin = metin.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not metin:
        return []
    max_chars = max(400, int(chunk_tokens) * CHARS_PER_TOKEN)
    bloklar = _bloklara_ayir(metin, max_chars)
    parcalar: list[dict[str, Any]] = []
    mevcut: list[str] = []
    mevcut_uzunluk = 0

    def _bitir() -> None:
        nonlocal mevcut, mevcut_uzunluk
        if not mevcut:
            return
        kaynak = "\n\n".join(mevcut)
        onceki = parcalar[-1]["source"] if parcalar else ""
        parcalar.append({
            "id": len(parcalar),
            "source": kaynak,
            "context": _baglam_kes(onceki, context_chars),
            "translated": "",
            "status": "pending",
            "error": "",
            "attempts": 0,
            "tokens": tahmini_token(kaynak),
        })
        mevcut = []
        mevcut_uzunluk = 0

    for blok in bloklar:
        eklenecek = len(blok) + (2 if mevcut else 0)
        if mevcut and mevcut_uzunluk + eklenecek > max_chars:
            _bitir()
        mevcut.append(blok)
        mevcut_uzunluk += eklenecek
    _bitir()
    return parcalar


def build_system_prompt(source_lang: str, target_lang: str,
                        glossary: dict[str, str] | None = None,
                        style_note: str = "", ek_talimat: str = "") -> str:
    kaynak = "the source language" if not source_lang or source_lang == "auto" else source_lang
    hedef = target_lang or "Turkish"
    satirlar = [
        f"You are a professional literary translator. Translate the user's text from {kaynak} into {hedef}.",
        "Rules:",
        "- Translate every sentence completely. Do not summarize, skip, or add explanations.",
        "- Preserve paragraph breaks, headings, numbers, and punctuation style.",
        "- Keep proper names and terms consistent across the book.",
        "- Return only the translation, with no notes or preamble.",
    ]
    if glossary:
        terimler = "; ".join(f"{k} = {v}" for k, v in glossary.items())
        satirlar.append(f"- Use these glossary terms exactly: {terimler}")
    if style_note.strip():
        satirlar.append(f"- Style: {style_note.strip()}")
    if ek_talimat.strip():
        satirlar.append(f"- Correction note: {ek_talimat.strip()}")
    return "\n".join(satirlar)


def build_messages(parca: dict[str, Any], source_lang: str, target_lang: str,
                   glossary: dict[str, str] | None = None,
                   style_note: str = "", ek_talimat: str = ""
                   ) -> tuple[str, list[dict[str, str]]]:
    sistem = build_system_prompt(source_lang, target_lang, glossary, style_note,
                                 ek_talimat)
    baglam = (parca.get("context") or "").strip()
    govde = (parca.get("source") or "")
    if baglam:
        kullanici = (
            "Previous source context (for reference only; do NOT translate or repeat it):\n"
            f"{baglam}\n\n"
            "Translate only the following text:\n\n"
            f"{govde}"
        )
    else:
        kullanici = govde
    return sistem, [{"role": "user", "content": kullanici}]


def max_completion_for(source: str) -> int:
    return max(512, int(tahmini_token(source) * 2.6) + 256)


def tahmini_maliyet(kaynak_metin: str, *, chunk_tokens: int = DEFAULT_CHUNK_TOKENS,
                    context_chars: int = CONTEXT_CHARS,
                    glossary: dict[str, str] | None = None,
                    style_note: str = "", workers: int = 3,
                    saniye_parca: float = 25.0) -> dict[str, Any]:
    """Başlamadan önce yaklaşık parça/token/süre tahmini üretir."""
    parcalar = metni_parcala(kaynak_metin, chunk_tokens=chunk_tokens,
                             context_chars=context_chars)
    if not parcalar:
        raise KitapCeviriHatasi("Belgeden çevrilecek metin çıkarılamadı.")
    sistem_token = tahmini_token(build_system_prompt(
        "auto", "Turkish", glossary or {}, style_note))
    kaynak_token = 0
    giris_token = 0
    cikis_token = 0
    for parca in parcalar:
        kaynak_t = tahmini_token(parca["source"])
        baglam_t = tahmini_token(parca.get("context", ""))
        kaynak_token += kaynak_t
        giris_token += kaynak_t + baglam_t + sistem_token + 20
        cikis_token += max(64, int(kaynak_t * 1.35))
    isci = max(1, int(workers))
    tahmini_dk = round(len(parcalar) * saniye_parca / isci / 60.0, 1)
    return {
        "parca": len(parcalar),
        "kaynak_token": kaynak_token,
        "giris_token": giris_token,
        "cikis_token": cikis_token,
        "toplam_token": giris_token + cikis_token,
        "tahmini_dakika": max(0.2, tahmini_dk),
        "isci": isci,
    }


def ceviriyi_dogrula(source: str, translated: str) -> tuple[bool, str]:
    if not isinstance(translated, str) or not translated.strip():
        return False, "boş yanıt"
    oran = len(translated) / max(1, len(source))
    if oran < 0.25:
        return False, "çok kısa yanıt"
    if oran > 4.0:
        return False, "çok uzun yanıt"
    return True, ""


def _tr_kucuk(metin: str) -> str:
    return metin.replace("İ", "i").replace("I", "ı").lower()


def _kelime_dizisi(metin: str) -> list[str]:
    return re.findall(r"[\w]+", _tr_kucuk(metin), flags=re.UNICODE)


def glossary_kontrol(source: str, translated: str,
                     glossary: dict[str, str] | None) -> list[str]:
    if not glossary:
        return []
    src_k = _tr_kucuk(source)
    dst_k = _tr_kucuk(translated)
    eksik: list[str] = []
    for kaynak, hedef in glossary.items():
        k = _tr_kucuk(str(kaynak)).strip()
        h = _tr_kucuk(str(hedef)).strip()
        if len(k) < 2 or not h:
            continue
        if not re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", src_k):
            continue
        if h not in dst_k:
            eksik.append(f"sözlük: '{kaynak}' → '{hedef}'")
    return eksik


def tekrar_kontrol(translated: str) -> list[str]:
    sorunlar: list[str] = []
    cumleler = [c.strip() for c in _cumlelere_bol(translated)
                if len(c.strip()) >= 20]
    if cumleler:
        sayac: dict[str, int] = {}
        for cumle in cumleler:
            anahtar = " ".join(_tr_kucuk(cumle).split())
            sayac[anahtar] = sayac.get(anahtar, 0) + 1
        tekrarlanan = sum(1 for n in sayac.values() if n >= 3)
        if tekrarlanan:
            sorunlar.append(f"tekrar eden cümle: {tekrarlanan} adet")
    kelimeler = _kelime_dizisi(translated)
    if len(kelimeler) >= 12:
        shingles = [" ".join(kelimeler[i:i + 6]) for i in range(len(kelimeler) - 5)]
        sayac2: dict[str, int] = {}
        for parca in shingles:
            sayac2[parca] = sayac2.get(parca, 0) + 1
        tekrar_orani = sum(n for n in sayac2.values() if n >= 3) / max(1, len(shingles))
        if tekrar_orani > 0.35:
            sorunlar.append(f"tekrar eden kalıp oranı %{tekrar_orani * 100:.0f}")
    return sorunlar


def uzunluk_kontrol(source: str, translated: str,
                    beklenen_oran: float | None = None) -> list[str]:
    sorunlar: list[str] = []
    oran = len(translated) / max(1, len(source))
    if oran < 0.35:
        sorunlar.append(f"uzunluk oranı çok kısa ({oran:.2f})")
    elif oran > 3.0:
        sorunlar.append(f"uzunluk oranı çok uzun ({oran:.2f})")
    if beklenen_oran is not None and 0.25 <= beklenen_oran <= 4.0:
        if oran < beklenen_oran * 0.55 or oran > beklenen_oran * 1.8:
            sorunlar.append(
                f"uzunluk oranı diğer parçalardan sapıyor ({oran:.2f}; beklenen ~{beklenen_oran:.2f})")
    return sorunlar


def kalite_kontrol(source: str, translated: str,
                   glossary: dict[str, str] | None = None,
                   beklenen_oran: float | None = None) -> list[str]:
    return (glossary_kontrol(source, translated, glossary)
            + tekrar_kontrol(translated)
            + uzunluk_kontrol(source, translated, beklenen_oran))


# ── İş kaydı (disk) ────────────────────────────────────────────────


def _chunks_yolu(job_dir: Path) -> Path:
    return job_dir / "chunks.jsonl"


def _job_yolu(job_dir: Path) -> Path:
    return job_dir / "project.json"


def _chunks_yaz(job_dir: Path, chunks: list[dict[str, Any]]) -> None:
    gecici = _chunks_yolu(job_dir).with_suffix(".jsonl.tmp")
    with open(gecici, "w", encoding="utf-8") as dosya:
        for parca in chunks:
            dosya.write(json.dumps(parca, ensure_ascii=False) + "\n")
    os.replace(gecici, _chunks_yolu(job_dir))


def _chunks_oku(job_dir: Path) -> list[dict[str, Any]]:
    parcalar: list[dict[str, Any]] = []
    with open(_chunks_yolu(job_dir), encoding="utf-8") as dosya:
        for satir in dosya:
            satir = satir.strip()
            if satir:
                parcalar.append(json.loads(satir))
    return parcalar


def _proje_yaz(job_dir: Path, proje: dict[str, Any]) -> None:
    gecici = _job_yolu(job_dir).with_suffix(".json.tmp")
    with open(gecici, "w", encoding="utf-8") as dosya:
        json.dump(proje, dosya, ensure_ascii=False, indent=2)
    os.replace(gecici, _job_yolu(job_dir))


def yeni_is(root: str | Path, kaynak_ad: str, kaynak_metin: str, *, source_lang: str,
            target_lang: str, provider: str, model: str, glossary: dict[str, str] | None = None,
            style_note: str = "", chunk_tokens: int = DEFAULT_CHUNK_TOKENS,
            max_workers: int = 3) -> tuple[Path, dict[str, Any], list[dict[str, Any]]]:
    root = Path(root)
    parcalar = metni_parcala(kaynak_metin, chunk_tokens=chunk_tokens)
    if not parcalar:
        raise KitapCeviriHatasi("Belgeden çevrilecek metin çıkarılamadı.")
    root.mkdir(parents=True, exist_ok=True)
    kimlik = f"{time.strftime('%Y%m%d-%H%M%S')}-{_guvenli_slug(kaynak_ad)}-{uuid.uuid4().hex[:6]}"
    job_dir = root / kimlik
    job_dir.mkdir(parents=True, exist_ok=False)
    proje: dict[str, Any] = {
        "id": kimlik,
        "created": _simdi(),
        "updated": _simdi(),
        "source_name": kaynak_ad,
        "source_sha256": _metin_ozeti(kaynak_metin),
        "source_chars": len(kaynak_metin),
        "source_tokens": tahmini_token(kaynak_metin),
        "source_lang": source_lang,
        "target_lang": target_lang,
        "provider": provider,
        "model": model,
        "glossary": dict(glossary or {}),
        "style_note": style_note or "",
        "chunk_tokens": int(chunk_tokens),
        "max_workers": max(1, min(5, int(max_workers))),
        "status": "pending",
    }
    _proje_yaz(job_dir, proje)
    _chunks_yaz(job_dir, parcalar)
    return job_dir, proje, parcalar


def isi_yukle(job_dir: str | Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    job_dir = Path(job_dir)
    if not _job_yolu(job_dir).exists() or not _chunks_yolu(job_dir).exists():
        raise KitapCeviriHatasi("Çeviri işi bulunamadı.")
    with open(_job_yolu(job_dir), encoding="utf-8") as dosya:
        proje = json.load(dosya)
    return proje, _chunks_oku(job_dir)


def devam_edilebilir_is(root: str | Path, *, kaynak_sha256: str, target_lang: str,
                        provider: str, model: str) -> Path | None:
    """Aynı belge/dil/model için yarım kalmış işi bulur (en yeni önce)."""
    root = Path(root)
    if not root.exists():
        return None
    for job_dir in sorted(root.iterdir(), key=lambda p: p.name, reverse=True):
        if not job_dir.is_dir():
            continue
        try:
            proje, parcalar = isi_yukle(job_dir)
        except (KitapCeviriHatasi, OSError, ValueError, json.JSONDecodeError):
            continue
        if (proje.get("source_sha256") == kaynak_sha256
                and proje.get("target_lang") == target_lang
                and proje.get("provider") == provider
                and proje.get("model") == model
                and any(p.get("status") != "done" or p.get("needs_review")
                        for p in parcalar)):
            return job_dir
    return None


def durum_guncelle(job_dir: str | Path, durum: str) -> None:
    job_dir = Path(job_dir)
    proje, _ = isi_yukle(job_dir)
    proje["status"] = durum
    proje["updated"] = _simdi()
    _proje_yaz(job_dir, proje)


class CeviriHafizasi:
    """Parça düzeyinde yerel çeviri hafızası (SQLite).

    Anahtar: hedef dil + normalize edilmiş kaynak parça metninin SHA-256'sı.
    Yalnız kalite kontrolünden temiz geçen çeviriler kaydedilir; hafıza
    kaynak metni saklamaz (yalnız özet ve çeviri).
    """

    def __init__(self, root: str | Path):
        kok = Path(root)
        kok.mkdir(parents=True, exist_ok=True)
        self.yol = kok / "translation_memory.sqlite3"
        self._kilit = threading.Lock()
        self._db = sqlite3.connect(str(self.yol), check_same_thread=False, timeout=10)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS tm ("
            "anahtar TEXT PRIMARY KEY, hedef_dil TEXT NOT NULL, ceviri TEXT NOT NULL, "
            "provider TEXT, model TEXT, created TEXT, hits INTEGER DEFAULT 0)"
        )
        self._db.commit()

    @staticmethod
    def _anahtar(source: str, target_lang: str) -> str:
        norm = " ".join((source or "").split())
        return hashlib.sha256(f"{target_lang}\n{norm}".encode("utf-8")).hexdigest()

    def get(self, source: str, target_lang: str) -> str | None:
        anahtar = self._anahtar(source, target_lang)
        with self._kilit:
            satir = self._db.execute(
                "SELECT ceviri FROM tm WHERE anahtar=?", (anahtar,)).fetchone()
            if not satir:
                return None
            self._db.execute("UPDATE tm SET hits=hits+1 WHERE anahtar=?", (anahtar,))
            self._db.commit()
            return str(satir[0])

    def put(self, source: str, translated: str, target_lang: str,
            provider: str, model: str) -> None:
        anahtar = self._anahtar(source, target_lang)
        with self._kilit:
            self._db.execute(
                "INSERT INTO tm(anahtar, hedef_dil, ceviri, provider, model, created) "
                "VALUES(?,?,?,?,?,?) "
                "ON CONFLICT(anahtar) DO UPDATE SET ceviri=excluded.ceviri, "
                "provider=excluded.provider, model=excluded.model, created=excluded.created",
                (anahtar, target_lang, translated, provider, model, _simdi()),
            )
            self._db.commit()

    def close(self) -> None:
        with self._kilit:
            try:
                self._db.close()
            except Exception:
                pass


# ── Map aşaması ────────────────────────────────────────────────────


def _fatal_mi(hata: BaseException) -> bool:
    metin = f"{type(hata).__name__}: {hata}".lower()
    return any(parca in metin for parca in (
        "insufficient_credits", "credit_required", "credit balance", "payment",
        "http 402", "402", "authentication", "auth_failed", "unauthorized",
        "anahtar", "kvkk", "401", "403",
    ))


def parcalari_cevir(
    job_dir: str | Path,
    translate_fn: Callable[[str, list[dict[str, str]], int], str],
    *,
    stop_event: threading.Event | None = None,
    pause_event: threading.Event | None = None,
    on_event: Callable[[dict[str, Any]], None] | None = None,
    max_workers: int | None = None,
    retry_delay: float = 0.0,
) -> dict[str, Any]:
    """Bekleyen/başarısız/inceleme bekleyen parçaları çevirir.

    Kalite kontrolleri (sözlük, tekrar, uzunluk) başarısızsa parça bir kez
    daha denenir; yine sorunluysa `needs_review` ile işaretlenir. Fatal
    hata (kredi/anahtar/KVKK) işi durdurur; diğer hatalar parça bazında
    `failed` olarak kaydedilir.
    """
    job_dir = Path(job_dir)
    proje, parcalar = isi_yukle(job_dir)
    worker_sayisi = max_workers or int(proje.get("max_workers", 3))
    kilit = threading.Lock()
    durdur = stop_event or threading.Event()
    duraklat = pause_event or threading.Event()
    fatal_hata: list[str] = []
    tm: CeviriHafizasi | None = None
    try:
        tm = CeviriHafizasi(job_dir.parent)
    except Exception:
        tm = None

    def _bildir(olay: dict[str, Any]) -> None:
        if on_event is not None:
            try:
                on_event(olay)
            except Exception:
                pass

    def _kaydet() -> None:
        proje["updated"] = _simdi()
        with kilit:
            _chunks_yaz(job_dir, parcalar)
            _proje_yaz(job_dir, proje)

    def _bekle_ve_iptal() -> bool:
        while duraklat.is_set() and not durdur.is_set():
            time.sleep(0.1)
        return durdur.is_set()

    def _medyan_oran() -> float | None:
        oranlar = [len(p.get("translated", "")) / max(1, len(p.get("source", "")))
                   for p in parcalar
                   if p.get("status") == "done" and p.get("translated")]
        if len(oranlar) < 2:
            return None
        oranlar.sort()
        orta = len(oranlar) // 2
        if len(oranlar) % 2:
            return oranlar[orta]
        return (oranlar[orta - 1] + oranlar[orta]) / 2

    def _tek_parca(parca: dict[str, Any], ek_talimat: str = "",
                   beklenen_oran: float | None = None
                   ) -> tuple[dict[str, Any], bool, str]:
        onceki_metin = str(parca.get("translated", "") or "")
        onceki_done = parca.get("status") == "done" and bool(onceki_metin.strip())
        onceki_sorunlar = list(parca.get("quality_issues") or [])
        if _bekle_ve_iptal():
            return parca, False, "durduruldu"
        hata_metni = ""
        ek = ek_talimat
        deneme = 0
        while deneme < MAX_DENEME:
            if _bekle_ve_iptal():
                return parca, False, "durduruldu"
            sistem, mesajlar = build_messages(
                parca, proje.get("source_lang", "auto"),
                proje.get("target_lang", "Turkish"),
                proje.get("glossary") or {}, proje.get("style_note", ""),
                ek_talimat=ek,
            )
            try:
                ceviri = translate_fn(sistem, mesajlar,
                                      max_completion_for(parca["source"]))
            except BaseException as exc:
                hata_metni = f"{type(exc).__name__}: {exc}"
                parca["attempts"] = int(parca.get("attempts", 0)) + 1
                if _fatal_mi(exc):
                    with kilit:
                        fatal_hata.append(hata_metni)
                    durdur.set()
                    parca["error"] = hata_metni
                    if not onceki_done:
                        parca["status"] = "pending"
                    _kaydet()
                    return parca, False, "fatal"
                deneme += 1
                if deneme < MAX_DENEME and retry_delay > 0:
                    time.sleep(retry_delay)
                continue
            parca["attempts"] = int(parca.get("attempts", 0)) + 1
            gecerli, neden = ceviriyi_dogrula(parca["source"], ceviri)
            if not gecerli:
                hata_metni = neden
                ek = ("The previous translation was rejected because it was "
                      f"{neden}; translate the whole passage completely and "
                      "return only the translation.")
                deneme += 1
                if deneme < MAX_DENEME and retry_delay > 0:
                    time.sleep(retry_delay)
                continue
            temiz = ceviri.strip()
            sorunlar = kalite_kontrol(
                parca["source"], temiz, proje.get("glossary") or {},
                beklenen_oran=beklenen_oran)
            if sorunlar and deneme + 1 < MAX_DENEME:
                hata_metni = "; ".join(sorunlar)
                ek = ("The previous translation had these quality issues; "
                      "fix them and translate the full passage: "
                      + "; ".join(sorunlar) + ".")
                deneme += 1
                if retry_delay > 0:
                    time.sleep(retry_delay)
                continue
            parca["translated"] = temiz
            parca["status"] = "done"
            parca["error"] = ""
            parca["quality_issues"] = sorunlar
            parca["needs_review"] = bool(sorunlar)
            parca["tm_reused"] = False
            if not sorunlar and tm is not None:
                try:
                    tm.put(parca["source"], temiz,
                           proje.get("target_lang", "Turkish"),
                           proje.get("provider", ""), proje.get("model", ""))
                except Exception:
                    pass
            return parca, True, ""
        hata_metni = hata_metni or "çeviri kalite kontrolünden geçemedi"
        parca["error"] = hata_metni
        if onceki_done:
            parca["status"] = "done"
            parca["translated"] = onceki_metin
            mevcut = list(onceki_sorunlar)
            if "yeniden deneme başarısız" not in " ".join(mevcut):
                mevcut.append("yeniden deneme başarısız: " + hata_metni)
            parca["quality_issues"] = mevcut
            parca["needs_review"] = True
        else:
            parca["status"] = "failed"
        return parca, False, hata_metni

    tm_kullanilan = 0
    tm_idler: list[int] = []
    if tm is not None and not durdur.is_set():
        for parca in parcalar:
            if parca.get("status") == "done":
                continue
            eski_ceviri = tm.get(parca.get("source", ""),
                                 proje.get("target_lang", "Turkish"))
            if not eski_ceviri:
                continue
            gecerli, _ = ceviriyi_dogrula(parca.get("source", ""), eski_ceviri)
            if not gecerli:
                continue
            sorunlar = kalite_kontrol(parca.get("source", ""), eski_ceviri.strip(),
                                      proje.get("glossary") or {})
            if sorunlar:
                continue
            parca["translated"] = eski_ceviri.strip()
            parca["status"] = "done"
            parca["error"] = ""
            parca["quality_issues"] = []
            parca["needs_review"] = False
            parca["tm_reused"] = True
            tm_kullanilan += 1
            tm_idler.append(int(parca.get("id", 0)))
        if tm_kullanilan:
            _kaydet()
            tamam_tm = sum(1 for p in parcalar if p.get("status") == "done")
            for pid in tm_idler:
                _bildir({"tip": OZET_TIP_CEVIRI, "id": pid,
                         "tamam": tamam_tm, "toplam": len(parcalar), "tm": True})

    bekleyen = [p for p in parcalar
                if p.get("status") != "done" or p.get("needs_review")]
    toplam = len(parcalar)
    if bekleyen:
        proje["status"] = "running"
        _kaydet()
        with ThreadPoolExecutor(max_workers=worker_sayisi) as havuz:
            gelecekler = {havuz.submit(_tek_parca, p): p for p in bekleyen}
            for gelecek in as_completed(gelecekler):
                parca, basarili, neden = gelecek.result()
                if basarili:
                    _kaydet()
                    tamam = sum(1 for p in parcalar if p.get("status") == "done")
                    _bildir({"tip": OZET_TIP_CEVIRI, "id": parca.get("id"),
                             "tamam": tamam, "toplam": toplam,
                             "needs_review": bool(parca.get("needs_review")),
                             "uyari": list(parca.get("quality_issues") or [])})
                elif neden not in ("durduruldu", "fatal"):
                    _kaydet()
                    _bildir({"tip": OZET_TIP_HATA, "id": parca.get("id"),
                             "hata": neden})
                elif neden == "fatal":
                    _bildir({"tip": OZET_TIP_HATA, "id": parca.get("id"),
                             "hata": neden})

    medyan = _medyan_oran()
    if (medyan is not None and not durdur.is_set() and not fatal_hata):
        sapmalar: list[dict[str, Any]] = []
        for parca in parcalar:
            if parca.get("status") != "done":
                continue
            sorunlar = uzunluk_kontrol(parca.get("source", ""),
                                       parca.get("translated", ""),
                                       beklenen_oran=medyan)
            if not sorunlar:
                continue
            mevcut = list(parca.get("quality_issues") or [])
            yeni = [x for x in sorunlar if x not in mevcut]
            if yeni:
                parca["quality_issues"] = mevcut + yeni
                parca["needs_review"] = True
                sapmalar.append(parca)
        if sapmalar:
            _kaydet()
            ipucu = ("The previous translation length was anomalous compared "
                     "with the other chunks; translate the whole passage at a "
                     "natural length.")
            with ThreadPoolExecutor(max_workers=worker_sayisi) as havuz:
                gelecekler = {
                    havuz.submit(_tek_parca, p, ipucu, medyan): p
                    for p in sapmalar
                }
                for gelecek in as_completed(gelecekler):
                    parca, basarili, neden = gelecek.result()
                    _kaydet()
                    tamam = sum(1 for p in parcalar if p.get("status") == "done")
                    if basarili:
                        _bildir({"tip": OZET_TIP_CEVIRI, "id": parca.get("id"),
                                 "tamam": tamam, "toplam": toplam,
                                 "needs_review": bool(parca.get("needs_review")),
                                 "uyari": list(parca.get("quality_issues") or [])})
                    elif neden not in ("durduruldu", "fatal"):
                        _bildir({"tip": OZET_TIP_HATA, "id": parca.get("id"),
                                 "hata": neden})
                    elif neden == "fatal":
                        _bildir({"tip": OZET_TIP_HATA, "id": parca.get("id"),
                                 "hata": neden})

    tamam_sayi = sum(1 for p in parcalar if p.get("status") == "done")
    bayrak = sum(1 for p in parcalar if p.get("needs_review"))
    if tamam_sayi == toplam:
        proje["status"] = "needs_review" if bayrak else "complete"
    elif durdur.is_set():
        proje["status"] = "paused"
    else:
        proje["status"] = "partial"
    _kaydet()
    if tm is not None:
        tm.close()
    return {
        "total": toplam,
        "done": tamam_sayi,
        "failed": sum(1 for p in parcalar if p.get("status") == "failed"),
        "flagged": bayrak,
        "tm_reused": tm_kullanilan,
        "stopped": durdur.is_set() and not fatal_hata,
        "fatal": fatal_hata[0] if fatal_hata else None,
        "status": proje.get("status"),
    }


# ── Reduce / çıktı ─────────────────────────────────────────────────


def birlestir(parcalar: list[dict[str, Any]]) -> str:
    parcalar = sorted(parcalar, key=lambda p: int(p.get("id", 0)))
    ceviriler = [p.get("translated", "").strip() for p in parcalar
                 if p.get("status") == "done" and str(p.get("translated", "")).strip()]
    return "\n\n".join(ceviriler)


def cikti_yaz(job_dir: str | Path) -> dict[str, str]:
    """Tamamlanmış parçalardan Markdown/TXT/iki dilli çıktı üretir."""
    job_dir = Path(job_dir)
    proje, parcalar = isi_yukle(job_dir)
    ceviri = birlestir(parcalar)
    if not ceviri:
        raise KitapCeviriHatasi("Henüz tamamlanmış çeviri parçası yok.")
    ad = proje.get("source_name", "belge")
    hedef = proje.get("target_lang", "Turkish")
    basli = (f"# {ad} — {hedef} çevirisi\n\n"
             f"_Kaynak: {proje.get('source_lang', 'auto')} → {hedef}; "
             f"model: {proje.get('model', '')}; parça: {sum(1 for p in parcalar if p.get('status') == 'done')}/{len(parcalar)}_\n\n")
    md_yol = job_dir / "translation.md"
    txt_yol = job_dir / "translation.txt"
    iki_yol = job_dir / "bilingual.md"
    md_yol.write_text(basli + ceviri + "\n", encoding="utf-8")
    txt_yol.write_text(ceviri + "\n", encoding="utf-8")
    ikili_satirlar = [f"# {ad} — iki dilli çeviri\n"]
    for parca in sorted(parcalar, key=lambda p: int(p.get("id", 0))):
        if parca.get("status") != "done":
            continue
        ikili_satirlar.append(f"## Parça {int(parca.get('id', 0)) + 1}\n")
        ikili_satirlar.append("**Kaynak**\n\n" + parca.get("source", "") + "\n")
        ikili_satirlar.append("**Çeviri**\n\n" + parca.get("translated", "").strip() + "\n")
    iki_yol.write_text("\n".join(ikili_satirlar), encoding="utf-8")
    return {"md": str(md_yol), "txt": str(txt_yol), "bilingual": str(iki_yol)}


def parcalari_yeniden_dene(job_dir: str | Path) -> int:
    """Başarısız parçaları yeniden denenebilir hale getirir."""
    job_dir = Path(job_dir)
    _, parcalar = isi_yukle(job_dir)
    sayi = 0
    for parca in parcalar:
        if parca.get("status") == "failed" or parca.get("needs_review"):
            parca["status"] = "pending"
            parca["error"] = ""
            parca["quality_issues"] = []
            parca["needs_review"] = False
            parca["attempts"] = 0
            sayi += 1
    if sayi:
        _chunks_yaz(job_dir, parcalar)
    return sayi


# ── Biçimli çıktılar ──────────────────────────────────────────────

_DIL_KODLARI = {
    "Turkish": "tr", "English": "en", "German": "de",
    "French": "fr", "Spanish": "es", "Italian": "it",
    "Russian": "ru", "Arabic": "ar",
}


def _yapisal_bloklar(metin: str) -> list[tuple[str, int, str]]:
    """Çeviri metnini başlık/paragraf bloklarına ayırır (Markdown başlıkları)."""
    bloklar: list[tuple[str, int, str]] = []
    for ham in re.split(r"\n\s*\n", metin or ""):
        satir = ham.strip("\n")
        if not satir.strip():
            continue
        ciplak = satir.lstrip()
        if ciplak.startswith("#"):
            seviye = len(ciplak) - len(ciplak.lstrip("#"))
            baslik = ciplak.lstrip("#").strip()
            if baslik:
                bloklar.append(("baslik", seviye, baslik))
                continue
        bloklar.append(("paragraf", 0, satir.strip()))
    return bloklar


def _ceviri_hazirla(job_dir: str | Path) -> tuple[dict[str, Any], str]:
    proje, parcalar = isi_yukle(job_dir)
    ceviri = birlestir(parcalar)
    if not ceviri:
        raise KitapCeviriHatasi("Henüz tamamlanmış çeviri parçası yok.")
    return proje, ceviri


def docx_yaz(job_dir: str | Path, hedef: str | Path | None = None) -> str:
    """Tamamlanan çeviriyi başlık/paragraf yapısıyla DOCX olarak yazar."""
    try:
        from docx import Document
    except ImportError as exc:
        raise KitapCeviriHatasi("DOCX dışa aktarımı için python-docx gerekli.") from exc
    proje, ceviri = _ceviri_hazirla(job_dir)
    belge = Document()
    belge.add_heading(proje.get("source_name", "Çeviri"), level=0)
    for tur, seviye, icerik in _yapisal_bloklar(ceviri):
        if tur == "baslik":
            belge.add_heading(icerik, level=min(4, max(1, seviye)))
        else:
            belge.add_paragraph(icerik)
    yol = Path(hedef) if hedef else Path(job_dir) / "translation.docx"
    yol.parent.mkdir(parents=True, exist_ok=True)
    belge.save(str(yol))
    return str(yol)


def _epub_bolumleri(ceviri: str) -> list[tuple[str, str]]:
    bloklar = _yapisal_bloklar(ceviri)
    if not bloklar:
        return []
    bolumler: list[tuple[str, str]] = []
    baslik = "Çeviri"
    govde: list[str] = []
    for tur, seviye, icerik in bloklar:
        if tur == "baslik" and seviye <= 2 and govde:
            bolumler.append((baslik, "".join(govde)))
            baslik, govde = icerik, []
            continue
        if tur == "baslik":
            if not govde:
                baslik = icerik
            else:
                govde.append(f"<h{min(4, max(1, seviye))}>{html.escape(icerik)}</h{min(4, max(1, seviye))}>")
        else:
            satirlar = [html.escape(s) for s in icerik.split("\n")]
            govde.append("<p>" + "<br/>".join(satirlar) + "</p>")
    if govde:
        bolumler.append((baslik, "".join(govde)))
    return bolumler


def epub_yaz(job_dir: str | Path, hedef: str | Path | None = None) -> str:
    """Tamamlanan çeviriyi bölümlenmiş EPUB olarak yazar."""
    try:
        from ebooklib import epub
    except ImportError as exc:
        raise KitapCeviriHatasi("EPUB dışa aktarımı için ebooklib gerekli.") from exc
    proje, ceviri = _ceviri_hazirla(job_dir)
    kitap = epub.EpubBook()
    kitap.set_identifier(str(proje.get("id", "pdfchat-ceviri")))
    kitap.set_title(str(proje.get("source_name", "Çeviri")))
    dil = _DIL_KODLARI.get(str(proje.get("target_lang", "")), "tr")
    kitap.set_language(dil)
    bolumler = _epub_bolumleri(ceviri) or [("Çeviri", "<p></p>")]
    icerik_listesi = []
    for sira, (baslik, govde) in enumerate(bolumler, 1):
        bolum = epub.EpubHtml(title=baslik, file_name=f"bolum_{sira}.xhtml", lang=dil)
        bolum.content = (f"<h1>{html.escape(baslik)}</h1>{govde}")
        kitap.add_item(bolum)
        icerik_listesi.append(bolum)
    kitap.toc = tuple(icerik_listesi)
    kitap.add_item(epub.EpubNcx())
    kitap.add_item(epub.EpubNav())
    kitap.spine = ["nav", *icerik_listesi]
    yol = Path(hedef) if hedef else Path(job_dir) / "translation.epub"
    yol.parent.mkdir(parents=True, exist_ok=True)
    epub.write_epub(str(yol), kitap)
    return str(yol)
