"""Евклидовы примитивы и вычисление графа зависимостей без доступа к интерфейсу."""

from __future__ import annotations

import math
from typing import Any

Point = list[float]
Geo = dict[str, Any]
EPS = 1e-8
HYPOTHETICAL = {
    'free',
    'mid',
    'bis',
    'perp',
    'pb',
    'parallel',
    'inc',
    'circ',
    'centroid',
    'orthocenter',
    'incenter',
    'circumcenter',
    'divide',
    'median',
    'altitude',
    'tangent',
}
POINT_TOOLS = {
    'given',
    'free',
    'intersection',
    'mid',
    'centroid',
    'orthocenter',
    'incenter',
    'circumcenter',
    'divide',
}


def add(a, b):
    return [a[0] + b[0], a[1] + b[1]]


def sub(a, b):
    return [a[0] - b[0], a[1] - b[1]]


def mul(a, k):
    return [a[0] * k, a[1] * k]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def norm(a):
    return math.hypot(*a)


def dist(a, b):
    return norm(sub(a, b))


def unit(a):
    return mul(a, 1 / norm(a))


def rot(a):
    return [-a[1], a[0]]


def point(p):
    return {'kind': 'point', 'p': p}


def line(a, b, kind='line'):
    return {'kind': kind, 'a': a, 'b': b} if dist(a, b) > EPS else None


def circle(c, r):
    return {'kind': 'circle', 'c': c, 'r': r} if r > EPS else None


def midpoint(a, b):
    return mul(add(a, b), 0.5)


def projection(p, a, b):
    v = sub(b, a)
    return add(a, mul(v, dot(sub(p, a), v) / dot(v, v)))


def incircle(a, b, c):
    x, y, z = dist(b, c), dist(c, a), dist(a, b)
    s = x + y + z
    area2 = abs(cross(sub(b, a), sub(c, a)))
    if s < EPS or area2 < EPS:
        return None
    return circle(mul(add(add(mul(a, x), mul(b, y)), mul(c, z)), 1 / s), area2 / s)


def circumcircle(a, b, c):
    u, v = sub(b, a), sub(c, a)
    d = 2 * cross(u, v)
    if abs(d) < EPS:
        return None
    x, y = dot(u, u), dot(v, v)
    o = add(a, [(x * v[1] - y * u[1]) / d, (u[0] * y - v[0] * x) / d])
    return circle(o, dist(o, a))


def intersections(a, b):
    """Порядок ветвей определяется ориентацией аргументов, а не экраном."""
    if a is None or b is None:
        return []
    if a['kind'] == 'circle' and b['kind'] != 'circle':
        return intersections(b, a)
    if a['kind'] == b['kind'] == 'circle':
        d = dist(a['c'], b['c'])
        if d < EPS:
            return []
        x = (a['r'] ** 2 - b['r'] ** 2 + d * d) / (2 * d)
        h2 = a['r'] ** 2 - x * x
        if h2 < -EPS * max(1, a['r'] ** 2):
            return []
        u = unit(sub(b['c'], a['c']))
        p = add(a['c'], mul(u, x))
        h = math.sqrt(max(0, h2))
        return [p] if h < EPS else [add(p, mul(rot(u), h)), sub(p, mul(rot(u), h))]
    if a['kind'] not in {'line', 'segment'}:
        return []
    d = sub(a['b'], a['a'])
    if b['kind'] == 'circle':
        t = dot(sub(b['c'], a['a']), d) / dot(d, d)
        foot = add(a['a'], mul(d, t))
        h2 = b['r'] ** 2 - dist(foot, b['c']) ** 2
        if h2 < -EPS * max(1, b['r'] ** 2):
            return []
        offset = math.sqrt(max(0, h2)) / norm(d)
        roots = [t] if offset < EPS else [t + offset, t - offset]
        # Сохраняем номер ветви, даже когда одна точка ушла за пределы отрезка.
        return [
            add(a['a'], mul(d, t)) if a['kind'] == 'line' or -EPS <= t <= 1 + EPS else None for t in roots
        ]
    if b['kind'] not in {'line', 'segment'}:
        return []
    e = sub(b['b'], b['a'])
    den = cross(d, e)
    if abs(den) <= EPS * norm(d) * norm(e):
        return []
    t, u = cross(sub(b['a'], a['a']), e) / den, cross(sub(b['a'], a['a']), d) / den
    if (a['kind'] == 'segment' and not -EPS <= t <= 1 + EPS) or (
        b['kind'] == 'segment' and not -EPS <= u <= 1 + EPS
    ):
        return []
    return [add(a['a'], mul(d, t))]


def calculate(node: Geo, inputs: list[Geo | None]) -> Geo | None:
    tool = node['tool']
    if tool in {'given', 'free'}:
        return point(node['xy'])
    if any(v is None for v in inputs):
        return None
    if tool == 'intersection':
        choices = intersections(*inputs)
        branch = node['branch']
        return point(choices[branch]) if branch < len(choices) and choices[branch] is not None else None
    if tool == 'tangent':
        a, omega = inputs
        p, o, r = a['p'], omega['c'], omega['r']
        v = sub(p, o)
        d2 = dot(v, v)
        if d2 < r * r - EPS or d2 < EPS:
            return None
        if abs(d2 - r * r) <= EPS * max(1, r * r):
            return line(p, add(p, rot(v))) if node['branch'] == 0 else None
        q = add(o, mul(v, r * r / d2))
        h = r * math.sqrt(max(0, d2 - r * r)) / d2
        t = add(q, mul(rot(v), h if node['branch'] == 0 else -h))
        return line(p, t)
    if tool in {'perp', 'parallel'}:
        a, b = inputs
        v = sub(b['b'], b['a'])
        return line(a['p'], add(a['p'], rot(v) if tool == 'perp' else v))
    p = [v['p'] for v in inputs]
    a, b = p[:2]
    if tool in {'line', 'segment'}:
        return line(a, b, tool)
    if tool == 'circle':
        return circle(a, dist(a, b))
    if tool == 'compass':
        return circle(a, dist(b, p[2]))
    if tool == 'polygon':
        return {'kind': 'polygon', 'p': p}
    if tool == 'mid':
        return point(midpoint(a, b))
    if tool == 'divide':
        return point(add(a, mul(sub(b, a), node['fraction'])))
    if tool == 'pb':
        m = midpoint(a, b)
        return line(m, add(m, rot(sub(b, a))))
    c = p[2]
    if tool == 'median':
        return line(a, midpoint(b, c), 'segment')
    if tool == 'altitude':
        foot = projection(a, b, c)
        return line(a, foot, 'segment')
    if tool == 'bis':
        return line(b, add(b, add(unit(sub(a, b)), unit(sub(c, b)))))
    if tool in {'inc', 'incenter'}:
        result = incircle(a, b, c)
        return point(result['c']) if result and tool == 'incenter' else result
    if tool in {'circ', 'circumcenter', 'orthocenter'}:
        result = circumcircle(a, b, c)
        if not result:
            return None
        if tool == 'circ':
            return result
        o = result['c']
        return point(sub(add(add(a, b), c), mul(o, 2)) if tool == 'orthocenter' else o)
    if tool == 'centroid':
        return point(mul(add(add(a, b), c), 1 / 3))
    return None


def resolve(nodes: list[Geo], configuration: list[Point] | None = None) -> dict[int, Geo | None]:
    result = {}
    for node in nodes:
        try:
            value = (
                point(configuration[node['id'] - 1])
                if configuration is not None and node['tool'] == 'given'
                else calculate(node, [result.get(i) for i in node['deps']])
            )
            if value and not finite(value):
                value = None
        except (ArithmeticError, KeyError, TypeError, ValueError, IndexError):
            value = None
        result[node['id']] = value
    return result


def finite(value):
    if isinstance(value, dict):
        return all(finite(v) for v in value.values())
    if isinstance(value, list):
        return all(finite(v) for v in value)
    return not isinstance(value, (int, float)) or math.isfinite(value) and abs(value) < 1e7


def matches(actual, expected, tolerance=1e-3):
    if not actual or not expected:
        return False
    ak, ek = actual['kind'], expected['kind']
    if ek == 'line' and ak == 'line':
        a, b = expected['a'], expected['b']
        v = unit(sub(b, a))
        return (
            abs(cross(sub(actual['a'], a), v)) < tolerance
            and abs(cross(unit(sub(actual['b'], actual['a'])), v)) < 1e-5
        )
    if ak != ek:
        return False
    if ek == 'point':
        return dist(actual['p'], expected['p']) < tolerance
    if ek == 'segment':
        return any(
            dist(actual['a'], expected[x]) < tolerance and dist(actual['b'], expected[y]) < tolerance
            for x, y in [('a', 'b'), ('b', 'a')]
        )
    if ek == 'circle':
        return dist(actual['c'], expected['c']) < tolerance and abs(actual['r'] - expected['r']) < tolerance
    if ek == 'polygon':
        p, q = actual['p'], expected['p']
        return len(p) == len(q) and any(
            all(dist(p[i], q[(start + direction * i) % len(q)]) < tolerance for i in range(len(p)))
            for start in range(len(q))
            for direction in (1, -1)
        )
    return False
