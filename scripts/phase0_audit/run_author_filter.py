import sys,types,csv,json
from collections import Counter,defaultdict
from pathlib import Path
for name in ('dask','dask.distributed','dask.dataframe'): sys.modules[name]=types.ModuleType(name)
sys.modules['dask.distributed'].Client=object; sys.modules['dask.distributed'].LocalCluster=object
from devgpt_pipeline.preprocessing.preprocessing import PreProcessorComponent
from devgpt_pipeline.filter.filter import KeywordFilterComponent
csv.field_size_limit(2147483647)
tokenize=PreProcessorComponent._PreProcessorComponent__spacy_tokenizer
checker=KeywordFilterComponent.__new__(KeywordFilterComponent)
root=Path('data/raw/author_pipeline_snapshots'); totals=Counter(); by_snapshot={}; unique_urls=defaultdict(set); candidates=Counter(); errors=[]
for run in sorted(root.glob('snapshot_*')):
 p=run/'extracted'
 if not (p/'conversation.csv').exists(): continue
 with (p/'sharing.csv').open(encoding='utf-8',newline='') as f:
  sharing={r['uid']:r for r in csv.DictReader(f)}
 out=Counter(); artifact_ids=defaultdict(set); share_ids=defaultdict(set)
 with (p/'conversation.csv').open(encoding='utf-8',newline='') as f:
  for row in csv.DictReader(f):
   s=sharing.get(row['sharing_id']); prompt=row['Prompt']
   if not s or 'refactor' not in prompt.lower().replace("'",''): continue
   kind=s['type']; candidates[kind]+=1
   try:
    if checker.check_for_match(str(tokenize(prompt)),'refactor*'):
     out[kind]+=1; share_ids[kind].add(s['uid']); artifact_ids[kind].add(s['type_id']); unique_urls[kind].add(s['URL'])
   except Exception as e: errors.append({'snapshot':run.name,'id':row['uid'],'error':str(e)[:200]})
 by_snapshot[run.name]={'matching_turns':dict(out),'matched_sharing_rows':{k:len(v) for k,v in share_ids.items()},'matched_artifact_rows':{k:len(v) for k,v in artifact_ids.items()}}
 for k,v in out.items(): totals[k]+=v
result={'method':'Author DataExtractor per snapshot; original spaCy tokenizer and KeywordFilterComponent.check_for_match applied to candidate prompts','prefilter':'case-insensitive substring refactor after apostrophe removal; no translation, no exhaustive tokenizer pass','scope':'Extractor does not include code file; counts retain snapshots; not identical to full author pipeline','snapshot_runs':len(by_snapshot),'candidates':dict(candidates),'matched_turns_across_snapshots':dict(totals),'unique_sharing_urls_across_snapshots':{k:len(v) for k,v in unique_urls.items()},'errors':errors,'by_snapshot':by_snapshot}
out=Path('outputs/tables/author_extraction_filter_test.json'); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); print(json.dumps(result,ensure_ascii=False,indent=2))
