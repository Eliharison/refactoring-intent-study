# Do Dito ao Feito · Guia de anotação 0.2.0

## P1 · Intenção do desenvolvedor | 100 conversas

Trabalhe individualmente. Importe o CSV em UTF-8, delimitador vírgula, colunas como texto. Preserve o ID e uma linha por conversa. Leia as colunas `developer_prompts_text` em sequência numérica. Elas continuam o mesmo texto. Quebras de parágrafo podem estar dentro de um turno. Considere todos os pedidos do desenvolvedor. Não abra links, procure o projeto ou tente reconstruir a resposta.

**Decisão.** Procure um pedido de mudança na estrutura interna de código existente. A preservação do comportamento pode estar implícita. Citação, nome de ferramenta, comentário em código e relato do que já aconteceu, sozinhos, não constituem pedido. Use a primeira condição aplicável.

| Rótulo | Como decidir | Exemplo |
|---|---|---|
| `mixed` | Há pedido estrutural identificável e também alteração funcional, mesmo em turnos diferentes. | “Extraia a validação e rejeite pedidos vazios.” |
| `explicit` | Pede refatoração ou especifica uma operação estrutural inequívoca. | “Refatore isto.” ou “Mova este método para a classe Pedido.” |
| `implicit` | Pede melhoria interna de código existente, sem indicar operação. | “Deixe esta função mais legível, mantendo a saída.” |
| `no` | A tarefa é outra, incluindo explicação, formatação isolada, geração inicial ou correção funcional isolada. | “Extraia o CEP deste JSON.” ou “O que é refatoração?” |
| `unclear` | Falta contexto para decidir entre as alternativas. | “Faça como você sugeriu.” sem pedido anterior identificável. |

Registre em `evidence` um trecho curto que sustente a decisão. Para pedidos revogados, use a última instrução válida e registre a revogação em `notes`. Descreva operação, alvo e objetivo de qualidade nas palavras do pedido. Deixe em branco o que não foi dito. Em `behavior_constraint`, use `preserve`, `alter` ou `unspecified` conforme a instrução expressa. Use confiança `high`, `medium` ou `low`. Explique baixa confiança em `notes`.

**Fechamento.** Nunca exclua dúvidas. Entregue sua ficha completa antes de discutir divergências. A coordenação congela as duas versões, calcula concordância e registra o consenso em outra cópia, mantendo ID e justificativa.

<div style="break-after: page"></div>

## P2 · Transformação observada | 15 a 20 commits

### Passagem A · Somente os diffs

Abra o arquivo `.diff` de cada caso como texto. Cada bloco `F01-H001` identifica arquivo e hunk. O sinal `-` pertence ao antes, `+` ao depois e o espaço a ambos. `MASK_…` substitui elementos identificadores. Não execute o código nem consulte histórico, detectores ou conversa.

1. **Por hunk**, complete `hunks.csv`. Descreva a transformação sintática, depois escreva separadamente o que cada versão faz. Passe das expressões e condições para a responsabilidade do trecho. Cite os blocos relacionados, inclusive remoção e reinserção em outro arquivo.
2. **Por commit**, preencha `stepwise_blind_p2.csv`. Componha os contratos antes e depois para as mesmas entradas e precondições. Compare retornos, erros, efeitos externos, mutação e ordem observável. Nas duas fichas use `equivalent` se a evidência sustenta preservação, `different` se há contraexemplo ou `unclear` se faltam dados. Registre o argumento ou contraexemplo. Uma diferença local pode ser compensada em outro hunk.
3. **Classifique o conjunto** com os IDs de evidência. Uma alteração estrutural precisa ser identificável independentemente da alteração funcional.

| Classe | Critério e caso de borda |
|---|---|
| `pure` | Reestruturação com contrato preservado. Exemplo — extrair cálculo mantendo argumentos, avaliação e exceções. |
| `mixed` | Reestruturação e mudança observável. Exemplo — extrair cálculo e alterar arredondamento. |
| `behavioral` | Mudança observável sem refatoração separável. Exemplo — trocar `>` por `>=` ou incluir uma função nova com efeito externo. |

Se nenhuma classe for sustentada, deixe a classe pendente e justifique em `uncertainty`. Exemplos incluem formatação isolada e dependência externa oculta. Um commit misto é compatível com *floss*. Um commit puro isolado não demonstra uma sessão prolongada *root-canal* (Murphy-Hill et al., §3.5).

### Passagem B · Só após congelar A

Registre separadamente o pedido humano (`I_dev`) e a sugestão (`S_llm`). Compare o pedido com o código em L1 (objetivo), L2 (operação) e L3 (alvo). Use `yes`, `no` ou `unclear` por nível. Cite prompt e hunk. Se só o modelo sugeriu a operação, marque L2 como `unclear` para o pedido. Mesmo dia UTC deixa a ordem intradiária indeterminada. Alinhamento não estabelece autoria ou causalidade. Preserve A sem alterações.
