#!/usr/bin/env python3
"""Build the article and figures locally; no model/API calls."""
from pathlib import Path
import os, subprocess, sys, json, hashlib
HERE=Path(__file__).resolve().parent
subprocess.run([sys.executable,str(HERE/'build_figures.py')],check=True)
env=os.environ.copy()
# Optional local TeX packages used when the host only has a minimal TeX Live.
local=Path('/tmp/sda-article-texmf/root/usr/share')
if (local/'texlive/texmf-dist').exists():
    env.setdefault('TEXMFHOME',str(local/'texlive/texmf-dist'))
    env.setdefault('TEXMFLOCAL',str(local/'texmf'))
for _ in range(2):
    result=subprocess.run(['lualatex','-interaction=nonstopmode','-halt-on-error','article.tex'],cwd=HERE,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if result.returncode:
        print(result.stdout.decode(errors='replace')[-6000:]); raise SystemExit(result.returncode)
log=(HERE/'article.log').read_text(errors='replace')
for problem in ['Overfull','Missing character','undefined','Rerun to get cross-references']:
    if problem in log: raise SystemExit('PDF requires attention: '+problem)
(HERE/'latex_checks.json').write_text(json.dumps({'compiler':'LuaLaTeX','passes':2,'overfull_boxes':0,'missing_characters':0,'unresolved_references':0,'article_pdf_sha256':hashlib.sha256((HERE/'article.pdf').read_bytes()).hexdigest(),'article_source_sha256':hashlib.sha256((HERE/'article.tex').read_bytes()).hexdigest()},indent=2)+'\n')
print('Built:',HERE/'article.pdf')
