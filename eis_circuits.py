# -*- coding: utf-8 -*-
#
#  EchemPlotter - equivalent-circuit fitting for impedance spectra
#  Copyright (C) 2026  Amin Bagheri
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
"""Equivalent-circuit fitting of impedance data, by complex non-linear least squares.

The circuit is written as a Circuit Description Code, the notation Boukamp introduced
with the first general NLLSF program for immittance data and the one most impedance
software still uses.  A string is read left to right; the ground level is a series
circuit, a bracketed group one level down is parallel, a group inside that is series
again, and so on.  Either bracket character may be typed: the nesting depth decides
whether a group is series or parallel, so R(C[RW]) and R(C(RW)) are the same circuit.

    R(RQ)       the usual single depressed semicircle
    R(Q[RW])    a Randles circuit with a constant-phase element
    R(RQ)(RQ)   two time constants, a surface film and charge transfer
    LR(RQ)      the same with the lead inductance that shows up above ~10 kHz

Only circuits that break into nested two-terminal blocks can be written this way; a
bridge network cannot.

Elements, with the admittance convention Boukamp uses -- every parameter is an
admittance except R in ohms and L in henries:

    R  resistance            Z = R
    C  capacitance           Z = 1 / (jwC)
    L  inductance            Z = jwL
    Q  constant phase        Z = 1 / (Y0 (jw)^n)
    W  semi-infinite Warburg Z = 1 / (Y0 sqrt(jw))
    O  finite-length Warburg Z = tanh(B sqrt(jw)) / (Y0 sqrt(jw))
    T  finite-space Warburg  Z = coth(B sqrt(jw)) / (Y0 sqrt(jw))
    G  Gerischer             Z = 1 / (Y0 sqrt(k + jw))

A note on the two bounded Warburg elements, because the names are not used
consistently across programs.  O is the transmissive case, the tanh form, which some
software calls a short Warburg (Ws).  T is the reflective or blocking case, the coth
form, called an open Warburg (Wo) elsewhere.  The letters here follow Boukamp.
"""

import math

import numpy as np

# ---- elements -------------------------------------------------------------------
#   code: (parameter names, impedance function, whether each parameter is positive)


def _z_R(p, w):
    return np.full(w.shape, p[0], dtype=complex)


def _z_C(p, w):
    return 1.0 / (1j * w * p[0])


def _z_L(p, w):
    return 1j * w * p[0]


def _z_Q(p, w):
    return 1.0 / (p[0] * (1j * w) ** p[1])


def _z_W(p, w):
    return 1.0 / (p[0] * np.sqrt(1j * w))


def _z_O(p, w):
    s = np.sqrt(1j * w)
    return np.tanh(p[1] * s) / (p[0] * s)


def _z_T(p, w):
    s = np.sqrt(1j * w)
    return 1.0 / (np.tanh(p[1] * s) * p[0] * s)


def _z_G(p, w):
    return 1.0 / (p[0] * np.sqrt(p[1] + 1j * w))


ELEMENTS = {
    "R": (("R",), _z_R, (True,)),
    "C": (("C",), _z_C, (True,)),
    "L": (("L",), _z_L, (True,)),
    "Q": (("Y0", "n"), _z_Q, (True, False)),
    "W": (("Y0",), _z_W, (True,)),
    "O": (("Y0", "B"), _z_O, (True, True)),
    "T": (("Y0", "B"), _z_T, (True, True)),
    "G": (("Y0", "k"), _z_G, (True, True)),
}

UNITS = {"R": "ohm", "C": "F", "L": "H", "W": "S*s^0.5", "Y0": "S*s^n", "n": "", "B": "s^0.5", "k": "1/s"}

OPEN, CLOSE = "([{", ")]}"


class CircuitError(ValueError):
    """The circuit string could not be read."""


# ---- the circuit tree -----------------------------------------------------------
#   ("s", [children])  series      ("p", [children])  parallel
#   ("e", code, index)             one element


def parse_cdc(code):
    """Read a Circuit Description Code into a tree.

    Whether a bracketed group is series or parallel follows from how deep it sits,
    not from which bracket was typed, exactly as Boukamp defines it.
    """
    s = "".join(str(code).split()).upper()
    if not s:
        raise CircuitError("the circuit is empty")
    pos = [0]
    counts = {}

    def group(depth):
        kind = "s" if depth % 2 == 0 else "p"
        kids = []
        while pos[0] < len(s):
            ch = s[pos[0]]
            if ch in CLOSE:
                break
            if ch in OPEN:
                pos[0] += 1
                inner = group(depth + 1)
                if pos[0] >= len(s) or s[pos[0]] not in CLOSE:
                    raise CircuitError("a bracket was opened and never closed")
                pos[0] += 1
                kids.append(inner)
            elif ch in ELEMENTS:
                counts[ch] = counts.get(ch, 0) + 1
                kids.append(("e", ch, counts[ch]))
                pos[0] += 1
            elif ch.isdigit():
                raise CircuitError(f"element numbers are added automatically, "
                                   f"so remove the {ch!r}")
            else:
                raise CircuitError(f"{ch!r} is not an element; "
                                   f"use {', '.join(sorted(ELEMENTS))}")
        if not kids:
            raise CircuitError("a bracketed group is empty")
        return (kind, kids) if len(kids) > 1 else kids[0]

    tree = group(0)
    if pos[0] != len(s):
        raise CircuitError("there is a closing bracket with nothing opening it")
    if not labels(tree):
        raise CircuitError("the circuit has no elements")
    return tree


def labels(tree):
    """Parameter names, in the order the fit uses them: ['R1', 'Q1_Y0', 'Q1_n', ...]."""
    if tree[0] == "e":
        _, ch, k = tree
        names = ELEMENTS[ch][0]
        if len(names) == 1:
            return [f"{ch}{k}"]
        return [f"{ch}{k}_{nm}" for nm in names]
    out = []
    for kid in tree[1]:
        out += labels(kid)
    return out


def positive(tree):
    """Which parameters must stay above zero."""
    if tree[0] == "e":
        return list(ELEMENTS[tree[1]][2])
    out = []
    for kid in tree[1]:
        out += positive(kid)
    return out


def impedance(tree, p, w):
    """Impedance of the circuit at angular frequencies w for the parameter vector p."""
    p = np.asarray(p, float)
    i = [0]

    def walk(t):
        if t[0] == "e":
            _, ch, _ = t
            names, fn, _ = ELEMENTS[ch]
            q = p[i[0]:i[0] + len(names)]
            i[0] += len(names)
            return fn(q, w)
        zs = [walk(k) for k in t[1]]
        if t[0] == "s":
            return sum(zs)
        y = sum(1.0 / z for z in zs)
        return 1.0 / y

    z = walk(tree)
    if i[0] != len(p):
        raise CircuitError(f"the circuit needs {i[0]} parameters but {len(p)} were given")
    return z


def pretty(tree):
    """The circuit written back out, with the brackets Boukamp's notation uses."""
    def walk(t, depth):
        if t[0] == "e":
            return t[1]
        inner = "".join(walk(k, depth + 1) for k in t[1])
        if depth == 0:
            return inner
        return ("(" + inner + ")") if t[0] == "p" else ("[" + inner + "]")

    if tree[0] == "e":
        return tree[1]
    return "".join(walk(k, 1) for k in tree[1]) if tree[0] == "s" else walk(tree, 1)


# ---- weighting ------------------------------------------------------------------

WEIGHTS = ("unit", "data-modulus", "calc-modulus", "data-proportional", "calc-proportional")


def _sigma(kind, zd, zc):
    """The per-point scale each residual is divided by, as a (real, imag) pair.

    These follow the weighting ZView offers.  Unit weighting treats every point
    equally, which lets the large-impedance points dominate.  Modulus weighting
    divides by |Z|, so each point counts in proportion to its own size.  Proportional
    weighting divides the real and the imaginary part separately.  The data- forms use
    the measured value, the calc- forms the value the model currently predicts.
    """
    tiny = 1e-30
    if kind == "unit":
        one = np.ones_like(zd, dtype=float)
        return one, one
    z = zd if kind.startswith("data") else zc
    if kind.endswith("modulus"):
        m = np.maximum(np.abs(z), tiny)
        return m, m
    return (np.maximum(np.abs(z.real), tiny), np.maximum(np.abs(z.imag), tiny))


# ---- initial values -------------------------------------------------------------

def _apex(w, zi):
    """Angular frequency at the top of the first semicircle, counting down from the
    highest frequency.

    Not simply the largest -Z'': whenever diffusion is present the low-frequency tail
    climbs past the top of the semicircle, so the largest value sits at the end of the
    sweep and taking it would put the time constant orders of magnitude out.  The
    first local maximum coming down in frequency is the semicircle itself.
    """
    n = len(zi)
    if n < 5 or not np.any(zi > 0):
        return float(np.median(w))
    k = max(1, n // 40)
    sm = np.convolve(np.pad(zi, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1),
                     mode="valid")
    order = np.argsort(w)[::-1]                 # highest frequency first
    s, ws = sm[order], w[order]
    for i in range(1, len(s) - 1):
        if s[i] >= s[i - 1] and s[i] > s[i + 1] and s[i] > 0.05 * float(np.max(s)):
            return float(ws[i])
    return float(ws[int(np.argmax(s))])


def guess(tree, x, y, f):
    """A starting point worked out from the spectrum itself.

    Rough is fine: the point is to land in the basin the fit can walk down from.
    """
    w = 2 * np.pi * np.asarray(f, float)
    zr, zi = np.asarray(x, float), np.asarray(y, float)
    rs = max(float(np.min(zr)), 1e-6)
    span = max(float(np.max(zr)) - rs, 1e-3)
    wp = _apex(w, zi)
    lab = labels(tree)
    nR = sum(1 for s in lab if s.startswith("R"))
    seen = {"R": 0}
    out = []

    def walk(t, series_top):
        if t[0] == "e":
            ch = t[1]
            if ch == "R":
                seen["R"] += 1
                # the first R of a top-level series is the electrolyte resistance
                out.append(rs if (series_top and seen["R"] == 1 and nR > 1) else
                           span / max(nR - 1, 1))
            elif ch == "C":
                out.append(1.0 / (span * wp))
            elif ch == "L":
                out.append(1e-6)
            elif ch == "Q":
                out.extend([1.0 / (span * wp ** 0.85), 0.85])
            elif ch == "W":
                out.append(1.0 / (span * math.sqrt(wp)))
            elif ch in ("O", "T"):
                out.extend([1.0 / (span * math.sqrt(wp)), 1.0])
            elif ch == "G":
                out.extend([1.0 / (span * math.sqrt(wp)), wp])
            return
        for k in t[1]:
            walk(k, series_top and t[0] == "s")

    walk(tree, True)
    return np.array(out, float)


# ---- the fit --------------------------------------------------------------------

def fit(x, y, f, cdc="R(RQ)", weighting="calc-modulus", p0=None, fixed=None,
        max_iter=400, restarts=3):
    """Complex non-linear least squares fit of a circuit to an impedance spectrum.

    x and y are the measured Z' and -Z'' in ohms, f the frequency in Hz.  Real and
    imaginary parts are fitted together, by Levenberg-Marquardt, which is the method
    Boukamp's NLLSF and the programs that followed it use.

    Strictly positive parameters are fitted as their logarithms.  Resistances,
    admittances and time constants run over decades, and a step that would be sensible
    for one is hopeless for another; in log space they are all the same size, and a
    parameter can never cross zero into a meaningless negative value.  The errors are
    turned back into ordinary units afterwards.

    Returns a dict with the parameters ("p"), their standard errors ("sigma"),
    chi-squared, the weighted sum of squares, and the fitted curve.  Returns a string instead if the
    circuit could not be read or the spectrum is too short to fit.
    """
    try:
        tree = parse_cdc(cdc)
    except CircuitError as e:
        return f"EIS: {e}"
    if weighting not in WEIGHTS:
        return f"EIS: unknown weighting {weighting!r}; use one of {', '.join(WEIGHTS)}"

    w = 2 * np.pi * np.asarray(f, float)
    zd = np.asarray(x, float) - 1j * np.asarray(y, float)
    lab, pos = labels(tree), positive(tree)
    npar = len(lab)
    if not np.all(np.isfinite(zd)):
        return "EIS: the spectrum contains values that are not numbers"
    scale = float(np.max(np.abs(zd)))
    if not scale > 0 or float(np.ptp(np.abs(zd))) <= 1e-12 * max(scale, 1e-30):
        return "EIS: every point of this spectrum is the same, so there is nothing to fit"
    if 2 * len(zd) <= npar:
        return (f"EIS: {len(zd)} points cannot determine {npar} parameters; "
                f"the circuit needs at least {npar // 2 + 1} points")

    fixed = set(fixed or ())
    free = [i for i in range(npar) if lab[i] not in fixed and i not in fixed]
    if not free:
        return "EIS: every parameter is fixed, so there is nothing to fit"

    p_full = np.array(guess(tree, x, y, f) if p0 is None else p0, float)
    if p_full.size != npar:
        return f"EIS: the circuit needs {npar} starting values but {p_full.size} were given"

    def to_fit(p):
        v = np.empty(len(free))
        for j, i in enumerate(free):
            v[j] = math.log(max(p[i], 1e-300)) if pos[i] else p[i]
        return v

    def to_real(v):
        p = p_full.copy()
        for j, i in enumerate(free):
            p[i] = math.exp(min(max(v[j], -600.0), 600.0)) if pos[i] else v[j]
            if lab[i].endswith("_n"):
                p[i] = min(max(p[i], 0.0), 1.0)
        return p

    def residual(v):
        p = to_real(v)
        with np.errstate(all="ignore"):
            zc = impedance(tree, p, w)
        if not np.all(np.isfinite(zc)):
            return None, None
        sr, si = _sigma(weighting, zd, zc)
        d = zc - zd
        return np.concatenate([d.real / sr, d.imag / si]), zc

    best = None
    for attempt in range(max(1, restarts)):
        start = p_full.copy()
        if attempt:                       # nudge the scales and try again
            rng = np.random.default_rng(attempt)
            for i in free:
                if pos[i]:
                    start[i] *= float(10 ** rng.uniform(-1.0, 1.0))
        v = to_fit(start)
        r, _ = residual(v)
        if r is None:
            continue
        lam, ssq = 1e-3, float(r @ r)
        for _ in range(max_iter):
            J = np.empty((r.size, len(free)))
            ok = True
            for k in range(len(free)):
                step = 1e-6 * max(1.0, abs(v[k]))
                rp, _ = residual(v + np.eye(len(free))[k] * step)
                rm, _ = residual(v - np.eye(len(free))[k] * step)
                if rp is None or rm is None:
                    ok = False
                    break
                J[:, k] = (rp - rm) / (2 * step)      # central difference
            if not ok:
                break
            A, g = J.T @ J, J.T @ r
            try:
                dv = np.linalg.solve(A + lam * np.diag(np.maximum(np.diag(A), 1e-12)), -g)
            except np.linalg.LinAlgError:
                lam *= 10
                continue
            rn, _ = residual(v + dv)
            if rn is not None and float(rn @ rn) < ssq:
                v, r, ssq = v + dv, rn, float(rn @ rn)
                lam = max(lam / 3, 1e-12)
                if np.max(np.abs(dv)) < 1e-10:
                    break
            else:
                lam *= 5
                if lam > 1e12:
                    break
        if best is None or ssq < best[1]:
            best = (v.copy(), ssq, J)
    if best is None:
        return "EIS: the circuit could not be evaluated on this spectrum"

    v, ssq, J = best
    p = to_real(v)
    r, zc = residual(v)
    dof = 2 * len(zd) - len(free)

    # ZView reports chi-squared as the square of the standard deviation between the
    # measured and the calculated spectrum, and S as the weighted sum of squares.
    chi2 = ssq / dof if dof > 0 else float("nan")

    # Standard errors from the curvature of the objective function at the minimum:
    # C = chi2 * (J'J)^-1, the usual covariance of a weighted least-squares fit.  For
    # a parameter fitted as its logarithm, sigma_p = p * sigma_ln(p).
    sigma = np.full(npar, float("nan"))
    try:
        cov = chi2 * np.linalg.inv(J.T @ J)
        for j, i in enumerate(free):
            s = math.sqrt(abs(cov[j, j]))
            sigma[i] = p[i] * s if pos[i] else s
    except np.linalg.LinAlgError:
        pass
    for i in range(npar):
        if lab[i] in fixed or i in fixed:
            sigma[i] = 0.0

    fw = np.logspace(math.log10(w.max()), math.log10(w.min()), 400)
    zf = impedance(tree, p, fw)
    res_pct = 100.0 * (zc - zd) / np.maximum(np.abs(zd), 1e-30)

    return {
        "cdc": pretty(tree), "weighting": weighting,
        "labels": lab, "p": p, "sigma": sigma,
        "chi2": chi2, "ssq": ssq, "dof": dof, "n_points": len(zd), "n_free": len(free),
        "fixed": sorted(str(z) for z in fixed),
        "x": zf.real, "y": -zf.imag, "f": fw / (2 * np.pi),
        "res_re": res_pct.real, "res_im": res_pct.imag,
        "fit_x": zc.real, "fit_y": -zc.imag,
    }


def report(r, area=None):
    """The fit written out the way an impedance paper reports it."""
    if isinstance(r, str):
        return [r]
    out = [f"   circuit {r['cdc']}   ({r['weighting']} weighting, "
           f"{r['n_points']} points, {r['n_free']} free parameters)"]
    for name, val, e in zip(r["labels"], r["p"], r["sigma"]):
        unit = UNITS.get(name.split("_")[-1] if "_" in name else
                         ("R" if name[0] == "R" else name[0]), "")
        pct = (100.0 * e / abs(val)) if (val and np.isfinite(e)) else float("nan")
        ep = "        --" if not np.isfinite(pct) else f"{pct:9.2f}%"
        out.append(f"      {name:<10} {val:14.6g} {unit:<7} +/- {ep}")
    out.append(f"      chi-squared {r['chi2']:.3e}      weighted sum of squares "
               f"{r['ssq']:.3e}")
    bad = [n for n, v, e in zip(r["labels"], r["p"], r["sigma"])
           if v and np.isfinite(e) and 100.0 * e / abs(v) > 30.0]
    if bad:
        out.append(f"      NOTE: {', '.join(bad)} carries an error above 30%, which "
                   f"usually means the circuit has more elements than this spectrum "
                   f"can support")
    return out
