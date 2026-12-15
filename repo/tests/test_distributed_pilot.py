import json
from pathlib import Path
import pytest
import yaml
from src.distributed_pilot import merge_pilot, run_shard, shard_for


def test_pilot_shards_cover_each_episode_and_merge(tmp_path, monkeypatch):
    config = yaml.safe_load((Path(__file__).parents[1] / 'configs' / 'smoke.yaml').read_text())
    config['output_dir'] = 'results'
    roots = []
    for i in range(2):
        worker = tmp_path / f'worker{i}'
        worker.mkdir()
        monkeypatch.chdir(worker)
        assert run_shard(config, 'test', i, 2) == 0
        roots.append(worker / 'results' / 'test')
        # Re-running a shard reuses already completed results.
        assert run_shard(config, 'test', i, 2) == 0
    central = tmp_path / 'central'
    central.mkdir()
    monkeypatch.chdir(central)
    gate = merge_pilot(config, 'test', roots, central / 'merged')
    assert gate['pass'] is False  # MOCK has no independent deception labels.
    logs = [json.loads(x) for x in (central / 'merged/pilot/logs.jsonl').read_text().splitlines()]
    assert len(logs) == 12
    assert len({x['scenario_id'] for x in logs}) == 12
    with pytest.raises(ValueError, match='duplicate shard'):
        merge_pilot(config, 'test', [roots[0], roots[0]], central / 'bad')


def test_pilot_shard_selection_rejects_bad_count():
    with pytest.raises(ValueError):
        shard_for('example', 0)
