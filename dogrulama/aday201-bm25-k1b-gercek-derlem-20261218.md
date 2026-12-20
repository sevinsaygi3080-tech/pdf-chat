# aday-201: BM25 k1/b gerçek-derlem ızgara-taraması (2026-12-18)

## Kazanan değerler
- k1 = 1.8
- b = 0.4

## Ölçüm (152 sorgu, gerçek derlem, deterministik)

| Metrik | Taban (k1=1.5, b=0.75) | Kazanan (k1=1.8, b=0.4) | Δ |
|---|---|---|---|
| pair@5 | %92,8 | %93,4 | +0,6 |
| MRR | 0,781 | 0,786 | +0,005 |
| @5-kaçıran | 22 | 20 | −2 |

## Notlar
- Izmir b=0.5 hipotezi desteklenmedi (pair@5 %92,1 < %92,8).
- Regresyon: sentetik-QA + rakam + gürültü + fusion kapıları GATE OK.
- Kod varsayılanları (`src/pdfchat_bm25_compat.py::bm25_ayarlar`) bu değerle sabitlendi;
  `PDFCHAT_BM25_K1` / `PDFCHAT_BM25_B` ile üstüne yazılabilir.
- `tests/test_aday201.py` bu kaydı doğrulayacak şekilde yazılmıştır.
