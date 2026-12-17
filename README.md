# Do Dito ao Feito — reprodução do estudo DevGPT v9

O pacote recompõe a população do DevGPT v9, repete os sorteios, aplica os julgamentos congelados e compara as tabelas geradas com o registro de resultados em `c5134b8`. As análises do pacote pressupõem acesso aos rótulos após o descegamento. Use as fichas vazias dos sorteios para uma nova rodada cega.

## Execução com Docker Compose

Com Docker Desktop em modo Linux, execute na raiz deste pacote o comando abaixo.

```sh
docker compose run --rm --build reproduce
```

A primeira construção requer acesso à imagem Python, aos pacotes Debian e ao PyPI. Para reutilizar o conjunto de dados, coloque o arquivo original em `input/DevGPT.zip` antes de executar. Na ausência dele, a receita baixa o arquivo do Zenodo. A montagem de entrada é somente leitura. Reserve 8 GB livres por execução, além do espaço da imagem.

A receita roda os testes, a reconstrução literal da Fase 0, os dois pilotos, as figuras com Matplotlib e o inventário suplementar. Cada execução grava um diretório novo em `runs/<data-hora-UTC>/`. O arquivo `verificacao.json` confirma a conferência das tabelas. Aguarde também a mensagem final de conclusão para confirmar que as figuras e o suplemento foram produzidos. A seção 3 descreve os dois testes adicionais com o código dos autores, que exigem outro ambiente. Para executá-los após o Docker, defina `$run` com o caminho absoluto da execução e `$zip` com o caminho do ZIP usado.

As figuras do Linux podem ter fontes e hashes diferentes dos arquivos de referência do Windows. A comparação das tabelas e dos resultados JSON usa os valores integrais. A receita funciona a partir de uma árvore de arquivos sem histórico Git. Os identificadores de commits nos manifestos e nas referências metodológicas pertencem ao repositório de pesquisa de origem.

## 1. Preparar o ambiente local como alternativa ao Docker

Instale Git e CPython 3.13.3, a versão usada na validação dos pilotos. Reserve pelo menos 6 GB para o ZIP, a extração e os arquivos intermediários. Execute na raiz do checkout. Os comandos abaixo usam PowerShell.

```powershell
py -3.13 -m venv .venv
$py = (Resolve-Path .venv/Scripts/python.exe).Path
& $py -m pip install -e ".[dev]"
& $py -m pytest -q
```

Em Linux ou macOS, crie o ambiente com `python3.13 -m venv .venv` e use `.venv/bin/python` nos comandos. O roteiro foi validado no Windows.

## 2. Gerar a Fase 0 literal, a P1 e a P2

O DevGPT v9 vem do Zenodo, DOI `10.5281/zenodo.10086809`. O ZIP esperado tem 681.551.967 bytes e SHA-256 `df66fc4859bd8350a2ac5bf5439c01f150ddb05d019f62886f090a0d55d5c0a5`. O script confere esse hash antes da extração.

```powershell
$run = Join-Path (Get-Location) 'outputs/reproducao-01'
& $py scripts/reproduzir_estudo.py --out-dir $run
```

Se já tiver o ZIP, acrescente `--archive C:/caminho/DevGPT.zip` para executar a etapa com a cópia local. Use um diretório novo a cada tentativa. A P2 usa a evidência coletada e versionada em `data/manifests/pilotos/p2/internal/github.json`, sem consultar novamente o GitHub.

| Destino dentro de `$run` | O que conferir |
| --- | --- |
| `data/manifests/` e `data/derived/` | Inventário dos 54 JSONs, extração, normalização e população de 3.174 conversas no recorte P1. |
| `historical/data/derived/` | CSVs no formato histórico original, verificados pelos hashes congelados. |
| `outputs/tables/reconstrucao_selecao.json` | Contagens da busca literal da Fase 0. |
| `draw_p1/` e `review_p1/p1_interrater_agreement.json` | Sorteio de 100 conversas, 30/40/30, e concordância nominal A × B. |
| `outputs/tables/p1_pilot_results/` | Nove tabelas, relatório e JSON de RQ1–RQ3. |
| `draw_p2/` | Funil de 698 pares, chave, registros de elegibilidade e 18 diffs com 132 hunks. |
| `outputs/tables/p2_pilot_results/` | Quatro tabelas e JSON de RQ4. O caso C015 mantém a classe cega `mixed` e a confirmação `L1=no`. |
| `verificacao.json` | Recibo da comparação automática, incluindo os hashes dos 18 diffs e das tabelas geradas. |

A projeção histórica conserva os valores e a ordem do cadastro P1, remove a coluna posterior `candidate_constructs` e preserva a representação original dos caminhos com barras invertidas. Ela também remove `author_at` e `parent_sha` da exportação histórica dos pares e preserva a ausência original de `repo_language` no par `11a9d4d0712aa51e1d7d`. O formato atual continua disponível em `data/derived/`.

Os CSVs são comparados célula por célula, os resultados JSON por conteúdo e o relatório P1 por texto. Os bytes e metadados de proveniência dos arquivos podem diferir. Na P2, os campos de integridade são registrados no recibo, com verificação das fichas históricas por blob Git, e o JSON regenerado contém os resultados substantivos. O resumo preliminar do descegamento fornece o hash da evidência GitHub. A comparação usa os resultados finais.

O arquivo [codificador_b_p1.txt](prompts/codificador_b_p1.txt) registra as instruções do avaliador B e a origem dos metadados de execução. As decisões por ID estão em `data/manifests/pilotos/p1/llm_judge_B_decisions.jsonl`. Os julgamentos do avaliador humano, do LLM e da adjudicação são observações congeladas. Para reproduzir os cálculos, reutilize os rótulos e o codebook versionados. Executar outra sessão de avaliação seria um novo experimento.

## 3. Repetir as duas verificações da Fase 0 com o código dos autores

Esta etapa usa um ambiente separado com Python 3.11.9, o tokenizador spaCy e o código dos autores no commit `5b778f896dd2584b92e10925859d30ca5c89bef7`.

```powershell
$repo = (Get-Location).Path
$authorCode = Join-Path $run 'author-source'
git clone https://github.com/AnonymousResearcherSubmission/devgpt-pipeline.git $authorCode
git -C $authorCode checkout --detach 5b778f896dd2584b92e10925859d30ca5c89bef7
py -3.11 -m venv (Join-Path $run 'author-venv')
$authorPy = Join-Path $run 'author-venv/Scripts/python.exe'
& $authorPy -m pip install -r requirements-fase0-autores.txt

# Ajuste para o mesmo ZIP se usou --archive na etapa 2.
$zip = Join-Path $run 'data/raw/DevGPT.zip'
$env:PYTHONPATH = "$repo/src;$authorCode"
$env:PYTHONUTF8 = '1'
& $authorPy scripts/verificar_filtro_artigo.py --root $run --archive $zip
Push-Location $run
try {
    & $authorPy "$repo/scripts/phase0_audit/run_author_extract.py" --author-source $authorCode
    if ($LASTEXITCODE -ne 0) { throw 'A extração dos autores falhou.' }
    & $authorPy "$repo/scripts/phase0_audit/run_author_filter.py"
} finally {
    Pop-Location
}
```

Compare `verificacao_filtro_artigo.json` e `author_extraction_filter_test.json`, em `$run/outputs/tables/`, com os homônimos versionados em `outputs/tables/`. O primeiro aplica o tokenizador e o filtro aos prompts originais. O segundo passa pelo extrator dos autores e usa uma pré-seleção textual de candidatos antes do tokenizador. As duas verificações preservam ocorrências por snapshot e têm escopos distintos.

## 4. Regenerar as três figuras e o suplemento

O motor usado na validação das figuras é ReportLab no Windows, com Times New Roman, Segoe UI Symbol e `pdftoppm` do Poppler no PATH. O script também aceita `--motor matplotlib` em um ambiente com Matplotlib. O ambiente de renderização determina a fidelidade de bytes dos PDFs e PNGs. Os seis arquivos da execução validada coincidiram com `paper/figures/SHA256SUMS` (ReportLab 5.1.3 e Poppler 26.11.0).

```powershell
& $py -m pip install -r requirements-figures.txt
& $py paper/figures/gerar_figuras.py --motor reportlab --tables-dir "$run/outputs/tables" --out-dir "$run/figuras"
& $py paper/suplementar_estratoA/extrair_estratoA.py --offline --run-dir $run --out-dir "$run/suplementar"

Get-Content paper/figures/SHA256SUMS | ForEach-Object {
    $expected, $name = $_ -split '  ', 2
    $actual = (Get-FileHash (Join-Path "$run/figuras" $name)).Hash.ToLowerInvariant()
    if ($actual -ne $expected) { throw "Figura divergente: $name" }
}
```

O suplemento usa os 16 diffs arquivados e o registro da coleta para rastrear os 17 pares de A fora de `tisztamo/Junior`, incluindo o caso cuja verificação de pai ficou indisponível.
