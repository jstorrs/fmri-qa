/** The Known answers view: what a simulated session was made with, against what the analysis read. */
import { h } from '@mr-qa/web-kit/shell/ui/h';
import { runLabel, type SessionSummary } from '../../core/phantom-session';
import { formatValue, MEASURES, metricOf, type Measure } from '../../core/inspection';
import type { DoneRun, Results } from '../results';

export interface KnownSession {
  readonly name: string;
  readonly note: string;
  readonly expected: SessionSummary['expected'];
}

const measure = (key: string): Measure => MEASURES.find((m) => m.key === key)!;
/** Each reading the simulator knows, and the measurement that reads it. */
const ANSWERS: readonly (readonly [expected: string, by: Measure])[] = [
  ['snr', measure('snr')], ['sfnr', measure('sfnr')], ['drift_pct', measure('drift')], ['instability_pct', measure('fluctuation')],
];
const NO_ANSWER = ['ghost', 'motion', 'rdc', 'smoothness', 'spikes'].map(measure);

export const mountKnown = (host: HTMLElement, results: Results, session: () => KnownSession | null, go: { readonly inspect: () => void; readonly change: () => void }): (() => void) => {
  const link = (run: DoneRun, by: Measure): HTMLElement =>
    h('button', { class: 'link', attrs: { type: 'button' }, on: { click: () => { results.choose(run, by); go.inspect(); } } }, by.title);
  const head = (...words: string[]): HTMLElement => h('thead', {}, h('tr', {}, ...words.map((w) => h('th', { attrs: { scope: 'col' } }, w))));
  return () => {
    const known = session();
    if (!known) return host.replaceChildren();
    const sections = results.runs.flatMap((run) => {
      const expected = known.expected[run.stem];
      const inspection = results.inspection(run);
      if (!expected) return [];
      if (!inspection) return [h('p', { class: 'waiting', attrs: { role: 'status' } }, 'Reading the runs…')];
      const rows = ANSWERS.map(([key, by]) => {
        const m = metricOf(inspection, by.metrics[0]);
        const wanted = expected[key]!;
        const off = m?.value == null || wanted === 0 ? null : Math.round(100 * (m.value / wanted - 1));
        const decimals = m?.decimals ?? 1;
        return h('tr', { data: { reading: `${run.stem} ${key}` } }, h('th', { attrs: { scope: 'row' } }, link(run, by)),
          h('td', {}, `${wanted.toFixed(decimals)} ${m?.unit ?? ''}`), h('td', {}, m ? `${formatValue(m)} ${m.unit}` : '–'),
          h('td', { data: { difference: off ?? '' } }, off === null ? '–' : `${off < 0 ? '−' : off > 0 ? '+' : ''}${Math.abs(off)} %`));
      });
      return [h('section', { class: 'panel stack' }, h('h3', {}, runLabel(run.stem)),
        h('div', { class: 'table-wrap' }, h('table', { class: 'readings known' }, head('Reading', 'Simulated', 'Measured', 'Difference'), h('tbody', {}, ...rows))),
        h('details', { attrs: { open: '' } }, h('summary', {}, 'Readings with no exact answer'),
          h('p', { class: 'muted' }, 'These also depend on the noise and on how the scan is averaged. Check that they move the way you expect.'),
          h('table', { class: 'readings known' }, h('tbody', {}, ...NO_ANSWER.map((by) => {
            const m = metricOf(inspection, by.metrics[0]);
            return h('tr', {}, h('th', { attrs: { scope: 'row' } }, link(run, by)), h('td', {}, m ? `${formatValue(m)} ${m.unit}` : '–'));
          })))))];
    });
    host.replaceChildren(
      h('div', { class: 'row' }, h('div', { class: 'spacer' }, h('h2', {}, `Simulated: ${known.name}`), h('p', { class: 'muted' }, known.note)),
        h('button', { attrs: { type: 'button' }, on: { click: go.change } }, 'Change the simulation'), h('button', { class: 'primary', attrs: { type: 'button' }, on: { click: go.inspect } }, 'Inspect the images')),
      h('p', { class: 'muted' }, 'Simulated values are for the center of the phantom. Measured ones average over the ROI, so a few percent apart is normal, and up to about 15% with an array coil.'),
      ...sections);
  };
};
