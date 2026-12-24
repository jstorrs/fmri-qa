/** Simulated sessions: the tiles on the opening screen, and the view that makes one. */
import { splitPixels } from '@mr-qa/web-kit/core/generator';
import { mountForm } from '@mr-qa/web-kit/shell/generator-form';
import { faultTiles, mountSimulator, type Simulated } from '@mr-qa/web-kit/shell/simulator';
import { drawSlice } from '@mr-qa/web-kit/shell/ui/image-panel';
import { sliceStrip } from '@mr-qa/web-kit/shell/ui/slice-strip';
import { h } from '@mr-qa/web-kit/shell/ui/h';
import {
  archiveName, centerSignal, GROUPS, percentOfMean, PRESETS, readGroundTruth, READINGS, runLabel, settledPeak, SPEC, UNSETTLED, WINDOWS, windowOf,
  type SessionSettings, type SessionSummary, type WindowName,
} from '../core/phantom-session';
import faults from '../faults.webp?inline';
import type { Python } from './python';
import type { KnownSession } from './ui/known';
import { plot, type Plot } from './ui/plot';

/** The pictures `scripts/web_faults.py` draws: one tile for each preset, in order. */
const SHEET = { url: faults, columns: 3, rows: 3 };

/** The brightness that shows a preset's fault, where the full range does not. */
const SHOWN_BY: Readonly<Record<string, WindowName>> = { noise: 'phantom', 'array-corrected': 'phantom', ghosting: 'background', spikes: 'phantom' };

const viewer = () => {
  /** Each run's images, volume by volume. */
  let session: { summary: SessionSummary; images: Uint16Array[][] } | undefined;
  let preset: string | undefined;
  let slice = 0;
  let course: Plot | undefined;
  const run = h('select', { attrs: { id: 'view-run', 'aria-label': 'Run' } });
  const window = h('select', { attrs: { id: 'view-window', 'aria-label': 'Brightness' } }, ...Object.entries(WINDOWS).map(([name, { label }]) => h('option', { attrs: { value: name } }, label)));
  const volume = h('input', { attrs: { type: 'range', id: 'view-volume', min: 1, value: 1 } });
  const canvas = h('canvas', { class: 'image block', attrs: { role: 'img' } });
  const caption = h('figcaption', { attrs: { id: 'view-caption', 'aria-live': 'polite' } });
  const chart = h('div');
  const spiked = h('p', { attrs: { id: 'spiked' } });

  const current = () => {
    const { summary, images } = session!;
    const index = Math.max(run.selectedIndex, 0);
    const info = summary.runs[index]!;
    return { info, images: images[index]!, signal: summary.expected[info.name]!['signal']!, spikes: summary.spiked_volumes[info.name]! };
  };
  const drawCourse = (): void => {
    const { info, images } = current();
    const values = percentOfMean(centerSignal(images.filter((_, i) => i % info.slices === slice), info.matrix));
    course = undefined;
    if (values.length < 2) return chart.replaceChildren();
    const numbers = values.map((_, i) => i + UNSETTLED + 1);
    course = plot({
      title: 'Signal at the center of this slice, percent of its mean', series: [{ label: 'Signal', x: numbers, y: values }], units: ['', '%'], include: [99.9, 100.1], height: 130,
      read: (i) => (values[i] === undefined ? `Volume ${i + UNSETTLED + 1} is not plotted. The first ${UNSETTLED} are brighter, and the analysis leaves them out.` : `Volume ${numbers[i]}: ${values[i].toFixed(2)} %`),
      onChoose: (i) => {
        volume.value = String(numbers[i]);
        drawVolume();
      },
    });
    chart.replaceChildren(course.element);
    course.mark(volume.valueAsNumber - 1 - UNSETTLED);
  };
  const drawVolume = (): void => {
    if (!session) return;
    const { info, images, signal } = current();
    const v = volume.valueAsNumber - 1;
    const range = windowOf(window.value as WindowName, signal, settledPeak(images, info.slices));
    const slices = images.slice(v * info.slices, (v + 1) * info.slices).map((pixels) => ({ rows: info.matrix, columns: info.matrix, pixels }));
    drawSlice(canvas, slices[slice]!, range);
    caption.textContent = `${runLabel(info.name)}, volume ${v + 1} of ${info.volumes}, slice ${slice + 1} of ${info.slices}`;
    canvas.setAttribute('aria-label', caption.textContent);
    strip.show(slices, range, slice);
    course?.mark(v - UNSETTLED);
  };
  const drawRun = (): void => {
    const { spikes } = current();
    spiked.textContent = spikes.length ? `RF spikes in the middle slice of volumes ${spikes.join(', ')}. The analysis measures that slice, so its SNR and SFNR come out lower.` : '';
    drawCourse();
    drawVolume();
  };
  const strip = sliceStrip((i) => {
    slice = i;
    drawCourse();
    drawVolume();
  });
  run.addEventListener('change', drawRun);
  window.addEventListener('change', drawVolume);
  volume.addEventListener('input', drawVolume);

  return {
    element: h('div', { class: 'stack' }, h('div', { class: 'row' }, run, window, h('label', { class: 'volume' }, 'Volume', volume)),
      h('figure', { class: 'stack tight' }, canvas, caption), spiked, chart, strip.element),
    show({ summary: json, pixels, request }: Simulated): void {
      const shown = PRESETS.matching(JSON.parse(request.args[0]!) as SessionSettings)?.key ?? 'custom';
      if (shown !== preset) window.value = SHOWN_BY[shown] ?? 'full';
      preset = shown;
      const previous = session && current().info;
      const summary = JSON.parse(json) as SessionSummary;
      session = { summary, images: splitPixels(summary.runs.map((r) => ({ shape: [r.volumes * r.slices, r.matrix, r.matrix] as const })), pixels) };
      run.replaceChildren(...summary.runs.map((r) => h('option', { attrs: { value: r.name } }, runLabel(r.name))));
      run.selectedIndex = Math.max(summary.runs.findIndex((r) => r.name === previous?.name), 0);
      const { info } = current();
      volume.max = String(info.volumes); // clamps the value when the run is shorter
      if (!previous) volume.value = String(Math.ceil(info.volumes / 2));
      // The slice the analysis measures, unless the user is comparing another one in the same protocol.
      if (previous?.slices !== info.slices) slice = Math.floor(info.slices / 2);
      drawRun();
    },
  };
};

export interface SimulateOptions {
  readonly tiles: HTMLElement;
  readonly host: HTMLElement;
  readonly python: Python;
  readonly onOpen: () => void;
  readonly onBack: () => void;
  /** Analyze a session: its ZIP, and what it was made with. */
  readonly onAnalyze: (file: File, known: KnownSession) => void;
}

const nameOf = (settings: SessionSettings): Pick<KnownSession, 'name' | 'note'> => {
  const preset = PRESETS.matching(settings);
  return preset ? { name: preset.label, note: preset.note } : { name: 'your own settings', note: 'Compare the readings with what you set.' };
};

export const mountSimulate = ({ tiles, host, python, onOpen, onBack, onAnalyze }: SimulateOptions): void => {
  const simulator = mountSimulator({
    host, python, viewer: viewer(), onBack,
    mountForm: (form, fields, changed) => {
      const controls = mountForm({ form, host: fields, spec: SPEC, presets: PRESETS, sections: GROUPS, onChange: changed });
      controls.write(SPEC.defaults);
      return {
        preset: controls.preset,
        read: () => {
          const settings = controls.read();
          return settings && { args: [JSON.stringify(settings)], name: archiveName(settings) };
        },
        load: (text) => controls.write(readGroundTruth(text)),
      };
    },
    expected: ({ summary }) => {
      const { runs, expected } = JSON.parse(summary) as SessionSummary;
      return runs.flatMap(({ name }) => READINGS.map(([key, label, write]) => [`${label}, ${runLabel(name)}`, write(expected[name]![key]!)] as const));
    },
    expectedNote: 'At the center of the phantom. Measured values differ by a few percent. Ghosting has no exact answer, because the analysis also counts background noise.',
    onAnalyze: ({ archive, summary, request }) => {
      const { expected } = JSON.parse(summary) as SessionSummary;
      onAnalyze(new File([archive], request.name, { type: 'application/zip' }), { ...nameOf(JSON.parse(request.args[0]!) as SessionSettings), expected });
    },
  });
  tiles.replaceChildren(faultTiles(SPEC.presets, SHEET, (key) => {
    onOpen();
    simulator.start(key);
  }));
};
