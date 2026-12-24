/** One measurement of one run as the views draw it: the image it was read from, and the curve behind it. */
import { imagePanel } from '@mr-qa/web-kit/shell/ui/image-panel';
import { MAPS, shapesOf, type Inspection, type MapName, type Measure } from '../../core/inspection';
import { plot, type Series } from './plot';

/** The images arrive already in their display range. */
export const DISPLAYED = { low: 0, high: 65535 };

export const measureImage = (inspection: Inspection, measure: Measure, map: MapName = measure.map): HTMLElement =>
  imagePanel({
    slice: inspection.maps[map].image, window: DISPLAYED, shapes: shapesOf(inspection, measure.overlay),
    alt: `${MAPS[map]} of the slice measured, with where ${measure.title.toLowerCase()} was read. ${measure.what}`,
  });

const number = (v: number | null | undefined, digits: number): string => (v == null ? '–' : v.toFixed(digits).replace('-', '−'));

export const measurePlot = (inspection: Inspection, kind: Measure['plot'], options: { readonly title?: string; readonly height?: number } = {}): HTMLElement => {
  const { curves, trimmed, metrics } = inspection;
  /** Volumes are numbered as acquired, from 1. */
  const when = (i: number): string => `Volume ${i + trimmed + 1}, ${number(curves.time[i], 1)} s`;
  const overTime = (label: string, y: Series['y'], tone?: Series['tone']): Series => ({ label, x: curves.time, y, ...(tone ? { tone } : {}) });
  const draw = (title: string, rest: Omit<Parameters<typeof plot>[0], 'title'>): HTMLElement => plot({ title, ...rest, ...options }).element;
  const unit = metrics.find((m) => m.name === 'max_translation')?.unit ?? 'mm';
  switch (kind) {
    case 'signal':
      return draw('Mean ROI signal over the run, with its fitted trend', {
        series: [overTime('ROI signal', curves.signal), overTime('Trend', curves.trend, 'trend')], units: ['s', ''],
        read: (i) => `${when(i)}: signal ${number(curves.signal[i], 1)}, trend ${number(curves.trend[i], 1)}`,
      });
    case 'residual':
      return draw('Mean ROI signal with the trend removed', {
        series: [overTime('Residual', curves.residual)], units: ['s', ''], include: [0],
        read: (i) => `${when(i)}: ${number(curves.residual[i], 2)}`,
      });
    case 'outliers':
      return draw('Outlier voxels in each volume', {
        series: [overTime('Outliers', curves.outliers_pct)], units: ['s', '%'], include: [0, 1],
        read: (i) => `${when(i)}: ${number(curves.outliers_pct[i], 2)} %`,
      });
    case 'translation': {
      const [a, b] = curves.translation;
      return draw(`Shift of the phantom from its mean position, ${unit}`, {
        series: [overTime(a!.label, a!.values), overTime(b!.label, b!.values, 'second')], units: ['s', ''], include: [-0.02, 0.02],
        read: (i) => `${when(i)}: ${a!.label.toLowerCase()} ${number(a!.values[i], 3)} ${unit}, ${b!.label.toLowerCase()} ${number(b!.values[i], 3)} ${unit}`,
      });
    }
    case 'weisskoff': {
      const { width, measured_pct: measured, ideal_pct: ideal } = curves.weisskoff;
      return draw('Fluctuation against ROI width in voxels', {
        series: [{ label: 'Measured', x: width, y: measured }, { label: 'Ideal', x: width, y: ideal, tone: 'reference' }], units: ['', '%'], log: true,
        read: (i) => `${width[i]} voxels wide: ${number(measured[i], 3)} %, ideal ${number(ideal[i], 3)} %`,
      });
    }
    case 'psf': {
      const [a, b] = curves.psf.directions;
      const [first, second] = curves.translation.map((t) => t.label);
      const inRange = (x: Series['x'], y: Series['y']): Pick<Series, 'x' | 'y'> => ({ x: x.filter((v) => v !== null && v <= curves.psf.max), y: y.filter((_, i) => x[i] != null && x[i]! <= curves.psf.max) });
      return draw(`Shared noise against distance, ${curves.psf.unit}. Lines are the fit, points the measurement.`, {
        series: [
          { label: `${first} ${number(a!.fwhm, 2)} ${curves.psf.unit}`, x: a!.model_distance, y: a!.model },
          { label: `${second} ${number(b!.fwhm, 2)} ${curves.psf.unit}`, x: b!.model_distance, y: b!.model, tone: 'second' },
          { label: `${first}, measured`, ...inRange(a!.distance, a!.measured), points: true },
          { label: `${second}, measured`, ...inRange(b!.distance, b!.measured), points: true, tone: 'second' },
        ], units: ['', ''], include: [0, 1],
        read: (i) => `${number(a!.model_distance[i], 2)} ${curves.psf.unit}: ${first!.toLowerCase()} ${number(a!.model[i], 2)}, ${second!.toLowerCase()} ${number(b!.model[i], 2)}`,
      });
    }
  }
};
