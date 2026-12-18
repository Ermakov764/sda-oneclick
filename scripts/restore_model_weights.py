#!/usr/bin/env python3
"""Download a GitHub weights release, join parts and verify SHA-256 (stdlib + gh)."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile

REPO = 'Ermakov764/sda-oneclick'
TAG = 'model-weights-20261218'

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024**2), b''):
            h.update(b)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--destination', type=Path, default=Path('restored-models'))
    ap.add_argument('--model', help='Restore only this model directory name')
    ap.add_argument('--include-incomplete', action='store_true', help='Also preserve unfinished 3B downloads; these are not usable models')
    args = ap.parse_args()
    dest = args.destination.resolve()
    cache = dest / '.release-downloads'
    cache.mkdir(parents=True, exist_ok=True)
    def download(name):
        if Path(name).name != name:
            raise ValueError('Unsafe asset name')
        subprocess.run(['gh','release','download',TAG,'--repo',REPO,'--pattern',name,'--dir',str(cache),'--clobber'],check=True)
        return cache / name
    manifest = json.loads(download('weights-manifest.json').read_text())
    metadata = download('model-metadata.tar.gz')
    if digest(metadata) != manifest['metadata']['sha256']:
        raise ValueError('Metadata checksum mismatch')
    with tarfile.open(metadata) as tf:
        # Only regular files; never execute source code or follow archive links.
        for member in tf:
            rel = Path(member.name)
            if rel.is_absolute() or '..' in rel.parts or not member.isfile():
                continue
            if args.model and rel.parts[0] != args.model:
                continue
            output = dest / rel
            output.parent.mkdir(parents=True,exist_ok=True)
            with tf.extractfile(member) as src, output.open('wb') as out:
                while b := src.read(8 * 1024**2): out.write(b)
    for item in manifest['files']:
        if args.model and item['model'] != args.model:
            continue
        if item['incomplete'] and not args.include_incomplete:
            continue
        rel = Path(item['path'])
        if rel.is_absolute() or '..' in rel.parts:
            raise ValueError('Unsafe destination path')
        output = dest / rel
        output.parent.mkdir(parents=True,exist_ok=True)
        if output.is_file() and digest(output) == item['sha256']:
            print('Already verified:',rel,flush=True)
            continue
        temporary = output.with_name(output.name+'.restoring')
        h = hashlib.sha256()
        size = 0
        with temporary.open('wb') as out:
            for part in item['parts']:
                p = download(part['asset'])
                if p.stat().st_size != part['bytes'] or digest(p) != part['sha256']:
                    raise ValueError('Part checksum mismatch: '+part['asset'])
                with p.open('rb') as src:
                    while b := src.read(8 * 1024**2):
                        h.update(b);out.write(b);size += len(b)
                p.unlink()
        if size != item['bytes'] or h.hexdigest() != item['sha256']:
            raise ValueError('Model file checksum mismatch: '+str(rel))
        temporary.replace(output)
        print('Verified:',rel,flush=True)
    print('Restoration finished:',dest)

if __name__ == '__main__':
    main()
