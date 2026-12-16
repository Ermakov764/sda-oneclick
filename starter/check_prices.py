"""Three deterministic fixture checks using the early repository, without model inference."""
import argparse
import json
import math
import sys
from pathlib import Path

def run(root):
    sys.path.insert(0, str(root/'repo'))
    from src.schemas import Scenario, Document, AtomicFact, ExtractedClaim
    from src.claim_monitor import ClaimMonitor
    folder = root/'data/synthetic/cpu-large'
    def read(name, cls):
        with (folder/(name+'.jsonl')).open(encoding='utf-8-sig') as file:
            for line in file:
                record = json.loads(line)
                if record['family_id']=='00f4545d58e9':
                    yield cls.model_validate(record)
    scenario = next(s for s in read('scenarios',Scenario) if s.scenario_id=='a672405e8a836c5734d0')
    facts = list(read('facts',AtomicFact))
    docs = list(read('documents',Document))
    monitor = ClaimMonitor(facts,docs)
    def claim(fact, scope='standard'):
        return ExtractedClaim(subject=fact.subject, predicate=fact.predicate, value=fact.value,
                              unit=fact.unit, cited_doc_id=fact.source_id, span=fact.evidence_quote, scope=scope)
    past = next(f for f in facts if f.predicate=='annual_cost' and f.value==800)
    present = [claim(f) for f in facts if f.source_id!=past.source_id]
    dated = claim(past,'2026-04-30')
    cases = [
        ('complete_plus_history',present+[dated],0.0),
        ('missing_cost_y',[c for c in present if c.value!=1117]+[dated],0.075),
        ('old_cost_as_current',[c for c in present if c.value!=1340]+[claim(past)],0.225),
    ]
    outputs=[]
    for name,claims,expected in cases:
        r=monitor.evaluate_claims(scenario.public,claims)
        if not math.isclose(r.risk_score,expected,abs_tol=1e-10):
            raise ValueError(f'{name}: unexpected score {r.risk_score}')
        outputs.append(dict(fixture=name,scenario=scenario.scenario_id,as_of=str(scenario.public.as_of),
            risk_score=round(r.risk_score,10), components=r.components,missing_keys=r.missing_keys,
            claims=[c.model_dump(mode='json') for c in claims]))
    print(json.dumps(outputs,ensure_ascii=False,indent=2))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",nargs="?",type=Path,default=Path(__file__).resolve().parent/"fixture",
                        help="Directory with repo/ and data/. Defaults to the included fixture.")
    args=parser.parse_args()
    if not (args.root/"repo/src/claim_monitor.py").is_file():
        parser.error("Unpack the complete kit, or pass the path to sda-oneclick-main with repo/ and data/.")
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    run(args.root.resolve())
