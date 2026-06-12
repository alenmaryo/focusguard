# Project Structure

This repository was reorganized to separate source code, runnable scripts, configuration, generated files, and archived legacy work.

```text
project-root/
├── README.md
├── requirements.txt
├── .gitignore
├── PROJECT_STRUCTURE.md
├── CLEANUP_LOG.md
├── src/
│   └── focusguard/
│       ├── __init__.py
│       └── app.py
├── scripts/
│   ├── run_focusguard.bat
│   └── build_focusguard_exe.bat
├── configs/
│   ├── focusguard_config.json
│   └── FocusGuard.spec
├── outputs/
│   ├── builds/
│   ├── figures/
│   ├── logs/
│   ├── model_results/
│   └── tables/
├── reports/
├── tests/
└── archive/
    ├── configs/
    ├── docs/
    ├── experiments/
    └── old_versions/
```

## Rationale

- `src/focusguard/app.py` is the active application entrypoint.
- `scripts/` keeps user-facing launch and build commands separate from app code.
- `configs/` keeps editable settings and build configuration visible but out of the root.
- `outputs/` contains generated artifacts that can be rebuilt or regenerated.
- `archive/` preserves older scripts, duplicate versions, and legacy docs so nothing important is lost during cleanup.
