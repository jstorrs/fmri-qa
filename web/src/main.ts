/** Intake runs alongside Python startup. A fatal error closes intake and preserves prepared downloads. */
import '@mr-qa/web-kit/shell/qa-page.css';
import '@mr-qa/web-kit/shell/simulator.css';
import '@mr-qa/web-kit/shell/views.css';
import './page.css';
import { mountAbout } from '@mr-qa/web-kit/shell/about';
import { BOOT_STAGES, type BootStage } from '@mr-qa/web-kit/shell/pyodide-protocol';
import type { BootEvent } from '@mr-qa/web-kit/shell/python';
import { mountApp } from './shell/app';
import { mountIntake } from './shell/intake-ui';
import { isBridgeFn, type BridgeCall } from './shell/pyodide-protocol';
import { startPython } from './shell/python';

const $ = (id: string): HTMLElement => {
  const el = document.getElementById(id);
  if (!el) throw new Error(`#${id} is missing from the page`);
  return el;
};

const status = $('python-status');
const stages = $('python-stages');
const startup = $('startup');
const progress = $('python-progress') as HTMLProgressElement;
const area = mountIntake();
const diagnostics = { refused: [] as string[], violations: [] as string[] };
const nextStage: Record<BootStage, string> = {
  decode: 'Starting the local analysis engine…',
  runtime: 'Loading image-processing tools…',
  packages: 'Preparing the QA tools…',
  wheels: 'Initializing the analysis tools…',
  import: 'Finishing setup…',
  ready: 'Finishing setup…',
};

const show = (event: BootEvent): void => {
  switch (event.type) {
    case 'stage': {
      status.dataset.stage = event.name;
      status.dataset.elapsedMs = String(Math.round(event.elapsedMs));
      const row = document.createElement('li');
      row.dataset.stage = event.name;
      row.dataset.elapsedMs = String(Math.round(event.elapsedMs));
      row.textContent = `${event.name}: ${(event.elapsedMs / 1000).toFixed(1)} s`;
      stages.append(row);
      progress.value = Math.min(BOOT_STAGES.indexOf(event.name) + 1, BOOT_STAGES.length - 1);
      status.textContent = nextStage[event.name];
      return;
    }
    case 'ready':
      $('python-contract').textContent = event.contract;
      status.textContent = 'Analysis tools ready.';
      progress.value = progress.max;
      startup.hidden = true;
      break;
    case 'failed':
      $('python-error').textContent = event.reason.message;
      status.textContent = 'The analysis tools could not start.';
      $('python-help').textContent = 'Reload the page to try again. Startup details are available below.';
      progress.hidden = true;
      break;
    case 'crashed':
      $('python-error').textContent = event.reason.message;
      status.textContent = 'Python stopped. Reload the page to start it again.';
      startup.hidden = false;
      progress.hidden = true;
      $('python-help').textContent = 'You can still download files already prepared below.';
      break;
    case 'refused':
      diagnostics.refused.push(event.url);
      return;
    case 'violation':
      diagnostics.violations.push(`${event.directive} ${event.blocked}`);
      return;
  }
  document.body.dataset.python = event.type;
  // Also refreshes the run controls on every lifecycle transition.
  area.setEnabled(event.type === 'ready');
};

const python = startPython(show);
python.ready.catch(() => {}); // reported through `show`

mountApp(area, python);
$('workflow').hidden = false;
mountAbout($('about') as HTMLDetailsElement, $('notices'));

/** Test-facing: the e2e tests run one bridge call and read the worker's diagnostics. Not an API of the page. */
const testHooks = {
  call: (...call: BridgeCall): Promise<string> => {
    if (!isBridgeFn(call[0])) return Promise.reject(new Error(`unknown bridge function ${String(call[0])}`));
    return python.call(...call);
  },
  diagnostics: () => structuredClone(diagnostics),
};
declare global {
  interface Window {
    __fmriqa: typeof testHooks;
  }
}
window.__fmriqa = testHooks;
