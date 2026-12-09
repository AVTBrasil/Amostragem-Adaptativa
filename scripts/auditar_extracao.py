import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from src.extracao import analisar_resposta
from src.proveniencia import indexar_jsonl, validar_experimento


RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "docs/auditorias/FASE3_PROMPT_02_extracao.jsonl"


def carregar_experimento(raiz):
    dados = raiz / "data"
    historico = dados / "historico"
    metadados = json.loads((historico / "proveniencia.json").read_bytes())
    for caminho, esperado in metadados["sha256"].items():
        if sha256((raiz / caminho).read_bytes()).hexdigest() != esperado:
            raise ValueError(f"SHA-256 divergente em {caminho}")

    problemas = indexar_jsonl(historico / "problems.jsonl")
    respostas = indexar_jsonl(dados / "respostas.jsonl")
    julgamentos = indexar_jsonl(dados / "julgamentos_judge.jsonl")
    validar_experimento(
        problemas, respostas, julgamentos,
        n_problemas=metadados["n_problemas"],
        n_geracoes=metadados["n_geracoes_por_problema"],
    )
    sorteio = json.loads((historico / "dados.json").read_bytes())
    indices = sorteio["indices"]
    if len(indices) != sorteio["n_problemas"] or len(indices) != len(problemas) or set(indices) != problemas.keys():
        raise ValueError("Índices históricos divergentes entre dados.json e o manifesto")
    return respostas


def comparar(respostas):
    for indice, problema in respostas.items():
        for posicao, resposta in enumerate(problema["respostas"], 1):
            nova = analisar_resposta(resposta["texto"])
            yield {
                "indice": indice,
                "posicao": posicao,
                "anterior": resposta["numero"],
                "corrigido": nova.valor,
                "estado": nova.estado,
                "mudou": nova.valor != resposta["numero"],
                "origem": nova.origem,
                "motivo": nova.motivo,
                "candidatos": nova.candidatos,
            }


def serializar(registros):
    return "".join(
        json.dumps(registro, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
        for registro in registros
    ).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description="Compara a extração em respostas históricas verificadas.")
    parser.add_argument("--verificar", action="store_true", help="confere o derivado existente byte a byte")
    args = parser.parse_args()
    registros = list(comparar(carregar_experimento(RAIZ)))
    conteudo = serializar(registros)
    if args.verificar:
        if SAIDA.read_bytes() != conteudo:
            parser.error("O derivado não corresponde à extração atual")
    else:
        with SAIDA.open("xb") as arquivo:
            arquivo.write(conteudo)
    estados = Counter(r["estado"] for r in registros)
    mudaram = sum(r["mudou"] for r in registros)
    print(json.dumps({
        "total": len(registros),
        "iguais": len(registros) - mudaram,
        "mudaram": mudaram,
        "estados": estados,
    }))


if __name__ == "__main__":
    main()
