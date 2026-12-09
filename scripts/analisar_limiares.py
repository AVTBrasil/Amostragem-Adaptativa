"""Varredura retrospectiva em CPU sobre as respostas da Fase 3."""
import argparse
from collections import Counter
import csv
from dataclasses import dataclass
from functools import lru_cache
import io
import json
from math import comb

from scripts.auditar_extracao import RAIZ, SAIDA, carregar_experimento, comparar, serializar
from scripts.recalcular_fase3 import REVISAO, RESULTADOS, aplicar_politicas, validar_revisao
from src.config import LIMIARES_COMPARACAO, LIMIAR_APROVACAO, MAX_AMOSTRAS, TAMANHOS_FIXOS
from src.metricas import acertou
from src.proveniencia import indexar_jsonl


BETAS = (.70, .75, .80, .85, .90, .95, .97, .99)
JUDGES = (.3, .5, .7, .9)
EXEMPLOS = (517, 693, 687)
DESTINO = SAIDA.parent
PREFIXO = "FASE3_PROMPT_04_06_"


@lru_cache(maxsize=None)
def prob_beta(v1, v2):
    n = v1 + v2 + 1
    return sum(comb(n, k) for k in range(v1 + 1)) / 2**n


@dataclass(frozen=True)
class Passo:
    numero: float | None
    votos: tuple
    lider: float | None
    v1: int
    v2: int
    beta: float | None
    primeira_posicao: int | None
    score: float | None


def trajetoria(numeros, scores):
    votos = Counter()
    posicoes = {}
    passos = []
    for i, (numero, _) in enumerate(zip(numeros, scores, strict=True)):
        if numero is not None:
            votos[numero] += 1
            posicoes.setdefault(numero, i)
        if not votos:
            passos.append(Passo(numero, (), None, 0, 0, None, None, None))
            continue
        ranking = tuple(votos.most_common())
        lider, v1 = ranking[0]
        v2 = ranking[1][1] if len(ranking) > 1 else 0
        pos = posicoes[lider]
        passos.append(Passo(numero, ranking, lider, v1, v2, prob_beta(v1, v2), pos + 1, scores[pos]))
    return passos


def eventos(passos, limiar_beta, limiar_judge):
    consultados = set()
    aceito = False
    for passo in passos:
        if aceito:
            yield "não alcançado"
        elif passo.beta is None or passo.beta < limiar_beta:
            yield "beta abaixo"
        elif limiar_judge is None:
            aceito = True
            yield "beta aceito"
        elif passo.lider in consultados:
            yield "líder já consultado"
        else:
            consultados.add(passo.lider)
            aceito = passo.score >= limiar_judge
            yield "judge aceitou" if aceito else "judge vetou"


def carregar():
    respostas = carregar_experimento(RAIZ)
    original = SAIDA.read_bytes()
    if serializar(comparar(respostas)) != original:
        raise ValueError("Derivado do Prompt 02 divergente")
    extracoes = [json.loads(l) for l in original.splitlines()]
    decisoes = [json.loads(l) for l in REVISAO.read_bytes().splitlines()]
    textos = {(i, p): g["texto"] for i, r in respostas.items() for p, g in enumerate(r["respostas"], 1)}
    revisao = validar_revisao(extracoes, decisoes, textos)
    valores = aplicar_politicas(extracoes, revisao)["corrigida"]
    julgamentos = indexar_jsonl(RAIZ / "data/julgamentos_judge.jsonl")
    return {
        i: (tuple(valores[i, p][0] for p in range(1, MAX_AMOSTRAS + 1)),
            tuple(julgamentos[i]["scores"]), r["gabarito"])
        for i, r in respostas.items()
    }


def classificar(dados):
    linhas = []
    for escopo in ("extraíveis", "pendências como negativas"):
        rotulos = [
            (acertou(numero, gabarito), score)
            for numeros, scores, gabarito in dados.values()
            for numero, score in zip(numeros, scores, strict=True)
            if numero is not None or escopo != "extraíveis"
        ]
        total = len(rotulos)
        for limiar in JUDGES:
            cm = Counter((positivo, score >= limiar) for positivo, score in rotulos)
            vp, vn, fp, fn = (cm[True, True], cm[False, False], cm[False, True], cm[True, False])
            linhas.append(dict(
                escopo=escopo, analise="principal" if escopo == "extraíveis" and limiar == LIMIAR_APROVACAO else "exploratória",
                limiar_judge=limiar, n=total, excluidas=len(dados) * MAX_AMOSTRAS - total,
                positivos=vp + fn, negativos=vn + fp, vp=vp, vn=vn, fp=fp, fn=fn,
                acuracia=(vp + vn) / total, recall=vp / (vp + fn),
                precisao=vp / (vp + fp) if vp + fp else None, especificidade=vn / (vn + fp),
            ))
    return linhas


def varrer(dados, trajetorias):
    configuracoes = [(k, None, None) for k in TAMANHOS_FIXOS]
    configuracoes += [(None, b, j) for b in BETAS for j in (None, *JUDGES)]
    linhas = []
    total = len(dados)
    for k, b, j in configuracoes:
        c = Counter()
        for i, passos in trajetorias.items():
            gabarito = dados[i][2]
            n = k or MAX_AMOSTRAS
            if b is not None:
                trilha = tuple(eventos(passos, b, j))
                primeiro_beta = next((p for p, s in enumerate(passos, 1) if s.beta is not None and s.beta >= b), None)
                c["beta_ate_15"] += primeiro_beta is not None and primeiro_beta < MAX_AMOSTRAS
                n = next((p for p, e in enumerate(trilha, 1) if e in ("beta aceito", "judge aceitou")), n)
                aceitou = trilha[n - 1] in ("beta aceito", "judge aceitou")
                c["aceites_no_passo_16"] += aceitou and n == MAX_AMOSTRAS
                c["beta_no_passo_16"] += n == MAX_AMOSTRAS and passos[-1].beta is not None and passos[-1].beta >= b
                c["primeiro_beta_no_passo_16"] += primeiro_beta == MAX_AMOSTRAS
                c["consultas"] += sum(e in ("judge aceitou", "judge vetou") for e in trilha)
                antecipada = aceitou and n < MAX_AMOSTRAS
                c["paradas_antecipadas"] += antecipada
                c["paradas_antecipadas_incorretas"] += antecipada and not acertou(passos[n - 1].lider, gabarito)
            ok = acertou(passos[n - 1].lider, gabarito)
            ok16 = acertou(passos[-1].lider, gabarito)
            c["acertos"] += ok
            c["ganhos_vs_fixa16"] += ok and not ok16
            c["perdas_vs_fixa16"] += ok16 and not ok
            c["geracoes_totais"] += n
        principal = k is not None or (b in LIMIARES_COMPARACAO and j in (None, LIMIAR_APROVACAO))
        nome = f"fixa {k}" if k else f"adaptativa{'+judge' if j is not None else ''} {b}"
        economia = MAX_AMOSTRAS * total - c["geracoes_totais"]
        linhas.append(dict(
            analise="principal" if principal else "exploratória", estrategia=nome, k=k, limiar_beta=b, limiar_judge=j,
            problemas=total, acertos=c["acertos"], acuracia=c["acertos"] / total, ganhos_vs_fixa16=c["ganhos_vs_fixa16"],
            perdas_vs_fixa16=c["perdas_vs_fixa16"], geracoes_totais=c["geracoes_totais"],
            geracoes_medias=c["geracoes_totais"] / total, geracoes_economizadas=economia,
            economia_simulada=economia / (MAX_AMOSTRAS * total), beta_ate_15=c["beta_ate_15"],
            beta_sem_aceite_ate_15=c["beta_ate_15"] - c["paradas_antecipadas"],
            paradas_antecipadas=c["paradas_antecipadas"], paradas_antecipadas_incorretas=c["paradas_antecipadas_incorretas"],
            beta_no_passo_16=c["beta_no_passo_16"], primeiro_beta_no_passo_16=c["primeiro_beta_no_passo_16"],
            aceites_no_passo_16=c["aceites_no_passo_16"], consultas_judge_totais=c["consultas"],
        ))
    return linhas


def exemplos(dados, trajetorias):
    linhas = []
    for i in EXEMPLOS:
        passos = trajetorias[i]
        trilhas = {
            f"beta_{b}_judge_{j}": tuple(eventos(passos, b, j))
            for b in LIMIARES_COMPARACAO for j in (None, LIMIAR_APROVACAO)
        }
        for p, passo in enumerate(passos, 1):
            acoes = {nome: trilha[p - 1] for nome, trilha in trilhas.items()}
            if p == MAX_AMOSTRAS:
                acoes = {nome: f"{acao} / voto final" if acao not in (
                    "não alcançado", "beta aceito", "judge aceitou") else acao for nome, acao in acoes.items()}
            linhas.append(dict(
                indice=i, passo=p, gabarito=dados[i][2], numero=passo.numero, votos=json.dumps(passo.votos),
                lider=passo.lider, v1=passo.v1, v2=passo.v2, prob_beta=passo.beta,
                posicao_primeiro_voto_lider=passo.primeira_posicao, score_desse_voto=passo.score, **acoes,
            ))
    return linhas


def conferir_principal(linhas):
    with RESULTADOS.open(encoding="utf-8", newline="") as arquivo:
        anterior = {r["estrategia"]: r for r in csv.DictReader(arquivo) if r["politica"] == "corrigida"}
    principais = {r["estrategia"]: r for r in linhas if r["analise"] == "principal"}
    if principais.keys() != anterior.keys():
        raise ValueError("Estratégias principais divergentes do Prompt 03")
    campos = (
        "problemas", "acertos", "acuracia", "geracoes_totais", "geracoes_medias", "economia_simulada",
        "paradas_antecipadas", "paradas_antecipadas_incorretas", "beta_no_passo_16",
        "primeiro_beta_no_passo_16", "aceites_no_passo_16", "consultas_judge_totais",
    )
    for nome, r in principais.items():
        for campo in campos:
            if r[campo] != float(anterior[nome][campo]):
                raise ValueError(f"Resultado principal divergente em {nome}: {campo}")


def escrever(nome, linhas, verificar):
    arq = DESTINO / f"{PREFIXO}{nome}.csv"
    texto = io.StringIO(newline="")
    writer = csv.DictWriter(texto, fieldnames=list(linhas[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(linhas)
    conteudo = texto.getvalue().encode("utf-8")
    if verificar:
        if arq.read_bytes() != conteudo:
            raise ValueError(f"CSV divergente: {arq}")
    else:
        with arq.open("xb") as saida:
            saida.write(conteudo)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verificar", action="store_true")
    args = parser.parse_args()
    dados = carregar()
    trajetorias = {i: trajetoria(numeros, scores) for i, (numeros, scores, _) in dados.items()}
    linhas = varrer(dados, trajetorias)
    conferir_principal(linhas)
    escrever("simulacao", linhas, args.verificar)
    escrever("judge", classificar(dados), args.verificar)
    escrever("exemplos", exemplos(dados, trajetorias), args.verificar)


if __name__ == "__main__":
    main()
