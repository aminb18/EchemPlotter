"""Equivalent-circuit fitting of impedance spectra.

Every test builds a spectrum from a circuit whose parameters were chosen in advance and
asks the fitter to find them again.  The hard part of a circuit fit is not arithmetic
but whether the answer means anything, so the error bars are checked too: a spectrum is
fitted many times with fresh noise, and the spread of the results has to match the error
the fit reported.
"""
import unittest

import numpy as np

from _helpers import ep

import eis_circuits as ec


F = np.logspace(5, -2, 60)
W = 2 * np.pi * F


def spectrum(cdc, p, noise=0.0, seed=0):
    z = ec.impedance(ec.parse_cdc(cdc), p, W)
    if noise:
        g = np.random.default_rng(seed)
        s = noise * np.abs(z)
        z = (z.real + g.normal(0, 1, len(W)) * s) + 1j * (z.imag + g.normal(0, 1, len(W)) * s)
    return z.real.copy(), (-z.imag).copy()


class WiredIntoTheProgram(unittest.TestCase):
    """The circuit engine has to be the one the application actually calls."""

    def test_the_engine_uses_this_module(self):
        self.assertIs(ep.eis_circuits, ec)

    def test_the_defaults_are_valid(self):
        self.assertIsInstance(ec.parse_cdc(ep.EIS_CIRCUIT), tuple)
        self.assertIn(ep.EIS_WEIGHTING, ec.WEIGHTS)

    def test_the_legacy_keys_still_come_back(self):
        """The figure and the older tests read Rs, Rct and n straight off the fit."""
        x, y = spectrum("R(RQ)", [3.0, 60.0, 2e-3, 0.88])
        ep.EIS_CIRCUIT = "R(RQ)"
        r = ep.eis_fit(x, y, F)
        self.assertAlmostEqual(r["Rs"], 3.0, delta=0.01)
        self.assertAlmostEqual(r["Rct"], 60.0, delta=0.1)
        self.assertAlmostEqual(r["n"], 0.88, delta=0.01)

    def test_an_unreadable_circuit_raises_for_the_app_to_catch(self):
        x, y = spectrum("R(RQ)", [3.0, 60.0, 2e-3, 0.88])
        ep.EIS_CIRCUIT = "R(RZ)"
        try:
            with self.assertRaises(ValueError):
                ep.eis_fit(x, y, F)
        finally:
            ep.EIS_CIRCUIT = "R(RQ)"


class ReadsTheCircuitCode(unittest.TestCase):
    """Brackets alternate with depth, so which bracket was typed does not matter."""

    def test_parameter_order_and_names(self):
        cases = {
            "R(RQ)": ["R1", "R2", "Q1_Y0", "Q1_n"],
            "R(Q[RW])": ["R1", "Q1_Y0", "Q1_n", "R2", "W1"],
            "R(RQ)(RQ)": ["R1", "R2", "Q1_Y0", "Q1_n", "R3", "Q2_Y0", "Q2_n"],
            "LR(RQ)": ["L1", "R1", "R2", "Q1_Y0", "Q1_n"],
            "RCL": ["R1", "C1", "L1"],
        }
        for cdc, want in cases.items():
            with self.subTest(cdc=cdc):
                self.assertEqual(ec.labels(ec.parse_cdc(cdc)), want)

    def test_either_bracket_character_gives_the_same_circuit(self):
        a = ec.impedance(ec.parse_cdc("R(Q[RW])"), [3, 2e-3, .88, 60, .085], W)
        b = ec.impedance(ec.parse_cdc("R(Q(RW))"), [3, 2e-3, .88, 60, .085], W)
        np.testing.assert_allclose(a, b)

    def test_round_trip(self):
        for cdc in ("R(RQ)", "R(Q[RW])", "R(RQ)(RQ)", "LR(RQ)", "RCL"):
            with self.subTest(cdc=cdc):
                self.assertEqual(ec.pretty(ec.parse_cdc(cdc)), cdc)

    def test_rejects_nonsense(self):
        for bad in ("", "R(", "R)", "RX", "R()", "R(RQ", "R1"):
            with self.subTest(cdc=bad):
                with self.assertRaises(ec.CircuitError):
                    ec.parse_cdc(bad)


class ElementFormulas(unittest.TestCase):
    """Each element against its definition, computed by hand."""

    def test_resistor_is_flat_and_real(self):
        z = ec.impedance(ec.parse_cdc("R"), [47.0], W)
        np.testing.assert_allclose(z, 47.0 + 0j)

    def test_capacitor(self):
        z = ec.impedance(ec.parse_cdc("C"), [1e-3], W)
        np.testing.assert_allclose(z, 1 / (1j * W * 1e-3))

    def test_inductor(self):
        z = ec.impedance(ec.parse_cdc("L"), [2e-6], W)
        np.testing.assert_allclose(z, 1j * W * 2e-6)

    def test_cpe_becomes_a_capacitor_at_n_equals_one(self):
        a = ec.impedance(ec.parse_cdc("Q"), [1e-3, 1.0], W)
        b = ec.impedance(ec.parse_cdc("C"), [1e-3], W)
        np.testing.assert_allclose(a, b, rtol=1e-12)

    def test_cpe_becomes_a_warburg_at_n_equals_half(self):
        a = ec.impedance(ec.parse_cdc("Q"), [0.05, 0.5], W)
        b = ec.impedance(ec.parse_cdc("W"), [0.05], W)
        np.testing.assert_allclose(a, b, rtol=1e-12)

    def test_warburg_is_a_45_degree_line(self):
        z = ec.impedance(ec.parse_cdc("W"), [0.05], W)
        np.testing.assert_allclose(z.real, -z.imag, rtol=1e-12)

    def test_series_adds_impedance(self):
        z = ec.impedance(ec.parse_cdc("RR"), [10.0, 15.0], W)
        np.testing.assert_allclose(z.real, 25.0)

    def test_parallel_adds_admittance(self):
        z = ec.impedance(ec.parse_cdc("(RR)"), [10.0, 15.0], W)
        np.testing.assert_allclose(z.real, 6.0)       # 1/(1/10+1/15)

    def test_semicircle_has_the_right_diameter_and_apex(self):
        """R(RC): the arc runs from Rs to Rs+Rct and peaks at w = 1/(Rct*C)."""
        rs, rct, c = 3.0, 60.0, 1e-3
        w = np.logspace(6, -3, 4000)
        z = ec.impedance(ec.parse_cdc("R(RC)"), [rs, rct, c], w)
        self.assertAlmostEqual(float(z.real.min()), rs, delta=0.05)
        self.assertAlmostEqual(float(z.real.max()), rs + rct, delta=0.05)
        self.assertAlmostEqual(float((-z.imag).max()), rct / 2, delta=0.05)
        apex = float(w[int(np.argmax(-z.imag))])
        self.assertAlmostEqual(apex, 1 / (rct * c), delta=0.01 / (rct * c))


class RecoversKnownParameters(unittest.TestCase):
    CASES = [
        ("R(RQ)", [3.0, 60.0, 2e-3, 0.88]),
        ("R(Q[RW])", [3.0, 2e-3, 0.88, 60.0, 0.085]),
        ("R(RQ)(RQ)", [3.0, 18.0, 8e-4, 0.92, 60.0, 2e-2, 0.85]),
        ("LR(RQ)", [2e-6, 3.0, 60.0, 2e-3, 0.88]),
        ("R(C[RW])", [3.0, 1.5e-3, 60.0, 0.085]),
        ("R(RO)", [3.0, 40.0, 0.05, 2.0]),
        ("R(RT)", [3.0, 40.0, 0.05, 2.0]),
        ("R(RQ)W", [3.0, 50.0, 1e-3, 0.9, 0.06]),
    ]

    def test_clean_spectra(self):
        """Compared as spectra, not parameter by parameter: a circuit with two parallel
        groups is unchanged when they swap places, so the labels may legitimately
        come back in the other order."""
        for cdc, p in self.CASES:
            with self.subTest(cdc=cdc):
                x, y = spectrum(cdc, p)
                r = ec.fit(x, y, F, cdc=cdc)
                self.assertIsInstance(r, dict, f"refused: {r}")
                zf = ec.impedance(ec.parse_cdc(cdc), r["p"], W)
                zt = x - 1j * y
                self.assertLess(float(np.max(np.abs(zf - zt) / np.abs(zt))), 1e-6)

    def test_with_one_percent_noise(self):
        for cdc, p in self.CASES[:5]:
            with self.subTest(cdc=cdc):
                x, y = spectrum(cdc, p, noise=0.01, seed=4)
                r = ec.fit(x, y, F, cdc=cdc)
                self.assertIsInstance(r, dict, f"refused: {r}")
                zf = ec.impedance(ec.parse_cdc(cdc), r["p"], W)
                self.assertLess(float(np.mean(np.abs(zf - (x - 1j * y)) / np.abs(x - 1j * y))), 0.02)


class ErrorBarsAreHonest(unittest.TestCase):
    """The reported standard error has to equal the real scatter of the answer.

    An error bar nobody has checked is decoration.  Here the same spectrum is fitted
    many times with fresh noise; the spread of the fitted values is the truth, and the
    error the fit reports should match it.
    """

    def _monte_carlo(self, cdc, p, n=150, noise=0.01):
        got, rep = [], []
        for s in range(n):
            x, y = spectrum(cdc, p, noise=noise, seed=s)
            r = ec.fit(x, y, F, cdc=cdc, restarts=1)
            if isinstance(r, dict):
                got.append(r["p"])
                rep.append(r["sigma"])
        return np.array(got), np.array(rep)

    def test_single_semicircle(self):
        cdc, p = "R(RQ)", [3.0, 60.0, 2e-3, 0.88]
        got, rep = self._monte_carlo(cdc, p)
        self.assertGreater(len(got), 140, "too many fits failed to converge")
        for i, nm in enumerate(ec.labels(ec.parse_cdc(cdc))):
            with self.subTest(parameter=nm):
                scatter = got[:, i].std(ddof=1)
                reported = float(np.nanmean(rep[:, i]))
                self.assertGreater(reported / scatter, 0.7)
                self.assertLess(reported / scatter, 1.4)

    def test_no_meaningful_bias(self):
        cdc, p = "R(RQ)", [3.0, 60.0, 2e-3, 0.88]
        got, _ = self._monte_carlo(cdc, p)
        for i, nm in enumerate(ec.labels(ec.parse_cdc(cdc))):
            with self.subTest(parameter=nm):
                self.assertLess(abs(got[:, i].mean() - p[i]) / p[i], 0.01)

    def test_randles_with_warburg(self):
        cdc, p = "R(Q[RW])", [3.0, 2e-3, 0.88, 60.0, 0.085]
        got, rep = self._monte_carlo(cdc, p, n=80)
        self.assertGreater(len(got), 70)
        for i, nm in enumerate(ec.labels(ec.parse_cdc(cdc))):
            with self.subTest(parameter=nm):
                ratio = float(np.nanmean(rep[:, i])) / got[:, i].std(ddof=1)
                self.assertGreater(ratio, 0.7)
                self.assertLess(ratio, 1.4)


class TellsYouWhenTheCircuitIsWrong(unittest.TestCase):
    def test_missing_element_shows_up_in_chi_squared(self):
        """Data with diffusion in it, fitted with and without a Warburg."""
        x, y = spectrum("R(Q[RW])", [3.0, 2e-3, 0.88, 60.0, 0.085], noise=0.01, seed=3)
        wrong = ec.fit(x, y, F, cdc="R(RQ)")
        right = ec.fit(x, y, F, cdc="R(Q[RW])")
        self.assertGreater(wrong["chi2"] / right["chi2"], 10.0)

    def test_missing_element_biases_the_charge_transfer_resistance(self):
        x, y = spectrum("R(Q[RW])", [3.0, 2e-3, 0.88, 60.0, 0.085])
        wrong = ec.fit(x, y, F, cdc="R(RQ)")
        rct = dict(zip(wrong["labels"], wrong["p"]))["R2"]
        self.assertGreater(rct, 70.0, "leaving out the Warburg should inflate Rct")

    def test_too_many_elements_blows_up_the_error_bars(self):
        """ZView's manual notes that very large error estimates usually mean the model
        has more elements than the data supports.  The same holds here."""
        x, y = spectrum("R(RQ)", [3.0, 60.0, 2e-3, 0.88], noise=0.01, seed=1)
        simple = ec.fit(x, y, F, cdc="R(RQ)")
        over = ec.fit(x, y, F, cdc="R(RQ)(RQ)")
        worst = lambda r: np.nanmax([100 * e / abs(v) if v else np.nan
                                     for v, e in zip(r["p"], r["sigma"])])
        self.assertLess(worst(simple), 10.0)
        self.assertGreater(worst(over), 100.0)
        self.assertTrue(any("more elements" in ln for ln in ec.report(over)))


class Weighting(unittest.TestCase):
    def test_every_scheme_runs_and_lands_near_the_truth(self):
        p = [3.0, 60.0, 2e-3, 0.88]
        x, y = spectrum("R(RQ)", p, noise=0.01, seed=7)
        for wt in ec.WEIGHTS:
            with self.subTest(weighting=wt):
                r = ec.fit(x, y, F, cdc="R(RQ)", weighting=wt)
                self.assertIsInstance(r, dict, f"refused: {r}")
                self.assertAlmostEqual(r["p"][1], 60.0, delta=4.0)

    def test_modulus_weighting_beats_unit_weighting_on_a_wide_spectrum(self):
        """Unit weighting lets the large-impedance points dominate, which is the
        reason modulus weighting exists."""
        p = [3.0, 60.0, 2e-3, 0.88]
        x, y = spectrum("R(RQ)", p, noise=0.01, seed=11)
        unit = ec.fit(x, y, F, cdc="R(RQ)", weighting="unit")
        modu = ec.fit(x, y, F, cdc="R(RQ)", weighting="calc-modulus")
        self.assertLess(abs(modu["p"][0] - 3.0), abs(unit["p"][0] - 3.0) + 1e-9)

    def test_unknown_weighting_is_refused(self):
        x, y = spectrum("R(RQ)", [3.0, 60.0, 2e-3, 0.88])
        self.assertIsInstance(ec.fit(x, y, F, cdc="R(RQ)", weighting="nonsense"), str)


class FixedParameters(unittest.TestCase):
    def test_a_fixed_parameter_does_not_move(self):
        x, y = spectrum("R(RQ)", [3.0, 60.0, 2e-3, 0.88], noise=0.01, seed=2)
        r = ec.fit(x, y, F, cdc="R(RQ)", p0=[3.0, 50.0, 2e-3, 0.88], fixed=("R1",))
        self.assertEqual(r["p"][0], 3.0)
        self.assertEqual(r["sigma"][0], 0.0)
        self.assertEqual(r["n_free"], 3)
        self.assertAlmostEqual(r["p"][1], 60.0, delta=1.0)

    def test_fixing_everything_is_refused(self):
        x, y = spectrum("R(RQ)", [3.0, 60.0, 2e-3, 0.88])
        r = ec.fit(x, y, F, cdc="R(RQ)", fixed=("R1", "R2", "Q1_Y0", "Q1_n"))
        self.assertIsInstance(r, str)


class RefusesRatherThanGuessing(unittest.TestCase):
    def test_unreadable_circuit(self):
        x, y = spectrum("R(RQ)", [3.0, 60.0, 2e-3, 0.88])
        self.assertIsInstance(ec.fit(x, y, F, cdc="R(RZ)"), str)

    def test_too_few_points_for_the_circuit(self):
        x, y = spectrum("R(RQ)(RQ)", [3.0, 18.0, 8e-4, .92, 60.0, 2e-2, .85])
        r = ec.fit(x[:3], y[:3], F[:3], cdc="R(RQ)(RQ)")
        self.assertIsInstance(r, str)
        self.assertIn("cannot determine", r)

    def test_wrong_number_of_starting_values(self):
        x, y = spectrum("R(RQ)", [3.0, 60.0, 2e-3, 0.88])
        self.assertIsInstance(ec.fit(x, y, F, cdc="R(RQ)", p0=[1.0, 2.0]), str)


class ReportsWhatAPaperNeeds(unittest.TestCase):
    def test_report_lists_every_parameter_with_its_error(self):
        x, y = spectrum("R(Q[RW])", [3.0, 2e-3, 0.88, 60.0, 0.085], noise=0.01, seed=5)
        lines = ec.report(ec.fit(x, y, F, cdc="R(Q[RW])"))
        text = "\n".join(lines)
        for nm in ("R1", "Q1_Y0", "Q1_n", "R2", "W1"):
            self.assertIn(nm, text)
        self.assertIn("chi-squared", text)
        self.assertIn("weighted sum of squares", text)

    def test_degrees_of_freedom_are_counted_properly(self):
        x, y = spectrum("R(RQ)", [3.0, 60.0, 2e-3, 0.88])
        r = ec.fit(x, y, F, cdc="R(RQ)")
        self.assertEqual(r["dof"], 2 * len(F) - 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
