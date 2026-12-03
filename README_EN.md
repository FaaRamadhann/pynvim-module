**English** | [Bahasa Indonesia](README.md)

# Faa PyVim

Magisk / KernelSU / APatch module for **PyVim**, a terminal-native modal text
editor written in Python.

The module provides three system commands:

```text
pyvim
pynvim
pyvi
```

All three run the same `pyvim.py`. The source does not branch on `sys.argv[0]`,
so `pynvim` and `pyvi` are behavior-preserving delegates to `/system/bin/pyvim`.

`vi` and `vim` are intentionally **not** provided, so the ROM's own binaries are
left untouched.

## Bundled Python runtime

Python is included in this module. You do **not** need to install
[`FaaRamadhann/Magisk-Python`](https://github.com/FaaRamadhann/Magisk-Python)
first.

```text
Python 3.14.7 (CPython, arm64-v8a / AArch64)
  interpreter : /system/bin/pyvim-python3.14
  PYTHONHOME  : /system/lib64/faapyvim
                ├─ libpython3.14.so
                ├─ libssl_python.so, libcrypto_python.so, libsqlite3_python.so
                └─ lib/python3.14/  (stdlib + lib-dynload)
```

The runtime is kept in a private `faapyvim` directory using the same pattern as
FaaDL (`/system/lib64/<app>` + private `PYTHONHOME`). Consequences:

- No `/system/bin/python3` symlink is created, so the module does not conflict
  with the `faapython` module if both are installed.
- Nothing outside `/system/lib64/faapyvim` is modified.
- The bundled runtime is arm64-only. x86_64 devices are not supported by this
  release.

The launcher sets `PYTHONHOME`, `LD_LIBRARY_PATH`, `PYTHONPATH`,
`PYTHONDONTWRITEBYTECODE=1`, and `PYTHONNOUSERSITE=1` before executing the
private interpreter. No `pip install` happens at runtime.

If the bundled interpreter or stdlib is missing, the launcher exits with code
`127` and prints:

```text
[PyVim] ERROR: interpreter bundled tidak ditemukan: /system/bin/pyvim-python3.14
[PyVim] Reinstall modul Faa PyVim.
```

## Install

1. Install `faapyvim` from the ZIP in the Magisk / KernelSU / APatch app.
2. Reboot so `/system/bin` and `/system/lib64` mounts are active.
3. Run `pyvim --version`.

The installer checks the bundled runtime and PyVim imports, then reports either
`OK: PyVim siap dipakai.` or a clear error.

## Build

From the repository root:

```sh
python zip.py
```

Output:

```text
build/faapyvim-v0.2.3.zip
```

The ZIP contains `module.prop` at its root, not inside a nested folder, and
`system/bin/*` plus the interpreter are stored with executable permission.

Useful variants:

```sh
python zip.py --no-version          # build/faapyvim.zip
python zip.py -o test.zip           # build/test.zip
```

`zip.py` validates before writing:

- all required files and runtime directories exist;
- the bundled interpreter is an AArch64 ELF (`e_machine=183`);
- vendored dependency versions match `requirements-vendor.txt`;
- no `__pycache__` is included;
- no bare `python*` interpreter is installed into `/system/bin`;
- libraries only exist under `system/lib64/faapyvim/`;
- shell scripts use LF, not CRLF;
- ZIP entry names use `/`, not `\`;
- `module.prop` is at the ZIP root;
- launchers and the interpreter retain executable bits.

## Vendored dependencies

| Package | Version | Why |
| --- | --- | --- |
| `prompt_toolkit` | 3.0.53 | TUI framework used by PyVim |
| `pygments` | 2.21.0 | Syntax highlighting |
| `wcwidth` | 0.2.14 | `prompt_toolkit` dependency (pure Python) |

All three are pure Python. Their license files and metadata are retained under
`system/etc/pyvim/vendor/*.dist-info/` so the module ships the required
attribution. `wcwidth` is pinned to 0.2.14 because newer wheels for the 0.9.x
line contain platform-specific compiled extensions; 0.2.14 is the pure Python
release compatible with `prompt_toolkit`'s `wcwidth>=0.1.4` requirement.

Runtime licensing/attribution is in `system/etc/pyvim/runtime/NOTICE.txt` and
`system/etc/pyvim/runtime/LICENSE-Magisk-Python.txt`.

## Usage

```sh
pyvim                 # empty buffer
pyvim main.py         # open a file
pyvim a.py b.txt      # multiple buffers
pynvim main.py        # alias
pyvi main.py          # alias
pyvim --help
pyvim --version
```

Inside PyVim:

- `i`, `a`, `o`, `O` enter Insert mode
- `h/j/k/l` move
- `:w`, `:q`, `:wq`, `:q!` write/quit
- `:e FILE`, `:bn`, `:bp`, `:ls`, `:buffer N`
- `:set number`, `:set wrap`, `:%s/old/new/g`
- `/` search, `n`/`N` next/previous match

## Paths

| Path | Purpose |
| --- | --- |
| `/system/bin/pyvim` | main launcher |
| `/system/bin/pynvim` | alias |
| `/system/bin/pyvi` | alias |
| `/system/bin/pyvim-python3.14` | bundled CPython interpreter (arm64) |
| `/system/lib64/faapyvim/` | bundled `PYTHONHOME` (stdlib + shared libs) |
| `/system/etc/pyvim/launcher.py` | runtime validation + bootstrap |
| `/system/etc/pyvim/pyvim.py` | PyVim source (version aligned to module) |
| `/system/etc/pyvim/vendor/` | bundled pure-Python dependencies |

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `[PyVim] ERROR: interpreter bundled tidak ditemukan` | Reinstall the PyVim ZIP; do not copy files manually. |
| `[PyVim] ERROR: runtime Python bundled tidak lengkap` | Reinstall the ZIP; the runtime tree is partial. |
| `[PyVim] ERROR: dependency bundled ... tidak ditemukan` | Reinstall the ZIP; the vendor tree is incomplete. |
| `pyvim: not found` | Reboot after installing the module; check `ls -l /system/bin/pyvim`. |
| Editor opens but keys do not work | Use a real terminal/TTY (`adb shell`, terminal emulator, or a root shell). |
| Device is x86_64 | Not supported by this release; the bundled runtime is arm64-only. |

## Line endings

On save, PyVim normalizes `CRLF` and `CR` to `LF`, then writes raw UTF-8 bytes
without any OS newline translation. Files opened with CRLF are saved as LF.

## License

Faa PyVim code is licensed under the **GNU General Public License v3.0 or
later (GPL-3.0-or-later)**. The full text is in [`LICENSE`](LICENSE).

Third-party components keep their own licenses:

| Component | License |
| --- | --- |
| CPython 3.14.7 | PSF License |
| prompt_toolkit | BSD-3-Clause |
| Pygments | BSD-2-Clause |
| wcwidth | MIT |
| Faa Magisk Python (packaging/wrapper) | MIT |

Full notices are in `system/etc/pyvim/runtime/NOTICE.txt`,
`system/etc/pyvim/runtime/LICENSE-Magisk-Python.txt`, and
`system/etc/pyvim/vendor/*.dist-info/`.

## Notes

- Validated statically and with host Python 3.15.2; on-device execution was not
  possible because no Android device was attached via adb.
- Bundling the runtime adds about 30.5 MB uncompressed to the module.
- `/system` is read-only, so the launcher sets `PYTHONDONTWRITEBYTECODE=1`.
- `PYTHONNOUSERSITE=1` prevents user site-packages from overriding the bundled
  dependencies.
- The module does not modify Faa Magisk Python, FaaDL, or any ROM `vi`/`vim`.
