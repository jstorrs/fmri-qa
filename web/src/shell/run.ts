/**
 * "Analyze": wires the shared drivers (`@mr-qa/web-kit/shell/drive`) to the page. The state is `src/core/run.ts`'s, and
 * every event redraws the rows it changed. The page is `working` for the whole run, waiting for Python included.
 */
import { isRunning } from '@mr-qa/web-kit/core/run';
import { selectionExport } from '@mr-qa/web-kit/core/selection-export';
import type { SeriesNode } from '@mr-qa/web-kit/core/types';
import { label, runOne } from '@mr-qa/web-kit/shell/conversions';
import { dcm2niixWasm } from '@mr-qa/web-kit/shell/dcm2niix-wasm';
import { bindDrive, driveNifti, drivePipeline } from '@mr-qa/web-kit/shell/drive';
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
import type { Python } from './python';
import type { DoneRun } from './results';

const $ = <T extends HTMLElement>(id: string): T => {
  const el = document.getElementById(id);
  if (!el) throw new Error(`#${id} is missing from the page`);
  return el as T;
};

const message = (e: unknown): string => (e instanceof Error ? e.message : String(e));

export interface RunOptions {
  /** The finished runs have changed. */
  readonly onResults: (runs: readonly DoneRun[]) => void;
  /** Processing has ended, with at least one report. */
  readonly onFinished: () => void;
  readonly onPreview: (report: Report) => void;
}

const doneRuns = (run: Run): DoneRun[] => run.jobs.flatMap((job) => (job.status !== 'converted' ? [] : job.results.flatMap((r) =>
  (r.status === 'done' ? [{ stem: r.stem, description: job.series.source?.description ?? '', files: r.files, report: r.report }] : []))));

export const mountRun = (area: IntakeArea, python: Python, options: RunOptions, flags: readonly string[] = CONTRACT_FLAGS): void => {
  const button = $<HTMLButtonElement>('run');
  const reprocess = $<HTMLButtonElement>('reprocess');
  let run: Run = startRun([]);
  let epoch = 0;

  const outcome = (text: string, kind: OutcomeKind = 'ok'): void => {
    area.log(text);
    area.notify(text, kind);
  };

  const { download, zipSeries, zipSelection } = bindRunDownloads(area, outcome);
  const showExport = mountSelectionExport(area, ZIP_PREFIX, zipSelection);
  const actions = { preview: options.onPreview, download, zip: zipSeries };
  // dcm2niix needs no Python, so a run can start while it boots.
  const canProcess = (): boolean => area.phase() === 'ready' && area.selected().length > 0 &&
    (python.state.type === 'booting' || python.state.type === 'ready');

  let published: readonly DoneRun[] = [];
  const publish = (): void => {
    const runs = doneRuns(run);
    if (runs.length === published.length && runs.every((r, i) => r.report === published[i]!.report)) return;
    published = runs;
    options.onResults(runs);
  };
  const finished = (): void => { if (published.length) options.onFinished(); };

  const show = (): void => {
    /** The page is free (no run, no ZIP being written) and the run has settled. */
    const settled = area.phase() === 'ready' && !isRunning(run);
    button.disabled = !canProcess();
    reprocess.hidden = run.jobs.length === 0;
    reprocess.disabled = button.disabled;
    for (const job of run.jobs) area.view()?.progress(job, actions, settled);
    showExport(settled, (selected) => selectionExport<FmriShape>({ selected, run, format: SESSION_FORMAT, reportIndex }));
    publish();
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
    }
    const saved = area.phase() === 'ready' ? area.takeRestored() : null;
    if (saved) {
      epoch++;
      // Images reopened without any result are only opened: there is no run to show yet.
      const processed = saved.jobs.some((job) => job.status === 'converted' && job.results.some((r) => r.status === 'done' || r.status === 'failed'));
      if (!area.isNifti() || processed) run = { jobs: saved.jobs.map(settle) };
      if (processed) queueMicrotask(finished);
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
    run = planned;
    const mine = ++epoch;
    show();
    if (reused) {
      outcome('These series are already analyzed. Choose Analyze again to repeat it.');
      finished();
      return;
    }
    let stopped = false;
    void area.runExclusive('Analyzing the selected series…', async (signal) => {
      const inputs = { ...driveInputs(mine, signal), accept: () => mine === epoch, allOutputs: true };
      if (area.isNifti()) await driveNifti<FmriShape>(inputs);
      else await drivePipeline<SeriesNode, FmriShape>({
        ...inputs,
        series: series.filter((s): s is SeriesNode => 'instances' in s),
        label,
        wasm: dcm2niixWasm,
        runOne: (s, wasm, sig) => runOne(s, flags, wasm, sig),
        log: area.log,
      });
      stopped = signal.aborted;
    }).then(() => { if (mine === epoch && !stopped) finished(); }).catch((e: unknown) => outcome(`The analysis stopped: ${message(e)}`, 'error'));
  };
  button.addEventListener('click', () => start(run));
  reprocess.addEventListener('click', () => start(startRun([])));
};
