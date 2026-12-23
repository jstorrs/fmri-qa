import { parseFlags } from '@mr-qa/web-kit/core/convert-args';
import contract from '../generated/contract.json';

/** The dcm2niix flags Python asked for (`fmriqa_io`'s `DCM2NIIX_FLAGS`), checked once at load. */
export const CONTRACT_FLAGS: readonly string[] = parseFlags(contract.dcm2niix_flags);
