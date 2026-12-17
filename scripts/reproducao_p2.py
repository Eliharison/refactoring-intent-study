"""Recompute the final P2 tables from the seeded draw and frozen reviews."""
import csv
import itertools
from collections import Counter
from pathlib import Path

from refactoring_intent_study.io_utils import read_csv, write_json
from refactoring_intent_study.p2 import timing


CLASSES = ("pure", "mixed", "behavioral", "unclear")
INTENTS = ("mixed", "explicit", "implicit", "no", "unclear")
ALIGNMENT = ("yes", "no", "unclear")
ORIGINS = ("pedido_dev", "somente_S_llm", "oportunista_extra_chat")
TIME = ("strict_precedence", "same_utc_day", "unknown", "invalid")
NO_STRATUM = "Sem estrato P1"
JUNIOR = "tisztamo/Junior"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def indexed(rows, field):
    result = {row[field]: row for row in rows}
    require(len(result) == len(rows), f"Identificadores duplicados em {field}")
    return result


def relation(pair):
    dates = timing(pair)
    if dates["temporal_order_unknown"]:
        return "unknown"
    if dates["temporal_order_invalid"]:
        return "invalid"
    return "same_utc_day" if dates["same_utc_day"] else "strict_precedence"


def census(pairs):
    for stratum in ("A", "B", "C", NO_STRATUM, "Total"):
        for group in (JUNIOR, "Demais Repositórios", "Total"):
            selected = [
                row for row in pairs
                if (stratum == "Total" or row["stratum"] == stratum)
                and (group == "Total" or (row["repo_name"].casefold() == JUNIOR.casefold())
                     == (group == JUNIOR))
            ]
            counts = Counter(row["relation"] for row in selected)
            yield dict(
                stratum=stratum, repository_group=group, pairs=len(selected),
                unique_commits=len({row["commit_sha"] for row in selected}),
                distinct_repositories=len({row["repo_name"].casefold() for row in selected}),
                **{label: counts[label] for label in TIME},
            )


def distribution(measure, labels, values):
    counts = Counter(values)
    require(not (counts.keys() - set(labels)), f"Rótulos inesperados em {measure}")
    return [dict(measure=measure, label=label, n=counts[label], denominator=counts.total())
            for label in labels]


def make_cases(frozen, draw, pairs):
    a = frozen / "passagem_A"
    b = frozen / "passagem_B"
    commits = indexed(read_csv(a / "stepwise_blind_p2.csv"), "case_id")
    hunks = read_csv(a / "hunks.csv")
    identities = ("case_id", "hunk_id")
    require(
        [tuple(row[f] for f in identities) for row in hunks] ==
        [tuple(row[f] for f in identities) for row in read_csv(draw / "passagem_A/hunks.csv")],
        "A ordem ou a identidade dos hunks diverge da Passagem A",
    )
    keys = indexed(read_csv(draw / "internal/pilot_key.csv"), "link_id")
    unblinded = indexed(read_csv(b / "unblinded_pairs_p2.csv"), "blind_commit_id")
    consensus = indexed(read_csv(b / "consensus_p2.csv"), "blind_commit_id")
    require(commits.keys() == consensus.keys() == unblinded.keys() ==
            {row["case_id"] for row in keys.values()}, "Casos P2 incompatíveis")
    by_case = Counter(row["case_id"] for row in hunks)
    result = []
    for case, review in consensus.items():
        blind = commits[case]
        observed = unblinded[case]
        key = keys[observed["link_id"]]
        pair = pairs[review["pair_id"]]
        for field in ("conversation_id", "commit_sha"):
            require(len({row[field] for row in (key, pair, observed, review)}) == 1,
                    f"{case}: {field} incompatível")
        require(
            (case, review["pair_id"], pair["repo_name"], key["parent_sha"],
             pair["stratum"], pair["relation"], blind["commit_class"]) ==
            (key["case_id"], observed["pair_id"], observed["repo_name"], observed["parent_sha"],
             observed["stratum"], observed["temporal_relation"], review["classe_passagem_A"]),
            f"{case}: descegamento incompatível com os insumos congelados",
        )
        class_a = blind["commit_class"]
        l1_from_a = {"pure": "yes", "mixed": "yes", "behavioral": "no", "unclear": "unclear"}[class_a]
        l1, l2, l3 = (review[field] for field in ("L1", "L2", "L3"))
        if l1 != "yes":
            origin = "sem_refatoracao_confirmada"
        elif l2 == "yes":
            origin = "pedido_dev"
        elif case == "C008":
            # The frozen B evidence explicitly places the proposal in assistant turn A2.
            origin = "somente_S_llm"
        else:
            origin = "oportunista_extra_chat"
        result.append(dict(
            case_id=case, stratum=pair["stratum"], repo=pair["repo_name"],
            language=observed["repo_language"], hunks=by_case[case],
            temporal_relation=pair["relation"], I_dev=review["intent"], class_A=class_a,
            L1_from_A=l1_from_a, L1=l1, L2=l2, L3=l3, L2_group=origin,
            pair_id=pair["pair_id"], conversation_id=pair["conversation_id"],
            commit_sha=pair["commit_sha"], parent_sha=key["parent_sha"],
            artifact_url=observed["artifact_url"], conversation_url=observed["conversation_url"],
            evidence_hunks_A=blind["evidence_hunks"], evidence_B=" ".join(review["evidence"].split()),
            review=review["revisao"],
        ))
    return result, hunks


def reproduce_p2(derived: Path, frozen: Path, draw: Path, out: Path):
    strata = {row["conversation_id"]: row["stratum"]
              for row in read_csv(derived / "population_paper_scope.csv")}
    pairs = indexed(read_csv(derived / "p2_commit_pairs.csv"), "pair_id")
    for row in pairs.values():
        row.update(stratum=strata.get(row["conversation_id"], NO_STRATUM), relation=relation(row))
    cases, hunks = make_cases(frozen, draw, pairs)
    population = list(census(pairs.values()))
    groups = [
        ("Classe cega A", CLASSES, (row["class_A"] for row in cases)),
        ("Equivalência local A", ("equivalent", "different", "unclear"),
         (row["local_equivalence"] for row in hunks)),
        ("I_dev confirmado", INTENTS, (row["I_dev"] for row in cases)),
        ("L1 derivado de A", ALIGNMENT, (row["L1_from_A"] for row in cases)),
        *[(f"{field} confirmado", ALIGNMENT, [row[field] for row in cases])
          for field in ("L1", "L2", "L3")],
        ("Origem da operação", (*ORIGINS, "sem_refatoracao_confirmada"),
         (row["L2_group"] for row in cases)),
        ("Origem entre L1=yes", ORIGINS,
         (row["L2_group"] for row in cases if row["L1"] == "yes")),
        ("Relação temporal", TIME[:2], (row["temporal_relation"] for row in cases)),
    ]
    distributions = [row for args in groups for row in distribution(*args)]
    counts = Counter((row["stratum"], row["I_dev"], row["class_A"], row["L1"]) for row in cases)
    cross_tab = [
        dict(stratum=h, I_dev=i, class_A=a, L1=l1, n=counts[h, i, a, l1])
        for h, i, a, l1 in itertools.product(sorted({row["stratum"] for row in cases}),
                                             INTENTS, CLASSES, ALIGNMENT)
    ]
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (
        ("table1_population", population), ("table2_cases", cases),
        ("table2_distributions", distributions), ("table2_alignment", cross_tab),
    ):
        with (out / f"p2_{name}.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    unclassified = [{key: row[key] for key in (
        "pair_id", "conversation_id", "repo_name", "commit_sha", "relation"
    )} for row in pairs.values() if row["stratum"] == NO_STRATUM]
    write_json(out / "p2_final_results.json", dict(
        rq="RQ4", population=population, unclassified_pairs=unclassified,
        cross_tab=cross_tab, distributions=distributions, cases=cases,
    ))
