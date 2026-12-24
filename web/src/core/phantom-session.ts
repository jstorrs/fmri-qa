/** The simulator page's settings, and what it works out from the images. Pure. */
import { presetsOf, readGroundTruth as read, type DisplayWindow, type FieldGroup, type FormSpec, type NumberField } from '@mr-qa/web-kit/core/generator';
import form from '../generated/phantom.json';

/** `fmriqa_phantom.session.SessionSettings` as JSON. */
export type SessionSettings = typeof form.defaults;

export const SPEC = form as unknown as FormSpec<SessionSettings>;

/** A preset is a scanner's fault: it leaves what is scanned, and how, as it is. */
export const PRESETS = presetsOf(SPEC, ['protocol', 'field_t', 'volumes', 'diameter_mm', 't1_ms', 't2star_ms', 'seed']);

const number = (name: keyof SessionSettings, label: string, unit: string, step: number, help?: string, whole = false): NumberField => ({
  kind: 'number', name, label, unit, step, whole, ...(help === undefined ? {} : { help }),
});

/** The form's groups, in order. */
export const GROUPS: readonly FieldGroup[] = [
  {
    title: 'Protocol',
    fields: [
      {
        kind: 'choice', name: 'protocol', label: 'FBIRN protocol', wide: true,
        options: [
          ['fbirn', '2007 on: 30 slices, 77° and 10° runs'],
          ['first-birn', '2003 to 2006: 27 slices, one 90° run'],
        ],
      },
      {
        kind: 'choice', name: 'field_t', label: 'Field strength',
        options: [['3', '3 T'], ['1.5', '1.5 T']],
        help: 'Recorded in the sidecar. The older protocol also uses TE 40 ms at 1.5 T.',
      },
      number('volumes', 'Volumes per run', '', 1, 'FBIRN uses 200.', true),
    ],
  },
  {
    title: 'Scanner',
    fields: [
      number('snr', 'SNR', '', 10, 'Signal over thermal noise in the first run. The 10° run has the same noise and less signal.'),
      number('instability_pct', 'Instability', '%', 0.025, 'Random gain change from volume to volume.'),
      number('drift_pct', 'Signal drift', '%', 0.1, 'First volume to last.'),
      number('ghost_pct', 'Ghost brightness', '%', 0.5),
      {
        kind: 'choice', name: 'coil', label: 'Head coil', wide: true,
        options: [
          ['uniform', 'Uniform, no shading'],
          ['8-channel', '8-channel array'],
          ['32-channel', '32-channel array'],
          ['64-channel', '64-channel array'],
        ],
        help: 'Array coils are brightest near the edge, more so with more channels.',
      },
      number('coil_correction_pct', 'Coil correction', '%', 5, 'How much of the coil shading the scanner evens out.'),
      number('shift_mm', 'Shift', 'mm', 0.5, 'Along phase encoding, first volume to last.'),
      number('spikes', 'RF spikes', '', 1, 'Volumes hit in each run, in the middle slice.', true),
    ],
  },
  {
    title: 'Phantom',
    fields: [
      number('diameter_mm', 'Diameter', 'mm', 1, 'FBIRN papers give both 170 and 175 mm.'),
      number('t1_ms', 'T1 of the gel', 'ms', 10, 'Default: gray matter at 3 T. Not measured in the gel.'),
      number('t2star_ms', 'T2* of the gel', 'ms', 5, 'Default: assumed. Blurs along phase encoding.'),
    ],
  },
  {
    title: 'Noise',
    fields: [number('seed', 'Seed', '', 1, 'The same settings and seed give the same files.', true)],
  },
];

/** Read the settings out of a downloaded `ground-truth.json`. Throws, saying what is wrong, for anything else. */
export const readGroundTruth = (text: string): SessionSettings => read(text, 'fmri-qa-phantom', SPEC.defaults).settings;

/** The ZIP's name: what it is, the protocol, the preset it matches (or `custom`) and the seed. */
export const archiveName = (settings: SessionSettings): string =>
  `simulated-${settings.protocol}_${PRESETS.matching(settings)?.key ?? 'custom'}_seed${settings.seed}.zip`;

export interface RunSummary {
  readonly name: string;
  readonly volumes: number;
  readonly slices: number;
  readonly matrix: number;
}

/** `fmriqa_phantom.page.GeneratedSession.summary_json`. */
export interface SessionSummary {
  readonly runs: readonly RunSummary[];
  readonly expected: Readonly<Record<string, Readonly<Record<string, number>>>>;
  readonly spiked_volumes: Readonly<Record<string, readonly number[]>>;
}

/** `fbirn_flip77` as `77° run`. */
export const runLabel = (name: string): string => `${name.replace(/^.*_flip/, '')}° run`;

/** Each expected reading's label and how it is written, in the order the page lists them. */
export const READINGS: readonly (readonly [key: string, label: string, write: (value: number) => string])[] = [
  ['snr', 'SNR', (v) => v.toFixed(0)],
  ['sfnr', 'SFNR', (v) => v.toFixed(0)],
  ['drift_pct', 'Drift', (v) => `${v.toFixed(2)} %`],
  ['instability_pct', 'Instability', (v) => `${v.toFixed(3)} %`],
];

/** Display windows, as fractions of the run's steady signal at the center. */
export const WINDOWS = {
  full: { label: 'Full range', low: 0, high: 1.25 },
  phantom: { label: 'Phantom', low: 0.9, high: 1.15 },
  background: { label: 'Background', low: 0, high: 0.08 },
} as const;
export type WindowName = keyof typeof WINDOWS;

/** `peak`: the run's brightest voxel. The full range reaches it, as an array coil makes the edge several times brighter. */
export const windowOf = (name: WindowName, signal: number, peak: number): DisplayWindow => {
  const { low, high } = WINDOWS[name];
  return { low: low * signal, high: name === 'full' ? Math.max(high * signal, peak) : high * signal };
};

/** The highest value in a run's last volume, when the magnetization has settled. */
export const settledPeak = (images: readonly Uint16Array[], slices: number): number =>
  images.slice(-slices).reduce((high, image) => image.reduce((a, b) => Math.max(a, b), high), 0);

/** The side of the region the QA averages over, in voxels. */
const ROI = 21;

/** The mean signal of the QA's central region in each image. */
export const centerSignal = (images: readonly Uint16Array[], matrix: number): number[] => {
  // The phantom's center is voxel matrix/2 from the left and, as the rows run down from +y, one short of that from the top.
  const [left, top] = [matrix / 2 - (ROI - 1) / 2, matrix / 2 - 1 - (ROI - 1) / 2];
  return images.map((image) => {
    let sum = 0;
    for (let row = top; row < top + ROI; row++) for (let column = left; column < left + ROI; column++) sum += image[row * matrix + column]!;
    return sum / ROI ** 2;
  });
};

/** Volumes left off the chart: they are far brighter, before the magnetization settles, and the QA drops them too. */
export const UNSETTLED = 2;

/** `signal` from volume `UNSETTLED` on, as percent of the mean of that part. */
export const percentOfMean = (signal: readonly number[]): number[] => {
  const settled = signal.slice(UNSETTLED);
  const mean = settled.reduce((a, b) => a + b, 0) / settled.length;
  return settled.map((v) => (mean > 0 ? (100 * v) / mean : 0));
};

/** Two to five round tick values covering `values`, and at least 0.2 apart from end to end. */
export const ticksFor = (values: readonly number[]): number[] => {
  let [low, high] = [Math.min(...values), Math.max(...values)];
  if (high - low < 0.2) [low, high] = [(low + high) / 2 - 0.1, (low + high) / 2 + 0.1];
  const rough = (high - low) / 3;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= rough)!;
  const first = Math.floor(low / step + 1e-9);
  const last = Math.ceil(high / step - 1e-9);
  return Array.from({ length: last - first + 1 }, (_, i) => Number(((first + i) * step).toPrecision(8)));
};
