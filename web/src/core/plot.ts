/** Round axis ticks. Pure. */

const digitsOf = (step: number): number => Math.max(0, -Math.floor(Math.log10(step) + 1e-9));

/** Round values, `parts` or fewer steps apart over the range, from the last at or below `low` to the first at or above `high`. */
export const ticksBetween = (low: number, high: number, parts = 3): number[] => {
  const span = high - low || Math.abs(high) * 0.01 || 1;
  const rough = span / parts;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= rough * (1 - 1e-9))!;
  const [first, last] = [Math.floor(low / step + 1e-9), Math.max(Math.ceil(high / step - 1e-9), Math.floor(low / step + 1e-9) + 1)];
  return Array.from({ length: last - first + 1 }, (_, i) => Number(((first + i) * step).toFixed(digitsOf(step))));
};

/** Round values inside `low` to `high`, for an axis that ends where its data do. */
export const ticksWithin = (low: number, high: number): number[] => ticksBetween(low, high, 5).filter((t) => t >= low && t <= high);

/** Round values of a logarithmic axis that cover `low` to `high`. */
export const logTicks = (low: number, high: number): number[] => {
  const steps = Array.from({ length: 13 }, (_, i) => i - 6).flatMap((e) => [1, 3].map((m) => Number((m * 10 ** e).toPrecision(1))));
  return steps.filter((_, i) => (steps[i + 1] ?? Infinity) > low && (steps[i - 1] ?? 0) < high);
};

/** All the ticks to the same number of places. */
export const labelTicks = (ticks: readonly number[]): string[] => {
  const digits = Math.max(0, ...ticks.map((t) => String(t).split('.')[1]?.length ?? 0));
  return ticks.map((t) => t.toFixed(digits).replace('-', '−'));
};
