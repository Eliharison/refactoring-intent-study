# Auditoria da replicação do artigo MSR 2024

## Fontes dos autores

- Página de artefatos do artigo: https://smilevo.github.io/self-affirmed-refactoring/MSR24_index.html
- Pipeline disponibilizado na página: https://github.com/AnonymousResearcherSubmission/devgpt-pipeline, commit 5b778f896dd2584b92e10925859d30ca5c89bef7. O código corresponde ao commit 64c07c0 de 11/12/2023; a alteração posterior afeta somente o README.
- Banco disponibilizado na página: https://drive.google.com/drive/folders/1p7Svf66c8bmksNF8xgLfiugnblF8SO4q, arquivo `devgpt.sqlite`, ID 1mteQpqRcIK2GMRE-0JvPU_aVrSgGALMY. Cópia local: `data/raw/devgpt_authors.sqlite`, 159502336 bytes, SHA-256 e7181c76257b7d3f3aa691cbc5aa074e92f71f57427cbb25f98778a79eba7bd8; `PRAGMA quick_check` retornou `ok`.
- Repositório DevGPT: https://github.com/NAIST-SE/DevGPT. No commit 186a8c629462b4ef22d9657dfa57cedb75dd51e8, de 23/01/2024, antes do preprint de 08/02/2024, os 54 arquivos JSON têm SHA-256 idênticos aos objetos Git LFS desse commit. A comparação usou os OIDs dos ponteiros Git LFS e o conteúdo efetivamente extraído, não somente nomes ou datas. Isso verifica o conteúdo do repositório nesse commit, não prova que os pesquisadores escolheram esse exato commit.
- A seção 2.1 do [preprint](https://arxiv.org/html/2402.06013#S2.SS1) e o [Dockerfile publicado](https://github.com/AnonymousResearcherSubmission/devgpt-pipeline/blob/5b778f896dd2584b92e10925859d30ca5c89bef7/Dockerfile#L26) apontam para a [v9 do DevGPT](https://zenodo.org/records/10086809). O SHA-256 do ZIP local corresponde ao manifesto do projeto.

## Evidência do estudo posterior

Na seção II-B do [artigo de 2025](https://arxiv.org/html/2509.08090#S2.SS2), AlOmar et al. repetem os totais de 470 commits, 69 issues e 176 arquivos e relatam a exclusão de 13 conversas duplicadas e 53 links do ChatGPT inválidos. O texto fornece os totais de exclusão. A regra exata de deduplicação, a distribuição das exclusões por tipo de fonte e os identificadores dos casos permanecem em aberto.

O SQLite da [página de artefatos de 2025](https://smilevo.github.io/self-affirmed-refactoring/GPT-refactoring/index.html) tem o mesmo SHA-256 do banco de 2024. Ao comparar as duas cópias públicas do pipeline sem metadados Git e caches Python, a única diferença foi o README. O ZIP de avaliação de prompts de desenvolvedores contém 31 arquivos de exemplos.

## O que os artefatos efetivamente mostram

O pipeline identifica registros usando campos de conteúdo e mantém snapshots; a extração previamente implementada neste projeto escolhe uma representação por URL de conversa. Assim, suas unidades e contagens não são diretamente equivalentes. O arquivo `devgpt_pipeline/extract/extractdata.py` do pipeline publicado lista `commit` duas vezes e não inclui `file`; logo, não fornece por si só uma reconstrução completa da extração de arquivos descrita no artigo. O banco compartilhado tem 9 snapshots, 3.079 issues, 1.690 pull requests, 11.826 registros sharing e 40.866 turnos em conversation, mas a tabela `commit` está vazia e não há tabela de arquivos. A coluna `conversation.language` está nula em todos os registros. O esquema do banco também difere do modelo do pipeline publicado. Integridade SQLite não demonstra completude ou que seja a versão final usada para as análises.

Para conferir, abrir o banco em modo somente leitura e executar:

```sql
SELECT name FROM sqlite_master WHERE type = 'table';
SELECT COUNT(*) FROM "commit";
SELECT COUNT(*), SUM("Prompt" IS NOT NULL AND TRIM("Prompt") <> ''),
       SUM(LOWER("Prompt") LIKE '%refactor%') FROM conversation;
SELECT s.type, COUNT(*) AS turns, COUNT(DISTINCT s.id) AS sharing_rows,
       COUNT(DISTINCT s.url) AS sharing_urls
FROM conversation c JOIN sharing s ON s.id = c.sharing_id
WHERE LOWER(c."Prompt") LIKE '%refactor%'
GROUP BY s.type;
```

O último comando resulta em 409 turnos e 82 URLs de conversa para `commit`; 72 turnos e 6 URLs de conversa para `issue`. Essas são unidades diferentes das declaradas no artigo e do método de deduplicação anterior. Não foram encontradas as regras finais ou as anotações que permitam reconstruir de modo verificável as contagens publicadas de 470 commits, 69 issues e 176 arquivos.

## Teste executado do pipeline dos autores

Em ambiente isolado Python 3.11, com spaCy 3.7.2 e en_core_web_sm 3.7.1, foi executado `DataExtractor.process()` do código original, separadamente nos nove snapshots e com `PYTHONHASHSEED=0`. Como o extrator publicado não lista arquivos de código, estes não foram processados. As saídas e logs estão em `data/raw/author_pipeline_snapshots/`. O processo não executou o pipeline completo de banco, detecção/tradução e processamento distribuído.

Nas saídas do extrator, para cada prompt que continha `refactor` ignorando caixa após remoção de apóstrofos, foram chamadas diretamente as funções originais `__spacy_tokenizer` e `check_for_match(..., 'refactor*')`. As funções Dask foram substituídas apenas no carregamento dos módulos, devido a falha de importação do Dask; não participaram do teste. Não foi feita passagem exaustiva pelo tokenizador de prompts sem essa pré-seleção. Não se executou tradução. Contagens repetem registros presentes em snapshots diferentes e representam turnos, não necessariamente artefatos únicos.

Resultado: 455 turnos associados a commits, 75 a issues, 36 a pull requests e 3 a Hacker News; nenhum erro no tokenizador entre os candidatos. Esses totais não reproduzem diretamente as quantidades 470/69/176 do artigo, que usam outra unidade descrita como artefatos e incluem arquivos de código. As contagens por snapshot e por registros de artefato estão em `outputs/tables/author_extraction_filter_test.json`.

No banco SQLite publicado pelos autores, o mesmo teste encontrou 409 turnos de commits e 72 de issues; não há tabela de arquivos, e a tabela de commits está vazia. Os resultados estão em `outputs/tables/author_filter_test.json`.

Scripts usados: `scripts/run_author_extract.py` e `scripts/run_author_filter.py`. Reexecutar o primeiro recria/sobrescreve as saídas experimentais em `data/raw/author_pipeline_snapshots`, e o segundo sobrescreve seu JSON em `outputs/tables`. São necessários o ambiente e o clone local descritos acima; `run_author_filter.py` precisa de `PYTHONPATH` apontando para o clone do pipeline.

## Aplicação do filtro diretamente ao DevGPT v9

O script `scripts/verificar_filtro_artigo.py` lê os JSONs de commits, issues e arquivos de código diretamente do ZIP v9. Usa as funções originais de tokenização e busca por `refactor*` em todos os prompts não vazios, sem pré-filtro por substring. A leitura direta inclui os arquivos de código omitidos pelo extrator público e preserva as ocorrências entre snapshots. O teste usa o texto original. A configuração do tradutor publicado só ativa títulos e corpos de issues, enquanto o artigo descreve uma etapa de tradução para conteúdo em outros idiomas.

Em PowerShell, a partir da raiz do projeto, com Python 3.11, spaCy 3.7.2, modelo `en_core_web_sm` 3.7.1 e `ijson` no ambiente isolado:

```powershell
$env:PYTHONPATH = 'src;data/raw/article_author_pipeline'
& 'data/raw/article_author_env/Scripts/python.exe' scripts/verificar_filtro_artigo.py
```

O CSV `outputs/tables/verificacao_filtro_artigo.csv` localiza cada ocorrência pelo arquivo do ZIP e pelos índices do registro, compartilhamento e turno. O JSON de mesmo nome registra as unidades de contagem e os totais por snapshot.

Foram avaliados 133.644 prompts nos nove snapshots. A conferência dos identificadores e posições mostrou que as 810 ocorrências são as mesmas da busca por substring no texto original.

| Unidade | Commits | Issues | Arquivos de código |
|---|---:|---:|---:|
| Turnos selecionados nos nove snapshots | 519 | 75 | 216 |
| Registros de origem com pelo menos um turno selecionado | 467 | 52 | 101 |
| Pares URL de artefato e snapshot selecionados | 405 | 52 | 101 |
| URLs distintas de artefato selecionadas | 94 | 8 | 59 |
| Artefatos relatados no artigo | 470 | 69 | 176 |

As linhas usam unidades diferentes. Os artefatos públicos deixam em aberto a regra que leva dos registros brutos ao conjunto final. Esta execução cobre a etapa lexical e não inclui a curadoria histórica ou as anotações temáticas dos autores.

## Execução do Docker e comparação dos bancos

Em 4 de dezembro de 2026, o build do Dockerfile público falhou ao instalar `fasttext==0.9.2` com Pipenv. Uma receita de compatibilidade compilou o fastText com as dependências de compilação instaladas. Essa imagem usou a extração local do DevGPT v9 e executou as migrações originais. O controlador falhou antes da extração ao importar `dask.dataframe`. A mesma falha de importação ocorreu na tentativa com Dask 2024.2.1. Os logs estão em `outputs/logs/docker-msr24-build.log`, `docker-msr24-compat-run.log` e `docker-msr24-dask-build.log`.

O contêiner criou um SQLite com a revisão Alembic `34b6e62df7b4` e 11 tabelas. O SQLite distribuído registra `11acc7e12c01` e tem 7 tabelas. A revisão do banco distribuído não aparece no histórico do clone público. Entre as tabelas criadas pelas migrações estão `discussion`, `hackernews`, `language` e `keywordmatch`, ausentes no banco distribuído.

Em um teste independente, `DataExtractor` e `DataLoader` originais rodaram com os nove snapshots do v9 no ambiente local Python 3.11, com `PYTHONUTF8=1` e `PYTHONHASHSEED=0`, sobre um SQLite isolado inicializado pelas mesmas migrações.

| Conteúdo | SQLite distribuído | Extração e carga do código publicado |
|---|---:|---:|
| Snapshots | 9 | 9 |
| Compartilhamentos | 11.826 | 11.826 |
| Issues | 3.079 | 3.079 |
| Pull requests | 1.690 | 1.690 |
| Registros de commit | 0 | 2.969 |
| Turnos de conversa | 40.866 | 42.551 |

Na comparação dos turnos por nome do snapshot, tipo e URL do compartilhamento, posição, prompt e resposta, a carga reproduziu os 40.866 turnos distribuídos e gerou 1.685 ocorrências adicionais. A comparação preserva multiplicidade. Isso mostra que o código publicado recupera o conteúdo de conversa distribuído nessas unidades. O teste de carga termina antes da detecção de idioma, tradução e filtragem.
