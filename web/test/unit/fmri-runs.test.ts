import type { MrHeader, StudySeries } from '@mr-qa/web-kit/core/types';
import { expect, test } from 'vitest';
import { fmriRuns, looksLikeFmri } from '../../src/core/fmri-runs';

/** `volumes` of `slices` files each, as a scanner writes them. A mosaic is one file for each volume. */
const dicom = (volumes: number, slices: number, mr: Partial<MrHeader>, description = ''): StudySeries => ({
  key: description, description,
  instances: Array.from({ length: volumes * slices }, (_, i) => ({ frames: 1, mr: { ...mr, imagePositionPatient: [0, 0, 4 * (i % slices)] } })),
}) as unknown as StudySeries;
const nifti = (volumes: number | null, description = ''): StudySeries => ({ key: description, description, nifti: {}, volumes, mr: {} }) as unknown as StudySeries;

test('time series of echo-planar images are fMRI runs', () => {
  expect(looksLikeFmri(dicom(200, 1, { scanningSequence: 'EP', sequenceName: '*epfid2d1_64' }))).toBe(true);
  expect(looksLikeFmri(dicom(100, 30, { scanningSequence: 'EP\\GR' }))).toBe(true);
  expect(looksLikeFmri(dicom(100, 30, { scanningSequence: null, pulseSequenceName: 'FEEPI' }))).toBe(true);
  expect(looksLikeFmri(nifti(200))).toBe(true);
});

test('the other series of a session are not', () => {
  expect(looksLikeFmri(dicom(1, 192, { scanningSequence: 'GR', sequenceName: '*fl2d1' }))).toBe(false);
  expect(looksLikeFmri(dicom(64, 3, { scanningSequence: 'GR', sequenceName: '*fl2d1' }))).toBe(false);
  expect(looksLikeFmri(dicom(1, 60, { scanningSequence: 'EP' }))).toBe(false);
  expect(looksLikeFmri(dicom(102, 1, { scanningSequence: 'EP', sequenceName: 'ep_b1000#1' }))).toBe(false);
  expect(looksLikeFmri(nifti(102, 'ABCD_dMRI'))).toBe(false);
  expect(looksLikeFmri(nifti(1))).toBe(false);
  expect(looksLikeFmri(nifti(null))).toBe(false);
});

test('they are picked out of every study', () => {
  expect([...fmriRuns([[nifti(200, 'a'), nifti(1, 'b')], [nifti(100, 'c')]])]).toEqual(['a', 'c']);
});
