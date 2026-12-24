/**
 * What `inspect_json` gives for one run, and which image, shapes and curves show each measurement. Pure.
 * Nothing here judges a reading: the project sets no limits.
 */
import { decodeImages, type EncodedImages, type PixelImage } from '@mr-qa/web-kit/core/images';
import type { DrawnShape } from '@mr-qa/web-kit/shell/ui/image-panel';

export interface Metric {
  readonly name: string;
  readonly label: string;
  /** Null where the estimator gave no number. */
  readonly value: number | null;
  readonly decimals: number;
  readonly unit: string;
  readonly definition: string;
}
export const MAPS = {
  signal: 'Mean signal',
  sfnr: 'SFNR',
  fluctuation: 'Fluctuation noise',
  static: 'Static noise',
  ghost: 'Mean signal, brightened',
} as const;
export type MapName = keyof typeof MAPS;
/** An image already in its display range: `low` of the image is 0 in `image`, and `high` is 65535. */
export interface DisplayMap {
  readonly low: number;
  readonly high: number;
  readonly image: PixelImage;
}
type Values = readonly (number | null)[];
export interface Trace {
  readonly label: string;
  readonly values: Values;
}
export interface Curves {
  readonly time: Values;
  readonly signal: Values;
  readonly trend: Values;
  readonly residual: Values;
  readonly outliers_pct: Values;
  readonly spectrum_hz: Values;
  readonly spectrum: Values;
  readonly translation: readonly Trace[];
  readonly center: readonly Trace[];
  readonly weisskoff: { readonly width: Values; readonly measured_pct: Values; readonly ideal_pct: Values };
  readonly psf: {
    readonly unit: string;
    readonly max: number;
    readonly directions: readonly { readonly distance: Values; readonly measured: Values; readonly model_distance: Values; readonly model: Values; readonly fwhm: number | null }[];
  };
}
type Runs = readonly (readonly [row: number, col: number, length: number])[];
export interface Inspection {
  readonly scanner: string | null;
  readonly serial: string | null;
  readonly field_strength: number | null;
  readonly datetime: string | null;
  readonly series: string | null;
  readonly flip_angle: number | null;
  readonly tr: number;
  readonly te: number | null;
  readonly voxel_mm: readonly number[] | null;
  readonly matrix: readonly number[] | null;
  readonly volumes: number;
  readonly trimmed: number;
  /** The slice measured, from 0. */
  readonly slice_index: number | null;
  readonly slices: number | null;
  readonly simulated: boolean;
  /** What makes the readings doubtful, or null. */
  readonly notes: string | null;
  /** What is worth knowing and makes no reading doubtful, or null. */
  readonly remark: string | null;
  readonly metrics: readonly Metric[];
  readonly maps: Readonly<Record<MapName, DisplayMap>>;
  readonly roi: { readonly row0: number; readonly col0: number; readonly row1: number; readonly col1: number };
  /** The phantom's outline, as (column, row). */
  readonly outline: readonly (readonly [number, number])[];
  /** Null when no phase-encode axis was found. */
  readonly regions: Readonly<Record<'pe_ghost' | 'pe_signal' | 'ro_ghost' | 'ro_signal', Runs>> | null;
  readonly curves: Curves;
}

const isRecord = (x: unknown): x is Record<string, unknown> => typeof x === 'object' && x !== null && !Array.isArray(x);

/** Read `inspect_json`'s answer. Throws with the reason when the run could not be analyzed. */
export const parseInspection = (text: string): Inspection => {
  const x: unknown = JSON.parse(text);
  if (isRecord(x) && x['kind'] === 'failure') throw new Error(String(x['reason']));
  if (!isRecord(x) || x['kind'] !== 'inspection' || !isRecord(x['maps'])) throw new Error('inspect_json returned an unexpected result');
  const raw = x as unknown as Omit<Inspection, 'maps'> & { maps: Record<MapName, { low: number; high: number; pixels: EncodedImages }> };
  const maps = Object.fromEntries(Object.entries(raw.maps).map(([name, { low, high, pixels }]) => [name, { low, high, image: decodeImages(pixels)[0]! }]));
  return { ...raw, maps: maps as Record<MapName, DisplayMap> };
};

export const metricOf = ({ metrics }: Inspection, name: string): Metric | null => metrics.find((m) => m.name === name) ?? null;

/** What a measurement's image and plot show. `overlay` names the shapes drawn on the image. */
export interface Measure {
  readonly key: string;
  readonly title: string;
  /** For a narrow column. */
  readonly short: string;
  readonly what: string;
  /** The metric that stands for it, then the others it covers. */
  readonly metrics: readonly [string, ...string[]];
  readonly map: MapName;
  readonly overlay: 'roi' | 'widths' | 'ghost' | 'outline';
  readonly plot: 'signal' | 'residual' | 'weisskoff' | 'translation' | 'psf' | 'outliers';
}

export const MEASURES: readonly Measure[] = [
  {
    key: 'snr', title: 'Signal to noise', short: 'SNR', metrics: ['snr'], map: 'static', overlay: 'roi', plot: 'signal',
    what: 'Mean ROI signal over the static noise, taken from the difference of odd and even volumes.',
  },
  {
    key: 'sfnr', title: 'Signal to fluctuation noise', short: 'SFNR', metrics: ['sfnr'], map: 'sfnr', overlay: 'roi', plot: 'signal',
    what: 'Signal over its fluctuation in time, voxel by voxel, averaged over the ROI.',
  },
  {
    key: 'rdc', title: 'Radius of decorrelation', short: 'Decorrelation', metrics: ['rdc'], map: 'signal', overlay: 'widths', plot: 'weisskoff',
    what: 'ROI width, in voxels, at which averaging more voxels stops reducing the fluctuation.',
  },
  {
    key: 'drift', title: 'Drift', short: 'Drift', metrics: ['drift_pct'], map: 'signal', overlay: 'roi', plot: 'signal',
    what: 'Range of the fitted trend, as a percentage of the mean signal.',
  },
  {
    key: 'fluctuation', title: 'Fluctuation', short: 'Fluctuation', metrics: ['percent_fluctuation', 'spec_outlier'], map: 'fluctuation', overlay: 'roi', plot: 'residual',
    what: 'Fluctuation of the ROI signal once the trend is removed.',
  },
  {
    key: 'spikes', title: 'Outlier volumes', short: 'Outliers', metrics: ['outlier_max_pct', 'tc_outlier'], map: 'fluctuation', overlay: 'outline', plot: 'outliers',
    what: 'Voxels far from their own time course, in the volume that has the most of them.',
  },
  {
    key: 'ghost', title: 'Nyquist ghost', short: 'Ghost', metrics: ['ghost_pct', 'ghost_top_pct', 'ro_ghost_pct', 'acr_ghost_pct'], map: 'ghost', overlay: 'ghost', plot: 'signal',
    what: 'Signal in the phase-encode ghost regions, as a percentage of the phantom signal. The display is brightened.',
  },
  {
    key: 'motion', title: 'Motion', short: 'Motion', metrics: ['max_translation', 'max_com_displacement'], map: 'signal', overlay: 'outline', plot: 'translation',
    what: 'Apparent movement of the phantom, as from gradient heating or a drifting frequency.',
  },
  {
    key: 'smoothness', title: 'Noise smoothness', short: 'Smoothness', metrics: ['fwhm'], map: 'static', overlay: 'roi', plot: 'psf',
    what: 'Width over which neighboring voxels share noise (FWHM). The radius of decorrelation is read against it.',
  },
];

export const formatValue = ({ value, decimals }: Pick<Metric, 'value' | 'decimals'>): string =>
  value === null ? '–' : value.toFixed(decimals).replace(/^-(?=[0.]+$)/, '').replace('-', '−');

/** Three to five of the ROI widths the radius of decorrelation was read at, largest first. */
const widthsShown = ({ curves }: Inspection): number[] => {
  const widths = curves.weisskoff.width.filter((w) => w !== null && w >= 3);
  const step = Math.max(1, Math.ceil(widths.length / 5));
  return widths.reverse().filter((_, i) => i % step === 0) as number[];
};

export const shapesOf = (inspection: Inspection, overlay: Measure['overlay']): DrawnShape[] => {
  const { roi, outline, regions } = inspection;
  const size = roi.row1 - roi.row0 + 1;
  if (overlay === 'roi') return [{ type: 'rect', ...roi, label: `ROI, ${size} × ${size} voxels` }];
  if (overlay === 'outline') return outline.length > 2 ? [{ type: 'outline', points: outline, label: 'phantom outline' }] : [];
  if (overlay === 'widths') {
    return widthsShown(inspection).map((width) => {
      const inset = Math.floor((size - width) / 2);
      // A label turns a box's outline solid, so the largest alone is solid.
      return { type: 'rect', row0: roi.row0 + inset, col0: roi.col0 + inset, row1: roi.row0 + inset + width - 1, col1: roi.col0 + inset + width - 1, ...(width === size ? { label: `ROI, ${size} voxels wide` } : {}) };
    });
  }
  return regions ? [
    { type: 'region', runs: regions.ro_ghost, second: true, label: 'readout baseline' },
    { type: 'region', runs: regions.pe_ghost, label: 'phase-encode ghost' },
  ] : [];
};
