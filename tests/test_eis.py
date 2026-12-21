"""Impedance fitting.

The engine fits Rs + (Rct in parallel with a constant-phase element) by Levenberg-
Marquardt, written directly on numpy.  Each test builds a spectrum from that same
circuit with values chosen in advance and asks the fitter to find them again.
"""
import unittest

import numpy as np

from _helpers import ep


def spectrum(rs, rct, q, n, f_hi=1e5, f_lo=0.1, points=60, noise=0.0, seed=0):
    f = np.logspace(np.log10(f_hi), np.log10(f_lo), points)
    z = ep._zmodel([rs, rct, np.log10(q), n], 2 * np.pi * f)
    x, y = z.real.copy(), (-z.imag).copy()
    if noise:
        g = np.random.default_rng(seed)
        scale = noise * np.abs(z)
        x += g.normal(0, 1, points) * scale
        y += g.normal(0, 1, points) * scale
    return x, y, f


class RecoversAKnownCircuit(unittest.TestCase):
    CASES = [
        (2.9, 21.7, 3.0e-3, 0.88),
        (3.1, 77.7, 1.2e-3, 0.92),
        (0.8, 150.0, 5.0e-4, 0.80),
        (10.0, 5.0, 8.0e-3, 0.95),
    ]

    def test_clean_spectra(self):
        for rs, rct, q, n in self.CASES:
            with self.subTest(Rs=rs, Rct=rct):
                r = ep.eis_fit(*spectrum(rs, rct, q, n))
                self.assertAlmostEqual(r["Rs"], rs, delta=max(0.02 * rs, 0.02))
                self.assertAlmostEqual(r["Rct"], rct, delta=0.02 * rct)
                self.assertAlmostEqual(r["n"], n, delta=0.02)
                self.assertLess(r["err"], 1.0)

    def test_with_two_percent_noise(self):
        for rs, rct, q, n in self.CASES[:2]:
            with self.subTest(Rs=rs, Rct=rct):
                r = ep.eis_fit(*spectrum(rs, rct, q, n, noise=0.02))
                self.assertAlmostEqual(r["Rs"], rs, delta=max(0.15 * rs, 0.3))
                self.assertAlmostEqual(r["Rct"], rct, delta=0.10 * rct)

    def test_ideal_capacitor_is_a_special_case(self):
        """n = 1 makes the constant-phase element an ordinary capacitor and the Nyquist
        plot a true semicircle."""
        r = ep.eis_fit(*spectrum(5.0, 50.0, 2.0e-3, 1.0))
        self.assertAlmostEqual(r["n"], 1.0, delta=0.02)
        self.assertAlmostEqual(r["Rct"], 50.0, delta=1.0)

    def test_fitted_curve_is_returned_for_drawing(self):
        r = ep.eis_fit(*spectrum(2.9, 21.7, 3.0e-3, 0.88))
        self.assertEqual(len(r["x"]), len(r["y"]))
        self.assertEqual(len(r["x"]), len(r["f"]))
        self.assertGreater(len(r["x"]), 100)
        self.assertAlmostEqual(float(np.min(r["x"])), 2.9, delta=0.5)

    def test_semicircle_width_is_rct(self):
        """The real-axis width of the arc is Rct, and its left foot is Rs."""
        rs, rct = 4.0, 60.0
        x, y, f = spectrum(rs, rct, 1e-3, 0.9, f_hi=1e6, f_lo=1e-3, points=120)
        self.assertAlmostEqual(float(np.min(x)), rs, delta=0.5)
        self.assertAlmostEqual(float(np.max(x)) - float(np.min(x)), rct, delta=2.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
