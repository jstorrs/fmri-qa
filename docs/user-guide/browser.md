# In the browser

The [browser version of fmri-qa](https://jstorrs.github.io/fmri-qa/app/) is a
single HTML file that converts and analyzes DICOM on the user's own computer.
Nothing is uploaded, and the page makes no network request once it has loaded.
It performs the same analysis as the installed commands.

The page can be opened from the website, or the file (about 67 MB) can be saved
and opened locally. A saved copy works without a network connection, which suits
a scanner console or a hospital computer on which nothing can be installed.
Chrome and Firefox are tested. Safari is not.

## Procedure

1. **Wait for Python to start.** Startup takes about a minute, and the page
   reports each stage. DICOM can be added in the meantime.
2. **Open your scans.** Use **Open folder** or **Open files**, or drop files,
   folders or `.zip` archives onto the page. It takes DICOM files, and existing
   NIfTI images (`.nii`, `.nii.gz`) with their JSON sidecars. Open DICOM and
   NIfTI in separate sets. The series are grouped by scanner and date, with
   their TR and TE. Files that are not MR images are listed as skipped.
3. **Check the series to process** and press **Process**. Each DICOM series is
   converted with dcm2niix and analyzed. A NIfTI image is analyzed as it is.
   **Cancel** stops a conversion immediately. An analysis that is already
   running completes and keeps its report, and no further series is started.
   Pressing **Process** again skips the series that are finished. **Reprocess
   all** discards their results and starts over.
4. **Review the results.** The result appears in the row of its series, with the
   SNR and SFNR. The report can be shown on the page, and the image can be opened
   in a viewer. Under **Files and reports** each file can be downloaded: the
   NIfTI, its sidecar, the HTML report, and the numerical results as JSON
   (`<series>.qa.json`). **Zip** saves the files of that series together.
5. **Download** the checked series as one `.zip`. The original DICOM files, the
   NIfTI images, the results and the reports can each be included or left out. An
   index page lists the reports with their main measurements. Original DICOM
   files may contain patient identifiers.

The page can open that `.zip` again and shows the series with their saved results.
A series that failed shows its reason and can be processed again. A `.zip` saved by
another version of the page may be refused.

The page reports measurements and applies no pass or fail limits.

Series are named as {doc}`fmri-qa-run <run-output>` names them. Patient
identifiers are omitted from the sidecar and the dates are retained, as under
`--anonymize pii`. The analysis uses the default settings.

The JSON record is the document that {doc}`fmri-qa --json <fmri-qa>` prints for
the same scan. The browser cannot write the netCDF
{doc}`analysis file <analysis-file>` (`.qa.nc`), which requires the installed
commands.

## Large series

The page converts and analyzes one series at a time, so the size of the largest
series matters more than the size of the study. A series too large for the
browser's memory fails with "dcm2niix crashed, probably out of memory", and the
remaining series still run. If Python itself exhausts its memory, the page
reports this and must be reloaded.

In Firefox and Safari, **Download ZIP** assembles the archive in memory, and the
page asks for confirmation when the archive would exceed 2 GB. Chrome writes it
directly to disk.

## Identifying the version

The footer gives the version, the commit from which the page was built and the
date of that commit, and it links to the latest version. Comparing it with the
footer of the [published page](https://jstorrs.github.io/fmri-qa/app/) shows
whether a saved copy is out of date.

"About & licences" in the footer lists the licences of every component bundled
in the file. A copy passed to others should be left unmodified.
