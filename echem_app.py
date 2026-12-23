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
echem_app.py  —  window app for echem_plotter.py

Put this file next to echem_plotter.py and run:   python echem_app.py
(or double-click "Echem Plotter.bat")

Add .dat/.txt/.csv/.xlsx files, set the options, press "Process & Plot".
LSV and CV files are detected automatically. For each type one Origin-style PNG is saved
next to the first file, plus <name>_processed.<ext> for every file.
Settings are remembered between runs.
"""

import json
import os
import sys
import traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import matplotlib
matplotlib.use("Agg")


def _load_plotter():
    """Import echem_plotter.py from this folder, also if the download renamed it (e.g. 'echem_plotter (1).py')."""
    try:
        import echem_plotter
        return echem_plotter
    except ModuleNotFoundError as e:
        if getattr(e, "name", "") != "echem_plotter":
            r = tk.Tk(); r.withdraw()
            messagebox.showerror("Missing component", f"echem_plotter could not load:\n\n{e}")
            sys.exit(1)
        import glob
        import importlib.util
        found = sorted(glob.glob(os.path.join(HERE, "echem_plotter*.py")), key=os.path.getmtime, reverse=True)
        if not found:
            r = tk.Tk(); r.withdraw()
            messagebox.showerror("echem_plotter.py not found",
                                 "Put echem_plotter.py in the same folder as echem_app.py:\n\n" + HERE)
            sys.exit(1)
        spec = importlib.util.spec_from_file_location("echem_plotter", found[0])
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.modules["echem_plotter"] = mod
        return mod


ep = _load_plotter()
APP_VERSION = "2026-12-23"
if getattr(ep, "VERSION", None) != APP_VERSION:
    _r = tk.Tk(); _r.withdraw()
    messagebox.showerror("Old echem_plotter.py",
                         "echem_plotter.py is an older version than echem_app.py.\n\n"
                         "Replace BOTH files with the ones from the latest EchemPlotter.zip, "
                         "delete any 'echem_plotter (1).py' copies, then run Build EXE.bat again.\n\n"
                         f"echem_app.py: {APP_VERSION}   echem_plotter.py: {getattr(ep, 'VERSION', 'old')}")
    sys.exit(1)

CONFIG = os.path.join(os.path.expanduser("~"), ".echem_app.json")

ELECTROLYTES = {
    "NaOH 1 M (pH 14)": 14.0, "KOH 1 M (pH 14)": 14.0, "NaOH 0.1 M (pH 13)": 13.0,
    "KOH 0.1 M (pH 13)": 13.0, "PBS (pH 7.4)": 7.4, "H2SO4 0.5 M (pH 0.3)": 0.3, "custom pH": None,
}
BASELINES = {"none": None, "only as much as needed (auto)": "min", "full anchor points (auto)": "anchor"}
REACTIONS = {"OER (1.23 V)": 1.23, "HER (0 V)": 0.0, "none": None}
NERNST = {"0.0592 (same as device/Excel)": 0.0592, "0.0591": 0.0591, "0.059": 0.059, "exact, from temperature": None}
HER_MODES = {"align higher curve onto lower curve": "align", "same as OER": "same"}

DEFAULTS = {
    "reference": "Ag/AgCl sat KCl", "electrolyte": "NaOH 1 M (pH 14)", "ph": "14", "temp": "25",
    "e_unit": "V", "i_unit": "A", "plot_unit": "mA", "density": False, "area": "1",
    "rs": "0", "ir": "85", "nernst": "0.0592 (same as device/Excel)", "her": "align higher curve onto lower curve", "baseline": "only as much as needed (auto)", "target": "10",
    "currents": "10, 50, 100", "reaction": "OER (1.23 V)", "cycle": "last",
    "x_title_lsv": "", "x_title_cv": "Potential Vs. Ag/AgCl (V)", "y_title": "",
    "xmin": "", "xmax": "", "xstep": "", "ymin": "", "ymax": "", "ystep": "",
    "lw": "4", "fig_w": "960", "fig_h": "730", "square": False, "origin": True, "transp": "0", "legend_pos": "top left", "legend_xy": "", "export": True,
    "reflines": "",
    "tafel": "", "tafel_plot": True,
    "eis_hide": True, "eis_fit": True, "eis_equal": True, "eis_xmax": "",
    "eis_circuit": "R(RQ)", "eis_weight": "calc-modulus",
}


def num(s, default=None):
    try:
        return float(str(s).strip())
    except ValueError:
        return default


def looks_cv(f):
    head = (f.get("text") or "")[:600]
    if "Type: C-V" in head or "Type: CV" in head or "cyclic" in head.lower():
        return True
    return len(ep.vertices(f["E"])) >= 2


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"Echem Plotter - LSV & CV   (version {APP_VERSION})")
        try:
            self.iconbitmap(os.path.join(getattr(sys, "_MEIPASS", HERE), "echem.ico"))
        except Exception:
            pass
        self.geometry("1060x860")
        self.files = []          # dicts: path, legend, kind, baseline, f
        self.cfg = dict(DEFAULTS)
        try:
            with open(CONFIG) as fh:
                self.cfg.update(json.load(fh))
        except Exception:
            pass
        self.v = {}
        self.build()

    # ---------------------------------------------------------------- UI
    def var(self, key, kind=tk.StringVar):
        v = kind(value=self.cfg.get(key, DEFAULTS[key]))
        self.v[key] = v
        return v

    def build(self):
        pad = {"padx": 4, "pady": 2}
        top = ttk.Frame(self); top.pack(fill="x", padx=8, pady=6)
        ttk.Button(top, text="Add files...", command=self.add_files).pack(side="left", **pad)
        ttk.Button(top, text="Remove selected", command=self.remove).pack(side="left", **pad)
        ttk.Button(top, text="Clear", command=self.clear).pack(side="left", **pad)
        ttk.Label(top, text="Double-click: Legend -> rename,  Type -> LSV/CV,  Baseline -> on/off,  Range -> keep part,  Transparency -> per curve").pack(side="left", padx=12)

        cols = ("legend", "type", "baseline", "range", "transparency", "file")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=6)
        for c, w in zip(cols, (170, 55, 65, 140, 90, 500)):
            self.tree.heading(c, text=c.capitalize()); self.tree.column(c, width=w, anchor="w")
        self.tree.pack(fill="x", padx=8)
        self.tree.bind("<Double-1>", self.on_double)

        body = ttk.Frame(self); body.pack(fill="both", expand=True, padx=8, pady=6)
        left = ttk.Frame(body); left.pack(side="left", fill="y")
        right = ttk.Frame(body); right.pack(side="left", fill="both", expand=True, padx=(10, 0))

        def row(parent, r, label, widget):
            ttk.Label(parent, text=label).grid(row=r, column=0, sticky="w", **pad)
            widget.grid(row=r, column=1, sticky="we", **pad)

        g = ttk.LabelFrame(left, text="Potential (LSV)"); g.pack(fill="x", pady=3)
        row(g, 0, "Reference electrode", ttk.Combobox(g, textvariable=self.var("reference"), values=list(ep.REFERENCES), width=22, state="readonly"))
        cb = ttk.Combobox(g, textvariable=self.var("electrolyte"), values=list(ELECTROLYTES), width=22, state="readonly")
        cb.bind("<<ComboboxSelected>>", self.on_electrolyte)
        row(g, 1, "Electrolyte", cb)
        row(g, 2, "pH", ttk.Entry(g, textvariable=self.var("ph"), width=10))
        row(g, 3, "Temperature (C)", ttk.Entry(g, textvariable=self.var("temp"), width=10))
        row(g, 5, "Nernst slope (V/pH)", ttk.Combobox(g, textvariable=self.var("nernst"), values=list(NERNST), width=26, state="readonly"))
        row(g, 4, "Potential unit in file", ttk.Combobox(g, textvariable=self.var("e_unit"), values=["V", "mV"], width=8, state="readonly"))

        g = ttk.LabelFrame(left, text="Current"); g.pack(fill="x", pady=3)
        row(g, 0, "Current unit in file", ttk.Combobox(g, textvariable=self.var("i_unit"), values=["A", "mA", "uA"], width=8, state="readonly"))
        row(g, 1, "Current unit on plot", ttk.Combobox(g, textvariable=self.var("plot_unit"), values=["A", "mA", "uA"], width=8, state="readonly"))
        ttk.Checkbutton(g, text="Current density (divide by area)", variable=self.var("density", tk.BooleanVar)).grid(row=2, column=0, columnspan=2, sticky="w", **pad)
        row(g, 3, "Electrode area (cm2)", ttk.Entry(g, textvariable=self.var("area"), width=10))
        row(g, 4, "Rs (ohm), LSV", ttk.Entry(g, textvariable=self.var("rs"), width=10))
        row(g, 5, "iR compensation (%)", ttk.Entry(g, textvariable=self.var("ir"), width=10))

        g = ttk.LabelFrame(left, text="Baseline and results (LSV)"); g.pack(fill="x", pady=3)
        row(g, 0, "Baseline", ttk.Combobox(g, textvariable=self.var("baseline"), values=list(BASELINES), width=26, state="readonly"))
        row(g, 1, "Peak must stay below", ttk.Entry(g, textvariable=self.var("target"), width=10))
        row(g, 4, "HER baseline", ttk.Combobox(g, textvariable=self.var("her"), values=list(HER_MODES), width=30, state="readonly"))
        row(g, 2, "Report E at currents", ttk.Entry(g, textvariable=self.var("currents"), width=16))
        row(g, 3, "Overpotential vs", ttk.Combobox(g, textvariable=self.var("reaction"), values=list(REACTIONS), width=14, state="readonly"))
        row(g, 5, "Tafel range (current)", ttk.Entry(g, textvariable=self.var("tafel"), width=16))
        ttk.Checkbutton(g, text="Also draw the Tafel plot",
                        variable=self.var("tafel_plot", tk.BooleanVar)).grid(row=6, column=0, columnspan=2, sticky="w", **pad)
        ttk.Label(g, text="Two currents, e.g. 10, 100. Empty = no Tafel analysis.",
                  foreground="#555").grid(row=7, column=0, columnspan=2, sticky="w", **pad)

        g = ttk.LabelFrame(left, text="CV"); g.pack(fill="x", pady=3)
        row(g, 0, "Cycle (last / all / number)", ttk.Entry(g, textvariable=self.var("cycle"), width=10))

        g = ttk.LabelFrame(right, text="Figure"); g.pack(fill="x", pady=3)
        row(g, 0, "X title, LSV (empty = auto)", ttk.Entry(g, textvariable=self.var("x_title_lsv"), width=34))
        row(g, 1, "X title, CV", ttk.Entry(g, textvariable=self.var("x_title_cv"), width=34))
        row(g, 2, "Y title (empty = auto)", ttk.Entry(g, textvariable=self.var("y_title"), width=34))
        rng = ttk.Frame(g); rng.grid(row=3, column=0, columnspan=2, sticky="w", **pad)
        for c, (lab, key) in enumerate([("X min", "xmin"), ("X max", "xmax"), ("X step", "xstep"),
                                        ("Y min", "ymin"), ("Y max", "ymax"), ("Y step", "ystep")]):
            ttk.Label(rng, text=lab).grid(row=c // 3, column=(c % 3) * 2, sticky="w", padx=2)
            ttk.Entry(rng, textvariable=self.var(key), width=8).grid(row=c // 3, column=(c % 3) * 2 + 1, padx=2, pady=1)
        sz = ttk.Frame(g); sz.grid(row=4, column=0, columnspan=2, sticky="w", **pad)
        for c, (lab, key) in enumerate([("Line width", "lw"), ("Width px", "fig_w"), ("Height px", "fig_h")]):
            ttk.Label(sz, text=lab).grid(row=0, column=c * 2, padx=2)
            ttk.Entry(sz, textvariable=self.var(key), width=7).grid(row=0, column=c * 2 + 1, padx=2)
        ttk.Checkbutton(g, text="Same layout as Origin (Width px only sets resolution)",
                        variable=self.var("origin", tk.BooleanVar)).grid(row=6, column=0, columnspan=2, sticky="w", **pad)
        row(g, 7, "Transparency (%), all curves", ttk.Entry(g, textvariable=self.var("transp"), width=8))
        row(g, 8, "Legend position", ttk.Combobox(g, textvariable=self.var("legend_pos"), width=16, state="readonly",
                    values=["top left", "top right", "bottom left", "bottom right", "top center", "custom (dragged)", "hidden"]))
        self.var("legend_xy")
        ttk.Label(g, text="Tip: drag the legend with the mouse in the plot window, then press Save.",
                  foreground="#555").grid(row=9, column=0, columnspan=2, sticky="w", **pad)
        row(g, 10, "Reference lines (current)", ttk.Entry(g, textvariable=self.var("reflines"), width=16))
        ttk.Label(g, text="Dashed guide lines, e.g. 10 for the current the overpotential is quoted at.",
                  foreground="#555").grid(row=11, column=0, columnspan=2, sticky="w", **pad)
        ttk.Checkbutton(sz, text="Square plot", variable=self.var("square", tk.BooleanVar)).grid(row=0, column=6, padx=(10, 2))
        ttk.Checkbutton(g, text="Save processed data files (same layout as the originals)",
                        variable=self.var("export", tk.BooleanVar)).grid(row=5, column=0, columnspan=2, sticky="w", **pad)

        g = ttk.LabelFrame(right, text="EIS (Nyquist plot)"); g.pack(fill="x", pady=3)
        ttk.Checkbutton(g, text="Leave out inductive points (-Z'' < 0)",
                        variable=self.var("eis_hide", tk.BooleanVar)).grid(row=0, column=0, columnspan=2, sticky="w", **pad)
        ttk.Checkbutton(g, text="Fit the equivalent circuit and draw the fitted curve",
                        variable=self.var("eis_fit", tk.BooleanVar)).grid(row=1, column=0, columnspan=2, sticky="w", **pad)
        ttk.Checkbutton(g, text="Same scale on both axes (round semicircles)",
                        variable=self.var("eis_equal", tk.BooleanVar)).grid(row=2, column=0, columnspan=2, sticky="w", **pad)
        row(g, 3, "Z' axis end (ohm, empty = auto)", ttk.Entry(g, textvariable=self.var("eis_xmax"), width=8))
        row(g, 4, "Equivalent circuit", ttk.Entry(g, textvariable=self.var("eis_circuit"), width=18))
        ttk.Label(g, text="R resistor  C capacitor  L inductor  Q constant phase  W Warburg\n"
                          "O/T bounded Warburg  G Gerischer.  Brackets nest: R(RQ), R(Q[RW]), R(RQ)(RQ)",
                  foreground="#555", justify="left").grid(row=5, column=0, columnspan=2, sticky="w", **pad)
        row(g, 6, "Weighting", ttk.Combobox(g, textvariable=self.var("eis_weight"), width=20,
                                            state="readonly",
                                            values=["unit", "data-modulus", "calc-modulus",
                                                    "data-proportional", "calc-proportional"]))

        b = ttk.Frame(right); b.pack(fill="x", pady=6)
        ttk.Button(b, text="Process & Plot", command=self.run).pack(side="left")
        ttk.Button(b, text="Open output folder", command=self.open_folder).pack(side="left", padx=6)

        self.out = tk.Text(right, height=18, wrap="word", font=("Consolas", 10))
        self.out.pack(fill="both", expand=True)
        self.log("Add your files, check the settings, then press Process & Plot.")

    def log(self, s, clear=False):
        if clear:
            self.out.delete("1.0", "end")
        self.out.insert("end", s + "\n"); self.out.see("end")

    # ---------------------------------------------------------------- files
    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="Choose potentiostat files",
            filetypes=[("Data files", "*.dat *.txt *.csv *.xlsx *.xls"), ("All files", "*.*")])
        for p in paths:
            try:
                ep.COL_POTENTIAL = ep.COL_CURRENT = ep.COL_CYCLE = None
                f = ep.load_file(p)
                kind = "EIS" if f.get("eis") else ("CV" if looks_cv(f) else "LSV")
                legend = os.path.splitext(os.path.basename(p))[0][:40]
                self.files.append({"path": p, "legend": legend, "kind": kind, "baseline": kind == "LSV", "f": f})
                self.log(f"added {os.path.basename(p)}  ->  {kind}, potential column '{f['headers'][f['colE']]}', "
                         f"current column '{f['headers'][f['colI']]}', {len(f['E'])} points")
            except Exception as e:
                messagebox.showerror("Could not read file", f"{os.path.basename(p)}\n\n{e}")
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for i, d in enumerate(self.files):
            self.tree.insert("", "end", iid=str(i), values=(d["legend"], d["kind"],
                             ("on" if d["baseline"] else "off") if d["kind"] == "LSV" else "-",
                             self.range_text(d),
                             "default" if d["f"].get("transparency") is None else f"{d['f']['transparency']:g} %",
                             d["path"]))

    @staticmethod
    def range_text(d):
        lo, hi = d["f"].get("trim") or (None, None)
        if lo is None and hi is None:
            return "all"
        return f"{'start' if lo is None else f'{lo:g}'} to {'end' if hi is None else f'{hi:g}'} V"

    def remove(self):
        sel = {int(i) for i in self.tree.selection()}
        self.files = [d for i, d in enumerate(self.files) if i not in sel]
        self.refresh()

    def clear(self):
        self.files = []; self.refresh()

    def on_double(self, ev):
        iid = self.tree.identify_row(ev.y); col = self.tree.identify_column(ev.x)
        if not iid:
            return
        d = self.files[int(iid)]
        if col == "#1":
            self.edit_legend(d)
        elif col == "#2" and d["kind"] != "EIS":
            d["kind"] = "CV" if d["kind"] == "LSV" else "LSV"
        elif col == "#3" and d["kind"] == "LSV":
            d["baseline"] = not d["baseline"]
        elif col == "#4":
            self.edit_range(d)
        elif col == "#5":
            self.edit_transparency(d)
        self.refresh()

    def edit_transparency(self, d):
        w = tk.Toplevel(self); w.title("Transparency"); w.transient(self); w.grab_set()
        cur = d["f"].get("transparency")
        ttk.Label(w, text=f"{d['legend']}: transparency in %  (0 = solid, 100 = invisible)\n"
                          "Leave empty to use the value in Figure > Transparency (%).").pack(padx=10, pady=(10, 4))
        v = tk.StringVar(value="" if cur is None else f"{cur:g}")
        e = ttk.Entry(w, textvariable=v, width=10); e.pack(padx=10, pady=4); e.focus_set()

        def ok(*_):
            x = num(v.get())
            d["f"]["transparency"] = None if x is None else max(0.0, min(100.0, x))
            w.destroy(); self.refresh()
        e.bind("<Return>", ok)
        ttk.Button(w, text="OK", command=ok).pack(pady=(4, 10))

    def edit_range(self, d):
        """Keep only part of a curve, given as a potential window in plot units."""
        try:
            self.apply_settings()
        except Exception:
            pass
        ep.MODE = d["kind"].lower(); ep.BASELINE = None
        old = d["f"].get("trim"); d["f"]["trim"] = None
        try:
            xs = [v for t in ep.process(d["f"], d["legend"]) for v in t["x"]]
            full = (f"{min(xs):.3f} to {max(xs):.3f} " + ("ohm (Z')" if d["kind"] == "EIS" else "V")
                    + (" vs RHE" if d["kind"] == "LSV" else ""))
        except Exception:
            full = "unknown"
        d["f"]["trim"] = old
        lo0, hi0 = old or (None, None)
        w = tk.Toplevel(self); w.title("Keep part of the curve"); w.transient(self); w.grab_set()
        ttk.Label(w, text=d["legend"], font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=2, padx=10, pady=(10, 2), sticky="w")
        ttk.Label(w, text=f"Full range of this curve: {full}").grid(row=1, column=0, columnspan=2, padx=10, sticky="w")
        ttk.Label(w, text="Points outside the range are removed from the plot, the results and the saved file.\n"
                          "Leave a box empty for no limit on that side.").grid(row=2, column=0, columnspan=2, padx=10, pady=(4, 8), sticky="w")
        vlo = tk.StringVar(value="" if lo0 is None else f"{lo0:g}")
        vhi = tk.StringVar(value="" if hi0 is None else f"{hi0:g}")
        q = "Z' (ohm)" if d["kind"] == "EIS" else "E (V)"
        ttk.Label(w, text=f"Keep from {q}").grid(row=3, column=0, padx=10, sticky="w")
        e1 = ttk.Entry(w, textvariable=vlo, width=12); e1.grid(row=3, column=1, padx=10, pady=2, sticky="w")
        ttk.Label(w, text=f"to {q}").grid(row=4, column=0, padx=10, sticky="w")
        ttk.Entry(w, textvariable=vhi, width=12).grid(row=4, column=1, padx=10, pady=2, sticky="w")
        e1.focus_set()

        def ok(*_):
            lo, hi = num(vlo.get()), num(vhi.get())
            if lo is not None and hi is not None and lo > hi:
                lo, hi = hi, lo
            d["f"]["trim"] = None if (lo is None and hi is None) else (lo, hi)
            w.destroy(); self.refresh()

        def reset():
            d["f"]["trim"] = None; w.destroy(); self.refresh()
        b = ttk.Frame(w); b.grid(row=5, column=0, columnspan=2, pady=10)
        ttk.Button(b, text="OK", command=ok).pack(side="left", padx=4)
        ttk.Button(b, text="Keep whole curve", command=reset).pack(side="left", padx=4)
        w.bind("<Return>", ok)

    def edit_legend(self, d):
        w = tk.Toplevel(self); w.title("Legend name"); w.transient(self); w.grab_set()
        v = tk.StringVar(value=d["legend"])
        e = ttk.Entry(w, textvariable=v, width=40); e.pack(padx=10, pady=10); e.focus_set(); e.select_range(0, "end")

        def ok(*_):
            d["legend"] = v.get().strip() or d["legend"]; w.destroy(); self.refresh()
        e.bind("<Return>", ok)
        ttk.Button(w, text="OK", command=ok).pack(pady=(0, 10))

    def on_electrolyte(self, _):
        ph = ELECTROLYTES.get(self.v["electrolyte"].get())
        if ph is not None:
            self.v["ph"].set(str(ph))

    # ---------------------------------------------------------------- run
    def apply_settings(self):
        g = {k: v.get() for k, v in self.v.items()}
        self.cfg.update(g)
        try:
            with open(CONFIG, "w") as fh:
                json.dump(self.cfg, fh, indent=1)
        except Exception:
            pass
        ep.REFERENCE = g["reference"]
        ep.PH = num(g["ph"], 14.0)
        ep.TEMPERATURE_C = num(g["temp"], 25.0)
        ep.NERNST_SLOPE = NERNST.get(g["nernst"], 0.0592)
        ep.HER_BASELINE = HER_MODES.get(g["her"], "align")
        ep.POTENTIAL_UNIT_IN_FILE = g["e_unit"]
        ep.CURRENT_UNIT_IN_FILE = g["i_unit"]
        ep.CURRENT_UNIT_ON_PLOT = g["plot_unit"]
        ep.CURRENT_DENSITY = bool(g["density"])
        ep.AREA_CM2 = num(g["area"], 1.0) or 1.0
        ep.RS_OHM = num(g["rs"], 0.0)
        ep.IR_PERCENT = num(g["ir"], 85.0)
        ep.BASELINE_TARGET = num(g["target"], 10.0)
        ep.REPORT_CURRENTS = [x for x in (num(s) for s in g["currents"].replace(";", ",").split(",")) if x is not None]
        ep.OVERPOTENTIAL_VS = REACTIONS[g["reaction"]]
        c = g["cycle"].strip().lower()
        ep.CV_CYCLE = c if c in ("last", "all") else (int(num(c, 0)) or "last")
        ep.X_RANGE = (num(g["xmin"]), num(g["xmax"]))
        ep.Y_RANGE = (num(g["ymin"]), num(g["ymax"]))
        ep.X_TICK_STEP = num(g["xstep"]) or None
        ep.Y_TICK_STEP = num(g["ystep"]) or None
        ep.Y_TITLE = g["y_title"].strip() or None
        ep.LINE_WIDTH_PX = num(g["lw"], 3.0)
        ep.FIG_WIDTH_PX = int(num(g["fig_w"], 960))
        ep.FIG_HEIGHT_PX = int(num(g["fig_h"], 730))
        ep.SQUARE_PLOT = bool(g.get("square", False))
        ep.ORIGIN_LAYOUT = bool(g.get("origin", True))
        ep.EIS_HIDE_INDUCTIVE = bool(g.get("eis_hide", True))
        ep.EIS_FIT = bool(g.get("eis_fit", True))
        ep.EIS_EQUAL_AXES = bool(g.get("eis_equal", True))
        ep.EIS_XMAX = num(g.get("eis_xmax", ""))
        ep.EIS_CIRCUIT = (str(g.get("eis_circuit", "")).strip() or "R(RQ)")
        ep.EIS_WEIGHTING = str(g.get("eis_weight", "")).strip() or "calc-modulus"
        ep.TRANSPARENCY = max(0.0, min(100.0, num(g.get("transp", "0"), 0.0)))
        tf = [x for x in (num(s) for s in str(g.get("tafel", "")).replace(";", ",").split(",")) if x is not None]
        ep.TAFEL_RANGE = (tf[0], tf[1]) if len(tf) >= 2 else None
        # A half-filled box used to produce nothing at all, with no hint why.
        self.tafel_note = (f"Tafel range: only one current ({tf[0]:g}) was given, so no Tafel "
                           f"analysis was done. It needs two, e.g. {tf[0]:g}, {tf[0] * 10:g}"
                           if len(tf) == 1 else None)
        ep.TAFEL_PLOT = bool(g.get("tafel_plot", True))
        ep.REFERENCE_LINES = [x for x in (num(s) for s in
                              str(g.get("reflines", "")).replace(";", ",").split(",")) if x is not None]
        lp = g.get("legend_pos", "top left")
        xy = [num(s) for s in str(g.get("legend_xy", "")).split(",")]
        ep.LEGEND_POS = (tuple(xy) if lp.startswith("custom") and len(xy) == 2 and None not in xy
                         else ("top left" if lp.startswith("custom") else lp))
        ep.SHOW_PLOT = False
        ep.TO_RHE = True
        return g

    def run(self):
        if not self.files:
            messagebox.showinfo("No files", "Add at least one file first."); return
        try:
            g = self.apply_settings()
        except Exception as e:
            messagebox.showerror("Settings", str(e)); return
        self.log("", clear=True)
        if getattr(self, "tafel_note", None):
            self.log(self.tafel_note + "\n")
        out_dir = os.path.dirname(self.files[0]["path"])
        self.out_dir = out_dir
        unit = ep.CURRENT_UNIT_ON_PLOT + (" cm-2" if ep.CURRENT_DENSITY else "")
        images = []
        for kind in ("LSV", "CV", "EIS"):
            group = [d for d in self.files if d["kind"] == kind]
            if not group:
                continue
            ep.MODE = kind.lower()
            ep.X_TITLE = (g["x_title_lsv"] if kind == "LSV" else g["x_title_cv"]).strip() or None
            if kind == "EIS":                 # EIS has its own axes: Z' and -Z'' in ohm
                ep.X_TITLE = ep.Y_TITLE = None
                ep.X_RANGE = ep.Y_RANGE = (None, None)
                ep.X_TICK_STEP = ep.Y_TICK_STEP = None
            traces = []
            try:
                for d in group:
                    ep.BASELINE = BASELINES[g["baseline"]] if (kind == "LSV" and d["baseline"]) else None
                    traces += ep.process(d["f"], d["legend"])
                ep.align_her(traces)          # HER baseline (LSV) and removal of trimmed points (LSV and CV)
                if g["export"]:
                    for d in group:
                        tr = [t for t in traces if t["f"] is d["f"]]
                        if tr:
                            ep.export(tr)
                            self.log(f"saved {os.path.basename(os.path.splitext(d['path'])[0])}_processed file")
                for t in traces:
                    self.log(f"\n{t['name']}" + (f"   [{t['note']}]" if t["note"] else ""))
                    if kind == "LSV":
                        neg = t["y"][-1] < 0
                        for j in ep.REPORT_CURRENTS:
                            for line in ep.report_lines(t, -abs(j) if neg else j, unit):
                                self.log(line)
                        t["tafel"] = ep.tafel(t)
                        for line in ep.tafel_lines(t, unit, t["tafel"]):
                            self.log(line)
                    elif kind == "EIS":
                        for line in ep.eis_report(t):
                            self.log(line)
                    else:
                        self.log(f"   plotted {len(t['x'])} points")
                if kind == "EIS" and any(t.get("fit") for t in traces):
                    self.log("   Tip: Rs from EIS can be used in Current > Rs (ohm) for iR correction of the LSV curves.")
                ep.OUTPUT_PNG = os.path.join(out_dir, f"plot_{kind}.png")
                fig = ep.draw(traces, keep_open=True)
                self.log(f"\nsaved figure {ep.OUTPUT_PNG}")
                images.append((ep.OUTPUT_PNG, fig, traces, kind))
                if kind == "LSV" and ep.TAFEL_PLOT and ep.TAFEL_RANGE \
                        and any(isinstance(t.get("tafel"), dict) for t in traces):
                    tp = os.path.join(out_dir, "plot_Tafel.png")
                    tfig = ep.draw_tafel(traces, tp, keep_open=True)
                    if tfig is not None:
                        self.log(f"saved figure {tp}")
                        images.append((tp, tfig, [], "Tafel"))
            except Exception as e:
                self.log("ERROR: " + str(e)); self.log(traceback.format_exc())
        for p, fig, trs, kind in images:
            self.show_figure(p, fig, trs, kind)

    def show_figure(self, path, fig, traces=(), kind=""):
        """Interactive plot window: the legend can be dragged with the mouse, then saved.
        EIS: click a point to remove it (outliers); the fit is redone at once."""
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        eis = kind == "EIS"
        w = tk.Toplevel(self)
        w.title(os.path.basename(path) + ("  -  click a point to remove it, drag the legend, then Save" if eis
                                          else "  -  drag the legend, then Save"))
        canvas = FigureCanvasTkAgg(fig, master=w)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        leg = fig.axes[0].get_legend()
        if leg is not None:
            leg.set_draggable(True)
        bar = ttk.Frame(w); bar.pack(fill="x", pady=4)
        status = ttk.Label(bar, text=("Click a point to remove it. " if eis else "")
                           + ("Drag the legend anywhere on the plot." if leg is not None else ""))
        history = []

        def refresh_trace(t):
            new = ep.process_eis(t["f"], t["name"])[0]
            for k in ("x", "y", "idx", "fit", "note"):
                t[k] = new[k]
            t["artist"].set_data(t["x"], t["y"])
            ft = t.get("fit")
            t["fit_artist"].set_data(ft["x"] if ft else [], ft["y"] if ft else [])

        def show_fit():
            msg = []
            for t in traces:
                ft = t.get("fit")
                n = len(t["f"].get("exclude") or ())
                # whatever resistances the circuit actually has, so the line stays
                # correct for a circuit that has no R2 to call a charge transfer
                res = ", ".join(f"{nm} = {v:.3f}" for nm, v in
                                zip(ft["labels"], ft["p"]) if nm[0] == "R") if ft else ""
                msg.append(f"{t['name']}: {n} removed"
                           + (f", {res} ohm" if res else "")
                           + (f", chi2 = {ft['chi2']:.2e}" if ft else ""))
            status.config(text="   |   ".join(msg))
            canvas.draw_idle()

        def on_pick(ev):
            t = next((t for t in traces if t.get("artist") is ev.artist), None)
            if t is None or not len(ev.ind):
                return
            j = int(ev.ind[0])
            orig = int(t["idx"][j])
            t["f"].setdefault("exclude", set()).add(orig)
            history.append((t, orig))
            refresh_trace(t); show_fit()

        def undo():
            if history:
                t, orig = history.pop()
                t["f"].get("exclude", set()).discard(orig)
                refresh_trace(t); show_fit()

        def restore_all():
            for t in traces:
                t["f"]["exclude"] = set()
                refresh_trace(t)
            history.clear(); show_fit()

        if eis:
            for t in traces:
                if t.get("artist") is not None:
                    t["artist"].set_picker(True)
                    t["artist"].set_pickradius(6)
            fig.canvas.mpl_connect("pick_event", on_pick)

        def save():
            corner = ep.legend_corner(fig)
            fig.savefig(path, dpi=300, facecolor="white")
            if eis:
                for t in traces:
                    if self.v["export"].get():
                        ep.export([t])
                    self.log(f"\n{t['name']}   [{t['note']}]")
                    for line in ep.eis_report(t):
                        self.log(line)
            if corner:
                self.v["legend_pos"].set("custom (dragged)")
                self.v["legend_xy"].set(f"{corner[0]},{corner[1]}")
                self.cfg.update({k: v.get() for k, v in self.v.items()})
                try:
                    with open(CONFIG, "w") as fh:
                        json.dump(self.cfg, fh, indent=1)
                except Exception:
                    pass
            status.config(text="Saved. This legend position is now used for new plots too.")
            self.log(f"saved figure {path} (legend at {corner})")

        def close():
            import matplotlib.pyplot as plt
            plt.close(fig); w.destroy()
        ttk.Button(bar, text="Save PNG" + (" and data" if eis else ""), command=save).pack(side="left", padx=6)
        if eis:
            ttk.Button(bar, text="Undo", command=undo).pack(side="left", padx=(0, 6))
            ttk.Button(bar, text="Restore all points", command=restore_all).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Open PNG", command=lambda: self.open_path(path)).pack(side="left")
        status.pack(side="left", padx=10)
        w.protocol("WM_DELETE_WINDOW", close)

    def show_image(self, path):
        w = tk.Toplevel(self); w.title(os.path.basename(path))
        try:
            img = tk.PhotoImage(file=path).subsample(3)
            lab = ttk.Label(w, image=img); lab.image = img; lab.pack()
        except Exception:
            ttk.Label(w, text=path).pack(padx=20, pady=20)
        ttk.Button(w, text="Open full size", command=lambda: self.open_path(path)).pack(pady=6)

    def open_path(self, p):
        try:
            if sys.platform.startswith("win"):
                os.startfile(p)
            elif sys.platform == "darwin":
                os.system(f'open "{p}"')
            else:
                os.system(f'xdg-open "{p}"')
        except Exception as e:
            messagebox.showerror("Open", str(e))

    def open_folder(self):
        p = getattr(self, "out_dir", None) or (os.path.dirname(self.files[0]["path"]) if self.files else None)
        if p:
            self.open_path(p)


if __name__ == "__main__":
    App().mainloop()
