'''
Configurações centrais do projeto: Amostragem Adaptativa com LLM JUDGE
'''

from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

if load_dotenv is not None:
    load_dotenv(BASE_DIR / ".env")

# Modelos utilizados no experimento

GERADOR_ID = "Qwen/Qwen2.5-1.5B-Instruct"
JUDGE_ID = "Qwen/Qwen3-4B"

# Parâmetros de geração e de seleção 
SEED = 42
N_PROBLEMAS = 200
MAX_AMOSTRAS = 16
TEMPERATURA_GERADOR = 0.7
MAX_NEW_TOKENS = 512
# Critério de parada adaptativa (distribuição Beta)
LIMIAR_BETA_PADRAO = 0.95
LIMIARES_COMPARACAO = (0.90, 0.95)
TOLERANCIA_GABARITO = 1e-6

# Caminhos de arquivos de dados e saídas
ARQUIVO_PROBLEMAS = DATA_DIR / "problems.jsonl"
ARQUIVO_RESPOSTAS = DATA_DIR / "respostas.jsonl"
ARQUIVO_TESTE_RESPOSTAS = DATA_DIR / "teste_respostas.jsonl"
ARQUIVO_RESULTADOS_CSV = BASE_DIR / "resultados.csv"
ARQUIVO_GRAFICO_PNG = BASE_DIR / "resultados.png"
ARQUIVO_JULGAMENTOS_JUDGE = DATA_DIR / "julgamentos_judge.jsonl"


TAMANHOS_FIXOS = (4, 8, 16)
LIMIAR_APROVACAO = 0.5   # probabilidade mínima de "Yes" para o Judge aprovar

N_PARES_MTBENCH = 200
N_AMOSTRAS_GSM8K = 100
ARQUIVO_VALIDACAO_JUDGE = DATA_DIR / "validacao_judge.json"