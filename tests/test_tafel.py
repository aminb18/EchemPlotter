"""Tafel slope analysis.

The slope is fitted to eta = b*log10|j| + a over a chosen window of current.  Each test
builds a curve with a slope chosen in advance and asks whether the engine finds it.
"""
import math
import unittest

import numpy as np

from _helpers import ep, lsv, reset, true_j0


class RecoversAKnownSlope(unittest.TestCase):
    def test_four_slopes(self):
        for b in (30.0, 48.0, 62.0, 70.0, 112.0, 180.0):
            with self.subTest(b=b):
                reset()
                r = ep.tafel(lsv(b_mv=b))
                self.assertIsInstance(r, dict, f"refused a valid curve: {r}")
                self.assertAlmostEqual(r["b"], b, delta=0.02 * b)
                self.assertGreater(r["r2"], 0.999)

    def test_hydrogen_evolution_negative_branch(self):
        """HER currents are negative and the equilibrium potential is 0 V, not 1.23 V."""
        reset(OVERPOTENTIAL_VS=0.0)
        r = ep.tafel(lsv(b_mv=95.0, eta_ref=180.0, her=True))
        self.assertIsInstance(r, dict)
        self.assertTrue(r["neg"], "did not recognise a cathodic curve")
        self.assertAlmostEqual(r["b"], 95.0, delta=2.0)

    def test_window_may_be_given_in_either_order_or_sign(self):
        reset()
        a = ep.tafel(lsv(b_mv=48.0))
        reset(TAFEL_RANGE=(100, 10))
        b = ep.tafel(lsv(b_mv=48.0))
        reset(TAFEL_RANGE=(-10, -100))          # natural for a cathodic sweep
        c = ep.tafel(lsv(b_mv=48.0))
        self.assertAlmostEqual(a["b"], b["b"], places=6)
        self.assertAlmostEqual(a["b"], c["b"], places=6)

    def test_window_wider_than_the_data_uses_what_there_is(self):
        reset(TAFEL_RANGE=(10, 1e6))
        r = ep.tafel(lsv(b_mv=48.0, jmax=150.0))
        self.assertIsInstance(r, dict)
        self.assertLessEqual(r["hi"], 150.0 + 1e-6)
        self.assertAlmostEqual(r["b"], 48.0, delta=1.0)


class IgnoresTheRedoxWave(unittest.TestCase):
    """A nickel catalyst shows a Ni(II)/Ni(III) wave just before the oxygen onset.  In a
    Tafel plot it folds the curve back on itself; a fit that includes it is meaningless."""

    def test_slope_is_unchanged_by_a_redox_wave(self):
        reset()
        clean = ep.tafel(lsv(b_mv=48.0, redox=0.0))
        hooked = ep.tafel(lsv(b_mv=48.0, redox=9.0))
        self.assertAlmostEqual(hooked["b"], clean["b"], delta=0.5)
        self.assertAlmostEqual(hooked["b"], 48.0, delta=1.0)

    def test_fit_starts_after_the_wave(self):
        reset()
        t = lsv(b_mv=48.0, redox=9.0)
        r = ep.tafel(t)
        first = int(np.flatnonzero(r["sel"])[0])
        peak = int(np.argmax(np.asarray(t["y"])[: len(t["y"]) // 2]))
        self.assertGreater(first, peak, "the fit reached back across the redox peak")


class SurvivesBadData(unittest.TestCase):
    def test_one_corrupt_final_point(self):
        """Instruments sometimes write a truncated last row."""
        reset()
        t = lsv(b_mv=48.0)
        t["y"] = t["y"].copy()
        t["y"][-1] = -0.2
        r = ep.tafel(t)
        self.assertIsInstance(r, dict, f"a single bad row killed the fit: {r}")
        self.assertAlmostEqual(r["b"], 48.0, delta=1.0)

    def test_three_corrupt_final_points(self):
        reset()
        t = lsv(b_mv=48.0)
        t["y"] = t["y"].copy()
        t["y"][-3:] = [-0.2, 0.05, -0.1]
        r = ep.tafel(t)
        self.assertIsInstance(r, dict)
        self.assertAlmostEqual(r["b"], 48.0, delta=1.0)

    def test_current_limited_flat_tail(self):
        """A compliance limit flattens the end of the sweep; the walk must not stop there."""
        reset()
        t = lsv(b_mv=48.0)
        t["y"] = t["y"].copy()
        t["y"][-200:] = float(t["y"][-200])
        r = ep.tafel(t)
        self.assertIsInstance(r, dict)
        self.assertAlmostEqual(r["b"], 48.0, delta=1.5)

    def test_noise_lowers_r2_but_not_the_slope(self):
        reset()
        r = ep.tafel(lsv(b_mv=48.0, noise=0.3))
        self.assertAlmostEqual(r["b"], 48.0, delta=1.0)
        self.assertGreater(r["r2"], 0.99)


class RefusesRatherThanGuessing(unittest.TestCase):
    """Returning a wrong number silently is worse than returning nothing."""

    def _refused(self, **kw):
        reset(**kw)
        r = ep.tafel(lsv(b_mv=48.0))
        self.assertIsInstance(r, str, f"should have refused, returned {r}")
        return r

    def test_no_window_set(self):
        reset(TAFEL_RANGE=None)
        self.assertIsNone(ep.tafel(lsv(b_mv=48.0)))

    def test_rhe_conversion_off(self):
        self._refused(TO_RHE=False)

    def test_no_equilibrium_potential(self):
        self._refused(OVERPOTENTIAL_VS=None)

    def test_not_an_lsv(self):
        self._refused(MODE="cv")

    def test_window_lower_end_is_zero(self):
        self.assertIn("greater than zero", self._refused(TAFEL_RANGE=(0, 100)))

    def test_window_above_the_measured_current(self):
        reset(TAFEL_RANGE=(400, 800))
        r = ep.tafel(lsv(b_mv=48.0, jmax=150.0))
        self.assertIsInstance(r, str)
        self.assertIn("points of the rising branch", r)

    def test_too_few_points(self):
        self._refused(TAFEL_MIN_POINTS=10000)

    def test_unit_mismatch_is_refused_not_fitted(self):
        """Data in A with a window meant for mA must not quietly return something."""
        reset()
        t = lsv(b_mv=48.0)
        t["y"] = t["y"] * 1e-3
        self.assertIsInstance(ep.tafel(t), str)


class DerivedQuantities(unittest.TestCase):
    def test_exchange_current_density(self):
        for b, eta in ((48.0, 265.0), (62.0, 310.0), (70.0, 300.0)):
            with self.subTest(b=b):
                reset()
                r = ep.tafel(lsv(b_mv=b, eta_ref=eta))
                self.assertAlmostEqual(r["j0"] / true_j0(b, eta), 1.0, delta=0.05)

    def test_transfer_coefficient_matches_the_textbook_mechanisms(self):
        """b = 2.303RT/(alpha*z*F).  The three cardinal slopes quoted in the reviews are
        120, 40 and 30 mV/dec for a rate-determining Volmer, Heyrovsky and Tafel step,
        which correspond to alpha*z of 0.5, 1.5 and 2."""
        for b, expect in ((120.0, 0.5), (40.0, 1.5), (30.0, 2.0)):
            with self.subTest(b=b):
                reset()
                r = ep.tafel(lsv(b_mv=b))
                self.assertAlmostEqual(r["alpha_z"], expect, delta=0.03)

    def test_temperature_changes_alpha_z_but_not_the_slope(self):
        reset()
        cold = ep.tafel(lsv(b_mv=48.0))
        reset(TEMPERATURE_C=60.0)
        hot = ep.tafel(lsv(b_mv=48.0))
        self.assertAlmostEqual(cold["b"], hot["b"], places=6)
        k = 8.314462 * 333.15 / 96485.33 * math.log(10) * 1000.0
        self.assertAlmostEqual(hot["alpha_z"], k / hot["b"], delta=0.02)

    def test_alpha_z_ignores_the_rounded_nernst_slope(self):
        """NERNST_SLOPE is the pH slope the user picked for the RHE conversion.  It is
        not 2.303RT/F and must not be used as it."""
        reset(TEMPERATURE_C=60.0, NERNST_SLOPE=0.0592)
        a = ep.tafel(lsv(b_mv=48.0))
        reset(TEMPERATURE_C=60.0, NERNST_SLOPE=None)
        b = ep.tafel(lsv(b_mv=48.0))
        self.assertAlmostEqual(a["alpha_z"], b["alpha_z"], places=6)

    def test_reported_window_is_what_was_used(self):
        reset()
        r = ep.tafel(lsv(b_mv=48.0))
        self.assertGreaterEqual(r["lo"], 10.0 - 1e-9)
        self.assertLessEqual(r["hi"], 100.0 + 1e-9)
        self.assertEqual(r["n"], int(np.count_nonzero(r["sel"])))


class LogOutput(unittest.TestCase):
    def test_warns_when_the_window_is_not_linear(self):
        reset(TAFEL_RANGE=(0.02, 0.2))        # down on the redox wave
        t = lsv(b_mv=48.0, redox=9.0)
        r = ep.tafel(t)
        if isinstance(r, dict) and r["r2"] < 0.99:
            lines = " ".join(ep.tafel_lines(t, "mA cm-2", r))
            self.assertIn("R2 below 0.99", lines)

    def test_reports_slope_and_j0(self):
        reset()
        t = lsv(b_mv=48.0)
        lines = " ".join(ep.tafel_lines(t, "mA cm-2"))
        self.assertIn("Tafel slope", lines)
        self.assertIn("j0", lines)


if __name__ == "__main__":
    unittest.main(verbosity=2)
