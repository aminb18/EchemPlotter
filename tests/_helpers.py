"""Shared pieces for the EchemPlotter test suite.

Every test builds its own curve from an equation whose answer is known in advance, runs
the real engine over it, and checks that the engine returns the number the curve was
built with.  Nothing here reads a measured file: a test that needed one could only tell
you that today's answer matches yesterday's, not that either is right.
"""
import os
import sys

os.environ.setdefault("MPLBACKEND", "Agg")      # no display on a build machine
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np                              # noqa: E402
import echem_plotter as ep                      # noqa: E402


def reset(**kw):
    """Put the engine's settings in a known state.  The engine keeps its settings in
    module-level globals, so a test that changed one would otherwise leak into the next."""
    ep.MODE = "lsv"
    ep.TO_RHE = True
    ep.TEMPERATURE_C = 25.0
    ep.NERNST_SLOPE = 0.0592
    ep.OVERPOTENTIAL_VS = 1.23
    ep.CURRENT_DENSITY = True
    ep.TAFEL_RANGE = (10, 100)
    ep.TAFEL_MIN_POINTS = 10
    ep.TAFEL_PLOT = False
    for k, v in kw.items():
        setattr(ep, k, v)


def lsv(b_mv=48.0, eta_ref=265.0, j_ref=10.0, her=False, n=2500, jmax=200.0,
        redox=0.0, noise=0.0, seed=0):
    """An LSV curve that obeys eta = eta_ref + b*log10(j/j_ref) exactly, so its Tafel
    slope, its overpotential at j_ref and its exchange current density are all known.

    redox adds a gaussian oxidation wave in front of the catalytic onset, the way a
    nickel catalyst shows one; a Tafel fit that does not exclude it returns nonsense.
    """
    j = np.logspace(-3, np.log10(jmax), n)
    eta = eta_ref + b_mv * np.log10(j / j_ref)
    E = (0.0 - eta / 1000.0) if her else (1.23 + eta / 1000.0)
    I = -j if her else j
    if redox and not her:
        I = I + redox * np.exp(-((E - (1.23 + 0.08)) / 0.022) ** 2)
    if noise:
        I = I + np.random.default_rng(seed).normal(0, noise, n)
    return {"x": E, "y": I, "name": "test"}


def true_j0(b_mv, eta_ref, j_ref=10.0):
    """The exchange current density the curve above was built with."""
    return j_ref * 10 ** (-eta_ref / b_mv)
