# Building the FYP report

The report is assembled from this folder into the department's own Word
template, so the headings, numbering, cover and signature pages are the
template's and only the content is ours. Nothing here is hand-edited in Word:
every change is a change to a Python file, and the `.docx` and `.pdf` in the
folder above are build outputs.

## Rebuild

From this folder, with the backend virtual environment active (it has
`playwright` and `matplotlib`):

```powershell
python figs.py           # UML diagrams          -> fig/*.svg
python figs_extra.py     # the diagrams added in revision 2.0 -> fig/*.svg
python render.py         # every fig/*.svg       -> fig/*.png at 2x
python charts.py         # the measured charts   -> fig/f4*.png
python build.py          # the document          -> out/SIMBA_FYP_Report_raw.docx
.\finish.ps1             # Word updates the TOC and fields, exports the PDF
```

`finish.ps1` drives Word through COM: it opens the raw file hidden, updates
the table of contents and every field twice, saves `SIMBA_FYP_Report.docx`,
exports `SIMBA_FYP_Report.pdf`, prints the page count, and stops only the Word
process it started.

## What is where

| File | What it holds |
|---|---|
| `build.py` | Splices our content into the template's own XML elements and zips the result |
| `engine.py` | The document primitives: headings, paragraphs, tables, figures, captions, numbering |
| `c_front.py` | Abstract, keywords, acknowledgement, division of work, revision history |
| `c_ch1.py` … `c_ch5.py` | One file per chapter; `c_ch5.py` also holds the references, glossary and appendices |
| `diag.py` | The SVG drawing primitives (UML shapes, actors, lifelines, crow's feet) |
| `figs.py` | The original eleven diagrams |
| `figs_extra.py` | Revision 2.0: context and level-1 data flow, packages, communication, two sequences, view layering |
| `charts.py` | The measured charts in Chapter 4, from the numbers in `EVALUATION.md` |
| `render.py` | Renders every SVG to PNG at 2x with Playwright's Chromium |
| `tpl/` | The department's template, unzipped. **Do not edit**: `build.py` asserts it still has 292 body elements |
| `fig/` | Every figure, as `.svg` (ours) and `.png` (rendered), plus the screen captures |

## The screens

`fig/shot_*.png` are captures of the real overlay, taken with
`tools/screenshots.py` from the repository root and copied in. They are not
mock-ups. To retake them:

```powershell
backend\venv\Scripts\python.exe -m tools.screenshots after
```

then copy from `.scratch/screenshots/after/light/`:

| Capture | Figure |
|---|---|
| `23-welcome-setup.png` | `shot_welcome.png` |
| `02-home-with-history.png` | `shot_home.png` |
| `24-plan-read-back.png` | `shot_readback.png` |
| `04-working.png` | `shot_working.png` |
| `25-which-one.png` | `shot_choose.png` |
| `26-final-screen.png` | `shot_final.png` |
| `07-step-level-3.png` | `shot_folded.png` |
| `27-help-me-card.png` | `shot_helpme.png` |
| `12-done-with-answer.png` | `shot_answer.png` |

## Rules this report follows

- Every number in it comes from `EVALUATION.md`, every defect from `BUGS.md`,
  and every decision from `DECISIONS.md`. If a number here and a number there
  disagree, the repository is right and the report is stale.
- A result from a single run says so. A pass rate is only written where the
  runs behind it were counted.
- Nothing is claimed that was not measured. What was not run is specified in
  Chapter 4 as a planned test case rather than left out.
