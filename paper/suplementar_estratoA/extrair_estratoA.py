"""Inventário do estrato A fora de tisztamo/Junior. Python 3.11+ e Git.

Na raiz do repositório, execute
    python -B paper/suplementar_estratoA/extrair_estratoA.py --offline

Sem --offline, busca no GitHub somente .diff ausentes com pai único.
coleta_github.json é o registro da coleta original, incluindo hashes dos textos
e respostas da API. Não reescreve a evidência histórica em novas execuções.
Não executa os patches nem importa código dos projetos inspecionados.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
DATA = ROOT / "data" / "derived"
P1 = ROOT / "data/manifests/pilotos/p1"
P2 = ROOT / "data/manifests/pilotos/p2"
INTERNAL = P2 / "internal"
DIFFS = OUT / "diffs"
CSV = OUT / "estratoA_nao_junior.csv"
MD = OUT / "inventario_estratoA_nao_junior.md"
LOG = OUT / "coleta_github.json"
sys.path.insert(0, str(ROOT / "src"))
from refactoring_intent_study.p2 import timing
from refactoring_intent_study.stepwise import SOURCE, parse_hunks, valid_sha

REPOS = {"pbrudny/jobsforit-de": 13, "hoshotakamoto/banzukesurfing": 3, "grnpin/textbox": 1}
RX = re.compile(r"\brefactor\w*\b", re.I)
csv.field_size_limit(32 * 1024 * 1024)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def index(path, field):
    result = {}
    for row in rows(path):
        key = row[field]
        check(key and key not in result, f"Chave ausente ou duplicada em {path.name}")
        result[key] = row
    return result


def collect_pairs(data, draw, conversations):
    design = read_json(P1 / "sampling_design.json")
    summary = read_json(draw / "p2_summary.json")
    pop_path, pairs_path = data / "population_paper_scope.csv", data / "p2_commit_pairs.csv"
    for path, expected in [
        (pop_path, design["population_sha256"]), (P1 / "sample_p1.csv", design["key_sha256"]),
        (pairs_path, summary["pairs_sha256"]), (INTERNAL / "github.json", summary["evidence_sha256"]),
    ]:
        check(digest(path.read_bytes()) == expected, f"SHA-256 divergente em {path.name}")

    population = index(pop_path, "conversation_id")
    eligibility = index(draw / "internal/eligibility.csv", "pair_id")
    github = read_json(INTERNAL / "github.json")
    sample = index(P1 / "sample_p1.csv", "conversation_id")
    selected = []
    for r in rows(pairs_path):
        if r["repo_name"].casefold() == "tisztamo/junior":
            continue
        # A P2 também contém vínculos sem Prompt observável, fora do escopo da P1.
        a = population.get(r["conversation_id"])
        hit = bool(RX.search(r["developer_prompts_text"]))
        check(hit == (r["p1_baseline_match"] == "True") == bool(a and a["stratum"] == "A"),
              f"Filtro P1/P2 divergente em {r['pair_id']}")
        if a and a["stratum"] == "A":
            selected.append(r)
    check(Counter(r["repo_name"] for r in selected) == REPOS, "Distribuição diferente da esperada")
    check(len({r["commit_sha"][:7] for r in selected}) == 17, "SHA repetido ou prefixo ambíguo")
    cids = {r["conversation_id"] for r in selected}
    wanted = {sample[c]["blind_id"] for c in cids & sample.keys()}
    labels = [r for r in rows(P1 / "consensus_p1.csv") if r["blind_id"] in wanted]
    consensus = {r["blind_id"]: r["refactoring_intent"] for r in labels}
    check(set(consensus) == wanted and len(labels) == len(wanted), "Falha no vínculo com o consenso")
    prompts = prompt_spans(cids, population, conversations)
    for r in selected:
        c, sha, repo = r["conversation_id"], r["commit_sha"], r["repo_name"]
        a, e = population[c], eligibility[r["pair_id"]]
        check(valid_sha(sha) and all(r[k] == e[k] for k in ("repo_name", "conversation_id", "commit_sha")), sha)
        check(r["original_conversation_url"] == a["original_url"] and
              r["developer_prompts_text"] == a["developer_prompts_text"], f"Dados P1/P2 divergentes {sha}")
        check(r["artifact_url"] == f"https://github.com/{repo}/commit/{sha}", "URL inesperada")
        dates = timing(r)
        check(dates["temporal_order_valid"] and all(str(dates[k]) == e[k] for k in
              ("conversation_day_utc", "commit_day_utc", "same_utc_day", "temporal_order_valid")), sha)
        parents = github["parents"].get(sha)
        if repo == "grnpin/textbox":
            check(e["parent_status"] == "unverified" and not e["parent_sha"] and parents is None
                  and sha not in github["log"] and github["visited"].get(sha) == "unavailable",
                  "Rever a evidência de textbox")
        else:
            check(e["parent_status"] == "single_parent" and valid_sha(e["parent_sha"]) and
                  sha != e["parent_sha"] and parents == [e["parent_sha"]], "Pai divergente")
        check(sha not in github["evidence"] and e["patch_status"] == "not_collected"
              and e["usable_code_diff"] == "False", "Mudança no cache histórico da P2")
        if c in sample:
            check(sample[c]["stratum"] == "A" and consensus[sample[c]["blind_id"]], "Amostra P1")
        r.update(e, excerpts=prompts[c], label=consensus[sample[c]["blind_id"]] if c in sample else "")
    # Ordenação estável por repositório, preservando a ordem interna dos pares da P2.
    return sorted(selected, key=lambda r: list(REPOS).index(r["repo_name"]))


# Recortes contíguos escolhidos por conversa, sem consultar as respostas.
# Cada string deve ocorrer literalmente no Prompt do turno associado.
QUOTES = {
    "73e56b34": ["job board app with legacy codebase (React / Contentful / MobX) as a starting point for AI-powered refactoring. Create a readme.md for this project"],
    "186b240c": ["I have a server.js  please refactor it"],
    "6a73f8aa": ["Refactor given component using functional components and hooks."],
    "13ce58f0": ["Refactor given component using functional components and hooks."] * 2,
    "2c6fc7ca": ["Refactor given component using functional components and hooks.",
                 "create a git commit for that refactoring."],
    "722a4dd0": ["Refactor given file", "Refactor given component:", "refactor given component:",
                 "create a git commit for heading refactoring"],
    "1b4cef3c": ["please refactor", "Please refactor:", "apply also other refactoring changes to that file"],
    "3daea8b1": ["TopNav.js you refactored", "please refactor style.module.scss", "Button.js please refactor",
                 "Container.js please refactor", "Hamburger.js please refactor", "GallerySlider.js refactor it",
                 "Map.js refactor it", "SalaryRange.js refactor it", "SearchStatistics.js refactor it"],
    "d18913ea": ["help me refactor it.", "Refactoring the whole React codebase with ChatGPT",
                 "Refactoring a single class with ChatGPT", "the whole refactoring",
                 "my refactoring series and add useful hashtags"],
    "e250d511": ["finally we will discuss refactoring the existing unit tests i didn't send you yet"],
    "99d2d02f": ["refactor this code."],
}


def prompt_spans(cids, population, conversations):
    result = {}
    with conversations.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not any(c in line for c in cids):
                continue
            conversation = json.loads(line)
            c = conversation["conversation_id"]
            if c not in cids:
                continue
            check(c not in result, f"Conversa duplicada {c}")
            turns = conversation["turns"]
            merged = "\n\n".join(t["prompt"] for t in turns if t["prompt"].strip())
            check(merged == population[c]["developer_prompts_text"] and
                  RX.findall(merged) == json.loads(population[c]["baseline_matches"]), c)
            hits = [t for t in turns if RX.search(t["prompt"])]
            snippets = QUOTES[c.removeprefix("devgpt_")[:8]]
            check(0 < sum(len(s.split()) for s in snippets) <= 30, "Limite de palavras")
            result[c] = []
            for t, s in zip(hits, snippets, strict=True):
                check(s in t["prompt"] and RX.search(s), f"Recorte inválido em {c}")
                result[c].append({"turn_index": t["turn_index"], "texto": s})
    check(set(result) == cids, "Faltam turnos normalizados")
    return result


# Descrições por arquivo, na ordem do patch revisado. Só se aplicam à versão
# com SHA-256 igual ao registrado em coleta_github.json.
NOTES = {
    "cfb4dc4": [
        "Remove a seção `Features` e duas linhas `# jobsforit-de`. Adiciona `Contributing` e `Steps for Contributing`.",
    ],
    "e4fd1a4": [
        "Acrescenta `require('dotenv').config()` e `|| 'master'` em `CONTENTFUL_CONFIG.environment`. Muda a string `xml` em `generateSitemap` e retira `/brand-room` da lista em `sitemapGenerator`.",
    ],
    "cda0c32": [
        "Acrescenta a dependência `dotenv`, versão `^16.3.1`.",
        "Inclui `dotenv` e `fs.promises`. Altera `getJob`, os handlers de `/jobs/:id` e `/*` e a chamada `app.listen`. Introduz `PORT`, `MAIN_TITLE`, `MAIN_DESCRIPTION`, `MAIN_IMAGE` e `FILE_PATH`. Remove `MANAGER_TOKEN` e `filePathPolicy`.",
        "Adiciona a entrada `dotenv@^16.3.1`.",
    ],
    "c02f0ff": [
        "A classe `FilterButton` dá lugar a uma função envolvida por `observer` e `withRouter`. `showRipple`, `renderRippleSpan`, `cleanUp` e `callCleanUp` passam a funções locais. Saem `render` e acessos a `this.state`. Entram `useState`, `useContext`, `useRef` e `useEffect`.",
        "Substitui a classe `ThemeSwitcher` e seu `render` por uma função com `useContext(ThemeContext)` e `className` local.",
    ],
    "608b384": [
        "Altera espaços, recuo do JSX de `AddMoreButton` e a quebra de linha após a exportação.",
        "Troca a classe `TechnologySlider` por função. Declara `prevButton` e `nextButton` com `useRef` e lê `ThemeContext` com `useContext`.",
        "Troca o parâmetro `props` de `JobHeader` por desestruturação e altera as referências no JSX e os imports.",
        "Troca a classe `ZeroJobs` por função. `resetAllFilters` passa de método a função local e sai a declaração de `render`.",
    ],
    "f34f396": [
        "Substitui a classe `Timeline` e o método `render` pela função `Timeline({ steps, currentStep })`. Muda as referências a `this.props` e a disposição do JSX.",
    ],
    "558c7cb": [
        "Substitui a classe `SliderInput` por função com parâmetros desestruturados. Retira `render` e declara `formatNumber` como função local. As chamadas deixam de usar `this.formatNumber`.",
    ],
    "5f9836b": [
        "Retira a classe `Pricing`, `render` e imports de `ourPartnersLogo`, `pricingTestimonialsImg` e `history`. Declara `PLANS_DATA` e a função `Pricing` com `useState`. `toggleAccordionItem` e `handlePlanClick` passam a funções locais. Altera os blocos JSX e as listas de itens.",
    ],
    "9f06266": [
        "Substitui a classe `SideNav` por função envolvida por `observer` com `useContext`. Remove `menuLinksOutput` e `secondMenuLinksOutput` e insere as chamadas `map` no JSX.",
        "Adiciona a `Routes` uma entrada `Route` com caminho `/token` e componente `AboutOld`.",
    ],
    "43567a7": [
        "Substitui a classe `Hero` e `render` por uma função com `heading`, `description` e `heroImage`. Acrescenta `useContext`, `imageUrl` e `imageAlt`.",
    ],
    "ff2c296": [
        "Altera `name` de `techfriendly` para `jobsforit-de` e remove `@ant-design/icons` e `antd`.",
        "Troca a classe `MobileTopNav` por função. Remove `constructor` e `render`, acrescenta `useState` e declara `toggleMenu` com `useCallback`.",
        "Remove o arquivo com `style`, a classe `Scroller`, `fetchMoreData`, `render` e a exportação padrão.",
        "Retira o import de `Col` e `Row`, insere `Grid` e altera o caminho de `Paper`, a expressão `styles` e o JSX de `ZeroJobs`.",
    ],
    "33c241f": [
        "Substitui a classe `Button` por função com `useState`, `useContext` e `useEffect`. `showRipple` e `renderRippleSpan` passam a funções locais. Saem `cleanUp`, `callCleanUp` e `render`.",
        "Substitui a classe `Container` e `render` por uma função com `className`, `children` e `combinedClass`.",
        "Muda `GallerySlider(props)` para `GallerySlider({ items })` e altera o bloco que contém `handleOpen`, `handleClose` e o JSX.",
        "Troca a classe `Hamburger` por função com `onClick` e `useContext`. Sai `render`.",
        "Desloca `mapIcon` para fora de `Map` e desestrutura `position`, `zoom` e `popup` no parâmetro.",
        "Troca a classe `SalaryRange` por função. `getSalaryValue` e `getSalarySuffix` passam a funções externas. Acrescenta `useContext`.",
        "Troca a classe `SearchStatistics` e `render` por função com `items` e `useContext`.",
        "Acrescenta a quebra de linha final após `export default TechnologySlider;`.",
        "Altera o aninhamento dos seletores de `.topNav`, acrescenta blocos `.topNav_light` e `.topNav_dark` e reposiciona `@media`.",
    ],
    "b1549c6": [
        "Retira imports diretos de ícones e `FacebookProvider` e a chamada `library.add`. Insere imports e elementos JSX de `SetupFontAwesome` e `SetupFacebookProvider`.",
        "Cria e exporta por padrão `SetupFacebookProvider`, função com parâmetro `children` e elemento `FacebookProvider`.",
        "Cria e exporta por padrão `SetupFontAwesome` com a chamada `library.add`.",
    ],
    "102ad8b": [
        "Importa `User`, cria `new User()` no construtor de `Game` e muda `startPlaying`, `backfillResults` e `initialize` para chamar métodos de `this.user`. Remove de `Game` os métodos `getUser`, `getPicks`, `updatePicks`, `switchUser` e `displayBackfilledResults`.",
        "Remove o teste de `game.switchUser` e acrescenta um teste de `game.provideFeedback`.",
        "Troca `import { Game }` por `import Game` no bloco `script`.",
    ],
    "8cfe6bd": [
        "Acrescenta `User.initialize` com chamada a `displayBackfilledResults`, atribuições a `textContent` e um ouvinte de `click` que chama `switchUser`.",
        "Adiciona um teste de `initialize` com clique em `#switchUserButton` e asserções sobre `localStorage` e `#user`.",
    ],
    "2cd7782": [
        "Declara e exporta a classe `User` com `constructor`, `getStoredUser`, `getPicks`, `updatePicks`, `backfillResults`, `switchUser` e `displayBackfilledResults`.",
        "Cria três testes com referências a `getPicks`, `switchUser` e `backfillResults`.",
    ],
}


def category(name):
    if name.endswith(".test.js"):
        return "testes"
    if name.endswith(".md"):
        return "documentação"
    if name.endswith(("package.json", "yarn.lock")):
        return "configuração"
    if name.endswith((".scss", ".html")):
        return "código web"
    check(name.endswith(".js"), f"Revisar tipo do arquivo {name}")
    return "código"


def inspect(raw, row, api):
    """Dois caminhos de contagem independentes, sem aplicar o diff."""
    sha = row["commit_sha"]
    check(raw.startswith(b"diff --git ") and raw.endswith(b"\n"), f"Diff inválido {sha}")
    numstat = subprocess.run(["git", "apply", "--numstat", "-z", "-"], cwd=ROOT, input=raw,
                             capture_output=True, check=True).stdout.decode("utf-8")
    sections = raw.decode("utf-8").replace("\r\n", "\n").removesuffix("\n")
    sections = re.split(r"(?m)^diff --git ", sections)[1:]
    files, for_p2 = [], []
    for part, stat, note in zip(sections, numstat.rstrip("\0").split("\0"), NOTES[sha[:7]], strict=True):
        plus, minus, path = stat.split("\t")
        check(part.startswith(f"a/{path} b/{path}\n"), f"Caminho divergente {path}")
        header, patch = part.split("\n@@ ", 1)
        patch = "@@ " + patch.removesuffix("\n")
        op = "criado" if "\nnew file mode " in header else "removido" if "\ndeleted file mode " in header else "alterado"
        n_hunks = 0
        adds = dels = 0
        for hunk in re.split(r"(?m)(?=^@@ )", patch)[1:]:
            lines = hunk.removesuffix("\n").split("\n")
            m = re.fullmatch(r"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@.*", lines[0])
            check(m and all(s and s[0] in "+- \\" for s in lines[1:]), f"Hunk inválido {path}")
            signs = Counter(s[0] for s in lines[1:])
            check((signs["-"] + signs[" "], signs["+"] + signs[" "]) ==
                  tuple(int(x or 1) for x in m.groups()), f"Hunk incompleto {path}")
            n_hunks += 1
            adds += signs["+"]
            dels += signs["-"]
        check(n_hunks and (adds, dels) == (int(plus), int(minus)), f"Numstat divergente {path}")
        item = dict(filename=path, additions=adds, deletions=dels)
        for_p2.append(dict(item, patch=patch))
        files.append(dict(item, grupo=category(path), estado=op, hunks=n_hunks, sintaxe=note))
    a, d = (sum(f[k] for f in files) for k in ("additions", "deletions"))
    if "stats" in api:
        check(api["parents"] == [row["parent_sha"]] and
              api["stats"] == {"total": a+d, "additions": a, "deletions": d}, sha)
        for f, g in zip(for_p2, api["files"], strict=True):
            check(all(f[k] == g[k] for k in ("filename", "additions", "deletions")), sha)
    record = dict(repo=row["repo_name"], parents=[row["parent_sha"]], total=a+d, files=for_p2)
    code = any(Path(f["filename"]).suffix[1:].lower() in SOURCE for f in files)
    eligible = code and 0 < a + d <= 500
    check(bool(parse_hunks(row, record)) == eligible, f"Resultado diferente de stepwise.py em {sha}")
    reason = "sem arquivo-fonte" if not code else (f"{a+d} > 500" if a+d > 500 else "pai único, código e 1–500 linhas")
    return dict(arquivos=len(files), adicoes=a, remocoes=d, total_linhas=a+d, elegivel_P2="sim" if eligible else "nao",
                motivo=reason, detalhes=files, hunks=sum(f["hunks"] for f in files))


def retrieve(row, log, transfer, offline):
    sha, repo = row["commit_sha"], row["repo_name"]
    if row["parent_status"] != "single_parent":
        # Essa consulta histórica foi ao endpoint de metadados, sem buscar o .diff.
        entry = log["textbox"]
        base = f"https://api.github.com/repos/{repo}"
        for k, url in [("repo", base), ("commit", f"{base}/commits/{sha}")]:
            resp = entry[k]
            check(resp["url"] == url and resp["status"] == "404" and resp["message"] == "Not Found", url)
        return dict(status_diff="http_erro", escopo_status="api_commit", codigo_http=404,
                    url_consulta=entry["commit"]["url"], erro="Not Found", elegivel_P2="nao",
                    motivo="pai não verificado", detalhes=[])
    url = row["artifact_url"] + ".diff"
    source = log["diffs"][sha]
    check(source["url"] == url, "A URL de coleta diverge do par original")
    path = DIFFS / f"{repo.split('/')[1]}_{sha[:7]}.diff"
    check(not path.is_symlink() and path.resolve().parent == DIFFS, "Destino inválido")
    info = dict(escopo_status="diff", url_consulta=url, detalhes=[], elegivel_P2="indeterminado")
    if path.is_file():
        raw = path.read_bytes()
    elif sha in transfer:
        raw = transfer[sha].encode("utf-8")
    elif offline:
        return dict(info, status_diff="ausente", motivo="diff ausente no modo offline")
    else:
        try:
            with urlopen(Request(url, headers={"User-Agent": "refactoring-intent-study"}), timeout=35) as resp:
                raw = resp.read()
        except HTTPError as exc:
            return dict(info, status_diff="http_erro", codigo_http=exc.code, erro=str(exc.reason),
                        motivo=f"HTTP {exc.code} {exc.reason}")
        except (URLError, OSError) as exc:
            return dict(info, status_diff="erro_rede", erro=str(exc), motivo=str(exc))
    check(digest(raw) == source["sha256"], f"Diff divergente da versão inspecionada em {sha}")
    info.update(inspect(raw, row, log["api"].get(sha, {})))
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(raw)
    return dict(info, status_diff="ok", arquivo_diff=path.relative_to(OUT).as_posix(), sha256_diff=digest(raw))


def build_table(pairs, log, transfer, offline):
    result = []
    for i, r in enumerate(pairs, 1):
        obs = retrieve(r, log, transfer, offline)
        api = log["api"].get(r["commit_sha"], {})
        aux = "conferido" if "stats" in api else api.get("message", "")
        result.append(dict(
            caso=i, repo=r["repo_name"], sha7=r["commit_sha"][:7], parent_sha7=r["parent_sha"][:7],
            utc_relacao="same_utc_day" if r["same_utc_day"] == "True" else "strict_precedence",
            arquivos=obs.get("arquivos", ""), adicoes=obs.get("adicoes", ""), remocoes=obs.get("remocoes", ""),
            total_linhas=obs.get("total_linhas", ""), elegivel_P2=obs["elegivel_P2"],
            na_amostra_P1="sim" if r["label"] else "nao", rotulo_adjudicado=r["label"],
            status_diff=obs["status_diff"], escopo_status=obs["escopo_status"],
            codigo_http=obs.get("codigo_http", ""), erro=obs.get("erro", ""), motivo=obs["motivo"],
            pair_id=r["pair_id"], conversation_id=r["conversation_id"], commit_sha=r["commit_sha"],
            parent_sha=r["parent_sha"], parent_status=r["parent_status"], patch_status_P2=r["patch_status"],
            conversation_day_utc=r["conversation_day_utc"], commit_day_utc=r["commit_day_utc"],
            url_conversa=r["original_conversation_url"], url_commit=r["artifact_url"],
            url_consulta=obs["url_consulta"], arquivo_diff=obs.get("arquivo_diff", ""),
            sha256_diff=obs.get("sha256_diff", ""), hunks=obs.get("hunks", ""), api_auxiliar=aux,
            commit_message=r["commit_message"], prompts=r["excerpts"], arquivos_detalhes=obs["detalhes"]))
    return result


def render(table, log):
    ok = [r for r in table if r["status_diff"] == "ok"]
    n = sum(r["elegivel_P2"] == "sim" for r in table)
    earlier = [r for r in table if r["utc_relacao"] == "strict_precedence"]
    totals = {k: sum(r[k] for r in ok) for k in ("arquivos", "adicoes", "remocoes", "hunks")}
    lines = [
        "# Estrato A fora de `tisztamo/Junior`",
        "",
        f"**{len(table)} pares** · {len({r['conversation_id'] for r in table})} conversas · "
        f"{len({r['commit_sha'] for r in table})} commits · {len(ok)} diffs disponíveis · "
        f"{n} casos elegíveis pelos critérios técnicos.",
        "",
        f"Os {len(ok)} diffs disponíveis somam **{totals['arquivos']} ocorrências de arquivos** em "
        f"{totals['hunks']} hunks, com {totals['adicoes']} adições e {totals['remocoes']} remoções. "
        "Um arquivo pode aparecer em mais de um commit.",
        "",
        "## Tabela-resumo",
        "",
        "| repo | sha7 | parent_sha7 | utc_relacao | arquivos | +linhas | -linhas | total_linhas | elegivel_P2 | na_amostra_P1 | status_diff |",
        "|:--|:--|:--|:--|--:|--:|--:|--:|:--|:--|:--|",
    ]
    for r in table:
        p1 = f"sim (`{r['rotulo_adjudicado']}`)" if r["rotulo_adjudicado"] else "não"
        status = r["status_diff"]
        if r["codigo_http"]:
            who = "API" if r["escopo_status"] == "api_commit" else "diff"
            status += f" ({r['codigo_http']} {who})"
        values = [r["repo"], f"[`{r['sha7']}`](#caso-{r['caso']})", r["parent_sha7"], r["utc_relacao"],
                  r["arquivos"], r["adicoes"], r["remocoes"], r["total_linhas"],
                  r["elegivel_P2"].replace("nao", "não"), p1, status]
        lines.append("| " + " | ".join("—" if v == "" else str(v) for v in values) + " |")
    lines += [
        "",
        "### Como ler a tabela",
        "",
        f"- A data da conversa antecede a do commit (`strict_precedence`) em "
        f"{', '.join('`'+r['sha7']+'`' for r in earlier)}. Nos {len(table)-len(earlier)} pares com "
        "`same_utc_day`, as datas coincidem e a ordem intradiária é desconhecida.",
        "- A elegibilidade exige um pai único verificado, pelo menos uma extensão em `SOURCE` de "
        "`stepwise.py` e entre 1 e 500 linhas alteradas. Somam-se adições e remoções de **todos** os arquivos. "
        "O inventário separa testes, documentação, configuração, JavaScript e código web (HTML/SCSS).",
        "- Os 17 pares têm `patch_status=not_collected` e `usable_code_diff=False` no registro congelado. "
        "A coluna `elegivel_P2` aplica os critérios aos diffs suplementares. A amostra original permanece inalterada.",
        "- O rótulo adjudicado da P1 pertence à conversa. Os excertos incluem somente turnos `Prompt` "
        "com `refactor*`, até 30 palavras por ficha no conjunto. As mensagens de commit são transcrições "
        "integrais, inclusive quando contêm código ou diálogos. O vínculo documental não estabelece causalidade.",
        "- O travessão indica dado indisponível. No caso 17, `http_erro` identifica a resposta da API "
        "de metadados do commit. A coleta do arquivo `.diff` ficou restrita aos 16 pais verificados.",
        "",
        "### Casos fora dos critérios",
        "",
    ]
    for r in table:
        if r["elegivel_P2"] == "nao":
            lines.append(f"- [`{r['sha7']}`](#caso-{r['caso']}) — {r['motivo']}.")
    lines += ["", "## Fichas factuais"]
    for r in table:
        i, sha = r["caso"], r["commit_sha"]
        parent = f"`{r['parent_sha']}`" if r["parent_sha"] else "indisponível"
        lines += [
            "", f'<a id="caso-{i}"></a>', "", f"### {i}. {r['repo']} · `{r['sha7']}`", "",
            f"- **commit_sha** [`{sha}`]({r['url_commit']})",
            f"- **parent_sha** {parent}",
            f"- **Conversa** <{r['url_conversa']}>",
            f"- **Datas UTC** · conversa {r['conversation_day_utc']} · commit {r['commit_day_utc']} "
            f"· `{r['utc_relacao']}`",
            f"- **Elegibilidade** · {r['elegivel_P2'].replace('nao', 'não')} · {r['motivo']}",
            "", "**Excertos literais de `Prompt`**", "",
        ]
        for x in r["prompts"]:
            lines.append(f"- Turno {x['turn_index']} · `{x['texto']}`")
        if r["status_diff"] == "ok":
            lines += [
                "", f"**Diff** · [{Path(r['arquivo_diff']).name}]({r['arquivo_diff']}) · "
                f"[GitHub]({r['url_consulta']}) · +{r['adicoes']} / −{r['remocoes']} · "
                f"{r['total_linhas']} linhas", "",
                "| Grupo | Arquivo | Estado | + | − | Alterações sintáticas |",
                "|:--|:--|:--|--:|--:|:--|",
            ]
            for f in sorted(r["arquivos_detalhes"], key=lambda f: f["grupo"]):
                text = f["sintaxe"].replace("|", r"\|")
                lines.append(f"| {f['grupo']} | `{f['filename']}` | {f['estado']} | "
                             f"{f['additions']} | {f['deletions']} | {text} |")
        elif r["escopo_status"] == "api_commit":
            lines += [
                "", "**Disponibilidade do pai e do diff**", "",
                "Na coleta congelada, `github.json` registra `visited[sha] = unavailable`. "
                "O SHA não consta em `parents`, `evidence` nem `log`. Em `eligibility.csv`, "
                "`parent_sha` está vazio, `parent_status=unverified` e `patch_status=not_collected`. "
                "Não há código HTTP histórico para atribuir a essa coleta.", "",
                f"Em {log['data']}, a API pública do GitHub retornou `404 Not Found` tanto para o "
                f"[repositório]({log['textbox']['repo']['url']}) quanto para o [commit]({r['url_consulta']}). "
                "Essas respostas não distinguem remoção, mudança de endereço ou restrição de acesso. "
                "Não há pai verificável, lista de arquivos, contagem de linhas ou descrição sintática disponível. "
                "O arquivo `.diff` não foi solicitado.",
            ]
        else:
            lines += ["", f"**Diff indisponível** · {r['motivo']}. Sem contagem nem descrição sintática."]
        msg = r["commit_message"]
        long_msg = len(msg) > 600
        if long_msg:
            lines += ["", "<details>", "<summary>commit_message literal e integral</summary>"]
        else:
            lines += ["", "**`commit_message` literal**"]
        fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", msg)), default=0))
        lines += ["", fence + "text", msg, fence]
        if long_msg:
            lines += ["", "</details>"]
    lines += [
        "", "## Fontes e reprodução", "",
        "- O cruzamento usa `conversation_id` em `data/derived/p2_commit_pairs.csv` e "
        "`data/derived/population_paper_scope.csv`. Os índices dos turnos vêm de `data/derived/conversations.jsonl`.",
        "- A P1 usa `data/manifests/pilotos/p1/sample_p1.csv` e `consensus_p1.csv`, ligados por `blind_id`. "
        "Pais, datas e cobertura original vêm de `data/manifests/pilotos/p2/internal/eligibility.csv` e `github.json`.",
        f"- O [registro de coleta]({LOG.name}) preserva os hashes SHA-256 dos arquivos, os endereços de origem e "
        "as respostas de indisponibilidade. A coleta dos diffs usou o navegador após falha local de DNS "
        "(`11001`). Os arquivos contêm o texto de `.diff` em UTF-8 com LF.",
        "- O script compara as contagens por hunk com `git apply --numstat` e verifica o critério de "
        "`parse_hunks` da P2. As descrições sintáticas foram conferidas por arquivo e vinculadas ao hash do diff.",
        "- A conferência auxiliar de metadados na API coincidiu para cinco commits. Para `608b384` e "
        "`f34f396`, a API exibiu `API rate limit exceeded` sem código numérico visível. "
        "Ambos os diffs já haviam sido obtidos pelo endereço público `.diff`.",
        "", "Para reproduzir a tabela e as fichas a partir da raiz, com Python 3.11+ e Git, execute", "",
        "```sh", "python -B paper/suplementar_estratoA/extrair_estratoA.py --offline", "```", "",
    ]
    return "\n".join(lines)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--offline", action="store_true", help="Não efetuar consultas de rede.")
    cli.add_argument("--run-dir", type=Path, help="Diretorio gerado por scripts/reproduzir_estudo.py.")
    cli.add_argument("--out-dir", type=Path, default=OUT)
    args = cli.parse_args()
    dest = args.out_dir.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    md_path, csv_path = dest / MD.name, dest / CSV.name
    for path in (md_path, csv_path, DIFFS):
        check(not path.is_symlink() and path.resolve() == path, f"Caminho inválido {path}")
    DIFFS.mkdir(exist_ok=True)
    data = args.run_dir / "historical/data/derived" if args.run_dir else DATA
    draw = args.run_dir / "draw_p2" if args.run_dir else P2
    conversations = (args.run_dir / "data/derived" if args.run_dir else DATA) / "conversations.jsonl"
    pairs = collect_pairs(data, draw, conversations)
    log = read_json(LOG)
    check(set(log["diffs"]) == {r["commit_sha"] for r in pairs if r["parent_sha"]}, "Manifesto incompleto")
    # O pacote transitório só está presente na importação inicial feita pelo navegador.
    pack = OUT / "transferencia_github.json"
    transfer = read_json(pack)["diffs"] if pack.is_file() else {}
    table = build_table(pairs, log, transfer, args.offline)
    report = render(table, log)
    with csv_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(table[0]))
        writer.writeheader()
        for r in table:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, list) else v
                             for k, v in r.items()})
    md_path.write_bytes(report.encode("utf-8"))
    check([r["commit_message"] for r in rows(csv_path)] == [r["commit_message"] for r in pairs],
          "O CSV não conservou as mensagens integrais")
    print(f"{len(table)} pares | {sum(r['status_diff']=='ok' for r in table)} diffs | "
          f"{sum(r['elegivel_P2']=='sim' for r in table)} elegíveis")
    if any(r["status_diff"] != "ok" and r["parent_sha"] for r in table):
        raise SystemExit("Há diffs indisponíveis para commits com pai único. Consulte o inventário.")


if __name__ == "__main__":
    main()
