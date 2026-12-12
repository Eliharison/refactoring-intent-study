# Instruções para agentes

## Caminhos a ignorar na exploração inicial

Para reduzir viés de ancoragem e consumo de contexto, não liste, pesquise nem leia os caminhos e padrões abaixo durante a exploração inicial ou auditorias gerais, salvo quando o usuário solicitar expressamente sua consulta ou quando forem necessários para cumprir a tarefa. Nesse último caso, consulte apenas o necessário e informe o motivo.

- `docs/parecer-metodologico.md`
- `docs/roteiro-seminario.md`
- `docs/drafts/`
- `archive_notes/`
- `*.bak` e `*.old`
- `outputs/`
- `data/annotations/` e `data/derived/`
- `data/raw/`
- `*.zip`, `*.sqlite`, `*.sqlite3`, `*.db` e `*.jsonl`
- `scripts/auditar_estados_historicos.py`
- `scripts/reconstruir_selecao.py`
- `scripts/run_author_extract.py`
- `scripts/run_author_filter.py`
- `scripts/verificar_filtro_artigo.py`
- `scripts/verificar_links_duplicatas.py`
- `scripts/phase0_audit/`
- `.venv/`, `venv/`, diretórios correspondentes a `*env*/` e `__pycache__/`
- `.pytest_cache/`, `.mypy_cache/` e `.ruff_cache/`
- `*.egg-info/`, `build/`, `dist/` e `Pipfile.lock`

Os arquivos em `data/manifests/*.json` permanecem disponíveis para conferência de hashes e contagens. Estas instruções orientam o comportamento do agente; não constituem bloqueio técnico de acesso.
