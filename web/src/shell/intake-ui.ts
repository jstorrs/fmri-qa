/** The shared intake area with this page's tree and saved sessions. */
import { selectNone } from '@mr-qa/web-kit/core/selection';
import * as kit from '@mr-qa/web-kit/shell/intake-ui';
import type { GeometryCheck } from '@mr-qa/web-kit/shell/nifti-series';
import { restore, type Restored } from '@mr-qa/web-kit/shell/restore';
import { parseSavedReport } from '../core/record';
import type { FmriShape } from '../core/run';
import { SESSION_FORMAT } from '../core/session';
import { buildTreeView, type TreeView } from './ui/tree';

export type IntakeArea = kit.IntakeArea<TreeView, Restored<FmriShape>>;

const checkGeometry: GeometryCheck = ({ volumes }) =>
  volumes === 1 ? 'This image holds a single volume. fMRI QA needs a time series.' : null;

export const mountIntake = (): IntakeArea => kit.mountIntake({
  initiallyReady: true,
  format: SESSION_FORMAT,
  checkGeometry,
  restore: (session, studies, signal) => restore<FmriShape>(session, studies, signal, { parseReport: parseSavedReport, checkGeometry }),
  buildView: (studies, restored, select) => {
    const selection = restored ? new Set(restored.choices.keys()) : selectNone();
    return { view: buildTreeView(studies, selection, select), selection };
  },
});
