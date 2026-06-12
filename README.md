# FocusGuard

FocusGuard is a small Windows focus-protection app. It monitors the active window and allowed browser tab titles, then shows an interrupt screen when the active app or browser tab is outside the allowed focus rules.

## Project Structure

- `src/focusguard/` contains the main Python application.
- `configs/` contains runtime and build configuration files.
- `scripts/` contains Windows batch files for running and packaging the app.
- `outputs/` contains generated builds, logs, figures, tables, and model or run results.
- `reports/` is reserved for documents, PDFs, and presentation material.
- `tests/` is reserved for future automated tests.
- `archive/` keeps older versions, experiments, and migrated legacy files without deleting them.

## Install

Use Python on Windows, then install the dependencies:

```powershell
py -m pip install -r requirements.txt
```

The app depends on Windows-specific APIs through `pywin32`, so it is intended to run on Windows.

## Run

From the project root:

```powershell
scripts\run_focusguard.bat
```

Or run the app directly:

```powershell
pyw src\focusguard\app.py
```

## Build EXE

From the project root:

```powershell
scripts\build_focusguard_exe.bat
```

Generated build files are placed under `outputs/builds/`. The packaged executable expects `focusguard_config.json` beside the EXE; the build script copies the active config there.

## Inputs And Outputs

- Main config: `configs/focusguard_config.json`
- Archived older config: `archive/configs/focusguard_config_v2.json`
- Generated EXE/build artifacts: `outputs/builds/`
- Future logs: `outputs/logs/`
- Future reports or presentation documents: `reports/`
