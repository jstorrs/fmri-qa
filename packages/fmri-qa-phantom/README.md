# fmri-qa-phantom

Simulates FBIRN protocol scans of the FBIRN stability phantom, for trying
[fmri-qa](../../README.md) without a scanner and for checking it against scans
whose faults are known. It writes NIfTI with BIDS sidecars.

```bash
fmri-qa-phantom session/
fmri-qa session/*.nii.gz
fmri-qa-hilo session/fbirn_flip77.nii.gz session/fbirn_flip10.nii.gz
```

The [user guide](https://jstorrs.github.io/fmri-qa/user-guide/fmri-qa-phantom.html)
describes the protocols, the settings, and what is not modeled.

From Python:

```python
from fmriqa_phantom import PROTOCOLS, Scanner, simulate

series = simulate(PROTOCOLS["fbirn"], 0, scanner=Scanner(ghost_pct=3.0), seed=1)
series.shape  # (64, 64, 30, 200): x, y, z, volume
```

- [protocol.py](src/fmriqa_phantom/protocol.py) holds the published protocols.
- [simulate.py](src/fmriqa_phantom/simulate.py) renders a run from the sphere's
  exact k-space, using the shapes and sampling of
  [mr-qa-phantom-kit](https://github.com/jstorrs/mr-qa-common/tree/main/packages/mr-qa-phantom-kit).
- [files.py](src/fmriqa_phantom/files.py) writes a session and its ground truth.

It depends on none of the QA packages, so the analysis is never checked against
its own code. The small, fast disk the unit tests and documentation figures use
is a different phantom, `fmriqa.testing.synthetic_series`.
