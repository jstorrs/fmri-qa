/** The FBIRN simulator (phantom.html): a form, a worker that runs `fmriqa_phantom`, a viewer and a download. */
import '@mr-qa/web-kit/shell/generator.css';
import './phantom.css';
import { mountForm } from '@mr-qa/web-kit/shell/generator-form';
import { byId, mountGeneratorPage, type Diagnostics } from '@mr-qa/web-kit/shell/generator-page';
import { h } from '@mr-qa/web-kit/shell/ui/h';
import { archiveName, GROUPS, PRESETS, READINGS, readGroundTruth, runLabel, SPEC, type SessionSummary } from './core/phantom-session';
import PhantomWorker from './phantom.worker.ts?worker&inline';
import { mountViewer } from './shell/phantom-viewer';

const viewer = mountViewer();
const form = mountForm({
  form: byId<HTMLFormElement>('settings'),
  host: byId('fields'),
  spec: SPEC,
  presets: PRESETS,
  sections: GROUPS,
  onChange: () => page?.changed(),
});

const showExpected = ({ runs, expected, spiked_volumes: spiked }: SessionSummary): void => {
  byId('expected').replaceChildren(
    h('thead', {}, h('tr', {}, h('th'), ...runs.map((r) => h('th', { attrs: { scope: 'col' } }, runLabel(r.name))))),
    h('tbody', {}, ...READINGS.map(([key, label, write]) =>
      h('tr', { data: { reading: key } }, h('th', { attrs: { scope: 'row' } }, label), ...runs.map((r) => h('td', {}, write(expected[r.name]![key]!)))))),
  );
  const lists = runs.filter((r) => spiked[r.name]!.length > 0).map((r) => `${runLabel(r.name)}: ${spiked[r.name]!.join(', ')}`);
  byId('spiked').hidden = lists.length === 0;
  byId('spiked').textContent = `Volumes with a spike in the middle slice. ${lists.join('. ')}. The QA measures that slice, so its SNR and SFNR come out lower.`;
};

let page: ReturnType<typeof mountGeneratorPage> | undefined;
page = mountGeneratorPage({
  worker: new PhantomWorker(),
  generating: 'Simulating the scans…',
  generateFirst: false,
  read: () => {
    const settings = form.read();
    return settings && { args: [JSON.stringify(settings)], name: archiveName(settings) };
  },
  load: (text) => form.write(readGroundTruth(text)),
  show: (json, pixels, archive) => {
    const summary = JSON.parse(json) as SessionSummary;
    viewer.show(summary, pixels);
    showExpected(summary);
    const { length } = summary.runs;
    byId('download-note').textContent = `${length} ${length === 1 ? 'run' : 'runs'}, ${(archive.size / 1e6).toFixed(0)} MB`;
  },
});
form.write(SPEC.defaults);

/** Test-facing: the e2e tests read the worker's diagnostics. Not an API of the page. */
declare global {
  interface Window {
    __phantom: { diagnostics: () => Diagnostics };
  }
}
const { diagnostics } = page;
window.__phantom = { diagnostics };
