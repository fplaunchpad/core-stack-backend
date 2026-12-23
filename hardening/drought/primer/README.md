# Drought primer

`primer.tex` is the source of `primer.pdf`: a guide to the **local** drought pipeline
(`computing/drought/local/`), for readers with no geospatial background. It is chapter 2 of
the primer series; chapter 1 is the shared *Foundations* chapter.

## Rebuild

From this folder (needs `pdflatex` and `latexmk`; the packages are the standard TeX Live ones: TikZ,
tcolorbox, hyperref, enumitem, booktabs, makeidx):

```
latexmk -pdf primer.tex
```

`latexmk` runs LaTeX and `makeindex` as often as needed. `latexmk -c` removes the build files and keeps the PDF.
All diagrams are TikZ inside `primer.tex`; there are no separate figure files.

## Foundations

The guide points to "Foundations section 1.x". That chapter is `hardening/primer/primer.pdf`, built from
`hardening/baselines/foundations.tex`. **Both files are on the branch `hydrology-types-pbt`
(pull request #1566), not on the branch that holds this guide.**

## What the tags mean

Each claim carries a tag: `[code]` (the code or its comments say so), `[background]` (general knowledge, not from
the repository), `[inferred]`, `[unknown]`, `[QUESTION]` (for the maintainers). The last box of the chapter lists the
`[background]` claims to check against a primary source.

## Tests

The property-based tests for this pipeline are in `computing/drought/local/properties/` (see its `TESTS.README`).
