import json
import math


def indexar_jsonl(caminho):
    registros = {}
    with caminho.open(encoding="utf-8") as arquivo:
        for linha, texto in enumerate(arquivo, 1):
            try:
                registro = json.loads(texto)
                indice = registro["indice"]
                if type(indice) is not int or indice < 0:
                    raise ValueError("índice deve ser um inteiro não negativo")
            except (ValueError, TypeError, KeyError) as erro:
                raise ValueError(f"{caminho}:{linha}: registro inválido") from erro
            if indice in registros:
                raise ValueError(f"{caminho}:{linha}: índice duplicado {indice}")
            registros[indice] = registro
    return registros


def validar_vinculo_respostas(problemas, respostas):
    ausentes = respostas.keys() - problemas.keys()
    if ausentes:
        raise ValueError(f"{len(ausentes)} índices das respostas ausentes no manifesto")
    for indice, resposta in respostas.items():
        for campo in ("pergunta", "gabarito"):
            if campo not in resposta or resposta[campo] != problemas[indice].get(campo):
                raise ValueError(f"Problema {indice}: divergência de {campo}")


def validar_experimento(problemas, respostas, julgamentos, *, n_problemas, n_geracoes):
    validar_vinculo_respostas(problemas, respostas)
    faltam = respostas.keys() - julgamentos.keys()
    sobram = julgamentos.keys() - respostas.keys()
    if faltam or sobram:
        raise ValueError(f"Julgamentos ausentes: {sorted(faltam)}; excedentes: {sorted(sobram)}")
    if len(problemas) != n_problemas or problemas.keys() != respostas.keys():
        raise ValueError(f"Esperados {n_problemas} problemas com respostas")

    for indice, problema in problemas.items():
        pergunta = problema["pergunta"]
        gabarito = problema["gabarito"]
        if not isinstance(pergunta, str) or not pergunta.strip():
            raise ValueError(f"Problema {indice}: pergunta inválida")
        if type(gabarito) not in (int, float) or not math.isfinite(gabarito):
            raise ValueError(f"Problema {indice}: gabarito inválido")
        geracoes = respostas[indice].get("respostas")
        scores = julgamentos[indice].get("scores")
        if not isinstance(geracoes, list) or len(geracoes) != n_geracoes:
            raise ValueError(f"Problema {indice}: esperadas {n_geracoes} gerações")
        if not isinstance(scores, list) or len(scores) != n_geracoes:
            raise ValueError(f"Problema {indice}: esperados {n_geracoes} julgamentos")
        for geracao in geracoes:
            if not isinstance(geracao, dict) or not isinstance(geracao.get("texto"), str):
                raise ValueError(f"Problema {indice}: texto de geração inválido")
            numero = geracao.get("numero")
            if "numero" not in geracao or (
                numero is not None and (type(numero) not in (int, float) or not math.isfinite(numero))
            ):
                raise ValueError(f"Problema {indice}: número histórico inválido")
        if any(type(score) not in (int, float) or not 0 <= score <= 1 for score in scores):
            raise ValueError(f"Problema {indice}: score inválido")
