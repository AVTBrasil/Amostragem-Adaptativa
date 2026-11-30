import json
import random
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from tqdm.auto import tqdm

from src.config import (
    ARQUIVO_RESPOSTAS,
    ARQUIVO_VALIDACAO_JUDGE,
    N_AMOSTRAS_GSM8K,
    N_PARES_MTBENCH,
    SEED,
)
from src.dados import carregar_mt_bench, ler_jsonl
from src.judge import carregar_judge, comparar_par, julgar_solucao
from src.metricas import acertou

LIMIARES_TESTE = (0.3, 0.5, 0.7, 0.9)


def montar_par(linha):
    conv_a, conv_b = linha["conversation_a"], linha["conversation_b"]
    pergunta = conv_a[0]["content"]
    if linha["turn"] == 2:
        pergunta += "\n\nFollow-up question: " + conv_a[2]["content"]
    return pergunta, conv_a[-1]["content"], conv_b[-1]["content"]


def validar_mt_bench(tokenizer, modelo):
    ds = carregar_mt_bench()["human"]
    pares = [linha for linha in ds if linha["winner"] != "tie"]
    pares = random.Random(SEED).sample(pares, min(N_PARES_MTBENCH, len(pares)))

    concordam = {1: 0, 2: 0}
    totais = {1: 0, 2: 0}
    consistentes = 0
    escolhas_primeira_posicao = 0

    for linha in tqdm(pares):
        pergunta, resp_a, resp_b = montar_par(linha)

        p_ab = comparar_par(tokenizer, modelo, pergunta, resp_a, resp_b)  # prob. de A
        p_ba = comparar_par(tokenizer, modelo, pergunta, resp_b, resp_a)  # prob. de B

        vencedor_ab = "model_a" if p_ab > 0.5 else "model_b"
        vencedor_ba = "model_b" if p_ba > 0.5 else "model_a"
        escolhas_primeira_posicao += (p_ab > 0.5) + (p_ba > 0.5)
        consistentes += vencedor_ab == vencedor_ba

        p_a = (p_ab + (1 - p_ba)) / 2
        previsto = "model_a" if p_a > 0.5 else "model_b"
        turno = linha["turn"]
        totais[turno] += 1
        concordam[turno] += previsto == linha["winner"]

    n = len(pares)
    return {
        "n_pares": n,
        "concordancia_humanos": sum(concordam.values()) / n,
        "concordancia_turno_1": concordam[1] / max(totais[1], 1),
        "concordancia_turno_2": concordam[2] / max(totais[2], 1),
        "consistencia_troca_de_ordem": consistentes / n,
        "taxa_escolha_primeira_posicao": escolhas_primeira_posicao / (2 * n),
    }


def validar_gsm8k(tokenizer, modelo):
    corretas, incorretas = [], []
    for reg in ler_jsonl(ARQUIVO_RESPOSTAS):
        for r in reg["respostas"]:
            item = (reg["pergunta"], r["texto"])
            if acertou(r["numero"], reg["gabarito"]):
                corretas.append(item)
            elif r["numero"] is not None:
                incorretas.append(item)

    n = min(N_AMOSTRAS_GSM8K, len(corretas), len(incorretas))
    rng = random.Random(SEED)
    corretas = rng.sample(corretas, n)
    incorretas = rng.sample(incorretas, n)

    scores_corretas = [julgar_solucao(tokenizer, modelo, p, t) for p, t in tqdm(corretas)]
    scores_incorretas = [julgar_solucao(tokenizer, modelo, p, t) for p, t in tqdm(incorretas)]

    por_limiar = {}
    for limiar in LIMIARES_TESTE:
        por_limiar[str(limiar)] = {
            "aprova_corretas": sum(s >= limiar for s in scores_corretas) / n,
            "rejeita_incorretas": sum(s < limiar for s in scores_incorretas) / n,
        }

    return {
        "n_por_classe": n,
        "score_medio_corretas": sum(scores_corretas) / n,
        "score_medio_incorretas": sum(scores_incorretas) / n,
        "por_limiar": por_limiar,
    }


def main():
    ARQUIVO_VALIDACAO_JUDGE.parent.mkdir(parents=True, exist_ok=True)
    tokenizer, modelo = carregar_judge()

    resultado = {
        "mt_bench": validar_mt_bench(tokenizer, modelo),
        "gsm8k": validar_gsm8k(tokenizer, modelo),
    }

    with open(ARQUIVO_VALIDACAO_JUDGE, "w", encoding="utf-8") as f:
        json.dump(resultado, f, indent=2, ensure_ascii=False)
    print(json.dumps(resultado, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()