# Amostragem adaptativa com LLM Judge

Projeto de PLN (UFPB) de Vinícius Mangueira e Antonio Victor Travassos Brasil.

A ideia: o Self-Consistency gera várias soluções para um problema e escolhe a resposta mais votada, mas gastar sempre 16 gerações é caro. Dá para parar mais cedo quando os votos se estabilizam, só que votos iguais não garantem que a resposta está certa. Aqui testamos se pedir a aprovação de um LLM Judge antes de parar reduz as paradas erradas, e quanto isso custa em economia de gerações.

## Como funciona

- **Dados:** 200 problemas sorteados do GSM8K (split de teste, seed 42).
- **Gerador:** Qwen2.5-1.5B-Instruct, 16 respostas por problema.
- **Judge:** Qwen3-4B em 4-bit, que dá a probabilidade de a solução estar correta. Ele nunca vê o gabarito.
- **Critério de parada:** distribuição Beta com as duas respostas mais votadas (limiares 0,90 e 0,95).
- **Estratégias comparadas:** fixa (4, 8 e 16 respostas), adaptativa por concordância e adaptativa por concordância com aprovação do Judge.

As respostas já estão geradas, e cada estratégia é simulada lendo-as uma a uma, na ordem. Assim todas são comparadas sobre as mesmas amostras.

### Pipeline

```mermaid
flowchart TD
    A(["GSM8K: 200 problemas"]) --> B["01_gerar.py: 16 respostas por problema"]
    B --> C["respostas.jsonl"]
    C --> D["02_validar_judge.py: MT-Bench e GSM8K"]
    C --> E["03_julgar.py: Judge avalia cada resposta"]
    E --> F["julgamentos_judge.jsonl"]
    C --> G["04_comparar.py"]
    F --> G
    G --> H["resultados.csv"]
    H --> I["analise.ipynb"]
```

### Lógica de parada com Judge

```mermaid
flowchart TD
    A(["Início: problema do GSM8K"]) --> B["Ler a próxima resposta e extrair o número"]
    B --> C{"Critério Beta atingido?"}
    C -- Não --> D{"Já usou as 16 respostas?"}
    D -- Não --> B
    D -- Sim --> H["Voto majoritário nas 16"]
    C -- Sim --> E{"Esse líder já foi avaliado pelo Judge?"}
    E -- Sim --> D
    E -- Não --> F{"Judge aprova a resposta do líder?"}
    F -- Sim --> G(["Parar e devolver o líder"])
    F -- Não --> D
    H --> I(["Fim"])
    G --> I
```

## Estrutura

```
├── src/
│   ├── config.py       # constantes, modelos e caminhos
│   ├── dados.py        # GSM8K, MT-Bench e leitura/escrita de jsonl
│   ├── extracao.py     # extrai o número da resposta do modelo
│   ├── gerador.py      # geração das respostas
│   ├── judge.py        # carrega o Judge e pontua respostas
│   ├── parada.py       # votação e critérios de parada
│   └── metricas.py     # acurácia, gerações médias, paradas incorretas
├── scripts/
│   ├── 01_gerar.py
│   ├── 02_validar_judge.py
│   ├── 03_julgar.py
│   └── 04_comparar.py
├── notebooks/analise.ipynb
├── data/               # problemas, respostas e julgamentos
└── figuras/
```

## Como rodar

Testado em um notebook com RTX 4050 (6 GB de VRAM).

```bash
python -m venv .venv
source .venv/bin/activate
# instale o torch com CUDA pelo seletor do site do PyTorch, depois:
pip install -r requirements.txt
```

Rode sempre da raiz do projeto, um script por vez (cada um carrega um modelo na GPU):

```bash
python -m scripts.01_gerar           # só se quiser regerar as respostas
python -m scripts.02_validar_judge   # valida o Judge (MT-Bench e GSM8K)
python -m scripts.03_julgar          # julga as respostas (pode ser interrompido e retomado)
python -m scripts.04_comparar        # tabela final em resultados.csv
```

Depois, abra `notebooks/analise.ipynb` para as tabelas e gráficos.

## Resultados

| Estratégia | Acurácia | Gerações médias | Paradas | Paradas incorretas |
|---|---|---|---|---|
| fixa 4 | 0,590 | 4,00 | n/a | n/a |
| fixa 8 | 0,660 | 8,00 | n/a | n/a |
| fixa 16 | 0,745 | 16,00 | n/a | n/a |
| adaptativa 0,90 | 0,745 | 9,86 | 124 | 15 |
| adaptativa + Judge 0,90 | 0,745 | 14,95 | 20 | 0 |
| adaptativa 0,95 | 0,745 | 11,11 | 113 | 13 |
| adaptativa + Judge 0,95 | 0,745 | 15,12 | 19 | 0 |

- A parada por concordância mantém a acurácia da fixa 16 com cerca de 30 a 40% menos gerações.
- Quando o Judge aprova, a resposta está correta (nenhuma parada incorreta), mas ele aprova pouco: poucos problemas param cedo e quase toda a economia se perde.
- Como o sistema volta ao voto das 16 respostas quando o Judge reprova, a acurácia final não muda.

## Limitações

- O Judge é um modelo pequeno (4B) sem modo de raciocínio, por causa dos 6 GB de VRAM.
- "Correta" significa que a resposta final bate com o gabarito. Isso não garante que o raciocínio esteja certo.
- Com 200 problemas, diferenças de poucos pontos percentuais estão dentro do ruído, e o número de paradas com Judge é pequeno.

## Referências

- Wang et al. (2023). Self-Consistency Improves Chain of Thought Reasoning in Language Models. https://arxiv.org/abs/2203.11171
- Aggarwal et al. (2023). Let's Sample Step by Step: Adaptive-Consistency. https://arxiv.org/abs/2305.11860
- Zheng et al. (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. https://arxiv.org/abs/2306.05685

As demais referências estão no relatório.