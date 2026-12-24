/** Curves against one axis, drawn to the width they are given. Pointing at them reads the nearest point out. */
import { svg } from '@mr-qa/web-kit/shell/ui/svg';
import { h } from '@mr-qa/web-kit/shell/ui/h';
import { labelTicks, logTicks, ticksBetween, ticksWithin } from '../../core/plot';

type Values = readonly (number | null)[];
export interface Series {
  readonly label: string;
  readonly x: Values;
  readonly y: Values;
  /** `second` and `reference` differ from the first in dash as well as in colour. */
  readonly tone?: 'second' | 'trend' | 'reference';
  readonly points?: boolean;
}
export interface PlotOptions {
  readonly title: string;
  readonly series: readonly Series[];
  /** The units, said after the last number of each axis. */
  readonly units: readonly [x: string, y: string];
  readonly log?: boolean;
  /** Always show this much of the y axis. */
  readonly include?: readonly number[];
  /** The point to mark, by its place in the first series, while nothing is pointed at. */
  readonly mark?: number;
  readonly onChoose?: (index: number) => void;
  /** How to read a point out. */
  readonly read: (index: number) => string;
  readonly height?: number;
}
export interface Plot {
  readonly element: HTMLElement;
  mark(index: number): void;
}

const MARGIN = { top: 8, right: 14, bottom: 22, left: 54 };
const finite = (values: Values): number[] => values.filter((v) => v !== null);

export const plot = (options: PlotOptions): Plot => {
  const { title, series, units, log = false, include = [], height = 160 } = options;
  const host = h('div', { class: 'plot' });
  host.style.minHeight = `${height}px`;
  const readout = h('p', { class: 'readout', attrs: { 'aria-live': 'off' } });
  const key = series.length > 1 ? h('p', { class: 'key' }, ...series.map(({ label, tone = 'first', points = false }) =>
    h('span', { data: { tone } }, svg('svg', { viewBox: '0 0 22 8', width: 22, height: 8, 'aria-hidden': 'true' },
      points ? svg('circle', { cx: 11, cy: 4, r: 2.5 }) : svg('line', { x1: 0, x2: 22, y1: 4, y2: 4 })), label))) : null;
  const element = h('figure', { class: 'curves' }, h('figcaption', {}, title), key, host, readout);

  const xs = series.flatMap((s) => finite(s.x));
  const ys = [...series.flatMap((s) => finite(s.y)), ...include];
  const at = log ? Math.log10 : (v: number): number => v;
  let marked = options.mark;
  let pointed: number | undefined;
  if (!xs.length || !ys.length) {
    host.append(h('p', { class: 'muted' }, 'There is nothing to plot.'));
    return { element, mark: () => {} };
  }
  const [left, right] = [Math.min(...xs), Math.max(...xs)];
  const yTicks = log ? logTicks(Math.min(...ys), Math.max(...ys)) : ticksBetween(Math.min(...ys), Math.max(...ys));
  const xTicks = log ? logTicks(left, right).filter((t) => t >= left && t <= right) : ticksWithin(left, right);
  const [low, high] = [yTicks[0]!, yTicks.at(-1)!];
  const width = (): number => Math.max(host.clientWidth, 240);
  const xOf = (v: number): number => MARGIN.left + ((at(v) - at(left)) / (at(right) - at(left) || 1)) * (width() - MARGIN.left - MARGIN.right);
  const yOf = (v: number): number => MARGIN.top + ((at(high) - at(v)) / (at(high) - at(low) || 1)) * (height - MARGIN.top - MARGIN.bottom);

  /** The line broken where a value is missing, or where a logarithm has none. */
  const pathOf = ({ x, y }: Series): string => {
    let pen = 'M';
    return x.map((a, i) => {
      const b = y[i] ?? null;
      if (a === null || b === null || (log && (a <= 0 || b <= 0))) { pen = 'M'; return ''; }
      const step = `${pen}${xOf(a).toFixed(1)} ${yOf(b).toFixed(1)}`;
      pen = 'L';
      return step;
    }).join('');
  };
  const dots = (s: Series): SVGElement[] => s.x.flatMap((a, i) => {
    const b = s.y[i] ?? null;
    return a === null || b === null || (log && b <= 0) ? [] : [svg('circle', { cx: xOf(a), cy: yOf(b), r: 2.5, 'data-tone': s.tone ?? 'first' })];
  });

  const draw = (): void => {
    const [first] = series;
    const index = pointed ?? marked;
    const words = (ticks: readonly number[], unit: string): string[] => (log ? ticks.map(String) : labelTicks(ticks)).map((t, i) => (unit && i === ticks.length - 1 ? `${t} ${unit}` : t));
    const [xWords, yWords] = [words(xTicks, units[0]), words(yTicks, units[1])];
    const chart = svg('svg', { viewBox: `0 0 ${width()} ${height}`, role: 'img', 'aria-label': `${title}. From ${Math.min(...ys).toPrecision(4)} to ${Math.max(...ys).toPrecision(4)} ${units[1]}.` },
      ...yTicks.flatMap((t, i) => [
        svg('line', { class: 'grid', x1: MARGIN.left, x2: width() - MARGIN.right, y1: yOf(t), y2: yOf(t) }),
        svg('text', { x: MARGIN.left - 6, y: yOf(t) + 4, 'text-anchor': 'end' }, yWords[i]!)]),
      ...xTicks.map((t, i) => svg('text', { x: xOf(t), y: height - 5, 'text-anchor': i === xTicks.length - 1 && xOf(t) > width() - 50 ? 'end' : 'middle' }, xWords[i]!)),
      ...series.flatMap((s) => (s.points ? dots(s) : [svg('path', { d: pathOf(s), 'data-tone': s.tone ?? 'first' })])));
    if (index !== undefined) {
      const [a, b] = [first!.x[index] ?? null, first!.y[index] ?? null];
      if (a !== null) chart.append(svg('line', { class: 'cursor', x1: xOf(a), x2: xOf(a), y1: MARGIN.top, y2: height - MARGIN.bottom }));
      if (a !== null && b !== null) chart.append(svg('circle', { class: 'dot', cx: xOf(a), cy: yOf(b), r: 4 }));
      readout.textContent = options.read(index);
    } else readout.textContent = '';
    host.replaceChildren(chart);
  };
  const nearest = (e: MouseEvent): number => {
    const x = e.clientX - host.getBoundingClientRect().left;
    const off = series[0]!.x.map((v) => (v === null ? Infinity : Math.abs(xOf(v) - x)));
    return off.indexOf(Math.min(...off));
  };
  // On the host, because every draw replaces the SVG.
  host.addEventListener('pointermove', (e) => { pointed = nearest(e); draw(); });
  host.addEventListener('pointerleave', () => { pointed = undefined; draw(); });
  if (options.onChoose) {
    host.classList.add('chooses');
    host.addEventListener('click', (e) => options.onChoose!(nearest(e)));
  }
  let drawn = 0;
  new ResizeObserver(() => {
    if (host.clientWidth === drawn) return;
    drawn = host.clientWidth;
    requestAnimationFrame(draw); // drawing here can move the page's scroll bar, and so the width again
  }).observe(host);
  return { element, mark: (index) => { marked = index; draw(); } };
};
