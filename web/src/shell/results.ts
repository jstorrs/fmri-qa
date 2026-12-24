/** The finished runs and their inspections, shared by the views that draw them. */
import { mountInspections, type Loaded } from '@mr-qa/web-kit/shell/inspections';
import type { Files } from '@mr-qa/web-kit/core/run';
import type { Report } from '../core/run';
import { MEASURES, parseInspection, type Inspection, type Measure } from '../core/inspection';
import type { Python } from './python';

export interface DoneRun {
  readonly stem: string;
  readonly description: string;
  readonly files: Files;
  readonly report: Report;
}

/** What the views share: the runs, their images as they arrive, and what the user is looking at. */
export interface Results {
  readonly runs: readonly DoneRun[];
  readonly measure: Measure;
  /** The run looked at. Null only when there are none. */
  readonly run: DoneRun | null;
  /** A run's images and readings, or undefined while they are read. */
  loaded(run: DoneRun): Loaded<Inspection> | undefined;
  inspection(run: DoneRun): Inspection | null;
  choose(run: DoneRun, measure?: Measure): void;
  replace(runs: readonly DoneRun[]): void;
}

const DEFAULT_MEASURE = MEASURES.find((m) => m.key === 'sfnr')!;

export const mountResults = (python: Python, changed: () => void): Results => {
  let runs: readonly DoneRun[] = [];
  let measure = DEFAULT_MEASURE;
  let chosen: Report | null = null;
  const inspections = mountInspections({
    ask: async (...image) => {
      await python.ready;
      return python.call('inspect_json', image);
    },
    parse: parseInspection,
    changed,
  });
  return {
    get runs() { return runs; },
    get measure() { return measure; },
    get run() { return runs.find((r) => r.report === chosen) ?? runs[0] ?? null; },
    loaded: (run) => inspections.loaded(run.report),
    inspection: (run) => inspections.of(run.report),
    choose(run, next = measure) {
      [chosen, measure] = [run.report, next];
      changed();
    },
    replace(next) {
      runs = next;
      if (!runs.length) [measure, chosen] = [DEFAULT_MEASURE, null];
      inspections.show(runs);
      changed();
    },
  };
};

export const flipOf = (inspection: Inspection | null): string => (inspection?.flip_angle == null ? '' : `${inspection.flip_angle}°`);

/** A run's name and what tells it apart from the others open. */
export const runNames = (results: Results, run: DoneRun): { readonly name: string; readonly detail: string } => {
  const inspection = results.inspection(run);
  const name = run.description || run.stem;
  const flip = flipOf(inspection);
  const date = inspection?.datetime?.slice(0, 10) ?? '';
  const detail = [flip && `${flip} run`, date].filter(Boolean).join(', ');
  const alike = results.runs.some((other) => other !== run && (other.description || other.stem) === name);
  return { name, detail: alike && run.stem !== name ? [run.stem, detail].filter(Boolean).join(', ') : detail };
};
