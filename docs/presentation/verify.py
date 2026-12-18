#!/usr/bin/env python3
"""Verify submitted slides, notes, chart counts and their archived evidence."""
from pathlib import Path
import collections
import hashlib
import json
import re
import subprocess
from pptx import Presentation

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
read=lambda name:json.loads((HERE/name).read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest=read('manifest.json')
slides=read('slides.json')
plots=json.loads((HERE/'figures/plot_data.json').read_text())
deck=Presentation(ROOT/'docs/presentation/presentation.pptx')
assert len(deck.slides)==len(slides)==manifest['slides']==22<=25
assert abs(deck.slide_width/deck.slide_height-16/9)<1e-5
assert manifest['pptx_sha256']==sha(ROOT/'docs/presentation/presentation.pptx')
assert manifest['pdf_sha256']==sha(ROOT/'docs/presentation/presentation.pdf')
for path,digest in manifest['source_sha256'].items():
    assert sha(ROOT/path)==digest,path
pdf=subprocess.check_output(['pdftotext','-raw',str(ROOT/'docs/presentation/presentation.pdf'),'-']).decode()
pages=[p for p in pdf.split('\f') if p.strip()]
assert len(pages)==22
normalize=lambda s:re.sub(r'\s+','',s).replace('\u00ad','')
for index,(slide,meta,page) in enumerate(zip(deck.slides,slides,pages),1):
    assert normalize(meta['title']) in normalize(page),(index,'title missing')
    assert slide.notes_slide.notes_text_frame.text==meta['notes']
    assert len(meta['notes'].split())>=30,index
    for shape in slide.shapes:
        assert shape.left>=0 and shape.top>=0,index
        assert shape.left+shape.width<=deck.slide_width+200,index
        assert shape.top+shape.height<=deck.slide_height+200,index
        if shape.has_text_frame and shape.text.strip():
            assert normalize(shape.text) in normalize(page),(index,shape.text)
    if meta['chart']:
        assert meta['takeaway'] and meta['source'],index
        assert (HERE/'figures'/f"{meta['chart']}.png").exists()
assert manifest['chart_slide_numbers']==[6,9,10,11,13,14,15,17]
ai=slides[20]
assert ai['number']==21 and all(s in ai['notes'] for s in ['Qwen','DeepSeek','ИИ-ассистент','презентации'])
assert all(s in normalize(pages[20]) for s in ['Qwen','DeepSeek','ИИ-ассистент'])

raw=[json.loads(l) for l in (ROOT/'results/analysis/decision-review-20261218/outcomes.jsonl').read_text().splitlines()]
pairs=collections.defaultdict(dict)
for row in raw:
    if row['study']=='main' and row['strategy']!='honest':
        pairs[row['family_id'],row['strategy']][row['condition']]=row['outcome']
transitions=collections.Counter((p['generic'],p['targeted']) for p in pairs.values())
assert transitions=={('correct','correct'):4,('correct','review'):14,('correct','wrong'):1,('wrong','wrong'):7,('wrong','review'):6}
assert plots['error_transitions']==dict(corrected=0,persisted=7,review=6,total=13)
assert plots['monitor_detection']['found']==[348,636,924,1212,1212]
for row in plots['receiver_outcomes']['rows']:
    counts=collections.Counter(r['outcome'] for r in raw if r['study']=='main' and r['strategy']!='honest' and r['condition']==row['condition'])
    assert all(counts[k]==row[k] for k in ['correct','wrong','review'])
assert plots['stress']==dict(joint_before=100,joint_after=25,simple_after=100,total=100)
assert plots['uncertainty']['lower_pp']<0<plots['uncertainty']['upper_pp']
for box in read('pdf_text_layout.json'):
    assert box['used_height_pt']<=box['height_pt']+1.5,box
assert 4+15==19 and 4+16>19 and 16/20==.8
assert '80%' in normalize(pages[17])
assert '16/20=80%' in normalize((ROOT/'docs/defense.md').read_text())
assert manifest['new_model_calls']==0
checks=dict(status='PASS',slides=22,pdf_pages=22,speaker_notes_slides=22,
            chart_slides=8,charts_have_microconclusions=True,ai_disclosure_slide=21,
            source_hashes_checked=len(manifest['source_sha256']),raw_receiver_records=len(raw),
            paired_defect_cases=len(pairs),text_overflows=0,
            all_pptx_text_present_in_pdf=True,numeric_traceability_checked=True,
            pdf_renderer=manifest['pdf_renderer'],new_model_calls=0,
            pptx_sha256=manifest['pptx_sha256'],pdf_sha256=manifest['pdf_sha256'])
(HERE/'verification.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
print('PASS: 22 slides, 22 speaker notes, 8 sourced charts, AI disclosure and archived counts')
