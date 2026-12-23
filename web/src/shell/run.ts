/**
 * "Process": wires the shared drivers (`@mr-qa/web-kit/shell/drive`) to the page. The state is `src/core/run.ts`'s, and
 * every event redraws the rows it changed. The page is `working` for the whole run, waiting for Python included.
 */
import { isRunning } from '@mr-qa/web-kit/core/run';
import { selectionExport } from '@mr-qa/web-kit/core/selection-export';
import type { SeriesNode } from '@mr-qa/web-kit/core/types';
import { label, runOne } from '@mr-qa/web-kit/shell/conversions';
import { dcm2niixWasm } from '@mr-qa/web-kit/shell/dcm2niix-wasm';
import { bindDrive, driveNifti, drivePipeline } from '@mr-qa/web-kit/shell/drive';
import type { Python } from '@mr-qa/web-kit/shell/python';
import { bindRunDownloads } from '@mr-qa/web-kit/shell/run-downloads';
import type { OutcomeKind } from '@mr-qa/web-kit/shell/ui/outcome';
import { showSavedFiles } from '@mr-qa/web-kit/shell/ui/saved-files';
import { mountSelectionExport } from '@mr-qa/web-kit/shell/ui/selection-export';
import { CONTRACT_FLAGS } from '../core/convert-args';
import { reportIndex } from '../core/report-index';
import { NO_PREFLIGHT, isFinished, planRun, settle, startRun, step } from '../core/run';
import type { FmriShape, Report, Run, RunEvent, SeriesRef } from '../core/run';
import { SESSION_FORMAT, ZIP_PREFIX } from '../core/session';
import type { IntakeArea } from './intake-ui';

const $ = <T extends HTMLElement>(id: string): T => {
  const el = document.getElementById(id);
  if (!el) throw new Error(`#${id} is missing from the page`);
  return el as T;
};

const message = (e: unknown): string => (e instanceof Error ? e.message : String(e));

export const mountRun = (area: IntakeArea, python: Python, flags: readonly string[] = CONTRACT_FLAGS): void => {
  const button = $<HTMLButtonElement>('run');
  const reprocess = $<HTMLButtonElement>('reprocess');
  const preview = $<HTMLIFrameElement>('preview');
  let run: Run = startRun([]);
  let epoch = 0;

  const showPreview = (report: Report): void => {
    preview.srcdoc = report.html; // the iframe is sandboxed with no allow-* tokens (index.html): no script runs in it
    preview.title = `Report for ${report.stem}`;
    preview.dataset['stem'] = report.stem;
    preview.hidden = false;
    preview.scrollIntoView({ block: 'start' });
  };
  const clearPreview = (): void => {
    preview.hidden = true;
    preview.removeAttribute('srcdoc');
    delete preview.dataset['stem'];
  };
  const outcome = (text: string, kind: OutcomeKind = 'ok'): void => {
    area.log(text);
    area.notify(text, kind);
  };

  const { download, zipSeries, zipSelection } = bindRunDownloads(area, outcome);
  const showExport = mountSelectionExport(area, ZIP_PREFIX, zipSelection);
  const actions = { preview: showPreview, download, zip: zipSeries };
  // dcm2niix needs no Python, so a run can start while it boots.
  const canProcess = (): boolean => area.phase() === 'ready' && area.selected().length > 0 &&
    (python.state.type === 'booting' || python.state.type === 'ready');

  const show = (): void => {
    /** The page is free (no run, no ZIP being written) and the run has settled. */
    const settled = area.phase() === 'ready' && !isRunning(run);
    button.disabled = !canProcess();
    reprocess.hidden = run.jobs.length === 0;
    reprocess.disabled = button.disabled;
    for (const job of run.jobs) area.view()?.progress(job, actions, settled);
    showExport(settled, (selected) => selectionExport<FmriShape>({ selected, run, format: SESSION_FORMAT, reportIndex }));
  };
  const dispatch = (event: RunEvent): void => {
    run = step(run, event);
    show();
  };
  const driveInputs = bindDrive<FmriShape>({
    python, dispatch, run: () => run, progress: area.progress.update, preflight: async () => NO_PREFLIGHT,
  }, () => epoch);

  area.onChange(() => {
    // A new open replaces the results: the old run's bytes go with the set they came from.
    if (area.phase() === 'scanning') {
      epoch++;
      run = startRun([]);
      showSavedFiles([], outcome);
      clearPreview();
    }
    const saved = area.phase() === 'ready' ? area.takeRestored() : null;
    if (saved) {
      epoch++;
      // Images reopened without any result are only opened: there is no run to show yet.
      const processed = saved.jobs.some((job) => job.status === 'converted' && job.results.some((r) => r.status === 'done' || r.status === 'failed'));
      if (!area.isNifti() || processed) run = { jobs: saved.jobs.map(settle) };
      showSavedFiles([...saved.remaining], outcome);
    }
    show();
  });
  show();

  const start = (previous: Run): void => {
    if (!canProcess()) return;
    const series = area.selected();
    const refs = series.map((s): SeriesRef => ({ uid: s.uid, label: label(s), source: s }));
    const planned = planRun(previous, refs);
    const reused = isFinished(planned);
    area.view()?.clearJobs();
    clearPreview();
    run = planned;
    const mine = ++epoch;
    show();
    if (reused) {
      outcome('The selected series are already processed. Choose Reprocess all to run them again.');
      return;
    }
    void area.runExclusive('Processing selected series…', (signal) => {
      const inputs = { ...driveInputs(mine, signal), accept: () => mine === epoch, allOutputs: true };
      if (area.isNifti()) return driveNifti<FmriShape>(inputs);
      return drivePipeline<SeriesNode, FmriShape>({
        ...inputs,
        series: series.filter((s): s is SeriesNode => 'instances' in s),
        label,
        wasm: dcm2niixWasm,
        runOne: (s, wasm, sig) => runOne(s, flags, wasm, sig),
        log: area.log,
      });
    }).catch((e: unknown) => outcome(`Processing stopped: ${message(e)}`, 'error'));
  };
  button.addEventListener('click', () => start(run));
  reprocess.addEventListener('click', () => start(startRun([])));
};
