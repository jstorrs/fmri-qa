/** One converted output under its series: its state, notes and downloads. */
import { resultStatus } from '@mr-qa/web-kit/core/lifecycle';
import { h } from '@mr-qa/web-kit/shell/ui/h';
import { RESULT_STATUS, list, openReport, resultButtons, resultNotes, type ResultActions as Actions } from '@mr-qa/web-kit/shell/ui/results';
import { formatMetric, metricsOf } from '../../core/record';
import type { FmriShape, Job, Report, Result } from '../../core/run';

export type ResultActions = Actions<FmriShape>;

/** Opens the report. The metrics beside it carry no verdict: the project sets no limits. */
export const reportButton = (report: Report, index?: number): HTMLElement => {
  const m = metricsOf(report);
  const label = `Open report for ${report.stem} in a new tab`;
  return h('div', { class: 'report-link' },
    h('button', {
      class: 'verdict', data: { stem: report.stem }, attrs: { type: 'button', title: label, 'aria-label': label },
      on: { click: () => openReport(report) },
    }, index === undefined ? 'Report' : `${index}. Report`),
    h('small', { class: 'muted block' }, `SNR ${formatMetric(m.snr, 1)} · SFNR ${formatMetric(m.sfnr, 1)}`));
};

export const resultView = (job: Job, r: Result, actions: ResultActions, canZip: boolean): HTMLDivElement => {
  const status = resultStatus(r);
  const { cause, reason, warnings } = resultNotes(r);
  return h('div', {
    class: 'result',
    data: {
      series: job.series.uid, stem: r.stem, status,
      dcm2niixFiles: JSON.stringify(r.dcm2niix),
      reason: cause?.reason,
      stage: cause?.kind === 'failure' ? cause.stage : undefined,
    },
  },
  h('div', { class: 'name' }, r.stem),
  h('div', { class: 'status' }, RESULT_STATUS[status]),
  h('div', { class: 'notes' }, reason, list(warnings)),
  h('div', { class: 'actions' }, ...resultButtons(r, actions, canZip)));
};
