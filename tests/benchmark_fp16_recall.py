"""aday-43: fp16-depolama recall-ölçümü (#2 'normed' önerisinin ŞART-giri).

Gerçek FastEmbed modeli (paraphrase-multilingual-MiniLM-L12-v2, 384-boyut)
ile: fp32 taban-gerçek karşısında (a) fp16-depolama turunculama, (b) yerinde
fp32 normalizasyon denkliği ölçülür. Karar-ekşiği: recall@10 = 1.0 VE
maks-skor-delta <= 1e-3 her iki yolda.

Koşum: cd src && ../..venv/bin/python ../tests/benchmark_fp16_recall.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path.cwd()))

KONULAR = [
    ("kitap", "Kitaplar ve kitapların dünyası hakkında ayrıntılı yazılar yer alıyor."),
    ("deniz", "Deniz kıyısındaki kasabada balıkçılık ana geçim kaynağıdır."),
    ("orman", "Orman ekosisteminde ağaç türleri yıl içinde değişim gösterir."),
    ("dağ", "Dağ köylerinde yaşam koşulları kış aylarında zorlaşır."),
    ("göç", "Kuş göçü mevsimleri bölgede turizmi de etkiliyor."),
    ("ekonomi", "Yerel ekonomi tarım ve el sanatlarına dayanmaktadır."),
    ("eğitim", "Köy okulunda eğitim gören çocuklar şehre taşınıyor."),
    ("sağlık", "Sağlık ocağı haftada iki gün hizmet vermektedir."),
    ("ulaşım", "Yol çalışmalarından sonra köye ulaşım kolaylaştı."),
    ("tarım", "Sera kurulumu için devlet desteği verildiği açıklandı."),
]
BAGLAC = ["Ayrıca", "Bununla birlikte", "Buna ek olarak", "Öte yandan",
          "Sonuç olarak", "Bu doğrultuda", "Buna göre", "Ne var ki"]


def paragraf(konu_adi: str, konu_metni: str, sira: int) -> str:
    bag = BAGLAC[sira % len(BAGLAC)]
    return (f"{konu_metni} {bag} {konu_adi} konusunda {sira}. paragraf "
            f"okuyucuya ayrıntılı bilgi verir; ölçüm {sira} için örnek cümle "
            f"biter. {konu_metni}")


def kurpus_korpus() -> tuple[list[str], list[tuple[str, str]]]:
    parcalar: list[str] = []
    etiketler: list[tuple[str, str]] = []
    for ad, metin in KONULAR:
        for i in range(30):
            parcalar.append(paragraf(ad, metin, i))
            etiketler.append((ad, str(i)))
    # yakın-tekrar baskısı: son paragrafların küçük-değişik kopyaları
    for i in range(0, 60, 2):
        parcalar.append(parcalar[i] + " Küçük bir ek.")
        etiketler.append(etiketler[i])
    return parcalar, etiketler


def sorular() -> list[tuple[str, str]]:
    return [(ad, f"{ad} hakkında neler yazıyor?" if ad != "göç" else "Kuş göçü ne zaman başlıyor?")
            for ad, _m in KONULAR]


def en_iyi_10(matris: np.ndarray, sorgu: np.ndarray, benzer: str) -> np.ndarray:
    if benzer == "ip":
        skor = matris @ sorgu
    else:  # cosine (raw)
        norm = np.linalg.norm(matris, axis=1)
        qn = np.linalg.norm(sorgu)
        skor = (matris @ sorgu) / np.maximum(norm * qn, 1e-12)
    return np.argsort(-skor)[:10], skor


def main() -> None:
    from pdfchat_models import fastembed_kwargs
    from fastembed import TextEmbedding

    model = TextEmbedding(**{k: v for k, v in fastembed_kwargs(threads=2).items()
                             if k != "specific_model_path"})
    parcalar, _etiketler = kurpus_korpus()
    soru_listesi = sorular()
    t0 = time.perf_counter()
    ham = np.array(list(model.embed(parcalar)), dtype=np.float32)
    q_vecs = {ad: np.array(list(model.embed([metin])))[0].astype(np.float32)
              for ad, metin in soru_listesi}
    sure = time.perf_counter() - t0
    n, d = ham.shape
    print(f"korpus {n}×{d} ({sure:.1f} s); fp32={ham.nbytes/2**20:.1f} MB, "
          f"fp16={ham.astype(np.float16).nbytes/2**20:.1f} MB")

    rapor: list[str] = []
    # (a) fp16-depolama: normalize-edilmiş vektörler fp16'ya iner (önerilen yama)
    normlu = ham / np.maximum(np.linalg.norm(ham, axis=1, keepdims=True), 1e-12)
    normlu16 = normlu.astype(np.float16).astype(np.float32)  # depolama-turu
    # (b) yerinde-fp32-normalizasyon (fp16'sız)
    # (c) fallback-yolu fp16: HAM vektörler fp16 saklanır, sorguda upcast+cosine
    ham16 = ham.astype(np.float16).astype(np.float32)

    ip_r10 = c_r10 = fb_r10 = 0
    ip_dmax = c_dmax = fb_dmax = 0.0
    c_siralamayla_aynı = True
    for ad, _metin in soru_listesi:
        q = q_vecs[ad]
        qn = q / (np.linalg.norm(q) + 1e-10)
        taban_ip, skor_ip = en_iyi_10(normlu, qn, "ip")
        test_ip, skor_t = en_iyi_10(normlu16, qn, "ip")
        ip_r10 += len(set(taban_ip) & set(test_ip))
        ip_dmax = max(ip_dmax, float(np.abs(skor_ip[taban_ip] - skor_t[test_ip]).max()))
        # yerinde-fp32: cosine(raw) taban vs cosine(normalize) — denklik
        taban_c, _ = en_iyi_10(ham, q, "cosine")
        test_c, _ = en_iyi_10(normlu, q, "cosine")
        c_r10 += len(set(taban_c) & set(test_c))
        c_siralamayla_aynı &= bool(np.array_equal(taban_c, test_c))
        # fallback-fp16: raw-fp16 upcast cosine vs fp32 cosine
        taban_f, skor_f = en_iyi_10(ham, q, "cosine")
        test_f, skor_ft = en_iyi_10(ham16, q, "cosine")
        fb_r10 += len(set(taban_f) & set(test_f))
        fb_dmax = max(fb_dmax, float(np.abs(skor_f[taban_f] - skor_ft[test_f]).max()))

    toplam = len(soru_listesi) * 10
    rapor.append(f"fp16-IP recall@10: {ip_r10}/{toplam}; maks-skör-delta: {ip_dmax:.2e}")
    rapor.append(f"yerinde-fp32 denklik recall@10: {c_r10}/{toplam}; "
                 f"sıralama-birebir: {c_siralamayla_aynı}")
    rapor.append(f"fallback-fp16 cosine recall@10: {fb_r10}/{toplam}; "
                 f"maks-skor-delta: {fb_dmax:.2e}")
    esik_ok = (ip_r10 == toplam and c_r10 == toplam and fb_r10 == toplam
               and ip_dmax <= 1e-3 and fb_dmax <= 1e-3)
    rapor.append(f"EKŞİK: {'GEÇTİ' if esik_ok else 'GEÇMEDİ'} "
                 "(recall=1.0 ve delta<=1e-3)")
    print("\n".join(rapor))


if __name__ == "__main__":
    main()
