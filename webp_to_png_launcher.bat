@echo off
setlocal EnableExtensions

rem Windows launcher for webp_to_png_batch.py.
rem
rem Positional arguments (all optional):
rem   1: input folder (default: "img" next to this launcher, created if missing)
rem   2: output folder, "outdir", or empty for in-place conversion
rem   3: workers (0 = up to 8 workers, never more than the CPU count)
rem   4: cleanup mode (case-insensitive):
rem        empty (default), delete, delete-originals
rem            no cleanup flag is passed; Python deletes converted originals
rem            after a fully successful run
rem        keep, 1, true
rem            pass --keep; original .webp files are kept
rem        cleanup
rem            pass --cleanup-converted; converted originals are removed even
rem            when other files failed
rem        anything else
rem            print a warning and pass --keep so originals are kept
rem   5: progress interval in seconds
rem   6+: extra arguments forwarded to webp_to_png_batch.py
rem
rem Environment variables:
rem   NO_PAUSE=1         skips the final pause
rem   WEBP2PNG_PYTHON    full path to a python.exe to use instead of py/python
rem Run with -h or --help to print a short usage summary.

set "SCRIPT_DIR=%~dp0"
set "SCRIPT=%SCRIPT_DIR%webp_to_png_batch.py"

if /I "%~1"=="-h" goto :show_help
if /I "%~1"=="--help" goto :show_help
if "%~1"=="/?" goto :show_help

set "INPUT_DIR=%~1"
set "OUTPUT_ARG=%~2"
set "WORKERS=%~3"
set "CLEANUP_INPUT=%~4"
set "PROGRESS_INTERVAL=%~5"
set "DEFAULT_INPUT="

if defined INPUT_DIR goto :input_ready
set "INPUT_DIR=%SCRIPT_DIR%img"
set "DEFAULT_INPUT=1"
:input_ready

rem Collect arguments after the 5 documented ones so flags such as
rem --overwrite, --dry-run or --optimize can still be passed through.
rem Note: %* is not affected by SHIFT, so walk the positional parameters.
rem %6 is used (not %~6) so embedded quotes and spaces survive forwarding.
rem The unquoted SET form is intentional: an extra argument that contains
rem "&" arrives already wrapped in quotes from the caller, and keeping those
rem quotes visible to the parser protects the "&" from being treated as a
rem command separator. Wrapping the whole value in extra quotes would turn
rem the embedded quotes into closers and break such arguments.
set "EXTRA_ARGS="
:collect_extra
if "%~6"=="" goto :extra_collected
set EXTRA_ARGS=%EXTRA_ARGS% %6
shift
goto :collect_extra
:extra_collected

rem Choose the Python interpreter. WEBP2PNG_PYTHON may point to a specific
rem python.exe (for example a virtual environment); otherwise prefer the
rem Windows py launcher and fall back to python on PATH.
set "PY_EXE="
set "PY_ARGS="
if defined WEBP2PNG_PYTHON goto :python_override
where py >nul 2>nul
if not errorlevel 1 goto :python_py
set "PY_EXE=python"
goto :python_done
:python_py
set "PY_EXE=py"
set "PY_ARGS=-3"
goto :python_done
:python_override
set "PY_EXE=%WEBP2PNG_PYTHON:"=%"
:python_done

rem Validate workers as a non-negative integer.
set "WORKERS_ARG="
if not defined WORKERS goto :workers_done
set "NON_DIGIT="
for /f "delims=0123456789" %%A in ("%WORKERS%") do set "NON_DIGIT=1"
if defined NON_DIGIT goto :workers_invalid
set "WORKERS_ARG=--workers %WORKERS%"
goto :workers_done
:workers_invalid
echo Warning: ignoring invalid workers value "%WORKERS%".
:workers_done

rem Resolve the cleanup mode. Deleting converted originals after a fully
rem successful run is the Python default, so the default/delete modes pass no
rem cleanup flag. Keeping originals (including unknown modes, as a safety
rem net) must pass --keep explicitly.
set "CLEANUP_ARG="
set "CLEANUP_MODE_TEXT=Delete converted originals after a fully successful run (default)"
if not defined CLEANUP_INPUT goto :cleanup_done
if /I "%CLEANUP_INPUT%"=="delete" goto :cleanup_done
if /I "%CLEANUP_INPUT%"=="delete-originals" goto :cleanup_done
if /I "%CLEANUP_INPUT%"=="keep" goto :cleanup_keep
if /I "%CLEANUP_INPUT%"=="1" goto :cleanup_keep
if /I "%CLEANUP_INPUT%"=="true" goto :cleanup_keep
if /I "%CLEANUP_INPUT%"=="cleanup" goto :cleanup_all
echo Warning: unknown cleanup mode "%CLEANUP_INPUT%"; original WebP files will be kept.
set "CLEANUP_ARG=--keep"
set "CLEANUP_MODE_TEXT=Keep originals (unrecognized cleanup mode ignored)"
goto :cleanup_done
:cleanup_keep
set "CLEANUP_ARG=--keep"
set "CLEANUP_MODE_TEXT=Keep originals"
goto :cleanup_done
:cleanup_all
set "CLEANUP_ARG=--cleanup-converted"
set "CLEANUP_MODE_TEXT=Delete converted originals even when other files fail"
:cleanup_done

set "PROGRESS_ARG="
if defined PROGRESS_INTERVAL set "PROGRESS_ARG=--progress-interval %PROGRESS_INTERVAL%"

rem Resolve output mode: "outdir", an explicit folder, or in-place.
set "OUTPUT_FLAG="
set "OUTPUT_VALUE="
if /I "%OUTPUT_ARG%"=="outdir" goto :output_outdir
if not defined OUTPUT_ARG goto :output_done
set "OUTPUT_FLAG=-o"
set "OUTPUT_VALUE=%OUTPUT_ARG%"
goto :output_done
:output_outdir
set "OUTPUT_FLAG=--outdir"
:output_done

if defined DEFAULT_INPUT if not exist "%INPUT_DIR%" mkdir "%INPUT_DIR%"

echo Python: "%PY_EXE%" %PY_ARGS%
echo Input folder: "%INPUT_DIR%"
if defined OUTPUT_FLAG goto :echo_output
echo Output mode: in-place
goto :echo_output_done
:echo_output
if "%OUTPUT_FLAG%"=="--outdir" echo Output mode: outdir ^(sibling _output folder^)
if "%OUTPUT_FLAG%"=="-o" echo Output mode: custom folder
if defined OUTPUT_VALUE echo Output folder: "%OUTPUT_VALUE%"
:echo_output_done
if defined WORKERS_ARG echo Workers: %WORKERS%
echo Cleanup mode: %CLEANUP_MODE_TEXT%
if defined PROGRESS_INTERVAL echo Progress update interval: %PROGRESS_INTERVAL%s
echo.
echo Converting .webp files recursively...
echo.

if not defined OUTPUT_VALUE goto :run_inplace
"%PY_EXE%" %PY_ARGS% "%SCRIPT%" "%INPUT_DIR%" -r %OUTPUT_FLAG% "%OUTPUT_VALUE%" %WORKERS_ARG% %CLEANUP_ARG% %PROGRESS_ARG% %EXTRA_ARGS%
goto :after_run
:run_inplace
"%PY_EXE%" %PY_ARGS% "%SCRIPT%" "%INPUT_DIR%" -r %OUTPUT_FLAG% %WORKERS_ARG% %CLEANUP_ARG% %PROGRESS_ARG% %EXTRA_ARGS%
:after_run
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if %EXIT_CODE% EQU 0 (
    echo Done.
) else (
    echo Finished with exit code %EXIT_CODE%.
)
goto :finish

:show_help
echo Usage:
echo   webp_to_png_launcher.bat [input] [output or outdir] [workers] [cleanup] [interval] [extra args...]
echo.
echo Positional arguments:
echo   1  input folder (default: "img" next to this launcher)
echo   2  output folder, "outdir", or empty for in-place conversion
echo   3  workers (0 = up to 8 workers, never more than the CPU count)
echo   4  cleanup mode (case-insensitive):
echo        empty/delete - delete converted originals after a fully successful run (default)
echo        keep/1/true  - keep original .webp files
echo        cleanup      - delete converted originals even when other files fail
echo        anything else - warning; keep originals
echo   5  progress interval in seconds
echo   6+ extra arguments forwarded to webp_to_png_batch.py
echo.
echo Environment variable NO_PAUSE=1 skips the final pause.
echo Environment variable WEBP2PNG_PYTHON sets the Python interpreter path (python.exe).
echo The launcher exits with the Python script's exit code.
echo.
set "EXIT_CODE=0"

:finish
if not "%NO_PAUSE%"=="1" pause
exit /b %EXIT_CODE%
