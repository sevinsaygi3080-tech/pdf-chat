"""Çevrimdışı sayfa çevirisi — Argos/OPUS-MT CTranslate2 paketleri.

Çevrimdışı modda "sayfayı İngilizce'ye çevir" istekleri için yerel sinir
makine çevirisi (NMT). Temel kurallar:

- Paketler YALNIZCA kullanıcı onayıyla indirilir (GGUF politikasıyla
  aynı: otomatik indirme yok); birincil kaynak başarısızsa Drive aynası
  denenir — her iki kaynak da aynı SHA-256 piniyle doğrulanır.
- Her paket URL + boyut + SHA-256 ile pinlidir; indirme birebir doğrulanır.
- Paketler ``data/system/translate/<kaynak>_<hedef>/`` altına açılır; data
  klasörü başka kuruluşa taşındığında diskten doğrulanır, yeniden
  indirilmez (taşınabilir veri kuralı).
- Doğrudan paketi olmayan yönler İngilizce üzerinden pivot edilir
  (it→tr: it→en + en→tr; iki ayrı yerel model, ağ erişimi yok).
- Cümle bölme için SpaCy xx_sent_ud_sm kullanılır (çağıran geçirirse);
  geçirilmezse noktalama tabanlı yedek bölücü.
- Ağ erişimi yalnızca ``paket_indir`` içindedir; çevirinin kendisi
  tamamen yereldir.

Desteklenen çiftler (Argos paket indeksi, sürümlü, SHA-256 pinli):
    tr→en, en→tr  (translate-*-1_5 paketleri)
    it→en, en→it  (translate-*-1_0 paketleri)
Pivot ile it→tr ve tr→it de bu dört paketle karşılanır.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import shutil
import threading
import zipfile
from pathlib import Path

from pdfchat_ayna import AynaHata as _AynaHata
from pdfchat_ayna import pinli_indir as _ayna_pinli_indir
from pdfchat_models import system_dir

log = logging.getLogger(__name__)

# ── Pinli paket manifesti ──────────────────────────────────────────
# URL'ler Argos resmî paket deposudur (argos-net.com). boyut bayt,
# sha256 tam dosya özetidir; kurulum öncesi birebir doğrulanır.
PAKETLER: dict[str, dict] = {
    "tr_en": {
        "url": "https://argos-net.com/v1/translate-tr_en-1_5.argosmodel",
        "ayna": "https://drive.usercontent.google.com/download?id=1y_a-EXD0M_BJBIClXNyYtfJfbKiAcX3D&export=download&confirm=t",
        "boyut": 120561223,
        "sha256": "15217905586561fac843efb5730aabff9a1534d5a9aa3f6ebcc0f9641394ac2d",
        "kaynak": "tr", "hedef": "en",
    },
    "en_tr": {
        "url": "https://argos-net.com/v1/translate-en_tr-1_5.argosmodel",
        "ayna": "https://drive.usercontent.google.com/download?id=1zNdbuF8p6oiuMR9TP5nWbn8GwLVFsSZI&export=download&confirm=t",
        "boyut": 124742526,
        "sha256": "2d553a00880a0c21dea5b1c375535659e6bf18c9bf2ce9847c2a2fd2ff50316a",
        "kaynak": "en", "hedef": "tr",
    },
    "it_en": {
        "url": "https://argos-net.com/v1/translate-it_en-1_0.argosmodel",
        "ayna": "https://drive.usercontent.google.com/download?id=1Ftm64P7bEsHLSEGpPAeCA_-4SDzPWF-k&export=download&confirm=t",
        "boyut": 87190224,
        "sha256": "d2dd23b8b702f612b8127f07c7a0391f5f2a8b93344e6ddc9dd93c81824e85cb",
        "kaynak": "it", "hedef": "en",
    },
    "en_it": {
        "url": "https://argos-net.com/v1/translate-en_it-1_0.argosmodel",
        "ayna": "https://drive.usercontent.google.com/download?id=17nyR6xcPZqFWu1bqaDj0lIIrFyHkEVU-&export=download&confirm=t",
        "boyut": 87660780,
        "sha256": "dde2180001a47904ecbbd688a41e35db8a040e4fd5b52e4f29b4bb499516ab32",
        "kaynak": "en", "hedef": "it",
    },
}

# Arayüzdeki dil adları → ISO kodu (çevrimdışı motorun desteklediği üçlü)
DIL_KODLARI: dict[str, str] = {
    "türkçe": "tr", "turkce": "tr", "tr": "tr", "turkish": "tr",
    "ingilizce": "en", "english": "en", "en": "en",
    "italyanca": "it", "italian": "it", "it": "it",
}

DIL_ADLARI: dict[str, str] = {"tr": "Türkçe", "en": "İngilizce", "it": "İtalyanca"}

# Dil tanıma için küçük, deterministik imza kümeleri (sayfa uzunluğu metin
# için yeterli; kısa/karışık metinde None döner ve çağıran yön sorar).
_DIL_STOPWORDS: dict[str, frozenset[str]] = {
    "tr": frozenset("ve bir bu için ile olarak daha çok ama veya olduğu gibi kadar sonra önce içinde Ancak için de da ki mi ne".split()),
    "en": frozenset("the and of to in is are for with that this it as be on was were not have has from at by an or".split()),
    "it": frozenset("di che il la per con una del della sono non più anche nella dello questo questa essere come alla lei".split()),
}
_DIL_KARAKTERLER: dict[str, str] = {
    "tr": "ğışçöüĞİŞÇÖÜıİ",
    "it": "àèéìòùÀÈÉÌÒÙ",
}


class CeviriPaketiHata(RuntimeError):
    """Paket indirme/açma/doğrulama hatası — kullanıcıya gösterilebilir."""


class CeviriMotoruHata(RuntimeError):
    """Çeviri motoru (ctranslate2/sentencepiece) kullanılamıyor."""


def translate_kok() -> Path:
    """Çeviri paketlerinin kalıcı kökü: data/system/translate/."""
    return system_dir() / "translate"


def paket_dir(cift: str) -> Path:
    """Tek paketin kurulu dizini (model/ + sentencepiece.model)."""
    return translate_kok() / cift


def paket_durumu(cift: str) -> str:
    """Paket kurulum durumu: 'yüklü' / 'yok' / 'bozuk'.

    Taşınabilir veri kuralı: tek doğrulama disktir; ağa bakılmaz.
    """
    d = paket_dir(cift)
    if not d.exists():
        return "yok"
    model = d / "model" / "model.bin"
    spm = d / "sentencepiece.model"
    if model.is_file() and model.stat().st_size > 0 and spm.is_file() and spm.stat().st_size > 0:
        return "yüklü"
    return "bozuk"


def durum_ozeti() -> dict[str, str]:
    """Tüm pinli paketlerin durumları (preloader raporu için; indirme yapmaz)."""
    return {cift: paket_durumu(cift) for cift in PAKETLER}


def dil_kodu(adi: str | None) -> str | None:
    """'İngilizce'/'ingilizce'/'en' → 'en'; desteklenmiyorsa None.

    Türkçe İ'nin lower() bileşik noktası (i̇) normalize edilir.
    """
    return DIL_KODLARI.get((adi or "").strip().lower().replace("i\u0307", "i"))


def gerekli_ciftler(kaynak: str, hedef: str) -> list[str]:
    """Kaynak→hedef için kurulması gereken paket çiftleri.

    Doğrudan paket varsa tek çift; yoksa İngilizce pivotu için iki çift.
    """
    if kaynak == hedef or kaynak not in DIL_ADLARI or hedef not in DIL_ADLARI:
        return []
    dogrudan = f"{kaynak}_{hedef}"
    if dogrudan in PAKETLER:
        return [dogrudan]
    return [f"{kaynak}_en", f"en_{hedef}"]


def _zip_kok_bul(names: list[str]) -> str:
    """Zip içinden paket kök önekini bulur (model/model.bin'i kapsayan dizin).

    v1.0 paketleri '<cift>/model/...' düz düzen; v1.5 paketleri
    'translate-<cift>-<surum>/model/...' iç içe düzen kullanır.
    """
    for name in names:
        parts = name.split("/")
        if len(parts) >= 2 and parts[-2] == "model" and parts[-1] == "model.bin":
            return "/".join(parts[:-2])
    raise CeviriPaketiHata(
        "Paket içeriği beklenmedik biçimde (model/model.bin bulunamadı); "
        "paket bozulmuş olabilir."
    )


def _onbellek_arsivi_gecerli(yol: Path, sha256: str, boyut: int) -> bool:
    if yol.is_symlink() or not yol.is_file():
        return False
    try:
        if yol.stat().st_size != boyut:
            return False
        ozet = hashlib.sha256()
        with yol.open("rb") as fh:
            for parca in iter(lambda: fh.read(1024 * 1024), b""):
                ozet.update(parca)
        return ozet.hexdigest() == sha256
    except OSError:
        return False


def _arsivi_onbellege_yaz(parca: Path, hedef: Path) -> None:
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_name(f".{hedef.name}.{os.getpid()}.tmp")
    try:
        shutil.copyfile(parca, gecici)
        if hedef.is_dir() and not hedef.is_symlink():
            shutil.rmtree(hedef)
        os.replace(gecici, hedef)
    finally:
        try:
            if gecici.exists() or gecici.is_symlink():
                gecici.unlink()
        except OSError:
            pass


def paket_indir(cift: str, progress=None, *,
                onbellek: str | Path | None = None) -> str:
    """Pinli paketi indirir (birincil kaynak + Drive aynası) ve data altına kurar.

    progress: opsiyonel ``callback(yslenen_bayt, toplam_bayt)``; yalnız
    bilgi amaçlıdır, kurulumu etkilemez. Dönüş: 'indirildi'.
    Zaten kuruluysa ağa hiç çıkmadan 'yüklü' döner. ``onbellek`` verilirse
    SHA-256 doğrulamalı ham paket arşivi oraya yazılır ve sonraki çağrılarda
    ağa çıkmadan oradan kullanılır.
    """
    if cift not in PAKETLER:
        raise CeviriPaketiHata(f"Bilinmeyen çeviri paketi: {cift}")
    durum = paket_durumu(cift)
    if durum == "yüklü":
        return "yüklü"
    bilgi = PAKETLER[cift]
    kok = translate_kok()
    kok.mkdir(parents=True, exist_ok=True)

    onbellek_yolu = (Path(onbellek).expanduser() / f"{cift}.argosmodel"
                     if onbellek else None)
    hedef_dir = kok / cift
    staging = kok / f".{cift}.kuruluyor-{os.getpid()}"
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)

    # İndirme parçası staging DIŞINDA tutulur: staging kurulumla
    # yeniden adlandırıldığında ham paket kurulu dizine sızmasın
    # (çift başına ~120 MB disk israfı — 2026-11-09 denetim bulgusu).
    parca = kok / f".{cift}.indirme-{os.getpid()}.argosmodel"
    try:
        if (onbellek_yolu is not None and _onbellek_arsivi_gecerli(
                onbellek_yolu, bilgi["sha256"], bilgi["boyut"])):
            log.info("Çeviri paketi yerel önbellekten kullanılıyor: %s", cift)
            shutil.copyfile(onbellek_yolu, parca)
        else:
            log.info("Çeviri paketi indiriliyor: %s (%.0f MB)", cift, bilgi["boyut"] / (1024 * 1024))
            # Birincil kaynak (argos-net) + Drive aynası; ikisi de aynı SHA-256
            # piniyle doğrulanır — kaynak değişimi içerik değişimi olamaz.
            try:
                _ayna_pinli_indir(
                    parca, bilgi["sha256"], bilgi["boyut"],
                    [bilgi["url"], bilgi.get("ayna")], progress=progress)
            except _AynaHata as exc:
                raise CeviriPaketiHata(str(exc)) from exc
            if onbellek_yolu is not None:
                try:
                    _arsivi_onbellege_yaz(parca, onbellek_yolu)
                except OSError as exc:
                    log.warning("Çeviri paketi önbelleğe yazılamadı (%s): %s",
                                cift, exc)
        _paketi_ac(parca, staging, hedef_dir)
        log.info("Çeviri paketi kuruldu: %s → %s", cift, hedef_dir)
        return "indirildi"
    finally:
        # Geçici parça + staging her durumda temizlenir; hedef dizine
        # başarılı taşırma sonrası staging zaten boştur.
        try:
            if parca.exists():
                parca.unlink()
        except OSError:
            pass
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)


def _paketi_ac(parca: Path, staging: Path, hedef_dir: Path) -> None:
    """Doğrulanmış .argosmodel zip'ini standart düzene açar.

    Standart düzen: <hedef>/model/model.bin, <hedef>/model/shared_vocabulary.txt,
    <hedef>/sentencepiece.model. stanza/ (cümle bölücü) açılmaz — uygulama
    SpaCy xx_sent_ud_sm kullanır. zip-slip'e karşı üye yolları denetlenir.
    """
    with zipfile.ZipFile(parca) as zf:
        names = zf.namelist()
        kok = _zip_kok_bul(names)
        on_ek = kok + "/"
        gerekli = [f"{on_ek}sentencepiece.model", f"{on_ek}model/model.bin"]
        for g in gerekli:
            if g not in names:
                raise CeviriPaketiHata(f"Paket içinde zorunlu dosya eksik: {g}")
        for name in names:
            if not name.startswith(on_ek) or name == on_ek:
                continue
            kalan = name[len(on_ek):]
            if kalan.startswith("stanza/") or kalan == "stanza":
                continue
            hedef_yol = (staging / kalan).resolve()
            # Aday 20 (#7): startswith kardeş-önefi (…-evil) kabul ediyordu.
            if not hedef_yol.is_relative_to(staging.resolve()):
                raise CeviriPaketiHata("Paket içinde güvenli olmayan dosya yolu.")
            if name.endswith("/"):
                hedef_yol.mkdir(parents=True, exist_ok=True)
                continue
            hedef_yol.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(name) as kaynak_dosya, open(hedef_yol, "wb") as cikti:
                shutil.copyfileobj(kaynak_dosya, cikti)
    # Doğrulama STAGING üzerindedir: hedefteki bozuk eski kuruluş (ör. yarı
    # kalan indirme) sağlam yeni paketi reddettirmemeli — onu ezerek geçeriz.
    model_bin = staging / "model" / "model.bin"
    spm_dosya = staging / "sentencepiece.model"
    if not (model_bin.is_file() and model_bin.stat().st_size > 0
            and spm_dosya.is_file() and spm_dosya.stat().st_size > 0):
        raise CeviriPaketiHata("Paket açıldı ama zorunlu dosyalar eksik kaldı.")
    if hedef_dir.exists():
        shutil.rmtree(hedef_dir, ignore_errors=True)
    hedef_dir.parent.mkdir(parents=True, exist_ok=True)
    staging.rename(hedef_dir)


# ── Dil tanıma ─────────────────────────────────────────────────────
_KELIME_AYIR = re.compile(r"[^\W\d_]+", re.UNICODE)


def metin_dili(metin: str) -> str | None:
    """Sayfa metninin dilini tahmin eder: 'tr' / 'en' / 'it' / None.

    Belirleyici değil: durak sözcük sayımı + karakter imzası toplamı;
    eşik altında None döner (çağıran yönü kullanıcıya sorabilir).
    """
    if not metin or len(metin.strip()) < 20:
        return None
    kelimeler = [w.lower() for w in _KELIME_AYIR.findall(metin)]
    if not kelimeler:
        return None
    skorlar: dict[str, int] = {}
    for dil, stopwords in _DIL_STOPWORDS.items():
        skor = sum(2 for k in kelimeler if k in stopwords)
        karakterler = _DIL_KARAKTERLER.get(dil, "")
        if karakterler:
            skor += sum(1 for ch in metin if ch in karakterler)
        skorlar[dil] = skor
    en_iyi = max(skorlar, key=lambda d: skorlar[d])
    if skorlar[en_iyi] < 3:
        return None
    return en_iyi


# ── Cümle bölme ────────────────────────────────────────────────────
_CUMLE_BOL = re.compile(r"(?<=[.!?…])\s+")


def _cumlelere_bol_regex(paragraf: str) -> list[str]:
    parcalar = [p.strip() for p in _CUMLE_BOL.split(paragraf.strip()) if p.strip()]
    return parcalar or ([paragraf.strip()] if paragraf.strip() else [])


def _paragraf_cumleleri(paragraf: str, spacy_nlp=None) -> list[str]:
    """Paragrafı cümlelere böler; SpaCy varsa onu, yoksa regexi kullanır."""
    if not paragraf.strip():
        return []
    if spacy_nlp is not None:
        try:
            doc = spacy_nlp(paragraf)
            sonuc = [s.text.strip() for s in doc.sents if s.text.strip()]
            if sonuc:
                return sonuc
        except Exception:
            log.debug("SpaCy cümle bölme başarısız; regex yedeğine düşüldü", exc_info=True)
    return _cumlelere_bol_regex(paragraf)


# ── Motor ──────────────────────────────────────────────────────────
_CUNKU_BASINA = 8          # tek translate_batch çağrısındaki cümle sayısı
_EN_COK_KOD_COZME = 512    # uzun cümlelerde kesilmeyi önler
_kilit = threading.Lock()  # ct2 Translator evre-safe değil; serileştir


class YerelCeviri:
    """Pinli Argos paketleri üzerinde tamamen yerel çeviri motoru.

    Kullanım:
        motor = YerelCeviri()
        ceviri, yol = motor.cevir(metin, hedef="en", spacy_nlp=nlp)
        motor.kapat()
    """

    def __init__(self) -> None:
        self._motorlar: dict[str, tuple] = {}
        self._aktif = True

    def kapat(self) -> None:
        """Yüklü modelleri bellekten indirir (idle-Unload desenine uyum)."""
        self._aktif = False
        self._motorlar.clear()

    def _yukle(self, cift: str):
        if cift in self._motorlar:
            return self._motorlar[cift]
        try:
            import ctranslate2
        except ImportError as exc:
            raise CeviriMotoruHata(
                f"ctranslate2 yüklenemedi ({exc}). pip install ctranslate2 — "
                "Docker/AppImage kullanıyorsanız imajı/AppImage'i yeniden "
                "üretin (derleme bu içe aktarmayı zorunlu kılar)."
            ) from exc
        try:
            import sentencepiece
        except ImportError as exc:
            raise CeviriMotoruHata(
                f"sentencepiece yüklenemedi ({exc}). pip install sentencepiece — "
                "Docker/AppImage kullanıyorsanız imajı/AppImage'i yeniden üretin."
            ) from exc
        d = paket_dir(cift)
        if paket_durumu(cift) != "yüklü":
            raise CeviriPaketiHata(f"Çeviri paketi kurulu değil: {cift} ({d})")
        translator = ctranslate2.Translator(
            str(d / "model"), inter_threads=1, intra_threads=max(1, (os.cpu_count() or 2) // 2)
        )
        spm = sentencepiece.SentencePieceProcessor(
            model_file=str(d / "sentencepiece.model")
        )
        self._motorlar[cift] = (translator, spm)
        log.info("Çeviri paketi belleğe yüklendi: %s", cift)
        return self._motorlar[cift]

    def _cevir_yon(self, cift: str, cumleler: list[str]) -> list[str]:
        if not cumleler:
            return []
        translator, spm = self._yukle(cift)
        girdi = [spm.encode(c, out_type=str) for c in cumleler]
        cikti: list[str] = []
        with _kilit:
            for i in range(0, len(girdi), _CUNKU_BASINA):
                kutu = girdi[i:i + _CUNKU_BASINA]
                sonuclar = translator.translate_batch(
                    kutu,
                    max_decoding_length=_EN_COK_KOD_COZME,
                    disable_unk=True,
                )
                for son in sonuclar:
                    cikti.append(spm.decode(son.hypotheses[0]))
        return cikti

    def cevir(self, metin: str, hedef: str, kaynak: str | None = None,
              spacy_nlp=None, progress=None) -> tuple[str, str]:
        """Metni hedef dile çevirir. Dönüş: (çeviri, kullanılan yol).

        yol örn. 'tr→en' veya 'it→en→tr' (pivot). kaynak None ise metinden
        tahmin edilir; tahmin edilemezse CeviriMotoruHata fırlatır.
        """
        if not self._aktif:
            raise CeviriMotoruHata("Çeviri motoru kapatıldı.")
        if hedef not in DIL_ADLARI:
            raise CeviriMotoruHata(
                f"Çevrimdışı çeviri {hedef!r} dilini desteklemiyor "
                f"(desteklenen: Türkçe, İngilizce, İtalyanca)."
            )
        metin = metin.strip()
        if not metin:
            return "", f"?→{hedef}"
        if kaynak is None:
            kaynak = metin_dili(metin)
        if kaynak is None:
            raise CeviriMotoruHata(
                "Sayfa metninin dili tanınamadı; kaynağı açıkça belirtin "
                "(örn. 'Türkçeden İngilizceye çevir')."
            )
        if kaynak == hedef:
            return metin, f"{kaynak}→{hedef}"

        adimlar = gerekli_ciftler(kaynak, hedef)
        for cift in adimlar:
            if paket_durumu(cift) != "yüklü":
                raise CeviriPaketiHata(f"Çeviri paketi kurulu değil: {cift}")

        paragraflar = [p.strip() for p in re.split(r"\n\s*\n", metin) if p.strip()]
        yol = "→".join([kaynak] + (["en"] if len(adimlar) == 2 else []) + [hedef])

        def _ilerle(yapilan: int):
            if progress is not None:
                try:
                    progress(yapilan, len(paragraflar))
                except Exception:
                    log.debug("İlerleme geri çağrısı hata verdi", exc_info=True)

        cikti_paragraflar: list[str] = []
        yapilan = 0
        for paragraf in paragraflar:
            cumleler = _paragraf_cumleleri(paragraf, spacy_nlp)
            mevcut = list(cumleler)
            for cift in adimlar:
                mevcut = self._cevir_yon(cift, mevcut)
            cikti_paragraflar.append(" ".join(mevcut))
            yapilan += 1
            _ilerle(yapilan)
        return "\n\n".join(cikti_paragraflar), yol
