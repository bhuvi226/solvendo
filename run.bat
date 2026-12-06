@echo off
setlocal
if "%~3"=="" (
    echo Usage: run.bat register_a.csv register_b.csv matches.csv
    exit /b 1
)

set "SCRIPT_DIR=%~dp0"
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "NUMEXPR_NUM_THREADS=1"

where py >nul 2>nul
if not errorlevel 1 (
    py -3 "%SCRIPT_DIR%reconciler.py" "%~1" "%~2" "%~3"
) else (
    python "%SCRIPT_DIR%reconciler.py" "%~1" "%~2" "%~3"
)
if errorlevel 1 exit /b 1

if exist "%SCRIPT_DIR%check_format.py" (
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3 "%SCRIPT_DIR%check_format.py" "%~3"
    ) else (
        python "%SCRIPT_DIR%check_format.py" "%~3"
    )
    if errorlevel 1 exit /b 1
)
exit /b 0
