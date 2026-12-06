**English** | [Bahasa Indonesia](README.md)

# Faa PyVim

Magisk / KernelSU / APatch module for **PyVim v0.2.8**, a terminal-native
modal text editor written in Python.

Python 3.14.7 (arm64) and all dependencies are bundled. You do not need a
separate Python module, and there is no `pip install` at runtime.

The module provides three commands:

```text
pyvim
pynvim
pyvi
```

All three run the same `pyvim.py`. `pynvim` and `pyvi` simply forward their
arguments to `/system/bin/pyvim`.

`vi` and `vim` are intentionally **not** provided, so the ROM's binaries are
left untouched.

## Features

- **Full modal set**: `NORMAL`, `INSERT`, `REPLACE`, `VISUAL`, and
  `VISUAL LINE`.
- **Modal navigation**: `h/j/k/l`, `w/b/e`, `0/^/$`, `G`, and arrow keys.
- **Editing**: `i`, `a`, `I`, `A`, `o`, `O`, `x`, `D`, `C`, and `R`.
- **Visual selection**: `v` (character) and `V` (line), then `y` to copy,
  `d`/`x` to cut, or `c` to cut and enter Insert mode.
- **Registers + clipboard**: `p`/`P` paste the register. On copy, PyVim also
  tries to send the text to the system clipboard through `pyperclip`; if that
  is unavailable, the internal register still works.
- **Bracketed paste**: pasted multiline text does not copy the previous line's
  indentation, and `CRLF`/`CR` are normalized to `LF`.
- **Replace mode**: `R` overwrites characters under the cursor;
  `Backspace` restores the original character, and `Delete`/`Tab`/paste work.
- **Undo/redo**: `u`, `Ctrl+Z`, `Ctrl+Y`.
- **Multiple buffers**: `:bn`, `:bp`, `:ls`, `:buffer N`, `Ctrl+N`, `Ctrl+P`.
- **Search**: `/` forward, `?` backward, then `n`/`N`.
- **Substitute**: `:s/old/new/` and `:%s/old/new/g`.
- **View options**: `:set number`, `:set nonumber`, `:set wrap`,
  `:set nowrap`.
- **Goto line**: `:{number}`.
- **Always save LF**: `CRLF`/`CR` are normalized when writing a file.
- **CLI**: `--clean`, `--cmd`, plus compatibility flags `--noplugin`,
  `--config PATH`, and `-u FILE` (configuration loading is not implemented).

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

The runtime lives in a private `faapyvim` directory using the same pattern as
FaaDL (`/system/lib64/<app>` + private `PYTHONHOME`). Consequences:

- No `/system/bin/python3` symlink is created, so the module does not conflict
  with the `faapython` module if both are installed.
- Runtime files live only at `/system/bin/pyvim-python3.14` and
  `/system/lib64/faapyvim`; there is no bare `python*` interpreter in
  `/system/bin`.
- The bundled runtime is arm64-only. x86_64 devices are not supported by this
  release.

The launcher sets `PYTHONHOME`, `LD_LIBRARY_PATH`, `PYTHONPATH`,
`PYTHONDONTWRITEBYTECODE=1`, and `PYTHONNOUSERSITE=1` before executing the
private interpreter.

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

The installer checks the bundled runtime, PyVim source, and imports, then
reports either `OK: PyVim siap dipakai.` or a clear error.

## Build

From the repository root:

```sh
python zip.py
```

Output:

```text
build/faapyvim-v0.2.8.zip
```

The ZIP contains `module.prop` at its root (not inside a nested folder), and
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

| Package | Version | License | Why |
| --- | --- | --- | --- |
| `prompt_toolkit` | 3.0.53 | BSD-3-Clause | TUI framework, visual mode, bracketed paste |
| `pygments` | 2.21.0 | BSD-2-Clause | Syntax highlighting |
| `wcwidth` | 0.2.14 | MIT | `prompt_toolkit` dependency |
| `pyperclip` | 1.11.0 | BSD-3-Clause | System clipboard sync (optional) |

All dependencies are pure Python. License files and metadata are retained under
`system/etc/pyvim/vendor/*.dist-info/`.

`wcwidth` is pinned to 0.2.14 because newer wheels for the 0.9.x line contain
platform-specific compiled extensions; 0.2.14 is the pure Python release
compatible with `prompt_toolkit`'s `wcwidth>=0.1.4` requirement.

Runtime licensing/attribution is in `system/etc/pyvim/runtime/NOTICE.txt` and
`system/etc/pyvim/runtime/LICENSE-Magisk-Python.txt`.

## Usage

```sh
pyvim                 # empty buffer
pyvim main.py         # open a file
pyvim a.py b.txt      # multiple buffers
pyvim --cmd 'set number' main.py  # run a command before the UI
pynvim main.py        # alias
pyvi main.py          # alias
pyvim --help
pyvim --version
```

### Normal mode

| Key | Action |
| --- | --- |
| `h/j/k/l`, arrows | Move cursor |
| `w/b/e` | Word navigation |
| `0/^/$` | Line start / first non-blank / line end |
| `G` | Last line |
| `i/a/I/A/o/O` | Enter Insert mode |
| `x` | Delete character |
| `D` | Delete to end of line |
| `C` | Delete to end of line, then Insert |
| `R` | Enter Replace mode (Backspace restores the original character) |
| `u`, `Ctrl+Z` | Undo |
| `Ctrl+Y` | Redo |
| `p/P` | Paste register after/before cursor |
| `v/V` | Visual character/line |
| `:` | Command line |
| `/` | Search forward |
| `?` | Search backward |
| `n/N` | Next/previous match |

### Visual mode

| Key | Action |
| --- | --- |
| `y`, `Ctrl+C` | Copy selection to register + system clipboard |
| `d/x` | Cut selection |
| `c` | Cut selection and enter Insert |
| `v` | Toggle visual character ↔ visual line |
| `h/j/k/l`, `w/b/e`, `0/$`, `G` | Extend selection |

### Ex commands

| Command | Action |
| --- | --- |
| `:w`, `:w file` | Write |
| `:q`, `:q!` | Quit / force quit |
| `:wq` | Write and quit |
| `:x` | Write if modified, then quit |
| `:e file` | Open file |
| `:bn`, `:bp` | Next/previous buffer |
| `:ls`, `:buffer N` | List/select buffer |
| `:set number`, `:set nonumber` | Show/hide line numbers |
| `:set wrap`, `:set nowrap` | Enable/disable wrapping |
| `:s/old/new/`, `:%s/old/new/g` | Substitute |
| `:{number}` | Jump to line |
| `:help` | Short help |

## Line endings

On save, PyVim normalizes `CRLF` and `CR` to `LF`, then writes raw UTF-8 bytes
without any OS newline translation. Files opened with CRLF are saved as LF.

## What's new in 0.2.8

This release focuses on bug fixes:

- Replace mode: `Backspace` restores overwritten characters; `Delete`, `Tab`,
  arrow keys, and multiline paste work; `Esc` records the replace session in
  undo history.
- Reverse search: `?` searches backward, and `n`/`N` follow the search
  direction.
- `$` puts the cursor on the last character of the line, so `x` no longer
  joins lines.
- Linewise paste puts the cursor at the start of the pasted block.
- Switching buffers snapshots pending edits before switching.
- `:x` only writes the file when it is modified; `:wq` always writes.
- `Ctrl+C` in Visual mode copies the selection instead of quitting.
- `:s` and `:%s` are now recorded in undo history.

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
| pyperclip | BSD-3-Clause |
| Faa Magisk Python (packaging/wrapper) | MIT |

Full notices are in `system/etc/pyvim/runtime/NOTICE.txt`,
`system/etc/pyvim/runtime/LICENSE-Magisk-Python.txt`, and
`system/etc/pyvim/vendor/*.dist-info/`.

## Notes

- Validated statically and with host Python 3.15.2; on-device execution was not
  possible because no Android device was attached via adb.
- Bundling the runtime adds about 30.5 MB uncompressed to the module; the ZIP
  is about 11.2 MB.
- System clipboard support depends on the clipboard tool available on Android.
  If `pyperclip` fails, the copy still goes to the internal register and
  `p`/`P` still work.
- `/system` is read-only, so the launcher sets `PYTHONDONTWRITEBYTECODE=1`.
- `PYTHONNOUSERSITE=1` prevents user site-packages from overriding the bundled
  dependencies.
- The module does not modify Faa Magisk Python, FaaDL, or any ROM `vi`/`vim`.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `[PyVim] ERROR: interpreter bundled tidak ditemukan` | Reinstall the PyVim ZIP; do not copy files manually. |
| `[PyVim] ERROR: runtime Python bundled tidak lengkap` | Reinstall the ZIP; the runtime tree is partial. |
| `[PyVim] ERROR: dependency bundled ... tidak ditemukan` | Reinstall the ZIP; the vendor tree is incomplete. |
| `pyvim: not found` | Reboot after installing the module; check `ls -l /system/bin/pyvim`. |
| Copy works but the system clipboard is empty | Normal on some devices; use `p`/`P` from the internal register. |
| Editor opens but keys do not work | Use a real terminal/TTY (`adb shell`, terminal emulator, or a root shell). |
| Device is x86_64 | Not supported by this release; the bundled runtime is arm64-only. |
