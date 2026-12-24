# Changelog

Notable user-facing changes to fmri-qa are recorded here. The project follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and will adopt semantic
versioning when the first stable public interface is released.

## Unreleased

### Changed

- **Simulated images are marked.** Every one has a checkerboard frame and an
  AprilTag in each corner, so that it cannot pass for a scan. The analysis finds
  the mark in the pixels, leaves it out of the measurements, and says that the
  scan is simulated even when its sidecar does not. The JSON record is version 7
  and the analysis file version 8: both gain `simulated`.

### Added

- **More code is shared with acr-mr-qa**, in `mr-qa-common`: the import command,
  sidecar field reading, the report `Theme`, the simulator's setting checks and
  presets, and the browser page's styles. `Theme` is now
  `mrqa_report_kit.Theme`, takes keywords only, and its fields lost their
  `panel_` prefix: `panel_accent` is `accent`.
- **`fmri-qa --analysis-file` refuses scans whose names differ only in case.**
  macOS and Windows would write both to one file and keep only the last.

- **`fmri-qa-phantom` simulates FBIRN protocol scans of the FBIRN phantom.** It
  writes NIfTI with sidecars for either published protocol, including the
  77/10 degree pair `fmri-qa-hilo` reads, with a chosen SNR, instability, drift,
  ghost, shift and spikes, and the shading of an 8, 32 or 64 channel head coil
  with or without the scanner's intensity correction. `ground-truth.json` records
  the settings and the readings to expect. It is a new package, installed separately.
- **The browser page has a new interface**, in one style with acr-mr-qa's, dark or
  light as the computer is set. **Inspect** shows the image, the region and the
  curve behind each measurement. **Compare runs** sets runs side by side and splits
  the noise of a high and low flip-angle pair. **Report** shows and prints the
  reports. **Process** is now **Analyze**.
- **The browser page simulates scans with a known fault**, analyzes them, and shows
  the measurements against the simulated values under **Known answers**. It can
  save the session as a ZIP of NIfTI and sidecars.
- **A report on a simulated scan says first that its images are not from a
  scanner.** Reports have a new look, and give motion to three decimals.
- **The browser page opens NIfTI images** (`.nii`, `.nii.gz`) with their JSON
  sidecars, and analyzes them without conversion.
- **An image viewer in the browser page** shows a series in axial, coronal and
  sagittal planes, with intensity readout and region measurements.
- **The browser page saves the checked series in one `.zip` and can open it
  again** with the saved results. You choose which of DICOM, NIfTI, results and
  reports to include. An index page lists the reports with their main
  measurements.
- **Analyze again** discards the results of the checked series and starts over.
- **Review and finalize a saved HTML report.** **Review report** adds an
  inspector's name, an assessment and remarks on each section. **Finalize
  report** downloads a dated copy without scripts. The browser asks before
  discarding unsaved remarks, and the measurements stay unchanged.
- **Summary and full print layouts.** The summary keeps the metrics, any warning
  and the inspector's remarks. Both layouts work without JavaScript.
- **The report's base stylesheet, print layouts and review now come from
  `mr-qa-report-kit`**, a package shared with acr-mr-qa. `fmri-qa-report`
  requires it. `uv` installs it from its GitHub release.
- **One function now serializes the `--json` envelope, and its error entries
  are a type.** `fmriqa.analysis.record.document_text` and `ScanError` are new;
  the command line and the page both write the envelope through
  `document_text`. The output of `fmri-qa --json` is byte-for-byte unchanged and
  `JSON_SCHEMA_VERSION` does not change.
- **`fmri-qa-io`, a new distribution for file formats and filesystem IO, and
  `fmri-qa-cli` for the commands: the project is now five distributions.**
  `fmri-qa-core` (calculation), `fmri-qa-io` (files), `fmri-qa-cli` (commands),
  `fmri-qa-report` and `fmri-qa-launcher`. Everything that reads or writes a file
  moved out of core into `fmri-qa-io` (see Changed), so core is left with the
  calculation alone and can run in the browser under Pyodide.
- **`fmriqa.testing`, the synthetic phantom the tests and docs measure
  against.** `synthetic_series` builds the array and `phantom_scan` the scan;
  `fmriqa_io.testing.write_phantom` writes it as a NIfTI + sidecar. The disk is
  rendered from its exact k-space (Guerquin-Kern et al. 2012) with complex
  k-space noise, so it has a scanner's edges, Gibbs ringing and Rayleigh air
  background (`NOISE_SIGMA`), and `ghost` and `drift` add an N/2 ghost of a
  given ghost-to-signal ratio and a linear signal drift the way an acquisition
  makes them. `instability` adds a per-frame gain fluctuation shared by the
  whole frame, and `diameter` sizes the disk.
- **`fmriqa_io.convert.filing.plan_names`, the import's file naming as a pure
  function.** It maps the filenames dcm2niix wrote, and their sidecars, to the
  names `import_dicom` files them under, with no filesystem, so a browser can
  name files exactly as the command line does. `import_dicom` calls it; the
  names on disk are unchanged.
- **`fmri-qa-web`, a private sixth workspace member: the Python glue of the
  browser page.** `analyze_series`, `name_outputs`, `batch_document` and
  `contract` take bytes and return the report page, the metrics record, the
  `import_dicom` file names and the dcm2niix flags, with no file and no
  process, so they run under Pyodide. It is never published.
- **`fmri-qa.html`, the whole of fmri-qa as one offline page.** Save the file and
  double-click it: it opens from `file://` with no network, no install and no
  server, takes a folder of DICOM (or a `.zip`), converts each series with
  dcm2niix in WebAssembly, runs the same analysis and report as the command line
  under Pyodide, and downloads the NIfTI, report and `--json` record per series
  or as one ZIP. It carries the licences of everything it bundles. Built from
  `web/` with `make web`, which keeps it under a 72 MB budget; Chrome and Firefox
  are tested in CI.

### Changed

- **DICOM import, NIfTI decoding and the error classes now come from
  `mr-qa-scan-kit`**, a package shared with acr-mr-qa. Import from
  `mrqa_scan_kit` what `fmriqa.convert`, `fmriqa.warn`, `fmriqa_io.convert`,
  `fmriqa_io.paths`, `fmriqa_io.path_arguments` and `fmriqa_io.rename` held.
  `MrQaError` replaces `FmriqaError`.
  `document_text` moved from `fmriqa.analysis.record` to
  `mrqa_scan_kit.documents`.
- **The synthetic phantom's k-space simulator now comes from
  `mr-qa-phantom-kit`**, also shared with acr-mr-qa. Import from
  `mrqa_phantom_kit.kspace` what `fmriqa.testing.kspace` held.
- **An import stops when a sidecar it finds cannot be read**, instead of
  ignoring the sidecar.
- **Saved files are read only in their current format.** An analysis file
  (`.qa.nc`), a record (`.qa.json`) or a saved browser session from another
  version is refused with its version number. Analyze the scans again to replace
  it. `.qa.npz` files are no longer read.
- **A saved browser session keeps the reason a series failed.** Reopening the ZIP
  shows the series as failed, with its reason.

- **The browser page groups series by scanner and date**, shows TR and TE, skips
  DICOM files that are not MR images, and shows each result in the row of its
  series. **Analyze** replaces "Run QA on selected" and leaves finished series
  alone.
- **The browser page's `.zip` has a new layout.** `DICOM/`, `NIfTI/`, `results/`
  and `reports/` replace one folder per series. The batch file `fmri-qa.json` is
  no longer in it: each series has its own `results/<series>.qa.json`.
- **The page's shared code now comes from
  [mr-qa-common](https://github.com/jstorrs/mr-qa-common)**, which acr-mr-qa also
  uses.
- **The report's plots take every color from the `Theme`, whose defaults now
  mirror the page's colors.** `accent` defaults to `#2a78d6`, the page
  accent (was matplotlib's `tab:blue`). The new fields `secondary`,
  `overlay`, `ink`, `muted`, `rule` and `grid` set
  the second series, the ROI box and phantom outline, text, reference lines,
  axis edges and grid. Plots use two colors and tell further traces apart by
  line style, and have plain axes: no top or right spine and no legend frame.
  The phantom outline is now dashed in the same color as the ROI box (it was a
  solid cyan line beside a red box), and the in-plane motion and center-of-mass
  legends sit below their plots. The ghost-region figure keeps its own colors
  for now.
- **Figures in the report no longer have a bordered box of their own inside
  the panel.** A figure is its image with a caption beneath.
- **The report is set in the system sans-serif, in five sizes.** It no longer
  names IBM Plex, which it never shipped. Labels are sentence case in the body
  font instead of letter-spaced capitals or monospace; only metric keys stay
  monospace. Text uses five sizes, none below 11.5px.
- **The report shows its figures before the acquisition settings.** The
  sections now run Metrics, Figures, Acquisition and analysis settings,
  Definitions and methods, Source and provenance, and the bar of section links
  follows the same order. No section id changed, so links to a section or a
  figure still work.
- **The report has no footer, and says each thing once.** The report software
  and version are in the provenance table only. The statement that no
  acceptance thresholds are applied appears once, under Metrics. The
  acquisition table no longer repeats the acquisition and analysis times, which
  stay in provenance. Section introductions that repeated their headings are
  gone.
- **The report's settings and provenance rows use the reader's words.** They are
  now Detrend order, ROI width, Analysis software, Analysis file version and
  Report software, and the software rows name the package beside its version.
  The phase-encode row is now "Phase-encode axis set for this analysis" and
  reads "None", not "Unknown", when no axis was set. A missing scanner and
  acquisition line reads "Unknown", not "Unavailable".
- **A report with no warnings says so in a sentence.** The "None recorded" pill
  beside it is gone; pills now mark only warnings and unavailable values.
- **The HTML report names itself in the line under the title.** The small
  uppercase line above the title is gone; the line under the title now begins
  "fMRI QA run report", followed by the acquisition summary.
- **`fmriqa.ROI.mean` now takes an (X, Y) image and returns a `float`; the
  per-frame series of an (X, Y, T) stack is the new `ROI.mean_series`.** Passing
  a stack to `mean` raises instead of returning a series. Published numbers are
  unchanged.
- **`fmriqa.QAMetrics` no longer stores `rdc` or `percent_fluctuation`; both
  are now read off `weisskoff`.** Each is the full-ROI value of a Weisskoff
  curve, so a stored copy could only agree with the curve or be a bug. The
  constructor no longer takes either argument. Both are still readable as
  attributes, and `WeisskoffResult.percent_fluctuation` is new. The analysis
  file and every published number are unchanged.
- **`fmriqa.SmoothnessResult` no longer carries a phase-encode axis, and
  `SmoothnessResult.pe_axis`, `.ro_axis`, `.fwhm_pe`, `.fwhm_ro` and
  `estimate_smoothness`'s `pe_axis` argument are removed.** A run's phase-encode
  axis was stored twice in its metric results, once on the ghost result
  (`QAMetrics.pe_axis`) and once on the smoothness result, kept in step only by
  the pipeline passing one local to both, and the estimator never read its copy.
  `SmoothnessResult` now reports per array axis, and the phase-encode axis is
  `QAMetrics.pe_axis` alone. Callers that read `fwhm_pe`/`fwhm_ro` use
  `fwhm_axis(axis)` with `QAMetrics.pe_axis` and `fmriqa.types.readout_axis`.
  The analysis file's `fwhm_pe`, `fwhm_ro` and PSF curves are unchanged, and so
  are files already written.
- **`fmriqa.ScanMeta` now refuses a non-positive or non-finite voxel size at
  construction, and its `tr` field and `scan_meta`'s `tr` argument are
  removed.** Only the `scan_meta` factory checked the voxel size, so a
  hand-built `ScanMeta(voxel_mm=(0, 0, 3), ...)` was accepted and the pipeline
  went on to report motion in "mm" computed from a zero voxel size. The check
  now lives in `ScanMeta.__post_init__` and raises the same `InvalidScanError`.
  `ScanMeta.tr` was a second copy of `QAScan.tr` that nothing read, since the
  report's TR comes from the analysis' provenance; use `QAScan.tr`. The
  analysis file and reports are unchanged.
- **An `AnalysisSettings` with an unknown `detrend` or `center`, or a
  `pe_axis_override` that is not 0 or 1, is now refused at construction.** The
  record already held `trim_sec`, `roi_size` and `detrend_order` to their
  domains but let the other three through, so a bad choice string surfaced only
  inside the pipeline, after the scan was loaded and partly processed, and an
  axis override was checked only by equality. `pe_axis_override=1.0` failed
  with a `TypeError` deep in the ghost metric, `True` ran the pipeline and
  then failed while the analysis was being built, with an unrelated
  array-shape `ValueError`, and `numpy.int64(1)` produced a `--json` record
  `json.dumps` could not write. The constructor now
  raises `InvalidChoiceError` for `detrend` and `center`, the error the
  pipeline already raised for them, and `InvalidScanError` with `field` set to
  `"pe_axis_override"` for an axis that is not the integer 0 or 1; a bool or a
  float is refused. An integer-valued override such as `numpy.int64(1)` is
  accepted and stored as a plain `int`. `in_plane`, the function that narrows
  an axis to the in-plane pair, moved from `fmriqa.load.pe_axis` to
  `fmriqa.types` and applies the same rule. The command lines, the analysis file layout and `ANALYSIS_SCHEMA_VERSION` are unchanged.
- **`run_session`'s `notice` argument no longer accepts `None`.** Omit it to
  ignore cleanup notices.
- **The `.qa.nc` file is called the analysis file, not the analysis artifact,
  and `fmri-qa --artifact` is now `--analysis-file`.** "Artifact" means an image
  artifact to an MR physicist. The commands' help, their messages, the report
  page, the docs and the title stored in a new `.qa.nc` all say "analysis file".
  `fmri-qa-report` names its argument `ANALYSIS_FILE`. `--artifact` is gone, so
  a script that passes it fails with a usage error. Files written before the
  change load unchanged. The docs page moved to
  `user-guide/analysis-file.html`.
- **The Python API says "analysis" too, with no aliases for the old names.**
  `QAArtifact` is `QAAnalysis`, `ArtifactImages` is `SummaryImages`, and
  `InvalidArtifactError` is `InvalidAnalysisFileError`. `save_artifact`,
  `load_artifact` and `build_artifact` end in `_analysis`, and
  `ARTIFACT_SCHEMA_VERSION` is `ANALYSIS_SCHEMA_VERSION`. The modules moved:
  `fmriqa.analysis.artifact` is `fmriqa.analysis.values`, `fmriqa_io.artifact` is
  `fmriqa_io.analysis_file`, and `fmriqa.metrics.artifacts` (outliers and spikes)
  is `fmriqa.metrics.outliers`. The file format is unchanged.
- **The `--json` record is built in `fmri-qa-core`
  (`fmriqa.analysis.record`), not in `fmri-qa-cli`.** `metric_record`,
  `config_record`, `JSON_SCHEMA_VERSION` and the new `record_document`, which
  builds the whole document, moved there so any front end can write the same
  record. `fmriqa_cli.record` is removed. The output of `fmri-qa --json` is
  unchanged.
- **`write_run_page` is removed; `fmri-qa-report` now depends only on
  `fmri-qa-core` and matplotlib.** Render with `render_run_page` and write the
  string. `fmri-qa-io` has `rename.write_text_atomically` for an atomic write. The
  `fmri-qa-report` command and `fmri-qa-run` write the page that way, and the page
  is unchanged.
- **`fmri-qa-report` now installs with `fmri-qa-cli`.** `fmri-qa-report` is a
  library with no commands; install `fmri-qa-cli` for the `fmri-qa-report`
  command; `python -m fmriqa_report` is gone with it. The command itself is
  unchanged.
- **The commands moved to a new distribution, `fmri-qa-cli`.** `fmri-qa`,
  `fmri-qa-import` and `fmri-qa-hilo` are no longer installed by
  `fmri-qa-core`; install `fmri-qa-cli`. `python -m fmriqa` is now
  `python -m fmriqa_cli`. The commands themselves are unchanged.
- **`save_analysis` and `load_analysis` moved from `fmriqa` to `fmriqa_io`.**
  Import them from `fmriqa_io` (or `fmriqa_io.analysis_file`); `fmriqa` and
  `fmriqa.analysis` no longer export them. The file format is unchanged.
  `fmri-qa-core` no longer depends on netCDF4; `fmri-qa-io` does, except under
  Pyodide.
- **`import_dicom`, `ImportResult`, `ImportedSeries` and `ConversionError`
  moved from `fmriqa` to `fmriqa_io`.** Import them from `fmriqa_io`.
  `ConversionError` and `ConversionStage` are defined in `fmriqa_io.exceptions`,
  and `ConversionError` is still an `FmriqaError`. Finding and running dcm2niix
  is `fmriqa_io.convert.dcm2niix`.
  `fmri-qa-core` no longer depends on dcm2niix; `fmri-qa-io` does, except under
  Pyodide. Core keeps the converter flags as `fmriqa.convert.dcm2niix.flags`,
  for another converter to mirror.
- **`fmriqa.rename` and `fmriqa.path_arguments` are now `fmriqa_io.rename` and
  `fmriqa_io.path_arguments`.** Their contents are unchanged.
- **`QAScan.from_nifti` is replaced by `fmriqa_io.load_scan(path)`.** The new
  `fmriqa_io.scan_from_bytes(nifti, sidecar)` decodes a scan in memory, for a
  browser handed the bytes of a dropped file. `.hdr`/`.img` pairs are no longer
  accepted; a scan is a single `.nii` or `.nii.gz` file. A `.nii.gz` whose gzip
  stream is damaged (bad checksum, cut short) is now refused instead of loaded.
  `fmriqa.load.paths` is now `fmriqa_io.paths`. `fmri-qa-core` no longer
  depends on nibabel and now needs only numpy, scipy and scikit-image. The
  rules that read a parsed sidecar are public in core:
  `fmriqa.load.pe_axis.pe_axis_from_sidecar`,
  `fmriqa.load.repetition_time.resolve_repetition_time` and
  `fmriqa.load.metadata.scan_meta`.
- **The import packages are renamed to match the project: `fmriqc` is now
  `fmriqa`, `fmriqc_report` is `fmriqa_report`, and `fmriqc_launcher` is
  `fmriqa_launcher`.** `FmriqcError` is `FmriqaError`. The distribution and
  command names are unchanged, and saved analysis files still load. The SVG element
  ids in rendered reports change with the name, so a report re-rendered from an
  old analysis file differs from the original in those ids only.
- **The motion registration covers the whole phantom edge.** The watershed
  phantom mask ends at the steepest point of the phantom boundary, so the fit
  saw only the inner half of the edge, about half the gradient it runs on. It
  now runs over that mask dilated by two voxels (`MOTION_MASK_DILATION`),
  limited to `valid_mask`. Every other metric still uses the undilated mask.
  Motion traces and peak motion metrics are less noisy: on an FBIRN scan the
  frame-to-frame jitter drops by about a third. A scan whose fit used to fail
  on some frames may now converge.
- **The documentation builds as one Sphinx project, `docs/`.** The landing page
  and the packages' pages are one site with one navigation tree, built by
  one `sphinx-build` into `build/site`; the pages themselves are unchanged. The
  package pages moved from `packages/*/docs/` to `docs/user-guide/`, and the
  launcher's and report's were renamed after what they describe:
  `command-line.md` is `fmri-qa-run.md`, `output.md` is `run-output.md`,
  `usage.md` is `fmri-qa-report.md`, `page.md` is `report-page.md` and
  `library.md` is `report-library.md`. The site no longer has the `core/`,
  `report/` and `launcher/` subdirectories, so a bookmark into one must be
  updated, and the `make docs-core`, `docs-report` and `docs-launcher`
  targets are gone; `make docs` builds everything.
- **`resolve_roi` is exported from `fmriqa`; prep/metrics/load modules declare
  `__all__`; the helpers listed were made private.** `fmriqa.resolve_roi` is
  the summary ROI the ROI metrics take, so calling them yourself no longer
  reaches into `fmriqa.prep.geometry`. Every `fmriqa.prep`, `fmriqa.metrics`
  and `fmriqa.load` module, and `fmriqa.types`, now lists its building blocks
  and tuning constants in `__all__`, and `fmriqa.hilo.__all__` gains
  `hilo_stats`. Helpers used in only one module are private. Moved:
  `fmriqa.prep.imaging.roi_indexes`, `image_center`, `clamp_center` and
  `find_phantom_center` become `fmriqa.prep.geometry._roi_indexes`,
  `_image_center`, `_clamp_center` and `_find_phantom_center` (`ROI.index` is
  the public form of `roi_indexes`), and `fmriqa.prep.imaging.geomean`
  becomes `fmriqa.metrics.smoothness._geomean`. Renamed in place with a
  leading underscore: `fmriqa.prep.imaging.phantom_area`,
  `fmriqa.prep.detrend.poly_degree` and `spline_nodes`,
  `fmriqa.metrics.ghost.ghost_ratio`, `fmriqa.validation.validate_scan`,
  `fmriqa.convert.naming.sanitize` and
  `fmriqa.analysis.serialize.netcdf.NetcdfContent`. Code importing any of
  these by their old names must change; no computed value changes.
- **Clicking a figure in the HTML report enlarges it, and clicking the enlarged
  figure closes it.** The separate Enlarge and Close links are gone, and
  closing returns to the figure rather than to the top of the Figures section.
  The mechanism is still CSS alone, so the page carries no script, and a
  printed report is unchanged.
- **Loaded scan affines now use millimeters, matching their voxel sizes.**
  Equivalent NIfTI geometry encoded in meters, millimeters, or microns can now
  be paired for high/low analysis. Conversion includes affine translation;
  unknown spatial units assume millimeters with one warning per scan. Direct
  `QAScan` callers must supply affines in millimeters too.
- **Outlier plots no longer show `qthr` as a chance fraction.** The threshold
  uses `Q^-1(qthr / n_frames)`, so `qthr` is a tuning parameter, not an expected
  per-frame outlier fraction. Report and analysis documentation now describe
  that distinction, and the misleading reference line is removed. The
  estimator, default, numeric results, and stored `outlier_qthr` field are
  unchanged.
- **An `AnalysisSettings` with an impossible knob is now an `InvalidScanError`
  at construction.** The record that is the run's request held none of its own
  domains: a non-finite or negative `trim_sec`, a `roi_size` of zero or less,
  and a negative `detrend_order` were checked by `validate_qa_run` for a run and
  again, in a second spelling, by `validate_analysis` at the archive door, so a
  record built for either and used for neither carried a knob nothing could
  honour. `AnalysisSettings.__post_init__` holds all three now, as the three
  analysis file records above hold theirs, and both validators keep only what they
  alone can see — for `validate_qa_run`, what the request means for *this* scan.
  `InvalidScanError` rather than the `ValueError` those records raise, because
  it is the error the pipeline already refused these values with and it carries
  the field and value; it is a `ValueError` too, so a stored document that
  breaks a domain still fails its load as an `InvalidAnalysisFileError`. The
  on-disk layout, `ANALYSIS_SCHEMA_VERSION` and the CLI are untouched.
- **`run_qa` and `preprocess` take an `AnalysisSettings` record instead of loose
  knobs.** The five request knobs and every one of their defaults were spelled
  in `AnalysisSettings`, again in `run_qa`'s signature, and three of them a
  third time in `preprocess`'s, with `analyze` unpacking the record it held back
  into keyword arguments; a default edited in one spelling alone left
  `analyze(scan)` and `run_qa(scan)` disagreeing about what an unqualified run
  is. `AnalysisSettings` is now the library's single definition of every
  analysis default, and the record a run answered is the record it publishes. A breaking change to
  a pre-release API: `q.run_qa(scan, roi_size=9)` becomes
  `q.run_qa(scan, q.AnalysisSettings(roi_size=9))`, and `pe_axis` is the
  record's `pe_axis_override`. The CLI, its flags and the on-disk analysis file are
  unchanged.
- **`phantom_plausible` now takes `fraction` and `contrast` as keyword-only
  arguments.** The two are same-typed floats on different scales — a share of
  the frame in [0, 1] and a phantom/background intensity ratio typically well
  above 1 — with an order nothing at a call site revealed, so a swap
  type-checked and silently inverted the single definition of "this
  segmentation held": the figure slice selection ranks slices by and the
  analysis file publishes as `phantom_mask_ok`. All three call sites now name both
  arguments.
- **An impossible `Provenance` or `RoiBox` is now a `ValueError` at
  construction too.** The same, for the two records that describe the run and
  the ROI box: a series with no frames, a non-positive or non-finite `tr`, a
  `slice_index` past the `n_slices` beside it, a voxel with no size, and a ROI
  box that is not square or whose bounds run backwards are refused by
  `Provenance.__post_init__` and `RoiBox.__post_init__`. `validate_analysis`
  keeps only what it alone can see — that the box also lies inside the image it
  is drawn on. Messages, the on-disk layout, and `ANALYSIS_SCHEMA_VERSION` are
  unchanged.
- **A `Measurements` that contradicts itself is now a `ValueError` at
  construction, not an `InvalidAnalysisFileError` at save.** The record's
  single-record invariants — a directional `fwhm_pe`/`fwhm_ro` beside a
  `pe_axis` that resolved, a clipping block answered as a unit, each flag
  agreeing with its count, a `phantom_contrast` that is non-negative or
  unrecorded — were checked
  only by `validate_analysis`, which runs at the archive door; an analysis file
  built in-process and printed or rendered without ever being saved was never
  checked at all. `Measurements.__post_init__` holds them now, so the illegal
  record cannot be built. What is refused is unchanged, down to the message
  text: a stored document that breaks one still fails its load as an
  `InvalidAnalysisFileError`, and the on-disk layout and
  `ANALYSIS_SCHEMA_VERSION` are untouched.
- **`QAImages.detrend_method` and `.detrend_order` are one field, `detrender:
  Detrender | None`.** The pair was one fact split in two — the order means a
  polynomial degree or an interior-knot count depending on the method, so a
  `QAImages` could claim a fit that never ran (spline, degree 3 from a poly
  fit). `preprocess` now sets `detrender` to the exact `Detrender` it applied;
  `AnalysisSettings.detrend_order`, the published analysis file value, is
  unchanged.
- **`estimate_motion`, `estimate_center_of_mass` and `estimate_smoothness` take
  a `VoxelSize` instead of a raw `voxel_mm` tuple.** Each rebuilt its own
  `VoxelSize(voxel_mm)` from the same header pair `run_qa` had already sliced,
  the type whose whole purpose is to be the one answer to "is the size known,
  what is it on this axis" -- three separate rebuilds of an answer already
  settled once. The parameter is now `voxel: VoxelSize = UNKNOWN_VOXEL_SIZE`,
  and the header triple is sliced exactly once, by the new
  `VoxelSize.in_plane(voxel_mm)` classmethod, and threaded through from there.
- **Reading or rendering an analysis file no longer loads the calculation stack.**
  `fmriqa.analysis` re-exported `analyze` and `build_analysis` eagerly, so
  importing anything from the analysis file facade — `load_analysis`, or any of the
  value objects the `fmri-qa-report` package reads — executed the pipeline and
  behind it scikit-image, scipy, nibabel and the metrics. Those two names are
  now resolved on first access instead, and nothing else about the facade
  changes: `import fmriqa_report.cli` in a fresh interpreter fell from 3.7 s to
  2.1 s, and a runtime probe beside the layering scan now holds the seam to
  what actually loads rather than to what the imports say.
- **`spline_nodes`, `poly_degree` and `spline_residuals` drop the `cutoff_s` and
  `degree` parameters nothing ever passed.** `poly_degree(y, tr, cutoff_s)` sat
  `cutoff_s` right next to `tr` — both seconds, both floats — so a swapped
  positional call like `poly_degree(y, 200.0, 2.0)` type-checked and returned
  a degree inflated 100x. No caller anywhere in the tree ever passed
  `cutoff_s` or `degree`; the cutoffs remain exactly what they were, the
  module constants `POLY_CUTOFF_S`, `SPLINE_CUTOFF_S`, and `SPLINE_DEGREE`,
  now read directly instead of threaded through as overridable defaults.
- **`Provenance`'s six identity fields — `scan`, `source`, `created`,
  `core_version`, `tr`, and `n_frames` — are required.** They defaulted to
  `""` and `0`, values the analysis file validator rejects outright — so
  `Provenance()` built an object nothing downstream could use. Every real
  constructor already supplied all six; only the useless default is gone.
- **`separate_noise` and `detect_saturation` now take their numeric parameters
  as keyword-only arguments.** `separate_noise(mean_high, mean_low, var_high,
  var_low, ...)` took four same-typed floats whose order is the entire
  meaning: swapping the two means type-checked and inverted `M -> 1/M`,
  producing a negative instability variance and silently taking the
  documented fallback branch, while swapping the two variances was equally
  silent. `detect_saturation(data, slope, inter, trim, ...)` took `slope` and
  `inter` positionally right next to each other — swapped, they still
  type-checked and made the rail test report a clean series, the exact
  failure the module's docstring says must not be possible. Both are
  keyword-only now (arrays and `data` stay positional); every call site
  names its arguments.
- **`trim_count` and `trim_initial` now take `tr` and `trim_sec` as keyword-only
  arguments.** Both are durations in seconds, in an order nothing at a call
  site revealed — and the order is the reverse of the division they perform
  (`trim_sec / tr`). A swap type-checked and returned a plausible wrong frame
  count (with `tr=2.0, trim_sec=5.0` the correct answer is 2, the swapped one
  0), silently shifting every downstream metric and the published `n_trimmed`.
  Keyword-only closes that off; every call site now names both arguments.
- **`ghost_masks`, `ghost_ratio` and `estimate_center_of_mass` no longer invent
  the mask or the axis a caller did not pass.** `ghost_masks` fell back to an
  all-valid mask and `estimate_center_of_mass` to `edge_valid_mask` at its own
  `zero=0.0` default; but an image with a nonzero NIfTI `scl_inter` nulls its
  edge to the intercept, not to `0.0`, so a mask built against `0.0` finds no
  nulled edge on exactly the scans where it matters, and the edge's constant
  line entered the ghost ratio or pulled the centroid with nothing to say so.
  `ghost_ratio` already refused to default its mask for this reason, but still
  defaulted `pe_axis` to `0` — a ratio along an axis nothing measured.
  `valid_mask` is now a required keyword on all three, and `ghost_ratio`'s
  `pe_axis` has no default: pass `QAImages.valid_mask` or
  `edge_valid_mask(image, zero=...)`, and the axis the run resolved.
- **The analysis file is written as a netCDF-4 file (`<scan>.qa.nc`), not a
  compressed `.npz`**, so the readers a site already has can open it with
  nothing installed. MATLAB's `ncread`, `ncinfo`, `ncdisp` and `ncreadatt` are
  built in and need no toolbox; R has `ncdf4`; `ncdump` is a shell command;
  netCDF4-python and xarray are one call. A `.npz` reached none of them without
  third-party code — npy-matlab plus a manual unzip on the MATLAB side, RcppCNPy
  numeric-only on the R side — and could never carry the JSON document in a form
  any of them accepted. The arrays keep the dotted names they had
  (`curves.weisskoff.cv`, `images.ghost.pe_ghost`), now declared over shared
  named dimensions (`frame`, `frequency`, `row`, `col`, …) so a reader sees
  which arrays lie along the same axis instead of inferring it from equal
  lengths; every one is deflated and carries a Fletcher-32 checksum over its own
  stored bytes, so damage there is loud rather than a plausible number — damage
  to the container's metadata can still redirect a read, so the checksum makes
  corruption noisy, not the file tamper-proof;
  boolean masks are stored as `uint8` marked in CF style
  (`flag_values`/`flag_meanings`), since netCDF has no boolean type; **every
  scalar the document holds is published as its own global attribute**, a
  nested object flattening into the name (`settings.roi_size`,
  `measurements.snr`, `provenance.tr`, `curves.psf.fwhm`, `images.roi.row0`,
  …), so no reader has to decode JSON at all — a list becomes the vector of its element type,
  so `provenance.voxel_mm` is three doubles and `provenance.matrix` two integers
  in one read, and a list of words one space-separated text, so
  `curves.psf.labels` reads `PE RO`; and the JSON document rides verbatim in the global
  attribute `document`, beside cheap `schema_version`, `title`, `source` and
  `Conventions = "CF-1.10"` globals. A field the document spells `null` — the
  quantity does not apply, or nothing recorded it — has no attribute at all,
  which is what keeps it distinct from a NaN, which says the estimator could not
  resolve it. Provenance text is whatever a file system or a scanner header
  supplied and is written as UTF-8 `NC_CHAR` rather than held to the closed
  vocabularies the string measurements are; a name Python holds as a lone
  surrogate, which has no UTF-8 form at all, rides as its `\udcff` escape in the
  attribute, with the document beside it still spelling the name exactly. No schema
  change — the document's fields and their meanings are identical, only the
  envelope differs — and the loader
  tells the container by the file's leading bytes, not its suffix. Three costs,
  stated plainly. `fmri-qa-core` now depends on
  `netCDF4`, a ~10 MB wheel carrying libhdf5 and libnetcdf — the Unidata C
  library MATLAB, R and Octave are themselves linked against, which is what
  makes "the file opens there" a claim and not a hope. A netCDF-4 file is an
  HDF5 file, and HDF5 takes an advisory lock on every file it opens: on an NFS
  or SMB share whose locking is disabled or broken, a reader may need
  `HDF5_USE_FILE_LOCKING=FALSE` in its environment where a plain read would have
  worked, and this package deliberately does not set it for the whole process.
  And HDF5 carries about 110 KB of fixed metadata for a layout this size, so the
  test phantom's analysis file is 135 KB against the `.npz`'s 24 KB; the overhead does
  not grow with the scan (a 128×128×300 acquisition is 441 KB against 230 KB),
  and compression keeps the rest close.

  **Every dimension also carries a coordinate variable**, so a reader gets the
  values along an axis and not just its name: `frequency` and `roi_width` are
  the same numbers as `curves.spectrum_hz` and `curves.weisskoff.roi_sizes`,
  `frame`, `row`, `col`, the two PSF sample axes and the hull's vertices are the
  index along the axis, and the three length-2 label axes name their positions
  in CF flags (`image_axis` "row col", `hull_coord` "x y", and `psf_direction`
  the document's own PSF labels -- "PE RO", or "axis0 axis1" on a run where no
  phase-encode axis resolved) rather than as netCDF strings, which Octave and
  older readers handle poorly. `frame` counts from the *analyzed* series, as every frame index in the
  analysis file does, and its `comment` says so — the acquired volume number is the
  index plus `provenance.n_trimmed`. Where an axis's real values cannot be a
  coordinate variable — the seconds along `frame` are `curves.time`, and the PSF
  lags differ by direction and so are 2-D — the variables point at them with a
  CF `coordinates` attribute, so `xr.open_dataset` gives both the index and the
  quantity and `ds["curves.roi_signal"].plot()` draws against seconds. The axes
  are derived when the file is written and never read back, exactly as the
  `measurements.*` attributes are; they are stored unfiltered and contiguous,
  and add 3,322 B to the test phantom's analysis file.

- **The analysis file's `__document__` member is stored as UTF-8 bytes (`uint8`),
  not a NumPy `<U` string**, so the readers a site is likely to already have can
  open it. npy-matlab maps exactly `u1 u2 u4 u8 i1 i2 i4 i8 f4 f8 b1` and errors
  on anything else, and RcppCNPy reads numeric types only — so a `<U` document
  was the one member neither MATLAB nor R could touch, while every measured
  array in the same archive read fine. As `uint8` it is an array they already
  handle, and because `json.dumps` escapes non-ASCII to `\uXXXX` the bytes are
  ASCII whatever a file name or scanner field contains, so MATLAB's `char()`
  converts it directly. It is also 3.8× smaller (7,436 → 1,955 bytes on a
  fixture): `<U` is UCS-4 and was spending four bytes on each ASCII character.
  No schema change — the document's content and layout are identical, only the
  envelope differs — and `load_analysis` reads both forms, telling them apart by
  dtype, because the schema version lives *inside* the document and cannot be
  consulted first. The container has since changed
  again: the document now rides in a netCDF global attribute (above).

- **`fmri-qa` and `fmri-qa-report` expand their own wildcards**, so the
  command lines this project prints work in PowerShell and cmd. A POSIX shell
  expands `data/*.nii.gz` before the command starts; PowerShell does not, so
  the line `fmri-qa-import` prints for the user to paste — `analyze with:
  fmri-qa data/*.nii.gz` — arrived as a single literal argument and failed with
  `No such file or no access: 'data/*.nii.gz'`, naming a path nobody typed and
  giving no hint that the shell was the difference. Both commands now expand a
  pattern that names nothing on disk. An argument naming an existing path is
  never treated as a pattern, so a file whose name contains `*`, `?` or `[`
  still works, and on POSIX — where the shell has already expanded — every
  argument takes that path and nothing changes. A pattern matching nothing is
  still reported as a missing input rather than dropped, so a mistyped pattern
  cannot quietly analyze fewer scans than were asked for.

- **`--analysis-file` files into a directory that already exists**, instead of
  failing after the analysis. With one scan `PATH` was taken literally, so the
  natural `mkdir results` followed by `--analysis-file results` ran the whole
  analysis and then failed moving the finished file onto the directory --
  `[WinError 5] Access is denied` on Windows, `IsADirectoryError` elsewhere,
  neither naming the actual mistake, and the metrics table printed just above
  it made the run look like it had worked. An existing directory now takes
  `<scan>.qa.nc` the same way a batch does. A `PATH` that is not an existing
  directory is still the output file name, so nothing that worked changes: a
  file and a directory cannot share a name, and the old behavior in this case
  was an error, never a written analysis file.

- **dcm2niix is now a dependency of `fmri-qa-core`, not the `dicom` extra.**
  The extra spared a ~3 MB compiled binary to people who only analyze NIfTI,
  and cost more than it saved: `fmri-qa-import` was the one command that could
  be installed and still not run, and the way it broke was ordinary — a `uv
  sync` without `--all-extras` removes an extra it had installed earlier, so a
  working importer became `dcm2niix: not found` with nothing in the command
  history to explain it. Installing `fmri-qa-core` now brings a converter.
  `pip install 'fmri-qa-core[dicom]'` still installs (pip warns that the extra
  is unknown and proceeds); drop the `[dicom]` when convenient. A site running
  its own dcm2niix names it with `fmri-qa-import --dcm2niix` — note that the
  bundled binary is preferred over `PATH`, so an install that previously picked
  up a vendor build from `PATH` will now use the bundled one unless it is
  named. The "not found" message no longer points at the removed extra.

- **The row/col direction and the phase-encode axis can no longer disagree.**
  `ScanMeta.pe_dir` (published as `Provenance.pe_dir`) took the sidecar's
  `InPlanePhaseEncodingDirectionDICOM` wording when it was present, while the
  *axis* came from whichever source ranked highest — so a sidecar whose DICOM
  tag contradicted its BIDS fields produced an analysis file naming one axis and
  labelling it as the other, and the report showed a direction the ghost masks
  were not built on. `pe_dir` is now the word for the axis the loader resolved,
  and is `None` when it resolved none (including a through-plane `k`, where the
  run estimates an axis from the ghost instead). `Measurements.pe_label`
  follows the same rule and names the axis the run measured on, whatever
  settled it; an explicit `--pe-axis` is still the one thing that may separate
  the two, since they answer different questions. No schema change: no field is
  added, removed or retyped, and an existing analysis file keeps the value its build
  measured. Unaffected unless a sidecar contradicted itself.

- **The phase-encode axis now reads dcm2niix's `PhaseEncodingAxis`**, between
  `PhaseEncodingDirection` and the raw `InPlanePhaseEncodingDirectionDICOM` tag.
  It is what dcm2niix writes when it resolved the axis but could not determine
  the polarity from vendor private data — and the axis is the entire answer this
  pipeline needs, since ghost placement is symmetric. It outranks the DICOM tag
  because it already speaks in NIfTI array letters, where (0018,1312) speaks in
  DICOM's row/col image frame and needs a mapping of ours to become an axis. On
  an axial acquisition the two agree; where they do not, an oblique or
  transposed series previously took the DICOM tag's answer or fell through to
  the header's `dim_info`.
- **The workspace has a third member, `fmri-qa-launcher`.** `make license`
  now also checks its copy of the root `LICENSE`, and `panel.py` — Tk widget
  construction with no display in headless CI — is named in
  `tool.coverage.run.omit`, the one exemption from the coverage floor, since
  everything it decides that can be a pure function already lives in
  `worker.py`/`panel_state.py`/`request.parse_form` and is covered there.
- Every frozen value object in `fmriqa` now declares `slots=True`, as the
  analysis-side ones already did — an attribute a typo invents is rejected
  rather than silently created. `QAImages` is the one exception and now says so
  at its decorator: its summary images are `cached_property`, which needs a real
  instance `__dict__` to cache into.
- `analysis.build._provenance` no longer re-lists the nine identifying
  `Provenance` fields to add the sidecar block to them; `dataclasses.replace`
  carries them. Every sidecar field is still spelled out, since the analysis file's
  acquisition block is a published contract.

- **The detrender is a value object, not an anonymous `(callable, int)` pair.**
  `prep.detrend.Detrender` carries the `method` and the `order` it resolved to
  and *is* the operator: `Detrender.for_series(center_slice, tr, method)`
  derives the fit complexity, and calling the result detrends an array.
  It replaces `detrend_fn`, whose returned tuple callers destructured
  positionally -- `hilo.stats` discarded the order with a `_`, and `preprocess`
  recorded `QAImages.detrend_method` from its own *argument* while taking the
  order from the fit, two sources for one decision. Both now read off the
  detrender that actually ran. Applying a detrender dispatches on `method` as
  exhaustively as choosing one does, so a new `DetrendMethod` member is a type
  error at both ends. Detrended output is unchanged, bit for bit.
  `Detrender` is exported from `fmriqa` in place of `detrend_fn`.

- **Adding an option to a closed set is now a type error at every place that
  dispatches on it.** The three functions that switch on an option `Literal`
  -- `detrend_fn` (`DetrendMethod`), `resolve_roi` and `select_slice`
  (`RoiCenter`) -- ended in a fall-through `raise InvalidChoiceError`, so a new
  method or localization mode type-checked clean everywhere and failed only at
  runtime, on the scan that first used it. Each now guards the runtime contract
  up front and then matches exhaustively, ending in `typing.assert_never`:
  the guard keeps the same `InvalidChoiceError` and message for an untyped
  caller, while the match makes an unhandled member fail `mypy` and `pyright`.
  `detrend_fn`'s two branches move into `_poly_detrender`/`_spline_detrender`
  and `select_slice`'s phantom search into `_largest_phantom_slice`, so the
  dispatch reads as dispatch. No behaviour changed, warning attribution
  included.

- **A detected clip rail is one object, so its fields cannot come apart.**
  `SaturationResult` carried `ceiling`, `bits`, `worst_volume` and
  `worst_count` as four independently-optional fields that `detect_saturation`
  always set together or not at all; they now sit behind a single
  `rail: ClipRail | None`. `ceiling` and `bits` remain readable as properties,
  so the analysis file's flat `clip_ceiling`/`clip_bits` fields are unchanged, as are
  `suspected`, `clipped`, `clipped_kept` and the two trim-split counts --
  those stay on the result because zero is a true answer for them, where
  "which volume was worst" has none without a rail. `ClipRail` is exported
  from `fmriqa`.

- **The in-plane voxel size is a value object that carries its own unit.**
  `prep.scale.VoxelSize` holds the in-plane mm/voxel pair (or None when the
  header did not say) and answers the three questions the length-reporting
  metrics each used to answer for themselves: `unit` ("mm" when the size is
  known, else "vox"), `per_axis` (the scale factor, 1.0 when it is not), and
  `magnitude` (per-axis displacements to a length). `MotionResult`,
  `CenterOfMassResult` and `SmoothnessResult` now carry a `voxel: VoxelSize`
  in place of `voxel_mm: tuple[float, float] | None`, and their estimator
  functions still take a plain `voxel_mm=` tuple, so call sites are unchanged.
  This removes two byte-identical `displacement` implementations, a third
  per-axis scaling helper, and the three separate spellings of
  `"mm" if voxel_mm is not None else "vox"` in the analysis file builder;
  `prep.imaging.normalize_voxel_mm` is superseded by the constructor, which
  coerces the header's numpy scalars to plain floats. No metric value, unit, or
  analysis file field changed. `Provenance.voxel_mm` and `ScanMeta.voxel_mm` are a
  different thing (the full three-axis header zooms) and are untouched.

- **The phase-encode axis is a closed type, not a bare `int`.** `PeAxis`
  (`Literal[0, 1]`) and its derived `PE_AXES` tuple join the option `Literal`s
  already in `fmriqa.types`, and everything from `preprocess` inward is
  annotated with it: the ghost family, the smoothness result, the pipeline's
  resolution, and the analysis file's `settings.pe_axis_override` /
  `measurements.pe_axis`. The loader still reads a plain `int | None`, because
  a BIDS sidecar may legitimately name the through-plane axis; the single
  narrowing point between the two is the new `load.pe_axis.in_plane`. Three
  runtime domain checks fall out as a result — `SUPPORTED_PE_AXES` (now
  `PE_AXES`) and the two `pe_axis in (None, 0, 1)` assertions in the analysis file
  validator, which the field annotations now carry on both save and load.
  `PE_ROWCOL` is keyed by `PeAxis` and so is total, retiring the two-step
  lookup the analysis file builder used to reach a `PeLabel` through. The readout
  axis has one definition, `types.readout_axis`, in place of three inline
  `1 - pe_axis` spellings. `fmri-qa --pe-axis` takes the same `{0,1}` it always
  did, and no metric value changed.
- `QAMetrics.pe_axis` is now a property reading `ghost.pe_axis` rather than a
  field beside it. The axis and the ghost family are one fact — there is no
  ghost result without an axis, and `estimate_ghost` already records the axis
  it measured on — so a second copy could only agree or be a bug, and
  "resolved an axis but measured no ghost" was a state the type allowed. Reading
  `metrics.pe_axis` is unchanged; constructing a `QAMetrics` no longer takes
  (or accepts) a `pe_axis=` argument.

- **Two files that had grown into several topics are now subpackages**, by
  the one-file-one-topic rule in `style/architecture.md`. `fmriqa.cli` splits
  into a module per command (`qa`, `hilo`) plus the pieces they report through
  (`table`, `record`, `destinations`, `arguments`);
  and `fmriqa.analysis.serialize` splits at its own section banners into
  `decompose` / `compose` / `migrate`. At the time, every import path a caller
  used was unchanged (`fmriqa.cli:main`, `fmriqa.cli:hilo_main`,
  `fmriqa.save_analysis`/`load_analysis`) and no rendered output changed. The
  commands and the analysis file functions have since moved; see the `fmri-qa-cli`
  and `fmri-qa-io` bullets above.
- `fmriqa.hilo` (307 lines) is now a subpackage by the same rule: `result`
  holds `HiLoResult` and the pure `separate_noise` algebra that fills it,
  `mask` holds `phantom_core_mask` and its `HILO_ERODE` tuning constant,
  `stats` holds the per-scan mean/SD reduction, and `compatibility` holds the
  geometry/acquisition checks; `__init__` keeps the `run_hilo` orchestration.
  `fmriqa.hilo`, `run_hilo`, `HiLoResult`, `separate_noise`, `phantom_core_mask`,
  and `HILO_ERODE` all still import from `fmriqa` exactly as before, and
  `fmriqa.__all__` is unchanged. The two helpers `run_hilo` calls across the
  new module boundary are now public (`hilo_stats`, `require_compatible_scans`)
  rather than underscore-prefixed, for the same reason as below.
- The report's format-agnostic content API is spelled public, since the
  format drivers in `formats/` are documented to consume it: `panels.timeseries`
  exports `plot_*`, `panels.images` exports `panel_figs`, and `summary` exports
  `acquisition_line` / `device_line` / `provenance_line`.
  `fmriqa_report.__all__` is unchanged, so the distribution's public surface
  is the same. Likewise `prep.imaging.clamp_center` / `geomean`, which the
  geometry and smoothness modules already imported across module lines.
- `run_qa` writes the settings it was called with onto `QAResult.settings`
  (with the detrend order it resolved), and `build_analysis(result)` publishes
  those; its `settings` parameter is gone. It used to fill in defaults when
  none were passed, so a result computed with no trim, phantom centering, or
  a forced PE axis could be published as the default run. `AnalysisSettings`
  lives in `fmriqa.pipeline` (still exported from `fmriqa`), and its
  `roi_size` is now the side *requested*; the side analyzed is
  `images.roi.size`, as it always was.
- The phase-encode axis is estimated from the Nyquist ghost in one place, the
  pipeline. The loader (`QAScan.from_nifti` then, `fmriqa_io.load_scan` now) no
  longer estimates it (its `estimate_pe` parameter is gone) and only reports what
  the sidecar and header say, so the load layer no longer depends on the metrics
  layer.
- `Measurements.fwhm_unit`, `Measurements.pe_label`, and `PsfCurves.unit` are
  closed sets (`LengthUnit`, `PeLabel` in `fmriqa.types`), and `load_analysis`
  refuses a stored value outside them. `FBIRN_ROI_SIZE` lives in
  `fmriqa.types`, shared by the ROI resolver and the analysis file's default.
- `QAImages` caches its derived summary images instead of recomputing each
  full-slice reduction on every access.
- The `notebooks` extra is no longer published with `fmri-qa-core`; the
  notebook stack is a root dependency group taken with `make sync-notebooks`.
- pre-commit runs the locked `ruff` through `uv run`, so the hook and
  `make check` cannot disagree on formatting. The style guides describe the
  tooling this repository actually has.

- **The single `fmri-qa` distribution is split in two: calculation and
  presentation.** `fmri-qa-core` (import `fmriqa`) holds the calculation half
  and depends on nothing that draws; `fmri-qa-report` (import `fmriqa_report`)
  holds the plots and the HTML report and consumes only a `QAAnalysis`. This was
  the first step toward the five-distribution layout described in the first
  Added bullet; see `notes/analysis_report_split.md`.
- A report header now shows the phase-encode direction that was actually used.
  It previously preferred the sidecar's DICOM direction even when `--pe-axis`
  overrode the axis, so the header could disagree with the metrics table.
- Phase encoding is explicitly limited to the in-plane axes supported by the
  single-slice metrics.
- `fmri-qa-report` declares its dependency on `cycler`, which its `Theme` imports
  directly and which had until now arrived only as a matplotlib transitive.

### Added

- **`make docs` builds one documentation site, with pages for every package.**
  Each package keeps its own Sphinx project, and all of them build into
  `build/site`: a landing page at the root, the analysis pages under `core/`,
  and new pages for `fmri-qa-report` (the command, what the page shows and
  what an embedding site must allow, rendering from Python) and
  `fmri-qa-launcher` (the `fmri-qa-run` options and exit codes, the desktop
  panel, what a run writes). Links between packages are checked against each
  other's local inventories, never the network, and a final pass fails the
  build on any relative link that does not land on a file inside the site.
  The analysis pages move from `packages/fmri-qa-core/docs/_build/html` to
  `build/site/core`, and now build from a fresh checkout.
- **The `fmri-qa-launcher` package: `fmri-qa-run`, one command from a DICOM
  directory to a report per series.** `fmri-qa-run DICOM_DIR OUTPUT_DIR`
  converts, analyzes, and renders every series it finds, writing one folder
  per series under `OUTPUT_DIR` — named for the series and holding the
  converted scan, its sidecar, the `.qa.nc` analysis file, and a self-contained
  HTML report — with the four appearing together only once every one of them
  is written. A series whose folder already exists is refused, never
  replaced; a failure in one series is reported and every other series is
  still attempted. Analysis defaults are `fmriqa`'s own, so the numbers match
  a `fmri-qa` run by hand — a test pins the equality. `--trim-sec`,
  `--detrend`, `--center`, `--roi-size`, `--anonymize`, and `--dcm2niix` cover
  the same ground `fmri-qa`/`fmri-qa-import` do; `--open` opens the report
  (or, for several series, the output folder) once the run finishes. stdout
  carries only each published report's path, one per line; everything else —
  progress, refusals, failures, warnings — goes to stderr, and the exit code
  is `0` when every series published, `1` when any was refused or failed, `2`
  on a usage error. With neither directory given, `fmri-qa-run` opens a
  desktop panel instead, also reachable directly as `fmri-qa-panel`
  (a `gui-scripts` entry point, so no console window on Windows): DICOM and
  output folders, an advanced-options section for the four analysis knobs
  above, a progress bar and log, and an "Open results" action. Closing the
  window mid-run stops the run after the series in progress finishes;
  closing again quits immediately without waiting. The package adds no
  third-party dependency of its own — the panel is built on stdlib
  `tkinter` — and a layering test keeps `tkinter` out of `fmri-qa-core` and
  `fmri-qa-report`.
- **`fmri-qa-report`, the reporting command: one analysis file in, one
  self-contained HTML page out.** `fmri-qa-report ANALYSIS_FILE --html FILE` renders
  a saved analysis file to a single file that opens by double-click from `file://`
  with no network and no sibling asset: the stylesheet is inlined in a
  `<style>` block, all fourteen figures are embedded as
  `data:image/svg+xml;base64,...` sources, and the page carries no JavaScript.
  The layout is a masthead with an identity block, metric tiles, hairline
  key/value tables, and grouped figure panels; dark mode follows the OS
  setting (figures stay on a white plate so plotted data keeps its colors), a
  print stylesheet lays the report out for paper, and a figure enlarges to fill
  the viewport through a CSS-only `:target` toggle. `--html` is required and
  takes exactly one analysis file; a wildcard that matches several is a usage
  error. The write is atomic and honours the umask: a reader never observes a
  partial file, and a failed render or write never disturbs an existing
  destination. From Python, `render_run_page` returns the document and
  `write_run_page` writes it; `render_figures` and `RenderedFigure` are the
  in-memory figures every page builds on.
- **`InvalidAnalysisFileError` is now reachable from `fmriqa.analysis`.** It is the
  one error `load_analysis` raises, and it was previously only reachable
  through `fmriqa.exceptions` — off limits to `fmri-qa-report`, which may
  import only `fmriqa.analysis` and `fmriqa.types`. A reader of an analysis file can
  now catch it by name instead of a blanket `except Exception`.
- **`fmri-qa-hilo --version` now works.** `fmri-qa` and `fmri-qa-import` each
  carried their own copy of the flag and `fmri-qa-hilo` had none, so asking it
  for its version was a usage error. All three now share one, and answer alike.
- **`fmri-qa-import`: DICOM in, QA-ready NIfTI out.** Point it at a directory and
  it runs [dcm2niix](https://github.com/rordenlab/dcm2niix), pinning the flags a
  QA conversion cannot be left to chance on — above all `-l o`, which keeps the
  scanner's stored integers. dcm2niix's `-l y` rescales them while still writing
  an *integer* NIfTI, so `QAScan.stored_integer` sees nothing wrong and the
  saturation check reports a clipped acquisition as clean rather than as not
  determinable; `-g i` makes the pinning stick past a site's `~/.dcm2nii.ini`.
  Each series is filed as `<date>_<time>_s<NNN>_<description>`, built from the
  BIDS sidecar because dcm2niix's `-f` template cannot produce those four fields:
  `%t` is the study's time (the same for every series in a session), `%s` is not
  zero-padded (so series 11 sorts before series 2), and `%d` keeps the protocol's
  punctuation. `--names dcm2niix` keeps dcm2niix's naming and `--filename` takes
  any template; `--dcm2niix-arg` passes anything else through, warning if it
  would undo `-l o`. The converter is the optional `fmri-qa-core[dicom]` extra,
  which carries a bundled binary; a dcm2niix on `PATH` or named with
  `--dcm2niix` works instead. New `fmriqa.convert` subpackage
  (`import_dicom`, `ImportResult`, `ImportedSeries`, `ConversionError`). See the
  README's *Importing DICOM* section.

- **The saturation check now says when it cannot answer.** An ADC rail is an
  integer artifact of the receiver, so the check requires a series that still
  carries the scanner's integers. `QAScan.from_nifti` reads the NIfTI datatype,
  records it as `QAScan.stored_integer`, and warns on a float-stored file naming
  the fix; `detect_saturation` returns `None` there, and the analysis file publishes
  the whole clipping block (`clipped_any`, `clipped_kept`, `n_clipped_kept`,
  `n_clipped_pre`) as `None` — *not determinable*, which is a third answer
  distinct from "no clipping found". Shown as `?` in the `clip`/`clipPre`
  columns, `null` in `fmri-qa --json`, and a `clip not determinable` note in the
  report. Analysis file schema version 7; an analysis file from schema ≤ 6 keeps its stored
  bool, which that build did measure. Previously a float-converted NIfTI of a
  genuinely saturated acquisition reported clean, silently. Every other metric
  is unaffected. See the user guide's *Saturation* page for the
  conversion policy this makes explicit.

- `Provenance.slice_index` / `n_slices` record which plane of the volume the
  analysis file describes, and `Measurements.phantom_contrast` the mask's
  interior-over-background ratio beside the verdict reached from it. Analysis file
  schema version 5. The report's
  acquisition line shows the slice, and its BAD PHANTOM MASK note names the
  contrast so a reader can see which test the mask failed. `fmri-qa --json`
  records carry `slice_index` and `phantom_contrast`.
- Batch failures travel with the output. The `fmri-qa --json` document lists
  `requested` inputs and an `errors` inventory (`scan`, `source`, `error`) for
  every input that failed to load, analyze, or save, beside the `scans` that
  ran; JSON schema version 5. `fmri-qa` prints a one-line tally of failures on
  stderr.
- **The whole Nyquist-ghost family from one set of masks.** `estimate_ghost`
  builds the region-matched signal/ghost masks once per in-plane axis and
  returns a `GhostResult` carrying the masks and every ratio measured on them;
  `QAMetrics.ghost` holds it, and the analysis file's ghost regions are copied from
  it rather than rebuilt. The four percentages a table shows are unchanged.
- The BIDS sidecar is optional. A NIfTI exported without one (a scanner export
  that never went through dcm2niix) now analyzes with a warning and empty
  acquisition metadata instead of being refused.
- The TR is taken from the sidecar `RepetitionTime` when it is there, and
  otherwise from the header pixdim converted by the header's declared time
  unit; a disagreement between the two warns and names both values.
- `Provenance.n_trimmed` records how many warm-up volumes the analysis dropped,
  so `outlier_worst_frame` and the curve time axis map back to acquired volume
  numbers. Analysis file schema version 4.
- `fmri-qa --json` records now carry `source`, `datetime`, `tr`, `n_frames`,
  `n_trimmed`, `outlier_worst_frame`, the combined `fwhm`, and `fwhm_unit`.
  JSON schema version 3.
- `fmri-qa` and `fmri-qa-hilo` print each warning the analysis raised on
  stderr as `<scan>: warning: <message>`, attributed to the scan that raised it,
  instead of Python's default line naming a source file inside the package.
- Both distributions ship the MIT license text, and CI asserts it is installed
  with each wheel.

- **The analysis file.** `QAAnalysis` publishes one analyzed series — its
  settings, provenance, scalar measurements, stability curves, and the four
  fBIRN summary images — fully resolved, so no consumer recomputes a metric.
  `analyze(scan)` produces one; `save_analysis`/`load_analysis` move it through
  a single versioned netCDF-4 file.
- `fmri-qa --analysis-file PATH` saves the analysis file for each analyzed scan (a file
  for one scan, a directory of `<scan>.qa.nc` for a batch).
- Structured validation for scan data, analysis parameters, and high/low pairs.
- A versioned, standards-compliant JSON output contract.
- Build-artifact smoke tests in CI.
- MIT licensing and distributable package-license metadata.
- Localization diagnostics in the analysis file. `Measurements` now carries
  `phantom_fraction` (the share of the frame the phantom mask covers) and
  `roi_inside_phantom`, so a stored analysis file says whether the segmentation and
  the summary ROI held — the difference between "the estimator declined" and
  "the analysis was measuring background". A report calls either failure out on
  the acquisition line, `fmri-qa` in a `loc` column, and `--json` in three
  fields (`phantom_fraction`, `phantom_mask_ok`, `roi_inside_phantom`) so a
  trend database can tell a measurement from a measurement of air. Analysis file
  schema version 3; JSON schema version 2.
- `python -m fmriqa_report`, matching `python -m fmriqa`.

### Fixed

- **A NIfTI whose `xyzt_units` holds a code outside the NIfTI table no longer
  fails with a bare `KeyError`.** A spatial code of 4 to 7 is refused with an
  error that names the scan, as in acr-mr-qa, because its voxel sizes cannot be
  trusted. A time code of 56 or above warns by scan name, and millimeters and
  seconds are assumed. A sidecar `RepetitionTime` still takes precedence over the
  header's. Headers with valid unit codes give the same voxel sizes, affine and
  TR as before; the unknown-spatial-unit warning now names the scan too.
- **A non-ASCII `SeriesDescription` now gives the same QA name on a native
  import as on the page.** Native import read the sidecar as text in the
  locale's encoding. On Windows (cp1252), a UTF-8 sidecar containing a byte
  cp1252 leaves undefined (Cyrillic `с`, `Á`) failed to decode, so the series
  lost its QA name while the page named it; one that did decode came back with
  a garbled `ImportedSeries.description`. One parser now decodes and parses the
  sidecar from its bytes: `fmriqa_io.convert.filing.sidecar_or_none` takes
  `bytes`, not `str`, and both callers hand it the raw file. Native import and
  the page now both accept a sidecar with a byte-order mark, or in UTF-16 or
  UTF-32, as `load_scan` always has. A sidecar in a single-byte encoding
  (latin-1, cp1252), which a Windows native import used to read, now keeps its
  dcm2niix name, as on the page. Names for UTF-8 sidecars without a byte-order
  mark are unchanged on the page and on Linux and macOS.
- **The panel now reports a callback error that follows an earlier one it had
  recovered from.** After the first internal error the panel stayed in its
  recovering state even once it was idle again, so every later error, a broken
  Open button say, set the exit code and nothing else: no status line, log
  entry or dialog. Finishing recovery now clears that state; errors raised
  while a recovery is still in progress are still swallowed.
- **`fmri-qa-run --open` and the panel now report a browser that would not
  open the results.** `open_results` discarded the opener's return value, and
  the standard library's `webbrowser.open` usually signals failure by returning
  `False` rather than raising, so a machine with no usable browser opened
  nothing and said nothing; the panel's "Could not open results" path, which
  waited for an `OSError`, never ran there. `open_results` now returns whether
  the opener succeeded, and a launcher that raises `OSError` is treated the
  same way as one that returns `False`. A run that published nothing counts
  as success because there was nothing to open. The command writes a warning
  to standard error and the panel logs the failure and, for the Open button,
  shows it on the status line. The exit status of `fmri-qa-run` is unchanged.
- **`fmri-qa-run` now refuses an empty directory argument instead of importing
  the working directory.** `fmri-qa-run "$SRC" "$OUT"` with `SRC` unset passed
  `""` as a positional, and `Path("")` is the current directory, so the run
  imported whatever directory the command was started in. The desktop panel
  already refused a blank path. Both positionals now carry `arguments.nonempty`
  as their `type`, so an empty value for either is rejected at parse time with a
  usage error and exit status 2, before anything is imported. Invocation with
  both directories, with neither, or with a single directory behaves as before.
- **The panel's progress bar bounces during DICOM import on every run, not
  just the first.** A finished run leaves the bar's `maximum` at a handful of
  ticks, and an indeterminate `ttk.Progressbar` sweeps once per `maximum`
  steps, so a second run's bounce collapsed into a flicker between the two
  ends. The range is now reset whenever the bar goes indeterminate.
- **A saved `.qa.nc` archive no longer comes out `0600` regardless of the
  umask.** `save_analysis` reserved its temporary name with `tempfile.mkstemp`,
  so the archive kept that private mode while the NIfTI and sidecar beside it
  did not, and a colleague on a shared drive could open the scan but not its
  results. The temporary is now created with the umask-filtered default; the
  write is as atomic and as durable as before.
- Undefined circular centroids, including uniform positive frames, are now
  excluded per axis from the reference position. Near-zero temporal resultants
  also remain undefined, so cancellation roundoff cannot fabricate displacement.

- RDC panels use finite measurements for plot limits and mark unresolved points.
  Blank scans and curves containing NaN or infinity now render; all-zero curves
  retain a usable plot range.

- **Sparse phantoms retain separate background and foreground seeds.** When
  the watershed's intensity quantiles coincide, distinct minimum and maximum
  intensities seed the two classes instead. Small phantoms over zero background
  no longer flood the frame or contaminate the hi/lo core with background;
  constant images return an empty, invalid mask with the existing warning.

- **Imported companions stay with their own series when stems overlap.** NIfTIs
  keep their parsed stems; other companions use the longest matching series stem.
  File destination collisions are refused before any move, even with `--force`.
- **Imported series names stay unique even when a QA name matches a retained
  dcm2niix name.** Colliding series fall back to their original names until all
  collisions are resolved, preventing one scan from silently replacing another.
- **`fmri-qa --analysis-file ''` is now a usage error instead of a silent no-op.**
  `qa.py` only ever tested `args.analysis_file` by truthiness, so an empty string
  passed both `if` checks as false: the whole analysis ran, nothing was
  written, and the command exited 0 as if `--analysis-file` had never been given.
  `--analysis-file` now carries `arguments.nonempty` as its `type`, so an empty
  value is rejected at parse time with a usage error naming `--analysis-file`,
  before any scan is read; a run without the flag is unaffected.
- **`fmri-qa-import` no longer prints a traceback when its destination cannot
  be created.** `import_dicom` called `destination.mkdir(parents=True,
  exist_ok=True)` unguarded, so a `-o` pointing at an existing regular file
  raised a bare `FileExistsError` that `import_main` did not catch. The
  `mkdir` is now wrapped as `ConversionError("destination", ...)`, and
  `import_main` catches broadly like every other command, so the failure
  prints one `ERROR: ...` line to stderr and exits 1.
- **A BIDS sidecar whose `AcquisitionDate` is a JSON number no longer crashes
  the load.** `load.metadata` built the acquisition datetime by joining
  `AcquisitionDate` and `AcquisitionTime` with `" ".join(...)`, converting the
  time to text first but not the date — so a sidecar with `"AcquisitionDate":
  20260909` (unquoted, as some writers emit it) raised a bare
  `TypeError: sequence item 0: expected str instance, int found` instead of
  loading. The date is now converted the same way its neighbour already is;
  a sidecar value that comes through unquoted is still parsed, the same
  latitude `_optional_text` already gives a numeric serial number.
- **Importing `fmriqa_report` no longer switches the matplotlib backend to
  `Agg`.** The package called `matplotlib.use("Agg")` at import time, silently
  overriding whatever backend the importing process — a notebook's inline
  backend, say — had already chosen. Rendering never needed it: panels build
  `matplotlib.figure.Figure` objects directly and save them with `fig.savefig`,
  with no `pyplot` involved.
- **`import_dicom` now raises `InvalidChoiceError` for a `names` or `anonymize`
  value outside its permitted set.** It was the one public entry point that
  took closed-set string options with no guard of its own — a bad `names`
  reached `assert_never` and came back as a bare `AssertionError`, and a bad
  `anonymize` reached `dcm2niix._BA` and came back as a bare `KeyError`,
  either way escaping `except FmriqaError`. Both are now checked before
  anything is staged or dcm2niix is even looked up. The CLI was never
  affected — `--names`/`--anonymize` already restrict both flags with
  `choices=`.
- **`validate_analysis` now checks that a duplicated fact agrees with itself.**
  Two groups of published fields are derived copies of others — `clipped_any`/
  `clipped_kept` from the clipping counts, and the None-ness of `fwhm_pe`/
  `fwhm_ro` from `pe_axis` — and nothing compared them. A hand-edited or
  foreign document could carry `n_clipped_kept: 500` beside `clipped_kept:
  false`, and it loaded anyway: the CLI table dropped its "!" flag, and the
  report either said nothing about the clipping (if `clipped_any` was
  also left false) or printed a "pre-SS only" line for clipping that was
  really in the analyzed data. Such a document now loads only if its
  duplicated fields agree; a self-contradictory one is refused.
- **`save_analysis` now checks the one field `load_analysis` checks first.**
  It already held a written analysis file to the reader's other checks, but let any
  `schema_version` through uncaught — 99, 0, a float, a string, even `True` —
  so a bad value was written successfully, replaced whatever valid archive
  already stood at the path, and was refused only when something later tried
  to read it back. A `schema_version` that is not exactly the version this
  build writes is now refused before anything is written, the same way every
  other mismatch between the analysis file and the reader's contract already was.
- The report's metric catalog (its definitions and methods) describes the
  calculations as implemented. SFNR is the ROI average
  of voxelwise temporal-mean over detrended-SD ratios, not the ratio of the
  ROI-mean series (which is what `fluct` uses, and now says); the ghost
  denominator is the matched signal region, not the whole phantom; ACRg is
  the absolute difference; RDC is read at the full ROI.
- `save_analysis` holds an analysis file to the same contract `load_analysis`
  applies, and refuses (`InvalidAnalysisFileError`, nothing written, an existing
  archive untouched) one that would not read back. `fmri-qa` reports the
  refusal as a per-scan write error and continues the batch. The optional
  BIDS sidecar fields are now typed at the loader: a value of the wrong kind
  (an `EchoTime` written as text, a `true` flip angle) is recorded as unknown
  with a warning naming the field, instead of passing through calculation and
  saving to fail when a report opened the result.
- The phantom verdict (`phantom_mask_ok`, the table's `loc` column, the
  report's BAD PHANTOM MASK note) now applies the same test slice selection
  does: the mask must cover a plausible share of the frame *and* stand at
  least 4x above the background it was cut from. A scan holding no phantom
  segments to roughly half the frame, so the share test alone passed it, and
  a run could warn that no slice held a phantom and then save an analysis file
  recording the mask as good. `PhantomGeometry` carries the measured
  `contrast`, and the warning names which test failed.
- `fmri-qa --analysis-file` and `fmri-qa-report --html` refuse an output path that
  names one of the run's inputs — the scan, its sidecar, or an analysis file — and
  exit 1 before reading anything. Both writers move a finished file over the
  destination, so an output aliasing an input used to succeed and leave an
  archive where the NIfTI was, or a report where the archive was. Relative
  spellings, symlinks, and hard links of the same file are all caught.
- Preserve NIfTI proxy scaling for clipping detection and nulled-edge masks.
  Convert meter/micron voxel sizes to millimeters; unknown spatial units retain
  the millimeter assumption with an explicit warning.
- Validate analysis file scalar types, settings, array shapes, coordinates, masks,
  and ROI bounds on load; malformed archives raise `InvalidAnalysisFileError`.
- Preprocessed images own read-only arrays so the full input volume can be
  freed and caller mutations cannot invalidate cached summaries. Published
  analysis file arrays also own read-only copies.
- Singular, non-finite, and unconverged motion fits now warn and publish NaN
  traces and peak metrics. `MotionResult.converged` identifies usable frames;
  motion plots label unresolved frames. Existing analysis file layouts remain readable.
- Reject polynomial and spline detrending with no residual degrees of freedom.

- **A TR stored in milliseconds was read as seconds.** The loader took pixdim
  without its unit, so a header in msec gave a TR of 2000 s: no warm-up volumes
  were trimmed and the detrend order, which follows the run duration, exceeded
  the frame count, so the fit absorbed the noise and every stability metric was
  measured on a residual of nothing. The unit is converted now, the sidecar
  value is preferred, and `detrend_fn` refuses an order the frames cannot
  determine rather than returning zeros that look like a very stable scanner.
- **The LICENSE never reached a built package.** `license-files` pointed
  outside the package root, which the wheel dropped and the sdist recorded as
  a `../../` path.
- A directional FWHM the run could not name (no phase-encode axis resolved)
  was printed under `fwPE`/`fwRO` as the combined FWHM, a number that answers a
  different question. The table shows `?` and `--json` emits `null`.
- A phantom mask that is a single row or column crashed `analyze` after the
  whole analysis had run, from inside the convex-hull step; it now yields the
  empty outline the analysis file already allowed for.
- `fmri-qa-hilo` raised a bare `ZeroDivisionError` on a zero low-flip mean.
- The ROI-fit warning suggested `center='image'` even when that was the mode in
  use; it names the other mode now.
- `save_analysis` wrote the destination in place, so an interrupted write left
  a truncated analysis file in the archive. It writes a temporary file beside the
  destination and moves it into place. A malformed document that failed inside
  a schema migration escaped as a bare `KeyError` instead of
  `InvalidAnalysisFileError`.
- A vendor-nulled image edge went undetected when the NIfTI carried a nonzero
  `scl_inter`, since a stored zero reads back as the intercept.
- `snr` and `sfnr` now return NaN, rather than infinity with a NumPy warning,
  when the static-noise variance or a ROI voxel's fluctuation noise is zero.
  The core test run went from 164 runtime warnings to none.

- **Phantom segmentation on an exactly-zero background.** The intensity
  quantiles seeding the watershed used strict comparisons, so an image whose air
  is exactly 0 — a background-suppressed or mask-multiplied reconstruction —
  seeded no background at all and the whole frame was labelled phantom. Every
  mask-based metric then read background silently: the ROI-fit guard passed
  vacuously, the N/2 ghost region eroded to nothing (NaN ghost percentages), and
  SFNR divided by a noiseless floor. The seeds are now inclusive, and
  `detect_phantom` warns when a mask comes out degenerate either way.
- **`--center phantom` selecting a slice with no phantom in it.** The mode took
  the slice with the largest *segmented* area, but segmenting a slice of pure
  air still labels about half the frame — more than a real cross-section — so a
  prescription running past the end of the phantom analyzed background instead.
  A slice now counts only if what its mask selected stands clear of the
  background it was separated from; if no slice does, the middle slice is used
  and a warning says so.
- **SNR biased low on an odd number of analyzed frames.** The static-noise
  difference image sums the odd frames against the even ones; with an odd frame
  count the two subsets differ by one, so the difference carried a whole frame of
  *signal* and its spatial variation across the ROI — not noise — set the
  denominator. A phantom shaded 25% across the FOV read 25% low, and because
  parity follows `--trim-sec`, the same series scored differently for a
  one-volume change in the warm-up trim. The difference is now formed over
  balanced subsets; the signal still averages the full series.
- **A phase-encode axis reported when none was measured.** The estimate picks
  the axis whose Nyquist ghost region is brighter, but an axis the ratio could
  not be measured on scores NaN — and every comparison against NaN is False, so
  `max` returned whichever axis it looked at first. An image with no measurable
  ghost (a collapsed segmentation, a phantom spanning the FOV) therefore always
  reported "axis 0", with four ghost percentages sampled from wherever that
  pointed, and an axis measurable on only one side could be resolved to the
  other. Only measurable axes are candidates now, and when neither is,
  `estimate_pe_axis` returns `None`: the run continues with the ghost metrics
  undefined and a warning, the analysis file records no axis, and a report labels the
  direction "?" and draws no ghost regions.
- **`fmri-qa --analysis-file` silently discarding a scan.** A batch names each
  analysis file after the scan's stem, so inputs sharing a file name across
  directories (`a/scan.nii.gz`, `b/scan.nii.gz`) overwrote one another and the
  batch was quietly missing scans. Such a batch is now refused before any
  analysis runs.

### Removed

- **`RunRequest.open_report` and `FormValues.open_report`.** Both are exported
  from `fmriqa_launcher`. The field was set by `parse_form`, the command line,
  and the panel, but nothing ever read it: each front end already holds its own
  flag for opening the results, `--open` on the command line and the "open when
  done" checkbox in the panel. `--open` and the checkbox behave as before.
- **The PDF report.** `fmri-qa --pdf`, `--pdf-tier`, `--pdf-cover`, and
  `--pdf-appendix` are gone, and with them the ReportLab driver and everything
  only it used: `write_report`, `add_report_pages`, the `document` block model
  (`Block`, `Cover`, `ScanSection`, `Appendix`, `Tier`, `TIERS`, `compose`,
  `parts_for`), `metric_tiles`, `characterization_rows`, `appendix_rows`, and
  every `Theme` field that styled the page rather than the panels (page
  geometry, fonts, gray levels, `logo`, `footer`, `cover_title`,
  `pass_warn_fail`). Rendering moved to `fmri-qa-report`, which writes the
  self-contained HTML page instead, so producing a report is now two commands.
  Nothing depends on `reportlab` or `svglib` any more.
- **`QAImages.pe_axis`.** Nothing read it since `validate_qa_run` began
  returning the resolved axis; the narrowing (`load.pe_axis.in_plane`) still
  happens, once, in `validate_qa_run`.
- **`OutlierResult.mean_fraction`.** Nothing read it: the analysis file publishes
  the worst frame, `max_fraction` (as `outlier_max_pct`) and `worst_volume`,
  never the mean across frames.
- `MissingSidecarError`: a missing sidecar is a warning now, not an error.
- `ghost_top_ratio`, `acr_ghosting_ratio`, and `phase_encode_axis`; their
  measurements come from `GhostResult`, and `QAMetrics` carries that result
  instead of four loose percentages.
