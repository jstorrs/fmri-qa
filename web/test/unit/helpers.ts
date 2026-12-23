import { seriesKey, type NiftiSeries, type SeriesNode } from '@mr-qa/web-kit/core/types';
import { fileSource } from '@mr-qa/web-kit/shell/source';
import type { Report } from '../../src/core/run';
import expected from '../fixtures/expected.json';

/** A record as Python writes it (test/fixtures/expected.json), under any scan name. */
export const record = (stem: string, changes: Record<string, unknown> = {}): Record<string, unknown> =>
  ({ ...expected['packages/fmri-qa-io/tests/fixtures/dicom-qa'][0]!.record, scan: `${stem}.nii.gz`, ...changes });

export const documentText = (stem: string, changes: Record<string, unknown> = {}): string =>
  `${JSON.stringify({ schema_version: 6, config: {}, requested: [`${stem}.nii.gz`], scans: [record(stem, changes)], errors: [] }, null, 2)}\n`
    .replace('"tr": 2,', '"tr": 2.0,'); // Python keeps the ".0"

export const report = (stem: string, changes: Record<string, unknown> = {}, warnings: readonly string[] = []): Report =>
  ({ kind: 'report', stem, html: `<html>${stem}`, documentText: documentText(stem, changes), resultText: '{}', warnings });

export const image = (stem: string): NiftiSeries => ({
  key: seriesKey('p', 'study', stem, null), uid: stem, number: null, description: stem, modality: 'MR', bytes: 4, slices: 3, volumes: 10, echoTimes: [], warnings: [],
  stem, study: { uid: 'study', date: null }, mr: null,
  nifti: { nifti: { name: `${stem}.nii.gz`, buf: new ArrayBuffer(4) }, sidecar: null, companions: [] },
} as unknown as NiftiSeries);

export const dicom = (uid: string): SeriesNode => ({
  key: seriesKey('p', 'study', uid, null), uid, number: 2, description: 'EPI', modality: 'MR', bytes: 3,
  instances: [{ relPath: `in/${uid}.dcm`, source: fileSource(new File(['dcm'], `${uid}.dcm`)), frames: 1 }],
} as unknown as SeriesNode);
