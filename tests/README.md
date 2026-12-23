# Tests

```
python tests/run_all.py
```

Needs only numpy and matplotlib, the same as EchemPlotter itself. No test framework to
install, no measured data files, no display.

## How these work

Every test builds a curve from an equation whose answer is known in advance, runs the
real engine over it, and checks that the engine returns the number the curve was built
with. A curve built with a 48 mV/dec Tafel slope has to come back as 48 mV/dec; a
spectrum built from Rs = 2.9 Ω and Rct = 21.7 Ω has to be fitted back to those values.

They deliberately do not use measured files. A test against a recorded file can only tell
you that today's answer matches yesterday's, which catches a change but never tells you
whether either answer was right in the first place.

## What is covered

| file | what it checks |
|---|---|
| `test_tafel.py` | Tafel slopes recovered from curves of known slope; the cathodic branch; exchange current density; transfer coefficient; the redox wave excluded; corrupt rows and current-limited tails survived; the cases that must be refused rather than guessed |
| `test_eis.py` | Rs, Rct, Q and n recovered from spectra built from the same circuit, clean and with 2% noise |
| `test_circuits.py` | the circuit description code parser; every element against its formula; eight circuits recovered from spectra built with known parameters; the weighting schemes; fixed parameters; and a Monte Carlo check that the reported error bars equal the real scatter of the answer |
| `test_lsv.py` | potential at a chosen current, including the two-crossing case; the Fritsch–Carlson monotone cubic; what baseline correction does and what it reports |
| `test_literature.py` | sixteen Tafel slopes published in two 2025–2026 review articles, and the cardinal 120 / 40 / 30 mV/dec slopes of the Volmer, Heyrovsky and Tafel mechanisms |

## Refusals are tested too

A fair part of `test_tafel.py` checks that the engine declines to answer: no RHE
conversion, no equilibrium potential set, a cyclic voltammogram, a window above the
current the sweep reached, a window whose lower end is zero, or data in amps with a
window meant for milliamps. Returning a plausible wrong number silently is worse than
returning nothing, so those paths are held in place by tests like any other.

## Adding a test

Put it in one of the files above, or a new `test_*.py` in this folder; `run_all.py`
finds it. `_helpers.py` has `reset()`, which puts the engine's settings in a known state,
and `lsv()`, which builds a curve of known slope, overpotential and exchange current
density, optionally with a redox wave or noise on it. Call `reset()` at the start of
every test: the engine keeps its settings in module-level globals, so a test that changes
one would otherwise leak into the next.
