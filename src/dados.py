import json
from pathlib import Path
import random
from datasets import load_dataset
from src.config import N_PROBLEMAS, ARQUIVO_PROBLEMAS, SEED
# carregamento do gsm8k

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
    return load_dataset("openai/gsm8k", "main")["test"]

def carregar_mt_bench():
    return load_dataset("lmsys/mt_bench_human_judgments")

def extrair_gabarito(answer):
    texto = answer.split('#####')[-1].strip()
    return float(texto.replace(',', ''))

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