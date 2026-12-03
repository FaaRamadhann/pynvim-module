# Faa PyVim

Magisk / KernelSU / APatch module for **PyVim**, a terminal-native modal text
editor written in Python.

The module provides four system commands:

```text
pyvim
pynvim
vi
vim
```

All four run the same `pyvim.py`. The source does not branch on `sys.argv[0]`,
so the aliases are behavior-preserving delegates to `/system/bin/pyvim`.

## Dependency architecture

PyVim does **not** bundle Python. It reuses the Faa Magisk Python runtime:

```text
Faa Magisk Python (id: faapython)
        |
        | provides Python 3.14.7 (arm64)
        v
/system/bin/python3  ->  /system/bin/python3.14
        |
        v
Faa PyVim (id: faapyvim)
        |
        +-- /system/bin/pyvim
        +-- /system/bin/pynvim
        +-- /system/bin/vi
        +-- /system/bin/vim
        +-- /system/etc/pyvim/launcher.py
        +-- /system/etc/pyvim/pyvim.py
        +-- /system/etc/pyvim/vendor/{prompt_toolkit,pygments,wcwidth}
```

No `python3.14`, `libpython3.14.so`, Python stdlib, or `site-packages` is
included in this module. The interpreter comes from
[`FaaRamadhann/Magisk-Python`](https://github.com/FaaRamadhann/Magisk-Python).

If `/system/bin/python3` is missing, the launcher exits with code `127` and
prints:

```text
[PyVim] ERROR: Faa Magisk Python is required.
[PyVim] Install FaaRamadhann/Magisk-Python first, lalu reboot.
```

## Install

Install order matters:

1. Install **Faa Magisk Python** (`faapython`).
2. Reboot so `/system/bin/python3` is mounted.
3. Install **Faa PyVim** (`faapyvim`) from the ZIP.
4. Reboot again.
5. Run `pyvim --help`.

Do not install packages with pip at runtime. The module already vendors its
pure-Python dependencies.

## Build

From the repository root:

```sh
python zip.py
```

Output:

```text
build/faapyvim-v0.1.0.zip
```

The ZIP contains `module.prop` at its root, not inside a nested folder, and
`system/bin/*` is stored with executable permission.

Useful variants:

```sh
python zip.py --no-version          # build/faapyvim.zip
python zip.py -o test.zip           # build/test.zip
```

`zip.py` validates before writing:

- all required files exist;
- vendored dependency versions match `requirements-vendor.txt`;
- no Python interpreter, `libpython`, `system/lib*`, or `site-packages` is
  bundled;
- no binary files (`.so`, `.pyd`, `.dll`, etc.) are in the vendor tree;
- shell scripts use LF, not CRLF;
- ZIP entry names use `/`, not `\`;
- `module.prop` is at the ZIP root;
- launchers retain executable bits.

## Vendored dependencies

| Package | Version | Why |
| --- | --- | --- |
| `prompt_toolkit` | 3.0.53 | TUI framework used by PyVim |
| `pygments` | 2.21.0 | Syntax highlighting |
| `wcwidth` | 0.2.14 | `prompt_toolkit` dependency (pure Python) |

All three are pure Python. Their license files and metadata are retained under
`system/etc/pyvim/vendor/*.dist-info/` so the module ships the required
attribution. `wcwidth` is pinned to 0.2.14 because newer wheels for the
0.9.x line contain platform-specific compiled extensions; 0.2.14 is the pure
Python release compatible with `prompt_toolkit`'s `wcwidth>=0.1.4` requirement.

## Usage

```sh
pyvim                 # empty buffer
pyvim main.py         # open a file
pyvim a.py b.txt      # multiple buffers
pynvim main.py        # alias
vi main.py            # alias
vim main.py           # alias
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
| `/system/bin/vi` | alias |
| `/system/bin/vim` | alias |
| `/system/etc/pyvim/launcher.py` | runtime validation + bootstrap |
| `/system/etc/pyvim/pyvim.py` | unchanged PyVim source |
| `/system/etc/pyvim/vendor/` | bundled pure-Python dependencies |

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `[PyVim] ERROR: Faa Magisk Python is required.` | Install `FaaRamadhann/Magisk-Python`, reboot, then reinstall PyVim. |
| `pyvim: not found` | Reboot after installing the module; check `ls -l /system/bin/pyvim`. |
| `dependency bundled gagal di-import` | Reinstall the PyVim ZIP; the vendor tree is incomplete/corrupted. |
| `vi` or `vim` behaves differently than the ROM's editor | This module intentionally shadows `/system/bin/vi` and `/system/bin/vim`. Remove the module to restore the ROM versions. |
| Editor opens but keys do not work | Use a real terminal/TTY (`adb shell`, terminal emulator, or Termux with root shell). |

## Notes

- Tested statically and with host Python 3.15.2; on-device execution requires an
  arm64 Android device because the current Faa Magisk Python release is arm64.
- `/system` is read-only, so the launcher sets `PYTHONDONTWRITEBYTECODE=1`.
- `PYTHONNOUSERSITE=1` prevents user site-packages from overriding the bundled
  dependencies.
- The module does not modify Faa Magisk Python or FaaDL.
