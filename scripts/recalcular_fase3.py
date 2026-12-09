import argparse
from collections import Counter
import csv
from dataclasses import dataclass
import io
import json
import math

from scripts.auditar_extracao import RAIZ, SAIDA, carregar_experimento, comparar, serializar
from src.config import LIMIARES_COMPARACAO, MAX_AMOSTRAS, TAMANHOS_FIXOS
from src.metricas import (
    acertou, adaptativa_com_judge, adaptativa_por_concordancia, anexar_aprovacoes, fixa,
)
from src.parada import adaptativa, parar
from src.proveniencia import indexar_jsonl


REVISAO = SAIDA.with_name("FASE3_PROMPT_03_revisao.jsonl")
RESULTADOS = SAIDA.with_name("FASE3_PROMPT_03_resultados.csv")
MOTIVOS = {
    "resolvido": {
        "quantidade", "conclusao", "equacao", "notacao", "zero", "unidade_colada",
        "fracao", "moeda_composta", "revisao_explicita",
    },
    "ambiguo": {"multiplos_sem_preferencia", "escalas_alternativas", "notacao_inconclusiva"},
    "invalido": {"truncado_ou_inacabado", "recusa_ou_conclusao_sem_quantidade", "resposta_condicional"},
}


def chave(linha):
    return linha["indice"], linha["posicao"]


def validar_revisao(extracoes, decisoes, textos):
    pendentes = {chave(r): r["estado"] for r in extracoes if r["estado"] != "extraido"}
    revisao = {}
    for decisao in decisoes:
        par = chave(decisao)
        if par in revisao:
            raise ValueError(f"Revisão duplicada em {par}")
        if par not in pendentes or decisao["estado_p02"] != pendentes[par]:
            raise ValueError(f"Revisão não corresponde a uma pendência do Prompt 02 em {par}")
        estado, valor = decisao["estado"], decisao["valor"]
        if decisao["motivo"] not in MOTIVOS.get(estado, ()):
            raise ValueError(f"Motivo incompatível com estado em {par}")
        if estado == "resolvido":
            if type(valor) not in (int, float) or not math.isfinite(valor):
                raise ValueError(f"Valor resolvido inválido em {par}")
        elif valor is not None:
            raise ValueError(f"Valor preenchido para pendência em {par}")
        linhas = textos[par].splitlines()
        numero, trecho = decisao["linha"], decisao["evidencia"]
        if not 1 <= numero <= len(linhas) or not trecho or trecho not in linhas[numero - 1]:
            raise ValueError(f"Evidência textual inválida em {par}")
        revisao[par] = decisao
    if revisao.keys() != pendentes.keys():
        raise ValueError(f"Faltam {len(pendentes.keys() - revisao.keys())} revisões")
    return revisao


def aplicar_politicas(extracoes, revisao):
    politicas = {nome: {} for nome in ("original", "prompt02", "corrigida", "sensibilidade_legado")}
    for extracao in extracoes:
        par = chave(extracao)
        antigo, novo = extracao["anterior"], extracao["corrigido"]
        antigo_estado = "invalido" if antigo is None else "extraido"
        p02_estado = "invalido" if extracao["estado"] == "sem_valor" else extracao["estado"]
        principal = revisao.get(par)
        estado = principal["estado"] if principal else p02_estado
        valor = principal["valor"] if principal else novo
        reutiliza = estado in ("ambiguo", "invalido") and antigo is not None
        politicas["original"][par] = (antigo, antigo_estado, False)
        politicas["prompt02"][par] = (novo, p02_estado, False)
        politicas["corrigida"][par] = (valor, estado, False)
        politicas["sensibilidade_legado"][par] = (antigo if reutiliza else valor, estado, reutiliza)
    return politicas


@dataclass(frozen=True)
class Desfecho:
    acerto: bool
    geracoes: int
    antecipada: bool
    aceite_passo_16: bool
    beta_passo_16: bool
    primeiro_beta_passo_16: bool
    consultas: int
    consultas_passo_16: int
    sem_resposta: bool


def simular(registro, estrategia, limiar=None):
    resposta, n, aceito, consultas = estrategia(registro)
    antecipada = aceito and n < MAX_AMOSTRAS
    no_limite = n == MAX_AMOSTRAS and limiar is not None
    beta_no_limite = False
    primeiro_beta_no_limite = False
    consultas_no_limite = 0
    if no_limite:
        numeros = [g["numero"] for g in registro["respostas"]]
        beta_no_limite = parar(numeros, limiar)
        if beta_no_limite:
            primeiro_beta_no_limite = not adaptativa(numeros[:-1], limiar)[2]
            if consultas:
                # Reaplica a estratégia ao prefixo para detectar uma consulta nova no passo 16.
                prefixo = {**registro, "respostas": registro["respostas"][:-1]}
                consultas_no_limite = consultas - estrategia(prefixo)[3]
    return Desfecho(
        acertou(resposta, registro["gabarito"]), n, antecipada, aceito and no_limite,
        beta_no_limite, primeiro_beta_no_limite, consultas, consultas_no_limite, resposta is None,
    )


def resumir(nome, politica, desfechos, originais, valores):
    total = len(desfechos)
    geracoes = sum(d.geracoes for d in desfechos)
    economizadas = total * MAX_AMOSTRAS - geracoes
    consultas = sum(d.consultas for d in desfechos)
    estados = Counter(estado for _, estado, _ in valores.values())
    antecipadas = sum(d.antecipada for d in desfechos)
    no_limite = sum(d.aceite_passo_16 for d in desfechos)
    erros_antecipados = sum(d.antecipada and not d.acerto for d in desfechos)
    erros_no_limite = sum(d.aceite_passo_16 and not d.acerto for d in desfechos)
    return {
        "politica": politica,
        "estrategia": nome,
        "problemas": total,
        "acertos": sum(d.acerto for d in desfechos),
        "acuracia": sum(d.acerto for d in desfechos) / total,
        "ganhos_pareados": sum(d.acerto and not o.acerto for d, o in zip(desfechos, originais, strict=True)),
        "perdas_pareadas": sum(o.acerto and not d.acerto for d, o in zip(desfechos, originais, strict=True)),
        "geracoes_totais": geracoes,
        "geracoes_medias": geracoes / total,
        "geracoes_economizadas": economizadas,
        "economia_simulada": economizadas / (total * MAX_AMOSTRAS),
        "paradas_antecipadas": antecipadas,
        "paradas_antecipadas_incorretas": erros_antecipados,
        "beta_no_passo_16": sum(d.beta_passo_16 for d in desfechos),
        "primeiro_beta_no_passo_16": sum(d.primeiro_beta_passo_16 for d in desfechos),
        "aceites_no_passo_16": no_limite,
        "aceites_incorretos_no_passo_16": erros_no_limite,
        "consultas_judge_totais": consultas,
        "consultas_judge_medias": consultas / total,
        "consultas_judge_no_passo_16": sum(d.consultas_passo_16 for d in desfechos),
        "respostas_invalidas": estados["invalido"],
        "respostas_ambiguas": estados["ambiguo"],
        "geracoes_sem_voto": sum(n is None for n, _, _ in valores.values()),
        "preenchimentos_legados": sum(preenchido for _, _, preenchido in valores.values()),
        "decisoes_sem_resposta": sum(d.sem_resposta for d in desfechos),
    }


def recalcular(registros, politicas):
    estrategias = [(f"fixa {k}", fixa(k), None) for k in TAMANHOS_FIXOS]
    for limiar in LIMIARES_COMPARACAO:
        estrategias.extend([
            (f"adaptativa {limiar}", adaptativa_por_concordancia(limiar), limiar),
            (f"adaptativa+judge {limiar}", adaptativa_com_judge(limiar), limiar),
        ])
    originais = {}
    linhas = []
    for politica, valores in politicas.items():
        dados = [
            {
                **reg,
                "respostas": [
                    {**g, "numero": valores[reg["indice"], posicao][0]}
                    for posicao, g in enumerate(reg["respostas"], 1)
                ],
            }
            for reg in registros
        ]
        for nome, estrategia, limiar in estrategias:
            desfechos = [simular(reg, estrategia, limiar) for reg in dados]
            if politica == "original":
                originais[nome] = desfechos
            linhas.append(resumir(nome, politica, desfechos, originais[nome], valores))
    return linhas


def conferir_original(linhas, historico):
    originais = {r["estrategia"]: r for r in linhas if r["politica"] == "original"}
    oficiais = {r["estrategia"]: r for r in historico}
    if originais.keys() != oficiais.keys():
        raise ValueError("Estratégias divergentes do CSV oficial")
    for nome, reg in originais.items():
        esperado = oficiais[nome]
        conferido = {
            "acuracia": reg["acuracia"],
            "geracoes_medias": reg["geracoes_medias"],
            "paradas": reg["paradas_antecipadas"] + reg["aceites_no_passo_16"],
            "paradas_incorretas": reg["paradas_antecipadas_incorretas"] + reg["aceites_incorretos_no_passo_16"],
            "consultas_judge_medias": reg["consultas_judge_medias"],
        }
        for campo, valor in conferido.items():
            if valor != float(esperado[campo]):
                raise ValueError(f"CSV oficial divergente em {nome}, {campo}: {valor} ≠ {esperado[campo]}")


def gerar_csv():
    respostas = carregar_experimento(RAIZ)
    p02 = SAIDA.read_bytes()
    extracoes = [json.loads(linha) for linha in p02.splitlines()]
    if serializar(comparar(respostas)) != p02:
        raise ValueError("O derivado do Prompt 02 diverge do processamento verificado")
    decisoes = [json.loads(linha) for linha in REVISAO.read_bytes().splitlines()]
    textos = {
        (indice, posicao): g["texto"]
        for indice, reg in respostas.items()
        for posicao, g in enumerate(reg["respostas"], 1)
    }
    revisao = validar_revisao(extracoes, decisoes, textos)
    julgamentos = indexar_jsonl(RAIZ / "data/julgamentos_judge.jsonl")
    registros = anexar_aprovacoes(respostas.values(), julgamentos.values())
    linhas = recalcular(registros, aplicar_politicas(extracoes, revisao))
    with (RAIZ / "resultados.csv").open(newline="", encoding="utf-8") as arquivo:
        conferir_original(linhas, csv.DictReader(arquivo))
    saida = io.StringIO(newline="")
    escritor = csv.DictWriter(saida, fieldnames=list(linhas[0]), lineterminator="\n")
    escritor.writeheader()
    escritor.writerows(linhas)
    return saida.getvalue().encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description="Recalcula os resultados usando o arquivo histórico.")
    parser.add_argument("--verificar", action="store_true", help="reproduz e confere o CSV derivado")
    args = parser.parse_args()
    conteudo = gerar_csv()
    if args.verificar:
        if RESULTADOS.read_bytes() != conteudo:
            parser.error("O CSV derivado difere do recálculo")
    else:
        with RESULTADOS.open("xb") as destino:
            destino.write(conteudo)
    print(f"{RESULTADOS.name} validado contra os dados históricos.")


if __name__ == "__main__":
    main()
