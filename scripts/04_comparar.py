import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from src.config import (
    ARQUIVO_JULGAMENTOS_JUDGE,
    ARQUIVO_RESPOSTAS,
    ARQUIVO_RESULTADOS_CSV,
    LIMIARES_COMPARACAO,
    TAMANHOS_FIXOS,
)
from src.dados import ler_jsonl
from src.metricas import (
    adaptativa_com_judge,
    adaptativa_por_concordancia,
    anexar_aprovacoes,
    fixa,
    tabela,
)


def main():
    registros = ler_jsonl(ARQUIVO_RESPOSTAS)

    julgamentos = []
    if ARQUIVO_JULGAMENTOS_JUDGE.exists():
        julgamentos = [j for j in ler_jsonl(ARQUIVO_JULGAMENTOS_JUDGE) if "scores" in j]

    tem_judge = bool(julgamentos)
    if tem_judge:
        indices_julgados = {j["indice"] for j in julgamentos}
        registros = [r for r in registros if r["indice"] in indices_julgados]
        registros = anexar_aprovacoes(registros, julgamentos)

    estrategias = {f"fixa {k}": fixa(k) for k in TAMANHOS_FIXOS}
    for limiar in LIMIARES_COMPARACAO:
        estrategias[f"adaptativa {limiar}"] = adaptativa_por_concordancia(limiar)
        if tem_judge:
            estrategias[f"adaptativa+judge {limiar}"] = adaptativa_com_judge(limiar)

    resultado = tabela(registros, estrategias)
    print(f"problemas avaliados: {len(registros)}")
    print(resultado.round(3).to_string())

    ARQUIVO_RESULTADOS_CSV.parent.mkdir(parents=True, exist_ok=True)
    resultado.to_csv(ARQUIVO_RESULTADOS_CSV, index=False)


if __name__ == "__main__":
    main()