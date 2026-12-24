import * as kit from '@mr-qa/web-kit/shell/python';
import type { FmriBridge } from './pyodide-protocol';
import PyodideWorker from './pyodide.worker.ts?worker&inline';

export type Python = kit.Python<FmriBridge>;
export const startPython = (onEvent: (event: kit.BootEvent) => void): Python => kit.startPython<FmriBridge>(() => new PyodideWorker(), onEvent);
