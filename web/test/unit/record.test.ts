import { describe, expect, test } from 'vitest';
import contract from '../../src/generated/contract.json';
import { metricsOf, parseSavedReport } from '../../src/core/record';
import { reportIndex } from '../../src/core/report-index';
import { documentText, report } from './helpers';

describe('parseSavedReport', () => {
  test('keeps the page, warnings and the record exactly as Python wrote them', () => {
    const text = documentText('scan');
    const saved = parseSavedReport('scan-2', text, '<html>', ['careful']);
    expect(saved).toMatchObject({ scan: 'scan', facts: null, report: { stem: 'scan-2', html: '<html>', warnings: ['careful'] } });
    expect(saved.report.documentText).toBe(text);
    expect(saved.report.resultText).toContain('"tr": 2.0,');
    expect(metricsOf(saved.report).snr).toBeCloseTo(352.889, 3);
  });

  test.each([
    ['another scan', documentText('other'), 'does not match scan'],
    ['a newer schema', documentText('scan').replace('"schema_version": 6', `"schema_version": ${contract.json_schema_version + 1}`), 'supported QA document'],
    ['a text metric', documentText('scan', { snr: 'high' }), 'Invalid saved QA scan record'],
    ['no scan', '{"schema_version": 6, "scans": []}', 'exactly one scan'],
  ])('refuses %s', (_, text, reason) => {
    expect(() => parseSavedReport('scan', text, '', [])).toThrow(reason);
  });
});

describe('reportIndex', () => {
  test('links each report with its main metrics and no verdict', () => {
    const page = reportIndex([{ stem: 'scan-2', report: report('scan') }]);
    expect(page).toContain('<a href="scan-2.html">scan</a></th><td>352.9</td><td>383.0</td><td>18.240</td><td>0.000</td><td>2.440</td><td>0.003 mm</td><td></td>');
    expect(page).toContain('No pass or fail limits are applied.');
  });

  test('says what makes a row doubtful, and shows an undefined metric as a dash', () => {
    const page = reportIndex([{ stem: 'a', report: report('a', { snr: null, motn: null, phantom_mask_ok: false, clip_kept: true }, ['TR < 1']) }]);
    expect(page).toContain('<td>—</td><td>383.0</td>');
    expect(page).toContain('Bad phantom mask · Clipping in the analyzed data · TR &lt; 1');
  });

  test('a check Python could not make is not reported as failed', () => {
    expect(reportIndex([{ stem: 'a', report: report('a', { phantom_mask_ok: null, clip_kept: null }) }])).toContain('mm</td><td></td>');
  });
});
