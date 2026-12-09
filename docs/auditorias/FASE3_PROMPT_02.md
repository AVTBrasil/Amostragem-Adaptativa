# Fase 3 — Correção da integridade experimental

## Estado inicial e escopo

- Diretório local `C:/Users/vinic/Amostragem-Adaptativa`. Branch inicial `main`, com referência local `origin/main` no mesmo commit.
- HEAD inicial `1f27b065962ab3f2505c182c46e910e2d3acc7e6`, igual ao commit auditado. Nenhuma alteração rastreada ou preparada. `.agents/` e `skills-lock.json` já estavam presentes como itens não rastreados.
- Branch local de trabalho `fix/fase3-integridade-experimental`, criada a partir do HEAD inicial. O relatório completo da auditoria anterior não estava disponível no contexto local. A verificação usou as alegações transcritas no pedido e os objetos Git locais.
- Escopo de dois P0 e um P1. A comparação é descritiva e pareada por problema e posição da solução. As 3.200 linhas descrevem o conjunto armazenado, com 16 soluções por problema. Para uma futura análise inferencial de acurácia e custo, o problema é a unidade de comparação e as soluções do mesmo problema são dependentes.

## P0 — Proveniência da amostra

As cópias em `data/historico/` são byte a byte idênticas a `problems.jsonl` e `dados.json` do commit `a812600b613d6c8b655665b4327e736ccff1736e`. O `respostas.jsonl` desse commit também é byte a byte idêntico a `data/respostas.jsonl`. Os 200 índices históricos são únicos e coincidem com os 200 registros de respostas em índice, texto da pergunta e gabarito. O arquivo de julgamentos contém os mesmos 200 índices únicos, na mesma ordem registrada. Para cada índice há 16 textos de resposta e 16 scores finitos entre 0 e 1.

O vínculo do Judge é por índice e posição dentro da lista. A ordem é compatível com `src/judge.py`, que percorre a lista de respostas e grava os scores em sequência. O formato histórico guarda apenas os scores, portanto não há texto ou identificador de cada solução no arquivo de julgamentos para uma segunda confirmação independente da ordem.

| Material | Evidência |
| --- | --- |
| Amostra efetivamente usada | 200 problemas em `data/historico/problems.jsonl` com correspondência integral. O campo `seed: 42` é preservado como registro histórico. Na célula 4 do notebook de `a812600`, `rng = random.Random(seed)` cria uma instância, mas a seleção chama `random.sample` no gerador global. O pedido registra que Antonio não chamou `random.seed(42)`. A origem exata do estado aleatório permanece desconhecida. |
| Manifesto atual armazenado | `data/problems.jsonl` e `data/dados.json` têm os mesmos 200 índices entre si, com 23 em comum com as respostas históricas. Perguntas e gabaritos desses 23 índices coincidem. |
| Sorteio da preparação atual | O código configura `SEED = 42` e usa `rng.sample`. Com 1.319 linhas, quantidade exibida na célula 3 do notebook histórico, o sorteio isolado no Python 3.14.3 coincide em apenas 30 índices com o manifesto atual armazenado e 32 com o manifesto histórico. Esse ensaio local verifica a regra atual sob entradas declaradas. A produção exata do arquivo atual continua sem confirmação. |

A semente da inferência e a forma exata de agrupamento das gerações originais permanecem desconhecidas. O código de geração agora confere índice, pergunta e gabarito antes de retomar respostas. Para selecionar explicitamente o manifesto histórico, a entrada aceita `--manifesto data/historico/problems.jsonl`. Se o arquivo correspondente já estiver completo, a entrada encerra antes de carregar o modelo. Um JSONL inválido ou uma amostra incompatível interrompe a retomada com erro explícito.

Os SHA-256 coletados antes das edições constam em [proveniencia.json](../../data/historico/proveniencia.json). O script de auditoria e os testes verificam os bytes dos originais, das duas cópias históricas e do CSV oficial. O diff contra o commit inicial preserva os arquivos originais, o notebook e as figuras.

## P0 — Gabarito GSM8K

O código auditado aplicava `split('#####')`. A saída da célula 3 de `a812600:amostragem_adaptativa.ipynb` registra a solução dos patos de Janet com a última linha `#### 18`. O separador antigo deixava o texto do raciocínio na entrada de `float`. O código corrigido exige `####` no início da última linha não vazia e aceita um número finito com sinal opcional, ponto decimal e vírgulas de milhar em grupos válidos. Entradas sem marcador ou com valor inválido produzem `ValueError` com motivo explícito. O teste da preparação usa um split local e um gerador simulado.

## P1 — Política de extração numérica

1. Usar o primeiro parágrafo após cada marcador de resposta final reconhecido. Os marcadores aceitam `Resposta final`, `Final answer`, `Final resposta`, a variação observada `Respostário final` e `####`. Sem marcador, usar a última linha não vazia, pulando fechamentos isolados de LaTeX. O derivado indica a origem usada.
2. Interpretar inteiros e decimais literais com vírgula ou ponto, incluindo sinal ASCII ou Unicode. A moeda funciona como unidade e o percentual conserva a escala escrita, como `30% → 30`. Para milhares, aceitar grupos válidos e repetidos, espaços de agrupamento ou a combinação em que o separador mais à direita é decimal e os grupos anteriores são válidos.
3. Um único separador seguido de três dígitos fica ambíguo quando também pode representar milhar, como `12.875` ou `22,500`. Com zero inicial, `0,544` é decimal. Valores distintos, expressões e formatos fora da política ficam registrados para inspeção manual. Repetições do mesmo valor no trecho selecionado podem ser consolidadas.
4. Usar `null` quando o trecho não oferece um número ou a interpretação exige revisão. Registrar o estado, o motivo e os candidatos. O extrator recebe somente o texto da solução. O manifesto e o gabarito entram apenas na verificação de proveniência.

### Comparação das 3.200 soluções

O valor anterior é o campo `numero` armazenado. A execução isolada do extrator de `1f27b065` reproduziu os 3.200 valores anteriores, sem divergências. O [JSONL derivado](FASE3_PROMPT_02_extracao.jsonl) possui uma linha por solução, identificada por `indice` e `posicao` a partir de 1. SHA-256 do derivado `5dc005389e999268e89c176cf3ce7067fdb64a42b847810d5d5ad4a6f090d635`.

| Estado da comparação | Soluções |
| --- | ---: |
| Mesmo valor numérico | 2.868 |
| Outro valor numérico | 63 |
| Ambíguas, exigem revisão | 214 |
| Sem valor extraível no trecho | 55 |
| **Total examinado** | **3.200** |

Ao todo, 332 interpretações mudaram, correspondendo a 10,375% das soluções e a pelo menos uma mudança em 116 dos 200 problemas. Entre as 214 ambiguidades de 90 problemas, 141 têm múltiplos valores, 46 têm formato numérico ambíguo ou fora da política e 27 contêm fração ou expressão. As 55 ocorrências sem valor extraível incluem conclusões sem número e textos sem marcador cujo último trecho não oferece um valor. Os dois estados pendentes são localizáveis pelo campo `estado`.

| Problema / posição | Candidato ou trecho | Antes | Depois |
| --- | --- | ---: | --- |
| 608 / 5 | `R$ 8,00` | 800 | 8 |
| 608 / 6 | `-$2.50` | 2,5 | −2,5 |
| 74 / 13 e 15 | `R$ 88,00` | 8.800 | 88 |
| 1067 / 11 | `2,45 reais` | 245 | 2,45 |
| 162 / 4 | `$7,871,140` | 7.871.140 | 7.871.140 |
| 916 / 9 | `$12.875` | 12,875 | Ambíguo |
| 434 / 12 | `3 pacotes de chips e 5 pacotes de chocolates` | 5 | Ambíguo |
| 814 / 6 | `1/2 dólares` | 1 | Ambíguo |
| 434 / 7 | Conclusão textual sem numeral | 5 | Sem valor |

## Revisão, testes e limites

- Revisão interna com `peer-review`, com foco em correspondência entre afirmações e evidências, denominadores, reprodutibilidade e limites do pareamento. A revisão conferiu os blobs históricos, o vínculo posicional, o sorteio isolado com 1.319 linhas, os candidatos pendentes e a reprodução dos valores antigos. Trata-se de uma revisão do próprio trabalho, autorizada pela equipe para esta tarefa local.
- `py -3.14 -m unittest discover -s tests` e `python -m unittest discover -s tests` passaram no Python 3.14.3 e 3.11.0, respectivamente. Em cada execução, 24 aprovados, 0 reprovados e 0 pulados. O pytest não estava disponível e a suíte usa a biblioteca padrão. Os testes incluem montagem local, duplicatas, truncamento, julgamentos ausentes, contagens, scores inválidos, preservação por hash, as regressões exigidas e determinismo byte a byte.
- `py -3.14 -m scripts.auditar_extracao --verificar` reproduziu o derivado byte a byte. `git diff --check` passou. O processamento foi local, sem dependências instaladas, download do GSM8K, inferência ou consultas externas.
- O extrator aplica regras textuais e não determina se o raciocínio está correto. Números escritos por extenso, conversões de unidades e expressões que exigem cálculo ficam fora da interpretação automática. A política do trecho final também pode deixar de capturar um valor em texto truncado ou em formato imprevisto.

## Arquivos e próxima etapa

- Código alterado em `src/dados.py`, `src/extracao.py` e `scripts/01_gerar.py`. Código criado em `src/proveniencia.py` e `scripts/auditar_extracao.py`.
- Cópias e metadados criados em `data/historico/`. Testes em `tests/test_extracao.py` e `tests/test_proveniencia.py`. Relatório e derivado em `docs/auditorias/`.
- Após aprovação, revisar os 214 casos ambíguos e a política dos 55 sem valor antes de recalcular os votos, rótulos usados para avaliar o Judge, recall e acurácia. As mudanças podem alterar os votos e os pontos de parada e também os denominadores de avaliação. Esta etapa não estima a direção nem o tamanho desse efeito.
- Os demais três P1 e quatro P2 mencionados na auditoria ficam pendentes. Permanecem abertas as orientações do professor sobre redução de gerações, explicação matemática do critério Beta, exigência dos limiares, geração progressiva, exemplos do algoritmo e análise dos limiares e do recall.

Crédito às skills científicas aplicadas. Referência fornecida nas próprias skills, mantida conforme o material local. Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026). *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*. [arXiv:2609.00065](https://doi.org/10.48550/arXiv.2609.00065).
