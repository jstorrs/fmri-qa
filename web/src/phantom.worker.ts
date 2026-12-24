/** The simulator page's Pyodide worker, bundled as a classic inline script. */
import { serveGenerator } from '@mr-qa/web-kit/shell/generator-worker';

serveGenerator({ module: 'fmriqa_phantom.page', reportsProgress: true });
