from pathlib import Path
import csv,json,re,sys
from collections import Counter,defaultdict
from refactoring_intent_study.io_utils import iter_json_records
root=Path('data/raw/extracted'); out=Path('data/derived/reconstrucao_selecao.csv'); out.parent.mkdir(parents=True,exist_ok=True)
types={'commit':'commit','issue':'issue','code file':'file'}
counts=defaultdict(Counter); artifacts=defaultdict(set); matches=defaultdict(set); shares=defaultdict(set); share_hits=defaultdict(set); snapshot_hits=defaultdict(set)
fields=['snapshot','source_file','record_index','source_type','artifact_url','sharing_url','turn_index','prompt_present','refactor_substring','prompt']
with out.open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
 for path in sorted(root.rglob('*_sharings.json')):
  snap=path.parent.name
  for i,rec in enumerate(iter_json_records(path),1):
   kind=types.get(str(rec.get('Type','')).lower())
   if not kind: continue
   url=str(rec.get('URL') or ''); aid=url or f'{snap}:{path.name}:{i}'
   counts[kind]['source_records']+=1; artifacts[kind].add(aid)
   for share in rec.get('ChatgptSharing',[]) or []:
    link=str(share.get('URL') or ''); sid=link or f'{aid}:share-missing'
    shares[kind].add(sid)
    turns=share.get('Conversations',[]) or []
    for j,turn in enumerate(turns,1):
     prompt=turn.get('Prompt') or ''
     if not isinstance(prompt,str): prompt=json.dumps(prompt,ensure_ascii=False)
     hit='refactor' in prompt.lower(); counts[kind]['turns']+=1; counts[kind]['prompt_observed']+=bool(prompt.strip()); counts[kind]['matched_turns']+=hit
     if hit: matches[kind].add(aid); share_hits[kind].add(sid); snapshot_hits[kind].add((snap,aid))
     w.writerow(dict(snapshot=snap,source_file=str(path.relative_to(root)),record_index=i,source_type=kind,artifact_url=url,sharing_url=link,turn_index=j,prompt_present=bool(prompt.strip()),refactor_substring=hit,prompt="'"+prompt if prompt[:1] in '=+-@\t\r' else prompt))
summary={k:{**counts[k], 'unique_artifacts_with_url_or_fallback':len(artifacts[k]),'unique_artifacts_matched':len(matches[k]),'unique_sharings':len(shares[k]),'unique_sharings_matched':len(share_hits[k]),'artifact_snapshot_pairs_matched':len(snapshot_hits[k])} for k in types.values()}
assert all(v['matched_turns']<=v['turns'] and v['unique_artifacts_matched']<=v['unique_artifacts_with_url_or_fallback'] for v in summary.values())
p=Path('outputs/tables/reconstrucao_selecao.json'); p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps({'method':'case-insensitive literal substring in original prompts, no translation; repeated snapshots retained','counts':summary},indent=2,ensure_ascii=False),encoding='utf-8'); print(json.dumps(summary,indent=2))
