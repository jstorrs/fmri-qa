/** The opened series, grouped by scanner and date, each with its last run and results. */
import { encodingSteps, sequenceNames } from '@mr-qa/web-kit/core/acquisition-matrix';
import { jobStage } from '@mr-qa/web-kit/core/lifecycle';
import { toggleKeys, triState, type Selection } from '@mr-qa/web-kit/core/selection';
import { plane } from '@mr-qa/web-kit/core/studies';
import { formatMs } from '@mr-qa/web-kit/core/timing';
import { seriesMetadata, type SeriesKey, type StudySeries } from '@mr-qa/web-kit/core/types';
import type { SeriesView } from '@mr-qa/web-kit/shell/intake-ui';
import { formatDate, formatSize, plural } from '@mr-qa/web-kit/shell/ui/format';
import { h } from '@mr-qa/web-kit/shell/ui/h';
import { viewNiftiButton } from '@mr-qa/web-kit/shell/ui/viewer';
import type { Job, Result } from '../../core/run';
import { reportButton, resultView, type ResultActions } from './results';

export interface TreeView extends SeriesView {
  /** Drop what the last run showed, before a new one. */
  clearJobs(): void;
  progress(job: Job, actions: ResultActions, canZip: boolean): void;
}

const COLUMNS = ['Use', 'Series', 'TR (ms)', 'TE (ms)', 'Stage', 'Result'];

const checkbox = (label: string): HTMLInputElement => h('input', { attrs: { type: 'checkbox', 'aria-label': label } });

const extentOf = (s: StudySeries): string => {
  if ('nifti' in s) return `${s.slices ?? '—'} slices · ${s.volumes === null ? '— volumes' : plural(s.volumes, 'volume')}`;
  return plural(s.instances.reduce((n, i) => n + i.frames, 0), 'frame');
};

interface Cells {
  readonly input: HTMLInputElement;
  readonly stage: HTMLElement;
  readonly result: HTMLElement;
  readonly files: HTMLDetailsElement;
  readonly outputs: HTMLElement;
  drawn?: readonly Result[];
  canZip?: boolean;
}

export const buildTreeView = (studies: readonly StudySeries[][], initial: Selection, select: (sel: Selection) => void): TreeView => {
  let selected = initial;
  const cells = new Map<SeriesKey, Cells>();
  const groups: { box: HTMLInputElement; keys: SeriesKey[] }[] = [];

  const seriesRow = (s: StudySeries): HTMLTableRowElement => {
    const { study, mr: m } = seriesMetadata(s);
    const image = 'nifti' in s ? s : null;
    const title = `#${s.number ?? '–'} ${s.description || '(no description)'}`;
    const input = checkbox(`Select series ${title} · TE ${formatMs(m?.echoTime)} ms`);
    input.addEventListener('change', () => select(toggleKeys(selected, [s.key])));
    const matrix = encodingSteps(m);
    const details = h('details', {}, h('summary', {}, 'Details'),
      h('div', {}, `${s.modality} · ${'instances' in s ? plural(s.instances.length, 'file') : 'NIfTI'} · ${formatSize(s.bytes)}`),
      h('div', {}, `Thickness / spacing (mm) ${m?.sliceThickness ?? '—'} / ${m?.spacingBetweenSlices ?? '—'}`),
      h('div', {}, `Protocol ${m?.protocolName || '—'} · Sequence ${sequenceNames(m) || m?.scanningSequence || '—'}`),
      h('div', {}, `Acquisition matrix (frequency × phase) ${matrix.frequency ?? '—'} × ${matrix.phase ?? '—'}`),
      s.echoTimes && s.echoTimes.length > 1 && h('div', {}, `Echo times (ms) ${s.echoTimes.map(formatMs).join(', ')}`),
      h('div', {}, `Study UID ${study.uid || '—'}`),
      h('div', {}, `Series UID ${s.uid === image?.nifti.nifti.name ? '—' : s.uid}`));
    const stage = h('td', { class: 'job-stage' }, '—');
    const result = h('td', {}, '—');
    const outputs = h('div');
    const files = h('details', { class: 'outputs', attrs: { hidden: true } }, h('summary', {}, 'Files and reports'), outputs);
    cells.set(s.key, { input, stage, result, files, outputs });
    return h('tr', { class: 'series', data: { seriesKey: s.key } },
      h('td', {}, input),
      h('td', { class: 'name' }, h('strong', {}, title),
        h('small', { class: 'muted block' }, `${plane(m?.imageOrientationPatient)} · ${m?.rows ?? '—'} × ${m?.columns ?? '—'} · ${extentOf(s)}`),
        image && h('small', { class: 'muted block' }, image.nifti.nifti.name, ' ', viewNiftiButton(image.nifti.nifti)),
        ...(image?.warnings ?? []).map((warning) => h('strong', { class: 'block' }, warning)),
        details, files),
      h('td', {}, formatMs(m?.repetitionTime)), h('td', {}, formatMs(m?.echoTime)), stage, result);
  };

  const el = h('div', { class: 'tree', attrs: { id: 'tree' } });
  if (studies.length) el.append(h('p', { class: 'muted' }, `${initial.size ? 'Series that look like fMRI runs are checked. Change Use to analyze others.' : 'Check Use for the phantom series to analyze.'} Each converted image gets its own report.`));
  for (const study of studies) {
    const { study: source, mr: m } = seriesMetadata(study[0]!);
    const scanner = [m?.manufacturer, m?.manufacturerModelName, m?.magneticFieldStrength && `${m.magneticFieldStrength} T`].filter(Boolean).join(' ') || 'Unknown scanner';
    const site = [m?.institutionName, m?.institutionalDepartmentName, m?.institutionAddress].filter(Boolean).join(' · ') || 'Site unknown';
    const title = `${formatDate(source.date)} · ${scanner} · ${site}`;
    const box = checkbox(`Select study ${title}`);
    const keys = study.map((s) => s.key);
    groups.push({ box, keys });
    box.addEventListener('click', (e) => e.stopPropagation());
    box.addEventListener('change', () => select(toggleKeys(selected, keys)));
    el.append(h('details', { class: 'study', attrs: { open: true } },
      h('summary', {}, box, h('strong', {}, title),
        h('small', { class: 'muted block' }, `Serial ${m?.deviceSerialNumber || 'unknown'} · Station ${m?.stationName || 'unknown'} · ${plural(keys.length, 'series', 'series')}`)),
      h('div', { class: 'table-wrap' }, h('table', { attrs: { 'aria-label': title } },
        h('thead', {}, h('tr', {}, ...COLUMNS.map((t) => h('th', { attrs: { scope: 'col' } }, t)))),
        h('tbody', {}, ...study.map(seriesRow))))));
  }

  const sync = (selection: Selection): void => {
    selected = selection;
    for (const [key, cell] of cells) cell.input.checked = selection.has(key);
    for (const { box, keys } of groups) {
      const state = triState(selection, keys);
      box.checked = state === 'all';
      box.indeterminate = state === 'some';
    }
  };
  sync(initial);

  return {
    el, sync,
    selectable: () => true,
    allowed: () => true, // every series is measured on its own, so any mix of scanners and dates will do
    clearJobs() {
      for (const cell of cells.values()) {
        delete cell.stage.dataset['job'];
        cell.stage.textContent = cell.result.textContent = '—';
        cell.outputs.replaceChildren();
        cell.files.hidden = true;
        cell.files.open = false;
        delete cell.drawn;
      }
    },
    progress(job, actions, canZip) {
      const cell = job.series.source && cells.get(job.series.source.key);
      if (!cell) return;
      // An image reopened without a report waits for Analyze like any other.
      const first = job.status === 'converted' ? job.results[0] : undefined;
      if (first?.status === 'ready-to-analyze' && first.preflight.kind === 'deferred') return;
      const stage = jobStage(job);
      cell.stage.dataset['job'] = 'true';
      // No image needs a manual choice here, and an opened NIfTI image was never converted.
      const waiting = job.series.source && 'nifti' in job.series.source ? 'Queued' : 'Converted';
      cell.stage.textContent = stage === 'Needs review' || stage === 'Converted' ? waiting : stage;
      if (job.status !== 'converted' || !job.results.length) {
        cell.result.textContent = job.status === 'failed' ? job.reason : job.status === 'converted' ? 'dcm2niix wrote no NIfTI' : '—';
        if ('messages' in job && job.messages.length) {
          cell.result.append(h('details', {}, h('summary', {}, 'Conversion messages'),
            h('ul', {}, ...job.messages.map((line) => h('li', {}, line)))));
        }
        return;
      }
      const several = job.results.length > 1;
      const same = job.results.every((r, i) => r === cell.drawn?.[i]);
      if (!same) {
        const lines = job.results.flatMap((r, i): (string | HTMLElement)[] => r.status === 'done' ? [reportButton(r.report, several ? i + 1 : undefined)]
          : r.status === 'failed' ? [h('div', { class: 'reason' }, several ? `${i + 1}. ${r.cause.reason}` : r.cause.reason)] : []);
        cell.result.replaceChildren(...(lines.length ? lines : ['—']));
      }
      if (same && cell.canZip === canZip) return;
      cell.canZip = canZip;
      cell.drawn = job.results;
      cell.files.hidden = false;
      cell.outputs.replaceChildren(...job.results.map((r, i) => {
        const output = resultView(job, r, actions, canZip);
        if (several) output.prepend(h('strong', {}, `Output ${i + 1}`));
        return output;
      }), ...(job.messages.length ? [h('details', {}, h('summary', {}, 'Conversion messages'), h('ul', {}, ...job.messages.map((line) => h('li', {}, line))))] : []));
    },
  };
};
