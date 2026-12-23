import { describe, expect, test } from 'vitest';
import { isRunning } from '@mr-qa/web-kit/core/run';
import { NO_PREFLIGHT, isFinished, planRun, settle, startRun, type Job, type Result, type SeriesRef } from '../../src/core/run';
import { dicom, image, report } from './helpers';

const ref = (source: NonNullable<SeriesRef['source']>): SeriesRef => ({ uid: source.uid, label: source.uid, source });
const done = (stem: string): Result => ({
  status: 'done', stem, files: image(stem).nifti, dcm2niix: [], preflight: NO_PREFLIGHT, report: report(stem),
});
const failed = (stem: string): Result => ({
  status: 'failed', stem, files: image(stem).nifti, dcm2niix: [], preflight: NO_PREFLIGHT, cause: { kind: 'cancelled', reason: 'Cancelled before analysis.' },
});
const job = (series: SeriesRef, ...results: Result[]): Job => ({ status: 'converted', series, messages: [], results });

describe('planRun', () => {
  const [a, b, c] = ['a', 'b', 'c'].map((uid) => ref(dicom(uid))) as [SeriesRef, SeriesRef, SeriesRef];

  test('keeps finished series, with every output, in the new selection order', () => {
    const [first, second] = [job(a, done('a_e1'), done('a_e2')), job(b, done('b'))];
    const planned = planRun({ jobs: [first, second] }, [b, c, a]);
    expect(planned.jobs[0]).toBe(second);
    expect(planned.jobs[1]).toEqual({ status: 'queued', series: c });
    expect(planned.jobs[2]).toBe(first);
    expect(isFinished(planned)).toBe(false);
    expect(isFinished(planRun({ jobs: [first, second] }, [a]))).toBe(true);
  });

  test('runs a series again when any output has no report, or when it gave none', () => {
    expect(planRun({ jobs: [job(a, done('a_e1'), failed('a_e2')), job(b)] }, [a, b]).jobs.map((j) => j.status)).toEqual(['queued', 'queued']);
  });

  test('an image needs no conversion', () => {
    const [planned] = planRun(startRun([]), [ref(image('scan'))]).jobs;
    expect(planned?.status === 'converted' && planned.results).toMatchObject([{ status: 'ready-to-analyze', stem: 'scan', preflight: { kind: 'pending' } }]);
  });
});

test('a reopened series without a report does not leave the page running', () => {
  const pending: Result = { status: 'ready-to-analyze', stem: 'a', files: image('a').nifti, dcm2niix: [], preflight: { kind: 'pending' } };
  const reopened = job(ref(dicom('a')), pending, done('b'));
  expect(isRunning({ jobs: [reopened] })).toBe(true);
  expect(isRunning({ jobs: [settle(reopened)] })).toBe(false);
});
