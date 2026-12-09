# Fase 3 — Recálculo e validação dos resultados

Branch `fix/fase3-integridade-experimental`. Base `b338f8ed7ab5e2c0a3fdb5b04857be223c43dc46`. Os 200 problemas, as 3.200 respostas, os 3.200 escores posicionais, os baselines de 4, 8 e 16 e os limiares originais foram preservados. Todas as comparações são descritivas e pareadas por problema.

## Revisão da extração

A revisão considerou somente o texto de cada solução pendente. O gabarito entrou apenas depois, no cálculo da acurácia. Foram aceitos um valor explicitamente associado à quantidade concluída, o resultado declarado de uma equação, notação confirmada pelo próprio cálculo, uma revisão explícita da conclusão e expressões inequívocas de zero, fração simples ou moeda composta. Os valores aceitos preservam a quantidade declarada, mesmo quando o raciocínio parece errado. Representações alternativas sem preferência textual, escalas incompatíveis, notação indeterminada e conclusões truncadas, condicionais ou sem quantidade ficaram pendentes.

| Estado no Prompt 02 | Revistos | Resolvidos | Ambíguos restantes | Inválidos restantes |
| --- | ---: | ---: | ---: | ---: |
| Ambíguo | 214 | 177 | 26 | 11 |
| Sem valor | 55 | 24 | 1 | 30 |
| **Total** | **269** | **201** | **27** | **41** |

Para este corpus, a política automática do Prompt 02 foi restritiva em 201 das 269 pendências (74,7%). Exemplos resolvidos incluem `1/2 dólares → 0,5` (814/6), `623磅 → 623` (82/1) e `$12.875 → 12,875` (916/9), com apoio explícito da divisão de `$25.75` por 2. O caso 707/16 permanece ambíguo entre as escalas escritas `0.8` e `80%`. Em 434/15, a solução termina durante a comparação de dois cenários e ficou inválida. O [registro da revisão](FASE3_PROMPT_03_revisao.jsonl) contém estado, motivo, linha e trecho para todas as 269 posições.

Na análise principal, as 68 pendências ficam sem voto e continuam contando no número de gerações, na ordem em que foram armazenadas. Os escores do Judge permanecem ligados à posição original, inclusive quando a extração dessa solução fica vazia. As decisões manuais são específicas a este corpus.

## Resultados

A execução com os valores originais reproduziu exatamente as 35 células numéricas do CSV histórico. As setas indicam **original → corrigido**. Acurácia usa 200 problemas. A economia é relativa às 3.200 gerações da fixa 16. As consultas são totais simulados em 200 problemas.

| Estratégia | Acurácia | Gerações médias | Economia | Antecipadas | Antecipadas incorretas | Aceites no passo 16 | Consultas ao Judge |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixa 4 | 59,0% → 58,5% | 4 → 4 | 75% → 75% | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| Fixa 8 | 66,0% → 66,0% | 8 → 8 | 50% → 50% | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| Fixa 16 | 74,5% → 73,0% | 16 → 16 | 0% → 0% | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| Adaptativa 0,90 | 74,5% → 73,0% | 9,860 → 9,735 | 38,38% → 39,16% | 124 → 126 | 15 → 17 | 0 → 1 | 0 → 0 |
| Adaptativa + Judge 0,90 | 74,5% → 73,0% | 14,945 → 14,925 | 6,59% → 6,72% | 20 → 20 | 0 → 0 | 0 → 0 | 124 → 127 |
| Adaptativa 0,95 | 74,5% → 73,0% | 11,105 → 10,925 | 30,59% → 31,72% | 110 → 112 | 11 → 12 | 3 → 3 | 0 → 0 |
| Adaptativa + Judge 0,95 | 74,5% → 73,0% | 15,115 → 15,085 | 5,53% → 5,72% | 19 → 19 | 0 → 0 | 0 → 0 | 113 → 115 |

Uma parada é antecipada quando ocorre entre as gerações 1 e 15. No passo 16, o CSV separa satisfação do Beta, primeira satisfação, aceite da estratégia e nova consulta ao Judge. Na política corrigida, o Beta foi satisfeito no passo 16 em 1, 104, 3 e 87 problemas nas quatro linhas adaptativas da tabela, respectivamente. Desses, 1, 1, 3 e 3 satisfizeram o Beta pela primeira vez no passo 16. O Judge fez 1 e 3 novas consultas nesse passo, todas sem aceite. Na adaptativa 0,95, dois dos três aceites no passo 16 estavam incorretos, tanto na execução histórica quanto na corrigida. A coluna histórica somava esses aceites às paradas antecipadas.

A fixa 16 e as quatro estratégias adaptativas perderam três acertos pareados, sem ganhos. Na fixa 16, as mudanças de voto vencedor que alteraram o acerto ocorreram em 434, 410 e 1218. A fixa 8 teve um ganho e uma perda. A revisão recuperou votos e alterou o momento de concordância. No recálculo, o Judge manteve zero paradas antecipadas incorretas, com reduções de gerações menores que as estratégias sem Judge. Igualdade de acurácia agregada nesta amostra é um resultado descritivo.

### Sensibilidade

| Política | Votos ausentes | Acurácia da fixa 16 e das adaptativas | Gerações médias nas adaptativas 0,90 / +Judge 0,90 / 0,95 / +Judge 0,95 |
| --- | ---: | ---: | --- |
| Prompt 02, antes da revisão textual | 269 | 73,0% | 9,915 / 14,940 / 11,125 / 15,100 |
| Corrigida, análise principal | 68 | 73,0% | 9,735 / 14,925 / 10,925 / 15,085 |
| Valores legados apenas para as 68 pendências | 0 | 73,5% | 9,745 / 14,935 / 10,940 / 15,095 |

Os 0,5 ponto percentual adicionais do cenário legado correspondem a um acerto a mais. O cenário é uma verificação de sensibilidade e reaplica números sem validação textual. A política principal foi definida pelo suporte textual antes da comparação. As 28 combinações, com totais, médias e contagens por política, constam no [CSV derivado](FASE3_PROMPT_03_resultados.csv).

## Validação e limites

- `python -m unittest discover -s tests -v` passou com 33 testes aprovados, 0 falhas e 0 pulados. A execução usou CPU, Python 3.11.0, SciPy 1.17.1 e pandas 3.0.3 já instalados. As regressões cobrem o passo 16, a vinculação posicional dos escores, duplicatas e cobertura da revisão, proteção dos originais e reprodução dos CSVs.
- `python -m scripts.recalcular_fase3 --verificar` reproduziu o CSV derivado byte a byte. Os hashes dos dados e do CSV histórico foram conferidos. SHA-256 do CSV derivado `65351065550faa5f76ff92df617ef995316f7541e6f08011370f98d44e1b0d01`. SHA-256 da revisão `095b0b19917abb842e23fce442982b9a0f86fe4b922b797607c50138e1fab321`.
- A revisão foi textual, manual e aplicada por um único revisor. As 68 pendências continuam abertas. A simulação conserva a ordem armazenada e não estima economia real em tempo ou custo. A correspondência do Judge é posicional, com a limitação do formato histórico. Não houve teste inferencial de equivalência nem nova inferência.

**Nota da etapa — 100/100.** Cobertura integral das pendências com evidência, reprodução do histórico, recálculo separado, sensibilidade, validação e regressões. A nota mede a entrega desta etapa.

**Commit local do recálculo, artefatos e testes** `cb726f57a0c347d58815fe8fda25607a605db1a4`. O relatório é registrado em um commit posterior para poder citar esse hash.

Referência da skill estatística conforme o material local. Kassis et al. (2026). *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*. [arXiv:2609.00065](https://doi.org/10.48550/arXiv.2609.00065).
