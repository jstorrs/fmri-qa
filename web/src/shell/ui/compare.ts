/** The Compare runs view: every measurement of every run, against the run chosen as the reference. */
import { h } from '@mr-qa/web-kit/shell/ui/h';
import { changeOf, noisePairs, parseNoise, type Noise, type Pair } from '../../core/compare';
import { formatValue, MEASURES, metricOf, type Inspection } from '../../core/inspection';
import type { Report } from '../../core/run';
import type { Python } from '../python';
import { flipOf, runNames, type DoneRun, type Results } from '../results';
import { measurePlot } from './evidence';

type Split = Noise | { readonly problem: string } | null; // null while Python works on it

export const mountCompare = (host: HTMLElement, results: Results, python: Python, onInspect: () => void): (() => void) => {
  let reference: Report | null = null;
  const splits = new WeakMap<Report, Split>(); // by the high flip-angle run's report
  host.classList.add('compare');

  const split = async ({ high, low }: Pair<DoneRun>): Promise<void> => {
    splits.set(high.report, null);
    const bytes = ({ files }: DoneRun): [Uint8Array, Uint8Array] => [new Uint8Array(files.nifti.buf), new Uint8Array(files.sidecar!.buf)];
    let result: Split;
    try {
      result = parseNoise(await python.call('noise_json', [...bytes(high), ...bytes(low)]));
    } catch (e) {
      result = { problem: e instanceof Error ? e.message : String(e) };
    }
    splits.set(high.report, result);
    if (!host.hidden) draw();
  };
  const noiseSection = (pairs: readonly Pair<DoneRun>[]): HTMLElement => {
    for (const pair of pairs) if (!splits.has(pair.high.report)) void split(pair);
    const found = pairs.map((pair) => ({ pair, noise: splits.get(pair.high.report) ?? null }));
    const total = (n: Split): number => (n && 'thermal' in n ? n.thermal + n.instability : 0);
    const most = Math.max(...found.map(({ noise }) => total(noise)), 0);
    const bar = (name: string, part: number): HTMLElement => {
      const el = h('span', { class: name });
      el.style.width = `${(100 * part) / most}%`;
      return el;
    };
    return h('section', { class: 'stack' }, h('h2', {}, 'Where the noise comes from'),
      ...found.map(({ pair: { high, low }, noise }) => h('div', { data: { noise: high.stem } },
        h('div', { class: 'row' }, h('span', { class: 'spacer' }, runNames(results, high).name),
          h('span', { class: 'muted' }, noise === null ? 'Working it out…' : 'problem' in noise ? '' : `${Math.round((100 * noise.instability) / total(noise))} % instability`)),
        noise && ('problem' in noise ? h('p', { class: 'problem' }, noise.problem) : h('div', { class: 'split', attrs: { 'aria-hidden': 'true' } }, bar('thermal', noise.thermal), bar('instability', noise.instability))),
        h('small', { class: 'block' }, `${flipOf(results.inspection(high))} run against its ${flipOf(results.inspection(low))} run`))),
      h('p', { class: 'key' }, h('span', {}, h('i', { class: 'thermal' }), 'Thermal'), h('span', {}, h('i', { class: 'instability' }), 'Instability')),
      h('small', {}, 'Noise variance at the high flip angle. Thermal noise stays the same when the flip angle changes, and instability follows the signal.'));
  };

  const draw = (): void => {
    const focused = document.activeElement instanceof HTMLElement && host.contains(document.activeElement) ? document.activeElement.id : '';
    const runs = results.runs.flatMap((run) => {
      const inspection = results.inspection(run);
      return inspection ? [{ run, inspection }] : [];
    });
    if (!runs.length) return host.replaceChildren(h('p', { class: 'waiting', attrs: { role: 'status' } }, 'Reading the runs…'));
    const base = runs.find(({ run }) => run.report === reference) ?? runs[0]!;
    const column = ({ run }: { readonly run: DoneRun }, i: number): HTMLElement => {
      const { name, detail } = runNames(results, run);
      const chosen = run === base.run;
      return h('th', { attrs: { scope: 'col' } }, h('button', {
        class: 'plain', attrs: { type: 'button', id: `reference-${i}`, 'aria-pressed': String(chosen) }, on: { click: () => { reference = run.report; draw(); } },
      }, h('span', {}, name), h('small', { class: 'block' }, detail), h('small', { class: 'block' }, chosen ? 'Reference' : 'Compare with this')));
    };
    const unitOf = (inspection: Inspection, name: string): string => metricOf(inspection, name)?.unit ?? '';
    const rows = MEASURES.map((measure) => {
      const name = measure.metrics[0];
      return h('tr', { data: { measure: measure.key } },
        h('th', { attrs: { scope: 'row' } }, measure.short, h('small', { class: 'block' }, unitOf(base.inspection, name) || (name === 'rdc' ? 'voxels' : 'ratio'))),
        ...runs.map(({ run, inspection }) => {
          const m = metricOf(inspection, name);
          const change = run === base.run ? null : changeOf(m?.value ?? null, metricOf(base.inspection, name)?.value ?? null);
          const cell = h('button', {
            class: 'cell', attrs: { type: 'button', title: `Inspect ${measure.title.toLowerCase()}` },
            on: { click: () => { results.choose(run, measure); onInspect(); } },
          }, h('span', { class: 'mono' }, m ? formatValue(m) : '–'), h('small', {}, change?.text));
          cell.style.setProperty('--change', `${Math.round((change?.size ?? 0) * 45)}%`);
          return h('td', {}, cell);
        }));
    });
    const missing = results.runs.length - runs.length;
    const pairs = noisePairs(runs.filter(({ run }) => run.files.sidecar).map(({ run, inspection }) => ({ key: run, inspection })));
    host.replaceChildren(
      h('section', { class: 'stack', attrs: { 'aria-label': 'Measurements' } }, h('h2', {}, 'Compare runs'),
        h('p', { class: 'muted' }, 'Pick a column to compare the others with it.'),
        ...(missing ? [h('p', { class: 'muted', attrs: { role: 'status' } }, `Reading ${missing} more…`)] : []),
        h('div', { class: 'table-wrap' }, h('table', { class: 'comparison' }, h('thead', {}, h('tr', {}, h('td'), ...runs.map(column))), h('tbody', {}, ...rows))),
        h('small', {}, 'A stronger tint is a larger change from the reference, in either direction. It is not a verdict.')),
      h('aside', { class: 'panel stack', attrs: { 'aria-label': 'Evidence' } },
        ...(pairs.length ? [noiseSection(pairs)] : []),
        h('section', { class: 'stack' }, h('h2', {}, 'ROI signal'), ...runs.map(({ run, inspection }) => {
          const { name, detail } = runNames(results, run);
          return measurePlot(inspection, 'signal', { title: [name, detail].filter(Boolean).join(', '), height: 110 });
        }))));
    if (focused) document.getElementById(focused)?.focus();
  };
  return draw;
};
