"""Regressions from the saved December recovery diagnostics."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import networkx as nx
import pandas as pd
import pytest
from shapely import from_wkt
from shapely.geometry import Point, box

from kars.console import RunManager
from kars.research import baselines
from kars.research.dynamics import PointMassModel
from kars.storage import atomic_json, read_json, read_text_retry

FIXTURES = Path(__file__).parent / 'fixtures/astar_multipart'


@pytest.mark.parametrize('case', ['red_to_green_5', 'red_to_green_6', 'lead_braking_3'])
def test_astar_propagates_each_captured_intersection_part(case, monkeypatch):
    captured = json.loads((FIXTURES / (case + '.json')).read_text())
    fragment = from_wkt(captured['wkt'])
    graph = nx.DiGraph()
    graph.graph.update(root=0, horizon=2)
    graph.add_node(0, cell=SimpleNamespace(longitudinal=Point(0, 1), lateral=Point(-5, 0)))
    graph.add_node(1, cell=SimpleNamespace(longitudinal=box(-100, -10, 100, 10),
                                          lateral=fragment.envelope))
    graph.add_node(2, cell=SimpleNamespace(longitudinal=box(-100, -10, 100, 10),
                                          lateral=box(-100, -10, 100, 10)))
    graph.add_edge(0, 1, weight=1.)
    graph.add_edge(1, 2, weight=1.)
    original = baselines.advance_axis
    propagated = []

    def observed_intersection(geometry, *args):
        propagated.append(geometry)
        if len(propagated) == 2:
            # Replay the actual GEOS output captured at the native failure.
            return SimpleNamespace(intersection=lambda region: fragment)
        return original(geometry, *args)

    monkeypatch.setattr(baselines, 'advance_axis', observed_intersection)
    assert baselines.geometric_astar(graph, 2, PointMassModel(.1)) == [0, 1, 2]
    assert all(g.geom_type in ('Polygon', 'LineString', 'Point') for g in propagated)
    parts = baselines._axial_parts(fragment)
    assert [part.wkb for part in parts] == [part.wkb for part in fragment.geoms]
    # Convexification would fill missing states in these captured fragments.
    assert not fragment.equals(fragment.convex_hull)


def test_stop_reaps_only_the_owned_unresponsive_worker(tmp_path):
    manager = RunManager(tmp_path)
    run_id = 'blocked_worker'
    folder = tmp_path / run_id
    folder.mkdir()
    atomic_json(folder / 'status.json', {'state': 'starting', 'time': 0.})
    worker = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    unrelated = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    manager.processes[run_id] = worker
    try:
        start = time.monotonic()
        manager.command(run_id, 'stop')
        assert worker.poll() is not None
        assert time.monotonic() - start < 15
        assert unrelated.poll() is None
        status = read_json(folder / 'status.json')
        assert status['state'] == 'cancelled'
        assert status['end_reason'] == 'forced_stop'
        assert read_json(folder / 'stop.json')['reason'] == 'grace_timeout'
    finally:
        for process in (worker, unrelated):
            if process.poll() is None:
                process.kill()
            process.wait(timeout=5)


def test_cancel_before_first_ego_sample_saves_an_empty_cancelled_run(tmp_path):
    from kars.simulation import run_simulation
    control = tmp_path / 'control.json'
    atomic_json(control, {'action': 'stop'})
    folder = tmp_path / 'run'
    metrics = run_simulation('static', 'kars', seed=1, duration=1, output=folder,
                             control_file=control, make_plots=False)
    assert metrics['end_reason'] == 'cancelled'
    assert metrics['sample_count'] == 0
    assert metrics['average_speed'] is None
    assert metrics['arrived'] == 0
    assert pd.read_csv(folder / 'ego.csv').empty
    assert read_json(folder / 'status.json')['state'] == 'cancelled'
    assert read_json(folder / 'plans.json') == []


def test_stop_preserves_completion_when_worker_exits_at_the_grace_boundary(tmp_path, monkeypatch):
    manager = RunManager(tmp_path)
    folder = tmp_path / 'finished_at_deadline'
    folder.mkdir()
    atomic_json(folder / 'status.json', {'state': 'running'})

    class FinishingWorker:
        returncode = None

        def poll(self):
            return self.returncode

        def wait(self, timeout):
            self.returncode = 0
            atomic_json(folder / 'status.json', {'state': 'completed'})
            raise subprocess.TimeoutExpired('owned-worker', timeout)

    manager.processes[folder.name] = FinishingWorker()
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: pytest.fail('completed worker must not be killed'))
    manager.command(folder.name, 'stop')
    assert read_json(folder / 'status.json')['state'] == 'completed'
    assert read_json(folder / 'stop.json')['mode'] == 'graceful'


def test_recovered_pid_without_an_owned_handle_receives_only_a_cooperative_stop(tmp_path):
    manager = RunManager(tmp_path)
    folder = tmp_path / 'legacy_recovered'
    folder.mkdir()
    # The current test process is deliberately not an owned simulation worker.
    atomic_json(folder / 'launch.json', {'pid': os.getpid()})
    atomic_json(folder / 'status.json', {'state': 'running'})
    manager.command(folder.name, 'stop')
    assert read_json(folder / 'control.json')['action'] == 'stop'
    assert read_json(folder / 'stop.json')['reason'] == 'recovered_worker_has_no_owned_handle'
    assert read_json(folder / 'status.json')['state'] == 'running'


@pytest.mark.skipif(os.name != 'nt', reason='Windows path-length regression')
def test_atomic_json_handles_a_long_windows_temporary_name(tmp_path):
    folder = tmp_path / ('nested_' + 'x' * 150)
    Path('\\\\?\\' + str(folder.resolve())).mkdir(parents=True)
    path = folder / 'control.json'
    assert len(str(path.resolve())) + 37 >= 260
    atomic_json(path, {'action': 'stop'})
    assert json.loads(read_text_retry(path)) == {'action': 'stop'}
    assert not list(Path('\\\\?\\' + str(folder.resolve())).glob('*.tmp'))
