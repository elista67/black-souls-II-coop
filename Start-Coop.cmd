@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
if defined BS2_COOP_PYTHON (
  "%BS2_COOP_PYTHON%" launcher.py --console
  goto done
)
where py.exe >nul 2>nul
if not errorlevel 1 (
  py -3 launcher.py --console
  goto done
)
for /f "delims=" %%P in ('where python.exe 2^>nul') do (
  echo %%P | findstr /i /c:"\WindowsApps\" >nul
  if errorlevel 1 (
    "%%P" launcher.py --console
    goto done
  )
)
echo Python not found. Install Python and run this file again.
pause
exit /b 1
:done
set "rc=%ERRORLEVEL%"
pause
exit /b %rc%
