# EchemPlotter - processing and plotting of potentiostat data
# Copyright (C) 2026 Amin Bagheri <mohamadaminbagheriiii@gmail.com>
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by the
# Free Software Foundation, either version 3 of the License, or (at your
# option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License along
# with this program. If not, see <https://www.gnu.org/licenses/>.

"""
echem_plotter.py  —  LSV / CV processing and Origin-style plots from potentiostat files

Python version of the "LSV & CV plotter" tool:
  * reads .dat / .txt / .csv / .xlsx files exported by the potentiostat
  * LSV: converts potential to RHE, iR correction, current density, optional baseline,
         overlays several files, finds the potential at a given current (e.g. 10 mA)
  * CV:  plots only the last complete cycle (or one chosen cycle / all cycles), no RHE conversion
  * draws an Origin-style figure (black frame, bold Arial, in/out ticks) and saves PNG
  * writes the processed data back in the same layout as the original file

Usage:
  1) Edit the SETTINGS block below (files, legend names, reference electrode, ...)
  2) Run:   python echem_plotter.py
Requirements:  pip install numpy matplotlib openpyxl
"""

import math

VERSION = "2026-12-23"               # must match echem_app.py
import os
import re

import numpy as np

import eis_circuits
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator, FuncFormatter

# =====================================================================================
# SETTINGS
# =====================================================================================
MODE = "lsv"                      # "lsv", "cv" or "eis"

# One entry per file: (path, legend name).  Several LSV files are drawn on one plot.
FILES = [
    ("sample_LSV_OER_SR_0.005.dat", "5 mV/s"),
    ("sample_LSV_OER_SR_0.001.dat", "1 mV/s"),
]

# Columns: None = detect automatically, or give the column number (0 = first column)
COL_POTENTIAL = None
COL_CURRENT = None
COL_CYCLE = None                  # CV only; None = detect cycles from the potential

# ---- Potential (LSV only; CV is plotted as measured) ----
TO_RHE = True
REFERENCE = "Ag/AgCl sat KCl"     # key of REFERENCES below, or a number in V vs SHE
PH = 14.0                         # 1 M NaOH or 1 M KOH -> 14
TEMPERATURE_C = 25.0
NERNST_SLOPE = 0.0592             # V per pH; 0.0592 matches the device/Excel. None = exact value from TEMPERATURE_C
POTENTIAL_UNIT_IN_FILE = "V"      # "V" or "mV"

REFERENCES = {
    "Ag/AgCl sat KCl": 0.197,
    "Ag/AgCl 3M KCl": 0.210,
    "Ag/AgCl 1M KCl": 0.235,
    "SCE": 0.241,
    "Hg/HgO 1M": 0.098,
    "Hg/Hg2SO4": 0.640,
    "RHE": 0.0,
}

# ---- Current ----
CURRENT_UNIT_IN_FILE = "A"        # "A", "mA" or "uA"
CURRENT_UNIT_ON_PLOT = "mA"       # "A", "mA" or "uA"
CURRENT_DENSITY = False           # True -> divide by AREA_CM2
AREA_CM2 = 1.0

# ---- iR compensation (LSV only) ----
RS_OHM = 0.0
IR_PERCENT = 85.0

# ---- Baseline (LSV only) ----
# None       : no baseline
# "min"      : subtract only as much baseline as needed so the redox peak stays below BASELINE_TARGET
# "anchor"   : full automatic anchor-point baseline (like Origin's Anchor Points)
# ("const", E1, E2)  : subtract mean current between E1 and E2 (V, after RHE conversion)
# ("linear", E1, E2) : subtract a straight line fitted between E1 and E2
BASELINE = "min"
BASELINE_FILES = None             # None = all files, or a list of legend names, e.g. ["5 mV/s"]
BASELINE_TARGET = 10.0            # in plot units; sign is handled automatically for HER
# HER curves (negative current): "align" = shift every curve onto the reference curve in the flat region
# before the HER onset. Reference = lowest scan rate (from "Velocity:" in the file header), otherwise the
# curve with the smallest current there. The higher scan rate curve moves up onto it. "same" = treat like OER
HER_BASELINE = "align"

# ---- Remove part of a curve ----
# Keep only the potential range you want, per legend name, in plot units (V vs RHE for LSV, as measured for CV).
# None = no limit on that side. Example: drop the end of an HER curve below -0.45 V:
#   TRIM = {"5 mV/s": (-0.45, None)}
TRIM = {}

# ---- Tafel analysis (LSV only) ----
# Fits the Tafel equation  eta = b*log10|j| + a  over a window of current, in plot units.
# b is the Tafel slope in mV per decade; the exchange current density follows from the
# intercept as j0 = 10^(-a/b), and the apparent alpha*z from 2.303*R*T/(F*b).
# The fit is restricted to the final rising branch of the curve, so a redox wave before
# the catalytic rise cannot enter it.  None = no Tafel analysis.
TAFEL_RANGE = None                # e.g. (10, 100) in plot units
TAFEL_MIN_POINTS = 10             # refuse to fit fewer points than this
TAFEL_PLOT = True                 # also write plot_Tafel.png when a range is set

# ---- Potential at given current (LSV only) ----
REPORT_CURRENTS = [10, 50, 100]   # plot units; negative automatically for HER curves
OVERPOTENTIAL_VS = 1.23           # 1.23 for OER, 0 for HER, None to skip

# ---- CV cycle ----
CV_CYCLE = "last"                 # "last", "all", or a cycle number (1, 2, ...)

# ---- Figure (Origin style) ----
X_TITLE = None                    # None = automatic, e.g. "Potential Vs. Ag/AgCl (V)"
Y_TITLE = None
X_RANGE = (None, None)            # (min, max); None = automatic
Y_RANGE = (None, None)
X_TICK_STEP = None                # e.g. 0.2; None = automatic
Y_TICK_STEP = None
LINE_WIDTH_PX = 4.0
FIG_WIDTH_PX = 960
FIG_HEIGHT_PX = 730               # ignored when SQUARE_PLOT is True
SQUARE_PLOT = False               # square plot frame (height follows the width)
ORIGIN_LAYOUT = True              # exact proportions of the Origin figure (899 x 684 px, frame 604 x 495);
                                  # FIG_WIDTH_PX then only sets the resolution
# ---- Transparency and legend ----
TRANSPARENCY = 0                  # % for all curves (0 = solid, 100 = invisible); per file: TRANSPARENCY_FILES
TRANSPARENCY_FILES = {}           # e.g. {"1 mV/s": 40}
# Legend position: "top left", "top right", "bottom left", "bottom right", "top center", "hidden",
# or (x, y) = upper-left corner of the legend as a fraction of the plot frame (0..1), e.g. (0.55, 0.40)
LEGEND_POS = "top left"
COLORS = ["#3333ff", "#f26d6d", "#000000", "#16a34a", "#ff8c00", "#8b2be2", "#00a3b5", "#c71585"]

# ---- Reference lines (LSV and CV) ----
# Horizontal dashed guide lines at the given currents, in plot units, e.g. [10] for the
# 10 mA cm-2 at which the OER overpotential is normally quoted. The sign follows the
# curves, so HER data gets the line at -10. Lines outside the y range are not drawn.
REFERENCE_LINES = []

# ---- EIS (Nyquist plot, as in papers: Z' vs -Z'', markers, fitted equivalent-circuit curve) ----
EIS_HIDE_INDUCTIVE = True         # leave out points with -Z'' < 0 (inductive high-frequency end)
EIS_FIT = True                    # fit an equivalent circuit and draw the fitted curve through the points
EIS_CIRCUIT = "R(RQ)"             # circuit description code; see eis_circuits.py for the notation
EIS_WEIGHTING = "calc-modulus"    # unit, data-modulus, calc-modulus, data-proportional, calc-proportional
EIS_FIXED = ()                    # parameter names to hold at their starting value, e.g. ("R1",)
EIS_START = None                  # starting values, or None to work them out from the spectrum
EIS_EQUAL_AXES = True             # same ohms per pixel on both axes, so a semicircle looks round
EIS_XMAX = None                   # Z' axis end (ohm); None = automatic
EIS_MARKERS = ["s", "o", "^", "v", "D", "<", ">", "p"]
EIS_MARKER_PX = 9

OUTPUT_PNG = "plot.png"           # saved at 3x size (~300 dpi)
EXPORT_PROCESSED = True           # writes <name>_processed.<ext> next to each input file
SHOW_PLOT = True
# =====================================================================================


# ------------------------------------------------------------------ reading files
NUM_RE = re.compile(r"^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$")


def to_num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    s = str(v).strip().replace("−", "-")
    if re.match(r"^[-+]?\d+,\d+([eE][-+]?\d+)?$", s):
        s = s.replace(",", ".")
    if not NUM_RE.match(s):
        return None
    return float(s)


def detect_delim(lines):
    sample = "\n".join(lines[min(len(lines) - 1, 40):min(len(lines), 80)])
    for d in ("\t", ";", ","):
        if d in sample:
            return d
    return None


def text_to_rows(text):
    lines = text.split("\n")
    lines = [l[:-1] if l.endswith("\r") else l for l in lines]
    d = detect_delim(lines)
    aoa = []
    for l in lines:
        l2 = l.strip()
        if not l2:
            aoa.append([])
        else:
            aoa.append([c.strip() for c in l2.split(d)] if d else l2.split())
    return aoa


def parse_table(aoa):
    def cnt(row):
        return sum(1 for v in (row or []) if to_num(v) is not None)

    start = -1
    for r in range(len(aoa)):
        if cnt(aoa[r]) >= 2 and all(cnt(aoa[r + k]) >= 2 for k in range(1, 4) if r + k < len(aoa)):
            start = r
            break
    if start < 0:
        raise ValueError("no numeric columns found")
    ncol = max(len(aoa[r] or []) for r in range(start, min(len(aoa), start + 60)))
    hr = None
    for r in range(start - 1, max(-1, start - 4), -1):
        row = aoa[r] or []
        if any(v not in (None, "") and to_num(v) is None for v in row):
            hr = row
            break
    headers = []
    for c in range(ncol):
        h = hr[c] if hr and c < len(hr) and hr[c] not in (None, "") else f"column {c + 1}"
        headers.append(str(h).strip())
    rows, line_of = [], []
    for r in range(start, len(aoa)):
        row = aoa[r] or []
        if cnt(row) < 2:
            continue
        rows.append([to_num(row[c]) if c < len(row) else None for c in range(ncol)])
        line_of.append(r)
    return headers, rows, line_of


def guess_cols(headers):
    L = [h.lower() for h in headers]

    def find(pat, ex=None):
        for i, x in enumerate(L):
            if re.search(pat, x) and not (ex and re.search(ex, x)):
                return i
        return -1

    is_time = lambda x: re.search(r"time|^t\s*[\(\[/]|^t$|elapsed", x)
    cyc = find(r"scan|cycle|segment", r"rate|speed|time")
    E = find(r"we\(1\)\.potential")
    if E < 0: E = find(r"ewe")
    if E < 0: E = find(r"potential|volt|^e\s*[\(\[/]|^e$|^e\s", r"current|time")
    I = find(r"we\(1\)\.current")
    if I < 0: I = find(r"current|^i\s*[\(\[/]|^i$|<i>|amp", r"time|density")
    others = [c for c in range(len(L)) if c != cyc and not is_time(L[c])]
    if E < 0: E = next((c for c in others if c != I), 0)
    if I < 0: I = next((c for c in others if c != E), 1)
    return E, I, cyc


def load_file(path):
    ext = os.path.splitext(path)[1].lower()
    f = {"path": path, "ext": ext}
    if ext in (".xlsx", ".xlsm", ".xls"):
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
        ws = wb[wb.sheetnames[0]]
        aoa = [list(r) for r in ws.iter_rows(values_only=True)]
        f.update(aoa=aoa, sheet=wb.sheetnames[0], text=None)
    else:
        with open(path, "rb") as fh:
            raw = fh.read()
        text = raw.decode("utf-8", errors="replace") if b"\x00" not in raw else raw.decode("utf-16", errors="replace")
        aoa = text_to_rows(text)
        f.update(aoa=aoa, text=text)
    headers, rows, line_of = parse_table(aoa)
    m = re.search(r"Velocity:\s*([-+0-9.eE]+)", (f.get("text") or "")[:2000])
    f["velocity"] = float(m.group(1)) if m else None      # scan rate from the file header (V/s)
    gE, gI, gC = guess_cols(headers)
    f["headers"], f["rows"], f["line_of"] = headers, rows, line_of
    f["colE"] = COL_POTENTIAL if COL_POTENTIAL is not None else gE
    f["colI"] = COL_CURRENT if COL_CURRENT is not None else gI
    f["colC"] = COL_CYCLE if COL_CYCLE is not None else gC
    f["colF"] = -1
    # EIS file: columns Re(Z) / -Im(Z) (or Z' / Z''), usually "Type: EIS" in the header
    hl = [h.lower().replace(" ", "") for h in headers]
    im_i = next((i for i, x in enumerate(hl) if re.search(r"im\(z\)|z''|z\"|zim|z_im|imag", x)), -1)
    re_i = next((i for i, x in enumerate(hl) if i != im_i and re.search(r"re\(z\)|z'(?!')|zre|z_re|real", x)), -1)
    if (re_i >= 0 and im_i >= 0) or re.search(r"Type:\s*EIS", (f.get("text") or "")[:600], re.I):
        if re_i >= 0 and im_i >= 0:
            f["colE"], f["colI"] = re_i, im_i
        f["eis"] = True
        f["im_sign"] = 1.0 if hl[f["colI"]].startswith("-") else -1.0     # plotted value is -Z''
        f["colF"] = next((i for i, x in enumerate(hl) if "freq" in x), -1)
        f["colC"] = -1
    E, I, C, R, F = [], [], [], [], []
    for ri, r in enumerate(rows):
        e, i = r[f["colE"]], r[f["colI"]]
        if e is None or i is None:
            continue
        E.append(e); I.append(i); R.append(ri)
        F.append(r[f["colF"]] if f["colF"] >= 0 else None)
        if f["colC"] >= 0:
            C.append(r[f["colC"]])
    f["E"], f["I"], f["R"] = np.array(E), np.array(I), np.array(R)
    f["F"] = np.array(F, dtype=float) if f["colF"] >= 0 and None not in F else None
    f["C"] = C if f["colC"] >= 0 else None
    return f


# ------------------------------------------------------------------ CV cycles
def vertices(E):
    mn, mx = float(np.min(E)), float(np.max(E))
    thr = (mx - mn) * 0.05
    out = []
    if not thr > 0:
        return out
    direction, ext, ext_i = 0, E[0], 0
    for i, v in enumerate(E):
        if direction == 0:
            if v - E[0] > thr: direction, ext, ext_i = 1, v, i
            elif E[0] - v > thr: direction, ext, ext_i = -1, v, i
            continue
        if direction == 1:
            if v >= ext: ext, ext_i = v, i
            elif ext - v > thr: out.append(ext_i); direction, ext, ext_i = -1, v, i
        else:
            if v <= ext: ext, ext_i = v, i
            elif v - ext > thr: out.append(ext_i); direction, ext, ext_i = 1, v, i
    return out


def loop_period(E):
    vt = vertices(E)
    if len(vt) < 2:
        return 0
    d = sorted(vt[i] - vt[i - 1] for i in range(1, len(vt)))
    return 2 * d[len(d) // 2]


def cv_segments(f):
    """List of (label, start, end) index ranges, one per cycle."""
    n = len(f["E"])
    if f["C"] is not None:
        segs, s = [], 0
        for i in range(1, n + 1):
            if i == n or f["C"][i] != f["C"][i - 1]:
                segs.append((str(f["C"][s]), s, i)); s = i
        if len(segs) > 1:
            return segs
    P = loop_period(f["E"])
    if not P or P >= n:
        return [("1", 0, n)]
    segs, e = [], n
    while e > 0:
        segs.insert(0, (None, max(0, e - P), e)); e -= P
    return [(str(k + 1), s, e) for k, (_, s, e) in enumerate(segs)]


def last_cycle(f):
    n = len(f["E"])
    if f["C"] is not None:
        segs = cv_segments(f)
        if len(segs) > 1:
            L = [e - s for _, s, e in segs]
            for k in range(len(segs) - 1, -1, -1):
                if L[k] >= 0.85 * max(L):
                    return segs[k]
    P = loop_period(f["E"])
    if not P or P >= n:
        return ("1", 0, n)
    return ("last", n - P, n)


# ------------------------------------------------------------------ baseline
def pchip(ax, ay, xq):
    """Monotone cubic (Fritsch-Carlson) through anchor points."""
    m = len(ax)
    if m == 1:
        return np.full(len(xq), ay[0], float)
    h = [ax[i + 1] - ax[i] for i in range(m - 1)]
    dl = [(ay[i + 1] - ay[i]) / h[i] for i in range(m - 1)]
    t = [0.0] * m
    t[0], t[-1] = dl[0], dl[-1]
    for i in range(1, m - 1):
        if dl[i - 1] * dl[i] <= 0:
            t[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            t[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    if m == 2:
        t[0] = t[1] = dl[0]
    out = np.empty(len(xq))
    k = 0
    for j, x in enumerate(xq):
        while k < m - 2 and x > ax[k + 1]:
            k += 1
        hh = h[k]; u = (x - ax[k]) / hh; u2 = u * u; u3 = u2 * u
        out[j] = ((2 * u3 - 3 * u2 + 1) * ay[k] + (u3 - 2 * u2 + u) * hh * t[k]
                  + (-2 * u3 + 3 * u2) * ay[k + 1] + (u3 - u2) * hh * t[k + 1])
    return out


def anchor_baseline(x, y):
    """Automatic anchor-point baseline below the catalytic (OER/HER) rise at the end of the scan."""
    n = len(y)
    if n < 30:
        return None
    sg = np.sign(y[-1]) or 1.0
    w, k = max(2, round(n / 150)), max(3, round(n / 100))
    s = np.array([np.mean(sg * y[max(0, i - w):min(n, i + w + 1)]) for i in range(n)])
    d = np.array([(s[min(n - 1, i + k)] - s[max(0, i - k)]) / (min(n - 1, i + k) - max(0, i - k)) for i in range(n)])
    tail = np.sort(d[round(0.9 * n):])
    ref = tail[len(tail) // 2]
    if not ref > 0:
        return None
    thr = 0.25 * ref
    oer = n - 1
    while oer > 0 and d[oer - 1] > thr: oer -= 1
    p1 = oer
    while p1 > 0 and d[p1 - 1] <= thr: p1 -= 1
    foot = p1
    while foot > 0 and d[foot - 1] > thr: foot -= 1
    has_wave = p1 > 0 and foot < p1 and oer - p1 >= 2
    pre_end = foot if has_wave else oer
    ax, ay = [], []
    n_pre = max(1, min(5, pre_end // (2 * w + 1)))
    for c in range(n_pre):
        i0 = round(c * pre_end / n_pre)
        i1 = max(i0, round((c + 1) * pre_end / n_pre) - 1)
        ax.append(round((i0 + i1) / 2)); ay.append(float(np.mean(s[i0:i1 + 1])))
    if has_wave:
        top = p1
        for i in range(foot, min(oer, p1 + 3 * k) + 1):
            if s[i] > s[top]: top = i
        st = min(top + 1, oer - 1)
        chunks = max(1, min(4, (oer - st) // (3 * w + 1)))
        ax.append(foot); ay.append(float(s[foot]))
        for c in range(chunks):
            i0 = st + round(c * (oer - st) / chunks)
            i1 = st + round((c + 1) * (oer - st) / chunks) - 1
            mi = i0 + int(np.argmin(s[i0:i1 + 1])) if i1 >= i0 else i0
            if mi > ax[-1]:
                ax.append(mi); ay.append(float(s[mi]))
    if oer > ax[-1]:
        ax.append(oer); ay.append(float(s[oer]))
    b = pchip(ax, ay, np.arange(oer + 1))
    base = np.concatenate([b, np.full(n - oer - 1, b[oer])]) * sg
    return {"base": base, "oer": oer, "foot": foot, "has_wave": has_wave, "shift": sg * b[oer],
            "x1": x[foot if has_wave else 0], "x2": x[oer]}


def apply_baseline(x, y, mode, target):
    """Returns (corrected y, search-start index for E@j, text note)."""
    if mode in ("min", "anchor"):
        r = anchor_baseline(x, y)
        if r is None:
            return y, -1, "baseline not applied (no catalytic rise found)"
        if mode == "anchor":
            yc = y - r["base"]
            return yc, (r["oer"] - 1 if r["has_wave"] else -1), \
                f"anchor baseline {r['x1']:.3f}-{r['x2']:.3f} V, catalytic part shifted {abs(r['shift']):.3g}"
        sg = np.sign(r["shift"]) or (np.sign(y[-1]) or 1.0)
        lim = 0.95 * abs(target)
        peak_max = lambda a: float(np.max(sg * (y[:r["oer"] + 1] - a * r["base"][:r["oer"] + 1])))
        alpha = 0.0
        if peak_max(0) >= lim:
            if peak_max(1) >= lim:
                alpha = 1.0
            else:
                lo, hi = 0.0, 1.0
                for _ in range(40):
                    mid = (lo + hi) / 2
                    if peak_max(mid) >= lim: lo = mid
                    else: hi = mid
                alpha = hi
        yc = y - alpha * r["base"]
        return yc, r["oer"] - 1, (f"{alpha * 100:.0f}% of baseline subtracted, catalytic part moved "
                                   f"{'up' if r['shift'] < 0 else 'down'} by {abs(alpha * r['shift']):.3g}")
    if isinstance(mode, (tuple, list)):
        kind, a, b = mode
        a, b = min(a, b), max(a, b)
        sel = (x >= a) & (x <= b)
        if sel.sum() < 2:
            return y, -1, "no points in baseline window"
        xs, ys = x[sel], y[sel]
        slope = np.polyfit(xs, ys, 1)[0] if kind == "linear" else 0.0
        return y - (ys.mean() + slope * (x - xs.mean())), -1, f"{kind} baseline {a:.3f}-{b:.3f} V"
    return y, -1, ""


def align_her(traces):
    """HER baseline (if any), then remove the points outside each curve's kept range.
    The baseline is worked out on the whole curve, so trimming never changes the curve's shape."""
    _align_her(traces)
    for t in traces:
        k = t.pop("keep", None)
        if k is None:
            continue
        old = t["start"]
        t["x"], t["y"], t["idx"] = t["x"][k], t["y"][k], t["idx"][k]
        t["start"] = int(k[:old + 1].sum()) - 1 if old >= 0 else -1
    for t in traces:                      # keep the note about a trimmed range in front of the baseline note
        tn = t.get("trim_note")
        if tn and not t["note"].startswith(tn):
            t["note"] = tn + ("; " + t["note"] if t["note"] else "")


def _align_her(traces):
    """HER baseline: shift each curve so it lies on the reference curve in the flat region before the HER onset."""
    group = [t for t in traces if t.get("her_align")]
    if len(group) < 2:
        for t in group:
            t["note"] = "HER baseline needs at least 2 curves; not applied"
        return
    lims = []
    for t in group:
        n = len(t["y"])
        r = anchor_baseline(t["x"], t["y"])
        on = r["oer"] if r else int(0.7 * n)
        i0 = int(0.1 * n) if on - int(0.1 * n) > 10 else 0      # skip the start-up transient
        seg = t["x"][i0:max(i0 + 2, on)]
        lims.append((float(np.min(seg)), float(np.max(seg))))
    lo, hi = max(a for a, _ in lims), min(b for _, b in lims)
    if not lo < hi:
        for t in group:
            t["note"] = "HER baseline: the curves have no common flat region; not applied"
        return
    means = [float(np.mean(t["y"][(t["x"] >= lo) & (t["x"] <= hi)])) for t in group]
    vel = [t["f"].get("velocity") for t in group]
    if all(v is not None for v in vel) and len(set(vel)) > 1:
        ref = group[int(np.argmin(vel))]                        # lowest scan rate = least capacitive current
        why = "lowest scan rate"
    else:
        ref = group[int(np.argmin(np.abs(means)))]              # curve closest to zero current
        why = "smallest current before HER"
    order = np.argsort(ref["x"])
    rx, ry = ref["x"][order], ref["y"][order]
    for t in group:
        sel = (t["x"] >= lo) & (t["x"] <= hi)
        d = float(np.mean(t["y"][sel] - np.interp(t["x"][sel], rx, ry)))
        t["y"] = t["y"] - d
        t["start"] = -1
        t["note"] = (f"reference curve for HER baseline ({why})" if t is ref else
                     f"HER baseline: moved {'down' if d > 0 else 'up'} by {abs(d):.4g} onto '{ref['name']}' "
                     f"(matched between {lo:.3f} and {hi:.3f} V)")


def cross_detail(x, y, t, start=-1):
    """(interpolated E, index of the nearest data point) where the curve last reaches current t."""
    up = t >= 0
    for i in range(len(y) - 1, max(0, start), -1):
        a, b = y[i - 1], y[i]
        if (a < t <= b) if up else (a > t >= b):
            E = x[i - 1] + (t - a) * (x[i] - x[i - 1]) / (b - a)
            return E, (i if abs(b - t) <= abs(a - t) else i - 1)
    return None, None


def cross_e(x, y, t, start=-1):
    """Potential where the curve last reaches current t (linear interpolation), searching after `start`."""
    up = t >= 0
    for i in range(len(y) - 1, max(0, start), -1):
        a, b = y[i - 1], y[i]
        if (a < t <= b) if up else (a > t >= b):
            return x[i - 1] + (t - a) * (x[i] - x[i - 1]) / (b - a)
    return None


# ------------------------------------------------------------------ processing
def _zmodel(p, w):
    """Kept for the tests that predate the general circuit engine: Rs + (Rct || CPE)."""
    rs, rct, lq, n = p
    return rs + rct / (1 + rct * (10 ** lq) * (1j * w) ** n)


def eis_fit(x, y, F):
    """Fit the configured equivalent circuit to one spectrum.

    The work is done by eis_circuits, which reads the circuit from a Circuit
    Description Code and fits it by complex non-linear least squares.  The handful of
    legacy keys below are filled in when the circuit contains the elements they name,
    so the figure, the log and the exported file keep working whatever circuit is set.
    """
    r = eis_circuits.fit(x, y, F, cdc=EIS_CIRCUIT, weighting=EIS_WEIGHTING,
                         p0=EIS_START, fixed=EIS_FIXED)
    if isinstance(r, str):
        raise ValueError(r[5:] if r.startswith("EIS: ") else r)
    by = dict(zip(r["labels"], r["p"]))
    r["Rs"] = by.get("R1", float("nan"))
    r["Rct"] = by.get("R2", float("nan"))
    r["Q"] = by.get("Q1_Y0", float("nan"))
    r["n"] = by.get("Q1_n", float("nan"))
    # one overall figure for the legend: the rms of the per-point residuals, in percent
    r["err"] = float(np.sqrt(np.mean(r["res_re"] ** 2 + r["res_im"] ** 2)))
    return r


def process_eis(f, name):
    x = f["E"].astype(float)
    y = f["I"].astype(float) * f.get("im_sign", 1.0)
    idx = np.arange(len(x))
    keep = np.ones(len(x), bool)
    notes = []
    excl = f.get("exclude") or set()
    if excl:                                   # points removed by clicking on them in the plot window
        keep &= ~np.isin(idx, list(excl))
        notes.append(f"removed {len(excl)} outlier points")
    if EIS_HIDE_INDUCTIVE:
        keep &= y >= 0
        if (~keep).sum():
            notes.append(f"left out {int((~keep).sum())} inductive points (-Z'' < 0)")
    trim = f.get("trim") or TRIM.get(name)
    if trim and any(v is not None for v in trim):
        lo, hi = trim
        k2 = keep.copy()
        if lo is not None: k2 &= x >= lo
        if hi is not None: k2 &= x <= hi
        if k2.sum() >= 5:
            notes.append(f"kept Z' {'' if lo is None else f'{lo:g}'}..{'' if hi is None else f'{hi:g}'} ohm, "
                         f"removed {int(keep.sum() - k2.sum())} more points")
            keep = k2
    x, y, idx = x[keep], y[keep], idx[keep]
    fit = None
    if EIS_FIT and f.get("F") is not None and len(x) >= 8:
        try:
            fit = eis_fit(x, y, f["F"][keep])
        except Exception as e:
            notes.append(f"fit failed: {e}")
    return [{"name": name, "x": x, "y": y, "idx": idx, "start": -1, "note": "; ".join(notes), "her_align": False,
             "trim_note": "", "keep": None, "f": f, "eF": 1.0, "iF": 1.0, "oF": 1.0, "eis": True, "fit": fit}]


def eis_report(t):
    ft = t.get("fit")
    if not ft:
        return ["   no fit (needs a frequency column and at least 8 points)"]
    return eis_circuits.report(ft)


def process(f, name):
    if MODE == "eis" or (f.get("eis") and MODE not in ("lsv", "cv")):
        return process_eis(f, name)
    eF = 1e-3 if POTENTIAL_UNIT_IN_FILE == "mV" else 1.0
    iF = {"A": 1.0, "mA": 1e-3, "uA": 1e-6}[CURRENT_UNIT_IN_FILE]
    oF = {"A": 1.0, "mA": 1e3, "uA": 1e6}[CURRENT_UNIT_ON_PLOT]
    cv = MODE == "cv"
    if cv:
        if CV_CYCLE == "last":
            segs = [last_cycle(f)]
        elif CV_CYCLE == "all":
            segs = cv_segments(f)
        else:
            segs = [s for s in cv_segments(f) if s[0] == str(CV_CYCLE)] or [last_cycle(f)]
    else:
        segs = [("1", 0, len(f["E"]))]
    eref = REFERENCES[REFERENCE] if isinstance(REFERENCE, str) else float(REFERENCE)
    k = NERNST_SLOPE if NERNST_SLOPE else 8.314462 * (TEMPERATURE_C + 273.15) / 96485.33 * math.log(10)
    traces = []
    for label, s, e in segs:
        idx = np.arange(s, e)
        I_A = f["I"][idx] * iF
        E = f["E"][idx] * eF
        if not cv:
            E = E - I_A * RS_OHM * IR_PERCENT / 100.0
            if TO_RHE:
                E = E + eref + k * PH
        y = I_A * oF / (AREA_CM2 if CURRENT_DENSITY else 1.0)
        x = E.copy()
        trim = f.get("trim") or TRIM.get(name)
        trim_note, keep_idx = "", None
        if trim and any(v is not None for v in trim):
            lo, hi = trim
            keep = np.ones(len(x), bool)
            if lo is not None:
                keep &= x >= lo
            if hi is not None:
                keep &= x <= hi
            if keep.sum() >= 5:
                keep_idx = set(idx[keep].tolist())      # cut at the very end, after the baseline (see align_her)
                rng = (f"{lo:g} to {hi:g} V" if lo is not None and hi is not None else
                       f"from {lo:g} V" if lo is not None else f"up to {hi:g} V")
                trim_note = f"kept {rng}, removed {int((~keep).sum())} points"
            else:
                trim_note = "range kept fewer than 5 points; curve not trimmed"
        if not cv and len(y) > 20:                       # put the catalytic end last
            m = max(3, round(len(y) * 0.05))
            if np.abs(y[:m]).sum() > np.abs(y[-m:]).sum():
                x, y, idx = x[::-1], y[::-1], idx[::-1]
        start, note, her_align = -1, "", False
        if not cv and BASELINE and (BASELINE_FILES is None or name in BASELINE_FILES):
            if y[-1] < 0 and HER_BASELINE == "align":
                her_align = True                       # done later across all curves: align_her()
            else:
                y, start, note = apply_baseline(x, y, BASELINE, BASELINE_TARGET)
        label_txt = name + (f" - cycle {label}" if cv and len(segs) > 1 else "")
        if trim_note:
            note = trim_note + ("; " + note if note else "")
        keep = None if keep_idx is None else np.array([int(i) in keep_idx for i in idx])
        traces.append({"name": label_txt, "x": x, "y": y, "idx": idx, "start": start, "note": note, "her_align": her_align,
                       "trim_note": trim_note, "keep": keep,
                       "f": f, "eF": eF, "iF": iF, "oF": oF})
    return traces


def catalytic_branch(j):
    """Index where the final rising branch of |j| begins.

    Walks back from the end of a lightly smoothed curve, following the running minimum,
    and stops where the curve climbs clearly above that minimum again -- the far side of
    a redox wave.  Everything before the returned index is baseline or redox current and
    must not enter a Tafel fit.  A flat, current-limited tail does not stop the walk."""
    n = len(j)
    if n < 20:
        return 0
    w = max(1, n // 200)
    # Running MEDIAN, edge padded.  A mean is not safe here: a single corrupt point at the
    # end of a file -- a truncated last row, a reading taken as the sweep stopped -- is
    # repeated w times by the padding and drags the smoothed tail down far enough to end
    # the walk below at its first step, which would reject the whole curve.  A median
    # ignores it.  (mode="same" is also wrong: it pads with zeros, same failure.)
    # Pad each end with the MEDIAN of its own w+1 points, not with the single edge value:
    # mode="edge" repeats whatever the last point happens to be w times over, so one
    # corrupt final row -- a truncated line, a reading taken as the sweep stopped -- would
    # make up half of the last window and poison the median too.
    head = float(np.median(j[:w + 1]))
    tail = float(np.median(j[-(w + 1):]))
    pad = np.concatenate([np.full(w, head), j, np.full(w, tail)])
    try:
        from numpy.lib.stride_tricks import sliding_window_view
        sm = np.median(sliding_window_view(pad, 2 * w + 1), axis=-1)
    except Exception:                                    # very old numpy
        sm = np.convolve(pad, np.ones(2 * w + 1) / (2 * w + 1), mode="valid")
    span = float(sm.max() - sm.min())
    if not span > 0:
        return 0
    tol = 0.01 * span                      # wiggles smaller than this are noise
    mn, arg = sm[-1], n - 1
    for k in range(n - 2, -1, -1):
        if sm[k] <= mn:
            mn, arg = sm[k], k
        elif sm[k] > mn + tol:
            break
    return arg


def catalytic_sign(y):
    """True when the catalytic end of the curve is cathodic (HER).  Uses the mean of the
    last 5% of the points, not the single last one, so that a noisy final point near zero
    cannot flip the reaction."""
    m = max(3, round(len(y) * 0.05)) if len(y) > 20 else 1
    return float(np.mean(y[-m:])) < 0


def rising_end(j, tol=0.02):
    """Index where the current stops increasing -- the start of a plateau.

    A compliance limit on the instrument, or a mass-transport limit on the electrode,
    flattens the end of the sweep: the potential keeps climbing while the current does
    not.  Those points sit on top of each other in a Tafel plot, one current and many
    overpotentials, and a least-squares fit that includes them is dragged steeper.  A
    short run near the maximum is just the ordinary end of a rising curve, so a plateau
    is only called when it is long enough to matter."""
    n = len(j)
    if n < 20:
        return n
    jm = float(np.max(j))
    if not jm > 0:
        return n
    thr = jm * (1.0 - tol)
    k = n
    while k > 1 and j[k - 1] >= thr:
        k -= 1
    return k if (n - k) > max(5, n // 100) else n


def last_run(sel, gap=3):
    """Keeps only the final contiguous block of a boolean selection, so that a window
    of current satisfied once on a redox peak and again on the catalytic rise returns
    the catalytic one."""
    idx = np.flatnonzero(sel)
    if idx.size == 0:
        return sel
    brk = np.flatnonzero(np.diff(idx) > gap)
    first = idx[brk[-1] + 1] if brk.size else idx[0]
    out = np.zeros_like(sel)
    out[first:idx[-1] + 1] = sel[first:idx[-1] + 1]
    return out


def tafel(t, lo=None, hi=None):
    """Least-squares fit of eta = b*log10|j| + a over a window of |j|, on the
    catalytic branch only.  Returns a dict, or a string explaining why it could not."""
    rng = TAFEL_RANGE if (lo is None or hi is None) else (lo, hi)
    if not rng or rng[0] is None or rng[1] is None:
        return None
    lo, hi = sorted((abs(float(rng[0])), abs(float(rng[1]))))
    if lo <= 0:
        return "Tafel: the lower end of the range must be greater than zero"
    x, y = np.asarray(t["x"], float), np.asarray(t["y"], float)
    negative = catalytic_sign(y)
    if OVERPOTENTIAL_VS is None or not TO_RHE or MODE != "lsv":
        return "Tafel: needs an LSV curve converted to RHE with an equilibrium potential set"
    e_eq = 0.0 if negative else OVERPOTENTIAL_VS
    j = np.abs(y)
    eta = np.abs(x - e_eq) * 1000.0                      # mV
    b0 = catalytic_branch(j)
    e0 = rising_end(j)
    sel = np.zeros(len(j), bool)
    sel[b0:e0] = True
    sel &= (j >= lo) & (j <= hi) & (j > 0)
    sel = last_run(sel)
    if sel.sum() < TAFEL_MIN_POINTS:
        return (f"Tafel: only {int(sel.sum())} points of the rising branch fall between "
                f"{lo:g} and {hi:g}; need {TAFEL_MIN_POINTS}")
    lg = np.log10(j[sel])
    ev = eta[sel]
    b, a = np.polyfit(lg, ev, 1)                          # eta = b*log10 j + a, mV
    resid = ev - (b * lg + a)
    ss = np.sum((ev - ev.mean()) ** 2)
    r2 = 1.0 - np.sum(resid ** 2) / ss if ss > 0 else float("nan")
    out = {"b": float(b), "a": float(a), "r2": float(r2), "n": int(sel.sum()),
           "lo": float(j[sel].min()), "hi": float(j[sel].max()),
           "sel": sel, "neg": bool(negative)}
    if b > 0:
        out["j0"] = float(10 ** (-a / b))                 # plot units
        # the exact 2.303RT/F, always: NERNST_SLOPE is the user's pH slope for the RHE
        # conversion (often rounded to match their instrument) and is not this quantity
        k = 8.314462 * (TEMPERATURE_C + 273.15) / 96485.33 * math.log(10)
        out["alpha_z"] = float(k * 1000.0 / b)            # 2.303RT/(F*b)
    return out


def tafel_lines(t, unit, r=None):
    r = tafel(t) if r is None else r
    if r is None:
        return []
    if isinstance(r, str):
        return ["   " + r]
    out = [f"   Tafel slope: {r['b']:.1f} mV/dec   (R2 = {r['r2']:.4f}, {r['n']} points, "
           f"{r['lo']:.3g} to {r['hi']:.3g} {unit})"]
    if "j0" in r:
        out.append(f"        j0 = {r['j0']:.3g} {unit} (extrapolated),  "
                   f"apparent alpha*z = {r['alpha_z']:.2f}")
    if r["r2"] < 0.99:
        out.append("        R2 below 0.99: this window is not linear, the slope is not reliable")
    return out


def differential_tafel(t, window=40):
    """Tafel slope measured over a sliding window, against current.  A horizontal
    stretch marks a genuine Tafel region; many systems show none."""
    x, y = np.asarray(t["x"], float), np.asarray(t["y"], float)
    if OVERPOTENTIAL_VS is None or MODE != "lsv":
        return None
    e_eq = 0.0 if catalytic_sign(y) else OVERPOTENTIAL_VS
    j, eta = np.abs(y), np.abs(x - e_eq) * 1000.0
    b0 = catalytic_branch(j)
    j, eta = j[b0:], eta[b0:]
    ok = j > 0
    j, eta = j[ok], eta[ok]
    if len(j) < 2 * window + 5:
        return None
    lg = np.log10(j)
    sl = np.array([np.polyfit(lg[i - window:i + window], eta[i - window:i + window], 1)[0]
                   for i in range(window, len(lg) - window)])
    return j[window:len(lg) - window], sl


# ------------------------------------------------------------------ figure
def nice_step(span, target=6):
    raw = span / target
    p = 10 ** math.floor(math.log10(raw))
    fr = raw / p
    return (1 if fr < 1.5 else 2 if fr < 3 else 5 if fr < 7 else 10) * p


def draw(traces, keep_open=False):
    from matplotlib import font_manager
    fams = {f.name for f in font_manager.fontManager.ttflist}
    font = "Arial" if "Arial" in fams else ("Liberation Sans" if "Liberation Sans" in fams else "DejaVu Sans")
    plt.rcParams.update({"font.family": font, "font.weight": "bold", "axes.labelweight": "bold",
                         "mathtext.default": "bf"})
    px = 1 / 100                                      # 1 px at 100 dpi
    pt = 0.75                                         # 1 px in points
    W, H = FIG_WIDTH_PX, FIG_HEIGHT_PX
    if ORIGIN_LAYOUT:
        # geometry measured on the user's Origin figure (899 x 684 px)
        s = W / 899
        H = int(round(684 * s))
        ml, mr, mt, mb = 155 * s, 140 * s, 75 * s, 114 * s
        z = dict(tick=18.5 * s, title=21 * s, leg=17 * s, frame=2.0 * s, major=8 * s, minor=4.5 * s,
                 pad=8 * s, xlab=22 * s, ylab=9 * s, lw=LINE_WIDTH_PX * s, legx=15 * s, legy=17 * s)
    else:
        ml, mb = 167, 122
        mr = max(40, 150 * W / 960)
        if SQUARE_PLOT:
            mt = 82
            H = int(round((W - ml - mr) + mb + mt))
        else:
            mt = max(30, 82 * H / 730)
        z = dict(tick=20, title=24, leg=19, frame=2.2, major=9, minor=5, pad=6, xlab=13, ylab=19,
                 lw=LINE_WIDTH_PX, legx=10, legy=10)
    fig = plt.figure(figsize=(W * px, H * px), dpi=100)
    ax = fig.add_axes([ml / W, mb / H, 1 - (ml + mr) / W, 1 - (mb + mt) / H])
    for k, t in enumerate(traces):
        tp = t["f"].get("transparency")
        if tp is None:
            tp = TRANSPARENCY_FILES.get(t["name"].split(" - cycle")[0], TRANSPARENCY)
        alpha = max(0.0, min(1.0, 1 - float(tp) / 100))
        col = COLORS[k % len(COLORS)]
        if t.get("eis"):
            ms = EIS_MARKER_PX * (z['lw'] / max(LINE_WIDTH_PX, 1e-9)) * pt
            t["artist"], = ax.plot(t["x"], t["y"], linestyle="none", marker=EIS_MARKERS[k % len(EIS_MARKERS)],
                                   ms=ms, color=col, mec=col, label=t["name"], alpha=alpha)
            t["fit_artist"], = ax.plot(t["fit"]["x"] if t.get("fit") else [], t["fit"]["y"] if t.get("fit") else [],
                                       "-", color=col, lw=z['lw'] * 0.55 * pt, alpha=alpha)
        else:
            ax.plot(t["x"], t["y"], color=col, lw=z['lw'] * pt, label=t["name"], alpha=alpha)

    eis = all(t.get("eis") for t in traces)
    xs = np.concatenate([t["x"] for t in traces]); ys = np.concatenate([t["y"] for t in traces])
    if eis:
        fx = [t["fit"]["x"] for t in traces if t.get("fit")]; fy = [t["fit"]["y"] for t in traces if t.get("fit")]
        if fx:
            xs = np.concatenate([xs] + fx); ys = np.concatenate([ys] + fy)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    if eis:
        fw_px, fh_px = (W - ml - mr), (H - mb - mt)
        xlo = X_RANGE[0] if X_RANGE[0] is not None else 0.0
        ylo = Y_RANGE[0] if Y_RANGE[0] is not None else min(0.0, y0)
        xhi = X_RANGE[1] if X_RANGE[1] is not None else (EIS_XMAX if EIS_XMAX else xlo + (x1 - xlo) * 1.06)
        yhi = Y_RANGE[1] if Y_RANGE[1] is not None else ylo + (y1 - ylo) * 1.15
        if EIS_EQUAL_AXES and Y_RANGE[1] is None:
            need_x = (yhi - ylo) * fw_px / fh_px
            if X_RANGE[1] is None and not EIS_XMAX and need_x > xhi - xlo:
                xhi = xlo + need_x
            dx = X_TICK_STEP or nice_step(xhi - xlo)
            if X_RANGE[1] is None and not EIS_XMAX:
                xhi = xlo + math.ceil((xhi - xlo) / dx - 1e-9) * dx
            yhi = ylo + (xhi - xlo) * fh_px / fw_px
        else:
            dx = X_TICK_STEP or nice_step(xhi - xlo)
        xr, yr = [xlo, xhi], [ylo, yhi]
        dy = Y_TICK_STEP or (dx if EIS_EQUAL_AXES else nice_step(yhi - ylo, 8))
    else:
        dx = X_TICK_STEP or nice_step((x1 - x0) or 1)
        xr = [X_RANGE[0] if X_RANGE[0] is not None else math.floor(x0 / dx + 1e-9) * dx,
              X_RANGE[1] if X_RANGE[1] is not None else math.ceil(x1 / dx - 1e-9) * dx]
        ysp = (y1 - y0) or 1
        yr = [Y_RANGE[0] if Y_RANGE[0] is not None else y0 - 0.07 * ysp,
              Y_RANGE[1] if Y_RANGE[1] is not None else max(y1 + 0.08 * ysp, math.ceil(y1 / nice_step(ysp, 8)) * nice_step(ysp, 8) + 0.05 * ysp)]
        dy = Y_TICK_STEP or nice_step(yr[1] - yr[0], 8)
    ax.set_xlim(xr); ax.set_ylim(yr)
    for a, step in ((ax.xaxis, dx), (ax.yaxis, dy)):
        a.set_major_locator(MultipleLocator(step)); a.set_minor_locator(MultipleLocator(step / 2))
        a.set_major_formatter(FuncFormatter(                     # Origin style: 1, 1.2 ... 2 (no trailing zeros)
            lambda v, _: (f"{round(v, 9):g}" if abs(v) > 1e-12 else "0").replace("-", "\u2212")))

    for sp in ax.spines.values():
        sp.set_linewidth(z['frame'] * pt); sp.set_color("black")
    ax.tick_params(which="major", direction="out", length=z['major'] * pt, width=z['frame'] * pt,
                   labelsize=z['tick'] * pt, pad=z['pad'] * pt, top=False, right=False)
    ax.tick_params(which="minor", direction="out", length=z['minor'] * pt, width=z['frame'] * 0.8 * pt,
                   top=False, right=False)
    # top and right: plain frame lines, no ticks
    for lab in ax.get_xticklabels() + ax.get_yticklabels():
        lab.set_fontweight("bold")

    if not eis and REFERENCE_LINES:                  # e.g. the 10 mA cm-2 line on an OER plot
        negative = all(catalytic_sign(np.asarray(t["y"], float)) for t in traces)
        for v in REFERENCE_LINES:
            level = -abs(v) if negative else v
            if yr[0] <= level <= yr[1]:
                ax.axhline(level, color="0.45", lw=z['frame'] * 0.7 * pt,
                           ls=(0, (6, 5)), zorder=0.5)

    unit = {"A": "A", "mA": "mA", "uA": "µA"}[CURRENT_UNIT_ON_PLOT]
    auto_x = "Potential Vs. RHE (V)" if (MODE == "lsv" and TO_RHE) else "Potential (V)"
    auto_y = f"Current Density ({unit} cm$^{{-2}}$)" if CURRENT_DENSITY else f"Current ({unit})"
    if eis:
        auto_x, auto_y = "Z\u2032 (\u03a9)", "\u2212Z\u2033 (\u03a9)"
    ax.set_xlabel(X_TITLE or auto_x, fontsize=z['title'] * pt, fontweight="bold", labelpad=z['xlab'] * pt)
    ax.set_ylabel(Y_TITLE or auto_y, fontsize=z['title'] * pt, fontweight="bold", labelpad=z['ylab'] * pt)
    fw, fh = W - ml - mr, H - mb - mt
    gx, gy = z['legx'] / fw, z['legy'] / fh
    presets = {"top left": ("upper left", (gx, 1 - gy)), "top right": ("upper right", (1 - gx, 1 - gy)),
               "bottom left": ("lower left", (gx, gy)), "bottom right": ("lower right", (1 - gx, gy)),
               "top center": ("upper center", (0.5, 1 - gy))}
    pos = LEGEND_POS
    if isinstance(pos, str) and pos.strip().lower() == "hidden":
        leg = None
    else:
        if isinstance(pos, (tuple, list)) and len(pos) == 2:
            loc, anchor = "upper left", (float(pos[0]), float(pos[1]))
        else:
            loc, anchor = presets.get(str(pos).strip().lower(), presets["top left"])
        leg = ax.legend(loc=loc, bbox_to_anchor=anchor, frameon=False,
                        prop={"size": z['leg'] * pt, "weight": "bold"}, borderaxespad=0, borderpad=0,
                        handlelength=2.75, handletextpad=0.45, labelspacing=0.55)
        for line in leg.get_lines():
            line.set_linewidth(z['lw'] * pt)
    fig.savefig(OUTPUT_PNG, dpi=300, facecolor="white")
    print(f"saved figure: {OUTPUT_PNG}")
    if keep_open:
        return fig
    if SHOW_PLOT:
        plt.show()
    plt.close(fig)


def draw_tafel(traces, path, keep_open=False):
    """Tafel plot drawn the way the literature draws it: overpotential in volts against
    log10 of the current, only over the window that was fitted, with each slope written
    along its own fitted line and the sample names in the corner."""
    from matplotlib import font_manager
    fams = {f.name for f in font_manager.fontManager.ttflist}
    font = "Arial" if "Arial" in fams else ("Liberation Sans" if "Liberation Sans" in fams else "DejaVu Sans")
    plt.rcParams.update({"font.family": font, "font.weight": "bold",
                         "axes.labelweight": "bold", "mathtext.default": "bf"})
    px, pt = 1 / 100, 0.75
    W = FIG_WIDTH_PX
    s_ = W / 899.0
    H = int(round(684 * s_))
    ml, mr, mt, mb = 155 * s_, 140 * s_, 75 * s_, 114 * s_
    fig = plt.figure(figsize=(W * px, H * px), dpi=100)
    ax = fig.add_axes([ml / W, mb / H, 1 - (ml + mr) / W, 1 - (mb + mt) / H])
    unit = {"A": "A", "mA": "mA", "uA": "\u00b5A"}[CURRENT_UNIT_ON_PLOT]
    marks, drawn = [], 0
    for k, t in enumerate(traces):
        r = t.get("tafel")
        if not isinstance(r, dict):
            continue
        col = COLORS[k % len(COLORS)]
        x, y = np.asarray(t["x"], float), np.asarray(t["y"], float)
        e_eq = 0.0 if r["neg"] else OVERPOTENTIAL_VS
        j, eta = np.abs(y), np.abs(x - e_eq)              # eta in volts
        m = r["sel"]                                      # the fitted window only
        ax.plot(np.log10(j[m]), eta[m], color=col, lw=LINE_WIDTH_PX * s_ * pt * 0.85,
                label=t["name"], zorder=2)
        lo, hi = math.log10(r["lo"]), math.log10(r["hi"])
        xs = np.array([lo, hi])
        ys = (r["b"] * xs + r["a"]) / 1000.0               # the fit, in volts
        ax.plot(xs, ys, color=col, lw=LINE_WIDTH_PX * s_ * pt * 0.5, ls=(0, (6, 4)), zorder=3)
        marks.append((col, lo, hi, r["b"], r["a"]))
        drawn += 1
    if not drawn:
        plt.close(fig)
        return None
    ax.set_xlabel(f"log ( j / {unit}" + (" cm$^{-2}$" if CURRENT_DENSITY else "") + " )",
                  fontsize=21 * s_ * pt, fontweight="bold", labelpad=22 * s_ * pt)
    ax.set_ylabel("Overpotential (V)", fontsize=21 * s_ * pt, fontweight="bold",
                  labelpad=9 * s_ * pt)
    for sp in ax.spines.values():
        sp.set_linewidth(2.0 * s_ * pt); sp.set_color("black")
    ax.tick_params(which="major", direction="out", length=8 * s_ * pt, width=2.0 * s_ * pt,
                   labelsize=18.5 * s_ * pt, pad=8 * s_ * pt, top=False, right=False)
    ax.tick_params(which="minor", direction="out", length=4.5 * s_ * pt,
                   width=1.6 * s_ * pt, top=False, right=False)
    for lab in ax.get_xticklabels() + ax.get_yticklabels():
        lab.set_fontweight("bold")
    leg = ax.legend(loc="upper left", frameon=False,
                    prop={"size": 16 * s_ * pt, "weight": "bold"},
                    borderaxespad=0, borderpad=0, handlelength=2.2,
                    handletextpad=0.45, labelspacing=0.45)
    for line in leg.get_lines():
        line.set_linewidth(LINE_WIDTH_PX * s_ * pt)

    # the slope written along its own line, as the papers do.  The rotation has to be
    # measured on the drawn axes, not from the data, or it only looks right by accident
    # at one aspect ratio -- so the limits are frozen first.
    fig.canvas.draw()
    ax.set_xlim(*ax.get_xlim()); ax.set_ylim(*ax.get_ylim())
    rend = fig.canvas.get_renderer()
    taken = [leg.get_window_extent(rend)]
    for col, lo, hi, b, a in marks:
        p0 = ax.transData.transform((lo, (b * lo + a) / 1000.0))
        p1 = ax.transData.transform((hi, (b * hi + a) / 1000.0))
        ang = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
        nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
        best, best_ov = None, None
        for frac in (0.62, 0.80, 0.40, 0.90, 0.25, 0.50, 0.70):   # slide it along its own line
            xm = lo + frac * (hi - lo)
            off = ax.transData.inverted().transform(
                ax.transData.transform((xm, (b * xm + a) / 1000.0))
                + np.array([nx, ny]) * 13 * s_ * pt)
            txt = ax.text(off[0], off[1], f"{b:.1f} mV dec$^{{-1}}$", color=col,
                          fontsize=15.5 * s_ * pt, fontweight="bold", rotation=ang,
                          rotation_mode="anchor", ha="center", va="bottom", zorder=4)
            bb = txt.get_window_extent(rend)
            ax_bb = ax.get_window_extent(rend)
            out = (bb.x0 < ax_bb.x0 or bb.x1 > ax_bb.x1 or
                   bb.y0 < ax_bb.y0 or bb.y1 > ax_bb.y1)
            ov = sum(max(0.0, min(bb.x1, o.x1) - max(bb.x0, o.x0)) *
                     max(0.0, min(bb.y1, o.y1) - max(bb.y0, o.y0)) for o in taken)
            ov += 1e9 if out else 0.0                     # never let it leave the axes
            if ov <= 0.0:
                if best is not None:
                    best.remove()      # a clear spot was found: drop the least-bad one
                best, best_ov = txt, 0.0
                break
            if best_ov is None or ov < best_ov:           # otherwise keep the least bad
                if best is not None:
                    best.remove()
                best, best_ov = txt, ov
            else:
                txt.remove()
        if best is not None:
            taken.append(best.get_window_extent(rend))
    fig.savefig(path, dpi=300, facecolor="white")
    print(f"saved Tafel figure: {path}")
    if keep_open:
        return fig
    plt.close(fig)
    return None


def legend_corner(fig):
    """Upper-left corner of the legend as a fraction of the plot frame, e.g. after dragging it."""
    ax = fig.axes[0]
    leg = ax.get_legend()
    if leg is None:
        return None
    fig.canvas.draw()
    bb = leg.get_window_extent().transformed(ax.transAxes.inverted())
    return (round(float(bb.x0), 4), round(float(bb.y1), 4))


# ------------------------------------------------------------------ export
def fmt(v):
    if not math.isfinite(v):
        return ""
    if v != 0 and (abs(v) < 1e-4 or abs(v) >= 1e6):
        return f"{v:.9e}"
    return repr(float(f"{v:.12g}")).rstrip("0").rstrip(".") if "." in f"{v:.12g}" else f"{v:.12g}"


def export(traces_of_file):
    f = traces_of_file[0]["f"]
    values = {}
    for t in traces_of_file:
        for j, ei in enumerate(t["idx"]):
            if t.get("eis"):                       # EIS: keep the measured values, only drop removed rows
                values[f["line_of"][f["R"][ei]]] = None
                continue
            IA = t["y"][j] / t["oF"] * (AREA_CM2 if CURRENT_DENSITY else 1.0)
            values[f["line_of"][f["R"][ei]]] = (t["x"][j] / t["eF"], IA / t["iF"])
    base, ext = os.path.splitext(f["path"])
    first, data_lines = f["line_of"][0], set(f["line_of"])
    if f["text"] is not None:
        eol = "\r\n" if "\r\n" in f["text"] else "\n"
        lines = [l[:-1] if l.endswith("\r") else l for l in f["text"].split("\n")]
        d = detect_delim(lines)
        out = []
        for r, line in enumerate(lines):
            if r < first:
                out.append(line); continue
            if r not in data_lines:
                if r > f["line_of"][-1] and line.strip() == "":
                    out.append(line)
                continue
            if r not in values:
                continue
            if values[r] is None:
                out.append(line); continue
            tok = line.split(d) if d else line.split()
            tok[f["colE"]], tok[f["colI"]] = fmt(values[r][0]), fmt(values[r][1])
            out.append((d or "\t").join(tok))
        path = base + "_processed" + ext
        with open(path, "w", newline="") as fh:
            fh.write(eol.join(out))
    else:
        import openpyxl
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = f["sheet"][:31]
        for r, row in enumerate(f["aoa"]):
            if r < first:
                ws.append(list(row)); continue
            if r not in values:
                continue
            if values[r] is None:
                ws.append(list(row)); continue
            row = list(row); row[f["colE"]], row[f["colI"]] = values[r]
            ws.append(row)
        path = base + "_processed.xlsx"
        wb.save(path)
    print(f"saved processed data: {path}")
    ft = traces_of_file[0].get("fit")
    if ft:
        fp = base + "_EIS_fit.txt"
        with open(fp, "w", newline="") as fh:
            fh.write(f"Equivalent circuit: {ft['cdc']}\r\n")
            fh.write(f"Weighting: {ft['weighting']}\r\n")
            fh.write("Parameter\tValue\tStd. error\tError [%]\r\n")
            for nm, v, e in zip(ft["labels"], ft["p"], ft["sigma"]):
                pc = (100.0 * e / abs(v)) if (v and np.isfinite(e)) else float("nan")
                fh.write(f"{nm}\t{v:.6g}\t{e:.3g}\t{pc:.3g}\r\n")
            fh.write(f"chi-squared\t{ft['chi2']:.6g}\r\n"
                     f"weighted sum of squares\t{ft['ssq']:.6g}\r\n"
                     f"degrees of freedom\t{ft['dof']}\r\n\r\n")
            fh.write("Frequency [Hz]\tZ' fit [Ohm]\t-Z'' fit [Ohm]\r\n")
            for a, b, c in zip(ft["f"], ft["x"], ft["y"]):
                fh.write(f"{a:.6g}\t{b:.6g}\t{c:.6g}\r\n")
        print(f"saved EIS fit: {fp}")


def report_lines(t, tv, unit):
    """Interpolated E at current tv, plus the nearest measured point and its line number in the file."""
    E, j = cross_detail(t["x"], t["y"], tv, t["start"])
    if E is None:
        return [f"   E @ {tv:g} {unit}: not reached"]
    e0 = None if OVERPOTENTIAL_VS is None else (0.0 if tv < 0 else OVERPOTENTIAL_VS)   # HER always vs 0 V
    eta = f"   eta = {abs(E - e0) * 1000:.1f} mV" if (e0 is not None and TO_RHE and MODE == "lsv") else ""
    line_no = t["f"]["line_of"][t["f"]["R"][t["idx"][j]]] + 1
    return [f"   E @ {tv:g} {unit}: {E:.4f} V (interpolated){eta}",
            f"        nearest measured point: E = {t['x'][j]:.4f} V, I = {t['y'][j]:.4f} {unit}  (line {line_no} of the file)"]


# ------------------------------------------------------------------ main
def main():
    all_traces = []
    for path, name in FILES:
        f = load_file(path)
        tr = process(f, name)
        all_traces += tr
    align_her(all_traces)
    for path, name in FILES:
        tr = [t for t in all_traces if t["f"]["path"] == path]
        if EXPORT_PROCESSED and tr:
            export(tr)

    unit = CURRENT_UNIT_ON_PLOT + (" cm-2" if CURRENT_DENSITY else "")
    for t in all_traces:
        line = f"{t['name']}:"
        if t["note"]:
            line += f"  [{t['note']}]"
        print(line)
        if t.get("eis"):
            for line in eis_report(t):
                print(line)
        elif MODE == "lsv":
            neg = t["y"][-1] < 0
            for j in REPORT_CURRENTS:
                tv = -abs(j) if neg else j
                for line in report_lines(t, tv, unit):
                    print(line)
    draw(all_traces)


if __name__ == "__main__":
    main()
