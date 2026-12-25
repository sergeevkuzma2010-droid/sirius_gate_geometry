/** Pure display geometry. The server independently replays the construction. */
export type Point = [number, number];
export type Geo =
  | { kind: "point"; p: Point }
  | { kind: "line" | "segment"; a: Point; b: Point }
  | { kind: "circle"; c: Point; r: number }
  | { kind: "polygon"; p: Point[] };
export type GeoNode = {
  id: number;
  tool: string;
  deps: number[];
  red: boolean;
  name?: string;
  xy?: Point;
  branch?: number;
  fraction?: number;
  given_shape?: boolean;
};
const EPS = 1e-8;
export const add = (a: Point, b: Point): Point => [a[0] + b[0], a[1] + b[1]];
export const sub = (a: Point, b: Point): Point => [a[0] - b[0], a[1] - b[1]];
export const mul = (a: Point, k: number): Point => [a[0] * k, a[1] * k];
export const dot = (a: Point, b: Point) => a[0] * b[0] + a[1] * b[1];
export const cross = (a: Point, b: Point) => a[0] * b[1] - a[1] * b[0];
export const norm = (a: Point) => Math.hypot(...a);
export const dist = (a: Point, b: Point) => norm(sub(a, b));
export const unit = (a: Point) => mul(a, 1 / norm(a));
export const rot = (a: Point): Point => [-a[1], a[0]];
const mid = (a: Point, b: Point) => mul(add(a, b), 0.5);
const pt = (p: Point): Geo => ({ kind: "point", p });
const line = (
  a: Point,
  b: Point,
  kind: "line" | "segment" = "line",
): Geo | null => (dist(a, b) > EPS ? { kind, a, b } : null);
const circle = (c: Point, r: number): Geo | null =>
  r > EPS ? { kind: "circle", c, r } : null;
const isLinear = (g: Geo): g is Extract<Geo, { kind: "line" | "segment" }> =>
  g.kind === "line" || g.kind === "segment";
function intersection(a: Geo, b: Geo): (Point | null)[] {
  if (a.kind === "circle" && b.kind !== "circle") return intersection(b, a);
  if (a.kind === "circle" && b.kind === "circle") {
    const d = dist(a.c, b.c);
    if (d < EPS) return [];
    const x = (a.r * a.r - b.r * b.r + d * d) / (2 * d),
      h2 = a.r * a.r - x * x;
    if (h2 < -EPS * Math.max(1, a.r * a.r)) return [];
    const u = unit(sub(b.c, a.c)),
      p = add(a.c, mul(u, x)),
      h = Math.sqrt(Math.max(0, h2));
    return h < EPS ? [p] : [add(p, mul(rot(u), h)), sub(p, mul(rot(u), h))];
  }
  if (!isLinear(a)) return [];
  const d = sub(a.b, a.a);
  if (b.kind === "circle") {
    const t = dot(sub(b.c, a.a), d) / dot(d, d),
      foot = add(a.a, mul(d, t)),
      h2 = b.r * b.r - dist(foot, b.c) ** 2;
    if (h2 < -EPS * Math.max(1, b.r * b.r)) return [];
    const offset = Math.sqrt(Math.max(0, h2)) / norm(d),
      roots = offset < EPS ? [t] : [t + offset, t - offset];
    return roots.map((k) =>
      a.kind === "line" || (k >= -EPS && k <= 1 + EPS)
        ? add(a.a, mul(d, k))
        : null,
    );
  }
  if (!isLinear(b)) return [];
  const e = sub(b.b, b.a),
    den = cross(d, e);
  if (Math.abs(den) <= EPS * norm(d) * norm(e)) return [];
  const t = cross(sub(b.a, a.a), e) / den,
    u = cross(sub(b.a, a.a), d) / den;
  if (
    (a.kind === "segment" && (t < -EPS || t > 1 + EPS)) ||
    (b.kind === "segment" && (u < -EPS || u > 1 + EPS))
  )
    return [];
  return [add(a.a, mul(d, t))];
}
function calc(node: GeoNode, inputs: (Geo | null | undefined)[]): Geo | null {
  const t = node.tool;
  if (t === "given" || t === "free") return node.xy ? pt(node.xy) : null;
  if (inputs.some((v) => !v)) return null;
  const values = inputs as Geo[];
  if (t === "intersection") {
    const p = intersection(values[0], values[1])[node.branch ?? 0];
    return p ? pt(p) : null;
  }
  if (t === "tangent") {
    const [a, b] = values;
    if (a.kind !== "point" || b.kind !== "circle") return null;
    const p = a.p,
      v = sub(p, b.c),
      d2 = dot(v, v),
      r = b.r;
    if (d2 < r * r - EPS || d2 < EPS) return null;
    if (Math.abs(d2 - r * r) <= EPS * Math.max(1, r * r))
      return node.branch === 0 ? line(p, add(p, rot(v))) : null;
    const q = add(b.c, mul(v, (r * r) / d2)),
      h = (r * Math.sqrt(Math.max(0, d2 - r * r))) / d2;
    return line(p, add(q, mul(rot(v), node.branch === 0 ? h : -h)));
  }
  if (t === "perp" || t === "parallel") {
    const [a, b] = values;
    if (a.kind !== "point" || !isLinear(b)) return null;
    const v = sub(b.b, b.a);
    return line(a.p, add(a.p, t === "perp" ? rot(v) : v));
  }
  if (!values.every((v) => v.kind === "point")) return null;
  const points = values.map((v) => v.p),
    [a, b, c] = points;
  if (!a || !b) return null;
  switch (t) {
    case "line":
    case "segment":
      return line(a, b, t);
    case "circle":
      return circle(a, dist(a, b));
    case "compass":
      return c ? circle(a, dist(b, c)) : null;
    case "polygon":
      return { kind: "polygon", p: points };
    case "mid":
      return pt(mid(a, b));
    case "divide":
      return pt(add(a, mul(sub(b, a), node.fraction ?? 0)));
    case "pb": {
      const m = mid(a, b);
      return line(m, add(m, rot(sub(b, a))));
    }
  }
  if (!c) return null;
  if (t === "median") return line(a, mid(b, c), "segment");
  if (t === "altitude") {
    const v = sub(c, b);
    return line(a, add(b, mul(v, dot(sub(a, b), v) / dot(v, v))), "segment");
  }
  if (t === "bis")
    return line(b, add(b, add(unit(sub(a, b)), unit(sub(c, b)))));
  if (t === "centroid") return pt(mul(add(add(a, b), c), 1 / 3));
  if (t === "inc" || t === "incenter") {
    const x = dist(b, c),
      y = dist(c, a),
      z = dist(a, b),
      s = x + y + z,
      r = Math.abs(cross(sub(b, a), sub(c, a))) / s;
    if (!(r > EPS)) return null;
    const o = mul(add(add(mul(a, x), mul(b, y)), mul(c, z)), 1 / s);
    return t === "inc" ? circle(o, r) : pt(o);
  }
  if (t === "circ" || t === "circumcenter" || t === "orthocenter") {
    const u = sub(b, a),
      v = sub(c, a),
      d = 2 * cross(u, v);
    if (Math.abs(d) < EPS) return null;
    const x = dot(u, u),
      y = dot(v, v),
      o = add(a, [(x * v[1] - y * u[1]) / d, (u[0] * y - v[0] * x) / d]);
    return t === "circ"
      ? circle(o, dist(o, a))
      : pt(t === "orthocenter" ? sub(add(add(a, b), c), mul(o, 2)) : o);
  }
  return null;
}
function finite(value: unknown): boolean {
  if (typeof value === "number")
    return Number.isFinite(value) && Math.abs(value) < 1e7;
  if (value !== null && typeof value === "object")
    return Object.values(value).every(finite);
  return true;
}
export function resolveGeometry(
  nodes: GeoNode[],
  preview?: { id: number; xy: Point },
): Map<number, Geo | null> {
  const values = new Map<number, Geo | null>();
  for (const node of nodes) {
    const n = preview?.id === node.id ? { ...node, xy: preview.xy } : node;
    const geo = calc(
      n,
      n.deps.map((id) => values.get(id)),
    );
    values.set(n.id, finite(geo) ? geo : null);
  }
  return values;
}
export function hitDistance(p: Point, g: Geo): number {
  if (g.kind === "point") return dist(p, g.p);
  if (g.kind === "circle") return Math.abs(dist(p, g.c) - g.r);
  if (isLinear(g)) {
    const v = sub(g.b, g.a);
    let t = dot(sub(p, g.a), v) / dot(v, v);
    if (g.kind === "segment") t = Math.max(0, Math.min(1, t));
    return dist(p, add(g.a, mul(v, t)));
  }
  return Infinity;
}
