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
Creates "Echem Plotter" shortcuts on the Desktop and in the Start menu (Windows).
If dist\\Echem Plotter.exe exists (made by "Build EXE.bat") the shortcuts open the .exe,
otherwise they open echem_app.py with pythonw (no black console window).
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ICON = os.path.join(HERE, "echem.ico")
EXE = os.path.join(HERE, "dist", "Echem Plotter.exe")


def ps_quote(s):
    return "'" + s.replace("'", "''") + "'"


def main():
    if not sys.platform.startswith("win"):
        print("This only works on Windows."); return 1
    if os.path.exists(EXE):
        target, args, workdir = EXE, "", os.path.dirname(EXE)
    else:
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        if not os.path.exists(pyw):
            pyw = sys.executable
        target, args, workdir = pyw, '"' + os.path.join(HERE, "echem_app.py") + '"', HERE
    made = []
    for folder in ("Desktop", "Programs"):
        script = (
            f"$dir=[Environment]::GetFolderPath({ps_quote(folder)});"
            "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $dir 'Echem Plotter.lnk'));"
            f"$s.TargetPath={ps_quote(target)};"
            f"$s.Arguments={ps_quote(args)};"
            f"$s.WorkingDirectory={ps_quote(workdir)};"
            f"$s.IconLocation={ps_quote(ICON + ',0')};"
            "$s.Description='LSV and CV plotter';"
            "$s.Save(); Write-Output (Join-Path $dir 'Echem Plotter.lnk')"
        )
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                           capture_output=True, text=True)
        if r.returncode == 0:
            made.append(r.stdout.strip())
        else:
            print("Could not create the", folder, "shortcut:\n", r.stderr)
    for m in made:
        print("Shortcut created:", m)
    print("\nOpens:", target, args)
    return 0 if made else 1


if __name__ == "__main__":
    sys.exit(main())
