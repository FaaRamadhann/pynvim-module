#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Faa Ramadhan
"""Faa PyVim bootstrap.

Validates the Python runtime and the bundled pure-Python dependencies before
handing control to the bundled pyvim.py.

The shell launcher already checks /system/bin/python3 and the vendor folders.
This bootstrap turns an incompatible/partial runtime into a clear PyVim error
instead of an unrelated traceback or a misleading pip suggestion.
"""

from __future__ import annotations

import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(HERE, "vendor")

# Keep imports deterministic and use the dependencies shipped in this module.
sys.path.insert(0, VENDOR)
sys.path.insert(0, HERE)

if sys.version_info < (3, 10):
    print(
        "[PyVim] ERROR: Python 3.10+ is required.\n"
        "[PyVim] Install Faa Magisk Python (3.14) from "
        "FaaRamadhann/Magisk-Python first.",
        file=sys.stderr,
    )
    raise SystemExit(127)

try:
    import prompt_toolkit  # noqa: F401
    import pygments  # noqa: F401
    import wcwidth  # noqa: F401
except Exception as exc:  # pragma: no cover - device-side diagnostic
    print(
        "[PyVim] ERROR: bundled dependency gagal di-import: "
        f"{type(exc).__name__}: {exc}\n"
        "[PyVim] Reinstall modul Faa PyVim; runtime wajib Faa Magisk Python.",
        file=sys.stderr,
    )
    raise SystemExit(127)

runpy.run_path(os.path.join(HERE, "pyvim.py"), run_name="__main__")
