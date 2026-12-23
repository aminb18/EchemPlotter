# EchemPlotter — User Manual

Version 2026-12-21

This manual describes every control in the program and what it does to your data. The
[README](README.md) is the short version; this is the reference.

---

## Contents

1. [Installing and starting](#1-installing-and-starting)
2. [The main window](#2-the-main-window)
3. [The file table](#3-the-file-table)
4. [Settings: Potential (LSV)](#4-settings-potential-lsv)
5. [Settings: Current](#5-settings-current)
6. [Settings: Baseline and results (LSV)](#6-settings-baseline-and-results-lsv)
6a. [Tafel analysis](#6a-tafel-analysis)
7. [Settings: CV](#7-settings-cv)
8. [Settings: Figure](#8-settings-figure)
9. [Settings: EIS](#9-settings-eis)
10. [The plot window](#10-the-plot-window)
11. [Files the program writes](#11-files-the-program-writes)
12. [What the file must look like](#12-what-the-file-must-look-like)
13. [How the calculations work](#13-how-the-calculations-work)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. Installing and starting

### The easy way (Windows)

Download `Echem.Plotter.exe` from the [Releases page](https://github.com/aminb18/EchemPlotter/releases/latest),
put it anywhere, and double-click it. Nothing is installed and no Python is needed.

The executable is unsigned, so the first time it runs Windows SmartScreen may show a blue
warning. Click **More info**, then **Run anyway**.

### From the source

Needs Python 3.8 or later with tkinter.

```
pip install -r requirements.txt
python echem_app.py
```

On Windows you can double-click **Echem Plotter.bat** instead.

**Build EXE.bat** builds the standalone executable with PyInstaller (it installs
PyInstaller first if it is missing) and writes it to `dist\Echem Plotter.exe`.
**Create Shortcut.bat** puts shortcuts on the Desktop and in the Start menu.

### Where settings are kept

Every setting is saved when you press **Process & Plot**, and restored next time the
program opens. The file is `.echem_app.json` in your user folder
(`C:\Users\<name>\.echem_app.json` on Windows). Deleting it resets everything to the
defaults.

---

## 2. The main window

The window has four parts:

- **The buttons and the file table** across the top — the measurements you have loaded.
- **The settings panels** on the left and in the middle — everything that controls the
  calculation and the figure.
- **Process & Plot** and **Open output folder** — the two action buttons.
- **The log** at the bottom — what was read, what was done to it, and the results.

### Add files…

Opens a file picker. You can select several files at once. Accepted extensions are
`.dat`, `.txt`, `.csv`, `.xlsx` and `.xls`, and the picker also lets you choose **All
files** if your instrument writes something else that is still a plain text table.

Each file is read immediately, and the log reports what was found:

```
added mysample.dat  ->  LSV, potential column 'Potential applied (V)',
current column 'WE(1).Current (A)', 1400 points
```

Check this line. If the wrong columns were picked, the numbers that follow will be wrong.

Files are sorted into **LSV**, **CV** or **EIS** automatically:

- **EIS** if the column headers contain a real and an imaginary impedance column
  (`Re(Z)`, `Z'`, `Zre`, `real` and `Im(Z)`, `Z''`, `Zim`, `imag`), or if the first part
  of the file contains `Type: EIS`.
- **CV** if the header contains `Type: C-V`, `Type: CV` or the word `cyclic`, or if the
  potential goes up and down at least twice (two turning points).
- **LSV** otherwise.

You can override the LSV/CV decision by double-clicking the **Type** cell. EIS cannot be
switched, because it needs different columns.

### Remove selected / Clear

**Remove selected** drops the rows you have highlighted. **Clear** empties the table.
Neither touches anything on disk.

### Process & Plot

Runs everything. Files are processed in three groups — all LSV files together, all CV
files together, all EIS files together — and each group gets its own figure window.

### Open output folder

Opens the folder the figures were written to. That is the folder the **first** file in
the table came from.

---

## 3. The file table

One row per file, with six columns. **Double-click a cell** to change it.

| Column | Double-click does | Notes |
|---|---|---|
| **Legend** | Rename the curve | This is the text that appears in the figure legend. Defaults to the file name, cut to 40 characters. |
| **Type** | Switches LSV ↔ CV | Does nothing on EIS rows. |
| **Baseline** | Turns the baseline on or off for this one curve | Only active on LSV rows; shows `-` for CV and EIS. |
| **Range** | Opens the trim window | See below. |
| **Transparency** | Sets transparency for this one curve | Leave the box empty to use the global value from the Figure panel. |
| **File** | — | Full path, for checking you loaded what you meant to. |

### The Range (trim) window

Keeps only part of a curve and throws away the rest. The window tells you the full range
of that curve first, so you know what you are cutting from.

- For **LSV**, the range is in volts versus RHE — that is, **after** the reference
  conversion, not the raw measured potential.
- For **CV**, it is in volts as measured.
- For **EIS**, it is in ohms on the Z′ axis.

Leave a box empty for no limit on that side. **Keep whole curve** undoes the trim.

Points outside the range are removed from the figure, from the reported numbers and from
the exported data file.

If the range would keep fewer than five points it is ignored, and the log says
`range kept fewer than 5 points; curve not trimmed`.

**Trimming happens after the baseline is worked out**, on the whole curve. This matters:
it means cutting the end off a curve never changes the shape of the part you keep. If it
were done the other way round, the automatic baseline would see a different curve and
give a different answer.

---

## 4. Settings: Potential (LSV)

These apply to LSV files only. CV curves are plotted exactly as measured, with no
conversion.

### Reference electrode

Converts your measured potential to the reversible hydrogen electrode. The value added is
the standard potential of your reference against SHE:

| Option | Added (V) |
|---|---|
| Ag/AgCl sat KCl | 0.197 |
| Ag/AgCl 3M KCl | 0.210 |
| Ag/AgCl 1M KCl | 0.235 |
| SCE | 0.241 |
| Hg/HgO 1M | 0.098 |
| Hg/Hg₂SO₄ | 0.640 |
| RHE | 0.000 |

Choose **RHE** if your instrument already reported against RHE — then nothing is added
and only the pH term below would still apply, so set pH to 0 as well if you want the
potential untouched.

### Electrolyte

A shortcut that fills in the pH box:

| Option | pH |
|---|---|
| NaOH 1 M | 14 |
| KOH 1 M | 14 |
| NaOH 0.1 M | 13 |
| KOH 0.1 M | 13 |
| PBS | 7.4 |
| H₂SO₄ 0.5 M | 0.3 |
| custom pH | leaves the pH box alone |

### pH

Used in the Nernst term. You can type any value; picking an electrolyte above just fills
it in for you.

### Temperature (C)

Only used when the Nernst slope is set to **exact, from temperature**. Ignored otherwise.

### Potential unit in file

`V` or `mV`. If your file stores millivolts, choose `mV` and everything is divided by
1000 before anything else happens.

### Nernst slope (V/pH)

How many volts to add per unit of pH.

| Option | Value |
|---|---|
| **0.0592 (same as device/Excel)** | 0.0592 |
| 0.0591 | 0.0591 |
| 0.059 | 0.059 |
| exact, from temperature | computed as *RT*/*F* · ln 10 |

**Use 0.0592 unless you have a reason not to.** It is the rounded value that instrument
software and most spreadsheets use, so your numbers will match theirs exactly. The exact
value at 25 °C is 0.05916, which is a difference of about 0.06 mV per pH unit — at pH 14
that is under 1 mV on the final potential, but it is enough to make your overpotential
differ in the last digit from what the instrument reported.

---

## 5. Settings: Current

### Current unit in file

`A`, `mA` or `uA` — what the numbers in your file actually are.

### Current unit on plot

`A`, `mA` or `uA` — what you want on the axis. The conversion is done for you.

### Current density (divide by area)

When ticked, every current is divided by the electrode area and the axis label becomes
*Current Density (mA cm⁻²)* instead of *Current (mA)*.

### Electrode area (cm2)

The geometric area used for the division above. Ignored when **Current density** is off.

### Rs (ohm), LSV

The uncompensated series resistance, normally taken from the high-frequency intercept of
an EIS measurement on the same electrode. Leave it at 0 for no correction.

After you fit an EIS spectrum, the log prints a reminder with the fitted Rs so you can
paste it here.

### iR compensation (%)

How much of that resistance to remove. The corrected potential is

```
E_corrected = E_measured − I × Rs × (percentage / 100)
```

85 % is a common choice when the instrument already applied some positive feedback during
the measurement; use 100 % to correct fully in software. Set **Rs** to 0 if the
instrument already corrected the data, otherwise you will correct it twice.

---

## 6. Settings: Baseline and results (LSV)

### Baseline

What to do about the current that is not the reaction you care about — the capacitive
background and, on nickel-based catalysts, the Ni(II)/Ni(III) redox peak that sits just
before the oxygen evolution rise.

**none** — subtract nothing. Use this when you want the raw iR-corrected curve, which is
what most papers show.

**only as much as needed (auto)** — the program works out a full baseline, then subtracts
only the smallest fraction of it that brings the redox peak below the value in **Peak
must stay below**. If the peak is already below that value, nothing is subtracted at all.
The log reports what it did:

```
[48% of baseline subtracted, catalytic part moved down by 8.87]
```

**full anchor points (auto)** — subtracts the whole baseline, the way Origin's anchor-point
tool does. The log reports the potential window the baseline was built over:

```
[anchor baseline 1.321-1.452 V, catalytic part shifted 2.41]
```

If no catalytic rise can be found in the curve, no baseline is applied and the log says
`baseline not applied (no catalytic rise found)`. That usually means the sweep stopped
too early, or the curve is too noisy, or it has fewer than 30 points.

**Which to choose.** For a figure that goes in a paper, `none` is the honest default.
`only as much as needed` is useful when a large redox peak sits on top of the onset and
makes the curve hard to read, because it removes the least amount that solves the
problem. `full anchor points` removes the most and should be used knowingly — it changes
the apparent onset.

Whatever you choose applies to every LSV file unless you turn it off for an individual
row by double-clicking its **Baseline** cell.

### Peak must stay below

Only used by **only as much as needed**. In plot units — so if your current axis is
mA cm⁻², a value of 10 means the redox peak will be pushed below 10 mA cm⁻².

The search actually targets 95 % of this value, and runs a bisection over 40 steps to
find the smallest fraction of baseline that works.

### Report E at currents

A list, separated by commas, of the currents at which you want the potential reported —
for example `10, 50, 100`. In plot units.

The sign is handled for you: on an HER curve, where the current is negative, asking for
10 reports the potential at −10.

For each value the log prints two lines:

```
   E @ 10 mA cm-2: 1.4940 V (interpolated)   eta = 264.0 mV
        nearest measured point: E = 1.4938 V, I = 9.9712 mA cm-2  (line 847 of the file)
```

The first is interpolated between the two points either side of the crossing. The second
tells you which real measured point is closest, and the line number in the original file,
so you can check it by hand.

If the curve never reaches that current, it says `not reached`.

### Overpotential vs

What to subtract to turn a potential into an overpotential.

| Option | Subtracts |
|---|---|
| OER (1.23 V) | 1.23 V |
| HER (0 V) | 0 V |
| none | no overpotential is reported |

An HER curve is always measured against 0 V regardless of this setting, since a negative
current can only be hydrogen evolution. The overpotential is reported as an absolute
value in millivolts, and only when the potential was converted to RHE.

### HER baseline

How to treat curves with negative current.

**align higher curve onto lower curve** — the curves are shifted vertically so they lie
on top of each other in the flat region before hydrogen evolution starts. The reference
curve is the one with the lowest scan rate, read from the `Velocity:` line in the file
header; if the scan rates are missing or equal, the curve whose mean current in that
region is closest to zero is used instead. The log names the reference and says how far
each other curve moved:

```
[reference curve for HER baseline (lowest scan rate)]
[HER baseline: moved up by 0.3412 onto '1 mV/s' (matched between -0.021 and 0.134 V)]
```

This needs **at least two HER curves**. With one curve the log says so and nothing is
done.

If the curves have no overlapping flat region, nothing is done and the log says so.

**same as OER** — treat the HER curves like any other, using the Baseline setting above.

---

## 6a. Tafel analysis

The Tafel slope is the potential needed to change the current by one order of magnitude,
quoted in mV per decade. A smaller slope means the current climbs faster with
overpotential, so the catalyst stays efficient at the high current densities a real
electrolyser runs at. It is reported alongside the overpotential in essentially every
paper on water-splitting catalysts; the best oxygen-evolution catalysts in the
literature report values of roughly 30 to 60 mV dec⁻¹.

### Tafel range (current)

Two currents separated by a comma, for example `10, 100`, in plot units. The program fits

```
eta = b · log10|j| + a
```

over that window and reports `b` as the Tafel slope. Leave the box empty for no Tafel
analysis.

**Use the same window for every sample you intend to compare.** This is the whole point
of having it here rather than drawing lines by hand in a spreadsheet: the slope you get
depends strongly on where you fit, so a comparison between samples is only meaningful if
they were all fitted over the same range.

### Also draw the Tafel plot

Writes `plot_Tafel.png`, drawn to the convention used in the literature: overpotential in
volts up the side, log of the current density along the bottom, each curve shown over the
window that was fitted, and each slope written along its own line in that curve's colour.
The sample names go in a legend in the corner. The figure is ready to drop into a paper or
a thesis as it is.

Only the fitted window is drawn, which is what a published figure shows. That means the
figure cannot tell you whether the data strays from a straight line outside the window --
the R2 in the log is what tells you that, so read it.

### What the log reports

```
   Tafel slope: 48.9 mV/dec   (R2 = 1.0000, 195 points, 10.1 to 98.9 mA cm-2)
        j0 = 3.98e-05 mA cm-2 (extrapolated),  apparent alpha*z = 1.21
```

- **The slope** in mV per decade.
- **R²** of the straight-line fit, then the number of points used and the current range
  they actually span — which can be narrower than the window you asked for if the sweep
  stopped early.
- **j₀**, the exchange current density, from the intercept as 10^(−a/b).
- **apparent α·z**, the transfer coefficient times the number of electrons, from
  2.303·R·T/(F·b).

**If R² is below 0.99 the program says so explicitly.** Take that seriously: it means the
window you chose is not a straight line, and the number is not a Tafel slope. Move the
window to higher current and try again.

### Which points are used

Only the part of the curve that is still rising, and only the final rising branch of it. The program walks back from the end of a
smoothed copy of the curve, following the running minimum, and stops where the current
climbs clearly again — the far side of a redox wave. Everything before that index is
excluded.

This matters on nickel-based catalysts. The Ni(II)/Ni(III) peak sitting just before the
oxygen evolution onset folds the curve back on itself in a Tafel plot. A fit that
includes it returns a number that has nothing to do with the kinetics. On a test curve
built with a known slope of 48 mV dec⁻¹ and a redox peak in front of it, fitting between
1 and 10 mA cm⁻² without this branch detection gave 125 mV dec⁻¹; with it, the same
window gives 63, and 10–100 gives 48.9.

Some groups avoid the problem in the measurement instead, by recording the LSV as a
reverse scan from high to low potential so that the oxidation current never interferes.

The other end is cut off as well. When the instrument hits its compliance limit, or the
electrode runs into a mass-transport limit, the current stops rising while the potential
keeps climbing. Those points stack on top of each other in a Tafel plot -- one current,
many overpotentials -- and a least-squares fit that includes them comes out too steep. On
a test curve with a true slope of 48 mV dec-1 whose last 200 points were clipped flat,
including them returned 59 mV dec-1. They are left out.

### What the number does and does not tell you

A low Tafel slope is good, and comparing slopes between your own samples measured the
same way is sound.

Reading a reaction mechanism off a single slope is not. The literature is explicit that
the same rate-determining step can give different Tafel slopes depending on the state of
the surface, and that a single slope at a single pH is not enough to identify a limiting
step. Many systems also show two Tafel regions with genuinely different slopes at low and
high overpotential — values such as 40 and 120, or 90 and 180 mV dec⁻¹ on the same
catalyst — so if you quote one number, say which region it came from.

The conditions under which a Tafel slope is kinetically meaningful at all are: no
significant backward reaction, no capacitive or pseudo-capacitive contribution to the
current, no mass-transport limitation, full correction of the ohmic resistance, and that
resistance not changing during the measurement. The first three are why fitting at too
low a current gives the wrong answer, and the last two are why **Rs** and **iR
compensation (%)** must be set before the Tafel analysis means anything.

### A note on j₀

The exchange current density comes from extrapolating the fitted line back to zero
overpotential — four or more decades beyond any measured point. Small errors in the slope
become large errors in j₀. On the test curve above, a slope accurate to 2% gave a j₀ about
30% away from the true value. Treat it as an order of magnitude, not a measurement, and
do not compare j₀ between samples fitted over different windows.

---

## 7. Settings: CV

### Cycle (last / all / number)

- `last` — only the last complete cycle. This is the default and what you normally want.
- `all` — every cycle, each as its own curve in the legend.
- a number, e.g. `3` — that cycle only. If there is no such cycle, you get the last one.

Cycles are found from a cycle or scan column if the file has one and it contains more
than one value. Otherwise they are found from the shape of the potential: the program
locates the turning points (a reversal counts when the potential moves back by more than
5 % of the full range) and takes the median spacing between them as one half-cycle.

When a cycle column is used, `last` picks the last segment that is at least 85 % as long
as the longest one, so an incomplete final cycle is skipped.

CV curves are **not** converted to RHE and get no baseline.

---

## 8. Settings: Figure

### X title, LSV / X title, CV / Y title

Leave empty for automatic titles:

- LSV: *Potential Vs. RHE (V)*
- CV: whatever you typed, default *Potential Vs. Ag/AgCl (V)*
- Y: *Current (mA)* or *Current Density (mA cm⁻²)*
- EIS: *Z′ (Ω)* and *−Z″ (Ω)*, which cannot be overridden

### X min / X max / X step, Y min / Y max / Y step

Axis limits and the spacing between labelled ticks. Leave empty for automatic. Minor
ticks are always drawn at half the major spacing.

Curves are not cut by these limits — they simply run off the edge, which is what papers
do when the catalytic current climbs past the top of the axis. To actually remove points,
use the **Range** column instead.

### Line width

Thickness of the curves, in pixels at the reference figure size.

### Width px / Height px

Figure size. When **Same layout as Origin** is ticked, the height is computed for you and
the width only sets the resolution.

### Square plot

Makes the plot frame square. The height follows the width. Ignored when the Origin layout
is on.

### Same layout as Origin

Reproduces the proportions of a 899 × 684 px Origin figure exactly — frame position, tick
lengths, font sizes and label spacing all scale together. Leave this on if your other
figures were made in Origin and you want them to match.

### Transparency (%), all curves

0 is solid, 100 is invisible. Applies to every curve; set a single curve differently by
double-clicking its **Transparency** cell.

### Legend position

`top left`, `top right`, `bottom left`, `bottom right`, `top center`, `custom (dragged)`
or `hidden`.

You do not normally need to set this by hand: drag the legend with the mouse in the plot
window and press **Save**, and the position is stored and reused for later figures. The
box then shows `custom (dragged)`.

### Save processed data files

Writes the converted and corrected data back out next to each input file. See
[section 11](#11-files-the-program-writes).

### Curve colours

Assigned in order and not configurable from the window: blue, salmon, black, green,
orange, purple, teal, magenta, then repeating. EIS uses marker shapes in the order
square, circle, triangle up, triangle down, diamond, triangle left, triangle right,
pentagon.

---

## 9. Settings: EIS

### Leave out inductive points (−Z″ < 0)

Hides the points at the high-frequency end where the measured −Z″ goes negative. These
come from cable and instrument inductance, not from the electrode, and they pull the fit
badly if left in. Normally leave this on. The log reports how many were dropped.

### Fit the equivalent circuit and draw the fitted curve

Fits whatever circuit is set in the **Equivalent circuit** box by complex non-linear
least squares: the real and imaginary parts are fitted together, by Levenberg-Marquardt,
which is the method Boukamp's NLLSF introduced for immittance data and the one ZView and
the other impedance programs use.

The fit needs a **frequency column** in the file and at least **8 points**. If either is
missing, the log says `no fit (needs a frequency column and at least 8 points)` and only
the measured points are drawn.

### Equivalent circuit

The circuit is written as a Circuit Description Code, Boukamp's notation. A string is
read left to right; the ground level is a series circuit, a bracketed group one level
down is parallel, a group inside that is series again, and so on. **Either bracket
character may be typed** -- the nesting depth decides whether a group is series or
parallel, so `R(C[RW])` and `R(C(RW))` are the same circuit.

| Code | Element | Impedance | Parameters |
|---|---|---|---|
| `R` | resistor | R | R, in ohms |
| `C` | capacitor | 1/(jωC) | C, in farads |
| `L` | inductor | jωL | L, in henries |
| `Q` | constant phase element | 1/(Y₀(jω)ⁿ) | Y₀, n |
| `W` | semi-infinite Warburg | 1/(Y₀√(jω)) | Y₀ |
| `O` | finite-length Warburg | tanh(B√(jω))/(Y₀√(jω)) | Y₀, B |
| `T` | finite-space Warburg | coth(B√(jω))/(Y₀√(jω)) | Y₀, B |
| `G` | Gerischer | 1/(Y₀√(k+jω)) | Y₀, k |

Every parameter is an admittance except R in ohms and L in henries, which is Boukamp's
convention. A constant phase element reduces to the others at particular n: 0 gives a
resistance, 1 a capacitance, 0.5 a Warburg.

The two bounded Warburg elements are named inconsistently across programs, so to be
explicit: `O` is the transmissive case, the tanh form, which some software calls a short
Warburg (Ws); `T` is the reflective or blocking case, the coth form, called an open
Warburg (Wo) elsewhere. The letters here follow Boukamp.

Circuits worth knowing:

| Circuit | What it is |
|---|---|
| `R(RQ)` | one depressed semicircle. The default, and right for most catalyst films |
| `R(Q[RW])` | a Randles circuit: charge transfer with diffusion behind it |
| `R(RQ)(RQ)` | two time constants, a surface film and charge transfer |
| `R(RQ)W` | a semicircle with a diffusion tail after it |
| `LR(RQ)` | the same as the first, with the lead inductance that shows up above about 10 kHz |

Parameters are named by element and order of appearance: `R1`, `R2`, `Q1_Y0`, `Q1_n`.
Only circuits that break into nested two-terminal blocks can be written this way; a
bridge network cannot.

### Weighting

How much each point counts. The five schemes are the ones ZView offers.

| Scheme | Each residual divided by |
|---|---|
| `unit` | nothing |
| `data-modulus` | \|Z\| of the measured point |
| `calc-modulus` | \|Z\| of the calculated point (the default) |
| `data-proportional` | the measured Z′ and −Z″ separately |
| `calc-proportional` | the calculated Z′ and −Z″ separately |

Unit weighting treats every point equally, which sounds fair but lets the
large-impedance points dominate: a 1 Ω miss is nothing on a 10 kΩ point and terrible on
a 5 Ω one. Modulus weighting divides by the size of the point, so each counts in
proportion to itself, and is the right default for a spectrum that covers decades.
Proportional weighting divides the real and imaginary parts separately, which badly
over-weights the high-frequency points where −Z″ is near zero; it is there for
completeness, not for everyday use.

### What the log reports

```
   circuit R(Q[RW])   (calc-modulus weighting, 60 points, 5 free parameters)
      R1                3.00015 ohm     +/-      0.23%
      Q1_Y0          0.00200605 S*s^n   +/-      0.94%
      Q1_n             0.879083         +/-      0.23%
      R2                60.0821 ohm     +/-      0.49%
      W1             0.0853219 S*s^0.5  +/-      1.35%
      chi-squared 1.225e-04      weighted sum of squares 1.409e-02
```

- **Every parameter with its standard error**, as a percentage. The error comes from the
  curvature of the objective function at the minimum -- the covariance matrix of the
  weighted least-squares fit -- which is how ZView computes its error estimates too.
- **chi-squared**, the weighted sum of squares divided by the degrees of freedom
  (twice the number of points, less the number of free parameters). Smaller is better;
  what counts as good depends on the weighting, so only compare values from fits that
  used the same scheme.
- **weighted sum of squares**, before dividing by the degrees of freedom.

The first `R` of a top-level series is the solution resistance: that is the number to
paste into **Rs (ohm), LSV** for the iR correction.

### Reading the error bars

They are real, not decoration. They were checked by fitting the same spectrum 150 times
with fresh noise each time and comparing the spread of the answers with the error the
fit reported: the two agreed to within a few percent for every parameter.

**A parameter with an error above 30% is flagged in the log.** Almost always that means
the circuit has more elements than the spectrum can support. Fitting `R(RQ)(RQ)` to data
that is really a single semicircle gives a chi-squared barely different from the right
circuit -- but parameter errors in the thousands of percent. The error bars catch what
chi-squared alone will not.

### Choosing the circuit

Start with `R(RQ)`. Then look at two things.

If chi-squared is small and no error bar is large, stop. Adding elements to a circuit
that already fits will always lower chi-squared a little and will always make the error
bars worse; that is over-fitting, and the parameters stop meaning anything.

If the fit is poor, look at where. A straight 45° tail at low frequency is diffusion:
try `R(Q[RW])` or `R(RQ)W`. A second arc, or an arc that looks like two merged, is a
second time constant: try `R(RQ)(RQ)`. Points curling below the axis at high frequency
are the cable inductance: add a leading `L`.

Leaving out an element that is really there does not just raise chi-squared, it biases
the parameters that remain. On a test spectrum built from `R(Q[RW])` with Rct = 60 Ω,
fitting it as a plain `R(RQ)` returned **Rct = 81 Ω** -- a 35% error on the number most
papers compare between samples.

### Same scale on both axes (round semicircles)

Forces the same number of ohms per pixel on both axes, so a semicircle looks like a
semicircle. This is the convention in the literature. Turn it off only if you need to
stretch one axis to see detail.

### Z′ axis end (ohm, empty = auto)

Sets where the Z′ axis stops. Useful when one sample has a much larger arc than the
others and compresses them all.

---

## 10. The plot window

One window per measurement type. The title bar says what you can do in it.

### Dragging the legend

Click and drag the legend anywhere inside the frame, then press **Save PNG**. The
position is written into the settings and reused for every figure afterwards.

### Removing outlier points (EIS only)

Click directly on any measured point to remove it. The fit is recalculated immediately
and the new Rs and Rct appear at the bottom of the window.

- **Undo** puts back the last point you removed.
- **Restore all points** puts back everything.
- Removed points are remembered for as long as the program is open. Pressing **Process &
  Plot** again does not bring them back.
- Clicking on the legend does not remove a point.

Use this for the obvious instrument glitches — single points thrown far off the arc.
Removing points that merely sit a little off the curve is fitting the data to the model
rather than the other way round.

### Save PNG / Save PNG and data

Writes the figure at 300 dpi on a white background. On EIS it also rewrites the processed
data files and the fit report, so they match what you are looking at after removing
points.

### Open PNG

Opens the saved image in your usual image viewer.

---

## 11. Files the program writes

All of them go in the folder the **first** file in the table came from.

| File | What it is |
|---|---|
| `plot_LSV.png` | The LSV figure, 300 dpi |
| `plot_CV.png` | The CV figure |
| `plot_EIS.png` | The Nyquist figure |
| `plot_Tafel.png` | The Tafel plot, when a Tafel range is set |
| `<name>_processed.<ext>` | The converted data, one per input file |
| `<name>_EIS_fit.txt` | The fit report, one per fitted EIS file |

### The processed data file

Written only when **Save processed data files** is ticked. It is a copy of your original
file with the same header, the same column layout and the same delimiter, but with the
potential and current columns replaced by the converted values — RHE, iR-corrected,
baseline-subtracted, in whatever unit you chose. Rows you trimmed away are not written.

For EIS files the measured values are left exactly as they were and only the removed rows
are dropped, because nothing is converted.

For `.xlsx` input the output is `.xlsx`; for everything else the original extension is
kept.

This file is what you load into Origin or Excel if you want to redraw the figure
elsewhere.

### The EIS fit report

A tab-separated text file with the circuit, the fitted Rs, Rct, Q and n, the fit error,
and then the fitted curve as frequency, Z′ and −Z″ — so you can plot the fit next to your
data in any other program.

---

## 12. What the file must look like

The program is built around plain text tables, which is what every potentiostat exports.

**It needs:** a block of rows where at least two columns are numbers, and that block has
to be at least four rows deep. The header row is taken from the last row above that block
which contains something that is not a number.

**Delimiter:** tab, semicolon or comma, detected automatically. If none is found, the
columns are split on whitespace.

**Encoding:** UTF-8, or UTF-16 if the file contains null bytes. Decimal commas
(`1,234`) are read as decimal points.

**Columns are found by their names:**

| Looking for | Matches headers containing |
|---|---|
| Potential | `WE(1).Potential`, `Ewe`, or `potential`, `volt`, `E (…)` — but not ones that also say current or time |
| Current | `WE(1).Current`, or `current`, `I (…)`, `<I>`, `amp` — but not ones that also say time or density |
| Cycle | `scan`, `cycle`, `segment` — but not scan *rate* or *speed* |
| Frequency | anything containing `freq` |
| Impedance | `Re(Z)`, `Z'`, `Zre`, `real` and `Im(Z)`, `Z''`, `Zim`, `imag` |

If nothing matches, the first two non-time columns are used, which may well be wrong —
check the line the log prints when the file is added.

**Scan rate** is read from a line like `Velocity: 0.005` anywhere in the first 2000
characters. It is used only to pick the reference curve for the HER baseline.

**The sign of −Z″** is taken from the header: if the imaginary column is named with a
leading minus, the values are used as they are; otherwise they are negated.

**Curve direction.** On LSV, if the first few points carry more current than the last few,
the curve is reversed so that the catalytic end is last. This makes the search for the
crossing current work from the right end regardless of which way you swept.

---

## 13. How the calculations work

For anyone who wants to check the numbers by hand.

### Potential conversion

```
E_RHE = (E_measured × unit_factor − I × Rs × iR% / 100) + E_reference + slope × pH
```

where `slope` is 0.0592 by default, or *RT*/*F* · ln 10 with *R* = 8.314462 J mol⁻¹ K⁻¹
and *F* = 96485.33 C mol⁻¹ when the exact option is chosen.

### The automatic baseline

1. The curve is smoothed with a moving average over a window of about *n*/150 points.
2. Its slope is measured over a span of about *n*/100 points.
3. The typical slope of the last 10 % of the curve is taken as the reference for "fully
   catalytic", and a quarter of that is used as the threshold.
4. Walking back from the end, the point where the slope first drops below the threshold
   is the onset. Walking back further finds the redox wave, if there is one, and its foot.
5. Anchor points are placed along the flat region before the wave, at the foot, at the
   minima between the wave and the onset, and at the onset itself.
6. A monotone cubic (Fritsch–Carlson) curve is drawn through the anchors. That is the
   baseline.

For **only as much as needed**, a fraction α of that baseline is subtracted, and α is
found by bisection — 40 halvings — as the smallest value that brings the peak below 95 %
of your target.

### The HER alignment

The flat region of each curve is taken from 10 % of the way in up to the hydrogen onset
found by the same slope analysis. The overlap of those regions across all curves is the
matching window. Each curve is shifted by the mean difference between it and the
reference curve inside that window.

### The impedance fit

Levenberg–Marquardt least squares on the real and imaginary residuals together, weighted
by 1/|Z| so that the large low-frequency points do not dominate the small high-frequency
ones. The Jacobian is computed numerically. Up to 200 iterations, with the damping
multiplied by 4 on a failed step and divided by 3 on a successful one. The starting guess
takes Rs from the smallest Z′, Rct from the span of Z′, n = 0.85, and Q from the
frequency at the top of the arc. During fitting n is held in [0.3, 1], Rs at or above 0,
and Rct above zero.

### The Tafel fit

Ordinary least squares of eta on log10|j| over the selected window, after the final
rising branch has been isolated. The slope is the Tafel slope in mV per decade. From the
intercept, j0 = 10^(-a/b). The apparent transfer coefficient follows from
b = 2.303·R·T/(alpha·z·F), so alpha·z = 2.303·R·T/(F·b), which is 59.16/b at 25 °C with
b in mV. R² is computed against the mean of the overpotential values in the window.

### The crossing current

The curve is walked backwards from the catalytic end until a pair of neighbouring points
straddles the target current, and the potential is interpolated linearly between them.
Walking backwards means a redox peak that happens to cross the same current earlier in the
sweep is ignored. When a baseline was applied, the search additionally stops before the
redox wave.

---

## 14. Troubleshooting

**"Could not read file"** — the program found no block of numeric columns. Open the file
in a text editor and check it is a table, not a binary or a report format.

**The log names the wrong columns.** The automatic detection went by the header names. If
your instrument uses unusual names there is no way to override this from the window; the
quickest fix is to rename the columns in the file.

**The overpotential is far from what the instrument reported.** Check, in this order: the
reference electrode, the pH, the Nernst slope (0.0592 against the exact value), whether
iR correction is being applied twice, and whether a baseline is subtracting more than you
meant.

**`baseline not applied (no catalytic rise found)`** — the curve has fewer than 30 points,
or does not rise at the end, or is too noisy for the slope analysis. Either sweep further
or set Baseline to `none`.

**`HER baseline needs at least 2 curves; not applied`** — load the other scan rates, or
set HER baseline to `same as OER`.

**`no fit (needs a frequency column and at least 8 points)`** — the EIS file has no column
whose name contains `freq`, or too few points survived after the inductive points and any
trim were removed.

**The Tafel R² is below 0.99.** The window is not a straight line. Move it to higher
current. If no window is straight, the curve may have two Tafel regions, or the iR
correction may be wrong.

**`Tafel: only N points of the rising branch fall between ...`** The window lies outside
the current the sweep reached, or below the point where the catalytic branch begins. Check
the current range of the curve, and remember the window is in plot units.

**The fit error is large.** Look at the plot. Either there are outlier points to click
away, or the spectrum has a second time constant and a single R(RQ) circuit
cannot describe it.

**The figure does not match my other Origin figures.** Tick **Same layout as Origin** and
set **Width px** to 899.

**The legend is covering a curve.** Drag it and press Save; the new position is kept.

**`echem_plotter.py is an older version`** — the two Python files are from different
releases. Replace both with the files from the same release and delete any
`echem_plotter (1).py` copies.

---

## Reporting a problem

Open an issue at
[github.com/aminb18/EchemPlotter/issues](https://github.com/aminb18/EchemPlotter/issues).
Please include the line the log printed when the file was added, and the first few lines
of the file if you can share them.
