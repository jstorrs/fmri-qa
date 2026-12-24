/** The page's views, and what moves between them: finished runs and the simulated session. */
import { mountReports } from '@mr-qa/web-kit/shell/ui/reports';
import { formatDate } from '@mr-qa/web-kit/shell/ui/format';
import { icon } from '@mr-qa/web-kit/shell/ui/status';
import { h } from '@mr-qa/web-kit/shell/ui/h';
import { mountViews } from '@mr-qa/web-kit/shell/views';
import type { Inspection } from '../core/inspection';
import type { IntakeArea } from './intake-ui';
import type { Python } from './python';
import { mountResults, runNames } from './results';
import { mountRun } from './run';
import { mountSimulate } from './simulate';
import { mountCompare } from './ui/compare';
import { mountInspect } from './ui/inspect';
import { mountKnown, type KnownSession } from './ui/known';

const $ = <T extends HTMLElement>(id: string): T => {
  const el = document.getElementById(id);
  if (!el) throw new Error(`#${id} is missing from the page`);
  return el as T;
};

const TITLE = 'fMRI phantom QA';
const scannerName = ({ scanner, field_strength: field }: Inspection): string => [scanner ?? 'Unknown scanner', field && `${field} T`].filter(Boolean).join(', ');

export const mountApp = (area: IntakeArea, python: Python): void => {
  const results = mountResults(python, () => refresh());
  /** The session the simulator just made, from when it is opened until other scans are. */
  let simulated: KnownSession | null = null;
  const known = (): KnownSession | null => (results.runs.length ? simulated : null);
  const hasRuns = (): boolean => results.runs.length > 0;

  const reports = mountReports($('report'), $<HTMLIFrameElement>('preview'), () => results.runs.map((run) => {
    const { name, detail } = runNames(results, run);
    return { id: run.stem, label: [name, detail].filter(Boolean).join(', '), stem: run.stem, html: run.report.html };
  }));
  const views = mountViews($('app-views'), [
    { id: 'open', label: 'Open', element: $('open'), available: () => true },
    { id: 'simulator', label: null, element: $('simulator'), available: () => true },
    { id: 'known', label: 'Known answers', element: $('known'), available: () => known() !== null, draw: mountKnown($('known'), results, known, { inspect: () => views.show('inspect'), change: () => views.show('simulator') }) },
    { id: 'inspect', label: 'Inspect', element: $('inspect'), available: hasRuns, draw: mountInspect($('inspect'), results, () => views.show('open')) },
    { id: 'compare', label: 'Compare runs', element: $('compare'), available: () => results.runs.length > 1, draw: mountCompare($('compare'), results, python, () => views.show('inspect')) },
    { id: 'report', label: 'Report', element: $('report'), available: hasRuns, draw: () => reports.draw() },
  ]);

  const warnings = $<HTMLButtonElement>('warnings');
  const header = (): void => {
    const { run, runs } = results;
    const inspection = run && results.inspection(run);
    $('app-title').textContent = inspection ? scannerName(inspection) : TITLE;
    const date = inspection?.datetime ? formatDate(inspection.datetime.slice(0, 10).replaceAll('-', '')) : '';
    $('app-context').textContent = run ? [`${runs.length} ${runs.length === 1 ? 'run' : 'runs'}`, date].filter(Boolean).join(', ') : 'Stability over a time series';
    $('simulated').hidden = !runs.some((r) => results.inspection(r)?.simulated);
    const doubtful = runs.find((r) => r.report.warnings.length > 0 || results.inspection(r)?.notes);
    warnings.hidden = !run;
    warnings.disabled = !doubtful;
    warnings.dataset['warnings'] = String(Boolean(doubtful));
    warnings.replaceChildren(icon(doubtful ? 'marginal' : 'pass'), h('span', {}, doubtful ? 'Analysis warnings' : 'No analysis warnings'));
    warnings.onclick = () => {
      if (doubtful) results.choose(doubtful);
      views.show('inspect');
    };
  };
  function refresh(): void {
    header();
    views.refresh();
  }

  let opened = 0; // changes with every set of scans, so an answer about old ones is not used
  area.onChange(() => {
    if (area.phase() !== 'scanning') return;
    opened++;
    simulated = null;
    if (views.current !== 'open') views.show('open');
  });
  mountRun(area, python, {
    onResults: results.replace,
    onFinished: () => views.show(known() ? 'known' : 'inspect'),
    onPreview: ({ stem }) => {
      reports.choose(stem);
      views.show('report');
    },
  });

  mountSimulate({
    tiles: $('simulate-tiles'), host: $('simulator'), python,
    onOpen: () => views.show('simulator'), onBack: () => views.show('open'),
    onAnalyze: (file, session) => {
      views.show('open');
      const opening = area.openFiles([file]);
      const mine = opened;
      void opening.then(() => {
        if (mine !== opened) return;
        simulated = session;
        $('select-all').click();
        $('run').click();
      });
    },
  });
  refresh();
};
