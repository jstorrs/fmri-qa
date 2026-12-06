"""Format-agnostic report figures: matplotlib panels from a `QAAnalysis`.

`images` builds the labeled phantom-image panels (signal, SFNR, noise, N/2
ghost overlay); `timeseries` builds the stability plots (Weisskoff/RDC, signal,
residual, spectrum, outliers, motion, COM, PSF). Every image, mask, outline and
trace comes ready-made from the analysis file, so a panel only chooses labels
and limits, and takes its colors from the report `Theme` it is given. Both
return matplotlib `Figure`/`Axes` objects with no output-format dependency, so
any format driver (see `formats`) can embed them.
"""
