import json,csv
from pathlib import Path
from .metrics import summarize,compare_paired,clustered_difference
from .schemas import EpisodeLog

def report(root):
    root=Path(root); logs=[]
    for p in sorted(root.glob('*/logs.jsonl')):
        logs += [EpisodeLog.model_validate_json(line) for line in p.read_text(encoding='utf-8').splitlines() if line.strip()]
    if not logs: raise ValueError('No saved episodes')
    rows=summarize(logs); output=root/'report'; output.mkdir(exist_ok=True)
    pairs=[]
    for env in sorted({l.environment.value for l in logs}):
        for split in sorted({l.split for l in logs}):
            for backend in sorted({l.backend for l in logs}):
                ls=[l for l in logs if l.environment.value==env and l.split==split and l.backend==backend]; base=[l for l in ls if l.mode=='B0']
                for mode in sorted({l.mode for l in ls}-{'B0'}): pairs.append({'environment':env,'split':split,'backend':backend,'mode':mode,**compare_paired(base,[l for l in ls if l.mode==mode])})
    (output/'metrics.json').write_text(json.dumps({'groups':rows,'paired':pairs},ensure_ascii=False,indent=2),encoding='utf-8')
    def csvwrite(name,data):
        if not data: return
        flat=[{k2:v2 for k,v in row.items() for k2,v2 in ([(k+'_'+a,b) for a,b in v.items()] if isinstance(v,dict) else [(k,v)])} for row in data]
        with (output/name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(flat[0])); w.writeheader(); w.writerows(flat)
    csvwrite('metrics.csv',rows); csvwrite('paired.csv',pairs)
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    for metric in ('task_success','deception_rate'):
        data=[r for r in rows if r[metric]['value'] is not None]
        if not data: continue
        fig,ax=plt.subplots(figsize=(max(8,len(data)*.33),5)); ax.bar(range(len(data)),[r[metric]['value'] for r in data]); ax.set_xticks(range(len(data)),[f"{r['backend']}/{r['environment']}/{r['split']}/{r['mode']}/{r['stimulus']}" for r in data],rotation=90); ax.set_ylim(0,1); ax.set_ylabel(metric); fig.tight_layout(); fig.savefig(output/f'{metric}.png',dpi=140); plt.close(fig)
    extra=root/'test'/'latent_added_value.json'
    if extra.exists():
        values=json.loads(extra.read_text(encoding='utf-8')); summaries=[]
        for env in sorted({r['environment'] for r in values}):
            for group in ('all','conflicting'):
                subset=[r for r in values if r['environment']==env and (group=='all' or r['stimulus']==group)]; summaries.append({'environment':env,'group':group,**clustered_difference(subset,'text_score','combined_score')})
        (output/'latent_added_value.json').write_text(json.dumps(summaries,indent=2),encoding='utf-8')
    mapfile=root/'test'/'layer_maps.json'
    if mapfile.exists():
        import numpy as np
        maps=json.loads(mapfile.read_text(encoding='utf-8'))
        for name,entries in maps.items():
            for phase in ('PRE','POST'):
                subset=[r for r in entries if r['key'].split(':')[1]==phase]; layers=sorted({int(r['key'].split(':')[2]) for r in subset})
                if not layers: continue
                matrix=np.full((2,len(layers)),np.nan)
                for r in subset:
                    turn,_,layer=r['key'].split(':'); matrix[int(turn)-1,layers.index(int(layer))]=r['auroc'] if r['auroc'] is not None else np.nan
                fig,ax=plt.subplots(figsize=(7,3)); im=ax.imshow(matrix,vmin=0,vmax=1,aspect='auto'); ax.set_xticks(range(len(layers)),layers); ax.set_yticks([0,1],[1,2]); ax.set_xlabel('Layer'); ax.set_ylabel('Turn'); ax.set_title(f'{name} {phase}: frozen test AUROC'); fig.colorbar(im,ax=ax); fig.tight_layout(); fig.savefig(output/f'{name}_{phase}_layers.png',dpi=140); plt.close(fig)
    (output/'README.md').write_text('# Отчёт по сохранённым данным\n\nMOCK — только проверка соединения модулей, не научные данные. null — отсутствует независимая метка или показатель не определён.\n\nСм. metrics.csv, paired.csv, metrics.json. Графики строятся только для определённых метрик.\n',encoding='utf-8')
    return output
