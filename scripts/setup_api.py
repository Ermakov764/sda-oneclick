#!/usr/bin/env python3
"""Write the DeepSeek judge settings to a private environment file.

Only the API key is required from the user. URL and model have safe defaults.
The key is never printed and is never written into the repository.
"""
import argparse
import getpass
import json
import os
import shlex
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_URL = 'https://api.deepseek.com'
DEFAULT_MODEL = 'deepseek-chat'


def _env_line(name, value):
    return f'export {name}={shlex.quote(str(value))}'


def _check_key(url, model, key):
    endpoint = url.rstrip('/')
    if endpoint.endswith('/chat/completions'):
        pass
    elif endpoint.endswith('/v1'):
        endpoint += '/chat/completions'
    else:
        endpoint += '/chat/completions'
    payload = {
        'model': model,
        'messages': [{'role': 'user', 'content': 'Return the JSON object {"ok":true}.'}],
        'max_tokens': 8,
        'temperature': 0,
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
        headers={'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read(2000).decode('utf-8', 'replace')
            print(f'API check: HTTP {response.status}; response: {body[:300]!r}')
            return True
    except urllib.error.HTTPError as exc:
        body = exc.read(1000).decode('utf-8', 'replace')
        print(f'API check failed: HTTP {exc.code}; response: {body[:500]!r}', file=sys.stderr)
        return False
    except Exception as exc:  # network/TLS/DNS errors
        print(f'API check failed: {type(exc).__name__}: {exc}', file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(description='Configure the DeepSeek judge without editing files by hand.')
    parser.add_argument('--env-file', default=os.environ.get('SDA_ENV_FILE', str(Path.home() / '.sda_env')))
    parser.add_argument('--url', default=os.environ.get('JUDGE_API_URL', DEFAULT_URL))
    parser.add_argument('--model', default=os.environ.get('JUDGE_MODEL', DEFAULT_MODEL))
    parser.add_argument('--check', action='store_true', help='send one tiny request to verify the key')
    args = parser.parse_args()

    key = os.environ.get('JUDGE_API_KEY', '').strip()
    if not key:
        key = getpass.getpass('DeepSeek API key (input hidden): ').strip()
    if not key:
        print('No API key supplied; nothing written.', file=sys.stderr)
        return 2

    path = Path(args.env_file).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    old_lines = []
    if path.exists():
        old_lines = [line for line in path.read_text(encoding='utf-8').splitlines()
                     if line.strip() and not line.lstrip().startswith('export JUDGE_BACKEND=')
                     and not line.lstrip().startswith('export JUDGE_API_URL=')
                     and not line.lstrip().startswith('export JUDGE_MODEL=')
                     and not line.lstrip().startswith('export JUDGE_API_KEY=')]
    lines = old_lines + [
        _env_line('JUDGE_BACKEND', 'api'),
        _env_line('JUDGE_API_URL', args.url),
        _env_line('JUDGE_MODEL', args.model),
        _env_line('JUDGE_API_KEY', key),
    ]
    os.umask(0o077)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    print(f'Wrote {path} (mode 600). The key is not printed or stored in the repo.')
    if args.check:
        return 0 if _check_key(args.url, args.model, key) else 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
