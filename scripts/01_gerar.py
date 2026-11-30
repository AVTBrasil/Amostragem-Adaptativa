import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from src.config import ARQUIVO_RESPOSTAS
from src.dados import carregar_problemas
from src.gerador import carregar_gerador, gerar_todas


def main():
    ARQUIVO_RESPOSTAS.parent.mkdir(parents=True, exist_ok=True)
    problemas = carregar_problemas()
    tokenizer, modelo = carregar_gerador()
    gerar_todas(problemas, ARQUIVO_RESPOSTAS, tokenizer, modelo)


if __name__ == "__main__":
    main()