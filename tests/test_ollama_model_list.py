"""Aday 19: Ollama Cloud model listesi API-adı disiplini.

Kanıt: ollama.com/docs (Cloud) — API isteklerinde /api/tags'in döndürdüğü ad
kullanılır; ":cloud" soneki yalnız Ollama App/CLI içindir. 2026-11-10 canlı
tags: gpt-oss:120b, gpt-oss:20b, gemma4:31b, deepseek-v4.1-flash, ... Eski
listedeki "-cloud" sonekli ve emekli adlar (llama3.x, gemma2, mistral:cloud)
geçersizdi. Bu test liste disiplinini sabitler (canlı ağ çağrısı yapmaz).
"""

from __future__ import annotations

import pdf_chat_app_v44 as a


def test_ollama_model_listesinde_cloud_soneki_yok():
    for m in a.PROVIDERS["ollama"]["models"]:
        assert ":cloud" not in m and not m.endswith("-cloud"), (
            f"API model adında cloud soneki olamaz: {m}"
        )


def test_ollama_ilk_model_gpt_oss_120b_ve_canli_tags_kumesi():
    modeller = a.PROVIDERS["ollama"]["models"]
    assert modeller[0] == "gpt-oss:120b"
    # 2026-11-10 canlı /api/tags çekirdeği (docs örneği gemma4:31b dahil).
    canli = {"gpt-oss:120b", "gpt-oss:20b", "gemma4:31b", "deepseek-v4.1-flash"}
    assert canli <= set(modeller)


def test_emekli_adlar_listeye_geri_donmemis():
    yasak = {"gpt-oss:30b-cloud", "llama3.3:70b-cloud", "llama3.1:70b-cloud",
             "llama3.2:cloud", "mistral:cloud", "gemma2:cloud"}
    assert not (yasak & set(a.PROVIDERS["ollama"]["models"]))
