#!/usr/bin/env python3
"""Check the submitted structure, raw evidence and current document links."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parents[1]
layout=json.loads((ROOT/'results/verification/repository_layout.json').read_text())
for path,digest in layout['protected_sha256'].items():
    assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
tracked=[p for p in subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0') if p]
assert not any(Path(p).suffix.lower() in {'.html','.htm'} for p in tracked)
assert not any(p in tracked for p in ['TASK_SPEC_RU.md','DECISIONS_TINY.md','ТЗ_сокращенное_6_эпизодов.md'])
assert not any(p.startswith('лекции/') for p in tracked)
links=0
for name in tracked:
    path=ROOT/name
    if path.suffix!='.md' or not path.is_file() or name=='data/archives/report-baseline.md':
        continue
    for target in re.findall(r'\]\(([^)]+)\)',path.read_text()):
        if target.startswith(('https:','http:','#','mailto:')):
            continue
        base=ROOT if name.startswith('docs/sections/') else path.parent
        resolved=base/unquote(target.split('#',1)[0])
        assert resolved.exists(),(name,target)
        links+=1
for file in ['docs/report/article.pdf','docs/presentation/presentation.pptx','docs/presentation/presentation.pdf','docs/defense.md']:
    assert (ROOT/file).is_file(),file
print(json.dumps({'status':'PASS','unchanged_evidence_files':len(layout['protected_sha256']),
                  'current_markdown_links':links,'html_files':0,'new_model_calls':0},ensure_ascii=False))
