#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Faa Ramadhan
"""
PyVim - a single-file, terminal-native modal text editor.

Requirements:
    python -m pip install prompt_toolkit pygments

Run:
    python pyvim.py [FILE ...]
    python pyvim.py --help
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    from prompt_toolkit import Application
    from prompt_toolkit.buffer import Buffer
    from prompt_toolkit.document import Document
    from prompt_toolkit.enums import EditingMode
    from prompt_toolkit.filters import Condition
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import Layout
    from prompt_toolkit.layout.containers import HSplit, Window
    from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
    from prompt_toolkit.layout.margins import NumberedMargin
    from prompt_toolkit.lexers import PygmentsLexer
    from prompt_toolkit.styles import Style
    from prompt_toolkit.widgets import TextArea
except ImportError:
    print(
        "PyVim requires prompt_toolkit.\n"
        "Install dependencies with: python -m pip install prompt_toolkit pygments",
        file=sys.stderr,
    )
    raise SystemExit(2)

APP_NAME = "PyVim"
VERSION = "0.2.3"


@dataclass
class FileBuffer:
    path: Optional[Path]
    text_area: TextArea
    saved_text: str = ""
    name: str = "[No Name]"

    @property
    def modified(self) -> bool:
        return self.text_area.text != self.saved_text


class PyVim:
    def __init__(self, paths: list[str], *, clean: bool = False):
        self.mode = "NORMAL"
        self.message = "PyVim 0.2.3 — :help for commands"
        self.command_buffer = Buffer()
        self.command_visible = False
        self.search_pattern = ""
        self.search_forward = True
        self.clean = clean
        self.buffers: list[FileBuffer] = []
        self.current_index = 0
        self.undo_stacks: dict[int, list[str]] = {}
        self.redo_stacks: dict[int, list[str]] = {}
        self._last_snapshot: dict[int, str] = {}
        self._visual_anchor: Optional[int] = None
        self._visual_kind = "char"
        self._quit = False

        if not paths:
            paths = [""]

        for item in paths:
            self._add_buffer(item)

        self.editor = self.current.text_area
        self._build_ui()

    @property
    def current(self) -> FileBuffer:
        return self.buffers[self.current_index]

    def _add_buffer(self, filename: str) -> None:
        path = Path(filename).expanduser() if filename else None
        text = ""
        name = "[No Name]"
        if path is not None:
            name = str(path)
            try:
                if path.exists():
                    if not path.is_file():
                        raise IsADirectoryError(f"{path} is a directory")
                    text = path.read_text(encoding="utf-8", errors="replace")
                else:
                    text = ""
            except OSError as exc:
                print(f"PyVim: {exc}", file=sys.stderr)
                raise SystemExit(1)

        area = TextArea(
            text=text,
            multiline=True,
            wrap_lines=False,
            line_numbers=True,
            scrollbar=True,
            read_only=True,
            focusable=True,
            search_field=None,
            lexer=self._make_lexer(path),
            style="class:editor",
        )
        entry = FileBuffer(path, area, text, name)
        self.buffers.append(entry)
        key = id(entry)
        self.undo_stacks[key] = []
        self.redo_stacks[key] = []
        self._last_snapshot[key] = text

    @staticmethod
    def _make_lexer(path: Optional[Path]):
        if path is None:
            return None
        try:
            from pygments.lexers import get_lexer_for_filename
            lexer = get_lexer_for_filename(path.name)
            return PygmentsLexer(type(lexer))
        except Exception:
            return None

    def _build_ui(self) -> None:
        self.status_control = FormattedTextControl(self._status_fragments)
        self.message_control = FormattedTextControl(lambda: [("class:message", self.message)])
        self.command_area = TextArea(
            height=1,
            prompt=":",
            multiline=False,
            wrap_lines=False,
            style="class:command",
        )

        self.status_window = Window(content=self.status_control, height=1)
        self.message_window = Window(content=self.message_control, height=1)
        self.command_window = Window(
            content=BufferControl(buffer=self.command_buffer),
            height=1,
            style="class:command",
            dont_extend_height=True,
        )

        self.kb = KeyBindings()
        self._register_bindings()

        self.editor_window = Window(
            content=self.current.text_area.control,
            left_margins=[NumberedMargin()],
            style="class:editor",
            wrap_lines=False,
        )

        body = HSplit([
            self.editor_window,
            self.status_window,
            self.message_window,
            self.command_window,
        ])
        self.layout = Layout(body, focused_element=body.children[0])
        self.style = Style.from_dict({
            "editor": "bg:#101318 #d8dee9",
            "status": "bg:#3b4252 #eceff4 bold",
            "status.mode": "bg:#88c0d0 #101318 bold",
            "status.modified": "#ebcb8b bold",
            "message": "bg:#20242c #a3be8c",
            "command": "bg:#20242c #eceff4",
        })
        self.app = Application(
            layout=self.layout,
            key_bindings=self.kb,
            style=self.style,
            full_screen=True,
            mouse_support=True,
            editing_mode=EditingMode.VI,
        )
        self._set_mode("NORMAL")

    def _status_fragments(self):
        entry = self.current
        doc = entry.text_area.buffer.document
        row = doc.cursor_position_row + 1
        col = doc.cursor_position_col + 1
        total = max(1, len(entry.text_area.text.splitlines()))
        modified = " [+]" if entry.modified else ""
        left = f" {self.mode} "
        middle = f" {entry.name}{modified} "
        right = f" {row}:{col}  {total} lines "
        return [
            ("class:status.mode", left),
            ("class:status", middle),
            ("class:status", " " * max(1, 3)),
            ("class:status", right),
        ]

    def _set_mode(self, mode: str) -> None:
        self.mode = mode
        self.current.text_area.read_only = mode not in ("INSERT", "REPLACE")
        self.layout.focus(self.editor_window)
        self.app.invalidate()

    def _snapshot(self) -> None:
        key = id(self.current)
        now = self.current.text_area.text
        previous = self._last_snapshot.get(key, now)
        if now != previous:
            self.undo_stacks[key].append(previous)
            if len(self.undo_stacks[key]) > 500:
                self.undo_stacks[key].pop(0)
            self.redo_stacks[key].clear()
            self._last_snapshot[key] = now

    def _replace_text(self, value: str) -> None:
        area = self.current.text_area
        area.text = value
        self._last_snapshot[id(self.current)] = value
        area.buffer.cursor_position = min(area.buffer.cursor_position, len(value))

    def _insert_text(self, value: str) -> None:
        area = self.current.text_area
        area.buffer.insert_text(value)
        self._snapshot()

    def _normal(self, key: str) -> None:
        area = self.current.text_area
        buf = area.buffer
        doc = buf.document
        pos = buf.cursor_position
        # Document exposes row/column translation across prompt_toolkit versions;
        # cursor_position_row_start/end are not public Document attributes.
        row = doc.cursor_position_row
        line_start = doc.translate_row_col_to_index(row, 0)
        line_end = doc.translate_row_col_to_index(row, len(doc.current_line))
        text = area.text

        if key in ("h", "KEY_LEFT"):
            buf.cursor_left()
        elif key in ("l", "KEY_RIGHT"):
            buf.cursor_right()
        elif key in ("j", "KEY_DOWN"):
            buf.cursor_down()
        elif key in ("k", "KEY_UP"):
            buf.cursor_up()
        elif key == "0":
            buf.cursor_position = line_start
        elif key == "$":
            buf.cursor_position = line_end
        elif key == "^":
            line = doc.current_line
            offset = len(line) - len(line.lstrip())
            buf.cursor_position = line_start + offset
        elif key == "w":
            buf.cursor_position = doc.find_next_word_beginning()
        elif key == "b":
            buf.cursor_position = doc.find_previous_word_beginning()
        elif key == "e":
            buf.cursor_position = doc.find_next_word_ending()
        elif key == "G":
            buf.cursor_position = len(text)
        elif key == "g":
            self.message = "Use :1 to jump to the first line, or :{number} to jump to a line"
        elif key == "i":
            self._set_mode("INSERT")
        elif key == "a":
            buf.cursor_right()
            self._set_mode("INSERT")
        elif key == "A":
            buf.cursor_position = line_end
            self._set_mode("INSERT")
        elif key == "I":
            self._normal("^")
            self._set_mode("INSERT")
        elif key == "o":
            self._set_mode("INSERT")
            buf.cursor_position = line_end
            buf.insert_text("\n")
            self._snapshot()
        elif key == "O":
            self._set_mode("INSERT")
            buf.cursor_position = line_start
            buf.insert_text("\n")
            buf.cursor_position = line_start
            self._snapshot()
        elif key == "x":
            if pos < len(text):
                buf.cursor_position = pos
                buf.delete(count=1)
                self._snapshot()
        elif key == "D":
            buf.cursor_position = line_end
            buf.delete_before_cursor(count=max(0, line_end - pos))
            self._snapshot()
        elif key == "C":
            self._normal("D")
            self._set_mode("INSERT")
        elif key == "u":
            self.undo()
        elif key == "p":
            if self.register:
                buf.cursor_right()
                buf.insert_text(self.register)
                self._snapshot()
        elif key == "P":
            if self.register:
                buf.insert_text(self.register)
                self._snapshot()
        elif key == "v":
            self._visual_anchor = pos
            self._visual_kind = "char"
            self._set_mode("VISUAL")
        elif key == "V":
            self._visual_anchor = pos
            self._visual_kind = "line"
            self._set_mode("VISUAL LINE")
        elif key == ":":
            self._open_command()
        elif key == "/":
            self._open_search()
        elif key == "n":
            self._find_next()
        elif key == "N":
            self._find_next(reverse=True)
        elif key == "h":
            pass
        elif key == "r":
            self.message = "Replace mode: press R, then type; Esc to return"
        elif key == "R":
            self._set_mode("REPLACE")
        elif key == "g":
            pass
        elif key == "KEY_HOME":
            buf.cursor_position = line_start
        elif key == "KEY_END":
            buf.cursor_position = line_end

    @property
    def register(self) -> str:
        return getattr(self, "_register", "")

    @register.setter
    def register(self, value: str) -> None:
        self._register = value

    def undo(self) -> None:
        key = id(self.current)
        stack = self.undo_stacks[key]
        if not stack:
            self.message = "Already at oldest change"
            return
        current = self.current.text_area.text
        previous = stack.pop()
        self.redo_stacks[key].append(current)
        self._replace_text(previous)
        self.message = "Undo"

    def redo(self) -> None:
        key = id(self.current)
        stack = self.redo_stacks[key]
        if not stack:
            self.message = "Already at newest change"
            return
        current = self.current.text_area.text
        next_text = stack.pop()
        self.undo_stacks[key].append(current)
        self._replace_text(next_text)
        self.message = "Redo"

    def _open_command(self) -> None:
        self.mode = "COMMAND"
        self.command_buffer.text = ""
        self.layout.focus(self.command_window)
        self.app.invalidate()

    def _open_search(self) -> None:
        self.mode = "SEARCH"
        self.command_buffer.text = ""
        self.layout.focus(self.command_window)
        self.message = "Search: enter pattern and press Enter"
        self.app.invalidate()

    def _find_next(self, reverse: bool = False) -> None:
        pattern = self.search_pattern
        if not pattern:
            self.message = "No previous search pattern"
            return
        buf = self.current.text_area.buffer
        text = buf.text
        start = buf.cursor_position
        if reverse:
            index = text.rfind(pattern, 0, max(0, start))
        else:
            index = text.find(pattern, start + 1)
            if index < 0:
                index = text.find(pattern, 0)
        if index >= 0:
            buf.cursor_position = index
            self.message = f"Found: {pattern}"
        else:
            self.message = f"Pattern not found: {pattern}"

    def _save(self, filename: Optional[str] = None) -> bool:
        entry = self.current

        if filename:
            entry.path = Path(filename).expanduser()
            entry.name = str(entry.path)

        if entry.path is None:
            self.message = "No file name. Use :w filename"
            return False

        try:
            entry.path.parent.mkdir(parents=True, exist_ok=True)

            buffer = entry.text_area.buffer

            # Normalize every line ending to Unix LF.
            content = buffer.text.replace("\r\n", "\n").replace("\r", "\n")

            if content != buffer.text:
                cursor = buffer.cursor_position
                buffer.text = content
                buffer.cursor_position = min(cursor, len(content))

            # Write raw UTF-8 bytes: no Windows newline conversion.
            entry.path.write_bytes(content.encode("utf-8"))

            entry.saved_text = content
            self._last_snapshot[id(entry)] = content
            self.message = f'"{entry.path}" written (LF)'
            return True

        except OSError as exc:
            self.message = f"Write error: {exc}"
            return False

    def _open_file(self, filename: str) -> None:
        path = Path(filename).expanduser()
        for i, entry in enumerate(self.buffers):
            if entry.path and entry.path.resolve() == path.resolve():
                self.current_index = i
                self._refresh_layout()
                self.message = f'Buffer {i + 1}: {entry.name}'
                return
        self._add_buffer(filename)
        self.current_index = len(self.buffers) - 1
        self._refresh_layout()
        self.message = f'Opened {filename}'

    def _refresh_layout(self) -> None:
        self.editor_window.content = self.current.text_area.control
        self.layout.focus(self.editor_window)
        self.app.invalidate()

    def _execute_command(self, command: str) -> None:
        command = command.strip()
        if not command:
            self._set_mode("NORMAL")
            return
        if command in ("q", "quit"):
            self._quit_editor(force=False)
        elif command in ("q!", "quit!"):
            self._quit_editor(force=True)
        elif command in ("w", "write"):
            self._save()
        elif command in ("wq", "x", "xit"):
            if self._save():
                self._quit_editor(force=True)
        elif command.startswith("w "):
            self._save(command[2:].strip())
        elif command.startswith("e "):
            self._open_file(command[2:].strip())
        elif command in ("bn", "bnext"):
            self.current_index = (self.current_index + 1) % len(self.buffers)
            self._refresh_layout()
        elif command in ("bp", "bprev"):
            self.current_index = (self.current_index - 1) % len(self.buffers)
            self._refresh_layout()
        elif command == "ls" or command == "buffers":
            names = [f"{i + 1}: {b.name}{' [+]' if b.modified else ''}" for i, b in enumerate(self.buffers)]
            self.message = " | ".join(names)
        elif command.startswith("buffer "):
            try:
                index = int(command.split(maxsplit=1)[1]) - 1
                if not 0 <= index < len(self.buffers):
                    raise ValueError
                self.current_index = index
                self._refresh_layout()
            except ValueError:
                self.message = "Invalid buffer number"
        elif command.startswith("set "):
            self._set_option(command[4:].strip())
        elif command.startswith("s/") or command.startswith("%s/"):
            self._substitute(command)
        elif command == "help" or command == "h":
            self.message = "Commands: :w :q :wq :q! :e file :bn :bp :ls :set number :%s/old/new/g"
        elif command.isdigit():
            self._goto_line(int(command))
        elif command.startswith("!"):
            self.message = "External shell commands are not enabled in this build"
        else:
            self.message = f"Not an editor command: {command}"
        if self.mode == "COMMAND":
            self._set_mode("NORMAL")

    def _set_option(self, option: str) -> None:
        if option in ("number", "nu"):
            self.editor_window.left_margins = [NumberedMargin()]
            self.message = "Line numbers enabled"
        elif option in ("nonumber", "nonu"):
            self.editor_window.left_margins = []
            self.message = "Line numbers disabled"
        elif option in ("wrap",):
            self.current.text_area.wrap_lines = True
            self.message = "Wrap enabled"
        elif option in ("nowrap",):
            self.current.text_area.wrap_lines = False
            self.message = "Wrap disabled"
        elif option in ("ignorecase", "ic"):
            self.message = "Ignore-case search is not enabled yet"
        else:
            self.message = f"Unknown option: {option}"

    def _substitute(self, command: str) -> None:
        raw = command[1:] if command.startswith("%") else command
        parts = raw.split("/")
        if len(parts) < 3:
            self.message = "Usage: :%s/old/new/g"
            return
        old, new = parts[1], parts[2]
        if not old:
            self.message = "Empty search pattern"
            return
        text = self.current.text_area.text
        count = text.count(old)
        if count:
            self._replace_text(text.replace(old, new))
            self.undo_stacks[id(self.current)].append(text)
            self.message = f"{count} substitution(s)"
        else:
            self.message = "Pattern not found"

    def _goto_line(self, number: int) -> None:
        lines = self.current.text_area.text.splitlines(keepends=True)
        number = max(1, min(number, max(1, len(lines))))
        position = sum(len(line) for line in lines[:number - 1])
        self.current.text_area.buffer.cursor_position = position

    def _quit_editor(self, force: bool = False) -> None:
        modified = [b.name for b in self.buffers if b.modified]
        if modified and not force:
            self.message = "Unsaved changes. Use :q! to discard or :wq to save current file"
            return
        self.app.exit()

    def _register_bindings(self) -> None:
        kb = self.kb

        @kb.add("c-c")
        def interrupt(event):
            self.message = "Use :q to quit"
            self._set_mode("NORMAL")

        @kb.add("escape")
        def escape(event):
            if self.mode in ("INSERT", "REPLACE"):
                self._snapshot()
                self._set_mode("NORMAL")
            elif self.mode in ("VISUAL", "VISUAL LINE"):
                self._set_mode("NORMAL")
            elif self.mode in ("COMMAND", "SEARCH"):
                self.command_buffer.text = ""
                self._set_mode("NORMAL")
            else:
                self._set_mode("NORMAL")

        @kb.add("enter", filter=Condition(lambda: self.mode in ("INSERT", "REPLACE")))
        def insert_newline(event):
            # Do not copy the previous line's leading whitespace.
            # This also prevents terminals that paste multiline text as
            # ordinary keystrokes (without bracketed-paste support) from
            # accumulating indentation on every pasted line.
            event.current_buffer.newline(copy_margin=False)

        @kb.add("enter", filter=Condition(lambda: self.mode in ("COMMAND", "SEARCH")))
        def command_enter(event):
            value = self.command_buffer.text
            if self.mode == "SEARCH":
                self.search_pattern = value
                self._find_next()
                self._set_mode("NORMAL")
            else:
                self._execute_command(value)

        @kb.add("<any>", filter=Condition(lambda: self.mode == "NORMAL"))
        def normal_any(event):
            key = event.data
            if len(key) == 1:
                self._normal(key)

        for key in ("left", "right", "up", "down", "home", "end"):
            @kb.add(key, filter=Condition(lambda: self.mode == "NORMAL"))
            def arrows(event):
                name = event.key_sequence[-1].key
                mapping = {
                    "left": "KEY_LEFT", "right": "KEY_RIGHT",
                    "up": "KEY_UP", "down": "KEY_DOWN",
                    "home": "KEY_HOME", "end": "KEY_END",
                }
                self._normal(mapping.get(name, ""))

        @kb.add("c-s")
        def save_shortcut(event):
            self._save()

        @kb.add("c-z")
        def undo_shortcut(event):
            self.undo()

        @kb.add("c-y")
        def redo_shortcut(event):
            self.redo()

        @kb.add("c-n")
        def next_buffer(event):
            self.current_index = (self.current_index + 1) % len(self.buffers)
            self._refresh_layout()

        @kb.add("c-p")
        def previous_buffer(event):
            self.current_index = (self.current_index - 1) % len(self.buffers)
            self._refresh_layout()

    def run(self) -> None:
        try:
            self.app.run()
        except (KeyboardInterrupt, EOFError):
            pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pyvim",
        description=(
            "PyVim — a terminal-native modal text editor written in Python.\n"
            "Run without a filename to open an empty editing buffer."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  pyvim                         Open an empty editor
  pyvim main.py                 Open a file
  pyvim main.py notes.txt       Open multiple files as buffers
  pyvim src/                    Open a path (directories are not yet browsable)
  pyvim --clean main.py         Start with default settings

Normal-mode keys:
  i/a/o/O       Enter Insert mode
  h/j/k/l       Move cursor
  w/b/e         Word navigation
  0/^/$         Line navigation
  x             Delete character
  u             Undo
  p/P           Paste register
  v/V           Visual selection mode
  :             Command line
  /             Search
  n/N           Next/previous match
  Esc           Return to Normal mode

Ex commands:
  :w, :q, :wq, :q!, :e FILE, :bn, :bp, :ls, :buffer N
  :set number, :set nonumber, :set wrap, :set nowrap
  :%s/old/new/g, :{line}, :help
""",
    )
    parser.add_argument("files", nargs="*", metavar="FILE", help="file(s) to open")
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {VERSION}")
    parser.add_argument("--clean", action="store_true", help="start without user configuration")
    parser.add_argument("--noplugin", action="store_true", help="disable plugins (reserved)")
    parser.add_argument("--config", metavar="PATH", help="configuration file (reserved)")
    parser.add_argument("-u", metavar="FILE", dest="vimrc", help="use configuration file (reserved)")
    parser.add_argument("--cmd", action="append", default=[], metavar="COMMAND",
                        help="execute an editor command after startup (reserved)")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        editor = PyVim(args.files, clean=args.clean)
        for command in args.cmd:
            editor._execute_command(command)
        editor.run()
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f"PyVim: fatal error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
