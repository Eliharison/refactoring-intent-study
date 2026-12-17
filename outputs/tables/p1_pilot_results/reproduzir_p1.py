"""Regenerate the frozen P1 analyses into a separate output directory."""
import argparse
import csv
import json
import math
from refactoring_intent_study.io_utils import frozen_blob
from collections import Counter
from pathlib import Path
from random import Random

import yaml

from refactoring_intent_study import p1
from refactoring_intent_study.estimation import hypergeom_upper

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--derived", type=Path, required=True)
parser.add_argument("--out-dir", type=Path, required=True)
args = parser.parse_args()
ROOT = Path(__file__).resolve().parents[3]
OUT = args.out_dir.resolve()
OUT.mkdir(parents=True, exist_ok=False)
KEY = ROOT / "data/manifests/pilotos/p1"
LABELS = ["mixed", "explicit", "implicit", "no", "unclear"]
POSITIVE = {"ampla": {"mixed", "explicit", "implicit"}, "estrita": {"explicit", "implicit"}}
FILES = {"consenso": "consensus_p1.csv", "humano A": "annotator_A_p1.csv",
         "LLM B": "annotator_B_p1.csv"}
# Exploratory review of all 34 B negatives. One main context per conversation.
CONTEXTS = {
    "Documentação, ensino e Data Science": (
        "fb3014e403ab d3a8b099aa3d 56f29cbbd939 f3c369f78512 fa306e46acdc "
        "93552ae4ce73 68d48da19fec bc1716eac599 1f14578fcd06 b443606f4ab7"),
    "Implementação, depuração, migração ou UI": (
        "ad95c60fd234 ee49166b9dfe 8be545d3d0ee 931a8c0c7a05 b52e2e35ff65 "
        "18a028d712d0 ef0b8c30d584 33fab314ce2f"),
    "Criação ou uso de prompts e personas": (
        "07ece2e842a9 785f2072367e 13277ca7c8f5 a0c6087cdfd6 4d7cb9feb5e6 "
        "e7f196c41715 626e6d5cdaec"),
    "Template Junior": "9d4ece33b11f d89ffe23a5c0 0611f62a2132 5fee338c9351 7ef3777ec021",
    "Instruções de tarefa, parsing ou enigmas": "bc8ef8ec0ec1 57dbd8820d43 74eb62067cb0 a0e675b48c1e",
}
PM = "P-13277ca7c8f5"


def sha(path):
    return p1.sha256_file(path)


def exact(N, n, t):
    return [0, hypergeom_upper(N, n)] if t == 0 else [
        N - hypergeom_upper(N, n, n - t, .025), hypergeom_upper(N, n, t, .025)]


def ratio(a, b):
    return a / b if b else None


def fmt(x):
    return "ND" if x is None else f"{x:.2f}" if isinstance(x, float) else str(x)


def percent(x):
    return "ND" if x is None else f"{100*x:.2f}%"


def ci(lo, hi, render=fmt):
    return f"{render(lo)} a {render(hi)}"


def table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |",
                      "| " + " | ".join("---" for _ in headers) + " |",
                      *["| " + " | ".join(map(str, row)) + " |" for row in rows]])


design_path = KEY / "sampling_design.json"
key_path = KEY / "sample_p1.csv"
design = json.loads(design_path.read_text("utf-8"))
population_path = args.derived.resolve() / design["population_file"]
lexicon = ROOT / "config/lexicon.yaml"
reference = json.loads(Path(__file__).with_name("p1_results.json").read_text("utf-8"))
provenance = {"reference_head": reference["provenance"]["head"], "inputs": {}, "annotation_blobs": {}}
for path, expected in [(key_path, "key_sha256"), (population_path, "population_sha256"),
                       (lexicon, "lexicon_sha256"),
                       (design_path, None), (ROOT / "src/refactoring_intent_study/p1.py", None),
                       (ROOT / "src/refactoring_intent_study/estimation.py", None)]:
    fingerprint = sha(path)
    if expected and design[expected] != fingerprint:
        raise ValueError(f"Hash divergente: {path}")
    provenance["inputs"][(f"data/derived/{path.name}" if path == population_path else path.relative_to(ROOT).as_posix())] = fingerprint

pop = p1._unique(p1.read_csv(population_path), "conversation_id")
keys = p1.read_csv(key_path)
sizes = {h: design["strata"][h]["N_h"] for h in p1.STRATA}
ns = {h: design["strata"][h]["n_h"] for h in p1.STRATA}
assert sum(sizes.values()) == 3174
assert Counter(r["stratum"] for r in pop.values()) == sizes
rng = Random(design["seed"])
draw = []
for h in p1.STRATA:
    draw.extend(rng.sample([cid for cid, r in pop.items() if r["stratum"] == h], ns[h]))
rng.shuffle(draw)
assert draw == [r["conversation_id"] for r in keys]
for r in keys:
    cid, h = r["conversation_id"], r["stratum"]
    assert r["blind_id"] == "P-" + p1.hashlib.sha256(cid.encode()).hexdigest()[:12]
    assert (r["stratum"], json.loads(r["candidate_family_matches"])) == (
        pop[cid]["stratum"], json.loads(pop[cid]["candidate_family_matches"]))
    assert int(r["population_N_h"]) == sizes[h] and int(r["sample_n_h"]) == ns[h]
    assert math.isclose(float(r["design_weight"]), sizes[h]/ns[h])
    assert math.isclose(float(r["inclusion_probability"]), ns[h]/sizes[h])
for r in pop.values():
    h = "A" if r["baseline_match"] == "True" else "B" if r["candidate_union_match"] == "True" else "C"
    assert r["stratum"] == h

annotations, distributions, estimates, totals, baseline, gains = {}, [], {}, [], [], []
for source, fn in FILES.items():
    path = KEY / fn
    rel = path.relative_to(ROOT).as_posix()
    frozen = reference["provenance"]["head"]
    blob = reference["provenance"]["annotation_blobs"][source]
    if frozen_blob(path) != blob:
        raise ValueError(f"Ficha diverge de {frozen}: {rel}")
    provenance["annotation_blobs"][source] = blob
    provenance["inputs"][rel] = sha(path)
    rows, verified_sizes = p1._validated(KEY, path)
    assert verified_sizes == sizes
    original = p1._unique(p1.read_csv(path), "blind_id")
    for r in rows:
        form = original[r["blind_id"]]
        for f in ("behavior_constraint", "quality_goal"):
            r[f] = form[f].strip()
    annotations[source] = rows
    by_h = {h: [r["label"] for r in rows if r["stratum"] == h] for h in p1.STRATA}
    for h, labels in by_h.items():
        distributions.append(dict(source=source, stratum=h, N=sizes[h], n=ns[h],
                                  **{y: labels.count(y) for y in LABELS}))
    estimates[source] = {}
    for scope, positive in POSITIVE.items():
        # Map positives onto the official estimator's internal explicit-only selector.
        binary = {h: ["explicit" if y in positive else y if y == "unclear" else "no"
                      for y in labels] for h, labels in by_h.items()}
        stats = p1.estimate(binary, sizes, "strict")
        sensitivity = p1.estimate(binary, sizes, "strict", unclear_positive=True)
        stats["scope"] = sensitivity["scope"] = scope
        stats["positive_labels"] = sensitivity["positive_labels"] = sorted(positive)
        estimates[source][scope] = {"primary": stats, "unclear_positive": sensitivity,
                                    "unclear_bounds": p1.sensitivity(stats, sensitivity)}
        for h, s in stats["strata"].items():
            lo, hi = exact(s["N_h"], s["n_h"], s["t_h"])
            totals.append(dict(source=source, scope=scope, stratum=h, N=s["N_h"], n=s["n_h"],
                               t=s["t_h"], weight=s["N_h"]/s["n_h"], ht=s["ht"],
                               fpc=s["fpc"], se=math.sqrt(s["variance_ht"]),
                               ci_low=lo, ci_high=hi,
                               ci_type="unilateral exato" if not s["t_h"] else "bilateral exato"))
        lo, hi = stats["total_ht_95ci"]
        totals.append(dict(source=source, scope=scope, stratum="Total", N=sum(sizes.values()),
                           n=sum(ns.values()), t=sum(s["t_h"] for s in stats["strata"].values()),
                           weight=None, ht=stats["total_ht"], fpc=None, se=stats["total_ht_se"],
                           ci_low=lo, ci_high=hi, ci_type="simultâneo exato Bonferroni"))
        A, B, C = (stats["strata"][h] for h in p1.STRATA)
        a, b, c = A["ht"], B["ht"], C["ht"]
        p, r = stats["baseline_precision"], stats["baseline_recall"]
        a0, a1 = A["simultaneous_95ci"]
        b0, b1 = B["simultaneous_95ci"]
        c0, c1 = C["simultaneous_95ci"]
        baseline.append(dict(source=source, scope=scope, precision=p,
                             precision_low=A["simultaneous_95ci"][0]/sizes["A"],
                             precision_high=A["simultaneous_95ci"][1]/sizes["A"],
                             recall=r, recall_low=stats["baseline_recall_95ci"][0],
                             recall_high=stats["baseline_recall_95ci"][1],
                             f1=2*a/(sizes["A"]+a+b+c),
                             f1_low=2*a0/(sizes["A"]+a0+b1+c1),
                             f1_high=2*a1/(sizes["A"]+a1+b0+c0),
                             mixed_n_A=by_h["A"].count("mixed"),
                             mixed_share_A=by_h["A"].count("mixed")/ns["A"],
                             mixed_share_among_broad_TP_A=ratio(by_h["A"].count("mixed"),
                                                               sum(y in POSITIVE["ampla"] for y in by_h["A"]))))
        if source == "consenso":
            low, high = exact(sizes["B"], ns["B"], B["t_h"])
            gains.append(dict(scope=scope, B_TP_n=B["t_h"], B_FP_n=ns["B"]-B["t_h"],
                              B_precision=B["prevalence"], B_precision_low=low/sizes["B"],
                              B_precision_high=high/sizes["B"],
                              recall_A=r, recall_AB=stats["expanded_recall_A_plus_B"],
                              precision_AB=stats["expanded_precision_A_plus_B"],
                              recall_absolute_gain=b/(a+b+c), recall_relative_gain=ratio(b, a),
                              extra_TP_ht=b, extra_FP_ht=sizes["B"]-b,
                              extra_FP_ci_low=sizes["B"]-high, extra_FP_ci_high=sizes["B"]-low,
                              extra_FP_per_TP=ratio(sizes["B"]-b, b),
                              FP_A_ht=sizes["A"]-a, FP_AB_ht=sizes["A"]+sizes["B"]-a-b))

consensus = annotations["consenso"]
pop_B = [r for r in pop.values() if r["stratum"] == "B"]
sample_B = [r for r in consensus if r["stratum"] == "B"]
families = yaml.safe_load(lexicon.read_text("utf-8"))["candidate_families"]
domains = {"construto": {}, "família": {}, "termo": {}}
for family, config in families.items():
    if not config.get("include_in_union", True):
        continue
    construct = config["construct"]
    domains["construto"].setdefault(construct, set()).update((family, k) for k in config["patterns"])
    domains["família"][family] = {(family, k) for k in config["patterns"]}
    for term in config["patterns"]:
        domains["termo"][term] = {(family, term)}

def matches(row):
    return {(f, k) for f, terms in json.loads(row["candidate_family_matches"]).items()
            for k in terms}

population_matches = [matches(r) for r in pop_B]
sample_matches = [(matches(r), r["label"]) for r in sample_B]
lexical = []
for level, groups in domains.items():
    for name, tokens in groups.items():
        N = sum(bool(m & tokens) for m in population_matches)
        labels = [label for m, label in sample_matches if m & tokens]
        n = len(labels)
        construct = families[next(iter(tokens))[0]]["construct"]
        for scope, positive in POSITIVE.items():
            t = sum(label in positive for label in labels)
            ppv = ratio(t, n)
            lo, hi = exact(N, n, t) if n else (None, None)
            lexical.append(dict(level=level, domain=name, construct=construct, scope=scope, N=N,
                                n=n, tp_n=t, fp_n=n-t, precision=ppv,
                                precision_low=ratio(lo, N) if n else None,
                                precision_high=ratio(hi, N) if n else None,
                                tp_ht=t*sizes["B"]/ns["B"], fp_ht=(n-t)*sizes["B"]/ns["B"],
                                tp_calibrated=N*ppv if n else None,
                                fp_calibrated=N*(1-ppv) if n else None))

mapping = {f"P-{ident}": context for context, ids in CONTEXTS.items() for ident in ids.split()}
assert sum(len(ids.split()) for ids in CONTEXTS.values()) == len(mapping)
assert set(mapping) == {r["blind_id"] for r in sample_B if r["label"] == "no"}
noise = [dict(context=context, fp_n=list(mapping.values()).count(context),
              fp_ht=list(mapping.values()).count(context)*sizes["B"]/ns["B"])
         for context in CONTEXTS]
term_ranked = sorted((r for r in lexical if r["level"] == "termo" and r["scope"] == "ampla"),
                  key=lambda r: (-r["fp_n"], r["domain"]))
term_top = [r for r in term_ranked if r["fp_n"] >= term_ranked[2]["fp_n"]]

composition = []
for scope, positive in POSITIVE.items():
    for group in ("A", "B", "C", "BC"):
        subset = [r for r in consensus if r["stratum"] in group and r["label"] in positive]
        for field, values in [("label", LABELS[:3]),
                              ("behavior_constraint", ["preserve", "alter", "unspecified"]),
                              ("quality_goal", ["presente", "ausente"])]:
            for value in values:
                assert field != "behavior_constraint" or all(
                    r[field] in values for r in subset)
                selected = [r for r in subset if (r[field] if field != "quality_goal" else
                            "presente" if r[field] else "ausente") == value]
                denominator = sum(float(r["design_weight"]) for r in subset)
                numerator = sum(float(r["design_weight"]) for r in selected)
                composition.append(dict(scope=scope, group=group, field=field, category=value,
                                        n=len(selected), n_positive=len(subset), weighted=numerator,
                                        weighted_positive=denominator, fraction=ratio(numerator, denominator)))

audit = [dict(blind_id=r["blind_id"], conversation_id=r["conversation_id"], stratum=r["stratum"],
              design_weight=r["design_weight"], inclusion_probability=r["inclusion_probability"],
              consensus=r["label"], human=A["label"], llm=B["label"],
              behavior_constraint=r["behavior_constraint"], quality_goal=r["quality_goal"],
              candidate_family_matches=r["candidate_family_matches"],
              noise_context=mapping.get(r["blind_id"], ""), pm_assistant=r["blind_id"] == PM)
         for r, A, B in zip(consensus, annotations["humano A"], annotations["LLM B"])]
tables = {"distribuicao": distributions, "rq1_totais": totals, "rq1_baseline": baseline,
          "rq2_ganho": gains, "rq2_lexico": lexical, "rq2_ruido": noise,
          "rq2_termos_top3": term_top, "rq3_composicao": composition, "cruzamento_auditoria": audit}
for name, rows in tables.items():
    with (OUT / f"{name}.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
p1.write_json(OUT / "p1_results.json", {
    "provenance": provenance, "design": design, "exact_projected_estimates": estimates,
    "notes": {
        "analysis": "Amostragem aleatória simples sem reposição em cada estrato. Unclear tratado como negativo.",
        "intervals": "ICs marginais exatos por estrato e domínio. Limite unilateral de 95% quando t=0. "
                     "ICs de total, precisão A, recall A e F1 projetam o conjunto simultâneo Bonferroni do estimador oficial.",
        "lexical": "Domínios sobrepostos. Precisão condicional t/n. Estimativa calibrada usa N do cadastro e t/n; "
                   "HT direto usa peso do estrato B. O HT de zero casos de domínio observados vale zero, "
                   "mas precisão e estimativa calibrada são indefinidas se n=0.",
        "noise": "Classificação exploratória de contexto com uma categoria por falso positivo amplo. "
                 "Termos contam conversas distintas por termo; os termos podem se sobrepor.",
        "quality_goal": "Presença operacionalizada como campo não vazio no consenso, conforme codebook.",
    }, "tables": tables})


sections = [
    "# P1 — Unblinding e avaliação do piloto",
    "Amostragem aleatória simples sem reposição por estrato. "
    "Estratos A, B e C têm, respectivamente, 116, 591 e 2.467 conversas no cadastro. "
    "Definição ampla inclui `mixed`, `explicit` e `implicit`. "
    "Definição estrita inclui `explicit` e `implicit`. `unclear` é negativo na análise principal. "
    "Os cenários alternativos estão em `p1_results.json`.",
    "## RQ1 — Distribuição por estrato",
    table(["Fonte", "Estrato", "$N_h$", "$n_h$", *LABELS],
          ([r[k] for k in ("source", "stratum", "N", "n", *LABELS)] for r in distributions)),
    "## RQ1 — Totais de positivos do consenso",
    r"$\widehat{T}_h=N_ht_h/n_h$. A correção de população finita na variância é $1-n_h/N_h$. "
    "Os ICs por estrato são marginais e obtidos por inversão da hipergeométrica. "
    "A linha total usa projeção simultânea de Bonferroni. Com zero positivos observados, "
    "o limite marginal superior é unilateral a 95%.",
    table(["Definição", "Estrato", "$t_h$", "Total HT", "FPC", "EP", "IC 95%"],
          ([r["scope"], r["stratum"], r["t"], fmt(r["ht"]),
            "ND" if r["fpc"] is None else f'{r["fpc"]:.4f}', fmt(r["se"]),
            ci(r["ci_low"], r["ci_high"])] for r in totals if r["source"] == "consenso")),
    "## RQ1 — Desempenho de A e robustez",
    table(["Fonte", "Definição", "Precisão [IC 95%]", "Recall [IC 95%]", "F1 [IC 95%]"],
          ([r["source"], r["scope"], *
            [f'{percent(r[m])} [{ci(r[m+"_low"], r[m+"_high"], percent)}]'
             for m in ("precision", "recall", "f1")]] for r in baseline)),
    "No consenso, `mixed` corresponde a 11/30 casos de A (36,67%) e a 11/22 dos "
    "positivos amplos em A (50,00%). Os ICs de desempenho usam projeção simultânea.",
    "## RQ2 — Expansão de A para A mais B",
    table(["Definição", "Precisão B [IC 95%]", "Precisão A mais B", "Recall A", "Recall A mais B",
           "Ganho (pp)", "Ganho relativo", "VP a mais (HT)", "FP a mais (HT) [IC 95%]", "FP/VP adicional"],
          ([r["scope"], f'{percent(r["B_precision"])} [{ci(r["B_precision_low"], r["B_precision_high"], percent)}]',
            percent(r["precision_AB"]), percent(r["recall_A"]), percent(r["recall_AB"]),
            fmt(100*r["recall_absolute_gain"]), percent(r["recall_relative_gain"]), fmt(r["extra_TP_ht"]),
            f'{fmt(r["extra_FP_ht"])} [{ci(r["extra_FP_ci_low"], r["extra_FP_ci_high"])}]',
            fmt(r["extra_FP_per_TP"])] for r in gains)),
    "## RQ2 — Construtos, famílias e termos em B",
    "Os domínios se sobrepõem. $N$ conta conversas no cadastro de B. O HT direto usa o peso "
    "de B e a estimativa calibrada de FP usa $N(1-t/n)$ dentro do domínio. "
    "Com $n=0$, a precisão e o FP calibrado ficam indefinidos.",
]
for level in domains:
    sections.extend([f"### {level.capitalize()}",
                     table(["Domínio", "Definição", "$N$", "$n$", "VP", "FP", "Precisão [IC 95%]", "FP HT", "FP calibrado"],
                           ([r["domain"], r["scope"], r["N"], r["n"], r["tp_n"], r["fp_n"],
                             "ND" if r["precision"] is None else f'{percent(r["precision"])} '
                             f'[{ci(r["precision_low"], r["precision_high"], percent)}]',
                             fmt(r["fp_ht"]), fmt(r["fp_calibrated"])] for r in lexical if r["level"] == level))])
sections.extend([
    "### Termos com mais falsos positivos amplos, incluindo empates",
    table(["Termo", "FP amostrais", "FP HT", "FP calibrado"],
          ([r["domain"], r["fp_n"], fmt(r["fp_ht"]), fmt(r["fp_calibrated"])] for r in term_top)),
    "### Contextos dos falsos positivos amplos",
    "Inspeção exploratória pós-unblinding, com um contexto principal por caso. "
    "PM Assistant aparece em 1 caso, dentro de criação ou uso de prompts e personas. "
    "O grupo Junior registra casos que usam o template, inclusive hits no código ou no pedido.",
    table(["Contexto", "FP amostrais", "FP HT"],
          ([r["context"], r["fp_n"], fmt(r["fp_ht"])] for r in noise)),
    "## RQ3 — Composição ponderada entre positivos",
    "Os percentuais usam os pesos $N_h/n_h$ e condicionam aos positivos do grupo. "
    "Um objetivo de qualidade explícito corresponde a `quality_goal` preenchido.",
])
for scope in POSITIVE:
    rows = [r for r in composition if r["scope"] == scope]
    lookup = {(r["field"], r["category"], r["group"]): r for r in rows}
    pairs = [(r["field"], r["category"]) for r in rows if r["group"] == "A"]
    groups = ["A", "B", "C", "BC"]
    sections.extend([f"### Definição {scope}",
                     table(["Categoria", *[f'{g} ($n={lookup[(*pairs[0], g)]["n_positive"]}$)' for g in groups]],
                           ([category, *[percent(lookup[(field, category, g)]["fraction"]) for g in groups]]
                            for field, category in pairs))])
(OUT / "p1_results.md").write_text("\n\n".join(sections) + "\n", encoding="utf-8")
