import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
} from "react";
import { invalidResponse } from "../api/errors";
import { isRecord, type UnknownRecord } from "../api/parsing";
import type { PublicStateBase, TaskKind, TaskSceneProps } from "./kind";
import {
  add,
  dist,
  hitDistance,
  mul,
  resolveGeometry,
  sub,
  unit,
  type Geo,
  type GeoNode,
  type Point,
} from "./geometryConstructionMath";
import "./geometryConstruction.css";

export type GeometryConstructionState = PublicStateBase & {
  kind: "geometry_construction";
  difficulty: number;
  variant: string;
  nodes: GeoNode[];
  requirements: string[];
  checks: boolean[];
  message: string;
  actions: number;
};
function parse(
  state: UnknownRecord,
  base: PublicStateBase,
): GeometryConstructionState {
  const { nodes, requirements, checks, difficulty, variant } = state;
  if (
    !Array.isArray(nodes) ||
    !Array.isArray(requirements) ||
    !requirements.every((v) => typeof v === "string") ||
    !Array.isArray(checks) ||
    checks.length !== requirements.length ||
    !checks.every((v) => typeof v === "boolean") ||
    typeof difficulty !== "number" ||
    typeof variant !== "string"
  )
    throw invalidResponse("Некорректная геометрическая сцена.", state);
  const parsed: GeoNode[] = nodes.map((n) => {
    if (
      !isRecord(n) ||
      typeof n.id !== "number" ||
      typeof n.tool !== "string" ||
      !Array.isArray(n.deps) ||
      !n.deps.every((x) => Number.isSafeInteger(x)) ||
      typeof n.red !== "boolean"
    )
      throw invalidResponse("Некорректный объект построения.", n);
    const xy = n.xy;
    if (
      xy !== undefined &&
      (!Array.isArray(xy) ||
        xy.length !== 2 ||
        !xy.every((v) => typeof v === "number" && Number.isFinite(v)))
    )
      throw invalidResponse("Некорректная точка.", n);
    return {
      id: n.id,
      tool: n.tool,
      deps: n.deps as number[],
      red: n.red,
      xy: xy as Point | undefined,
      name: typeof n.name === "string" ? n.name : undefined,
      branch: typeof n.branch === "number" ? n.branch : undefined,
      fraction: typeof n.fraction === "number" ? n.fraction : undefined,
      given_shape: n.given_shape === true,
    };
  });
  return {
    ...base,
    kind: "geometry_construction",
    difficulty,
    variant,
    nodes: parsed,
    requirements,
    checks,
    message: typeof state.message === "string" ? state.message : "",
    actions: typeof state.actions === "number" ? state.actions : 0,
  };
}
const MAIN_GROUPS: readonly {
  title: string;
  tools: readonly (readonly [string, string])[];
}[] = [
  {
    title: "Точки",
    tools: [
      ["move", "Выбор"],
      ["free", "Точка"],
      ["intersection", "Пересечение"],
    ],
  },
  {
    title: "Прямые",
    tools: [
      ["line", "Прямая"],
      ["segment", "Отрезок"],
      ["polygon", "Многоугольник"],
    ],
  },
  {
    title: "Окружности",
    tools: [
      ["circle", "Окружность"],
      ["compass", "Перенос радиуса"],
    ],
  },
];
const MAIN = MAIN_GROUPS.flatMap((group) => group.tools);
const HYP = [
  ["mid", "Середина"],
  ["divide", "Деление"],
  ["perp", "Перпендикуляр"],
  ["pb", "Серединный перп."],
  ["parallel", "Параллельная"],
  ["bis", "Биссектриса"],
  ["inc", "Вписанная окружность"],
  ["circ", "Описанная окружность"],
  ["centroid", "Центр медиан"],
  ["orthocenter", "Ортоцентр"],
  ["incenter", "Инцентр"],
  ["circumcenter", "Центр описанной"],
  ["median", "Медиана"],
  ["altitude", "Высота"],
  ["tangent", "Касательная"],
] as const;
const LABELS: Record<string, string> = {
  ...Object.fromEntries([...MAIN, ...HYP]),
  free: "Свободная точка",
  given: "Исходная точка",
};
const INSTRUCTIONS: Record<string, string> = {
  move: "Исходная фигура закреплена. Можно перемещать свободные красные точки; перетаскивание пустого поля — перемещение вида.",
  free: "Нажмите на поле. Свободная точка будет гипотетической (красной).",
  line: "Выберите две точки.",
  segment: "Выберите концы отрезка.",
  circle: "Выберите центр, затем точку окружности.",
  compass: "Выберите центр, затем две точки, задающие радиус.",
  intersection: "Выберите две прямые, отрезка или окружности.",
  polygon:
    "Выбирайте вершины. Нажмите на первую или «Замкнуть». Свободные вершины — красные.",
  mid: "Выберите любые два конца.",
  divide: "Выберите концы отрезка и число равных частей.",
  perp: "Выберите точку, затем прямую или отрезок.",
  pb: "Выберите два конца отрезка.",
  parallel: "Выберите точку, затем прямую или отрезок.",
  bis: "Выберите три точки, средняя — вершина угла.",
  inc: "Выберите три вершины треугольника.",
  circ: "Выберите три вершины треугольника.",
  centroid: "Выберите три вершины треугольника.",
  orthocenter: "Выберите три вершины треугольника.",
  incenter: "Выберите три вершины треугольника.",
  circumcenter: "Выберите три вершины треугольника.",
  median: "Выберите вершину, затем концы противоположной стороны.",
  altitude: "Выберите вершину, затем концы противоположной стороны.",
  tangent: "Выберите точку, затем окружность.",
};
function ToolIcon({ tool }: { tool: string }) {
  const common = {
    stroke: "currentColor",
    strokeWidth: 1.55,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    fill: "none",
  };
  let body;
  switch (tool) {
    case "move":
      body = <path d="M5 3l14 10-7 1-3 7z" />;
      break;
    case "free":
    case "intersection":
      body = (
        <>
          <path d={tool === "intersection" ? "M3 4l18 16M3 20L21 4" : ""} />
          <circle cx="12" cy="12" r="3" fill="currentColor" />
        </>
      );
      break;
    case "line":
    case "segment":
      body = (
        <>
          <path d={tool === "line" ? "M2 21L22 3" : "M5 18L19 6"} />
          {[5, 19].map((x, i) => (
            <circle key={x} cx={x} cy={i ? 6 : 18} r="2" fill="currentColor" />
          ))}
        </>
      );
      break;
    case "circle":
    case "compass":
    case "inc":
    case "circ":
      body = (
        <>
          <circle cx="12" cy="12" r="8" />
          <circle cx="12" cy="12" r="1.7" fill="currentColor" />
          {tool === "compass" && <path d="M12 12l8-1" />}
          {tool === "inc" && <path d="M12 1L1 22h22z" />}
          {tool === "circ" && <path d="M12 4L5 16h14z" />}
        </>
      );
      break;
    case "polygon":
      body = <path d="M4 19L3 8l9-5 9 6-2 12z" />;
      break;
    case "mid":
    case "divide":
      body = (
        <>
          <path d="M3 12h18" />
          {(tool === "mid" ? [3, 12, 21] : [3, 9, 15, 21]).map((x) => (
            <circle key={x} cx={x} cy="12" r="1.8" fill="currentColor" />
          ))}
        </>
      );
      break;
    case "perp":
    case "pb":
      body = (
        <>
          <path d="M2 17h20M12 3v18M12 12h5v5" />
          {tool === "pb" && (
            <circle cx="12" cy="17" r="1.6" fill="currentColor" />
          )}
        </>
      );
      break;
    case "tangent":
      body = (
        <>
          <circle cx="12" cy="13" r="7" />
          <path d="M3 6h19" />
          <circle cx="12" cy="6" r="1.5" fill="currentColor" />
        </>
      );
      break;
    case "parallel":
      body = <path d="M3 16L16 3M8 21L21 8" />;
      break;
    case "bis":
      body = <path d="M3 21L21 21M3 21V3M3 21L18 6" />;
      break;
    default:
      body = (
        <>
          <path d="M12 3L3 20h18zM12 3v17M3 20l13.5-8.5" />
          <circle cx="12" cy="14" r="2" fill="currentColor" />
        </>
      );
  }
  return (
    <svg
      viewBox="0 0 24 24"
      width="21"
      height="21"
      aria-hidden="true"
      {...common}
    >
      {body}
    </svg>
  );
}
type View = { x: number; y: number; w: number; h: number };
const INITIAL: View = { x: 0, y: 0, w: 900, h: 530 };
const isGiven = (n: GeoNode) => n.tool === "given" || n.given_shape;
const color = (n: GeoNode) =>
  n.red ? "#c73e4e" : isGiven(n) ? "#34405b" : "#435bce";
function Figure({
  node,
  geo,
  selected,
  scale,
  view,
}: {
  node: GeoNode;
  geo: Geo;
  selected: boolean;
  scale: number;
  view: View;
}) {
  const c = color(node),
    width = (selected ? 3 : 1.75) * scale;
  const props = {
    stroke: c,
    strokeWidth: width,
    fill: "none",
    strokeLinecap: "round" as const,
    strokeDasharray: node.red ? `${6 * scale} ${3 * scale}` : undefined,
  };
  if (geo.kind === "point")
    return (
      <g>
        {selected && (
          <circle
            cx={geo.p[0]}
            cy={geo.p[1]}
            r={11 * scale}
            fill={c}
            opacity=".15"
            stroke={c}
            strokeWidth={scale}
          />
        )}
        <circle
          cx={geo.p[0]}
          cy={geo.p[1]}
          r={4.6 * scale}
          fill={c}
          stroke="white"
          strokeWidth={scale}
        />
        <text
          x={geo.p[0] + 8 * scale}
          y={geo.p[1] - 9 * scale}
          fill={c}
          fontSize={14 * scale}
          fontWeight="600"
          stroke="white"
          strokeWidth={2.7 * scale}
          paintOrder="stroke"
        >
          {node.name}
        </text>
      </g>
    );
  if (geo.kind === "circle")
    return (
      <circle
        {...props}
        cx={geo.c[0]}
        cy={geo.c[1]}
        r={geo.r}
        fill={c}
        fillOpacity={0.018}
      />
    );
  if (geo.kind === "polygon")
    return (
      <polygon
        {...props}
        points={geo.p.map((p) => p.join(",")).join(" ")}
        fill={c}
        fillOpacity={isGiven(node) ? 0.035 : 0.065}
      />
    );
  let a = geo.a,
    b = geo.b;
  if (geo.kind === "line") {
    const direction = unit(sub(b, a));
    const center: Point = [view.x + view.w / 2, view.y + view.h / 2];
    const extension = dist(a, center) + Math.hypot(view.w, view.h) * 2;
    b = add(a, mul(direction, extension));
    a = sub(a, mul(direction, extension));
  }
  return <line {...props} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} />;
}

function ConstructionLab({
  state,
  canAct,
  onCommand,
}: TaskSceneProps<GeometryConstructionState>) {
  const [tool, setTool] = useState("move"),
    [pick, setPick] = useState<number[]>([]),
    [hide, setHide] = useState(false),
    [grid, setGrid] = useState(true),
    [camera, setView] = useState(INITIAL),
    [parts, setParts] = useState(3),
    [cursor, setCursor] = useState<Point | null>(null),
    [preview, setPreview] = useState<{ id: number; xy: Point }>(),
    [hypOpen, setHypOpen] = useState(false),
    [panel, setPanel] = useState<"objects" | "conditions" | null>(null),
    [hint, setHint] = useState(""),
    [hiddenIds, setHiddenIds] = useState<number[]>([]);
  const board = useRef<SVGSVGElement>(null);
  const [canvasSize, setCanvasSize] = useState({ w: 900, h: 530 });
  // Expand the viewport to the available canvas aspect ratio without distorting
  // the geometry or clipping the initial scene.
  const view = useMemo(() => {
    const aspect = canvasSize.w / canvasSize.h;
    const w = Math.max(camera.w, camera.h * aspect);
    const h = Math.max(camera.h, camera.w / aspect);
    return {
      x: camera.x + (camera.w - w) / 2,
      y: camera.y + (camera.h - h) / 2,
      w,
      h,
    };
  }, [camera, canvasSize]);
  useEffect(() => {
    const el = board.current;
    if (!el) return;
    const observer = new ResizeObserver(() =>
      setCanvasSize({
        w: Math.max(1, el.clientWidth),
        h: Math.max(1, el.clientHeight),
      }),
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  const drag = useRef<{
    id?: number;
    start: Point;
    original?: Point;
    initialView: View;
  } | null>(null);
  const values = useMemo(
    () => resolveGeometry(state.nodes, preview),
    [state.nodes, preview],
  );
  const nodes = state.nodes.filter((n) => !hide || !n.red);
  const visibleNodes = nodes.filter((n) => !hiddenIds.includes(n.id));
  useEffect(
    () =>
      setHiddenIds((old) =>
        old.filter((id) => state.nodes.some((n) => n.id === id)),
      ),
    [state.nodes],
  );
  const scale = Math.max(view.w / canvasSize.w, view.h / canvasSize.h);
  const command = (op: string) => {
    if (canAct) {
      setHint("");
      onCommand("/op " + op);
    }
  };
  const selectTool = (next: string) => {
    setTool(next);
    setPick([]);
    setHint("");
    setCursor(null);
  };
  const coords = (e: ReactPointerEvent<SVGSVGElement>): Point => {
    const matrix = board.current?.getScreenCTM();
    if (!matrix) return [0, 0];
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(
      matrix.inverse(),
    );
    return [p.x, p.y];
  };
  function eligible(n: GeoNode) {
    const g = values.get(n.id);
    if (!g) return false;
    if (tool === "move") return n.tool === "free" && !isGiven(n);
    if (tool === "tangent" && pick.length === 1) return g.kind === "circle";
    if (tool === "intersection")
      return ["line", "segment", "circle"].includes(g.kind);
    if ((tool === "perp" || tool === "parallel") && pick.length === 1)
      return g.kind === "line" || g.kind === "segment";
    return g.kind === "point";
  }
  function closest(p: Point) {
    let best: GeoNode | undefined,
      d = 14 * scale;
    for (const n of visibleNodes) {
      if (!eligible(n)) continue;
      const g = values.get(n.id)!;
      const v = hitDistance(p, g);
      if (v < d) {
        best = n;
        d = v;
      }
    }
    return best;
  }
  function finish(ids = pick) {
    if (ids.length < 3) {
      setHint("Нужно не менее трёх вершин.");
      return;
    }
    if (ids.length > 16) {
      setHint("Допустимо не более 16 вершин.");
      return;
    }
    command("polygon:" + ids.join(":"));
    setPick([]);
    setCursor(null);
  }
  function choose(n: GeoNode) {
    if (!canAct || !eligible(n)) return;
    if (tool === "move" || tool === "free") return;
    if (tool === "polygon" && pick[0] === n.id && pick.length >= 3) {
      finish();
      return;
    }
    if (
      pick.includes(n.id) &&
      !(tool === "compass" && pick.length === 1 && pick[0] === n.id) &&
      !(
        tool === "compass" &&
        pick.length === 2 &&
        pick[0] === n.id &&
        pick[1] !== n.id
      )
    ) {
      setHint("Выберите другой объект.");
      return;
    }
    const next = [...pick, n.id];
    setHint("");
    if (tool === "polygon") {
      if (next.length <= 16) setPick(next);
      return;
    }
    const count = [
      "compass",
      "bis",
      "inc",
      "circ",
      "centroid",
      "orthocenter",
      "incenter",
      "circumcenter",
      "median",
      "altitude",
    ].includes(tool)
      ? 3
      : 2;
    if (next.length === count) {
      command(
        tool + ":" + next.join(":") + (tool === "divide" ? ":" + parts : ""),
      );
      setPick([]);
    } else setPick(next);
  }
  const pointToken = (p: Point) => p.map((v) => v.toFixed(5)).join(":");
  function down(e: ReactPointerEvent<SVGSVGElement>) {
    if (!canAct || e.button !== 0) return;
    e.preventDefault();
    const p = coords(e),
      n = closest(p);
    if (tool === "move") {
      // Do not turn a drag of a fixed vertex or side into a camera pan.
      if (!n && visibleNodes.some((node) => {
        const geo = values.get(node.id);
        return isGiven(node) && geo && hitDistance(p, geo) < 14 * scale;
      })) {
        setHint("Исходная фигура закреплена и не может быть перемещена.");
        return;
      }
      drag.current = {
        id: n?.id,
        start: p,
        original: n?.xy,
        initialView: view,
      };
      e.currentTarget.setPointerCapture(e.pointerId);
      return;
    }
    if (tool === "free") {
      if (!n) command("free:" + pointToken(p));
      return;
    }
    if (tool === "polygon" && !n) {
      if (pick.length >= 16) {
        setHint("Допустимо не более 16 вершин.");
        return;
      }
      if (state.nodes.length >= 300) {
        setHint("Достигнут предел объектов.");
        return;
      }
      const id = Math.max(...state.nodes.map((x) => x.id)) + 1;
      command("free:" + pointToken(p));
      setPick([...pick, id]);
      return;
    }
    if (n) {
      choose(n);
      return;
    }
    setHint(
      "Выберите существующий геометрический объект. Для свободной точки используйте «Точка».",
    );
  }
  function move(e: ReactPointerEvent<SVGSVGElement>) {
    const p = coords(e);
    setCursor(p);
    const d = drag.current;
    if (!d) return;
    if (d.id && d.original) {
      setPreview({ id: d.id, xy: add(d.original, sub(p, d.start)) });
      return;
    }
    // Координаты уже пересчитаны на текущий viewBox; инкрементальная панорама.
    setView((v) => ({
      ...v,
      x: v.x + d.start[0] - p[0],
      y: v.y + d.start[1] - p[1],
    }));
  }
  function up(e: ReactPointerEvent<SVGSVGElement>) {
    const d = drag.current;
    drag.current = null;
    if (d?.id && d.original) {
      const xy = add(d.original, sub(coords(e), d.start));
      if (dist(xy, d.original) > 0.1 * scale)
        command("move:" + d.id + ":" + pointToken(xy));
    }
    setPreview(undefined);
  }
  function zoom(factor: number) {
    setView((v) => {
      const w = Math.min(12000, Math.max(180, v.w * factor)),
        h = (w * INITIAL.h) / INITIAL.w;
      return { x: v.x + (v.w - w) / 2, y: v.y + (v.h - h) / 2, w, h };
    });
  }
  function fit() {
    const points: Point[] = [];
    for (const n of visibleNodes) {
      const g = values.get(n.id);
      if (!g) continue;
      if (g.kind === "point") points.push(g.p);
      else if (g.kind === "circle")
        points.push([g.c[0] - g.r, g.c[1] - g.r], [g.c[0] + g.r, g.c[1] + g.r]);
    }
    if (!points.length) {
      setView(INITIAL);
      return;
    }
    const x = Math.min(...points.map((p) => p[0])),
      y = Math.min(...points.map((p) => p[1])),
      right = Math.max(...points.map((p) => p[0])),
      bottom = Math.max(...points.map((p) => p[1]));
    const w = Math.min(
        20000,
        Math.max(
          400,
          (right - x) * 1.25,
          ((bottom - y) * 1.25 * INITIAL.w) / INITIAL.h,
        ),
      ),
      h = (w * INITIAL.h) / INITIAL.w;
    setView({ x: (x + right - w) / 2, y: (y + bottom - h) / 2, w, h });
  }
  const toolButton = ([id, label]: readonly [string, string]) => (
    <button
      type="button"
      title={id === "free" ? "Свободная точка (гипотетическая)" : label}
      key={id}
      disabled={!canAct}
      aria-pressed={tool === id}
      className={[
        "geometry-lab__tool",
        tool === id && "is-active",
        (id === "free" || HYP.some(([key]) => key === id)) && "is-hypothetical",
      ].filter(Boolean).join(" ")}
      onClick={() => selectTool(id)}
    >
      <ToolIcon tool={id} />
      <span>{label}</span>
    </button>
  );
  const draft = pick.flatMap((id) => {
    const v = values.get(id);
    return v?.kind === "point" ? [v.p] : [];
  });
  const gridStep = 20 * 10 ** Math.floor(Math.log10(Math.max(1, view.w / 900)));
  const gridId = "geometry-construction-grid";
  const givenCount = state.nodes.filter(isGiven).length;
  const hasHyp = state.nodes.some((node) => node.red);
  const completed = state.checks.filter(Boolean).length;
  const togglePanel = (next: "objects" | "conditions") =>
    setPanel((current) => current === next ? null : next);
  return (
    <section className="geometry-lab" aria-label="Динамическая геометрия">
      <div className="geometry-lab__topbar">
        <div className="geometry-lab__topgroup">
          <button
            type="button"
            title="Отменить действие"
            disabled={!canAct}
            onClick={() => {
              if (pick.length) setPick(pick.slice(0, -1));
              else onCommand("/undo");
            }}
          >
            ↶ Отмена
          </button>
          <button
            type="button"
            title="Очистить чертёж"
            disabled={!canAct}
            onClick={() => {
              setPick([]);
              setHiddenIds([]);
              setHide(false);
              setHint("");
              setView(INITIAL);
              onCommand("/reset");
            }}
          >
            Сбросить
          </button>
        </div>
        <div className="geometry-lab__topgroup">
          <button
            type="button"
            className="geometry-lab__hyp-action"
            disabled={!hasHyp && !hide}
            onClick={() => {
              setHide(!hide);
              setPick([]);
            }}
            aria-pressed={hide}
          >
            {hide ? "Показать красные" : "Скрыть красные"}
          </button>
          <button
            type="button"
            className="geometry-lab__hyp-action"
            disabled={!canAct || !hasHyp}
            title="Удалить все гипотетические объекты и их зависимые построения"
            onClick={() => {
              setPick([]);
              command("clearhyp");
            }}
          >
            Удалить красные
          </button>
        </div>
        <div className="geometry-lab__topgroup geometry-lab__view-controls">
          <button
            type="button"
            title="Показать или скрыть сетку"
            aria-pressed={grid}
            onClick={() => setGrid(!grid)}
          >
            Сетка
          </button>
          <button type="button" aria-label="Уменьшить" title="Уменьшить" onClick={() => zoom(1.35)}>−</button>
          <button type="button" aria-label="Увеличить" title="Увеличить" onClick={() => zoom(1 / 1.35)}>+</button>
          <button type="button" title="Вместить все видимые объекты" onClick={fit}>Вместить</button>
        </div>
        <div className="geometry-lab__topgroup geometry-lab__progress-controls">
          <button
            type="button"
            aria-expanded={panel === "objects"}
            aria-controls="geometry-lab-objects"
            onClick={() => togglePanel("objects")}
          >
            Объекты <span className="geometry-lab__count">{state.nodes.length}</span>
          </button>
          <button
            type="button"
            aria-expanded={panel === "conditions"}
            aria-controls="geometry-lab-conditions"
            title="Предварительная проверка условий"
            onClick={() => togglePanel("conditions")}
          >
            Условия <span className="geometry-lab__count">{completed}/{state.requirements.length}</span>
          </button>
        </div>
        <span className="geometry-lab__topspacer" />
        <button
          className="geometry-lab__check"
          type="button"
          disabled={!canAct}
          onClick={() => onCommand("/answer done")}
        >
          Проверить построение
        </button>
      </div>
      <div className="geometry-lab__workspace">
        <aside className="geometry-lab__sidebar" aria-label="Инструменты построения">
          {MAIN_GROUPS.map((group) => (
            <section className="geometry-lab__group" key={group.title}>
              <h4>{group.title}</h4>
              <div className="geometry-lab__tools">{group.tools.map(toolButton)}</div>
            </section>
          ))}
          <section className="geometry-lab__group geometry-lab__hyp">
            <button
              className="geometry-lab__toggle"
              type="button"
              aria-expanded={hypOpen}
              aria-controls="geometry-lab-hyp-tools"
              onClick={() => setHypOpen(!hypOpen)}
            >
              Гипотетические построения <span aria-hidden="true">{hypOpen ? "−" : "+"}</span>
            </button>
            {hypOpen && (
              <div id="geometry-lab-hyp-tools" className="geometry-lab__tools">
                {HYP.map(toolButton)}
              </div>
            )}
          </section>
          <div className="geometry-lab__legend" aria-label="Цвета построений">
            <div><i className="is-given" />Дано</div>
            <div><i className="is-main" />Основные</div>
            <div><i className="is-red" />Гипотезы</div>
          </div>
        </aside>
        <div className="geometry-lab__canvas-wrap">
          <div className="geometry-lab__canvashead">
            <span className="geometry-lab__current-tool">
              {LABELS[tool]}{pick.length > 0 && ` · выбрано ${pick.length}`}
            </span>
            <span className="geometry-lab__level">Уровень {state.difficulty}/5</span>
            {tool === "divide" && (
              <label className="geometry-lab__parts">
                Частей
                <input
                  type="number"
                  min="2"
                  max="12"
                  value={parts}
                  onChange={(e) => setParts(Math.max(2, Math.min(12, Math.trunc(Number(e.target.value)) || 2)))}
                />
              </label>
            )}
            {tool === "polygon" && (
              <button
                type="button"
                disabled={!canAct || pick.length < 3}
                onClick={() => finish()}
              >
                Замкнуть многоугольник
              </button>
            )}
          </div>
          <div className="geometry-lab__canvasarea">
          <svg
            ref={board}
            className="geometry-lab__canvas"
            role="application"
            aria-label="Геометрическое поле: выбор объектов и перемещение точек"
            viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
            onPointerDown={down}
            onPointerMove={move}
            onPointerUp={up}
            onPointerCancel={() => {
              drag.current = null;
              setPreview(undefined);
            }}
            onPointerLeave={() => setCursor(null)}
            style={{ cursor: tool === "move" ? "grab" : "crosshair" }}
          >
            <defs>
              <pattern
                id={gridId}
                width={gridStep}
                height={gridStep}
                patternUnits="userSpaceOnUse"
              >
                <path
                  d={`M ${gridStep} 0 L 0 0 0 ${gridStep}`}
                  fill="none"
                  stroke="#e9e9e9"
                  strokeWidth={0.85 * scale}
                />
              </pattern>
            </defs>
            <rect
              x={view.x}
              y={view.y}
              width={view.w}
              height={view.h}
              fill="#fff"
            />
            {grid && (
              <rect
                x={view.x}
                y={view.y}
                width={view.w}
                height={view.h}
                fill={`url(#${gridId})`}
              />
            )}
            {[...visibleNodes]
              .sort(
                (a, b) =>
                  Number(values.get(a.id)?.kind === "point") -
                  Number(values.get(b.id)?.kind === "point"),
              )
              .map((n) => {
                const geo = values.get(n.id);
                return geo ? (
                  <Figure
                    key={n.id}
                    node={n}
                    geo={geo}
                    selected={pick.includes(n.id)}
                    scale={scale}
                    view={view}
                  />
                ) : null;
              })}
            {tool === "polygon" && draft.length > 0 && (
              <polyline
                points={[...draft, ...(cursor ? [cursor] : [])]
                  .map((p) => p.join(","))
                  .join(" ")}
                stroke={
                  pick.some((i) => state.nodes.find((n) => n.id === i)?.red)
                    ? "#c73e4e"
                    : "#435bce"
                }
                strokeWidth={2 * scale}
                strokeDasharray={`${5 * scale} ${3 * scale}`}
                fill="none"
              />
            )}
          </svg>
            {panel === "objects" && (
              <section id="geometry-lab-objects" className="geometry-lab__popover" aria-label="Объекты чертежа">
                <div className="geometry-lab__panelhead">
                  <h4>Объекты <span title="Количество созданных объектов">+{state.nodes.length - givenCount}</span></h4>
                  <button type="button" aria-label="Закрыть список объектов" onClick={() => setPanel(null)}>×</button>
                </div>
                <div className="geometry-lab__objects">
                  {nodes.map((n) => (
                    <div key={n.id} className="geometry-lab__objectrow">
                      <button
                        type="button"
                        className={`geometry-lab__object${pick.includes(n.id) ? " selected" : ""}`}
                        disabled={!canAct || !eligible(n) || tool === "move" || tool === "free"}
                        onClick={() => choose(n)}
                        title={`Зависимости: ${n.deps.join(", ") || "нет"}`}
                      >
                        <i style={{ background: color(n) }} />
                        <span>{n.name || LABELS[n.tool] || n.tool} <small>#{n.id}</small></span>
                        <em>
                          {!values.get(n.id)
                            ? "Недоступен"
                            : n.red
                              ? "Гипотеза"
                              : isGiven(n)
                                ? "Дано"
                                : "Основное"}
                        </em>
                      </button>
                      <button
                        type="button"
                        className="geometry-lab__eye"
                        aria-label={`${hiddenIds.includes(n.id) ? "Показать" : "Скрыть"} объект ${n.id}`}
                        aria-pressed={!hiddenIds.includes(n.id)}
                        onClick={() => {
                          setHiddenIds((old) =>
                            old.includes(n.id) ? old.filter((i) => i !== n.id) : [...old, n.id],
                          );
                          setPick((old) => old.filter((id) => id !== n.id));
                        }}
                      >
                        {hiddenIds.includes(n.id) ? "○" : "◉"}
                      </button>
                    </div>
                  ))}
                </div>
                {hiddenIds.length > 0 && (
                  <button type="button" className="geometry-lab__clear" onClick={() => setHiddenIds([])}>
                    Показать все объекты
                  </button>
                )}
              </section>
            )}
            {panel === "conditions" && (
              <section id="geometry-lab-conditions" className="geometry-lab__popover" aria-label="Выполнение условий">
                <div className="geometry-lab__panelhead">
                  <h4>Условия <span>{completed}/{state.requirements.length}</span></h4>
                  <button type="button" aria-label="Закрыть условия" onClick={() => setPanel(null)}>×</button>
                </div>
                <div className="geometry-lab__requirements">
                  {state.requirements.map((requirement, i) => (
                    <div key={i}>
                      <span className={state.checks[i] ? "passed" : ""}>
                        {state.checks[i] ? "✓" : "○"}
                      </span>
                      {requirement}
                    </div>
                  ))}
                </div>
                <p>Проверка чертежа предварительная. Итог проверяется на скрытых конфигурациях; красные объекты не учитываются.</p>
              </section>
            )}
          </div>
          <div className="geometry-lab__statusbar">
            <span className="geometry-lab__instruction" aria-live="polite">{hint || INSTRUCTIONS[tool]}</span>
            <span className="geometry-lab__zoom">{Math.round((100 * INITIAL.w) / camera.w)}%</span>
          </div>
          {state.message && state.message !== "Выберите инструмент и начните построение." && (
            <div className="geometry-lab__status" aria-live="polite">{state.message}</div>
          )}
        </div>
      </div>
    </section>
  );
}
export const geometryConstruction: TaskKind<GeometryConstructionState> = {
  parse,
  renderScene: (props) => <ConstructionLab {...props} />,
  commands: () => ["op", "undo", "reset", "done"],
  help: () =>
    "Выбирайте инструменты слева и стройте фигуры на поле. Красные гипотетические объекты и их потомки нельзя использовать в ответе. /undo — отмена; /reset — сброс; done — окончательная проверка.",
  statement: () => ({}),
  answerGuide: () =>
    "Выполните построение основными инструментами. Нажмите «Проверить построение».",
  commandGuide: () => null,
  answerExample: () => "/answer done",
};
