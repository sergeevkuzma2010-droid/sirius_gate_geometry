from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.tasks.geometry_construction import FAMILY, check
from app.tasks.geometry_construction.generator import VARIANTS, objectives
from app.tasks.geometry_construction.geometry import resolve


def op(public, private, command):
    transition = FAMILY.actions['apply_op']({'client_action_id': command, 'op_id': command}, public, private)
    assert transition.accepted, (command, transition.message)
    return transition.public_state, transition.private_state


@pytest.mark.parametrize('level', range(1, 6))
def test_seeded_generation_and_reference(level):
    variants = set()
    for seed in range(12):
        public, private = FAMILY.generate(seed, level, {})
        assert (public, private) == FAMILY.generate(seed, level, {})
        assert not {'reference', 'cases', 'history', 'ratio'} & public.keys()
        assert len(private['cases']) == 13
        variants.add(private['variant'])
        for command in private['reference']:
            public, private = op(public, private, command)
        assert all(public['checks'])
        assert FAMILY.evaluate('done', private)['correct']
        assert check(private) == ([True] * len(public['checks']), [True] * len(public['checks']))
    assert variants == set(VARIANTS[level])


def test_red_dependencies_and_free_point_cannot_satisfy_answer():
    public, private = FAMILY.generate(1, 1, {})
    target = objectives(private['variant'], private['ratio'], private['initial'])[0]['p']
    public, private = op(public, private, f'free:{target[0]}:{target[1]}')
    free = private['nodes'][-1]['id']
    public, private = op(public, private, 'mid:1:2')
    mid = private['nodes'][-1]['id']
    public, private = op(public, private, f'line:{mid}:3')
    assert private['nodes'][-1]['red']
    public, private = op(public, private, f'circle:{free}:3')
    assert private['nodes'][-1]['red']
    assert not FAMILY.evaluate('done', private)['correct']
    public, private = op(public, private, 'clearhyp')
    assert not any(n['red'] for n in private['nodes'])
    restored = FAMILY.actions['undo']({}, public, private)
    assert restored.accepted and any(n['red'] for n in restored.private_state['nodes'])


def test_dynamic_polygon_and_invalid_actions():
    public, private = FAMILY.generate(0, 3, {})
    public, private = op(public, private, 'mid:1:2')
    d = private['nodes'][-1]['id']
    public, private = op(public, private, f'polygon:1:{d}:3')
    assert private['nodes'][-4]['red']
    assert all(n['red'] for n in private['nodes'][-3:] if d in n['deps'])
    before = resolve(private['nodes'])[d]
    public, private = op(public, private, 'free:420:80')
    free = private['nodes'][-1]['id']
    public, private = op(public, private, f'mid:1:{free}')
    dependent = private['nodes'][-1]['id']
    old_dependent = resolve(private['nodes'])[dependent]
    public, private = op(public, private, f'move:{free}:430:90')
    assert resolve(private['nodes'])[dependent] != old_dependent
    assert resolve(private['nodes'])[d] == before
    restored = FAMILY.actions['undo']({}, public, private)
    assert restored.accepted
    assert resolve(restored.private_state['nodes'])[dependent] == old_dependent
    assert not FAMILY.actions['apply_op']({'op_id': 'line:999:1'}, public, private).accepted
    assert not FAMILY.actions['apply_op']({'op_id': 'free:nan:3'}, public, private).accepted
    b = private['nodes'][1]['xy']
    assert not FAMILY.actions['apply_op']({'op_id': f'move:1:{b[0]}:{b[1]}'}, public, private).accepted
    reset = FAMILY.actions['reset']({}, public, private)
    assert reset.accepted and len(reset.private_state['nodes']) == 7


@pytest.mark.parametrize('level', range(1, 6))
def test_given_figure_is_immutable(level):
    public, private = FAMILY.generate(1, level, {})
    initial = [n['xy'][:] for n in private['nodes'] if n['tool'] == 'given']
    for node in private['nodes']:
        if node['tool'] != 'given' and not node.get('given_shape'):
            continue
        x, y = node.get('xy', initial[0])
        rejected = FAMILY.actions['apply_op'](
            {'op_id': f'move:{node["id"]}:{x + 20}:{y + 20}'}, public, private
        )
        assert not rejected.accepted
        assert 'закреплена' in rejected.message
        assert rejected.private_state == private
        assert [n['xy'] for n in private['nodes'] if n['tool'] == 'given'] == initial


def test_sandbox_contract(tmp_path):
    settings = Settings(
        database_url=f'sqlite:///{tmp_path / "geometry.db"}',
        organizer_code='ORBIT-ADMIN',
        security_secret='test-token-secret-that-is-long',
        code_hmac_secret='test-code-secret-that-is-different',
    )
    with TestClient(create_app(settings)) as client:
        token = client.post('/api/v1/access/redeem', json={'code': 'ORBIT-ADMIN'}).json()['access_token']
        headers = {'Authorization': f'Bearer {token}'}
        response = client.post(
            '/api/v1/sandbox/tasks', headers=headers, json={'family': FAMILY.key, 'difficulty': 5, 'seed': 1}
        )
        assert response.status_code == 200
        task = response.json()
        assert task['public_state']['kind'] == FAMILY.key
        assert 'reference' not in task['public_state']
        result = client.post(
            '/api/v1/sandbox/interactions',
            headers=headers,
            json={
                'family': FAMILY.key,
                'action_type': 'apply_op',
                'op_id': 'mid:1:2',
                'state': task['state'],
            },
        )
        assert result.status_code == 200
        step = result.json()
        assert step['accepted'] and step['public_state']['nodes'][-1]['red']
        assert json.loads(step['state'])['private_state']['nodes'][-1]['red']
        answer = client.post(
            '/api/v1/sandbox/answers',
            headers=headers,
            json={'family': FAMILY.key, 'answer': 'done', 'state': step['state']},
        )
        assert answer.status_code == 200 and not answer.json()['finalized']


def test_participant_persists_construction_and_logs_actions(tmp_path):
    from helpers import events, family, open_contest

    application, client, participant, attempt_id = open_contest(tmp_path, [family(FAMILY.key, 5)])
    with client:
        opened = client.get('/api/v1/participant/tasks/current', headers=participant).json()['task']
        assert opened['public_state']['kind'] == FAMILY.key
        assert not {'private_state', 'reference', 'cases'} & opened['public_state'].keys()
        url = f'/api/v1/participant/tasks/{opened["id"]}'
        response = client.post(
            url + '/interactions',
            headers=participant,
            json={'client_action_id': 'mid-1', 'action_type': 'apply_op', 'op_id': 'mid:1:2'},
        )
        assert response.status_code == 200
        assert response.json()['accepted']
        current = client.get('/api/v1/participant/tasks/current', headers=participant).json()['task']
        assert current['public_state']['nodes'][-1]['red']
        assert current['public_state']['nodes'][-1]['tool'] == 'mid'
        response = client.post(url + '/answer', headers=participant, json={'answer': 'done'})
        assert response.status_code == 200
        assert (
            client.get('/api/v1/participant/tasks/current', headers=participant).json()['task']['status']
            == 'active'
        )
    assert any(
        event.get('op_id') == 'mid:1:2'
        for event in events(application, attempt_id, 'task_interaction_submitted')
    )


def test_extended_hypothetical_tools():
    p, s = FAMILY.generate(1, 3, {})
    for cmd in ('median:1:2:3', 'altitude:2:1:3', 'divide:1:2:4', 'circ:1:2:3'):
        p, s = op(p, s, cmd)
        assert s['nodes'][-1]['red']
    circle = s['nodes'][-1]['id']
    p, s = op(p, s, f'tangent:1:{circle}')
    assert s['nodes'][-1]['red']
    assert resolve(s['nodes'])[s['nodes'][-1]['id']]['kind'] == 'line'
