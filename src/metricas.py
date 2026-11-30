import pandas as pd

from src.config import LIMIAR_APROVACAO, TOLERANCIA_GABARITO
from src.parada import adaptativa, adaptativa_judge, votar


def acertou(resposta, gabarito):
    return resposta is not None and abs(resposta - gabarito) < TOLERANCIA_GABARITO


def numeros_de(reg):
    return [r["numero"] for r in reg["respostas"]]


def anexar_aprovacoes(registros, julgamentos, limiar=LIMIAR_APROVACAO):
    scores_por_indice = {j["indice"]: j["scores"] for j in julgamentos}
    return [
        {**reg, "aprovacoes": [s >= limiar for s in scores_por_indice[reg["indice"]]]}
        for reg in registros
    ]


def fixa(k):
    def estrategia(reg):
        return votar(numeros_de(reg)[:k]), k, False, 0
    return estrategia


def adaptativa_por_concordancia(limiar):
    def estrategia(reg):
        resp, n, parou = adaptativa(numeros_de(reg), limiar)
        return resp, n, parou, 0
    return estrategia


def adaptativa_com_judge(limiar):
    def estrategia(reg):
        return adaptativa_judge(numeros_de(reg), reg["aprovacoes"], limiar)
    return estrategia


def avaliar(registros, estrategia):
    acertos, geracoes, consultas = [], [], []
    paradas = paradas_incorretas = 0

    for reg in registros:
        resp, n, parou, c = estrategia(reg)
        ok = acertou(resp, reg["gabarito"])
        acertos.append(ok)
        geracoes.append(n)
        consultas.append(c)
        if parou:
            paradas += 1
            if not ok:
                paradas_incorretas += 1

    total = len(registros)
    return {
        "acuracia": sum(acertos) / total,
        "geracoes_medias": sum(geracoes) / total,
        "paradas": paradas,
        "paradas_incorretas": paradas_incorretas,
        "consultas_judge_medias": sum(consultas) / total,
    }


def tabela(registros, estrategias):
    linhas = []
    for nome, estrategia in estrategias.items():
        linhas.append({"estrategia": nome, **avaliar(registros, estrategia)})
    return pd.DataFrame(linhas)