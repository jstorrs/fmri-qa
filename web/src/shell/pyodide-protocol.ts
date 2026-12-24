/** The bridge functions this page adds to the shared worker protocol (`@mr-qa/web-kit/shell/pyodide-protocol`). */
import * as kit from '@mr-qa/web-kit/shell/pyodide-protocol';

/** The `fmriqa_web.bridge` functions the page calls. Each returns a JSON string, passed on verbatim. */
export interface FmriBridge extends kit.BaseBridge {
  inspect_json: kit.ImageArgs;
  noise_json: readonly [high: Uint8Array, highSidecar: Uint8Array, low: Uint8Array, lowSidecar: Uint8Array];
}
export type BridgeCall = kit.BridgeCall<FmriBridge>;

export const ARGUMENT_CHECKS: kit.ArgumentChecks<FmriBridge> = {
  ...kit.baseArguments,
  inspect_json: kit.imageArgs,
  noise_json: (args) => args.length === 4 && args.every((a) => a instanceof Uint8Array),
};

export const isBridgeFn = (x: unknown): x is kit.BridgeFn<FmriBridge> => kit.isBridgeFn(x, ARGUMENT_CHECKS);
