import argparse
import os, pathlib, shutil, subprocess, sys
parser = argparse.ArgumentParser()
parser.add_argument("--author-source", type=pathlib.Path)
args = parser.parse_args()
base=pathlib.Path.cwd()
source=base/'data/raw/extracted'
root=base/'data/raw/author_pipeline_snapshots'
root.mkdir(parents=True,exist_ok=True)
env=os.environ.copy(); env['PYTHONPATH']=str((args.author_source or base/'data/raw/article_author_pipeline').resolve()); env['PYTHONHASHSEED']='0'
for snapshot in sorted(source.glob('snapshot_*')):
 run=root/snapshot.name; target=run/'data'/snapshot.name; target.mkdir(parents=True,exist_ok=True)
 for f in snapshot.glob('*_sharings.json'):
  if '_file_' not in f.name:
   dst=target/f.name
   if not dst.exists(): shutil.copy2(f,dst)
 print('Executing',snapshot.name,flush=True)
 cmd=[sys.executable,'-c','from devgpt_pipeline.extract.extractdata import DataExtractor; DataExtractor().process()']
 result=subprocess.run(cmd,cwd=run,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace')
 (run/'extract.log').write_text(result.stdout+'\n'+result.stderr,encoding='utf-8')
 print('Completed',snapshot.name,'exit',result.returncode,flush=True)
 if result.returncode:
  sys.exit(result.stderr[-3000:])
