"""Apply the published lexical filter to every prompt in the DevGPT v9 ZIP."""

import argparse
import hashlib
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from types import ModuleType
from zipfile import ZipFile

import ijson

from refactoring_intent_study.io_utils import write_csv, write_json


ROOT = Path(__file__).resolve().parents[1]
SOURCE_TYPES = ("commit", "issue", "file")
KEYWORD = "refactor*"


def load_filter():
    # Only the standalone lexical functions run here. The pinned Dask import
    # fails with this Windows environment's pandas even when Dask is unused.
    for name in ("dask", "dask.distributed", "dask.dataframe"):
        sys.modules[name] = ModuleType(name)
    sys.modules["dask.distributed"].Client = object
    sys.modules["dask.distributed"].LocalCluster = object

    from devgpt_pipeline.filter.filter import KeywordFilterComponent
    from devgpt_pipeline.preprocessing.preprocessing import PreProcessorComponent

    tokenize = PreProcessorComponent._PreProcessorComponent__spacy_tokenizer
    checker = KeywordFilterComponent.__new__(KeywordFilterComponent)
    return lambda prompt: checker.check_for_match(str(tokenize(prompt)), KEYWORD)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    archive_path = args.archive or args.root / "data/raw/DevGPT.zip"
    matches_filter = load_filter()
    assert matches_filter("Please refactor this code.")
    assert not matches_filter("Please test this code.")
    cached_matches = {}
    cases = []
    totals = {kind: Counter(turns=0, prompts=0, matching_turns=0) for kind in SOURCE_TYPES}
    by_snapshot = {}
    artifact_ids = defaultdict(set)
    conversation_urls = defaultdict(set)
    matched_records = defaultdict(set)
    artifact_snapshots = defaultdict(set)

    with ZipFile(archive_path) as archive:
        for member in sorted(archive.namelist()):
            path = PurePosixPath(member)
            kind = next((k for k in SOURCE_TYPES if path.name.endswith(f"_{k}_sharings.json")), None)
            if kind is None:
                continue
            snapshot = path.parent.name
            snapshot_counts = by_snapshot.setdefault(snapshot, {})
            with archive.open(member) as source:
                for record_index, record in enumerate(ijson.items(source, "Sources.item"), 1):
                    artifact_url = record.get("URL") or ""
                    artifact_id = artifact_url or (member, record_index)
                    for share_index, share in enumerate(record.get("ChatgptSharing") or [], 1):
                        sharing_url = share.get("URL") or ""
                        for turn_index, turn in enumerate(share.get("Conversations") or [], 1):
                            totals[kind]["turns"] += 1
                            prompt = turn.get("Prompt")
                            if prompt is None:
                                continue
                            totals[kind]["prompts"] += bool(prompt.strip())
                            if not prompt.strip():
                                continue
                            prompt_id = hashlib.sha256(prompt.encode("utf-8")).digest()
                            if prompt_id not in cached_matches:
                                cached_matches[prompt_id] = matches_filter(prompt)
                            if not cached_matches[prompt_id]:
                                continue
                            totals[kind]["matching_turns"] += 1
                            snapshot_counts[kind] = snapshot_counts.get(kind, 0) + 1
                            artifact_ids[kind].add(artifact_id)
                            artifact_snapshots[kind].add((snapshot, artifact_id))
                            matched_records[kind].add((member, record_index))
                            if sharing_url:
                                conversation_urls[kind].add(sharing_url)
                            cases.append({
                                "source_type": kind,
                                "snapshot": snapshot,
                                "source_file": member,
                                "record_index": record_index,
                                "artifact_url": artifact_url,
                                "share_index": share_index,
                                "sharing_url": sharing_url,
                                "turn_index": turn_index,
                            })
            snapshot_counts.setdefault(kind, 0)
            print(snapshot, kind, snapshot_counts[kind], flush=True)

    assert len(by_snapshot) == 9 and all(set(counts) == set(SOURCE_TYPES) for counts in by_snapshot.values())
    assert len(cases) == sum(counts["matching_turns"] for counts in totals.values())
    for kind, counts in totals.items():
        counts.update(
            matched_records=len(matched_records[kind]),
            distinct_artifacts=len(artifact_ids[kind]),
            artifact_snapshot_pairs=len(artifact_snapshots[kind]),
            distinct_conversation_urls=len(conversation_urls[kind]),
        )

    output = args.root / "outputs/tables"
    write_csv(output / "verificacao_filtro_artigo.csv", cases)
    write_json(output / "verificacao_filtro_artigo.json", {
        "dataset": "DevGPT v9, DOI 10.5281/zenodo.10086809",
        "method": "Original spaCy tokenizer and refactor* matcher on all nonblank original prompts. No translation.",
        "input": "Original JSON from the ZIP. Counts retain occurrences across snapshots.",
        "counts": totals,
        "matching_turns_by_snapshot": by_snapshot,
    })
    print(dict(totals))


if __name__ == "__main__":
    main()
