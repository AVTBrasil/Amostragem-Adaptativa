import json
import math
from pathlib import Path
import random
import re


GABARITO_GSM8K = re.compile(r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?")

def ler_jsonl(caminho):
    registros = []
    with open(caminho, 'r', encoding='utf-8') as f:
        for linha in f:
            linha = linha.strip()
            if not linha:
                continue
            try:
                registros.append(json.loads(linha))
            except json.JSONDecodeError:
                continue  # linha corrompida ou cortada por queda no meio da escrita
    return registros

def gravar_jsonl(caminho, registros):
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, 'w', encoding='utf-8') as f:
        for r in registros:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

def carregar_gsm8k_test():
    from datasets import load_dataset

    return load_dataset("openai/gsm8k", "main")["test"]

def carregar_mt_bench():
    from datasets import load_dataset

    return load_dataset("lmsys/mt_bench_human_judgments")

def extrair_gabarito(answer):
    if not isinstance(answer, str):
        raise ValueError("A solução do GSM8K deve ser texto")
    linhas = answer.strip().splitlines()
    if not linhas or not linhas[-1].lstrip().startswith("####"):
        raise ValueError("Delimitador #### ausente na última linha da solução GSM8K")
    texto = linhas[-1].lstrip()[4:].strip()
    if not GABARITO_GSM8K.fullmatch(texto):
        raise ValueError(f"Gabarito GSM8K inválido após ####: {texto!r}")
    valor = float(texto.replace(",", ""))
    if not math.isfinite(valor):
        raise ValueError("Gabarito GSM8K fora do intervalo numérico")
    return valor

def sortear_indices(tamanho, n, seed):
    rng = random.Random(seed)
    return sorted(rng.sample(range(tamanho), n))

def montar_problemas(split, indices):
    return [
        {
            'indice': i,
            'pergunta': split[i]['question'],
            'gabarito': extrair_gabarito(split[i]['answer'])
        }
        for i in indices
    ]

def carregar_problemas():
    from src.config import ARQUIVO_PROBLEMAS, N_PROBLEMAS, SEED

    if ARQUIVO_PROBLEMAS.exists():
        return ler_jsonl(ARQUIVO_PROBLEMAS)

    split = carregar_gsm8k_test()
    indices = sortear_indices(len(split), N_PROBLEMAS, SEED)
    problemas = montar_problemas(split, indices)
    gravar_jsonl(ARQUIVO_PROBLEMAS, problemas)
    return problemas

def indices_feitos(caminho):
    feitos = set()
    if not caminho.exists():
        return feitos
    with open(caminho, "r", encoding="utf-8") as f:
        for linha in f:
            try:
                feitos.add(json.loads(linha)["indice"])
            except json.JSONDecodeError:
                continue  # linha cortada por queda no meio da escrita
    return feitos


def garantir_quebra_de_linha(caminho):
    if caminho.exists() and caminho.stat().st_size > 0:
        with open(caminho, "rb") as f:
            f.seek(-1, 2)
            termina_em_quebra = f.read(1) == b"\n"
        if not termina_em_quebra:
            with open(caminho, "a", encoding="utf-8") as f:
                f.write("\n")
