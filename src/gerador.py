import json

import torch
from tqdm.auto import tqdm
from transformers import AutoModelForCausalLM, AutoTokenizer

from src.config import (
    GERADOR_ID,
    MAX_AMOSTRAS,
    MAX_NEW_TOKENS,
    TEMPERATURA_GERADOR,
)
from src.dados import garantir_quebra_de_linha, indices_feitos
from src.extracao import extrair_resposta


def carregar_gerador():
    tokenizer = AutoTokenizer.from_pretrained(GERADOR_ID)
    modelo = AutoModelForCausalLM.from_pretrained(
        GERADOR_ID, device_map="cuda", torch_dtype=torch.float16
    )
    return tokenizer, modelo


def gerar_respostas(tokenizer, modelo, pergunta, k=MAX_AMOSTRAS):
    prompt = pergunta + "\n\nResolva passo a passo. Termine com: Resposta final: <número>"
    inputs = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}],
        add_generation_prompt=True,
        return_tensors="pt",
        return_dict=True,
    ).to(modelo.device)

    with torch.no_grad():
        saidas = modelo.generate(
            **inputs,
            max_new_tokens=MAX_NEW_TOKENS,
            do_sample=True,
            temperature=TEMPERATURA_GERADOR,
            num_return_sequences=k,
            pad_token_id=tokenizer.eos_token_id,
        )

    n = inputs["input_ids"].shape[-1]
    return tokenizer.batch_decode(saidas[:, n:], skip_special_tokens=True)


def gerar_todas(problemas, caminho, tokenizer, modelo, k=MAX_AMOSTRAS):
    feitos = indices_feitos(caminho)
    garantir_quebra_de_linha(caminho)

    with open(caminho, "a", encoding="utf-8") as f:
        for p in tqdm(problemas):
            if p["indice"] in feitos:
                continue
            textos = gerar_respostas(tokenizer, modelo, p["pergunta"], k)
            registro = {
                **p,
                "respostas": [
                    {"texto": t, "numero": extrair_resposta(t)} for t in textos
                ],
            }
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
            f.flush()