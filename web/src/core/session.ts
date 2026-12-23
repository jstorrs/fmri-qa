import type { SessionFormat } from '@mr-qa/web-kit/core/session-index';

/** The index in an exported ZIP that lets this page reopen it. */
export const SESSION_FORMAT: SessionFormat<never> = { fileName: 'fmri-qa-session.json', roles: [] };
/** Starts the suggested name of an exported ZIP. */
export const ZIP_PREFIX = 'fMRI-QA';
