"""Семейство динамических геометрических построений Sirius Gate."""

from __future__ import annotations

import copy
import math

from app.task_support.answers import text
from app.task_support.family import FamilyCard, TaskFamily, Transition

from . import geometry as g
from .generator import generate, initial_nodes, make_node, objectives, valid_config

KEY = 'geometry_construction'
VERSION = 'geometry-construction-v1'
MAX_NODES = 300
MAX_HISTORY = 400


def candidates(private, config):
    nodes = private['nodes']
    visible = g.resolve(nodes, config)
    expected = objectives(private['variant'], private['ratio'], config)
    usable = [
        node['id']
        for node in nodes
        if not node['red'] and node['tool'] != 'given' and not node.get('given_shape')
    ]
    return [{i for i in usable if g.matches(visible[i], target)} for target in expected]


def current_config(private):
    return [node['xy'] for node in private['nodes'] if node['tool'] == 'given']


def check(private):
    scene = current_config(private)
    initial = candidates(private, scene)
    common = [set(v) for v in initial]
    for case in private['cases']:
        for ids, other in zip(common, candidates(private, case), strict=True):
            ids.intersection_update(other)
        if not any(common):
            break
    return [bool(ids) for ids in initial], [bool(ids) for ids in common]


def public_state(public, private, message):
    current, _ = check_current(private)
    return {
        **public,
        'nodes': private['nodes'],
        'checks': current,
        'message': message,
        'actions': private['actions'],
    }


def check_current(private):
    ids = candidates(private, current_config(private))
    return [bool(v) for v in ids], ids


def coordinates(parts):
    if len(parts) != 2:
        raise ValueError('Укажите две координаты.')
    xy = [float(v) for v in parts]
    if not all(math.isfinite(v) and abs(v) <= 10000 for v in xy):
        raise ValueError('Точка за пределами рабочей области.')
    return xy


def apply(op, private):
    parts = op.split(':')
    tool = parts.pop(0)
    nodes = private['nodes']
    by_id = {n['id']: n for n in nodes}
    resolved = g.resolve(nodes)
    if tool == 'move':
        if len(parts) != 3:
            raise ValueError('Выберите точку и новое положение.')
        n = by_id.get(int(parts[0]))
        xy = coordinates(parts[1:])
        if not n or n['tool'] not in {'given', 'free'}:
            raise ValueError('Можно перемещать только исходные и свободные точки.')
        previous = n['xy']
        n['xy'] = xy
        if n['tool'] == 'given' and not valid_config(current_config(private)):
            raise ValueError('Такое положение вырождает треугольник. Выберите другое.')
        return {'type': 'move', 'id': n['id'], 'xy': previous}
    if tool == 'clearhyp':
        if parts:
            raise ValueError('Некорректная команда.')
        removed = [n for n in nodes if n['red']]
        if not removed:
            raise ValueError('Нет гипотетических объектов.')
        private['nodes'] = [n for n in nodes if not n['red']]
        return {'type': 'restore', 'nodes': removed}
    if tool == 'free':
        if len(nodes) >= MAX_NODES:
            raise ValueError('Достигнут предел объектов.')
        return {'type': 'add', 'ids': [make_node(nodes, 'free', [], xy=coordinates(parts))]}
    branch = None
    extra = {}
    if tool == 'intersection' and len(parts) == 3:
        branch = int(parts.pop())
    if tool == 'divide':
        if len(parts) != 3:
            raise ValueError('Укажите концы и число частей.')
        n = int(parts.pop())
        if not 2 <= n <= 12:
            raise ValueError('Допустимо от 2 до 12 частей.')
        extra = {'n': n}
    arities = {
        'line': 2,
        'segment': 2,
        'circle': 2,
        'compass': 3,
        'intersection': 2,
        'mid': 2,
        'bis': 3,
        'perp': 2,
        'pb': 2,
        'parallel': 2,
        'inc': 3,
        'circ': 3,
        'centroid': 3,
        'orthocenter': 3,
        'incenter': 3,
        'circumcenter': 3,
        'divide': 2,
        'median': 3,
        'altitude': 3,
        'tangent': 2,
    }
    ids = [int(p) for p in parts]
    if tool == 'polygon':
        if not 3 <= len(ids) <= 16:
            raise ValueError('Выберите от 3 до 16 вершин.')
    elif tool not in arities or len(ids) != arities[tool]:
        raise ValueError('Инструмент или число объектов не распознаны.')
    if len(set(ids)) != len(ids) and not (tool == 'compass' and ids[1] != ids[2]):
        raise ValueError('Выберите различные объекты.')
    if any(i not in by_id or resolved[i] is None for i in ids):
        raise ValueError('Один из объектов отсутствует или вырожден.')
    kinds = [resolved[i]['kind'] for i in ids]
    if tool == 'intersection':
        if any(k not in {'line', 'segment', 'circle'} for k in kinds):
            raise ValueError('Выберите прямые, отрезки или окружности.')
    elif tool == 'tangent':
        if kinds != ['point', 'circle']:
            raise ValueError('Выберите точку и окружность.')
    elif tool in {'perp', 'parallel'}:
        if kinds[0] != 'point' or kinds[1] not in {'line', 'segment'}:
            raise ValueError('Выберите точку и прямую или отрезок.')
    elif any(k != 'point' for k in kinds):
        raise ValueError('Выберите точки.')
    specifications = []
    if tool == 'intersection':
        points = g.intersections(*(resolved[i] for i in ids))
        specifications = [
            (tool, ids, {'branch': k})
            for k, p in enumerate(points)
            if p is not None and (branch is None or branch == k)
        ]
    elif tool == 'tangent':
        specifications = [
            (tool, ids, {'branch': i})
            for i in range(2)
            if g.calculate({'tool': tool, 'branch': i}, [resolved[j] for j in ids]) is not None
        ]
    elif tool == 'divide':
        specifications = [(tool, ids, {'fraction': i / extra['n']}) for i in range(1, extra['n'])]
    else:
        specifications = [(tool, ids, {})]
        if tool == 'polygon':
            specifications.extend(
                ('segment', [first, ids[(k + 1) % len(ids)]], {}) for k, first in enumerate(ids)
            )
    if not specifications:
        raise ValueError('Нет допустимых пересечений.')
    if len(nodes) + len(specifications) > MAX_NODES:
        raise ValueError('Достигнут предел объектов.')
    added = []
    for name, deps, params in specifications:
        n = make_node(nodes, name, deps, **params)
        result = g.resolve(nodes)[n]
        if result is None:
            raise ValueError('Построение вырождено.')
        added.append(n)
    return {'type': 'add', 'ids': added}


def transition(action, payload, public, private):
    state = copy.deepcopy(private)
    message = 'Построение выполнено.'
    try:
        if action == 'reset':
            state['nodes'] = initial_nodes(state['initial'])
            state['history'] = []
            message = 'Чертёж возвращён в исходное состояние.'
        elif action == 'undo':
            if not state['history']:
                raise ValueError('Отменять пока нечего.')
            record = state['history'].pop()
            if record['type'] == 'move':
                next(n for n in state['nodes'] if n['id'] == record['id'])['xy'] = record['xy']
            elif record['type'] == 'add':
                state['nodes'] = [n for n in state['nodes'] if n['id'] not in record['ids']]
            elif record['type'] == 'restore':
                state['nodes'] = sorted([*state['nodes'], *record['nodes']], key=lambda n: n['id'])
            message = 'Последнее действие отменено.'
        else:
            op = payload.get('op_id')
            if not isinstance(op, str) or len(op) > 80:
                raise ValueError('Некорректная команда построения.')
            state['history'].append(apply(op, state))
            state['history'] = state['history'][-MAX_HISTORY:]
            state['actions'] += 1
            if op.startswith('move:'):
                message = 'Конфигурация изменена; зависимые объекты пересчитаны.'
            elif op == 'clearhyp':
                message = 'Гипотетические объекты удалены.'
        return Transition(
            public_state(public, state, message),
            state,
            True,
            'ok',
            message,
            normalized_input=str(payload.get('op_id', action)),
        )
    except (ValueError, TypeError, KeyError, ArithmeticError, IndexError) as error:
        message = str(error) if isinstance(error, ValueError) else 'Некорректное геометрическое действие.'
        return Transition({**public, 'message': message}, private, False, 'invalid_geometry_action', message)


def evaluate(answer, private):
    valid = text(answer) in {'done', 'готово', 'готов'}
    current, robust = check(private) if valid else ([], [])
    correct = bool(valid and robust and all(robust))
    if not valid:
        feedback = 'Используйте кнопку проверки или ответ done.'
    elif correct:
        feedback = 'Решение принято: все условия сохраняются на контрольных конфигурациях.'
    elif current and all(current):
        feedback = 'Все условия выполнены на этом чертеже, но построение неустойчиво на других конфигурациях.'
    else:
        feedback = 'Не все условия выполнены основными построениями. Красные объекты не засчитываются.'
    return {
        'correct': correct,
        'accepted': correct,
        'should_finalize': correct,
        'reason': 'geometry_verified' if correct else 'geometry_incomplete',
        'feedback': feedback,
        'current_checks': current,
        'robust_checks': robust,
        'actual_length': private['actions'],
        'continuous_score': 1.0 if correct else 0.0,
    }


def _action(action):
    return lambda payload, public, private: transition(action, payload, public, private)


def ai_context(public):
    values = g.resolve(public['nodes'])

    def round_geometry(value):
        if isinstance(value, float):
            return round(value, 3)
        if isinstance(value, list):
            return [round_geometry(v) for v in value]
        if isinstance(value, dict):
            return {k: round_geometry(v) for k, v in value.items()}
        return value

    return {
        'conditions': public['requirements'],
        'checks': public['checks'],
        'guidance': 'Красные объекты и их потомки — гипотетические, не засчитываются. Предлагай идеи, вопросы и контрпримеры; не начинай с полной последовательности построений.',
        'object_fields': ['id', 'name', 'tool', 'dependencies', 'hypothetical', 'geometry'],
        'objects': [
            [
                node['id'],
                node.get('name'),
                node['tool'],
                node['deps'],
                node['red'],
                round_geometry(values[node['id']]),
            ]
            for node in public['nodes']
        ],
    }


FAMILY = TaskFamily(
    key=KEY,
    version=VERSION,
    card=FamilyCard(
        title='Динамическая геометрия',
        description='Построения циркулем и линейкой: подобие, площади, окружности и касательные. Исследуйте гипотезы и перемещайте вершины.',
        weight=8,
        skin='geometry_construction',
    ),
    generate=generate,
    evaluate=evaluate,
    actions={name: _action(name) for name in ('apply_op', 'undo', 'reset')},
    aliases=('geometry_lab',),
    reference_answer=lambda private: (
        'Воспроизведите эталонные элементарные построения и отправьте done.',
        [*['/op ' + cmd for cmd in private['reference']], 'done'],
    ),
    debug_details=lambda private: [
        f'Шаблон: {private["variant"]}',
        f'Отношение: {private["ratio"]}',
        f'Контрольных конфигураций: {len(private["cases"])}',
        f'Эталонных операций: {len(private["reference"])}',
    ],
    ai_context=ai_context,
    tracks_first_action=True,
)
