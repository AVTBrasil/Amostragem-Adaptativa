import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from src.dados import carregar_problemas
from src.proveniencia import indexar_jsonl, validar_vinculo_respostas


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifesto", type=Path, help="Manifesto de problemas para retomar um arquivo de respostas")
    args = parser.parse_args()

    # Valida a amostra antes de carregar qualquer modelo ou escrever respostas.
    from src.config import ARQUIVO_PROBLEMAS, ARQUIVO_RESPOSTAS

    caminho_manifesto = args.manifesto or ARQUIVO_PROBLEMAS
    if args.manifesto is None and not caminho_manifesto.exists() and not ARQUIVO_RESPOSTAS.exists():
        carregar_problemas()
    try:
        problemas = indexar_jsonl(caminho_manifesto)
        if ARQUIVO_RESPOSTAS.exists():
            respostas = indexar_jsonl(ARQUIVO_RESPOSTAS)
            validar_vinculo_respostas(problemas, respostas)
            if problemas.keys() == respostas.keys():
                return
    except (FileNotFoundError, ValueError) as erro:
        parser.error(f"{erro}. Informe o manifesto correspondente com --manifesto.")

    from src.gerador import carregar_gerador, gerar_todas

    ARQUIVO_RESPOSTAS.parent.mkdir(parents=True, exist_ok=True)
    tokenizer, modelo = carregar_gerador()
    gerar_todas(problemas.values(), ARQUIVO_RESPOSTAS, tokenizer, modelo)


if __name__ == "__main__":
    main()
