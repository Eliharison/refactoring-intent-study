"""Passage A: validate full unified hunks, pseudonymize file and project metadata."""
from __future__ import annotations

import random
import re
from collections import defaultdict
from pathlib import Path

from .io_utils import write_csv
from .readers import diff_reader

SHA = re.compile(r"[0-9a-fA-F]{40}")
REPO = re.compile(r"[\w.-]+/[\w.-]+", re.ASCII)
SOURCE = set("py js jsx ts tsx go java c cc cpp cxx h cs rb rs kt swift php lua sh zsh bash sql r scala vue liquid pl pas dart m ex exs".split())
HEADER = re.compile(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@.*$", re.M)
IDENTIFIERS = re.compile(
    r"https?://[^\s<>\"']+|[\w.+-]+@[\w.-]+\.\w+|\b[0-9a-f]{32,64}\b|"
    r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b|"
    r"\b(?:ChatGPT|RefactoringMiner)\b", re.I
)


def valid_sha(value):
    return bool(SHA.fullmatch(value or "") and int(value, 16))


def _masker(row):
    names = [row["repo_name"], *row["repo_name"].split("/"), row.get("author", ""),
             row["conversation_id"], row["commit_sha"][:7], row["parent_sha"][:7]]
    names = sorted({s for s in names if s}, key=len, reverse=True)
    pattern = re.compile(IDENTIFIERS.pattern + r"|(?<!\w)(?:" +
                         "|".join(map(re.escape, names)) + r")(?!\w)", re.I)
    codes = {}

    def mask(match):
        return codes.setdefault(match[0], f"MASK_{len(codes)+1:03}")

    return lambda line: pattern.sub(mask, line)


def parse_hunks(row, record):
    """Reject partial GitHub patches, including silent truncation of whole files."""
    if (record.get("repo", "").casefold() != row["repo_name"].casefold()
            or record.get("parents") != [row["parent_sha"]]):
        raise ValueError("Divergência entre a chave e o diff.")
    if not 0 < record["total"] <= 500:
        return []
    mask = _masker(row)
    hunks = []
    changes = 0
    has_source = False
    for file_no, file in enumerate(record["files"], 1):
        ext = Path(file["filename"]).suffix.lower().lstrip(".")
        has_source |= ext in SOURCE
        patch = file.get("patch") or ""
        headers = list(HEADER.finditer(patch))
        if not headers or headers[0].start():
            return []
        additions = deletions = 0
        for i, header in enumerate(headers):
            end = headers[i+1].start() if i+1 < len(headers) else len(patch)
            body = patch[header.end()+1:end].removesuffix("\n")
            lines = body.split("\n")
            if any(not line or line[0] not in " +-\\" for line in lines):
                return []
            plus = sum(line.startswith("+") for line in lines)
            minus = sum(line.startswith("-") for line in lines)
            context = sum(line.startswith(" ") for line in lines)
            if (minus + context, plus + context) != tuple(int(x or 1) for x in header.groups()):
                return []
            additions += plus
            deletions += minus
            hunks.append((f"F{file_no:02}-H{i+1:03}", mask(body)))
        if (additions, deletions) != (file["additions"], file["deletions"]):
            return []
        changes += additions + deletions
    return hunks if has_source and changes == record["total"] else []


def repository_order(rows, seed):
    """Seeded permutation of repositories, then SHAs within each, one per round."""
    groups = defaultdict(set)
    for r in rows:
        groups[r["repo_name"]].add(r["commit_sha"])
    rng = random.Random(seed)
    repos = sorted(groups)
    rng.shuffle(repos)
    queues = {}
    for repo in repos:
        queue = sorted(groups[repo])
        rng.shuffle(queue)
        queues[repo] = queue
    for i in range(max(map(len, queues.values()), default=0)):
        for repo, queue in queues.items():
            if i < len(queue):
                yield repo, queue[i]


def draw(rows, available, seed, target):
    if not 15 <= target <= 20:
        raise ValueError("O mini-piloto requer entre 15 e 20 commits.")
    selected, seen, counts = [], set(), defaultdict(int)
    for repo, sha in repository_order(rows, seed):
        if (repo, sha) not in available or sha in seen or counts[repo.casefold()] >= 2:
            continue
        selected.append((repo, sha))
        seen.add(sha)
        counts[repo.casefold()] += 1
        if len(selected) == target:
            break
    if len(selected) < 15:
        raise ValueError(f"Mini-piloto insuficiente: {len(selected)} commits com evidência.")
    random.Random(seed + 1).shuffle(selected)
    return selected


def export_passages(out, selected, available, candidates):
    """One blind case per SHA, one private B comparison per qualifying linkage."""
    public, private = out / "passagem_A", out / "internal"
    if public.exists():
        raise FileExistsError("Passagem A já existe. Escolha outro destino.")
    public.mkdir(parents=True)
    cases, transformations, comparisons, key = [], [], [], []
    for i, (repo, sha) in enumerate(selected, 1):
        case = f"C{i:03}"
        blocks = []
        for hunk, body in available[repo, sha]:
            transformations.append({"case_id": case, "hunk_id": hunk})
            blocks.append(f"@@ {hunk} @@\n{body}\n")
        (public / f"{case}.diff").write_text("".join(blocks), encoding="utf-8", newline="\n")
        cases.append({"case_id": case})
        for r in candidates:
            if (r["repo_name"], r["commit_sha"]) != (repo, sha):
                continue
            key.append({"case_id": case, **{k: r[k] for k in (
                "conversation_id", "repo_name", "commit_sha", "parent_sha", "same_utc_day")}})
            comparison = {"case_id": case, "link_id": f"L{len(key):03}", "same_utc_day": r["same_utc_day"]}
            for field in ("developer_prompts_text", "assistant_answers_text"):
                text = r.get(field, "")
                for part, pos in enumerate(range(0, max(len(text), 1), 16000)):
                    name = field + (f"_{part+1:02}" if part else "")
                    comparison[name] = text[pos:pos+16000]
            comparisons.append(comparison)
    write_csv(public / "hunks.csv", transformations, [
        "case_id", "hunk_id", "syntax_change", "spec_before", "spec_after", "local_equivalence", "evidence"])
    write_csv(public / "stepwise_blind_p2.csv", cases, [
        "case_id", "contract_before", "contract_after", "functional_equivalence", "commit_class",
        "evidence_hunks", "uncertainty"])
    diff_reader(public)
    write_csv(private / "pilot_key.csv", [dict(r, link_id=c["link_id"]) for r, c in zip(key, comparisons)])
    chunks = sorted({k for row in comparisons for k in row if k.endswith("_text") or "_text_" in k},
                    key=lambda k: (k.startswith("assistant"), k))
    write_csv(private / "passagem_B.csv", comparisons, ["case_id", "link_id", "same_utc_day", *chunks,
        "I_dev", "S_llm", "L1_goal", "L2_operation", "L3_target", "evidence", "adjudication"])
    return {"commits": len(cases), "hunks": len(transformations), "links": len(key),
            "repositories": len({repo.casefold() for repo, _ in selected}),
            "same_utc_day_links": sum(r["same_utc_day"] for r in key)}
