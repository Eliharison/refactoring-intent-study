# P1 — Unblinding e avaliação do piloto

Amostragem aleatória simples sem reposição por estrato. Estratos A, B e C têm, respectivamente, 116, 591 e 2.467 conversas no cadastro. Definição ampla inclui `mixed`, `explicit` e `implicit`. Definição estrita inclui `explicit` e `implicit`. `unclear` é negativo na análise principal. Os cenários alternativos estão em `p1_results.json`.

## RQ1 — Distribuição por estrato

| Fonte | Estrato | $N_h$ | $n_h$ | mixed | explicit | implicit | no | unclear |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| consenso | A | 116 | 30 | 11 | 11 | 0 | 8 | 0 |
| consenso | B | 591 | 40 | 4 | 1 | 1 | 34 | 0 |
| consenso | C | 2467 | 30 | 1 | 0 | 1 | 28 | 0 |
| humano A | A | 116 | 30 | 11 | 12 | 0 | 7 | 0 |
| humano A | B | 591 | 40 | 3 | 1 | 1 | 34 | 1 |
| humano A | C | 2467 | 30 | 0 | 0 | 1 | 28 | 1 |
| LLM B | A | 116 | 30 | 10 | 12 | 1 | 7 | 0 |
| LLM B | B | 591 | 40 | 6 | 1 | 1 | 32 | 0 |
| LLM B | C | 2467 | 30 | 1 | 0 | 1 | 28 | 0 |

## RQ1 — Totais de positivos do consenso

$\widehat{T}_h=N_ht_h/n_h$. A correção de população finita na variância é $1-n_h/N_h$. Os ICs por estrato são marginais e obtidos por inversão da hipergeométrica. A linha total usa projeção simultânea de Bonferroni. Com zero positivos observados, o limite marginal superior é unilateral a 95%.

| Definição | Estrato | $t_h$ | Total HT | FPC | EP | IC 95% |
| --- | --- | --- | --- | --- | --- | --- |
| ampla | A | 22 | 85.07 | 0.7414 | 8.20 | 66 a 99 |
| ampla | B | 6 | 88.65 | 0.9323 | 32.63 | 36 a 173 |
| ampla | C | 2 | 164.47 | 0.9878 | 113.58 | 21 a 542 |
| ampla | Total | 30 | 338.18 | ND | 118.45 | 103 a 926 |
| estrita | A | 11 | 42.53 | 0.7414 | 8.94 | 26 a 62 |
| estrita | B | 2 | 29.55 | 0.9323 | 19.92 | 5 a 97 |
| estrita | C | 1 | 82.23 | 0.9878 | 81.73 | 3 a 422 |
| estrita | Total | 14 | 154.32 | ND | 84.60 | 27 a 688 |

## RQ1 — Desempenho de A e robustez

| Fonte | Definição | Precisão [IC 95%] | Recall [IC 95%] | F1 [IC 95%] |
| --- | --- | --- | --- | --- |
| consenso | ampla | 73.33% [53.45% a 87.07%] | 25.15% [6.99% a 71.13%] | 37.46% [12.36% a 78.29%] |
| consenso | estrita | 36.67% [19.83% a 56.90%] | 27.56% [3.57% a 94.29%] | 31.47% [6.04% a 70.97%] |
| humano A | ampla | 76.67% [56.90% a 89.66%] | 36.29% [8.82% a 82.54%] | 49.26% [15.28% a 85.95%] |
| humano A | estrita | 40.00% [22.41% a 59.48%] | 29.33% [4.01% a 94.52%] | 33.85% [6.81% a 73.02%] |
| LLM B | ampla | 76.67% [56.90% a 89.66%] | 23.93% [7.13% a 63.80%] | 36.48% [12.67% a 74.55%] |
| LLM B | estrita | 43.33% [25.00% a 62.93%] | 31.02% [4.45% a 94.81%] | 36.16% [7.56% a 75.65%] |

No consenso, `mixed` corresponde a 11/30 casos de A (36,67%) e a 11/22 dos positivos amplos em A (50,00%). Os ICs de desempenho usam projeção simultânea.

## RQ2 — Expansão de A para A mais B

| Definição | Precisão B [IC 95%] | Precisão A mais B | Recall A | Recall A mais B | Ganho (pp) | Ganho relativo | VP a mais (HT) | FP a mais (HT) [IC 95%] | FP/VP adicional |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ampla | 15.00% [6.09% a 29.27%] | 24.57% | 25.15% | 51.37% | 26.21 | 104.21% | 88.65 | 502.35 [418 a 555] | 5.67 |
| estrita | 5.00% [0.85% a 16.41%] | 10.20% | 27.56% | 46.71% | 19.15 | 69.47% | 29.55 | 561.45 [494 a 586] | 19.00 |

## RQ2 — Construtos, famílias e termos em B

Os domínios se sobrepõem. $N$ conta conversas no cadastro de B. O HT direto usa o peso de B e a estimativa calibrada de FP usa $N(1-t/n)$ dentro do domínio. Com $n=0$, a precisão e o FP calibrado ficam indefinidos.

### Construto

| Domínio | Definição | $N$ | $n$ | VP | FP | Precisão [IC 95%] | FP HT | FP calibrado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| structural_operation | ampla | 557 | 38 | 5 | 33 | 13.16% [4.67% a 27.47%] | 487.57 | 483.71 |
| structural_operation | estrita | 557 | 38 | 2 | 36 | 5.26% [0.90% a 17.24%] | 531.90 | 527.68 |
| quality_goal | ampla | 85 | 6 | 1 | 5 | 16.67% [1.18% a 62.35%] | 73.88 | 70.83 |
| quality_goal | estrita | 85 | 6 | 0 | 6 | 0.00% [0.00% a 37.65%] | 88.65 | 85.00 |

### Família

| Domínio | Definição | $N$ | $n$ | VP | FP | Precisão [IC 95%] | FP HT | FP calibrado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| operations | ampla | 535 | 35 | 5 | 30 | 14.29% [5.05% a 29.72%] | 443.25 | 458.57 |
| operations | estrita | 535 | 35 | 2 | 33 | 5.71% [0.93% a 18.69%] | 487.57 | 504.43 |
| restructuring | ampla | 47 | 5 | 0 | 5 | 0.00% [0.00% a 42.55%] | 73.88 | 47.00 |
| restructuring | estrita | 47 | 5 | 0 | 5 | 0.00% [0.00% a 42.55%] | 73.88 | 47.00 |
| cleanup_simplification | ampla | 85 | 6 | 1 | 5 | 16.67% [1.18% a 62.35%] | 73.88 | 70.83 |
| cleanup_simplification | estrita | 85 | 6 | 0 | 6 | 0.00% [0.00% a 37.65%] | 88.65 | 85.00 |

### Termo

| Domínio | Definição | $N$ | $n$ | VP | FP | Precisão [IC 95%] | FP HT | FP calibrado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| extract | ampla | 95 | 3 | 0 | 3 | 0.00% [0.00% a 62.11%] | 44.33 | 95.00 |
| extract | estrita | 95 | 3 | 0 | 3 | 0.00% [0.00% a 62.11%] | 44.33 | 95.00 |
| inline | ampla | 35 | 0 | 0 | 0 | ND | 0.00 | ND |
| inline | estrita | 35 | 0 | 0 | 0 | ND | 0.00 | ND |
| move | ampla | 235 | 17 | 3 | 14 | 17.65% [4.26% a 42.55%] | 206.85 | 193.53 |
| move | estrita | 235 | 17 | 2 | 15 | 11.76% [1.70% a 35.32%] | 221.62 | 207.35 |
| rename | ampla | 71 | 6 | 2 | 4 | 33.33% [5.63% a 76.06%] | 59.10 | 47.33 |
| rename | estrita | 71 | 6 | 0 | 6 | 0.00% [0.00% a 36.62%] | 88.65 | 71.00 |
| split | ampla | 178 | 11 | 0 | 11 | 0.00% [0.00% a 23.03%] | 162.53 | 178.00 |
| split | estrita | 178 | 11 | 0 | 11 | 0.00% [0.00% a 23.03%] | 162.53 | 178.00 |
| merge | ampla | 50 | 4 | 2 | 2 | 50.00% [8.00% a 92.00%] | 29.55 | 25.00 |
| merge | estrita | 50 | 4 | 0 | 4 | 0.00% [0.00% a 50.00%] | 59.10 | 50.00 |
| encapsulate | ampla | 10 | 0 | 0 | 0 | ND | 0.00 | ND |
| encapsulate | estrita | 10 | 0 | 0 | 0 | ND | 0.00 | ND |
| modularize | ampla | 2 | 0 | 0 | 0 | ND | 0.00 | ND |
| modularize | estrita | 2 | 0 | 0 | 0 | ND | 0.00 | ND |
| restructure | ampla | 1 | 0 | 0 | 0 | ND | 0.00 | ND |
| restructure | estrita | 1 | 0 | 0 | 0 | ND | 0.00 | ND |
| reorganize | ampla | 4 | 1 | 0 | 1 | 0.00% [0.00% a 75.00%] | 14.78 | 4.00 |
| reorganize | estrita | 4 | 1 | 0 | 1 | 0.00% [0.00% a 75.00%] | 14.78 | 4.00 |
| decompose | ampla | 25 | 4 | 0 | 4 | 0.00% [0.00% a 48.00%] | 59.10 | 25.00 |
| decompose | estrita | 25 | 4 | 0 | 4 | 0.00% [0.00% a 48.00%] | 59.10 | 25.00 |
| separate_concerns | ampla | 2 | 0 | 0 | 0 | ND | 0.00 | ND |
| separate_concerns | estrita | 2 | 0 | 0 | 0 | ND | 0.00 | ND |
| factor_out | ampla | 14 | 0 | 0 | 0 | ND | 0.00 | ND |
| factor_out | estrita | 14 | 0 | 0 | 0 | ND | 0.00 | ND |
| decouple | ampla | 2 | 0 | 0 | 0 | ND | 0.00 | ND |
| decouple | estrita | 2 | 0 | 0 | 0 | ND | 0.00 | ND |
| cleanup | ampla | 31 | 1 | 1 | 0 | 100.00% [3.23% a 100.00%] | 0.00 | 0.00 |
| cleanup | estrita | 31 | 1 | 0 | 1 | 0.00% [0.00% a 93.55%] | 14.78 | 31.00 |
| simplify | ampla | 48 | 4 | 0 | 4 | 0.00% [0.00% a 50.00%] | 59.10 | 48.00 |
| simplify | estrita | 48 | 4 | 0 | 4 | 0.00% [0.00% a 50.00%] | 59.10 | 48.00 |
| remove_duplication | ampla | 4 | 0 | 0 | 0 | ND | 0.00 | ND |
| remove_duplication | estrita | 4 | 0 | 0 | 0 | ND | 0.00 | ND |
| reduce_complexity | ampla | 3 | 1 | 0 | 1 | 0.00% [0.00% a 66.67%] | 14.78 | 3.00 |
| reduce_complexity | estrita | 3 | 1 | 0 | 1 | 0.00% [0.00% a 66.67%] | 14.78 | 3.00 |
| improve_readability | ampla | 1 | 0 | 0 | 0 | ND | 0.00 | ND |
| improve_readability | estrita | 1 | 0 | 0 | 0 | ND | 0.00 | ND |
| improve_maintainability | ampla | 0 | 0 | 0 | 0 | ND | 0.00 | ND |
| improve_maintainability | estrita | 0 | 0 | 0 | 0 | ND | 0.00 | ND |

### Termos com mais falsos positivos amplos, incluindo empates

| Termo | FP amostrais | FP HT | FP calibrado |
| --- | --- | --- | --- |
| move | 14 | 206.85 | 193.53 |
| split | 11 | 162.53 | 178.00 |
| decompose | 4 | 59.10 | 25.00 |
| rename | 4 | 59.10 | 47.33 |
| simplify | 4 | 59.10 | 48.00 |

### Contextos dos falsos positivos amplos

Inspeção exploratória pós-unblinding, com um contexto principal por caso. PM Assistant aparece em 1 caso, dentro de criação ou uso de prompts e personas. O grupo Junior registra casos que usam o template, inclusive hits no código ou no pedido.

| Contexto | FP amostrais | FP HT |
| --- | --- | --- |
| Documentação, ensino e Data Science | 10 | 147.75 |
| Implementação, depuração, migração ou UI | 8 | 118.20 |
| Criação ou uso de prompts e personas | 7 | 103.42 |
| Template Junior | 5 | 73.88 |
| Instruções de tarefa, parsing ou enigmas | 4 | 59.10 |

## RQ3 — Composição ponderada entre positivos

Os percentuais usam os pesos $N_h/n_h$ e condicionam aos positivos do grupo. Um objetivo de qualidade explícito corresponde a `quality_goal` preenchido.

### Definição ampla

| Categoria | A ($n=22$) | B ($n=6$) | C ($n=2$) | BC ($n=8$) |
| --- | --- | --- | --- | --- |
| mixed | 50.00% | 66.67% | 50.00% | 55.84% |
| explicit | 50.00% | 16.67% | 0.00% | 5.84% |
| implicit | 0.00% | 16.67% | 50.00% | 38.33% |
| preserve | 4.55% | 16.67% | 0.00% | 5.84% |
| alter | 40.91% | 66.67% | 50.00% | 55.84% |
| unspecified | 54.55% | 16.67% | 50.00% | 38.33% |
| presente | 18.18% | 16.67% | 50.00% | 38.33% |
| ausente | 81.82% | 83.33% | 50.00% | 61.67% |

### Definição estrita

| Categoria | A ($n=11$) | B ($n=2$) | C ($n=1$) | BC ($n=3$) |
| --- | --- | --- | --- | --- |
| mixed | 0.00% | 0.00% | 0.00% | 0.00% |
| explicit | 100.00% | 50.00% | 0.00% | 13.22% |
| implicit | 0.00% | 50.00% | 100.00% | 86.78% |
| preserve | 9.09% | 50.00% | 0.00% | 13.22% |
| alter | 0.00% | 0.00% | 0.00% | 0.00% |
| unspecified | 90.91% | 50.00% | 100.00% | 86.78% |
| presente | 18.18% | 50.00% | 100.00% | 86.78% |
| ausente | 81.82% | 50.00% | 0.00% | 13.22% |
