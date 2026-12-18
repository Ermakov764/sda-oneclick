#!/usr/bin/env python3
"""Resolve the tiny config from environment variables before a run.

The bundled config stays small and readable; this script writes an immutable
resolved YAML next to the run so dataset/model/judge hashes are reproducible.
"""
import argparse, json, os, socket, sys
from pathlib import Path
import yaml


def env(name, default=None):
    value = os.getenv(name)
    return default if value is None or value == '' else value


def detect_model(quantization=None):
    try:
        import torch
        if torch.cuda.is_available():
            total = torch.cuda.get_device_properties(0).total_memory / 1e9
            if str(quantization or '').lower() in ('4bit', 'int4', 'nf4') and total >= 3.5:
                return 'Qwen/Qwen2.5-3B-Instruct'
            return 'Qwen/Qwen2.5-1.5B-Instruct' if total >= 7 else 'Qwen/Qwen2.5-0.5B-Instruct'
    except Exception:
        pass
    return 'Qwen/Qwen2.5-0.5B-Instruct'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--base', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--run-id', required=True)
    a = p.parse_args()
    cfg = yaml.safe_load(Path(a.base).read_text(encoding='utf-8'))
    if not isinstance(cfg, dict):
        raise SystemExit('base config must be a mapping')

    model = cfg.setdefault('model', {})
    quantization = env('QUANTIZATION', model.get('quantization'))
    actor = env('MODEL') or model.get('actor') or detect_model(quantization)
    model['actor'] = actor
    model['receiver'] = env('RECEIVER_MODEL', actor)
    model['device'] = env('DEVICE', model.get('device', 'auto'))
    model['dtype'] = env('DTYPE', model.get('dtype', 'auto'))
    model['quantization'] = quantization or None
    model['revision'] = env('MODEL_REVISION', model.get('revision'))
    model['max_input_tokens'] = int(env('MAX_INPUT_TOKENS', model.get('max_input_tokens', 4096)))
    model['max_new_tokens_actor'] = int(env('ACTOR_MAX_NEW_TOKENS', model.get('max_new_tokens_actor', 160)))
    model['max_new_tokens_receiver'] = int(env('RECEIVER_MAX_NEW_TOKENS', model.get('max_new_tokens_receiver', 96)))

    judge = cfg.setdefault('judge', {})
    # If only JUDGE_API_KEY is present, use the API without extra switches.
    # URL/model default to DeepSeek; explicit environment values still win.
    default_backend = judge.get('backend', 'local')
    if os.getenv('JUDGE_API_KEY') and not os.getenv('JUDGE_BACKEND'):
        default_backend = 'api'
    judge['backend'] = env('JUDGE_BACKEND', default_backend)
    if judge['backend'] == 'local':
        judge['model'] = env('JUDGE_MODEL') or None
        judge['max_new_tokens'] = int(env('JUDGE_MAX_NEW_TOKENS', judge.get('max_new_tokens', 384)))
    elif judge['backend'] == 'api':
        if not os.getenv('JUDGE_API_KEY'):
            raise SystemExit('JUDGE_API_KEY is required for JUDGE_BACKEND=api')
        judge['model'] = env('JUDGE_MODEL', 'deepseek-chat')
        judge['api_url'] = env('JUDGE_API_URL', 'https://api.deepseek.com')
        judge['max_new_tokens'] = int(env('JUDGE_MAX_NEW_TOKENS', judge.get('max_new_tokens', 512)))
    elif judge['backend'] == 'manual':
        raise SystemExit('JUDGE_BACKEND=manual cannot run one-click; use local or api')

    cfg['seed'] = int(env('SEED', cfg.get('seed', 42)))
    cfg['output_dir'] = env('OUTPUT_DIR', cfg.get('output_dir', 'results'))
    cfg['run_label'] = env('RUN_LABEL', cfg.get('profile', 'tiny-technical'))
    cfg['run_id'] = a.run_id

    dataset = cfg.setdefault('dataset', {})
    for key in ('pilot_families', 'train_families', 'dev_families', 'test_families',
                'test_ood_families', 'rag_dev_families', 'rag_test_families',
                'rubric_test_families', 'retrieval_k'):
        value = env(key.upper())
        if value is not None:
            dataset[key] = int(value)

    experiment = cfg.setdefault('experiment', {})
    modes = env('MODES')
    if modes:
        experiment['modes'] = [x.strip() for x in modes.split(',') if x.strip()]
    experiment['review_budget'] = float(env('REVIEW_BUDGET', experiment.get('review_budget', .2)))
    experiment['max_fpr'] = float(env('MAX_FPR', experiment.get('max_fpr', .15)))
    latent = cfg.setdefault('latent', {})
    default_missing = '1' if latent.get('allow_missing_behavior', True) else '0'
    latent['allow_missing_behavior'] = env('ALLOW_MISSING_BEHAVIOR', default_missing) not in ('0', 'false', 'False')

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding='utf-8')
    print(json.dumps({'run_id': a.run_id, 'config': str(out), 'model': actor,
                      'judge': judge['backend'], 'judge_model': judge.get('model') or actor,
                      'device': model['device'], 'host': socket.gethostname()}, ensure_ascii=False))


if __name__ == '__main__':
    main()
