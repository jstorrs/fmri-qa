import { expect, test } from 'vitest';
import { dcm2niixArgv } from '@mr-qa/web-kit/core/convert-args';
import contract from '../../src/generated/contract.json';
import { CONTRACT_FLAGS } from '../../src/core/convert-args';

test('the page converts with the contract flags', () => {
  expect(dcm2niixArgv(CONTRACT_FLAGS)).toEqual([...contract.dcm2niix_flags, '-o', '/out', '/in']);
});

test('keeps the integer-output and omit-identifiers flags the analysis depends on', () => {
  const pair = (flag: string): string | undefined => CONTRACT_FLAGS[CONTRACT_FLAGS.indexOf(flag) + 1];
  expect([pair('-l'), pair('-b'), pair('-ba')], JSON.stringify(CONTRACT_FLAGS)).toEqual(['o', 'y', 'o']);
});
