/** The page that links the reports of one export. It holds the main metrics itself, so it reads without the linked files. */
import { escapeHtml, reportLink, reportPage } from '@mr-qa/web-kit/core/report-page';
import type { IndexedReport } from '@mr-qa/web-kit/core/selection-export';
import { formatMetric, metricsOf, type Metrics } from './record';

/** What makes the rest of a row doubtful and is not among Python's warnings, which cover the ROI. */
const doubts = (m: Metrics): string[] => [
  ...(m.phantom_mask_ok === false ? ['Bad phantom mask'] : []),
  ...(m.clip_kept ? ['Clipping in the analyzed data'] : []),
];

export const reportIndex = (reports: readonly IndexedReport[]): string => reportPage({
  title: 'fMRI phantom QA',
  intro: '<p>The main metrics of each scan. No pass or fail limits are applied. Compare them with your scanner’s own history. Each report explains its metrics.</p>',
  columns: ['Series', 'SNR', 'SFNR', 'RDC', 'Drift (%)', 'Ghost (%)', 'Motion', 'Notes'],
  rows: reports.map(({ stem, report }) => {
    const m = metricsOf(report);
    const motion = m.motn === null ? '—' : `${formatMetric(m.motn, 3)} ${m.displacement_unit}`;
    return [
      reportLink(stem, report.stem), formatMetric(m.snr, 1), formatMetric(m.sfnr, 1), formatMetric(m.rdc, 3),
      formatMetric(m.drift_pct, 3), formatMetric(m.ghost_pct, 3), escapeHtml(motion),
      escapeHtml([...doubts(m), ...report.warnings].join(' · ')),
    ];
  }),
});
