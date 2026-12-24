import { expect, test } from 'vitest';
import { archiveName, centerSignal, GROUPS, percentOfMean, PRESETS, readGroundTruth, runLabel, settledPeak, SPEC, ticksFor, windowOf } from '../../src/core/phantom-session';

const preset = (key: string) => SPEC.presets.find((p) => p.key === key)!;

test('the form has a control for every setting, within its limits', () => {
  const fields = GROUPS.flatMap((g) => g.fields);
  const defaults = SPEC.defaults as Record<string, string | number>;
  expect(fields.map((f) => f.name).sort()).toEqual(Object.keys(defaults).sort());
  for (const field of fields) {
    const value = defaults[field.name]!;
    if (field.kind === 'choice') expect(field.options.map(([v]) => v)).toContain(String(value));
    else {
      const [low, high] = SPEC.limits[field.name]!;
      expect(value).toBeGreaterThanOrEqual(low);
      expect(value).toBeLessThanOrEqual(high);
    }
  }
});

test('a preset keeps the protocol, the phantom and the seed', () => {
  const current = { ...SPEC.defaults, protocol: 'first-birn', t1_ms: 900, seed: 4, drift_pct: 9 };
  expect(PRESETS.apply(preset('ghosting'), current)).toEqual({ ...current, drift_pct: SPEC.defaults.drift_pct, ghost_pct: 6 });
});

test('the archive is named for what it holds', () => {
  expect(archiveName(PRESETS.apply(preset('noise'), SPEC.defaults))).toBe('simulated-fbirn_noise_seed0.zip');
  expect(archiveName({ ...SPEC.defaults, protocol: 'first-birn', snr: 42 })).toBe('simulated-first-birn_custom_seed0.zip');
});

test('settings are read back from a ground truth', () => {
  const file = JSON.stringify({ generator: 'fmri-qa-phantom', settings: { ghost_pct: 2 }, expected: {} });
  expect(readGroundTruth(file)).toEqual({ ...SPEC.defaults, ghost_pct: 2 });
});

test('runs are named by their flip angle', () => expect(runLabel('first-birn_flip90')).toBe('90° run'));

test('the central region is the 21 voxels around the phantom center', () => {
  const image = new Uint16Array(64 * 64);
  for (let row = 21; row <= 41; row++) image.fill(100, row * 64 + 22, row * 64 + 43);
  expect(centerSignal([image, image.map((v) => 2 * v)], 64)).toEqual([100, 200]);
  image[21 * 64 + 22] = 541; // a corner counts once
  expect(centerSignal([image], 64)).toEqual([101]);
});

test('the full range takes in the bright edge an array coil gives', () => {
  const run = [9000, 10, 6400, 20].map((v) => Uint16Array.of(0, v)); // two volumes of two slices
  expect(settledPeak(run, 2)).toBe(6400);
  expect(windowOf('full', 2000, 6400)).toEqual({ low: 0, high: 6400 });
  expect(windowOf('full', 2000, 2200)).toEqual({ low: 0, high: 2500 });
  expect(windowOf('phantom', 2000, 6400)).toEqual({ low: 1800, high: 2300 });
});

test('the plotted signal leaves out the volumes before the steady state', () => {
  expect(percentOfMean([900, 500, 99, 101])).toEqual([99, 101]);
  expect(percentOfMean([1, 1, 0, 0])).toEqual([0, 0]);
});

test('ticks are round, cover the values and do not magnify nothing', () => {
  expect(ticksFor([99.83, 100.21])).toEqual([99.8, 100, 100.2, 100.4]);
  expect(ticksFor([98.4, 101.6])).toEqual([98, 100, 102]);
  const flat = ticksFor([100, 100]);
  expect(flat.at(-1)! - flat[0]!).toBeCloseTo(0.2);
});
