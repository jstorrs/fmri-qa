# Simulating an FBIRN session

`fmri-qa-phantom` simulates scans of the FBIRN stability phantom under the
published FBIRN protocols. The result is NIfTI with BIDS sidecars, which
`fmri-qa`, `fmri-qa-hilo` and the browser page read like any converted scan. It
serves for trying the analysis without a scanner, and for checking it against
faults of a known size.

It is also part of the {doc}`browser page <browser>`, with nothing to install.
The page has the same settings, shows the images and the signal over each run,
analyzes them, and sets the measurements against the simulated values. It can
save the session as a ZIP.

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

Every image has a mark burned into it, so that it cannot pass for a scan: an
AprilTag, 10 pixels wide, in the top left and bottom right corners. The analysis
finds the mark in the pixels, leaves it out of every measurement and calls the
scan simulated, even without its sidecar. A phantom that is larger than about
210 mm, or that moves far, runs under the mark.

Each scan has a `.json` sidecar that names the manufacturer as `Synthetic`, and
a report on it says first that the images are not from a scanner.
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
| `--coil` | `uniform` | receive coil: `uniform`, `8-channel`, `32-channel` or `64-channel`; see [Head coils](#head-coils) |
| `--coil-correction` | 0 % | how much of the coil's shading the scanner's intensity correction removes |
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
dropout, parallel imaging, the noise of an array coil's separate channels, or the
change of SNR and relaxation times with field strength.

## Head coils

An array coil is brightest near its elements, and more and smaller elements make
the shading steeper. The signal at the edge of the default phantom, relative to
its center, is:

| `--coil` | `uniform` | `8-channel` | `32-channel` | `64-channel` |
| --- | --- | --- | --- | --- |
| Edge / center | 1 | 2.1 | 3.2 | 3.9 |

The shading is computed from the magnetic field of the coil's loops, combined by
root sum of squares. The loop sizes of the 32 and 64 channel coils follow two
published research arrays (Wiggins et al., 2006; Keil et al., 2013) and those of
the 8 channel coil are assumed, so no coil matches a particular product. The 32
and 64 channel coils are closed at the top of the head, so the superior slices
are brighter too.

`--coil-correction` evens out the image as Prescan Normalize, PURE or CLEAR does
on a scanner. It scales the noise with the signal, so a fully corrected image has
even signal and is noisiest in the middle.

`--snr` is the SNR at the phantom's center. With an array coil it rises toward
the edge, so the SNR and SFNR that `fmri-qa` averages over its central region
come out higher, by about 15% with 64 channels.

## Errors and exit status

The exit status is 0 when the session was written, 2 for a usage error, and 1
when a setting is out of range, a file already exists, or a file cannot be
written. The message on stderr begins with `ERROR:`.

## References

- Keil B, Blau JN, Biber S, et al. A 64-channel 3T array coil for accelerated
  brain MRI. *Magn Reson Med* 2013;70:248–258.
  [doi:10.1002/mrm.24427](https://doi.org/10.1002/mrm.24427)
- Wiggins GC, Triantafyllou C, Potthast A, et al. 32-channel 3 Tesla receive-only
  phased-array head coil with soccer-ball element geometry. *Magn Reson Med*
  2006;56:216–223.
  [doi:10.1002/mrm.20925](https://doi.org/10.1002/mrm.20925)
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
