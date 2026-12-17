from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterator

import yaml

from .io_utils import first_nonempty, iter_json_records, normalise_share_url, text_value, write_csv, write_json, write_jsonl

SHARE_ID_RE = re.compile(r"/share/([A-Za-z0-9-]{12,})")


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _source_type(record: dict[str, Any], path: Path) -> str:
    explicit = first_nonempty(record, "Type", "SourceType", "type")
    if explicit:
        return explicit
    name = path.name.lower()
    for token, value in [
        ("commit", "GitHub Commit"), ("issue", "GitHub Issue"), ("pr_", "GitHub Pull Request"),
        ("discussion", "GitHub Discussion"), ("file", "GitHub Code File"), ("hn_", "Hacker News")
    ]:
        if token in name:
            return value
    return "Unknown"


def _conversation_turns(sharing: dict[str, Any]) -> list[dict[str, Any]]:
    raw = sharing.get("Conversations") or sharing.get("conversations") or []
    turns = []
    for idx, turn in enumerate(_as_list(raw), 1):
        if not isinstance(turn, dict):
            continue
        prompt = text_value(turn.get("Prompt", turn.get("prompt", "")))
        answer = text_value(turn.get("Answer", turn.get("answer", "")))
        code = turn.get("ListOfCode", turn.get("list_of_code", [])) or []
        turns.append({"turn_index": idx, "prompt": prompt, "answer": answer, "list_of_code": code})
    return turns


def _artifact_fields(record: dict[str, Any], source_type: str) -> dict[str, str]:
    return {
        "source_type": source_type,
        "artifact_url": first_nonempty(record, "URL", "Url", "url"),
        "repo_name": first_nonempty(record, "RepoName", "Repository", "repo_name"),
        "repo_language": first_nonempty(record, "RepoLanguage", "Language", "repo_language"),
        "commit_sha": first_nonempty(record, "Sha", "CommitSha", "ObjectSha", "sha"),
        "commit_message": first_nonempty(record, "Message", "CommitMessage", "message"),
        "commit_at": first_nonempty(record, "CommitAt", "commit_at"),
        "author_at": first_nonempty(record, "AuthorAt", "author_at"),
        "parent_sha": first_nonempty(record, "ParentSha", "ParentSHA", "parent_sha"),
        "author": first_nonempty(record, "Author", "author"),
    }


def build_population(extracted_dir: Path, project_root: Path, lexicon_path: Path) -> dict[str, Any]:
    """Unidade P1 no v9 (9 snapshots × 6 JSON), antes de qualquer sorteio.

    Percorrer caminhos ordenados e registros na ordem original. Ignorar URL
    vazia. Colapsar globalmente por token /share/ (caixa preservada, >=12
    caracteres alfanuméricos ou hífen), senão pelo prefixo de 24 hex do
    SHA-256 da URL sem espaços externos nem barras finais. Não deduplicar
    por texto. Unir proveniências e escolher UMA versão, mesmo se oriunda
    de outra fonte, pelo máximo lexicográfico de (nº de turnos, caracteres
    de Prompt + Answer, comprimento do JSON do compartilhamento). Empate
    mantém a primeira. Answer pode afetar a escolha, nunca o filtro.

    Só então reter no recorte do artigo IDs com alguma fonte commit, issue
    ou arquivo e Prompt observável. Juntar prompts não vazios em ordem do
    array, separados por duas quebras de linha. A precede B, C é residual.
    A ordem de primeira ocorrência alimenta o sorteio. Não se reproduzem
    aqui as contagens de artefatos 470/69/176 nem exclusões não identificadas.
    P2 preserva cada tripla (ID, repositório, SHA) explícita, sem filtro P1.
    """
    with lexicon_path.open("r", encoding="utf-8") as f:
        lexicon = yaml.safe_load(f)
    baseline_re = re.compile(lexicon["baseline"]["pattern"], re.IGNORECASE)
    candidate_patterns: dict[str, tuple[str, re.Pattern[str]]] = {}
    include_families = set()
    for family, family_cfg in lexicon.get("candidate_families", {}).items():
        if family_cfg.get("include_in_union", True):
            include_families.add(family)
        for name, pattern in family_cfg.get("patterns", {}).items():
            candidate_patterns[name] = (family, re.compile(pattern, re.IGNORECASE))

    conversations: dict[str, dict[str, Any]] = {}
    artifact_relations: dict[tuple[str, str, str], dict[str, Any]] = {}
    source_files_seen = 0
    source_records_seen = 0
    sharing_records_seen = 0

    json_paths = sorted(extracted_dir.rglob("*.json"))
    for json_path in json_paths:
        source_files_seen += 1
        for record_idx, record in enumerate(iter_json_records(json_path), 1):
            source_records_seen += 1
            stype = _source_type(record, json_path)
            artifact = _artifact_fields(record, stype)
            shares = record.get("ChatgptSharing", record.get("chatgpt_sharing", []))
            for sharing in _as_list(shares):
                if not isinstance(sharing, dict):
                    continue
                sharing_records_seen += 1
                original_url = first_nonempty(sharing, "URL", "Url", "url")
                canonical = normalise_share_url(original_url)
                if not canonical:
                    continue
                match = SHARE_ID_RE.search(original_url or "")
                stable_id = match.group(1) if match else hashlib.sha256(canonical.encode()).hexdigest()[:24]
                conversation_id = f"devgpt_{stable_id}"
                turns = _conversation_turns(sharing)
                source_rel = str(json_path.relative_to(extracted_dir))
                record_obj = conversations.get(conversation_id)
                # Prefer the representation with the most turn content; preserve all provenance.
                richness = (len(turns), sum(len(t["prompt"]) + len(t["answer"]) for t in turns), len(json.dumps(sharing, ensure_ascii=False)))
                if record_obj is None:
                    record_obj = {
                        "conversation_id": conversation_id,
                        "canonical_url": canonical,
                        "original_url": original_url,
                        "date_of_conversation": first_nonempty(sharing, "DateOfConversation"),
                        "date_of_access": first_nonempty(sharing, "DateOfAccess"),
                        "http_status": first_nonempty(sharing, "Status"),
                        "model": first_nonempty(sharing, "Model"),
                        "number_of_prompts_metadata": first_nonempty(sharing, "NumberOfPrompts"),
                        "turns": turns,
                        "sources": [],
                        "richness": richness,
                    }
                    conversations[conversation_id] = record_obj
                else:
                    if richness > tuple(record_obj.get("richness", (0, 0, 0))):
                        record_obj["turns"] = turns
                        record_obj["richness"] = richness
                        record_obj["date_of_conversation"] = first_nonempty(sharing, "DateOfConversation") or record_obj.get("date_of_conversation", "")
                        record_obj["date_of_access"] = first_nonempty(sharing, "DateOfAccess") or record_obj.get("date_of_access", "")
                        record_obj["http_status"] = first_nonempty(sharing, "Status") or record_obj.get("http_status", "")
                        record_obj["model"] = first_nonempty(sharing, "Model") or record_obj.get("model", "")
                source_item = {"source_file": source_rel, **artifact}
                if source_item not in record_obj["sources"]:
                    record_obj["sources"].append(source_item)
                # P2 uses commit artifacts only; keep every conversation-to-artifact edge.
                if "commit" in stype.lower() and artifact["commit_sha"] and artifact["repo_name"]:
                    key = (conversation_id, artifact["repo_name"], artifact["commit_sha"])
                    rel = artifact_relations.get(key)
                    if rel is None:
                        rel = {
                            "pair_id": hashlib.sha256("|".join(key).encode()).hexdigest()[:20],
                            "conversation_id": conversation_id,
                            "original_conversation_url": original_url,
                            **artifact,
                            "date_of_conversation": first_nonempty(sharing, "DateOfConversation"),
                            "linkage_evidence": "DevGPT ChatgptSharing nested in GitHub Commit source record",
                            "linkage_type": "explicit_artifact_reference_in_dataset",
                            "p1_baseline_match": False,
                        }
                        artifact_relations[key] = rel
                    else:
                        for field in ("commit_at", "author_at", "parent_sha", "repo_language"):
                            rel[field] = rel[field] or artifact[field]
                        rel["date_of_conversation"] = rel["date_of_conversation"] or first_nonempty(sharing, "DateOfConversation")

    # Lexical classification at the conversation level, using developer prompts only.
    population_rows = []
    jsonl_rows = []
    for conv in conversations.values():
        prompts = [t["prompt"] for t in conv["turns"] if t["prompt"].strip()]
        answers = [t["answer"] for t in conv["turns"] if t["answer"].strip()]
        developer_text = "\n\n".join(prompts)
        baseline_matches = [m.group(0) for m in baseline_re.finditer(developer_text)]
        candidate_matches = []
        family_matches: dict[str, list[str]] = defaultdict(list)
        generic_matches: list[str] = []
        for name, (family, pattern) in candidate_patterns.items():
            hits = [m.group(0) for m in pattern.finditer(developer_text)]
            if hits:
                candidate_matches.append(name)
                family_matches[family].append(name)
                if family == "generic_contrast":
                    generic_matches.append(name)
        baseline = bool(baseline_matches)
        candidate_union = any(fam in include_families and names for fam, names in family_matches.items())
        stratum = "A" if baseline else ("B" if candidate_union else "C")
        row = {
            "conversation_id": conv["conversation_id"],
            "canonical_url": conv["canonical_url"],
            "original_url": conv["original_url"],
            "date_of_conversation": conv["date_of_conversation"],
            "date_of_access": conv["date_of_access"],
            "http_status": conv["http_status"],
            "model": conv["model"],
            "number_of_turns": len(conv["turns"]),
            "number_of_prompts_metadata": conv["number_of_prompts_metadata"],
            "developer_prompts_text": developer_text,
            "assistant_answers_text": "\n\n".join(answers),
            "baseline_matches": baseline_matches,
            "candidate_matches": candidate_matches,
            "candidate_family_matches": dict(family_matches),
            "candidate_constructs": sorted({lexicon["candidate_families"][f].get("construct", f)
                                            for f in family_matches if f in include_families}),
            "generic_contrast_matches": generic_matches,
            "baseline_match": baseline,
            "candidate_union_match": candidate_union,
            "stratum": stratum,
            "source_count": len(conv["sources"]),
            "source_types": sorted({s["source_type"] for s in conv["sources"]}),
            "source_files": sorted({s["source_file"] for s in conv["sources"]}),
            "turns": conv["turns"],
        }
        population_rows.append({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k, v in row.items() if k != "turns"})
        jsonl_rows.append(row)

    derived = project_root / "data" / "derived"
    derived.mkdir(parents=True, exist_ok=True)
    write_jsonl(derived / "conversations.jsonl", jsonl_rows)
    write_csv(derived / "population.csv", population_rows)
    paper_types = {"commit", "issue", "file", "code file", "github commit", "github issue", "github code file"}
    paper_scope = [r for r in jsonl_rows if any(s.lower() in paper_types for s in r["source_types"])]
    paper_observed = {r["conversation_id"] for r in paper_scope if r["developer_prompts_text"].strip()}
    write_csv(derived / "population_paper_scope.csv", [r for r in population_rows if r["conversation_id"] in paper_observed], list(population_rows[0]) if population_rows else [])
    artifact_urls: dict[str, set[str]] = defaultdict(set)
    matched_artifact_urls: dict[str, set[str]] = defaultdict(set)
    for conv in conversations.values():
        matched = bool(baseline_re.search("\n".join(t["prompt"] for t in conv["turns"])))
        for source in conv["sources"]:
            kind = source["source_type"].lower()
            if kind in paper_types and source["artifact_url"]:
                kind = "file" if "file" in kind else ("commit" if "commit" in kind else "issue")
                artifact_urls[kind].add(source["artifact_url"])
                if matched:
                    matched_artifact_urls[kind].add(source["artifact_url"])

    artifact_rows = []
    relation_rows = []
    conversation_map = {c["conversation_id"]: c for c in conversations.values()}
    for conv in conversations.values():
        for source in conv["sources"]:
            artifact_id = hashlib.sha256(json.dumps(source, sort_keys=True).encode()).hexdigest()[:20]
            artifact_rows.append({"artifact_id": artifact_id, "conversation_id": conv["conversation_id"], **source})
    for rel in artifact_relations.values():
        conv = conversation_map.get(rel["conversation_id"], {})
        prompt_text = "\n\n".join(t["prompt"] for t in conv.get("turns", []) if t["prompt"].strip())
        answer_text = "\n\n".join(t["answer"] for t in conv.get("turns", []) if t["answer"].strip())
        baseline = bool(baseline_re.search(prompt_text))
        rel["p1_baseline_match"] = baseline
        rel["developer_prompts_text"] = prompt_text
        rel["assistant_answers_text"] = answer_text
        relation_rows.append(rel)
    write_csv(derived / "artifacts.csv", artifact_rows)
    write_csv(derived / "p2_commit_pairs.csv", relation_rows)

    strata_counts = {s: sum(1 for r in population_rows if r["stratum"] == s) for s in ("A", "B", "C")}
    summary = {
        "dataset_name": "DevGPT",
        "source_snapshot": "Zenodo v9 configured in config/dataset.yaml",
        "json_files_scanned": source_files_seen,
        "source_records_scanned": source_records_seen,
        "chatgpt_sharing_records_scanned": sharing_records_seen,
        "unique_conversations": len(conversations),
        "population_strata": strata_counts,
        "paper_scope": {
            "source_types": ["commit", "issue", "file"],
            "unique_conversations": len(paper_scope),
            "with_observable_prompt": len(paper_observed),
            "without_observable_prompt": len(paper_scope) - len(paper_observed),
            "strata_with_observable_prompt": {s: sum(1 for r in paper_scope if r["conversation_id"] in paper_observed and r["stratum"] == s) for s in ("A", "B", "C")},
            "unique_artifact_urls": {s: len(artifact_urls[s]) for s in ("commit", "issue", "file")},
            "unique_artifact_urls_with_baseline": {s: len(matched_artifact_urls[s]) for s in ("commit", "issue", "file")},
            "note": "Conversation-level candidate scope, not a reconstruction of the article's artifact counts; sources may overlap.",
        },
        "p2_explicit_commit_pairs": len(relation_rows),
        "p1_filter_scope": "Prompt fields only; assistant answers are not included in baseline/candidate classification",
        "p2_filter_scope": "All commit-linked conversations; not restricted by refactor lexical filter",
        "warning": "Counts are computed from the downloaded snapshot; do not assume they reproduce the seed until compared against its exact snapshot and rules.",
    }
    write_json(derived / "population_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary
