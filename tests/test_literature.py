"""Published values.

Tafel slopes reported in two recent review articles are used to build curves, and the
engine is asked to read the slope back.  This checks the convention rather than the
arithmetic: that the engine means the same thing by "Tafel slope" that the literature
does, in the same units and the same direction.

Sources
  J. Jayabharathi et al., "A review on recent development of robust electrocatalysts
  enable unlocking efficiency of water splitting", Int. J. Hydrogen Energy 102 (2025)
  1432-1460.  https://doi.org/10.1016/j.ijhydene.2025.01.137

  I. Levchenko et al., "Carbon-Based Nanoarchitectures of Various Dimensions for Water
  Splitting and Hydrogen Evolution: A Critical Review", ACS Catal. 2026, 16, 140-188.
  https://doi.org/10.1021/acscatal.5c07885
"""
import unittest

from _helpers import ep, lsv, reset

# catalyst, overpotential at 10 mA/cm2 (mV), Tafel slope (mV/dec), reaction
PUBLISHED = [
    ("MoP/CDs",                        70, 100.0, "her"),
    ("MoC@NC",                        160,  75.0, "her"),
    ("NiCoP on carbon nanospheres",   144,  61.0, "her"),
    ("CNT-supported Mo2C",            136,  49.9, "her"),
    ("Co6Mo6C2-Mo2C/CNF",              94,  47.0, "her"),
    ("Ru single atoms on SnO2/C",      10,  25.0, "her"),
    ("NiCo2O4 with graphene",         468,  91.0, "her"),
    ("FeNi@NG/NCM@MoS2",               79,  40.2, "her"),
    ("N-doped porous carbon",         179,  98.0, "her"),
    ("NiCo2S4/PANI",                   77,  68.5, "her"),
    ("CoFe2O4/PANI-MWCNT",            314,  30.6, "oer"),
    ("N-Co3O4@NC-2",                  266,  54.9, "oer"),
    ("Mn3O4/PANI/NF",                 262,  59.1, "oer"),
    ("Co/PANI hollow nanospheres",    291,  54.0, "oer"),
    ("NiCo2S4/PANI",                  273,  42.2, "oer"),
    ("NiO/MnO2@PANI",                 390,  42.0, "oer"),
]


class MatchesPublishedSlopes(unittest.TestCase):
    def test_every_published_slope_is_recovered(self):
        for name, eta, b, rx in PUBLISHED:
            with self.subTest(catalyst=name, reaction=rx):
                her = rx == "her"
                reset(OVERPOTENTIAL_VS=0.0 if her else 1.23)
                r = ep.tafel(lsv(b_mv=b, eta_ref=eta, her=her,
                                 redox=0.0 if her else 9.0))
                self.assertIsInstance(r, dict, f"refused {name}: {r}")
                self.assertAlmostEqual(
                    r["b"], b, delta=0.02 * b,
                    msg=f"{name}: published {b}, recovered {r['b']:.1f} mV/dec")


class MatchesTextbookMechanisms(unittest.TestCase):
    """Both reviews quote the same cardinal slopes: about 120, 40 and 30 mV/dec when the
    Volmer, Heyrovsky or Tafel step is rate determining."""

    CARDINAL = {120.0: 0.5, 40.0: 1.5, 30.0: 2.0}

    def test_transfer_coefficients(self):
        for b, az in self.CARDINAL.items():
            with self.subTest(b=b):
                reset()
                self.assertAlmostEqual(ep.tafel(lsv(b_mv=b))["alpha_z"], az, delta=0.03)


if __name__ == "__main__":
    unittest.main(verbosity=2)
