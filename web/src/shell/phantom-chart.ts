/** The signal over a run as a line, with a cursor on the volume shown. Pointing reads a volume out; clicking shows it. */
import { percentOfMean, ticksFor, UNSETTLED } from '../core/phantom-session';

export interface TimeCourse {
  /** Plot the signal of each volume of a run. */
  show(signal: readonly number[]): void;
  /** Move the cursor to a volume, from 0. */
  mark(volume: number): void;
}

const HEIGHT = 140;
const MARGIN = { top: 8, right: 8, bottom: 20, left: 48 };

const svg = <K extends keyof SVGElementTagNameMap>(tag: K, attrs: Readonly<Record<string, string | number>>, text?: string): SVGElementTagNameMap[K] => {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [name, value] of Object.entries(attrs)) el.setAttribute(name, String(value));
  if (text !== undefined) el.textContent = text;
  return el;
};

export const mountTimeCourse = (host: HTMLElement, readout: HTMLElement, onChoose: (volume: number) => void): TimeCourse => {
  let values: number[] = [];
  let marked = 0;
  let pointed: number | undefined;

  const width = (): number => Math.max(host.clientWidth, 200);
  const last = (): number => UNSETTLED + values.length - 1;
  const x = (volume: number): number =>
    MARGIN.left + ((volume - UNSETTLED) / Math.max(values.length - 1, 1)) * (width() - MARGIN.left - MARGIN.right);

  const readOut = (): void => {
    const volume = pointed ?? marked;
    const value = values[volume - UNSETTLED];
    readout.textContent = value === undefined
      ? `Volume ${volume + 1}: not plotted. The first ${UNSETTLED} volumes are brighter, and the QA leaves them out.`
      : `Volume ${volume + 1}: ${value.toFixed(2)} %`;
  };

  const draw = (): void => {
    host.parentElement!.hidden = values.length < 2;
    if (values.length < 2) return;
    const ticks = ticksFor(values);
    const [low, high] = [ticks[0]!, ticks.at(-1)!];
    const y = (v: number): number => MARGIN.top + ((high - v) / (high - low)) * (HEIGHT - MARGIN.top - MARGIN.bottom);
    const digits = Math.max(0, ...ticks.map((t) => String(t).split('.')[1]?.length ?? 0));
    const right = width() - MARGIN.right;
    const chart = svg('svg', {
      viewBox: `0 0 ${width()} ${HEIGHT}`, role: 'img',
      'aria-label': `Signal from volume ${UNSETTLED + 1} to ${last() + 1}: from ${Math.min(...values).toFixed(2)} to ${Math.max(...values).toFixed(2)} percent of the mean.`,
    });
    for (const tick of ticks) {
      chart.append(
        svg('line', { class: 'grid', x1: MARGIN.left, x2: right, y1: y(tick), y2: y(tick) }),
        svg('text', { x: MARGIN.left - 6, y: y(tick) + 4, 'text-anchor': 'end' }, tick.toFixed(digits)),
      );
    }
    chart.append(
      svg('text', { x: MARGIN.left, y: HEIGHT - 5 }, `Volume ${UNSETTLED + 1}`),
      svg('text', { x: right, y: HEIGHT - 5, 'text-anchor': 'end' }, String(last() + 1)),
      svg('polyline', { class: 'line', points: values.map((v, i) => `${x(i + UNSETTLED).toFixed(1)},${y(v).toFixed(1)}`).join(' ') }),
    );
    const volume = pointed ?? marked;
    const value = values[volume - UNSETTLED];
    if (value !== undefined) {
      chart.append(
        svg('line', { class: 'cursor', x1: x(volume), x2: x(volume), y1: MARGIN.top, y2: HEIGHT - MARGIN.bottom }),
        svg('circle', { class: 'dot', cx: x(volume), cy: y(value), r: 4 }),
      );
    }
    host.replaceChildren(chart);
    readOut();
  };

  const at = (e: MouseEvent): number => {
    const share = (e.clientX - host.getBoundingClientRect().left - MARGIN.left) / (width() - MARGIN.left - MARGIN.right);
    return UNSETTLED + Math.round(Math.max(0, Math.min(1, share)) * (values.length - 1));
  };
  // On the host, because every draw replaces the SVG.
  host.addEventListener('pointermove', (e) => {
    pointed = at(e);
    draw();
  });
  host.addEventListener('pointerleave', () => {
    pointed = undefined;
    draw();
  });
  host.addEventListener('click', (e) => onChoose(at(e)));
  new ResizeObserver(draw).observe(host);

  return {
    show(signal) {
      values = percentOfMean(signal);
      draw();
    },
    mark(volume) {
      marked = volume;
      draw();
    },
  };
};
