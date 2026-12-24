# Simulating an FBIRN session

`fmri-qa-phantom` simulates scans of the FBIRN stability phantom under the
published FBIRN protocols. The result is NIfTI with BIDS sidecars, which
`fmri-qa`, `fmri-qa-hilo` and the browser page read like any converted scan. It
serves for trying the analysis without a scanner, and for checking it against
faults of a known size.

It also runs [in the browser](https://jstorrs.github.io/fmri-qa/app/fmri-qa-phantom.html),
with nothing to install. The page has the same settings, shows the images and
the signal over each run, and saves a session as a ZIP that the QA page opens as
it is.

The command is installed separately from the others:

```console
$ uv tool install "fmri-qa-phantom @ git+https://github.com/jstorrs/fmri-qa#subdirectory=packages/fmri-qa-phantom"
```

```console
$ fmri-qa-phantom session
session/fbirn_flip77.nii.gz
session/fbirn_flip10.nii.gz
$ fmri-qa session/*.nii.gz
$ fmri-qa-hilo session/fbirn_flip77.nii.gz session/fbirn_flip10.nii.gz
```

Each scan has a `.json` sidecar that names the manufacturer as `Synthetic`.
`ground-truth.json` records every setting and, for each scan, the signal, SNR,
SFNR, instability and drift to expect at the phantom's center. It also lists
which volumes have a spike; the readings leave spikes out, and measured SNR and
SFNR come out lower with them. The browser page can load its settings from this
file. Files already in
the directory are replaced only with `--force`.

## Protocols

| `--protocol` | Slices | Runs | TE | Source |
| --- | --- | --- | --- | --- |
| `fbirn` (default) | 30 | 77° and 10° | 30 ms | the protocol from 2007 on; Greve et al., 2011 |
| `first-birn` | 27 | 90° | 30 ms; 40 ms with `--field 1.5` | Friedman and Glover, 2006 |

Both are straight axial, single-shot gradient-echo EPI with a 22 cm field of
view, a 64 × 64 matrix, 4 mm slices with a 1 mm gap, TR 2 s and 200 volumes.
Greve et al. acquired 100 volumes at 77° and 50 at 10°. The simulated pair has
equal runs, because `fmri-qa-hilo` requires them.

## Settings

The defaults represent a healthy 3 T scanner.

| Option | Default | Meaning |
| --- | --- | --- |
| `--snr` | 450 | signal over thermal noise at the phantom's center in the first run |
| `--instability` | 0.075 % | standard deviation of the volume-to-volume gain; the average Greve et al. measured in agar |
| `--drift` | 0.3 % | linear signal drift over a run |
| `--ghost` | 1 % | N/2 ghost along the phase-encode axis, relative to the signal |
| `--shading` | 10 % | how much brighter the coil makes the signal 87.5 mm from the center |
| `--shift` | 0 mm | movement along the phase-encode axis over a run, as a center-frequency drift causes |
| `--spikes` | 0 | volumes per run with an RF spike in the middle slice, the one `fmri-qa` analyzes by default |
| `--diameter` | 175 mm | phantom diameter |
| `--t1` | 1350 ms | T1 of the gel |
| `--t2star` | 60 ms | T2\* of the gel |
| `--volumes` | 200 | volumes per run |
| `--field` | 3 | field strength recorded in the sidecar; for `first-birn` it also sets the TE |
| `--seed` | 0 | random seed; the same settings and seed give the same files |

## The model

The phantom is a uniform sphere of agar. Each slice is computed from the exact
Fourier transform of the sphere, integrated across the slice thickness, so its
edges and Gibbs ringing are those of a real acquisition (Guerquin-Kern et al.,
2012). T2\* decay across the EPI readout blurs the image slightly along the
phase-encode axis.

The signal follows the spoiled gradient-echo equation from full magnetization, so
the first volumes are brighter, which is why the analysis discards them. The two
runs of a pair share one receiver gain and one thermal noise level. The low-flip
run is therefore dimmer with the same noise, which is the premise of the
{doc}`high/low flip-angle analysis <analyses/hilo>`.

Two properties of the phantom are not settled by the FBIRN publications:

- **Diameter.** Greve et al. give 17.5 cm, and Friedman and Glover 17 cm.
- **Relaxation times.** The gel is described only as matched to gray matter. The
  simulator uses a T1 of 1350 ms, the gray-matter value at 3 T from Greve et al.,
  and assumes a T2\* of 60 ms. Set `--t1` and `--t2star` if you have measured
  them.

The simulator does not model the plastic shell, susceptibility distortion and
dropout, parallel imaging, the separate channels of an array coil, or the change
of SNR and relaxation times with field strength.

## Errors and exit status

The exit status is 0 when the session was written, 2 for a usage error, and 1
when a setting is out of range, a file already exists, or a file cannot be
written. The message on stderr begins with `ERROR:`.

## References

- Friedman L, Glover GH. Report on a multicenter fMRI quality assurance
  protocol. *J Magn Reson Imaging* 2006;23:827–839.
  [doi:10.1002/jmri.20583](https://doi.org/10.1002/jmri.20583)
- Greve DN, Mueller BA, Liu T, et al. A novel method for quantifying scanner
  instability in fMRI. *Magn Reson Med* 2011;65:1053–1061.
  [doi:10.1002/mrm.22691](https://doi.org/10.1002/mrm.22691)
- Guerquin-Kern M, Lejeune L, Pruessmann KP, Unser M. Realistic analytical
  phantoms for parallel magnetic resonance imaging. *IEEE Trans Med Imaging*
  2012;31:626–636.
  [doi:10.1109/TMI.2011.2174158](https://doi.org/10.1109/TMI.2011.2174158)
