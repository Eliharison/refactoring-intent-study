# Do Dito ao Feito — Resultados finais da P2 (RQ4)

## Integridade e retificação

Validação 1:1 de 18 linhas confirmadas, 18 commits, 18 conversas, 18 repositórios distintos e 132 hunks. Os três CSVs congelados coincidem com os blobs Git de 4a0a3dc (Passagem A) e 7b6b641 (consenso da Passagem B). Os marcadores dos diffs, as referências aos hunks, a chave interna, os pares e os estratos foram reconciliados. O JSON registra os hashes e a trilha por caso.

**C015 — revisão humana confirmada.** A classe cega permanece registrada como **mixed**. Na Passagem B, **L1=no, L2=no, L3=no**. Retificação na Passagem B: F01/F02 alteram apenas documentação/índices e F03/F04 criam arquivos Liquid/JSON novos sem código prévio reestruturado; portanto L1=no, L2=no e L3=no (intenção=no). O L1 derivado da classe cega corresponde a **5/18** commits com refatoração. O consenso da Passagem B confirma **4/18**.

## Tabela 1 — Anatomia populacional (698 pares)

| Estrato | Grupo de repositórios | Pares | Commits | Repos. | Anterior | Mesmo dia | Indet. | Posterior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | tisztamo/Junior | 77 | 77 | 1 | 0 | 77 | 0 | 0 |
| A | Demais Repositórios | 17 | 17 | 3 | 1 | 16 | 0 | 0 |
| A | Total | 94 | 94 | 4 | 1 | 93 | 0 | 0 |
| B | tisztamo/Junior | 145 | 145 | 1 | 0 | 145 | 0 | 0 |
| B | Demais Repositórios | 29 | 29 | 22 | 2 | 27 | 0 | 0 |
| B | Total | 174 | 174 | 23 | 2 | 172 | 0 | 0 |
| C | tisztamo/Junior | 353 | 353 | 1 | 0 | 353 | 0 | 0 |
| C | Demais Repositórios | 75 | 73 | 58 | 13 | 62 | 0 | 0 |
| C | Total | 428 | 426 | 59 | 13 | 415 | 0 | 0 |
| Sem estrato P1 | tisztamo/Junior | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Sem estrato P1 | Demais Repositórios | 2 | 2 | 2 | 0 | 0 | 2 | 0 |
| Sem estrato P1 | Total | 2 | 2 | 2 | 0 | 0 | 2 | 0 |
| Total | tisztamo/Junior | 575 | 575 | 1 | 0 | 575 | 0 | 0 |
| Total | Demais Repositórios | 123 | 121 | 78 | 16 | 105 | 2 | 0 |
| Total | Total | 698 | 696 | 79 | 16 | 680 | 2 | 0 |

As relações temporais contam pares. Anterior corresponde a strict_precedence (dia UTC da conversa anterior ao do commit). Mesmo dia corresponde a same_utc_day e deixa a ordem intradiária indeterminada. Indet. indica data ausente ou não interpretável. Posterior indica dia da conversa posterior ao do commit. Commits são deduplicados por SHA válido e repositórios por nome dentro de cada célula. Os totais reaplicam a deduplicação.

Dois pares (DuarteSerrao/TS e mapi223/JUMPlus) têm conversas sem correspondência na população P1 e sem data de conversa. Permanecem na linha **Sem estrato P1** para fechar o universo de 698 pares.

tisztamo/Junior concentra **575/698 pares (82,38%)**, todos no mesmo dia UTC. O grupo representa **77/94** pares do estrato A. Nenhum caso do estrato A integra o mini-piloto.

## Tabela 2 — Classificação e alinhamento (18 repositórios distintos, 132 hunks)

### Intenção do desenvolvedor × classe cega × L1 confirmado × estrato

| Estrato | I_dev | Classe A | L1 confirmado | N |
| --- | --- | --- | --- | --- |
| B | no | mixed | yes | 1 |
| B | no | behavioral | no | 2 |
| C | no | mixed | yes | 3 |
| C | no | mixed | no | 1 |
| C | no | behavioral | no | 11 |

O CSV e o JSON incluem as células zeradas para B e C. O cruzamento usa a intenção confirmada na Passagem B. O estrato indica sinais lexicais na conversa, e a intenção resulta da leitura dos pedidos do desenvolvedor.

### Distribuições

| Medida | Rótulo | N | Denominador |
| --- | --- | --- | --- |
| Classe cega A | pure | 0 | 18 |
| Classe cega A | mixed | 5 | 18 |
| Classe cega A | behavioral | 13 | 18 |
| Classe cega A | unclear | 0 | 18 |
| Equivalência local A | equivalent | 74 | 132 |
| Equivalência local A | different | 57 | 132 |
| Equivalência local A | unclear | 1 | 132 |
| I_dev confirmado | mixed | 0 | 18 |
| I_dev confirmado | explicit | 0 | 18 |
| I_dev confirmado | implicit | 0 | 18 |
| I_dev confirmado | no | 18 | 18 |
| I_dev confirmado | unclear | 0 | 18 |
| L1 derivado de A | yes | 5 | 18 |
| L1 derivado de A | no | 13 | 18 |
| L1 derivado de A | unclear | 0 | 18 |
| L1 confirmado | yes | 4 | 18 |
| L1 confirmado | no | 14 | 18 |
| L1 confirmado | unclear | 0 | 18 |
| L2 confirmado | yes | 0 | 18 |
| L2 confirmado | no | 17 | 18 |
| L2 confirmado | unclear | 1 | 18 |
| L3 confirmado | yes | 1 | 18 |
| L3 confirmado | no | 17 | 18 |
| L3 confirmado | unclear | 0 | 18 |
| Origem da operação | pedido_dev | 0 | 18 |
| Origem da operação | somente_S_llm | 1 | 18 |
| Origem da operação | oportunista_extra_chat | 3 | 18 |
| Origem da operação | sem_refatoracao_confirmada | 14 | 18 |
| Origem entre L1=yes | pedido_dev | 0 | 4 |
| Origem entre L1=yes | somente_S_llm | 1 | 4 |
| Origem entre L1=yes | oportunista_extra_chat | 3 | 4 |
| Relação temporal | strict_precedence | 2 | 18 |
| Relação temporal | same_utc_day | 16 | 18 |

Com L1=yes, **C001, C004 e C005** foram classificados como refatoração oportunista extra-chat. **C008** foi o único caso atribuído a uma proposta exclusiva do modelo no consenso (L2=unclear) e o único com L3=yes. O alvo identificado foi startPlaying em game.js. Nenhum dos 18 casos teve operação de refatoração solicitada pelo desenvolvedor e confirmada no código (L2=yes).

O piloto contém um commit por repositório e descreve os casos selecionados. O pareamento fornece evidência documental de alinhamento e a resolução temporal é diária. A interpretação é descritiva e restrita aos 18 pares selecionados.

### Apêndice — Casos confirmados

| Caso | Estrato | Repositório | RepoLanguage | Hunks | Relação temporal | I_dev | Classe A | L1 | L2 | L3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C001 | C | mgalgs/conf-files | Lua | 8 | strict_precedence | no | mixed | yes | no | no |
| C002 | C | poki/netlib | Dockerfile | 1 | same_utc_day | no | behavioral | no | no | no |
| C003 | C | eodinzov94/IsraFit | HTML | 2 | same_utc_day | no | behavioral | no | no | no |
| C004 | C | elliotrichh/github1 | Python | 1 | same_utc_day | no | mixed | yes | no | no |
| C005 | B | multi-imcookie/cookies | CSS | 22 | same_utc_day | no | mixed | yes | no | no |
| C006 | C | kevinveenbirkenbach/cli-gnome-extension-manager | Shell | 1 | same_utc_day | no | behavioral | no | no | no |
| C007 | C | scottatron/scottatron.com | CSS | 3 | same_utc_day | no | behavioral | no | no | no |
| C008 | C | hoshotakamoto/banzukesurfing | HTML | 3 | same_utc_day | no | mixed | yes | unclear | yes |
| C009 | C | bulatkhu/programmierung-und-programmiersprachen | Java | 1 | same_utc_day | no | behavioral | no | no | no |
| C010 | B | davbaster/python | Python | 1 | same_utc_day | no | behavioral | no | no | no |
| C011 | C | dantebarbieri/pi-picture-frame | Shell | 11 | same_utc_day | no | behavioral | no | no | no |
| C012 | C | ymerkos/awtsfaria | CSS | 2 | same_utc_day | no | behavioral | no | no | no |
| C013 | C | SupraSensum/TOP-project-etch-a-sketch | CSS | 1 | same_utc_day | no | behavioral | no | no | no |
| C014 | C | Atulaya123/reddit-next13-prisma-sql | CSS | 1 | same_utc_day | no | behavioral | no | no | no |
| C015 | C | lightward/mechanic-tasks | JavaScript | 7 | same_utc_day | no | mixed | no | no | no |
| C016 | C | zzzeek/sqlalchemy | Cython | 60 | same_utc_day | no | behavioral | no | no | no |
| C017 | B | VoxturTijmen/Experimental | Python | 6 | same_utc_day | no | behavioral | no | no | no |
| C018 | C | saimonmoore/jira-tools | JavaScript | 1 | strict_precedence | no | behavioral | no | no | no |

| Caso | Hunks citados na Passagem A | Evidência confirmada na Passagem B |
| --- | --- | --- |
| C001 | F01-H001, F01-H002, F01-H003, F01-H004 | P1 pede criar configuração zsh própria do zero (separar ~/.zshrc de zalgz.zsh é design inicial, não refatoração de código existente), logo Intenção=no. A Passagem A mixed e F01-H001/H002/H004 revelam extração do helper source_if_exists e reorganização modular (L1=yes), mas nem o dev (P1–P4) nem o ChatGPT (A1–A4) propuseram essa extração — trata-se de refatoração oportunista feita na IDE ao integrar o código, portanto L2=no e, por consequência, L3=no, pois o símbolo source_if_exists não aparece em nenhum turno. |
| C002 | F01-H001 | P1 pede apenas corrigir o erro "syntax error at or near LIMIT" no DELETE PostgreSQL, e A1 propõe reescrever a query com CTE (SELECT LIMIT 1 + DELETE USING por peer/game); é bugfix puro sem pedido de melhoria estrutural, logo Intenção=no. A Passagem A congelada é behavioral/different (F01-H001 troca query inválida por query executável), portanto L1=no e, por trava lógica, L2=no e L3=no. |
| C003 | F01-H001, F02-H001 | P1 e F01-H001/F02-H001. O diff altera fluxo de interface e cálculos. |
| C004 | F01-H001 | P1 pede lista de ferramentas Python/Tkinter para GUI de Tic Tac Toe e P2 pede "no examples just sources"; A1 só oferece exemplo genérico TicTacToeGUI e A2 apenas links, sem pedido de refatoração, logo Intenção=no. A Passagem A mixed e F01-H001 mostram reescrita CLI→GUI com renomes checkHorisontal/checkColums, desacoplamento de print em checkWin e ativação de checkTie (L1=yes), mas esses alvos não foram pedidos pelo dev nem propostos pelo ChatGPT, sendo refatoração oportunista extra-chat (L2=no, L3=no). |
| C005 | F02-H001, F02-H002, F08-H001, F10-H004, F05-H001 | • P1–P42 solicitam apenas implementar a feature funcional de seleção/filtragem de alergênicos (checkboxes, @RequestParam, filtragem em Service com exemplos genéricos em A32/A33 e P37–P42), sem pedido de reestruturação de código existente (Intenção=no). No commit (Passagem A mixed), as refatorações estruturais observadas (migração da ordenação sortName existente do DAO para SnackServiceImpl em F02-H002 e renomeação de validateForm) não foram solicitadas pelo dev nem propostas pelo modelo nos 42 turnos, configurando refatoração oportunista extra-chat (L1=yes, L2=no, L3=no). |
| C006 | F01-H001 | P1/A1 e F01-H001. O veredito cego registra efeitos observáveis em stdout e no fluxo. |
| C007 | F01-H001, F02-H001, F03-H001 | P1/A1 e F01-H001/F02-H001/F03-H001 mostram correspondência funcional. |
| C008 | F01-H001, F02-H001, F03-H001 | P1 pede apenas configurar Jest para rodar o teste e P2 cola o erro "ReferenceError: alert is not defined", sem pedido de refatoração, logo Intenção=no. A Passagem A mixed/different (F01-H001, F02-H001, F03-H001) mostra desacoplamento de alert() e export de startPlaying (L1=yes); a mudança foi proposta apenas em A2 ("refactor your code to return the string message") e adotada no diff, então L2=unclear; o alvo startPlaying/game.js coincide exatamente entre A2 e os hunks, logo L3=yes. |
| C009 | F01-H001 | P1–P2/A1–A2 e F01-H001. O commit cria uma implementação MenuStructure. |
| C010 | F01-H001 | P1 e turnos seguintes, F01-H001. A implementação é funcional. O termo lexical não determina intenção estrutural. |
| C011 | F02-H001, F03-H001, F03-H003, F05-H001, F07-H001 | P1 e turnos seguintes, F02-H001/F03-H001/F05-H001. L1 segue a classificação cega do conjunto. |
| C012 | F01-H001, F01-H002 | P1/A1 e F01-H001/F01-H002. A questão trata de comportamento da cena. |
| C013 | F01-H001 | P1/A1 e F01-H001 mostram correspondência funcional de fórmula e alvo. |
| C014 | F01-H001 | P1–P2/A1–A2 e F01-H001. O diff muda a apresentação. |
| C015 | F03-H001, F04-H001 | Retificação na Passagem B: F01/F02 alteram apenas documentação/índices e F03/F04 criam arquivos Liquid/JSON novos sem código prévio reestruturado; portanto L1=no, L2=no e L3=no (intenção=no). |
| C016 | F32-H002, F01-H001, F06-H001 | P1–P5 e F32-H002/F01-H001. Há alteração observável no texto do warning do runtime. |
| C017 | F01-H002, F01-H003, F02-H001, F03-H001 | P1–P6 e F01-H002/F01-H003. A opção é observável no diff. O sucesso do balanceamento fica aberto. |
| C018 | F01-H001 | P1–P7 e F01-H001. O alvo é código novo, apesar da organização em camadas. |
