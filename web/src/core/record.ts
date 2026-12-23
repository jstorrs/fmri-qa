/** What the page reads of one `.qa.json`, for the tree and the report index. The saved text itself is never rewritten. */
import { isStemOf, savedReport } from '@mr-qa/web-kit/core/saved-records';
import contract from '../generated/contract.json';
import type { Report } from './run';

const isRecord = (x: unknown): x is Record<string, unknown> => typeof x === 'object' && x !== null && !Array.isArray(x);

/** The first schema this page saved as part of a session. */
const FIRST_SCHEMA = 6;
const supported = (version: unknown): boolean =>
  Number.isInteger(version) && (version as number) >= FIRST_SCHEMA && (version as number) <= contract.json_schema_version;

const NUMBERS = ['snr', 'sfnr', 'rdc', 'drift_pct', 'ghost_pct', 'motn'] as const;
const FLAGS = ['phantom_mask_ok', 'clip_kept'] as const;

/** `null` is a metric Python could not define, or a check it could not make. */
export type Metrics = Readonly<Record<(typeof NUMBERS)[number], number | null> & Record<(typeof FLAGS)[number], boolean | null>> & {
  readonly displacement_unit: string;
};

/** The one scan of a report's document. Throws unless it is a record this page understands. */
const readScan = (documentText: string): { readonly name: string; readonly metrics: Metrics } => {
  const doc: unknown = JSON.parse(documentText);
  if (!isRecord(doc) || !supported(doc['schema_version']) || !Array.isArray(doc['scans']) || doc['scans'].length !== 1)
    throw new Error('Expected a supported QA document with exactly one scan.');
  const scan: unknown = doc['scans'][0];
  if (!isRecord(scan) || typeof scan['scan'] !== 'string' || !/\S\.nii\.gz$/.test(scan['scan']) ||
    !NUMBERS.every((key) => scan[key] === null || Number.isFinite(scan[key])) || !FLAGS.every((key) => scan[key] === null || typeof scan[key] === 'boolean') ||
    typeof scan['displacement_unit'] !== 'string')
    throw new Error('Invalid saved QA scan record.');
  return { name: scan['scan'].slice(0, -'.nii.gz'.length), metrics: scan as unknown as Metrics };
};

const cache = new WeakMap<Report, Metrics>();
export const metricsOf = (report: Report): Metrics => {
  const metrics = cache.get(report) ?? readScan(report.documentText).metrics;
  cache.set(report, metrics);
  return metrics;
};

/** Read one exported report back. Its stem can carry the export's collision number. */
export const parseSavedReport = (stem: string, documentText: string, html: string, warnings: readonly string[]) => {
  const { name, metrics } = readScan(documentText);
  if (!isStemOf(stem, name)) throw new Error(`Saved QA scan does not match ${stem}.`);
  const report = savedReport(stem, name, documentText, html, warnings);
  cache.set(report, metrics);
  return { scan: name, facts: null, report };
};

export const formatMetric = (value: number | null, digits: number): string => (value === null ? '—' : value.toFixed(digits));
