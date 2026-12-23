<p align="center">
  <img src="logo.png" alt="EchemPlotter" width="580">
</p>

<p align="center">
  <a href="https://github.com/aminb18/EchemPlotter/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/aminb18/EchemPlotter?color=2f4fe0&label=release"></a>
  <a href="LICENSE"><img alt="Licence" src="https://img.shields.io/github/license/aminb18/EchemPlotter?color=2f4fe0"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.8%2B-2f4fe0">
  <img alt="Tests" src="https://img.shields.io/badge/tests-80%20passing-2f4fe0">
</p>

<p align="center">
  <a href="#download">Download</a> &nbsp;&middot;&nbsp;
  <a href="#example-output">Examples</a> &nbsp;&middot;&nbsp;
  <a href="#features">Features</a> &nbsp;&middot;&nbsp;
  <a href="#installation">Installation</a> &nbsp;&middot;&nbsp;
  <a href="#usage">Usage</a> &nbsp;&middot;&nbsp;
  <a href="MANUAL.md">Manual</a>
</p>

---

![EchemPlotter](screenshots/infographic.png)

A desktop application that turns raw potentiostat files into publication-ready
electrochemistry figures and the numbers that go with them.

Measurements come off the instrument as plain text tables that still need
reference-electrode conversion, iR correction, baseline treatment and consistent
formatting before they can go into a paper. Doing that by hand for every sample in a
catalyst study is slow and easy to get subtly wrong — a different baseline choice here,
a rounding difference there. EchemPlotter puts the whole procedure in one place, so a
full set of LSV, CV and EIS measurements is processed the same way every time.

Written in Python with a tkinter interface. Reads `.dat`, `.txt`, `.csv` and `.xlsx`
files; potential, current, cycle and frequency columns are detected automatically from
the column headers.

---

## Download

A ready-to-run Windows executable is on the
[Releases page](https://github.com/aminb18/EchemPlotter/releases/latest) — no Python
installation needed. Download `Echem.Plotter.exe`, put it anywhere and double-click it.
It is unsigned, so Windows SmartScreen may warn the first time it runs.

To run from the source instead, see [Installation](#installation).

---

## Example output

Every figure below was produced by EchemPlotter from synthetic test data.

Oxygen evolution polarization curves in the usual form: potential converted to RHE,
two samples compared against a RuO₂ benchmark and the bare substrate, with a dashed
guide line at the 10 mA cm⁻² at which the overpotential is quoted. EchemPlotter reports
264 mV for Sample A, 299 mV for RuO₂, 309 mV for Sample B and 424 mV for the bare
substrate:

![LSV example](screenshots/lsv_example.png)

Nyquist plot with the fitted equivalent-circuit response drawn through the measured points.
The fit returns Rs = 2.9 Ω and Rct = 21.7 Ω for Sample A, and Rs = 3.1 Ω and Rct = 77.7 Ω
for Sample B, in both cases to about 1% residual error:

![EIS example](screenshots/eis_example.png)

The same four curves as a Tafel plot. The Tafel slope is the overpotential needed to
change the current by one order of magnitude, so a smaller slope means the catalyst keeps
working efficiently as the current is pushed up. Each curve here was fitted over the same
10 to 100 mA cm⁻² window — fitting different samples over different windows is the
commonest way to get a meaningless comparison — and EchemPlotter returns 48.9, 62.9, 70.5
and 113.5 mV dec⁻¹ against the 48, 62, 70 and 112 the test data was built with. The figure
is drawn to the convention used in the literature, with each slope written along its own
line:

![Tafel example](screenshots/tafel_example.png)

The application itself. Files are sorted into LSV, CV and EIS automatically; each row can
be renamed, retyped, trimmed or faded by double-clicking it, and the results appear in the
log at the bottom as the figures are written:

![Application window](screenshots/app_window.png)

---

## Features

### Linear sweep voltammetry

- Conversion to the reversible hydrogen electrode from Ag/AgCl (saturated, 3 M, 1 M),
  SCE, Hg/HgO or Hg/Hg₂SO₄, using either the 0.0592 V/pH slope or the exact
  temperature-dependent Nernst slope
- iR compensation from a given series resistance and compensation percentage
- Current density from the electrode area
- Several measurements overlaid on one figure
- Potential at any chosen current, interpolated between data points, reported together
  with the nearest measured point and its line number in the original file
- Overpotential against the OER (1.23 V) or HER (0 V) equilibrium potential
- Tafel slope fitted over a chosen window of current, reported with its R², the number of
  points used, the window actually covered, the exchange current density and the apparent
  transfer coefficient, and drawn as a publication-style Tafel plot of its own. The fit is
  restricted to the final rising branch of the curve, so a redox wave sitting in front of
  the catalytic onset cannot corrupt it, and an R² below 0.99 is called out in the log as
  a warning that the chosen window is not linear

### Cyclic voltammetry

- The last complete cycle, a chosen cycle number, or all cycles
- Cycles found from a cycle column when the file has one, otherwise from the turning
  points of the potential

### Baseline correction

- **Minimal** — a bisection search for the smallest fraction of the baseline that still
  brings the redox peak below a chosen current, so no more is subtracted than necessary
- **Anchor points** — a full monotone cubic (Fritsch–Carlson) baseline through
  automatically placed anchors below the catalytic rise
- **Constant or linear** over a given potential window
- **HER alignment** — the lowest-scan-rate curve is taken as the reference and the other
  curves are shifted onto it in the flat region before the HER onset

Range trimming is applied after the baseline, so cutting a curve never changes its shape.

### Electrochemical impedance spectroscopy

- Nyquist plots in publication format: Z′ against −Z″, one marker style per sample,
  equal scaling on both axes so semicircles stay round, inductive points optionally hidden
- Equivalent-circuit fitting by complex non-linear least squares, real and imaginary
  parts together, Levenberg–Marquardt, implemented directly on NumPy with no SciPy
  dependency
- **Any circuit**, written as a Boukamp circuit description code: `R(RQ)` for a single
  depressed semicircle, `R(Q[RW])` for a Randles circuit with diffusion, `R(RQ)(RQ)`
  for two time constants, `LR(RQ)` to absorb the cable inductance. Resistors,
  capacitors, inductors, constant phase elements, semi-infinite, finite-length and
  finite-space Warburg elements and a Gerischer element
- Every parameter reported with a standard error from the covariance matrix, plus
  chi-squared and the weighted sum of squares. The error bars were checked by Monte
  Carlo: fitting one spectrum 150 times with fresh noise, the spread of the answers
  matched the reported errors to within a few percent
- The five weighting schemes used in the field — unit, data- and calc-modulus, data-
  and calc-proportional
- Parameters can be held fixed, and a parameter whose error exceeds 30% is flagged,
  which is the usual sign of a circuit with more elements than the spectrum supports
- Outlier points removed by clicking them in the plot window, with undo and restore-all;
  the fit updates immediately
- Fit parameters, their errors and the fitted curve written to a `_EIS_fit.txt` report

### Output

- Figures laid out to match a fixed Origin geometry, so every figure in a paper agrees
- Dashed reference lines at chosen current densities, for the 10 mA cm⁻² convention
- Per-curve transparency, and a legend that can be dragged into place and whose position
  is then reused for later plots
- Processed data written back in the same layout as the original file, so it can be
  re-plotted anywhere
- Settings remembered between sessions

---

## Tests

```
python tests/run_all.py
```

Eighty tests, needing only numpy and matplotlib. Each one builds a curve from an
equation whose answer is known in advance and checks that the engine returns it: a curve
built with a 48 mV dec⁻¹ Tafel slope has to come back as 48, and a spectrum built from
Rs = 2.9 Ω and Rct = 21.7 Ω has to be fitted back to those values. Sixteen of them use
Tafel slopes published in two recent review articles. See [tests/README.md](tests/README.md).

---

## Installation

Requires Python 3.8 or later with tkinter.

```
pip install -r requirements.txt
```

Then either run `python echem_app.py`, or double-click **Echem Plotter.bat** on Windows.

To build a standalone Windows executable, run **Build EXE.bat**; it installs PyInstaller
if needed and writes `dist/Echem Plotter.exe`. **Create Shortcut.bat** puts shortcuts on
the Desktop and in the Start menu.

---

## Usage

1. **Add files...** — LSV, CV and EIS files are sorted automatically; double-click a row
   to rename its legend entry, switch its type, toggle its baseline, trim its range or
   set its transparency.
2. Set the reference electrode, electrolyte, units, iR compensation and baseline mode.
3. For a Tafel slope, put two currents in **Tafel range**, such as `10, 100`. Use the same
   window for every sample you mean to compare.
4. **Process & Plot**. Results appear in the log and one figure opens per measurement type.
5. For EIS, click any outlier to remove it and refit.
6. **Save PNG and data**.

Every setting is described in the [user manual](MANUAL.md), along with what each one does
to the numbers, the file formats the program accepts, and the equations behind the
conversions and fits.

---

## Author

**Amin Bagheri** — M.Sc. student in Physical Chemistry, University of Tehran
<mohamadaminbagheriiii@gmail.com>

---

## Citing

If this software is used in work that is published, please cite it. GitHub builds a
ready-made citation from [CITATION.cff](CITATION.cff) under "Cite this repository" in the
sidebar.

---

## Licence

GNU General Public License v3.0 or later — see [LICENSE](LICENSE).

In short: the software may be used, studied, changed and redistributed freely, but any
redistributed version — modified or not — must stay under the same licence, must keep the
original copyright notice, and must make its source code available. It cannot be taken
into a closed-source or proprietary product.

Copyright © 2026 Amin Bagheri.

<p align="center">
  <img src="logo_icon.png" alt="" width="42">
</p>
