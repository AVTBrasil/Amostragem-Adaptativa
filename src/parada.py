from collections import Counter

from scipy.stats import beta


def votar(numeros):
    # Em empate, o Counter desempata pela ordem de aparição (determinístico, mas arbitrário)
    validos = [n for n in numeros if n is not None]
    return Counter(validos).most_common(1)[0][0] if validos else None


def parar(numeros, limiar=0.95):
    # Critério Beta com as duas respostas líderes (simplificação do Dirichlet do Aggarwal et al.)
    top = Counter(n for n in numeros if n is not None).most_common(2)
    if not top:
        return False

    v1 = top[0][1]
    v2 = top[1][1] if len(top) > 1 else 0
    return beta.sf(0.5, v1 + 1, v2 + 1) >= limiar


def adaptativa(numeros, limiar=0.95):
    """Retorna (resposta, gerações usadas, parou)."""
    for i in range(1, len(numeros) + 1):
        if parar(numeros[:i], limiar):
            return votar(numeros[:i]), i, True
    return votar(numeros), len(numeros), False


def adaptativa_judge(numeros, aprovacoes, limiar=0.95):
    """Retorna (resposta, gerações usadas, parou, consultas ao Judge).

    aprovacoes[j] é o veredito já salvo do Judge para a resposta j (True = aprovada).
    Quando o critério dispara, o Judge avalia a primeira resposta que defende o líder.
    Cada valor de líder é consultado no máximo uma vez.
    """
    consultados = set()
    consultas = 0

    for i in range(1, len(numeros) + 1):
        if not parar(numeros[:i], limiar):
            continue

        lider = votar(numeros[:i])
        if lider in consultados:
            continue

        consultados.add(lider)
        consultas += 1
        if aprovacoes[numeros.index(lider)]:
            return lider, i, True, consultas

    return votar(numeros), len(numeros), False, consultas


if __name__ == "__main__":
    assert votar([3, 3, 4]) == 3
    assert votar([None, None]) is None

    assert adaptativa([5] * 16, 0.95) == (5, 4, True)
    assert adaptativa([5] * 16, 0.90) == (5, 3, True)
    assert adaptativa(list(range(16))) == (0, 16, False)
    assert adaptativa([None] * 16) == (None, 16, False)

    assert adaptativa_judge([5] * 16, [True] * 16) == (5, 4, True, 1)
    assert adaptativa_judge([5] * 16, [False] * 16) == (5, 16, False, 1)
    print("ok")
