# Cleanup Log

## Files Moved

- `focusguard_v2.py` -> `src/focusguard/app.py`
- `run_focusguard.bat` -> `scripts/run_focusguard.bat`
- `build_focusguard_exe.bat` -> `scripts/build_focusguard_exe.bat`
- `focusguard_config.json` -> `configs/focusguard_config.json`
- `FocusGuard.spec` -> `configs/FocusGuard.spec`
- `build/` -> `outputs/builds/build/`
- `dist/` -> `outputs/builds/dist/`

## Files Archived

- `focusguard_v3.py` -> `archive/old_versions/focusguard_v3.py`
- `focusguard_v3.1.py` -> `archive/experiments/focusguard_v3.1.py`
- `README_FocusGuard_v2.txt` -> `archive/docs/README_FocusGuard_v2.txt`
- `requirements_focusguard.txt` -> `archive/configs/requirements_focusguard.txt`
- `focusguard_config_v2.json` -> `archive/configs/focusguard_config_v2.json`

## Files Created

- `README.md`
- `requirements.txt`
- `.gitignore`
- `PROJECT_STRUCTURE.md`
- `CLEANUP_LOG.md`
- `src/focusguard/__init__.py`
- Empty organizational folders under `outputs/`, `reports/`, and `tests/`

## Path And Import Fixes

- Updated the active app to use `pathlib` for config resolution.
- Source runs now read `configs/focusguard_config.json`.
- Frozen EXE runs still read `focusguard_config.json` beside `FocusGuard.exe`.
- Updated self-exclusion process/file names to include `app.py` and `focusguard.exe`.
- Updated run script to launch `src/focusguard/app.py`.
- Updated build script to use `requirements.txt`, build from `src/focusguard/app.py`, write build artifacts to `outputs/builds/`, and write PyInstaller spec files to `configs/`.
- Updated `configs/FocusGuard.spec` to reference `src/focusguard/app.py`.

## Redundant Or Generated Files

- `build/` and `dist/` were generated PyInstaller artifacts. They were preserved under `outputs/builds/` instead of deleted.
- `focusguard_v3.py` appeared to be another versioned copy and was archived for review.
- `focusguard_v3.1.py` appeared to be a UI experiment/newer version and was archived for review rather than made active.

## Manual Review Still Suggested

- Decide later whether `archive/experiments/focusguard_v3.1.py` should become the active app.
- Confirm the app UI text encoding in an editor, because terminal output displayed mojibake for some Turkish text.
- Add tests if the project grows beyond a single GUI script.

## Validation Results

- Final directory tree was generated successfully with `tree /F`.
- Static syntax validation passed with `py -m py_compile src\focusguard\app.py`.
- The Python compile check initially hit WindowsApps access denied inside the sandbox, then passed when rerun with approval outside the sandbox.
- No automated tests were found under `tests/`.
- Old runtime/build references were checked. Remaining old filenames are documentation/archive references only, not active launcher or build paths.
- `git status --short` could not run because this folder is not currently a Git repository.
- The GUI app was not launched during cleanup to avoid starting the foreground-window monitor during repository maintenance.
