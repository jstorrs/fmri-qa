/** The page's Pyodide worker, bundled as a classic inline script. `@mr-qa/web-kit/shell/pyodide-worker` does the work. */
import { baseArguments } from '@mr-qa/web-kit/shell/pyodide-protocol';
import { serveBridge } from '@mr-qa/web-kit/shell/pyodide-worker';

serveBridge({
  module: 'fmriqa_web.bridge',
  // Import what the first call needs, so it is warm: fmriqa's root is lazy (PEP 562).
  warmUp: `
import fmriqa_web.bridge
import fmriqa
fmriqa.analyze
fmriqa.AnalysisSettings
`,
  checks: baseArguments,
});
