"""The pieces the LSV results are built from: reading the potential at a chosen current,
the monotone cubic used for anchor baselines, and the baseline correction itself."""
import unittest

import numpy as np

from _helpers import ep, lsv, reset


class PotentialAtAChosenCurrent(unittest.TestCase):
    """cross_detail interpolates between the two points either side of the current, and
    also reports which measured point is nearest, so the number can be traced back."""

    def test_interpolates_on_a_straight_line(self):
        x = np.linspace(1.0, 2.0, 101)
        y = (x - 1.0) * 100.0                      # 0 to 100, exactly linear
        E, idx = ep.cross_detail(x, y, 50.0)
        self.assertAlmostEqual(E, 1.5, places=9)
        self.assertAlmostEqual(y[idx], 50.0, delta=1.0)

    def test_falls_between_the_bracketing_points(self):
        t = lsv(b_mv=48.0)
        x, y = t["x"], t["y"]
        E, idx = ep.cross_detail(x, y, 10.0)
        self.assertIsNotNone(E)
        self.assertLessEqual(abs(y[idx] - 10.0), abs(y[idx + 1] - 10.0) + abs(y[idx - 1] - 10.0))

    def test_overpotential_matches_the_curve_it_was_built_from(self):
        """A curve built with eta = 265 mV at 10 mA/cm2 must report 265 mV there."""
        t = lsv(b_mv=48.0, eta_ref=265.0, j_ref=10.0)
        E, _ = ep.cross_detail(t["x"], t["y"], 10.0)
        self.assertAlmostEqual((E - 1.23) * 1000.0, 265.0, delta=0.5)

    def test_returns_nothing_when_the_current_is_never_reached(self):
        t = lsv(b_mv=48.0, jmax=50.0)
        E, idx = ep.cross_detail(t["x"], t["y"], 500.0)
        self.assertIsNone(E)
        self.assertIsNone(idx)

    def test_takes_the_last_crossing_not_the_first(self):
        """On a curve that crosses the target twice, the catalytic crossing is the one
        that matters, and it is the later one."""
        x = np.linspace(0.0, 1.0, 201)
        y = 30.0 * np.exp(-((x - 0.2) / 0.03) ** 2) + 100.0 * np.clip(x - 0.6, 0, None) / 0.4
        E, _ = ep.cross_detail(x, y, 20.0)
        self.assertGreater(E, 0.6)


class MonotoneCubic(unittest.TestCase):
    """pchip is the Fritsch-Carlson interpolant used to draw an anchor-point baseline.
    Its whole purpose is that it cannot overshoot between anchors."""

    def test_passes_through_every_anchor(self):
        ax = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
        ay = np.array([0.0, 0.5, 2.0, 2.2, 5.0])
        got = ep.pchip(ax, ay, ax)
        np.testing.assert_allclose(got, ay, atol=1e-9)

    def test_does_not_overshoot_between_anchors(self):
        ax = np.array([0.0, 1.0, 2.0, 3.0])
        ay = np.array([0.0, 0.0, 1.0, 1.0])        # a step: a plain cubic would ring
        q = np.linspace(0.0, 3.0, 601)
        v = ep.pchip(ax, ay, q)
        self.assertGreaterEqual(float(v.min()), -1e-9)
        self.assertLessEqual(float(v.max()), 1.0 + 1e-9)

    def test_stays_monotone_for_monotone_anchors(self):
        ax = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
        ay = np.array([0.0, 0.1, 0.15, 3.0, 9.0])
        v = ep.pchip(ax, ay, np.linspace(0.0, 4.0, 801))
        self.assertGreaterEqual(float(np.min(np.diff(v))), -1e-9)

    def test_two_anchors_give_a_straight_line(self):
        ax = np.array([0.0, 2.0])
        ay = np.array([1.0, 5.0])
        v = ep.pchip(ax, ay, np.array([0.5, 1.0, 1.5]))
        np.testing.assert_allclose(v, [2.0, 3.0, 4.0], atol=1e-9)


class BaselineCorrection(unittest.TestCase):
    def test_minimal_mode_brings_the_peak_below_the_target(self):
        """'min' subtracts only as much baseline as needed to put the redox peak under
        the target current, and no more."""
        t = lsv(b_mv=48.0, redox=22.0)
        x, y = t["x"], t["y"]
        n = len(y)
        peak_before = float(np.max(y[: n // 2]))
        self.assertGreater(peak_before, 10.0, "the test curve has no peak to correct")
        out, start, note = ep.apply_baseline(x, y, "min", 10.0)
        self.assertLessEqual(float(np.max(out[: n // 2])), 10.0 + 0.5)

    def test_subtracts_no_more_than_necessary(self):
        """'Minimal' means the peak should land just under the target, not far under."""
        t = lsv(b_mv=48.0, redox=22.0)
        n = len(t["y"])
        out, _, _ = ep.apply_baseline(t["x"], t["y"], "min", 10.0)
        peak = float(np.max(out[: n // 2]))
        self.assertLessEqual(peak, 10.0 + 0.5)
        self.assertGreater(peak, 8.0, "far more baseline was subtracted than needed")

    def test_reports_how_far_the_catalytic_part_moved(self):
        """Subtracting a baseline lowers the whole curve, the catalytic end included.
        That is unavoidable, so the program has to say by how much rather than hide it."""
        t = lsv(b_mv=48.0, redox=22.0)
        before = float(t["y"][-1])
        out, _, note = ep.apply_baseline(t["x"], t["y"], "min", 10.0)
        moved = before - float(out[-1])
        self.assertGreater(moved, 0.0)
        self.assertIn("moved down by", note)
        stated = float(note.split("moved down by")[1].split()[0])
        self.assertAlmostEqual(stated, moved, delta=0.1)

    def test_no_baseline_mode_leaves_the_curve_alone(self):
        t = lsv(b_mv=48.0, redox=22.0)
        out, _, _ = ep.apply_baseline(t["x"], t["y"], None, 10.0)
        np.testing.assert_allclose(out, t["y"], atol=1e-12)


if __name__ == "__main__":
    unittest.main(verbosity=2)
