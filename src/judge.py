import json

import torch
from tqdm.auto import tqdm
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

from src.config import JUDGE_ID
from src.dados import garantir_quebra_de_linha, indices_feitos

PROMPT_SOLUCAO = (
    "Below is a math word problem and a candidate solution.\n"
    "Check every step of the reasoning and the final answer. "
    "Is the solution fully correct?\n"
    'Answer with only "Yes" or "No".\n\n'
    "Problem:\n{pergunta}\n\n"
    "Candidate solution:\n{solucao}"
)

PROMPT_PAR = (
    "Compare the two assistant answers to the user question below. "
    "Decide which one is better, considering helpfulness, relevance, "
    "accuracy and level of detail. Do not let the order of the answers "
    "or their length influence you.\n"
    'Answer with only "A" or "B".\n\n'
    "Question:\n{pergunta}\n\n"
    "Answer A:\n{resposta_a}\n\n"
    "Answer B:\n{resposta_b}"
)


def carregar_judge():
    config_4bit = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_quant_type="nf4",
    )
    tokenizer = AutoTokenizer.from_pretrained(JUDGE_ID)
    modelo = AutoModelForCausalLM.from_pretrained(
        JUDGE_ID, quantization_config=config_4bit, device_map={"": 0}
    )
    modelo.eval()
    return tokenizer, modelo


def _id_token(tokenizer, texto):
    ids = tokenizer.encode(texto, add_special_tokens=False)
    if len(ids) != 1:
        raise ValueError(f"'{texto}' não é um token único: {ids}")
    return ids[0]


def _prob_primeira_opcao(tokenizer, modelo, prompt, opcao_1, opcao_2):
    texto = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    inputs = tokenizer(texto, return_tensors="pt", add_special_tokens=False).to(
        modelo.device
    )

    with torch.no_grad():
        logits = modelo(**inputs).logits[0, -1]

    id_1 = _id_token(tokenizer, opcao_1)
    id_2 = _id_token(tokenizer, opcao_2)
    par = torch.stack([logits[id_1], logits[id_2]]).float()
    return torch.softmax(par, dim=0)[0].item()


def julgar_solucao(tokenizer, modelo, pergunta, solucao):
    """Probabilidade de o Judge considerar a solução correta (Yes vs No)."""
    prompt = PROMPT_SOLUCAO.format(pergunta=pergunta, solucao=solucao)
    return _prob_primeira_opcao(tokenizer, modelo, prompt, "Yes", "No")


def comparar_par(tokenizer, modelo, pergunta, resposta_a, resposta_b):
    """Probabilidade de a resposta A ser preferida (A vs B), numa única ordem."""
    prompt = PROMPT_PAR.format(
        pergunta=pergunta, resposta_a=resposta_a, resposta_b=resposta_b
    )
    return _prob_primeira_opcao(tokenizer, modelo, prompt, "A", "B")


def julgar_todas(registros, caminho, tokenizer, modelo):
    feitos = indices_feitos(caminho)
    garantir_quebra_de_linha(caminho)

    with open(caminho, "a", encoding="utf-8") as f:
        for reg in tqdm(registros):
            if reg["indice"] in feitos:
                continue
            scores = [
                julgar_solucao(tokenizer, modelo, reg["pergunta"], r["texto"])
                for r in reg["respostas"]
            ]
            f.write(json.dumps({"indice": reg["indice"], "scores": scores}) + "\n")
            f.flush()