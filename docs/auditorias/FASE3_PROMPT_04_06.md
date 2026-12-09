# Fase 3 — Análise consolidada dos limiares

## Resultado para a Fase 4

Nos 200 problemas históricos, a fixa 16 acertou **146/200 (73,0%)**. Sem Judge, os limiares Beta originais de 0,90 e 0,95 mantiveram essa acurácia e pouparam **39,16%** e **31,72%** das gerações na simulação. Com Judge a 0,5, a economia foi de **6,72%** e **5,72%**, com zero paradas antecipadas incorretas observadas. Nas quatro estratégias originais, os 200 indicadores individuais de acerto coincidiram com os da fixa 16. Esse resultado é descritivo e restrito ao corpus armazenado.

## Dados e desenho

- GSM8K, 200 problemas com 16 soluções armazenadas por problema. Configuração registrada com gerador Qwen2.5-1.5B-Instruct e Judge Qwen3-4B. A semente de inferência e o agrupamento original das gerações seguem desconhecidos.
- Política numérica corrigida do Prompt 03. Das 3.200 soluções, 3.132 têm rótulo numérico avaliável, 27 permanecem ambíguas e 41 inválidas. As 68 pendências não votam, mas consomem uma posição do orçamento e preservam seu vínculo com o escore do Judge.
- Análise principal com baselines fixa 4, 8 e 16, Beta 0,90 e 0,95 e Judge 0,5. A grade exploratória combina oito limiares Beta com quatro limiares do Judge e inclui as oito estratégias sem Judge. As comparações são pareadas no nível do problema. As soluções de cada problema são dependentes. Não houve teste inferencial, otimização de limiares ou validação independente.

## Respostas às seis orientações de 01/12

### 1. Como o algoritmo pode gerar menos respostas

Cada prefixo de 1 a 16 gerações passa pelo critério Beta. A estratégia de concordância retorna o líder no primeiro aceite. A variante com Judge exige também aprovação do escore armazenado da primeira solução que defende o líder. Se o valor já foi consultado, a estratégia não repete a consulta. Sem aceite até o orçamento, devolve a pluralidade dos votos ao passo 16, mesmo após veto do Judge. A economia simulada é $(3200-\sum_i n_i)/3200$, com $n_i$ igual ao número de gerações consumidas em cada problema. Um aceite no passo 16 economiza zero.

### 2. Como o limiar Beta é calculado

Para um prefixo, sejam $v_1 \geq v_2$ os votos dos dois valores válidos mais frequentes. Em caso de empate, o primeiro valor observado lidera. Com apenas um valor válido distinto, $v_2=0$. Com zero votos válidos, o critério não dispara. A variável $\theta$ é a proporção de apoio ao líder entre os votos das duas opções consideradas.

A distribuição Beta tem densidade $f(\theta;\alpha,\beta)=\theta^{\alpha-1}(1-\theta)^{\beta-1}/B(\alpha,\beta)$ em $0<\theta<1$, onde $B$ normaliza a densidade. O prior $\operatorname{Beta}(1,1)$ é uniforme, tem média $1/2$ e contribui com uma pseudocontagem simétrica em cada parâmetro. Sob a verossimilhança binomial condicional $L(\theta)\propto\theta^{v_1}(1-\theta)^{v_2}$, a conjugação dá

$$
\theta\mid v_1,v_2 \sim \operatorname{Beta}(v_1+1,v_2+1),\qquad
q=\Pr(\theta>1/2)=1-I_{1/2}(v_1+1,v_2+1).
$$

Aqui $I_x$ é a beta incompleta regularizada. Para parâmetros inteiros, a mesma cauda é

$$
q=2^{-(v_1+v_2+1)}\sum_{k=0}^{v_1}\binom{v_1+v_2+1}{k}.
$$

O código original usa `beta.sf(0.5, v1 + 1, v2 + 1) >= limiar`. A identidade binomial e as decisões foram comparadas com o SciPy para todos os pares $v_1,v_2$ possíveis no orçamento. Com votos unânimes, $q=1-2^{-(v_1+1)}$. Assim, um voto já produz 0,75, três geram 0,9375 e quatro geram 0,96875. Em empate, $q=0,5$. O cálculo expressa concordância condicional entre os dois líderes, recortados do próprio prefixo. A seleção dos líderes, os votos descartados e a possível dependência entre gerações limitam a interpretação. **$q$ não é probabilidade de o resultado estar correto.**

### 3. Os limiares são excessivamente exigentes?

Sem Judge, 0,70 e 0,75 aceitaram o primeiro voto válido nos 200 problemas. Consumiram 1,030 geração em média, com 51,5% de acurácia e 97 paradas antecipadas incorretas. No outro extremo, subir de 0,90 para 0,99 aumentou a média de 9,735 para 13,105 e reduziu as paradas incorretas de 17 para 4. A acurácia final ficou em 73,0% nos dois pontos. Portanto, o efeito da exigência do Beta depende de quanto se valoriza reduzir as paradas incorretas e preservar a economia.

**O principal gargalo da economia simulada na configuração combinada foi a aprovação do Judge.** No Beta 0,90, 126 problemas atingiram o critério até o passo 15, mas 106 (84,1%) desses ficaram sem aceite antecipado do Judge a 0,5. No Beta 0,95, foram 93 de 112 (83,0%). Mantendo o Judge em 0,5, baixar o Beta de 0,90 para 0,70 elevou a elegibilidade de 126 para 200, porém aumentou as paradas antecipadas de 20 para 22. Baixar só o Judge de 0,5 para 0,3 com Beta 0,90 elevou esse número de 20 para 23. O baixo recall numérico e a regra de consultar uma única solução por líder limitam o aceite. A varredura não isola causalmente essa regra nem avalia outra política de consulta.

### 4. Como funciona a geração progressiva

Em produção, uma implementação incremental só pediria outra solução quando a regra mandasse continuar. Na avaliação, as 16 soluções de cada problema já existiam. O simulador revela uma posição por vez na ordem armazenada, atualiza a contagem e testa o critério, sem compactar as posições sem voto. A análise mede quantas amostras teriam sido usadas por essa política. **Não mede latência, energia, tokens nem custo real.** Uma execução em lote que já tenha produzido todas as soluções não economiza chamadas por aplicar a parada depois. Uma avaliação futura de custo deve instrumentar a geração incremental e contabilizar as consultas ao Judge.

### 5. Exemplos concretos

| Problema / gabarito | Evolução dos votos e da cauda Beta | Sem Judge nos limiares 0,90 / 0,95 | Com Judge 0,5 |
| --- | --- | --- | --- |
| **517 / 18** | Unanimidade em 18. $q=0,75$, 0,875, 0,9375 e 0,96875 nos passos 1–4. No 16, 16–0 e $q=0,999992$. | Passos 3 e 4, ambos corretos. | A primeira solução de 18 tem escore $1,67\times10^{-5}$. Veto nos passos 3 e 4, respectivamente. Ambas as variantes chegam ao passo 16 e retornam 18. |
| **693 / 68** | Começa com 7,3282. No passo 2 há empate 1–1 com 78 e $q=0,5$. O valor 78 assume a liderança no 3 e atinge 5–1 no 7 ($q=0,9375$) e 6–1 no 8 ($q=0,964844$). No 16, 13–1 e $q=0,999512$. | Passos 7 e 8, ambos incorretos. | Veta 78 pelo escore $2,61\times10^{-4}$ da solução 2. Ao esgotar o orçamento, ainda devolve 78 incorretamente. |
| **687 / 13** | Passos 2 e 5 sem voto. Líder 25,5. A cauda cai de 0,875 no passo 3 para 0,6875 no 4. Atinge 5–1 no 13 ($q=0,9375$), 6–1 no 14 ($q=0,964844$) e cai para 6–2 no 15 ($q=0,910156$). | Passos 13 e 14, ambos incorretos. | Veta a primeira solução de 25,5, escore $5,21\times10^{-10}$. Termina com 25,5 no passo 16, $q=0,945313$, ainda incorreto. |

O [CSV das trajetórias](FASE3_PROMPT_04_06_exemplos.csv) mostra os 48 prefixos, os votos, a posição do escore consultável e as decisões das quatro estratégias originais. Na [figura das trajetórias](FASE3_PROMPT_04_06_trajetorias_beta.png), as cruzes marcam o primeiro prefixo que atinge cada limiar original. A curva completa usa os dados armazenados, inclusive após a parada de alguma estratégia.

### 6. Resultados por limiar e recall

**Classificação do Judge.** Positivo é o valor extraído igual ao gabarito conforme a tolerância original $10^{-6}$. Aceite é escore $\geq$ limiar. Acurácia é $(VP+VN)/n$, recall é $VP/(VP+FN)$, precisão é $VP/(VP+FP)$ e especificidade é $VN/(VN+FP)$. A análise principal classifica 3.132 soluções, sendo 1.599 positivas e 1.533 negativas. O rótulo mede apenas a resposta numérica. **Um rótulo positivo não valida todos os passos do raciocínio.** O recall mede concordância com esse rótulo e inclui soluções que a política adaptativa nunca consultaria.

| Limiar Judge | VP | VN | FP | FN | Acurácia | Recall | Precisão | Especificidade |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0,3 | 280 | 1.529 | 4 | 1.319 | 57,76% | 17,51% | 98,59% | 99,74% |
| **0,5** | **238** | **1.531** | **2** | **1.361** | **56,48%** | **14,88%** | **99,17%** | **99,87%** |
| 0,7 | 177 | 1.532 | 1 | 1.422 | 54,57% | 11,07% | 99,44% | 99,93% |
| 0,9 | 101 | 1.533 | 0 | 1.498 | 52,17% | 6,32% | 100,00% | 100,00% |

Como sensibilidade, rotular as 68 pendências como negativas para o Judge adiciona 68 VN em cada limiar e mantém o recall, a precisão e os FP. Todos esses escores estão abaixo de 0,3. O [CSV do Judge](FASE3_PROMPT_04_06_judge.csv) contém os dois denominadores. A [figura do Judge](FASE3_PROMPT_04_06_curvas_judge.png) mostra as taxas e as contagens de FP e FN.

**Simulação das estratégias.** Cada célula abaixo informa acurácia, gerações médias e paradas antecipadas incorretas. A fixa 4 obteve 58,5%, a fixa 8, 66,0%, e a fixa 16, 73,0%. Os baselines consomem sempre 4, 8 e 16 gerações. A faixa principal está em negrito.

| Beta | Sem Judge | Com Judge 0,5 |
| --- | --- | --- |
| 0,70 | 51,5% / 1,030 / 97 | 73,0% / 14,465 / 0 |
| 0,75 | 51,5% / 1,030 / 97 | 73,0% / 14,465 / 0 |
| 0,80 | 72,5% / 6,690 / 34 | 73,0% / 14,670 / 0 |
| 0,85 | 72,0% / 7,570 / 26 | 73,0% / 14,685 / 0 |
| **0,90** | **73,0% / 9,735 / 17** | **73,0% / 14,925 / 0** |
| **0,95** | **73,0% / 10,925 / 12** | **73,0% / 15,085 / 0** |
| 0,97 | 73,0% / 11,875 / 8 | 73,0% / 15,210 / 0 |
| 0,99 | 73,0% / 13,105 / 4 | 73,0% / 15,385 / 0 |

Nas 32 combinações com Judge houve 146 acertos e zero paradas antecipadas incorretas observadas. A economia simulada variou entre **1,47% e 11,00%**. Entre as estratégias principais, sem Judge houve 126 e 112 paradas antecipadas, 1 e 3 aceites no passo 16, e zero consultas. Com Judge houve 20 e 19 paradas antecipadas, zero aceites no passo 16 e 127 e 115 consultas simuladas, respectivamente em 0,90 e 0,95. O [CSV da simulação](FASE3_PROMPT_04_06_simulacao.csv) fornece os 43 cenários, economia, consultas e contagens separadas por etapa. A [figura da varredura](FASE3_PROMPT_04_06_curvas_beta.png) mostra acurácia e economia nas categorias testadas. As curvas de acurácia com Judge coincidem.

## Reprodutibilidade e limite das conclusões

- Base local `8c1681942f32e183e1c8ea4d80bde079aa0576ec`. Processamento por índice e posição, com hashes dos arquivos históricos conferidos. A classificação e a varredura são determinísticas. Os sete cenários principais reproduzem os resultados corrigidos do Prompt 03.
- `python -m scripts.analisar_limiares --verificar` confere os três CSVs byte a byte. `python -m scripts.plotar_limiares` gera as figuras a partir desses CSVs em diretório sem os PNGs de saída. Figuras inspecionadas, PNGs íntegros, exportados a 240 DPI. Ambiente CPU com Python 3.11.0, SciPy 1.17.1 e Matplotlib 3.10.8.
- A amostra histórica e as soluções dependentes por problema limitam o alcance. A equivalência de acurácia, a taxa futura de paradas incorretas e qualquer ganho real de custo requerem avaliação independente. Os escores armazenados não têm validação de calibração. As decisões exploratórias e os exemplos são evidência de comportamento no corpus.
- `python -m unittest discover -s tests -v` passou com 39 testes, zero falhas e zero testes pulados. A suíte compara a fórmula com o SciPy, verifica a trajetória e as decisões contra o código original, confere denominadores e escores posicionais e preserva os resultados principais.

Referência das skills científicas conforme o material local. Kassis et al. (2026). *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*. [arXiv:2609.00065](https://doi.org/10.48550/arXiv.2609.00065).
