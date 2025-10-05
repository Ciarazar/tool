@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul

REM ===== Go to this folder =====
pushd "%~dp0"

REM ===== Paths =====
set "VENV_DIR=.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"

REM ===== If venv exists but broken (missing pyvenv.cfg) -> wipe it =====
if exist "%VENV_DIR%" if not exist "%VENV_DIR%\pyvenv.cfg" (
  echo [!] Detected broken venv, removing...
  rmdir /s /q "%VENV_DIR%"
)

REM ===== Find a system Python =====
set "PYEXE="
for /f "delims=" %%I in ('where py 2^>nul') do (set "PYEXE=%%~fI" & goto :FOUND_PY)
for /f "delims=" %%I in ('where python 2^>nul') do (set "PYEXE=%%~fI" & goto :FOUND_PY)
for /f "delims=" %%I in ('where python3 2^>nul') do (set "PYEXE=%%~fI" & goto :FOUND_PY)

echo [!] No Python found. Please install Python 3.9+ (64-bit) from https://www.python.org
goto :END

:FOUND_PY
echo [*] Using Python: %PYEXE%

REM ===== Create venv if missing =====
if not exist "%VENV_PY%" (
  echo [*] Creating virtual environment...
  "%PYEXE%" -m venv "%VENV_DIR%" || goto :ERR_VENV
)

REM ===== Verify venv =====
if not exist "%VENV_PY%" (
  echo [!] venv python not found: %VENV_PY%
  goto :ERR_VENV
)
if not exist "%VENV_DIR%\pyvenv.cfg" (
  echo [!] pyvenv.cfg missing. Recreating venv...
  rmdir /s /q "%VENV_DIR%"
  "%PYEXE%" -m venv "%VENV_DIR%" || goto :ERR_VENV
)

echo [*] Upgrading pip/setuptools/wheel...
"%VENV_PY%" -m pip install --upgrade pip setuptools wheel || goto :ERR_PIP

echo [*] Installing dependencies...
"%VENV_PY%" -m pip install --upgrade PySide6 payload-dumper brotli protobuf enlighten || goto :ERR_PIP

echo [*] Launching FlashToolbox_ULT.py ...
"%VENV_PY%" "FlashToolbox_ULT.py"
set "RC=%ERRORLEVEL%"

echo.
echo [*] App exited with code %RC%
popd
pause
exit /b %RC%

:ERR_VENV
echo [!] Failed to create virtual environment.
popd
pause
exit /b 10

:ERR_PIP
echo [!] Failed to install/upgrade Python packages.
popd
pause
exit /b 20

:END
popd
pause
exit /b 2
