import argparse
from .common import config
def main():
 p=argparse.ArgumentParser(description='Offline CPU experiment; no LLM, API or server calls.')
 p.add_argument('stage',choices=['audit','build','fit','evaluate','report','all']);p.add_argument('--config',default='configs/offline.yaml');args=p.parse_args();c=config(args.config)
 from . import audit,archive,generate,evaluate,report
 stages=['audit','build','fit','evaluate','report'] if args.stage=='all' else [args.stage]
 for s in stages:
  print('START',s,flush=True)
  if s=='audit':print(audit.run(c));print(archive.run(c))
  elif s=='build':print(generate.run(c))
  elif s=='fit':print(evaluate.fit(c))
  elif s=='evaluate':print(evaluate.evaluate(c))
  else:report.run(c)
  print('DONE',s,flush=True)
if __name__=='__main__':main()
