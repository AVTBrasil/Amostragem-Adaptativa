import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from src.config import ARQUIVO_JULGAMENTOS_JUDGE, ARQUIVO_RESPOSTAS
from src.dados import ler_jsonl
from src.judge import carregar_judge, julgar_todas


def main():
    registros = ler_jsonl(ARQUIVO_RESPOSTAS)

    # Teste rápido: python -m scripts.julgar 3  (julga só os 3 primeiros problemas)
    if len(sys.argv) > 1:
        registros = registros[: int(sys.argv[1])]

    ARQUIVO_JULGAMENTOS_JUDGE.parent.mkdir(parents=True, exist_ok=True)
    tokenizer, modelo = carregar_judge()
    julgar_todas(registros, ARQUIVO_JULGAMENTOS_JUDGE, tokenizer, modelo)


if __name__ == "__main__":
    main()