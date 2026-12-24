import { expect, test } from 'vitest';
import { labelTicks, logTicks, ticksBetween, ticksWithin } from '../../src/core/plot';

test('ticks are round, cover the values and do not magnify nothing', () => {
  expect(ticksBetween(99.83, 100.21)).toEqual([99.8, 100, 100.2, 100.4]);
  expect(ticksBetween(98.4, 101.6)).toEqual([98, 100, 102]);
  const flat = ticksBetween(100, 100);
  expect(flat.length).toBeGreaterThan(1);
  expect(flat.at(-1)! - flat[0]!).toBeGreaterThan(0.1);
});

test('an axis that ends with its data has ticks inside it only', () => {
  expect(ticksWithin(0, 394)).toEqual([0, 100, 200, 300]);
});

test('logarithmic ticks cover the values', () => {
  const ticks = logTicks(0.04, 0.8);
  expect(ticks[0]).toBeLessThanOrEqual(0.04);
  expect(ticks.at(-1)).toBeGreaterThanOrEqual(0.8);
});

test('labels have the same number of places and a real minus', () => {
  expect(labelTicks([-0.02, 0, 0.1])).toEqual(['−0.02', '0.00', '0.10']);
});
