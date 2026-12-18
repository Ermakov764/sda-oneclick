#!/usr/bin/env python3
"""Pre-download model weights with retries, so a flaky link does not abort a run."""
import argparse, sys, time
from pathlib import Path
import yaml


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--config', required=True)
    p.add_argument('--attempts', type=int, default=3)
    a = p.parse_args()
    cfg = yaml.safe_load(Path(a.config).read_text(encoding='utf-8'))
    model_cfg = cfg['model']
    models = [model_cfg['actor']]
    receiver = model_cfg.get('receiver')
    if receiver and receiver not in models:
        models.append(receiver)
    judge = cfg.get('judge', {})
    if judge.get('backend') == 'local' and judge.get('model') and judge['model'] not in models:
        models.append(judge['model'])
    try:
        from huggingface_hub import snapshot_download
    except Exception as e:
        print('huggingface_hub unavailable:', e, file=sys.stderr)
        return 0
    for model in models:
        print('download', model, flush=True)
        last = None
        for attempt in range(1, a.attempts + 1):
            try:
                path = snapshot_download(repo_id=model, revision=cfg['model'].get('revision'),
                                         allow_patterns=['*.json', '*.safetensors', '*.model',
                                                         '*.txt', 'tokenizer*'],
                                         local_files_only=False)
                print('cached', model, path, flush=True)
                break
            except Exception as e:
                last = e
                print(f'attempt {attempt}/{a.attempts} failed: {e}', flush=True)
                time.sleep(5 * attempt)
        else:
            print(f'ERROR: could not download {model}: {last}', file=sys.stderr)
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
