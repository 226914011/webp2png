@echo off
setlocal EnableExtensions

set "SCRIPT_DIR=%~dp0"
set "SCRIPT=%SCRIPT_DIR%webp_to_png_batch.py"

rem Positional arguments (all optional):
rem   1: input folder (default: "img" next to this launcher)
rem   2: output folder, "outdir", or empty for in-place conversion
rem   3: workers (0 = CPU count)
rem   4: keep (keep / 1 / true keeps original WebP files)
rem   5: progress interval in seconds
rem   6+: extra arguments forwarded to webp_to_png_batch.py
rem
rem Environment variable NO_PAUSE=1 skips the final pause.

set "INPUT_DIR=%~1"
set "OUTPUT_ARG=%~2"
set "WORKERS=%~3"
set "KEEP_INPUT=%~4"
set "PROGRESS_INTERVAL=%~5"
set "DEFAULT_INPUT="

if not defined INPUT_DIR (
    set "INPUT_DIR=%SCRIPT_DIR%img"
    set "DEFAULT_INPUT=1"
)

rem Collect arguments after the 5 documented ones so flags such as
rem --overwrite, --dry-run or --optimize can still be passed through.
rem Note: %* is not affected by SHIFT, so walk the positional parameters.
set "EXTRA_ARGS="
:collect_extra
if "%~6"=="" goto :extra_collected
set "EXTRA_ARGS=%EXTRA_ARGS% %6"
shift
goto :collect_extra
:extra_collected

rem Prefer the Windows Python launcher, fall back to python on PATH.
set "PY_CMD=py -3"
where py >nul 2>nul
if errorlevel 1 set "PY_CMD=python"

rem Validate workers as a non-negative integer.
set "WORKERS_ARG="
if defined WORKERS (
    set "NON_DIGIT="
    for /f "delims=0123456789" %%A in ("%WORKERS%") do set "NON_DIGIT=1"
    if not defined NON_DIGIT set "WORKERS_ARG=--workers %WORKERS%"
    if defined NON_DIGIT echo Warning: ignoring invalid workers value "%WORKERS%".
)

set "KEEP_ARG="
if /I "%KEEP_INPUT%"=="keep" set "KEEP_ARG=--keep"
if /I "%KEEP_INPUT%"=="1" set "KEEP_ARG=--keep"
if /I "%KEEP_INPUT%"=="true" set "KEEP_ARG=--keep"

set "PROGRESS_ARG="
if defined PROGRESS_INTERVAL set "PROGRESS_ARG=--progress-interval %PROGRESS_INTERVAL%"

rem Resolve output mode.
set "OUTPUT_FLAG="
set "OUTPUT_VALUE="
if /I "%OUTPUT_ARG%"=="outdir" (
    set "OUTPUT_FLAG=--outdir"
) else if defined OUTPUT_ARG (
    set "OUTPUT_FLAG=-o"
    set "OUTPUT_VALUE=%OUTPUT_ARG%"
)

if defined DEFAULT_INPUT if not exist "%INPUT_DIR%" mkdir "%INPUT_DIR%"

echo Input folder: "%INPUT_DIR%"
if defined OUTPUT_FLAG (
    if "%OUTPUT_FLAG%"=="--outdir" echo Output mode: outdir ^(sibling _output folder^)
    if defined OUTPUT_VALUE echo Output folder: "%OUTPUT_VALUE%"
) else (
    echo Output mode: in-place
)
if defined WORKERS_ARG echo Workers: %WORKERS%
if defined KEEP_ARG (
    echo Keep originals after success: enabled
) else (
    echo Keep originals after success: disabled ^(removed only after a fully successful run^)
)
if defined PROGRESS_INTERVAL echo Progress update interval: %PROGRESS_INTERVAL%s
echo.
echo Converting .webp files recursively...
echo.

if defined OUTPUT_VALUE (
    %PY_CMD% "%SCRIPT%" "%INPUT_DIR%" -r %OUTPUT_FLAG% "%OUTPUT_VALUE%" %WORKERS_ARG% %KEEP_ARG% %PROGRESS_ARG% %EXTRA_ARGS%
) else (
    %PY_CMD% "%SCRIPT%" "%INPUT_DIR%" -r %OUTPUT_FLAG% %WORKERS_ARG% %KEEP_ARG% %PROGRESS_ARG% %EXTRA_ARGS%
)
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if %EXIT_CODE% EQU 0 (
    echo Done.
) else (
    echo Finished with exit code %EXIT_CODE%.
)
if not "%NO_PAUSE%"=="1" pause
exit /b %EXIT_CODE%
