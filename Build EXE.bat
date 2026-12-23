@echo off
cd /d "%~dp0"
echo Building "Echem Plotter.exe" - this takes a few minutes...
echo.
python -c "import glob,os,shutil,sys; ok=lambda n: 'VERSION = ' in open(n,encoding='utf-8',errors='ignore').read() and '2026-12-23' in open(n,encoding='utf-8',errors='ignore').read(); f=[n for n in glob.glob('echem_plotter*.py') if ok(n)]; f or sys.exit('ERROR: the new echem_plotter.py (2026-12-23) is not in this folder. Copy it here from the latest EchemPlotter.zip.'); n='echem_plotter.py' if 'echem_plotter.py' in f else f[0]; (n!='echem_plotter.py') and shutil.copyfile(n,'echem_plotter.py'); [os.remove(o) for o in glob.glob('echem_plotter?*.py')]; print('Using echem_plotter.py version 2026-12-23')"
if errorlevel 1 (
  pause
  exit /b 1
)
python -c "import os,sys; os.path.exists('eis_circuits.py') or sys.exit('ERROR: eis_circuits.py is missing from this folder. Copy it here from the latest EchemPlotter.zip, next to echem_plotter.py.'); print('Found eis_circuits.py')"
if errorlevel 1 (
  pause
  exit /b 1
)
if exist build rmdir /s /q build
python -c "import PyInstaller" 2>nul
if errorlevel 1 (
  echo Step 1/2: downloading PyInstaller. If the internet is slow this can take a while...
  python -m pip install --user --default-timeout=300 --retries 10 pyinstaller
  python -c "import PyInstaller" 2>nul
  if errorlevel 1 (
    echo.
    echo Could not download PyInstaller - the connection to the Python server is too slow or blocked.
    echo Try again later, or on another network or with a VPN.
    pause
    exit /b 1
  )
) else (
  echo Step 1/2: PyInstaller is already installed.
)
echo.
echo Step 2/2: building the exe...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "Echem Plotter" --icon echem.ico ^
  --add-data "echem.ico;." --hidden-import echem_plotter --hidden-import eis_circuits --hidden-import matplotlib.backends.backend_tkagg ^
  --exclude-module scipy --exclude-module pandas --exclude-module IPython --exclude-module PyQt5 ^
  --exclude-module PySide2 --exclude-module notebook --exclude-module jupyter --exclude-module sklearn ^
  --exclude-module tornado --exclude-module sympy --exclude-module numba --exclude-module dask ^
  --exclude-module bokeh --exclude-module sphinx --exclude-module astropy --exclude-module skimage ^
  echem_app.py
if not exist "dist\Echem Plotter.exe" (
  echo.
  echo Build failed. Send a photo of the messages above.
  pause
  exit /b 1
)
echo.
echo Done: dist\Echem Plotter.exe
python make_shortcut.py
pause
