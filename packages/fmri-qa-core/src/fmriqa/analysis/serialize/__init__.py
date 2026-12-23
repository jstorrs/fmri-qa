"""Map a `QAAnalysis` to and from the document and arrays its file holds.

This is the schema half of the analysis file: pure functions between the value
objects and a JSON document plus named arrays, with no file in sight. The file
those travel in (a netCDF-4 container) lives in
`fmriqa_io.analysis_file`, so a reader with no filesystem (the browser) can use this.

The mapping is written out section by section, not derived by reflection over the
dataclasses. The layout is a published contract pinned by
`ANALYSIS_SCHEMA_VERSION`, so adding a field should be a deliberate edit. Only the
current version is read (`validation.validate_document`).

The JSON document uses Python's `NaN` and `Infinity` tokens. A NaN measurement
means an estimator could not resolve the value, which differs from the `null`
that says the quantity does not apply, so NaN is preserved.

`ls` this package to find a concern:

* `decompose` -- analysis file -> (JSON document, named arrays)
* `compose`   -- (JSON document, named arrays) -> analysis file
"""

__all__: list[str] = []
