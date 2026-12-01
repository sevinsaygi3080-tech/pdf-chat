# ÜÇÜNCÜ TARAF BİLDİRİMLERİ (THIRD PARTY NOTICES)

Bu paket, aşağıdaki üçüncü-taraf açık-kaynak bileşenlerini içerir/kullanır.
Bu bileşenler KENDİ lisanslarına tabidir; paketin ana lisansı (LICENSE —
özel-ticari EULA) bu lisansları etkilemez. Liste 2026-11-17 tarihinde kurulu
paketlerin paket-meta-verilerinden otomatik üretilmiştir (kanıt-yöntemi;
tahmin-yok — sürüm-bağımlı olabilir).

## Zorunlu bağımlılıklar (requirements.txt)

| Paket | Lisans (paket-meta-verisi) |
|---|---|
| customtkinter | Creative Commons Zero v1.0 Universal |
| tkinterweb | MIT |
| pypdfium2 | BSD-3-Clause, Apache-2.0, dependency licenses |
| pypdf | (meta-verisi-boş) |
| requests | Apache-2.0 |
| cohere | MIT |
| mistune | BSD-3-Clause |
| tomli-w | MIT License |
| python-docx | MIT |
| odfpy | Apache Software License |
| beautifulsoup4 | MIT License |
| Markdown | (meta-verisi-boş) |
| striprtf | BSD License |
| chardet | LGPL |
| Pillow | (meta-verisi-boş) |
| diskcache | Apache 2.0 |
| numpy | Copyright (c) 2005-2024, NumPy Developers.  All rights reser |
| rank-bm25 | Apache2.0 |
| bm25s | MIT License |
| tiktoken | MIT License  Copyright (c) 2022 OpenAI, Shantanu Jain  Permi |
| nltk | Apache License, Version 2.0 |
| zeyrek | MIT license |
| spacy | MIT |
| fastembed | Apache License |
| ctranslate2 | MIT |
| sentencepiece | (meta-verisi-boş) |
| tkinterdnd2 | MIT License |
| keyring | (meta-verisi-boş) |

## İsteğe bağlı bağımlılıklar (requirements-optional.txt — yalnız istekle kurulur)

| Paket | Lisans (paket-meta-verisi) |
|---|---|
| rapidfuzz | BULUNAMADI (kurulu-değil) |
| pymupdf4llm | (meta-verisi-boş) |
| fpdf2 | BULUNAMADI (kurulu-değil) |
| pytesseract | BULUNAMADI (kurulu-değil) |
| pypdfium2 | BSD-3-Clause, Apache-2.0, dependency licenses |
| EbookLib | GNU Affero General Public License v3 or later (AGPLv3+) |

**AGPL NOTU (aday-91 F6+F7):** İsteğe-bağlı listede iki AGPL bileşen vardır
ve ikisi de yalnız kullanıcı bilinçli olarak kurarsa ortamda bulunur:
`pymupdf4llm` (kendi bağımlılığı **PyMuPDF — AGPL-3.0**) ve `EbookLib`
(**AGPLv3+**; kurulu-kopyasının LICENSE.txt'sinden birebir kanıtlandı;
aday-91 F7'de zorunlu-listeden isteğe-bağlıya taşındı — kullanıcı-kararı).
**Zorunlu-bağımlılık-ağacında AGPL bileşen YOKTUR** (F1→F6 göç kanıtı:
tests/test_aday91.py).
