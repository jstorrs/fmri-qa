import { expect, test } from 'vitest';
import { changeOf, noisePairs, parseNoise } from '../../src/core/compare';
import { formatValue, MAPS, MEASURES, metricOf, parseInspection, shapesOf, type Inspection } from '../../src/core/inspection';

const image = { count: 1, rows: 2, columns: 2, scale: 1 / 65535, pixels: Buffer.from(new Uint16Array([0, 1, 2, 65535]).buffer).toString('base64') };
const answer = {
  kind: 'inspection',
  metrics: [{ name: 'snr', label: 'SNR', value: 446.94, decimals: 1, unit: '', definition: '' }],
  maps: Object.fromEntries(Object.keys(MAPS).map((name) => [name, { low: 0, high: 10, pixels: image }])),
  roi: { row0: 22, row1: 42, col0: 22, col1: 42 },
  outline: [[1, 1], [2, 1], [2, 2]],
  regions: { pe_ghost: [[0, 1, 2]], pe_signal: [], ro_ghost: [[1, 0, 1]], ro_signal: [] },
  curves: { weisskoff: { width: Array.from({ length: 21 }, (_, i) => i + 1), measured_pct: [], ideal_pct: [] } },
};
const inspection = parseInspection(JSON.stringify(answer));

test('an answer gives its images and readings', () => {
  expect([...inspection.maps.signal.image.pixels]).toEqual([0, 1, 2, 65535]);
  expect(formatValue(metricOf(inspection, 'snr')!)).toBe('446.9');
  expect(metricOf(inspection, 'nothing')).toBeNull();
});

test('a failure and anything unexpected are errors', () => {
  expect(() => parseInspection('{"kind":"failure","reason":"too short"}')).toThrow('too short');
  expect(() => parseInspection('{"kind":"report"}')).toThrow('unexpected');
});

test('a value is written with a real minus, and never as minus zero', () => {
  expect(formatValue({ value: -1.25, decimals: 1 })).toBe('−1.3');
  expect(formatValue({ value: -0.001, decimals: 2 })).toBe('0.00');
  expect(formatValue({ value: null, decimals: 2 })).toBe('–');
});

test('each measurement shows where it was read', () => {
  expect(new Set(MEASURES.map((m) => m.key)).size).toBe(MEASURES.length);
  expect(shapesOf(inspection, 'roi')).toEqual([{ type: 'rect', ...answer.roi, label: 'ROI, 21 × 21 voxels' }]);
  const widths = shapesOf(inspection, 'widths');
  expect(widths.length).toBeLessThanOrEqual(5);
  expect(widths[0]).toMatchObject({ ...answer.roi, label: 'ROI, 21 voxels wide' });
  expect(shapesOf(inspection, 'ghost').map((s) => s.type)).toEqual(['region', 'region']);
  expect(shapesOf({ ...inspection, regions: null }, 'ghost')).toEqual([]);
});

test('a change is said against the reference, and nothing is said without one', () => {
  expect(changeOf(98, 450)).toMatchObject({ text: '−78 %', size: 1 });
  expect(changeOf(1.004, 1)?.text).toBe('same');
  expect(changeOf(112, 100)?.text).toBe('+12 %');
  expect(changeOf(12.2, 3.1)?.text).toBe('× 3.9');
  for (const [a, b] of [[null, 1], [1, null], [1, 0], [-1, 1]] as const) expect(changeOf(a, b)).toBeNull();
});

test('a session of two flip angles is a pair, and no other is', () => {
  const run = (key: string, flip_angle: number | null, more = {}) => ({ key, inspection: { flip_angle, volumes: 198, trimmed: 2, datetime: '2026-12-24T10:00:00', ...more } as unknown as Inspection });
  expect(noisePairs([run('low', 10), run('high', 77)])).toEqual([{ high: 'high', low: 'low' }]);
  expect(noisePairs([run('a', 77), run('b', 77)])).toEqual([]);
  expect(noisePairs([run('a', 77), run('b', null)])).toEqual([]);
  expect(noisePairs([run('a', 77), run('b', 10), run('c', 10)])).toEqual([]);
  expect(noisePairs([run('a', 77), run('b', 77), run('c', 10, { volumes: 98 })])).toEqual([{ high: 'a', low: 'c' }, { high: 'b', low: 'c' }]);
  expect(noisePairs([run('a', 77), run('b', 40), run('c', 10)])).toEqual([]);
  expect(noisePairs([run('a', 77), run('b', 10, { datetime: '2026-12-25T10:00:00' })])).toEqual([]);
});

test('a noise split is read, and a refusal is an error', () => {
  expect(parseNoise('{"kind":"noise","thermal":0.05,"instability":0.01,"fell_back":false}')).toEqual({ thermal: 0.05, instability: 0.01 });
  expect(() => parseNoise('{"kind":"refused","reason":"other geometry"}')).toThrow('other geometry');
});
