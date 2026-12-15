# RQ4 · Passagem B do mini-piloto P2

Validação 1:1 dos 18 commits e 132 hunks. As duas fichas coincidem com os blobs do commit 4a0a3dc. Os 18 IDs e 132 pares de IDs de hunk coincidem com os marcadores dos diffs e as contagens do manifesto. Todas as referências a hunks existem no respectivo commit.

A chave interna, a elegibilidade e a evidência de pais foram cruzadas com os pares e a população. Prompts e respostas agregados conferem com os turnos DevGPT. Em C005, o CSV interno contém um apóstrofo extra no texto agregado do prompt. A interface e o CSV final usam os turnos canônicos, concordantes com as duas bases derivadas. Os hashes dos insumos e o offset da diferença constam do JSON.

A linguagem da tabela é RepoLanguage do DevGPT. O diff pode conter outras linguagens. As datas são comparadas em UTC. O mesmo dia deixa a ordem intradiária indeterminada. A vinculação é documental e o mini-piloto descreve apenas os 18 casos.

## Distribuição cega

| Unidade | Rótulo | N |
| --- | --- | --- |
| Commit | pure | 0 |
| Commit | mixed | 5 |
| Commit | behavioral | 13 |
| Commit | unclear | 0 |
| Hunk | equivalent | 74 |
| Hunk | different | 57 |
| Hunk | unclear | 1 |

## Classe × estrato

| Estrato | pure | mixed | behavioral | unclear | Total |
| --- | --- | --- | --- | --- | --- |
| A | 0 | 0 | 0 | 0 | 0 |
| B | 0 | 1 | 2 | 0 | 3 |
| C | 0 | 4 | 11 | 0 | 15 |

## Classe × relação temporal

| Relação temporal | pure | mixed | behavioral | unclear | Total |
| --- | --- | --- | --- | --- | --- |
| strict_precedence | 0 | 1 | 1 | 0 | 2 |
| same_utc_day | 0 | 4 | 12 | 0 | 16 |

## Classe × estrato × linguagem

| Estrato | Linguagem | pure | mixed | behavioral | unclear | Total |
| --- | --- | --- | --- | --- | --- | --- |
| B | CSS | 0 | 1 | 0 | 0 | 1 |
| B | Python | 0 | 0 | 2 | 0 | 2 |
| C | CSS | 0 | 0 | 4 | 0 | 4 |
| C | Cython | 0 | 0 | 1 | 0 | 1 |
| C | Dockerfile | 0 | 0 | 1 | 0 | 1 |
| C | HTML | 0 | 1 | 1 | 0 | 2 |
| C | Java | 0 | 0 | 1 | 0 | 1 |
| C | JavaScript | 0 | 1 | 1 | 0 | 2 |
| C | Lua | 0 | 1 | 0 | 0 | 1 |
| C | Python | 0 | 1 | 0 | 0 | 1 |
| C | Shell | 0 | 0 | 2 | 0 | 2 |

## Triangulação estática

Nenhum RefactoringMiner executável ou wrapper configurado foi localizado. A interpretação estática usa os diffs e os vereditos cegos. Os estados abaixo registram disponibilidade por linguagem. Uma linguagem fora do escopo declarado ainda pode aparecer em um diff multilíngue.

| Linguagem | N como RepoLanguage | status_detector |
| --- | --- | --- |
| C | 0 | binary_unavailable |
| C++ | 0 | binary_unavailable |
| CSS | 5 | repository_language_outside_requested_scope |
| Cython | 1 | repository_language_outside_requested_scope |
| Dockerfile | 1 | repository_language_outside_requested_scope |
| HTML | 2 | repository_language_outside_requested_scope |
| Java | 1 | binary_unavailable |
| JavaScript | 2 | binary_unavailable |
| Kotlin | 0 | binary_unavailable |
| Lua | 1 | repository_language_outside_requested_scope |
| Python | 3 | binary_unavailable |
| Shell | 2 | repository_language_outside_requested_scope |
| TypeScript | 0 | binary_unavailable |

## Pré-codificação do alinhamento

L1 foi pré-preenchido a partir da presença de refatoração no veredito cego, conforme a definição solicitada. L2 e L3 são leituras preliminares de intenção humana, operação e alvo. Correspondências funcionais ficam registradas como evidência. Os quatro campos aguardam confirmação humana na interface.

| Nível | yes | no | unclear |
| --- | --- | --- | --- |
| L1 | 5 | 13 | 0 |
| L2 | 1 | 15 | 2 |
| L3 | 0 | 15 | 3 |

| Caso | Repo | Estrato | Linguagem | Relação | Classe A | Intenção | L1/L2/L3 | Evidência |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C001 | mgalgs/conf-files | C | Lua | strict_precedence | mixed | mixed | yes/yes/unclear | P1 e F01-H001/F01-H002. A separação da configuração e da implementação foi pedida. A extração do helper source_if_exists requer avaliação específica de L3. |
| C002 | poki/netlib | C | Dockerfile | same_utc_day | behavioral | no | no/no/no | P1/A1 e F01-H001 mostram correspondência funcional da correção SQL. |
| C003 | eodinzov94/IsraFit | C | HTML | same_utc_day | behavioral | no | no/no/no | P1 e F01-H001/F02-H001. O diff altera fluxo de interface e cálculos. |
| C004 | elliotrichh/github1 | C | Python | same_utc_day | mixed | no | yes/no/no | P1–P2 e F01-H001. Os renomes e o desacoplamento anotados em A não foram pedidos na consulta por fontes. |
| C005 | multi-imcookie/cookies | B | CSS | same_utc_day | mixed | no | yes/unclear/unclear | P2–P7/P32/P37–P42 e F02-H001/F08-H001. O objetivo funcional é rastreável. A correspondência estrutural da migração DAO→serviço exige confirmação. |
| C006 | kevinveenbirkenbach/cli-gnome-extension-manager | C | Shell | same_utc_day | behavioral | no | no/no/no | P1/A1 e F01-H001. O veredito cego registra efeitos observáveis em stdout e no fluxo. |
| C007 | scottatron/scottatron.com | C | CSS | same_utc_day | behavioral | no | no/no/no | P1/A1 e F01-H001/F02-H001/F03-H001 mostram correspondência funcional. |
| C008 | hoshotakamoto/banzukesurfing | C | HTML | same_utc_day | mixed | no | yes/unclear/unclear | P1–P2/A1–A2 e F01-H001/F02-H001. A escolha estrutural para tornar startPlaying testável é sugerida nas respostas. |
| C009 | bulatkhu/programmierung-und-programmiersprachen | C | Java | same_utc_day | behavioral | no | no/no/no | P1–P2/A1–A2 e F01-H001. O commit cria uma implementação MenuStructure. |
| C010 | davbaster/python | B | Python | same_utc_day | behavioral | no | no/no/no | P1 e turnos seguintes, F01-H001. A implementação é funcional. O termo lexical não determina intenção estrutural. |
| C011 | dantebarbieri/pi-picture-frame | C | Shell | same_utc_day | behavioral | no | no/no/no | P1 e turnos seguintes, F02-H001/F03-H001/F05-H001. L1 segue a classificação cega do conjunto. |
| C012 | ymerkos/awtsfaria | C | CSS | same_utc_day | behavioral | no | no/no/no | P1/A1 e F01-H001/F01-H002. A questão trata de comportamento da cena. |
| C013 | SupraSensum/TOP-project-etch-a-sketch | C | CSS | same_utc_day | behavioral | no | no/no/no | P1/A1 e F01-H001 mostram correspondência funcional de fórmula e alvo. |
| C014 | Atulaya123/reddit-next13-prisma-sql | C | CSS | same_utc_day | behavioral | no | no/no/no | P1–P2/A1–A2 e F01-H001. O diff muda a apresentação. |
| C015 | lightward/mechanic-tasks | C | JavaScript | same_utc_day | mixed | no | yes/no/no | P1–P5 e F03-H001/F04-H001. Reaproveitar código para uma funcionalidade nova não especifica mudança estrutural de código existente. L1 conserva mixed. |
| C016 | zzzeek/sqlalchemy | C | Cython | same_utc_day | behavioral | no | no/no/no | P1–P5 e F32-H002/F01-H001. Há alteração observável no texto do warning do runtime. |
| C017 | VoxturTijmen/Experimental | B | Python | same_utc_day | behavioral | no | no/no/no | P1–P6 e F01-H002/F01-H003. A opção é observável no diff. O sucesso do balanceamento fica aberto. |
| C018 | saimonmoore/jira-tools | C | JavaScript | strict_precedence | behavioral | no | no/no/no | P1–P7 e F01-H001. O alvo é código novo, apesar da organização em camadas. |
