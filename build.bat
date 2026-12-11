@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================
echo  PLEX CATALOG - PyInstaller Build Script
echo ============================================
echo.

:: --- Pick the newest PLEX CATALOG_v*-W.py (or the one given on the command line) ---
:: "nopause" (first or second) skips the pause at the end.
set "chosen_script=%~1"
set "nopause="
if /i "%~1"=="nopause" set "chosen_script=" & set "nopause=1"
if /i "%~2"=="nopause" set "nopause=1"
if not defined chosen_script (
    for /f "delims=" %%f in ('dir /b /o:d "PLEX CATALOG_v*-W.py"') do set "chosen_script=%%f"
)
if not defined chosen_script echo ERROR: No PLEX CATALOG_v*-W.py script found.& pause& exit /b 1
for /f "delims=" %%i in ("!chosen_script!") do set "base_name=%%~ni"

echo Script: !chosen_script!
echo EXE:    dist\!base_name!.exe and dist\PLEX-CATALOG.exe
echo.

:: --- Stop a running copy so the EXE can be replaced ---
taskkill /f /im "!base_name!.exe" >nul 2>&1
taskkill /f /im "PLEX-CATALOG.exe" >nul 2>&1

echo [1/3] Checking packages...
python -m pip install --quiet pyinstaller customtkinter requests reportlab Pillow
if errorlevel 1 echo ERROR: pip install failed. Make sure Python is on PATH.& pause& exit /b 1

echo [2/3] Cleaning old build files...
if exist "build" rmdir /s /q "build"

echo [3/3] Running PyInstaller...
python -m PyInstaller --noconfirm --clean ^
    --onefile ^
    --windowed ^
    --name "!base_name!" ^
    --icon "ARTWORK\PLEX Catalog Icon (v2).ico" ^
    --add-data "ARTWORK\PLEX Catalog Icon (v2).ico;." ^
    --add-data "ARTWORK\PLEX Catalog Icon (v2).png;." ^
    --add-data "ARTWORK\cup-of-coffee.png;." ^
    --add-data "ARTWORK\film strip cat 04.jpg;." ^
    --collect-data customtkinter ^
    "!chosen_script!"
if errorlevel 1 echo.& echo ERROR: PyInstaller build failed. See the output above.& pause& exit /b 1

:: The version-numbered EXE, and the same EXE under the name that never changes
:: (for shortcuts): PLEX-CATALOG.exe is always the latest build.
copy /y "dist\!base_name!.exe" "dist\PLEX-CATALOG.exe" >nul
if errorlevel 1 echo ERROR: couldn't copy to dist\PLEX-CATALOG.exe. Is it still open?& pause& exit /b 1
:: Older versions' EXEs aren't kept: their scripts can build them again.
for %%f in ("dist\PLEX CATALOG_v*-W.exe") do if /i not "%%~nxf"=="!base_name!.exe" del /q "dist\%%~nxf" && echo   Removed old EXE: %%~nxf

echo.
echo Build complete: dist\PLEX-CATALOG.exe  (always the latest build)
echo                 dist\!base_name!.exe
echo The catalog's letter tiles need Book Antiqua, Palatino Linotype or Times New Roman (installed in Windows).
echo ============================================
if not defined nopause pause
