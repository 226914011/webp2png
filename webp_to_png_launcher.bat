@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "INPUT_DIR=%SCRIPT_DIR%img"
set "OUTPUT_DIR="
set "OUTDIR_ARG="
set "WORKERS=%~3"
set "WORKERS_ARG="
set "KEEP_ARG="
set "KEEP_INPUT=%~4"
set "PROGRESS_INTERVAL=%~5"
set "PROGRESS_ARG="

if not "%~1"=="" set "INPUT_DIR=%~1"
if /I "%~2"=="outdir" (
set "OUTDIR_ARG=--outdir"
) else (
if not "%~2"=="" set "OUTPUT_DIR=%~2"
)
if not "%WORKERS%"=="" set "WORKERS_ARG=--workers %WORKERS%"
if /I "%KEEP_INPUT%"=="1" set "KEEP_ARG=--keep"
if /I "%KEEP_INPUT%"=="true" set "KEEP_ARG=--keep"
if /I "%KEEP_INPUT%"=="keep" set "KEEP_ARG=--keep"
if not "%PROGRESS_INTERVAL%"=="" set "PROGRESS_ARG=--progress-interval %PROGRESS_INTERVAL%"

if not exist "%INPUT_DIR%" mkdir "%INPUT_DIR%"

echo Input folder: "%INPUT_DIR%"
if /I "%~2"=="outdir" echo Output mode: outdir (masterFolder_output)
if not "%OUTPUT_DIR%"=="" echo Output folder: "%OUTPUT_DIR%"
if "%OUTPUT_DIR%"=="" if /I not "%~2"=="outdir" echo Output mode: in-place
if not "%WORKERS%"=="" echo Workers: %WORKERS%
if not "%KEEP_ARG%"=="" (
echo Keep originals after success: enabled
) else (
echo Keep originals after success: disabled (default removes originals when no failures)
)
if not "%PROGRESS_INTERVAL%"=="" echo Progress update interval: %PROGRESS_INTERVAL%s
echo.
echo Converting .webp files recursively...
echo.
if not "%OUTPUT_DIR%"=="" (
py -3 "%SCRIPT_DIR%webp_to_png_batch.py" "%INPUT_DIR%" -o "%OUTPUT_DIR%" -r %WORKERS_ARG% %KEEP_ARG% %PROGRESS_ARG%
) else (
py -3 "%SCRIPT_DIR%webp_to_png_batch.py" "%INPUT_DIR%" -r %OUTDIR_ARG% %WORKERS_ARG% %KEEP_ARG% %PROGRESS_ARG%
)

echo.
echo Done.
pause
