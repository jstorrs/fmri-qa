/**
 * The shared run (`@mr-qa/web-kit/core/run`) with this page's shape: an image has no preflight facts, and a series no
 * role. Every output of a series is analyzed on its own.
 */
import * as kit from '@mr-qa/web-kit/core/run';

export type { Report, ResultKey } from '@mr-qa/web-kit/core/run';

export interface FmriShape {
  readonly facts: null;
  readonly role: never;
}
export type Result = kit.Result<FmriShape>;
export type SeriesRef = kit.SeriesRef<FmriShape>;
export type Job = kit.Job<FmriShape>;
export type Run = kit.Run<FmriShape>;
export type RunEvent = kit.RunEvent<FmriShape>;

export const startRun: (series: readonly SeriesRef[]) => Run = kit.startRun;
export const step: (run: Run, event: RunEvent) => Run = kit.step;

/** There is nothing to check before analysis: Python refuses a series it cannot measure, with its reason. */
export const NO_PREFLIGHT: kit.ReadyPreflight<FmriShape> = { kind: 'ready', facts: null, warnings: [] };

const finished = (job: Job | undefined): job is Extract<Job, { status: 'converted' }> =>
  job?.status === 'converted' && job.results.length > 0 && job.results.every((r) => r.status === 'done');

/** A run of `series` that keeps each finished job of `previous`. A series matches by source within this open set. */
export const planRun = (previous: Run, series: readonly SeriesRef[]): Run => {
  const bySource = new Map(previous.jobs.map((job) => [job.series.source, job]));
  return {
    jobs: series.map((ref): Job => {
      const job = ref.source && bySource.get(ref.source);
      if (finished(job)) return job;
      if (!ref.source || !('nifti' in ref.source)) return { status: 'queued', series: ref };
      const { stem, nifti } = ref.source;
      return { status: 'converted', series: ref, messages: [], results: [
        { status: 'ready-to-analyze', preflight: { kind: 'pending' }, stem, files: nifti, dcm2niix: [] },
      ] };
    }),
  };
};

/** Whether the run has nothing left to do. */
export const isFinished = (run: Run): boolean => run.jobs.every(finished);

/** A reopened job whose unanalyzed outputs count as settled, since no preflight is coming for them. */
export const settle = (job: Job): Job => job.status !== 'converted' ? job : {
  ...job,
  results: job.results.map((r): Result => r.status === 'ready-to-analyze' && r.preflight.kind === 'pending' ? { ...r, preflight: NO_PREFLIGHT } : r),
};
