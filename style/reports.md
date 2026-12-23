# Report Style

This guide covers the design of HTML reports in `acr-mr-qa` and `fmri-qa` for reading,
review and print. Both repositories hold the same guide. The base stylesheet, print
layouts and inspector review are in
[mr-qa-report-kit](https://github.com/jstorrs/mr-qa-common), so change a shared token there.

The reader is a medical physicist checking a scanner. They open the page on a screen,
print it, or pull it out of a QA record a year later. They want the result, what it was
judged against, the evidence, and where the numbers came from.

## Every element is motivated

An element earns its place by helping the reader with one of these tasks.

- stating a result,
- saying what the result was judged against,
- showing the evidence for it,
- recording where it came from,
- navigating, reviewing or printing the findings.

Ask what the reader loses if the element is removed. If the honest answer is "the page
would look plain", remove it. This applies to a border, a colour, a label, a sentence and
a badge alike.

## Report design goals

HTML is the primary QA record. A physicist should be able to explore the evidence on
screen, print a summary for a meeting and reopen the complete record years later
without the software that produced it. These goals guide development. Individual
reports may support only some of the interactions and workflows below.

### One file per report

- **Keep the record self-contained.** Open it directly from `file://` without a server,
  network requests, web fonts or companion files. Embed the evidence and any code the
  page needs. A copy taken out of its original directory must still make sense.
- **Make interaction optional.** Let readers inspect figures, navigate to exceptions
  and expand measurement details. Prefer native HTML and CSS. Inline scripts may add
  richer controls. Keep the results, evidence, finalized remarks and provenance
  readable and printable with scripts disabled, including in a sandboxed preview.
- **Keep the reading view quiet.** Avoid animation and transitions. Follow the system
  light or dark setting. Colour never carries meaning by itself.

### Collections

Keep related reports as separate HTML files in one directory. An optional `index.html`
can summarize the findings and link to each report with a relative path. Follow the
pattern of the overall ACR summary and its individual series reports. Put the summary
in the index itself so it remains readable even when a linked file is missing. Moving
the directory as a unit should preserve navigation.

### Inspector review

In a draft, let the inspector add remarks to each section and record an
overall assessment and recommendations. Keep the original measurements and automated
verdicts intact. Label the inspector's observations separately.

**Finalize report** saves a new HTML file with the remarks as ordinary document text,
the inspector's name and the date of review. Remove editing controls and editing code.
Keep the controls for reading and printing. Finalization ends editing in the report
interface. It provides no proof of authenticity or protection against file changes.

### Printing and signatures

Use print CSS to offer two views of the same record on A4 and Letter portrait.

- **Summary** identifies the scan, gives the key results, flags exceptions and includes
  the inspector's assessment, recommendations and any remarks that qualify the findings.
- **Full report** adds all measurements, figures, section remarks, methods and
  provenance. Include evidence even when the reader has collapsed it on screen.

Hide controls in print. Check that both views work in greyscale without background
fills. Ordinary browser printing should produce a useful report with scripts disabled.

Use PDF for signatures. For a single signed record of a scanner evaluation, print the
ACR phantom, coil and field homogeneity reports to PDF, assemble the selected pages
and sign the combined PDF. The signature covers that PDF. The individual HTML files
remain available for interactive review.

## Copy

Write to the physicist, about the scan.

- **Use the reader's words, not the code's.** A parameter name is not a label.

  | Instead of | Write |
  |---|---|
  | Resolved detrend order | Detrend order |
  | Loaded analysis file schema | Analysis file version |
  | as the DICOM sidecar describes it | as recorded in the DICOM headers |

- **Keep the software out of the body.** Package names, file formats, schema versions and
  build details belong in the provenance section, stated once. They are there because a
  QA record must be traceable, not because the page should describe itself.
- **An instruction must work wherever the page was made.** The report is produced by the
  command line and by the browser page. Do not cite a command-line flag in the report;
  say what is missing and what follows from it.
- **Say a thing once.** A caveat such as "no acceptance thresholds are applied" or "a
  verdict is advice, not an accreditation decision" appears once, beside the thing it
  qualifies.
- **A section introduction must add something the heading does not.** "Source and
  provenance" followed by "Where this report came from and which software produced it"
  is the heading twice. Delete the sentence.
- **Headings are plain nouns in sentence case.** "Results", "Acquisition and analysis
  settings". No taglines, no numbering, no promotional verbs.
- **Missing values are explicit.** Use `—` where a number would be and "Unknown" where a
  recorded field is absent. When a test could not be measured, say so and give the reason.
- **Every number has its unit**, uses tabular numerals, and shows no more digits than the
  measurement supports or the criterion is stated to.

## Status

- **A verdict is data.** Each judged measurement shows a glyph, a word and a colour:
  `✓ Pass`, `! Marginal`, `✗ Fail`. These three glyphs are the page's only icons. No
  emoji anywhere.
- **Other pills are for exceptions**: something missing, failed, or different from what
  the reader would assume. Do not badge the normal case. When there are no warnings, the
  page says so in a plain sentence or says nothing. It does not show a "None recorded"
  pill.
- **A note that appears on every report is a sentence, not a pill.**
- **Status colours mean status.** Green, amber and red are reserved for verdicts and
  warnings, and keep the same meaning inside figures. They are never decoration.
- **A report without thresholds gives no automated verdict.** Use neutral colours for
  descriptive measurements.

## Typography

- **One sans-serif family, from the system**: `system-ui, -apple-system, "Segoe UI",
  sans-serif`. Do not name a font the page does not ship. A named font that happens to be
  installed makes the same report look different on two machines.
- **Monospace is for literal text** the reader may type or compare character by
  character: file paths, series identifiers, metric keys. It is not a way to make a label
  look technical.
- **No eyebrows.** Do not put a small, uppercase, letter-spaced label above a heading.
  The product name and the kind of report go in the title or the line under it, in the
  body font.
- **Labels are sentence case, in the body font, in a muted ink, at a smaller size.** Do
  not use `text-transform: uppercase`. It destroys meaningful case (`ghostT`, `tcOut`).
- **Five sizes.**

  | Size | Use |
  |---|---|
  | 26px | Page title, headline values |
  | 15px | Section headings |
  | 14px | Body |
  | 12.5px | Tables, captions, secondary text |
  | 11.5px | Fine print. Nothing smaller. |

## Colour

Colours are CSS custom properties on `:root`. Dark values replace them under
`prefers-color-scheme: dark`, and print forces the light set.

| Token | Light | Dark | Use |
|---|---|---|---|
| `--plane` | `#f2f4f5` | `#0c0e0f` | Page background |
| `--surface` | `#fbfcfc` | `#171a1c` | Panels |
| `--surface-2` | `#f5f7f8` | `#1e2224` | Group rows, muted fills |
| `--ink` | `#0f1417` | `#f4f6f7` | Text |
| `--ink-2` | `#4d565c` | `#b3bcc1` | Secondary text |
| `--ink-3` | `#5c656b` | `#939da3` | Labels |
| `--rule` | `#e0e5e7` | `#282d30` | Hairlines |
| `--rule-2` | `#c9d1d4` | `#3a4145` | Stronger rules |
| `--accent` | `#2a78d6` | `#3987e5` | Links and focus rings only |
| `--warn` / `--warn-ink` | `#fab219` / `#8a6206` | `#fab219` / `#fab219` | Warnings, Marginal |
| `--good` / `--good-ink` | `#0ca30c` / `#006300` | `#0ca30c` / `#0ca30c` | Pass |
| `--crit` / `--crit-ink` | `#d03b3b` / `#a42727` | `#d03b3b` / `#ff7b7b` | Fail |

- **No colour literal outside the token block.** The one exception is the white plate
  behind a figure.
- **Neutrals carry the page.** The accent marks what can be clicked or has focus. It is
  not used for emphasis.
- **No gradients and no shadows.**
- **Text meets 4.5:1 contrast** against the surface it sits on, in both schemes.

## Layout

- **Answer first.** Identity, then results, then anything exceptional, then the evidence,
  then reference material:

  1. Title, scan identity
  2. Summary values
  3. Notes on anything missing or unusual
  4. Full results
  5. Figures
  6. Acquisition and analysis settings
  7. Methods
  8. Provenance

- **One level of container.** A panel is the only bordered box. Nothing bordered goes
  inside a bordered box. Separate content inside a panel with space, a hairline, or type.
- **Choose grid columns for the content**, so rows come out full. Do not lay out
  identical cards with `auto-fit` and accept whatever wraps.
- **Tables are for values compared down a column.** Numbers are right-aligned. Rows are
  separated by hairlines, with no zebra striping. A wide table scrolls inside its own
  box, never the page.
- **Corner radius is 3px.** The page is at most 1180px wide, and running text at most
  78 characters.

## Figures

- **A figure is evidence for a result.** Each has a title, alternative text, and a
  one-sentence caption that says what to look for.
- **Colours come from `Theme`**, which mirrors the page tokens. No colour literals in
  plotting code.
- **Images are greyscale**, with overlays in the theme's overlay colour.
- **Two series colours.** Beyond two, distinguish series by line style or direct labels.
- **Plain axes.** No top or right spine, no legend frame, and direct labels where they
  fit.
- **The plate behind a figure is white in both schemes.** Figures are drawn once, for a
  light background.
- **Text in a figure is legible in print** at two figures across.

## Accessibility and print

- Keep the skip link, a single `h1`, and headings that nest without gaps.
- Every interactive element has a visible focus ring and a name.
- Before merging a layout change, look at the page at phone width, in dark mode, and in
  print preview.

## Checklist

| Check | Passes when | Red flag |
|---|---|---|
| Motivation | Each element helps the reader understand or work with the results. | "It looked too plain without it." |
| Labels | Sentence case, body font. | Small uppercase letter-spaced text above a heading. |
| Monospace | Only on paths, identifiers and metric keys. | Monospace on a label or a date. |
| Status | Pills mark verdicts and exceptions. | A pill for the normal case, or on every report. |
| Leakage | Copy is about the scan. | Package names, schema terms or flags outside provenance. |
| Repetition | Each caveat appears once. | The same disclaimer in a heading note and the footer. |
| Containers | One bordered level. | A bordered figure inside a bordered panel. |
| Colour | Tokens only, and meaning survives greyscale. | A new hex value, or colour alone marking a state. |
| Fonts | System stack. | A named font the page does not ship. |
| Offline | A report opens on its own with scripts disabled. | Evidence requires the original application. |
| Collections | Relative links work after moving the directory. | A link uses an absolute file path. |
| Review | Finalized remarks remain visible without editing controls. | Remarks exist only in form fields. |
| Print | Both views work without fills. The full report includes collapsed evidence. | Screen state hides findings in print. |

## Source

Adapted from [LLM UI Smells & How to Avoid
Them](https://gist.github.com/birep/bb865b2799d3f86d55fde62d7911afbb), narrowed to a
printed QA record.
