"""Параметрические композиции построений и скрытые эталоны."""

from __future__ import annotations

import math
import random

from . import geometry as g

VARIANTS = {
    1: ('division_perpendicular', 'division_circle', 'equal_parts_parallel'),
    2: ('similar_incircle', 'similar_circumcircle', 'median_center_circle'),
    3: ('area_square', 'area_circumcircle_tangent', 'area_incircle_parallel'),
    4: ('area_external_tangents', 'area_incircle_tangent'),
    5: ('double_circle_far', 'double_circle_near', 'nested_area_tangency'),
}


def name(index):
    return chr(65 + index % 26) + (str(index // 26) if index >= 26 else '')


def initial_nodes(config):
    return [
        *[
            {'id': i + 1, 'tool': 'given', 'deps': [], 'xy': p, 'name': name(i), 'red': False}
            for i, p in enumerate(config)
        ],
        {'id': 4, 'tool': 'polygon', 'deps': [1, 2, 3], 'name': 'ABC', 'red': False, 'given_shape': True},
        *[
            {
                'id': i + 5,
                'tool': 'segment',
                'deps': list(pair),
                'name': name(pair[0] - 1) + name(pair[1] - 1),
                'red': False,
                'given_shape': True,
            }
            for i, pair in enumerate(((1, 2), (2, 3), (3, 1)))
        ],
    ]


def make_node(nodes, tool, deps, **extra):
    used = {n.get('name') for n in nodes}
    index = next(i for i in range(1000) if name(i) not in used)
    identifier = max((n['id'] for n in nodes), default=0) + 1
    by_id = {n['id']: n for n in nodes}
    red = tool in g.HYPOTHETICAL or any(by_id[i]['red'] for i in deps)
    node = {'id': identifier, 'tool': tool, 'deps': deps, 'red': red, **extra}
    if tool in g.POINT_TOOLS:
        node['name'] = name(index)
    elif tool == 'polygon':
        node['name'] = ''.join(by_id[i]['name'] for i in deps)
    nodes.append(node)
    return identifier


def configuration(rng):
    # Острые и умеренно тупые треугольники, различающиеся масштабом и формой.
    a = [rng.randint(385, 525), rng.randint(55, 120)]
    b = [rng.randint(150, 265), rng.randint(340, 450)]
    c = [rng.randint(620, 735), rng.randint(340, 450)]
    return [a, b, c]


def valid_config(config):
    a, b, c = config
    if not all(g.finite(p) for p in config):
        return False
    lengths = [g.dist(a, b), g.dist(b, c), g.dist(c, a)]
    area2 = g.cross(g.sub(b, a), g.sub(c, a))
    return min(lengths) > 30 and area2 < -0.10 * max(lengths) ** 2


def tangents(p, omega):
    o, r = omega['c'], omega['r']
    v = g.sub(p, o)
    t = r * r / g.dot(v, v)
    h = r * math.sqrt(max(0, g.dot(v, v) - r * r)) / g.dot(v, v)
    q = g.add(o, g.mul(v, t))
    return [g.line(p, g.add(q, g.mul(g.rot(v), h))), g.line(p, g.sub(q, g.mul(g.rot(v), h)))]


def objectives(variant, ratio, config):
    """Независимая аналитическая проверка свойств, не сравнение шагов с эталоном."""
    a, b, c = config
    m, n = ratio
    if variant == 'equal_parts_parallel':
        pts = [g.add(a, g.mul(g.sub(b, a), i / n)) for i in range(1, n)]
        return [*[g.point(p) for p in pts], g.line(pts[0], g.add(pts[0], g.sub(c, b)))]
    if variant == 'median_center_circle':
        u, v = g.midpoint(b, c), g.midpoint(a, c)
        center = g.mul(g.add(g.add(a, b), c), 1 / 3)
        return [
            g.line(a, u, 'segment'),
            g.line(b, v, 'segment'),
            g.circle(center, g.dist(center, u)),
            g.line(center, g.add(center, g.sub(c, b))),
        ]
    if variant == 'nested_area_tangency':
        k, factor_large = math.sqrt(m / n), math.sqrt((m + 1) / n)
        d, e = g.add(a, g.mul(g.sub(b, a), k)), g.add(a, g.mul(g.sub(c, a), k))
        f, h = g.add(a, g.mul(g.sub(b, a), factor_large)), g.add(a, g.mul(g.sub(c, a), factor_large))
        omega = g.incircle(a, d, e)
        tangent = next(t for t in tangents(b, omega) if not g.matches(t, g.line(a, b)))
        return [{'kind': 'polygon', 'p': [a, d, e]}, {'kind': 'polygon', 'p': [a, f, h]}, omega, tangent]
    if variant.startswith('division'):
        d = g.add(a, g.mul(g.sub(b, a), m / n))
        return [
            g.point(d),
            g.line(d, g.add(d, g.rot(g.sub(b, a))))
            if variant.endswith('perpendicular')
            else g.circle(d, g.dist(d, c)),
        ]
    if variant == 'area_square':
        v = g.unit(g.sub(b, a))
        w = g.rot(v)
        if g.dot(w, g.sub(c, a)) < 0:
            w = g.mul(w, -1)
        s = math.sqrt(abs(g.cross(g.sub(b, a), g.sub(c, a))) / 2)
        d = g.add(a, g.mul(v, s))
        f = g.add(a, g.mul(w, s))
        e = g.add(d, g.mul(w, s))
        return [{'kind': 'polygon', 'p': [a, d, e, f]}]
    k = m / n if variant.startswith('similar') else math.sqrt(m / n)
    d = g.add(a, g.mul(g.sub(b, a), k))
    e = g.add(a, g.mul(g.sub(c, a), k))
    triangle = {'kind': 'polygon', 'p': [a, d, e]}
    circum = 'circumcircle' in variant or variant == 'area_external_tangents'
    omega = g.circumcircle(a, d, e) if circum else g.incircle(a, d, e)
    result = [triangle, omega]
    if variant.startswith('similar'):
        return result
    o, r = omega['c'], omega['r']
    if variant == 'area_circumcircle_tangent':
        result.append(g.line(e, g.add(e, g.rot(g.sub(e, o)))))
    elif variant == 'area_incircle_parallel':
        t = g.projection(o, d, e)
        u = g.sub(g.mul(o, 2), t)
        result.append(g.line(u, g.add(u, g.sub(e, d))))
    elif variant == 'area_external_tangents':
        result.extend(tangents(b, omega))
    elif variant == 'area_incircle_tangent':
        baseline = g.line(a, b)
        result.append(next(t for t in tangents(b, omega) if not g.matches(t, baseline)))
    elif variant.startswith('double_circle'):
        u = g.unit(g.sub(o, a))
        length = g.dist(o, a)
        far = variant.endswith('far')
        scale = (length + r) / (length - r) if far else (length - r) / (length + r)
        o2 = g.add(a, g.mul(g.sub(o, a), scale))
        t = g.add(o, g.mul(u, r if far else -r))
        result.extend([g.circle(o2, r * scale), g.line(t, g.add(t, g.rot(u)))])
    return result


def description(variant, ratio):
    m, n = ratio
    if variant == 'equal_parts_parallel':
        return (
            f'Дан треугольник ABC. Разделите AB на {n} равных частей. Через ближайшую к A точку деления проведите прямую, параллельную BC.',
            [*[f'Точка деления {i}/{n}' for i in range(1, n)], 'Параллельная BC'],
        )
    if variant == 'median_center_circle':
        return (
            'Дан треугольник ABC. Постройте медианы AA₁ и BB₁ (A₁ на BC, B₁ на AC). Обозначьте их пересечение G. Постройте окружность с центром G через A₁ и прямую через G, параллельную BC.',
            ['Медиана из A', 'Медиана из B', 'Окружность с центром G', 'Параллельная BC'],
        )
    if variant == 'nested_area_tangency':
        return (
            f'Дан треугольник ABC. Постройте два вложенных треугольника ADE и AFG: D,F на AB, E,G на AC и DE ∥ FG ∥ BC. Три части исходного треугольника от вершины A к основанию BC должны иметь площади в отношении {m}:1:{n - m - 1}. Впишите окружность в меньший треугольник и проведите к ней касательную из B, отличную от AB.',
            [
                'Меньший подобный треугольник',
                'Больший подобный треугольник',
                'Вписанная окружность',
                'Касательная из B',
            ],
        )
    if variant.startswith('division'):
        text = f'Дан треугольник ABC. Постройте точку D на AB так, чтобы AD:DB = {m}:{n - m}. '
        if variant.endswith('perpendicular'):
            return text + 'Проведите через D прямую, перпендикулярную AB.', [
                'Деление отрезка',
                'Перпендикуляр через D',
            ]
        return text + 'Постройте окружность с центром D, проходящую через C.', [
            'Деление отрезка',
            'Окружность через C',
        ]
    if variant == 'area_square':
        return (
            'Дан треугольник ABC. Постройте равновеликий квадрат ADEF. D лежит на луче AB, F — по ту же сторону от AB, что и C.',
            ['Равновеликий квадрат'],
        )
    text = 'Дан треугольник ABC. Постройте треугольник ADE: D на стороне AB, E на стороне AC, DE ∥ BC. '
    text += f'AD:AB = {m}:{n}. ' if variant.startswith('similar') else f'S(ADE):S(ABC) = {m}:{n}. '
    circum = 'circumcircle' in variant or variant == 'area_external_tangents'
    text += 'Постройте описанную окружность ADE.' if circum else 'Впишите в ADE окружность ω₁.'
    labels = [
        'Подобный треугольник с заданным отношением',
        'Описанная окружность' if circum else 'Вписанная окружность',
    ]
    if variant == 'area_circumcircle_tangent':
        text += ' Проведите к ней касательную в точке E.'
        labels += ['Касательная в E']
    elif variant == 'area_incircle_parallel':
        text += ' Проведите касательную к ω₁, параллельную DE и отличную от DE.'
        labels += ['Параллельная касательная']
    elif variant == 'area_external_tangents':
        text += ' Проведите обе касательные из B к описанной окружности.'
        labels += ['Первая касательная из B', 'Вторая касательная из B']
    elif variant == 'area_incircle_tangent':
        text += ' Проведите касательную к ω₁ из B, отличную от AB.'
        labels += ['Касательная из B']
    elif variant.startswith('double_circle'):
        direction = 'дальше от A' if variant.endswith('far') else 'ближе к A'
        text += f' Постройте окружность ω₂, касающуюся лучей AB и AC и внешним образом ω₁; её центр расположен {direction}, чем центр ω₁. Проведите общую касательную в точке соприкосновения.'
        labels += ['Вторая касающаяся окружность', 'Общая касательная']
    return text, labels


class Reference:
    """Компиляция эталона в те же элементарные команды, что доступны ученику."""

    def __init__(self, config):
        self.nodes = initial_nodes(config)
        self.values = g.resolve(self.nodes)
        self.commands = []

    def op(self, tool, *ids, **extra):
        i = make_node(self.nodes, tool, list(ids), **extra)
        self.values[i] = g.calculate(self.nodes[-1], [self.values[j] for j in ids])
        if not self.values[i] or not g.finite(self.values[i]):
            raise ValueError(f'Некорректный эталонный шаг {tool}')
        suffix = [str(extra['branch'])] if tool == 'intersection' else []
        self.commands.append(':'.join([tool, *map(str, ids), *suffix]))
        if tool == 'polygon':
            for k, first in enumerate(ids):
                edge = make_node(self.nodes, 'segment', [first, ids[(k + 1) % len(ids)]])
                self.values[edge] = g.calculate(
                    self.nodes[-1], [self.values[first], self.values[ids[(k + 1) % len(ids)]]]
                )
        return i

    def p(self, i):
        return self.values[i]['p']

    def choose(self, i, j, target=None):
        points = g.intersections(self.values[i], self.values[j])
        choices = [k for k, p in enumerate(points) if p is not None]
        if not choices:
            raise ValueError('Нет пересечения')
        k = choices[0] if target is None else min(choices, key=lambda k: g.dist(points[k], target))
        return self.op('intersection', i, j, branch=k)

    def two(self, i, j):
        return self.op('intersection', i, j, branch=0), self.op('intersection', i, j, branch=1)

    def pb(self, a, b):
        u = self.op('circle', a, b)
        v = self.op('circle', b, a)
        x, y = self.two(u, v)
        return self.op('line', x, y)

    def mid(self, a, b):
        return self.choose(self.pb(a, b), self.op('line', a, b))

    def perp(self, p, a, b):
        baseline = self.op('line', a, b)
        q = max((a, b), key=lambda i: g.dist(self.p(p), self.p(i)))
        circle = self.op('circle', p, q)
        x, y = self.two(baseline, circle)
        return self.pb(x, y)

    def parallel(self, p, a, b):
        target = g.add(self.p(p), g.sub(self.p(b), self.p(a)))
        u = self.op('compass', p, a, b)
        v = self.op('compass', b, a, p)
        q = self.choose(u, v, target)
        return self.op('line', p, q)

    def divide(self, a, b, c, m, n):
        if 2 * m == n:
            return self.mid(a, b)
        baseline = self.op('line', a, c)
        marks = [a, c]
        for k in range(2, n + 1):
            target = g.add(self.p(a), g.mul(g.sub(self.p(c), self.p(a)), k))
            circle = self.op('compass', marks[-1], a, c)
            marks.append(self.choose(baseline, circle, target))
        parallel = self.parallel(marks[m], marks[n], b)
        return self.choose(parallel, self.op('line', a, b))

    def similar(self, a, b, c, m, n, area):
        d = self.divide(a, b, c, m, n)
        if area:
            baseline = self.op('line', a, b)
            middle = self.mid(a, b)
            semi = self.op('circle', middle, a)
            q = self.choose(self.perp(d, a, b), semi)
            target = g.add(self.p(a), g.mul(g.sub(self.p(b), self.p(a)), math.sqrt(m / n)))
            d = self.choose(baseline, self.op('circle', a, q), target)
        e = self.choose(self.parallel(d, b, c), self.op('line', a, c))
        return d, e, self.op('polygon', a, d, e)

    def bis(self, a, b, c):
        baseline = self.op('line', a, c)
        circle = self.op('circle', a, b)
        target = g.add(self.p(a), g.mul(g.unit(g.sub(self.p(c), self.p(a))), g.dist(self.p(a), self.p(b))))
        t = self.choose(baseline, circle, target)
        u = self.op('circle', b, a)
        v = self.op('circle', t, a)
        pts = g.intersections(self.values[u], self.values[v])
        target = max(pts, key=lambda p: g.dist(p, self.p(a)))
        return self.op('line', a, self.choose(u, v, target))

    def inc(self, a, b, c):
        bis = self.bis(a, b, c)
        o = self.choose(bis, self.bis(b, a, c))
        t = self.choose(self.perp(o, b, c), self.op('line', b, c))
        return o, t, self.op('circle', o, t), bis

    def circ(self, a, b, c):
        o = self.choose(self.pb(a, b), self.pb(b, c))
        return o, self.op('circle', o, a)

    def external_tangents(self, p, o, omega):
        mid = self.mid(p, o)
        aux = self.op('circle', mid, p)
        x, y = self.two(aux, omega)
        return [self.op('line', p, x), self.op('line', p, y)]

    def square(self, a, b, c):
        baseline = self.op('line', a, b)
        h = self.choose(self.perp(c, a, b), baseline)
        half = self.mid(c, h)
        semi_end = self.choose(
            baseline,
            self.op('compass', b, c, half),
            g.add(self.p(b), g.mul(g.unit(g.sub(self.p(b), self.p(a))), g.dist(self.p(c), self.p(half)))),
        )
        mid = self.mid(a, semi_end)
        semi = self.op('circle', mid, a)
        q = self.choose(self.perp(b, a, semi_end), semi)
        side = g.dist(self.p(b), self.p(q))
        v = g.unit(g.sub(self.p(b), self.p(a)))
        w = g.rot(v)
        if g.dot(w, g.sub(self.p(c), self.p(a))) < 0:
            w = g.mul(w, -1)
        d = self.choose(baseline, self.op('compass', a, b, q), g.add(self.p(a), g.mul(v, side)))
        f = self.choose(self.perp(a, a, b), self.op('circle', a, d), g.add(self.p(a), g.mul(w, side)))
        e = self.choose(self.parallel(f, a, b), self.perp(d, a, b))
        return self.op('polygon', a, d, e, f)

    def build(self, variant, ratio):
        a, b, c = 1, 2, 3
        m, n = ratio
        if variant == 'equal_parts_parallel':
            points = [self.divide(a, b, c, i, n) for i in range(1, n)]
            return [*points, self.parallel(points[0], b, c)]
        if variant == 'median_center_circle':
            u, v = self.mid(b, c), self.mid(a, c)
            med1, med2 = self.op('segment', a, u), self.op('segment', b, v)
            center = self.choose(med1, med2)
            return [med1, med2, self.op('circle', center, u), self.parallel(center, b, c)]
        if variant == 'nested_area_tangency':
            d, e, small = self.similar(a, b, c, m, n, True)
            _, _, large = self.similar(a, b, c, m + 1, n, True)
            o, _, omega, _ = self.inc(a, d, e)
            baseline = g.line(self.p(a), self.p(b))
            tangent = next(
                i for i in self.external_tangents(b, o, omega) if not g.matches(self.values[i], baseline)
            )
            return [small, large, omega, tangent]
        if variant.startswith('division'):
            d = self.divide(a, b, c, m, n)
            return [d, self.perp(d, a, b) if variant.endswith('perpendicular') else self.op('circle', d, c)]
        if variant == 'area_square':
            return [self.square(a, b, c)]
        d, e, triangle = self.similar(a, b, c, m, n, not variant.startswith('similar'))
        if 'circumcircle' in variant or variant == 'area_external_tangents':
            o, omega = self.circ(a, d, e)
        else:
            o, t, omega, bis = self.inc(a, d, e)
        result = [triangle, omega]
        if variant == 'area_circumcircle_tangent':
            result.append(self.perp(e, e, o))
        elif variant == 'area_incircle_parallel':
            u = self.choose(self.op('line', o, t), omega, g.sub(g.mul(self.p(o), 2), self.p(t)))
            result.append(self.parallel(u, d, e))
        elif variant == 'area_external_tangents':
            candidates = self.external_tangents(b, o, omega)
            expected = objectives(variant, ratio, [self.p(i) for i in (a, b, c)])[2:]
            result.extend(next(i for i in candidates if g.matches(self.values[i], v)) for v in expected)
        elif variant == 'area_incircle_tangent':
            candidates = self.external_tangents(b, o, omega)
            baseline = g.line(self.p(a), self.p(b))
            result.append(next(i for i in candidates if not g.matches(self.values[i], baseline)))
        elif variant.startswith('double_circle'):
            far = variant.endswith('far')
            u = g.unit(g.sub(self.p(o), self.p(a)))
            r = self.values[omega]['r']
            near = self.choose(bis, omega, g.sub(self.p(o), g.mul(u, r)))
            farpoint = self.choose(bis, omega, g.add(self.p(o), g.mul(u, r)))
            source, dest = (near, farpoint) if far else (farpoint, near)
            # Гомотетия с центром A: точка касания на AB переносится параллельной прямой.
            foot = self.choose(self.perp(o, a, b), self.op('line', a, b))
            foot2 = self.choose(self.parallel(dest, source, foot), self.op('line', a, b))
            o2 = self.choose(self.perp(foot2, a, b), bis)
            result.extend([self.op('circle', o2, foot2), self.perp(dest, a, o)])
        return result


def generate(seed, difficulty, context):
    if difficulty not in VARIANTS:
        raise ValueError('Сложность от 1 до 5')
    rng = random.Random(seed)
    variant = rng.choice(VARIANTS[difficulty])
    ratio = rng.choice([(1, 2), (2, 3), (2, 5), (3, 5), (3, 7), (4, 7)])
    if variant.startswith('double_circle') or variant == 'nested_area_tangency':
        ratio = rng.choice([(2, 5), (3, 7), (4, 7)])
    if variant == 'equal_parts_parallel':
        ratio = (1, rng.choice([3, 4, 5]))
    for _ in range(80):
        config = configuration(rng)
        try:
            ref = Reference(config)
            targets = ref.build(variant, ratio)
            cases = [config]
            expected = objectives(variant, ratio, config)
            if not all(g.matches(ref.values[i], v) for i, v in zip(targets, expected, strict=True)):
                continue
            for _ in range(120):
                case = configuration(rng)
                resolved = g.resolve(ref.nodes, case)
                if all(
                    g.matches(resolved[i], v)
                    for i, v in zip(targets, objectives(variant, ratio, case), strict=True)
                ):
                    cases.append(case)
                if len(cases) >= 13:
                    break
            if len(cases) < 13:
                continue
        except (ValueError, ArithmeticError, StopIteration, TypeError, IndexError):
            continue
        prompt, labels = description(variant, ratio)
        nodes = initial_nodes(config)
        private = {
            'variant': variant,
            'ratio': list(ratio),
            'difficulty': difficulty,
            'initial': config,
            'nodes': nodes,
            'cases': cases,
            'reference': ref.commands,
            'history': [],
            'actions': 0,
            'labels': labels,
        }
        public = {
            'kind': 'geometry_construction',
            'family': 'geometry_construction',
            'difficulty': difficulty,
            'variant': variant,
            'prompt': prompt,
            'response_hint': 'Постройте фигуры и нажмите «Проверить решение».',
            'nodes': nodes,
            'requirements': labels,
            'checks': [False] * len(labels),
            'message': 'Выберите инструмент и начните построение.',
        }
        return public, private
    raise ValueError('Не удалось создать проверенный геометрический вариант')
