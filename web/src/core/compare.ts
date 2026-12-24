/** Comparing runs with each other, and finding the pairs whose noise can be split. Pure. */
import type { Inspection } from './inspection';

export interface Change {
  /** `+12 %`, `× 2.4`, or `same`. */
  readonly text: string;
  /** How large the change is in either direction, from 0 to 1. A shade, not a verdict. */
  readonly size: number;
}

/** How `value` differs from `reference`, or null when that says nothing: either is missing, or they are not of one sign. */
export const changeOf = (value: number | null, reference: number | null): Change | null => {
  if (value === null || reference === null || reference === 0 || value / reference <= 0) return null;
  const ratio = value / reference;
  const percent = Math.round((ratio - 1) * 100);
  const text = ratio >= 2 ? `× ${ratio.toFixed(1)}` : percent === 0 ? 'same' : `${percent > 0 ? '+' : '−'}${Math.abs(percent)} %`;
  return { text, size: Math.min(1, Math.abs(Math.log2(ratio)) / 1.5) };
};

export interface Candidate<Key> {
  readonly key: Key;
  readonly inspection: Inspection;
}
export interface Pair<Key> {
  readonly high: Key;
  readonly low: Key;
}

/** What two runs must share to be of one session, apart from the flip angle and the length. Python checks the geometry again. */
const sessionOf = ({ scanner, serial, field_strength, datetime, tr, te, voxel_mm, matrix, slices }: Inspection): string =>
  JSON.stringify([scanner, serial, field_strength, datetime?.slice(0, 10), tr, te, voxel_mm, matrix, slices]);

/** Each run at a session's higher flip angle, with its one run at the lower. A session with any other set of flip angles has no pair. */
export const noisePairs = <Key>(runs: readonly Candidate<Key>[]): Pair<Key>[] => {
  const sessions = new Map<string, Candidate<Key>[]>();
  for (const run of runs) {
    const key = sessionOf(run.inspection);
    sessions.set(key, [...(sessions.get(key) ?? []), run]);
  }
  return [...sessions.values()].flatMap((session) => {
    const flips = new Set(session.map(({ inspection }) => inspection.flip_angle ?? 0));
    const lowest = Math.min(...flips);
    const low = session.filter(({ inspection }) => inspection.flip_angle === lowest);
    if (flips.size !== 2 || lowest <= 0 || low.length !== 1) return [];
    return session.filter((run) => run !== low[0]).map((run) => ({ high: run.key, low: low[0]!.key }));
  });
};

/** `noise_json`'s variances, in percent of the signal, squared. */
export interface Noise {
  readonly thermal: number;
  readonly instability: number;
}

/** Read `noise_json`'s answer. Throws the reason when the runs could not be split. */
export const parseNoise = (text: string): Noise => {
  const x = JSON.parse(text) as { kind?: unknown; reason?: unknown; thermal?: unknown; instability?: unknown };
  if (x.kind === 'refused') throw new Error(String(x.reason));
  if (x.kind !== 'noise') throw new Error('noise_json returned an unexpected result');
  if (typeof x.thermal !== 'number' || typeof x.instability !== 'number' || x.thermal < 0 || x.instability < 0) {
    throw new Error('The signal of the two runs is too alike to split their noise.');
  }
  return { thermal: x.thermal, instability: x.instability };
};
