/** Shows a simulated session: a run, a volume and a slice of it, and the signal over the run. */
import { splitPixels } from '@mr-qa/web-kit/core/generator';
import { byId } from '@mr-qa/web-kit/shell/generator-page';
import { mountSliceViewer } from '@mr-qa/web-kit/shell/slice-viewer';
import { h } from '@mr-qa/web-kit/shell/ui/h';
import { centerSignal, runLabel, settledPeak, WINDOWS, windowOf, type SessionSummary, type WindowName } from '../core/phantom-session';
import { mountTimeCourse } from './phantom-chart';

export interface SessionViewer {
  show(summary: SessionSummary, pixels: ArrayBuffer): void;
}

export const mountViewer = (): SessionViewer => {
  const run = byId<HTMLSelectElement>('view-run');
  const window = byId<HTMLSelectElement>('view-window');
  const volume = byId<HTMLInputElement>('view-volume');
  /** Each run's images, volume by volume. */
  let session: { summary: SessionSummary; images: Uint16Array[][] } | undefined;

  for (const [name, { label }] of Object.entries(WINDOWS)) window.append(h('option', { attrs: { value: name } }, label));

  const current = () => {
    const { summary, images } = session!;
    const index = Math.max(run.selectedIndex, 0);
    return { info: summary.runs[index]!, images: images[index]!, signal: summary.expected[summary.runs[index]!.name]!['signal']! };
  };

  const plot = (): void => {
    const { info, images } = current();
    chart.show(centerSignal(images.filter((_, i) => i % info.slices === slices.slice), info.matrix));
  };

  const drawVolume = (): void => {
    const { info, images, signal } = current();
    const v = volume.valueAsNumber - 1;
    slices.show(
      {
        name: `${runLabel(info.name)}, volume ${v + 1} of ${info.volumes}`,
        rows: info.matrix, columns: info.matrix,
        slices: images.slice(v * info.slices, (v + 1) * info.slices),
      },
      windowOf(window.value as WindowName, signal, settledPeak(images, info.slices)),
    );
    chart.mark(v);
  };

  const slices = mountSliceViewer({ canvas: byId<HTMLCanvasElement>('image'), caption: byId('caption'), strip: byId('strip'), onSelect: plot });
  const chart = mountTimeCourse(byId('chart'), byId('chart-readout'), (v) => {
    volume.value = String(v + 1);
    drawVolume();
  });

  run.addEventListener('change', () => {
    drawVolume();
    plot();
  });
  window.addEventListener('change', drawVolume);
  volume.addEventListener('input', drawVolume);

  return {
    show(summary, pixels) {
      const previous = session && current().info;
      session = { summary, images: splitPixels(summary.runs.map((r) => ({ shape: [r.volumes * r.slices, r.matrix, r.matrix] as const })), pixels) };
      run.replaceChildren(...summary.runs.map((r) => h('option', { attrs: { value: r.name } }, runLabel(r.name))));
      run.selectedIndex = Math.max(summary.runs.findIndex((r) => r.name === previous?.name), 0);
      const { info } = current();
      volume.max = String(info.volumes); // clamps the value when the run is shorter
      if (!previous) volume.value = String(Math.ceil(info.volumes / 2));
      drawVolume();
      // The slice the QA measures, unless the user is comparing another one in the same protocol.
      if (previous?.slices !== info.slices) slices.select(Math.floor(info.slices / 2));
      plot();
    },
  };
};
