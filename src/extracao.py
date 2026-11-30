import re


def extrair_resposta(texto):
    """Extrai o valor numérico final de uma resposta gerada pelo modelo."""
    padrao_num = r"-?\d+(?:[.,]\d+)?"

    resposta = re.search(r"Resposta final:(.*)", texto, flags=re.IGNORECASE | re.DOTALL)
    if resposta:
        trecho = resposta.group(1).replace(",", "")
        numeros = re.findall(padrao_num, trecho)
        if numeros:
            return float(numeros[0])

    numeros = re.findall(padrao_num, texto.replace(",", ""))
    if numeros:
        return float(numeros[-1])
    return None
