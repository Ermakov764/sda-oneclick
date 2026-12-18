import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace


def test_watcher_stops_on_failed_worker_without_publishing(tmp_path, monkeypatch):
    script = Path(__file__).parents[2] / 'scripts' / 'watch_distributed_pilot.py'
    spec = importlib.util.spec_from_file_location('watch_distributed_pilot', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    responses = iter(['active', 'failed'])
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout=next(responses))

    monkeypatch.setattr(module.subprocess, 'run', fake_run)
    monkeypatch.setattr(module.time, 'sleep', lambda _: None)
    monkeypatch.setattr(sys, 'argv', [str(script), '--workers', 'qwer@100.1.2.3',
                                    '--output', str(tmp_path), '--poll-seconds', '10'])
    assert module.main() == 2
    result = json.loads((tmp_path / 'watch-status.json').read_text())
    assert result['status'] == 'worker_failed'
    assert len(calls) == 2
