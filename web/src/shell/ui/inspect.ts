/** The Inspect view: a run, one measurement's image with where it was read, the curve behind it, and every measurement beside. */
import { drawSlice } from '@mr-qa/web-kit/shell/ui/image-panel';
import { viewNiftiButton } from '@mr-qa/web-kit/shell/ui/viewer';
import { h } from '@mr-qa/web-kit/shell/ui/h';
import { formatValue, MAPS, MEASURES, metricOf, type Inspection, type MapName, type Measure } from '../../core/inspection';
import { runNames, type DoneRun, type Results } from '../results';
import { DISPLAYED, measureImage, measurePlot } from './evidence';

export const mountInspect = (host: HTMLElement, results: Results, onAdd: () => void): (() => void) => {
  /** The image chosen in place of the measurement's own, while that measurement is shown. */
  let other: { readonly measure: Measure; readonly map: MapName } | null = null;
  const rail = h('ul', { class: 'rail' });
  const stage = h('div', { class: 'stage' });
  const caption = h('div', { class: 'caption' });
  const measures = h('div', { class: 'tests' });
  const notes = h('p', { class: 'notes' });
  host.classList.add('inspect');
  host.replaceChildren(
    h('section', { class: 'side', attrs: { 'aria-label': 'Runs' } }, rail, h('button', { attrs: { type: 'button' }, on: { click: onAdd } }, 'Open other scans')),
    h('section', { class: 'centre', attrs: { 'aria-label': 'Image and curve' } }, stage, caption),
    h('section', { attrs: { 'aria-label': 'Measurements' } }, measures, notes));

  const runButton = (run: DoneRun): HTMLElement => {
    const inspection = results.inspection(run);
    const thumbnail = h('canvas');
    if (inspection) drawSlice(thumbnail, inspection.maps.signal.image, DISPLAYED);
    const { name, detail } = runNames(results, run);
    return h('li', {}, h('button', {
      class: 'plain', data: { stem: run.stem }, attrs: { type: 'button', 'aria-pressed': String(run === results.run) }, on: { click: () => results.choose(run) },
    }, thumbnail, h('span', { class: 'name' }, name, h('small', {}, detail))));
  };
  const measureButton = (inspection: Inspection, run: DoneRun, measure: Measure): HTMLElement => {
    const m = metricOf(inspection, measure.metrics[0]);
    return h('button', {
      class: 'plain reading-row', data: { measure: measure.key }, attrs: { type: 'button', 'aria-pressed': String(measure === results.measure) },
      on: { click: () => results.choose(run, measure) },
    }, h('span', {}, measure.title), h('span', { class: 'mono' }, m ? formatValue(m) : '–', ' ', m?.unit && h('small', {}, m.unit)));
  };
  const allReadings = (inspection: Inspection, { metrics }: Measure): HTMLElement =>
    h('details', {}, h('summary', {}, metrics.length > 1 ? 'All readings of this kind' : 'How it is defined'),
      h('table', { class: 'readings' }, h('tbody', {}, ...metrics.map((name) => metricOf(inspection, name)).filter((m) => m !== null).map((m) =>
        h('tr', {}, h('th', { attrs: { scope: 'row' } }, m.label, h('small', { class: 'block' }, m.definition)), h('td', {}, `${formatValue(m)} ${m.unit}`))))));

  /** Noise and ringing are in the ghost regions too, so the ghost is read against the readout side. */
  const baseline = (inspection: Inspection): string[] => {
    const m = inspection.regions && metricOf(inspection, 'ro_ghost_pct');
    return m && m.value !== null ? [` The readout side, where no ghost falls, reads ${formatValue(m)} %.`] : [];
  };

  return () => {
    const { run, measure } = results;
    // Drawing replaces the buttons, so give the focus back to the one that had it.
    const focused = document.activeElement instanceof HTMLElement && host.contains(document.activeElement) ? { ...document.activeElement.dataset } : {};
    rail.replaceChildren(...results.runs.map(runButton));
    const loaded = run && results.loaded(run);
    if (!run || !loaded || 'problem' in loaded) {
      const problem = loaded && 'problem' in loaded ? loaded.problem : null;
      stage.replaceChildren(h('p', { class: problem ? 'waiting problem' : 'waiting', attrs: { role: 'status' } }, problem ? `The images could not be read: ${problem}` : 'Reading the images…'));
      caption.replaceChildren();
      measures.replaceChildren();
      notes.textContent = '';
      return;
    }
    const { inspection } = loaded;
    if (other?.measure !== measure) other = null;
    const map = other?.map ?? measure.map;
    stage.replaceChildren(h('div', { class: 'figure' }, measureImage(inspection, measure, map)));
    const m = metricOf(inspection, measure.metrics[0]);
    const slice = inspection.slice_index === null ? '' : `, slice ${inspection.slice_index + 1}${inspection.slices === null ? '' : ` of ${inspection.slices}`}`;
    caption.replaceChildren(
      h('div', { class: 'row' }, h('strong', { class: 'spacer' }, `${MAPS[map]}${slice}`),
        h('select', { attrs: { id: 'map', 'aria-label': 'Image shown' }, on: { change: (e) => {
          other = { measure, map: (e.currentTarget as HTMLSelectElement).value as MapName };
          results.choose(run, measure);
          document.getElementById('map')?.focus();
        } } }, ...Object.entries(MAPS).map(([name, label]) => h('option', { attrs: { value: name, selected: name === map } }, label))),
        viewNiftiButton(run.files.nifti) ?? ''),
      h('p', {}, measure.what, ...(measure.overlay === 'ghost' ? baseline(inspection) : [])),
      ...(m?.value === null ? [h('p', { class: 'problem' }, 'This run gave no number for it.')] : []),
      ...(measure.overlay === 'ghost' && !inspection.regions ? [h('p', { class: 'problem' }, 'No phase-encode direction was found, so there are no ghost regions.')] : []),
      measurePlot(inspection, measure.plot), allReadings(inspection, measure));
    measures.replaceChildren(...MEASURES.map((one) => measureButton(inspection, run, one)));
    const doubts = [inspection.notes, ...run.report.warnings].filter(Boolean);
    notes.replaceChildren('These values are descriptive. No limits are applied.', ...(inspection.remark ? [h('span', { class: 'block' }, inspection.remark)] : []), ...(doubts.length ? [h('span', { class: 'block doubt' }, h('strong', {}, 'Analysis warnings. '), doubts.join(' '))] : []));
    const again = focused['measure'] ? `[data-measure="${focused['measure']}"]` : focused['stem'] ? `[data-stem="${CSS.escape(focused['stem'])}"]` : null;
    if (again) host.querySelector<HTMLElement>(again)?.focus();
  };
};
