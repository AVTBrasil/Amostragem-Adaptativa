from dataclasses import dataclass
from decimal import Decimal
import math
import re


MARCADOR_FINAL = re.compile(
    r"\b(?:resposta\s+final|respostário\s+final|final\s+(?:answer|resposta))\b"
    r"(?:[ \t*_]*:|[ \t*_]*(?=$))|^[ \t]*####(?!#)",
    re.IGNORECASE | re.MULTILINE,
)
NUMERO = re.compile(
    r"(?<!\w)(?:[+−-][ \t]*(?:(?:R\$|US\$|[$€£])[ \t]*)?)?"
    r"(?:[0-9]+(?:[.,][0-9]+|[ \u00a0\u202f][0-9]{3}(?![0-9]))*|[.,][0-9]+)"
    r"(?:[eE][+−-]?[0-9]+)?(?!\w)"
)
EXPRESSAO = re.compile(
    r"(?<=[0-9])[ \t]*[+\-−*/×÷^][ \t]*(?=[0-9])|\\(?:d?frac)\s*\{"
)
GRUPOS_COM_ESPACO = re.compile(r"[1-9][0-9]{0,2}(?:[ \u00a0\u202f][0-9]{3})+(?:[.,][0-9]+)?")
FECHO_LATEX = {r"\]", r"\)", "$$"}


@dataclass(frozen=True)
class Extracao:
    valor: float | None
    estado: str
    origem: str
    motivo: str
    candidatos: tuple[str, ...]


def _normalizar_numero(token):
    token = re.sub(r"^([+−-])\s*(?:(?:R\$|US\$|[$€£])\s*)?", r"\1", token)
    token = token.replace("−", "-")
    sinal = token[0] if token[0] in "+-" else ""
    digitos = token[len(sinal):]
    if "e" in digitos.lower():
        return None
    if re.search(r"[ \u00a0\u202f]", digitos):
        if not GRUPOS_COM_ESPACO.fullmatch(digitos):
            return None
        return Decimal(sinal + re.sub(r"[ \u00a0\u202f]", "", digitos).replace(",", "."))
    if "." in digitos and "," in digitos:
        decimal = "." if digitos.rindex(".") > digitos.rindex(",") else ","
        milhares = "," if decimal == "." else "."
        inteira, fracao = digitos.rsplit(decimal, 1)
        agrupamento = rf"[1-9][0-9]{{0,2}}(?:\{milhares}[0-9]{{3}})+"
        if not re.fullmatch(agrupamento, inteira) or not fracao.isdecimal():
            return None
        digitos = inteira.replace(milhares, "") + "." + fracao
    elif "." in digitos or "," in digitos:
        separador = "." if "." in digitos else ","
        partes = digitos.split(separador)
        pode_agrupar = bool(re.fullmatch(r"[1-9][0-9]{0,2}", partes[0])) and all(
            len(parte) == 3 for parte in partes[1:]
        )
        if len(partes) == 2 and not pode_agrupar:
            digitos = ".".join(partes)
        elif len(partes) >= 3 and pode_agrupar:
            digitos = "".join(partes)
        else:
            return None
    return Decimal(sinal + digitos)


def analisar_resposta(texto):
    """Extrai um valor literal e registra os casos que exigem revisão."""
    marcadores = list(MARCADOR_FINAL.finditer(texto))
    if marcadores:
        origem = "marcador_final"
        trechos = []
        for atual, seguinte in zip(marcadores, marcadores[1:] + [None]):
            fim = seguinte.start() if seguinte else len(texto)
            trecho = texto[atual.end():fim].strip(" \n\r\t*_")
            trechos.append(re.split(r"\r?\n[ \t]*\r?\n", trecho, maxsplit=1)[0])
    else:
        origem = "ultima_linha"
        linhas = [linha.strip() for linha in texto.splitlines() if linha.strip()]
        while linhas and linhas[-1] in FECHO_LATEX:
            linhas.pop()
        trechos = linhas[-1:]

    candidatos = tuple(m.group() for trecho in trechos for m in NUMERO.finditer(trecho))
    if not candidatos:
        return Extracao(None, "sem_valor", origem, "sem_numero_no_trecho", candidatos)
    if any(EXPRESSAO.search(trecho) for trecho in trechos):
        return Extracao(None, "ambiguo", origem, "fracao_ou_expressao", candidatos)
    valores = {_normalizar_numero(token) for token in candidatos}
    if None in valores:
        return Extracao(None, "ambiguo", origem, "formato_numerico", candidatos)
    if len(valores) != 1:
        return Extracao(None, "ambiguo", origem, "multiplos_valores", candidatos)
    valor = float(valores.pop())
    if not math.isfinite(valor):
        return Extracao(None, "ambiguo", origem, "fora_do_intervalo", candidatos)
    return Extracao(valor, "extraido", origem, "", candidatos)


def extrair_resposta(texto):
    """Mantém a interface float ou None usada pelo gerador."""
    return analisar_resposta(texto).valor
