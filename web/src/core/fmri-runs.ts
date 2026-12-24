/** Which of the opened series look like fMRI runs, so that they start out checked. Any other can still be checked. Pure. */
import { sequenceNames } from '@mr-qa/web-kit/core/acquisition-matrix';
import { seriesMetadata, type MrHeader, type SeriesKey, type StudySeries } from '@mr-qa/web-kit/core/types';

/** Fewer volumes than this are a reference or a short diffusion series. No QA run is so short. */
const MIN_VOLUMES = 20;
const DIFFUSION = /ep_b\d|diff|dwi|dti|dmri/i;
const ECHO_PLANAR = /ep2d|epfid|epi/i;

/** Every frame counted against the slice positions there are. Siemens mosaics hold a volume each, all at one position. */
const volumesOf = (s: StudySeries): number => {
  if ('nifti' in s) return s.volumes ?? 0;
  const frames = s.instances.flatMap((i): readonly (MrHeader | undefined)[] => i.frameHeaders ?? [i.mr]);
  const positions = new Set(frames.map((mr) => mr?.imagePositionPatient?.map((x) => x.toFixed(2)).join()));
  return s.instances.reduce((n, i) => n + i.frames, 0) / Math.max(1, positions.size);
};

export const looksLikeFmri = (s: StudySeries): boolean => {
  const { mr } = seriesMetadata(s);
  const names = `${sequenceNames(mr)} ${mr?.protocolName ?? ''} ${s.description}`;
  if (volumesOf(s) < MIN_VOLUMES || DIFFUSION.test(names)) return false;
  // An image already converted may come without the sidecar that names its sequence.
  return 'nifti' in s || /\bEP\b/.test(mr?.scanningSequence ?? '') || ECHO_PLANAR.test(names);
};

export const fmriRuns = (studies: readonly (readonly StudySeries[])[]): Set<SeriesKey> =>
  new Set(studies.flat().filter(looksLikeFmri).map((s) => s.key));
