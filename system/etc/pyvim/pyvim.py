#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Faa Ramadhan
"""
PyVim - a single-file, terminal-native modal text editor.

Requirements:
    python -m pip install prompt_toolkit pygments
    # optional: python -m pip install pyperclip  (system clipboard sync)

Run:
    python pyvim.py [FILE ...]
    python pyvim.py --help
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

try:
    from prompt_toolkit import Application
    from prompt_toolkit.buffer import Buffer
    from prompt_toolkit.document import Document
    from prompt_toolkit.enums import EditingMode
    from prompt_toolkit.filters import Condition
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.keys import Keys
    from prompt_toolkit.layout import Layout
    from prompt_toolkit.layout.containers import HSplit, Window
    from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
    from prompt_toolkit.layout.margins import Margin, NumberedMargin
    from prompt_toolkit.lexers import PygmentsLexer
    from prompt_toolkit.selection import SelectionState, SelectionType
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
VERSION = "0.2.8"


class PromptMargin(Margin):
    def __init__(self, get_prefix: Callable[[], str]) -> None:
        self._get_prefix = get_prefix

    def get_width(self, get_ui_content) -> int:
        prefix = self._get_prefix()
        return len(prefix) if prefix else 0

    def create_margin(self, window_render_info, width: int, height: int):
        prefix = self._get_prefix()
        if not prefix or width <= 0:
            return []
        return [("class:command.prompt", prefix[:width])]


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
        self.message = f"PyVim {VERSION} — :help for commands"
        self.command_buffer = Buffer()
        self.search_pattern = ""
        self.search_forward = True
        self._search_reverse = False
        self.clean = clean

        self.buffers: list[FileBuffer] = []
        self.current_index = 0
        self.undo_stacks: dict[int, list[str]] = {}
        self.redo_stacks: dict[int, list[str]] = {}
        self._last_snapshot: dict[int, str] = {}

        self._visual_anchor: Optional[int] = None
        self._visual_kind = "char"
        self._replace_origin: list[tuple[int, Optional[str]]] = []
        self._register = ""
        self._register_linewise = False
        self._exit_requested = False

        self._show_line_numbers = True

        if not paths:
            paths = [""]

        for item in paths:
            self._add_buffer(item)

        self._build_ui()

    @property
    def editor(self) -> TextArea:
        return self.current.text_area

    @property
    def current(self) -> FileBuffer:
        return self.buffers[self.current_index]

    @property
    def register(self) -> str:
        return self._register

    @register.setter
    def register(self, value: str) -> None:
        self._register = value

    def _add_buffer(self, filename: str) -> None:
        path = Path(filename).expanduser() if filename else None
        text = ""
        name = str(path) if path is not None else "[No Name]"

        if path is not None:
            try:
                if path.exists():
                    if not path.is_file():
                        raise IsADirectoryError(f"{path} is a directory")
                    text = (
                        path.read_text(encoding="utf-8", errors="replace")
                        .replace("\r\n", "\n")
                        .replace("\r", "\n")
                    )
            except OSError as exc:
                raise SystemExit(f"PyVim: {exc}")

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

    def _prompt_prefix(self) -> str:
        if self.mode == "COMMAND":
            return ":"
        if self.mode == "SEARCH":
            return "?" if self._search_reverse else "/"
        return ""

    def _build_ui(self) -> None:
        self.status_control = FormattedTextControl(self._status_fragments)
        self.message_control = FormattedTextControl(
            lambda: [("class:message", self.message)]
        )

        self.status_window = Window(content=self.status_control, height=1)
        self.message_window = Window(content=self.message_control, height=1)
        self.command_window = Window(
            content=BufferControl(buffer=self.command_buffer),
            left_margins=[PromptMargin(self._prompt_prefix)],
            height=1,
            style="class:command",
            dont_extend_height=True,
        )

        self.kb = KeyBindings()
        self._register_bindings()

        self.editor_window = Window(
            content=self.current.text_area.control,
            left_margins=[NumberedMargin()] if self._show_line_numbers else [],
            style="class:editor",
            wrap_lines=False,
        )

        body = HSplit([
            self.editor_window,
            self.status_window,
            self.message_window,
            self.command_window,
        ])
        self.layout = Layout(body, focused_element=self.editor_window)

        self.style = Style.from_dict({
            "editor": "bg:#101318 #d8dee9",
            "status": "bg:#3b4252 #eceff4",
            "status.mode": "bg:#88c0d0 #101318 bold",
            "status.modified": "#ebcb8b bold",
            "selected-text": "bg:#5e81ac #ffffff",
            "message": "bg:#20242c #a3be8c",
            "command": "bg:#20242c #eceff4",
            "command.prompt": "bg:#20242c #88c0d0 bold",
        })

        self.app = Application(
            layout=self.layout,
            key_bindings=self.kb,
            style=self.style,
            full_screen=True,
            mouse_support=True,
            editing_mode=EditingMode.EMACS,
        )
        self.app.ttimeoutlen = 0.05  # Esc langsung responsif
        self._set_mode("NORMAL")

    def _status_fragments(self):
        entry = self.current
        doc = entry.text_area.buffer.document
        row = doc.cursor_position_row + 1
        col = doc.cursor_position_col + 1
        total = max(1, len(entry.text_area.text.split("\n")))
        modified = " [+]" if entry.modified else ""

        return [
            ("class:status.mode", f" {self.mode} "),
            ("class:status", f" {entry.name}{modified} "),
            ("class:status", "   "),
            ("class:status", f" {row}:{col}  {total} lines "),
        ]

    def _clear_all_selections(self) -> None:
        self._visual_anchor = None
        for entry in self.buffers:
            entry.text_area.buffer.selection_state = None

    def _set_mode(self, mode: str) -> None:
        previous_mode = self.mode
        self.mode = mode

        # Track the characters that Replace mode overwrote in this editing
        # session, so Backspace can restore them instead of leaving gaps.
        if mode == "REPLACE" and previous_mode != "REPLACE":
            self._replace_origin.clear()
        elif mode != "REPLACE":
            self._replace_origin.clear()

        for i, entry in enumerate(self.buffers):
            entry.text_area.read_only = not (
                i == self.current_index and mode in ("INSERT", "REPLACE")
            )

        if mode not in ("VISUAL", "VISUAL LINE"):
            self._clear_all_selections()

        if mode in ("COMMAND", "SEARCH"):
            self.layout.focus(self.command_window)
        else:
            self.layout.focus(self.editor_window)

        self.app.invalidate()

    def _set_buffer_text(
        self,
        buf: Buffer,
        text: str,
        cursor_position: int,
    ) -> None:
        pos = max(0, min(cursor_position, len(text)))
        buf.set_document(
            Document(text=text, cursor_position=pos),
            bypass_readonly=True,
        )

    def _snapshot(self) -> None:
        key = id(self.current)
        now = self.current.text_area.text
        previous = self._last_snapshot.get(key, now)

        if now != previous:
            stack = self.undo_stacks[key]
            stack.append(previous)
            if len(stack) > 500:
                del stack[0]
            self.redo_stacks[key].clear()
            self._last_snapshot[key] = now

    def _replace_text(self, value: str, *, record_undo: bool = False) -> None:
        entry = self.current
        key = id(entry)
        area = entry.text_area
        old = area.text

        if record_undo and old != value:
            stack = self.undo_stacks[key]
            stack.append(old)
            if len(stack) > 500:
                del stack[0]
            self.redo_stacks[key].clear()

        self._set_buffer_text(area.buffer, value, area.buffer.cursor_position)
        self._last_snapshot[key] = value

    def _replace_char_at_cursor(self, ch: str) -> None:
        buf = self.current.text_area.buffer
        pos = buf.cursor_position
        text = buf.text
        original = text[pos] if pos < len(text) and text[pos] != "\n" else None

        self._replace_origin.append((pos, original))
        if len(self._replace_origin) > 500:
            del self._replace_origin[0]

        # Buffer.insert_text() already implements Vim-like Replace semantics:
        # it overwrites characters but inserts instead of overwriting a
        # newline.  It also updates the document atomically, which is much
        # faster than rebuilding the whole buffer for every typed character.
        buf.insert_text(ch, overwrite=True)

    def _replace_backspace(self) -> None:
        buf = self.current.text_area.buffer

        if self._replace_origin:
            pos, original = self._replace_origin.pop()
            pos = max(0, min(pos, len(buf.text)))
            buf.cursor_position = pos

            if original is None:
                if pos < len(buf.text):
                    buf.delete(1)
            else:
                text = buf.text
                self._set_buffer_text(
                    buf,
                    text[:pos] + original + text[pos + 1:],
                    pos,
                )
        else:
            buf.delete_before_cursor()

        self.app.invalidate()

    def _replace_delete(self) -> None:
        buf = self.current.text_area.buffer
        buf.delete(1)
        self._replace_origin.clear()
        self.app.invalidate()

    def _replace_insert_text(self, data: str) -> None:
        """Paste text in Replace mode, overwriting one line at a time."""
        buf = self.current.text_area.buffer
        lines = data.split("\n")

        for index, line in enumerate(lines):
            if line:
                buf.insert_text(line, overwrite=True)
            if index < len(lines) - 1:
                buf.insert_text("\n")

        self._replace_origin.clear()

    def _update_visual_selection(self) -> None:
        if self._visual_anchor is None or self.mode not in ("VISUAL", "VISUAL LINE"):
            return

        selection_type = (
            SelectionType.LINES
            if self._visual_kind == "line"
            else SelectionType.CHARACTERS
        )
        self.current.text_area.buffer.selection_state = SelectionState(
            self._visual_anchor,
            selection_type,
        )
        self.app.invalidate()

    def _visual_range(self) -> tuple[int, int]:
        buf = self.current.text_area.buffer
        text = buf.text

        if not text:
            return 0, 0

        anchor = self._visual_anchor
        if anchor is None:
            anchor = buf.cursor_position

        anchor = max(0, min(anchor, len(text) - 1))
        cursor = max(0, min(buf.cursor_position, len(text) - 1))

        if self._visual_kind == "line":
            low = min(anchor, cursor)
            high = max(anchor, cursor)
            start = text.rfind("\n", 0, low) + 1
            newline = text.find("\n", high)
            end = len(text) if newline < 0 else newline + 1
            return start, end

        start = min(anchor, cursor)
        end = min(len(text), max(anchor, cursor) + 1)
        return start, end

    def _copy_selection(
        self,
        *,
        delete: bool = False,
        change: bool = False,
    ) -> None:
        buf = self.current.text_area.buffer
        start, end = self._visual_range()
        selected = buf.text[start:end]

        if not selected:
            self.message = "Nothing selected"
            self._set_mode("NORMAL")
            return

        self.register = selected
        self._register_linewise = self._visual_kind == "line"

        clipboard_message = ""
        try:
            import pyperclip

            pyperclip.copy(selected)
            clipboard_message = " + system clipboard"
        except Exception:
            pass

        if delete:
            old_text = buf.text
            new_text = old_text[:start] + old_text[end:]
            self._set_buffer_text(buf, new_text, start)
            self._snapshot()

        self._visual_anchor = None
        self._set_mode("INSERT" if change else "NORMAL")
        action = "Deleted" if delete else "Copied"
        self.message = (
            f"{action} {len(selected)} character(s){clipboard_message}"
        )

    def _paste_register(self, *, after: bool = True) -> None:
        buf = self.current.text_area.buffer
        text = buf.text
        pos = buf.cursor_position

        if not self.register:
            return

        if not self._register_linewise:
            insert_at = (
                min(len(text), pos + 1)
                if after and pos < len(text) and text[pos] != "\n"
                else pos
            )
            value = self.register
            new_text = text[:insert_at] + value + text[insert_at:]
            cursor = insert_at + len(value) - 1 if value else insert_at
        else:
            line_start = text.rfind("\n", 0, pos) + 1
            line_end_index = text.find("\n", pos)
            line_end = (
                len(text)
                if line_end_index < 0
                else line_end_index + 1
            )

            value = self.register
            if not value.endswith("\n"):
                value += "\n"

            if after:
                insert_at = line_end
                prefix = ""
                if insert_at == len(text) and text and not text.endswith("\n"):
                    prefix = "\n"
                value = prefix + value
                # Put the cursor on the first character of the pasted block.
                cursor = insert_at + len(prefix)
            else:
                insert_at = line_start
                cursor = line_start

            new_text = text[:insert_at] + value + text[insert_at:]

        self._set_buffer_text(buf, new_text, cursor)
        self._snapshot()

    def _move_cursor_key(self, key: str) -> None:
        buf = self.current.text_area.buffer
        doc = buf.document
        row = doc.cursor_position_row
        line_start = doc.translate_row_col_to_index(row, 0)
        line_end = doc.translate_row_col_to_index(row, len(doc.current_line))

        if key in ("h", "KEY_LEFT"):
            buf.cursor_left()
        elif key in ("l", "KEY_RIGHT"):
            buf.cursor_right()
        elif key in ("j", "KEY_DOWN"):
            buf.cursor_down()
        elif key in ("k", "KEY_UP"):
            buf.cursor_up()
        elif key in ("0", "KEY_HOME"):
            buf.cursor_position = line_start
        elif key in ("$", "KEY_END"):
            # Vim puts the cursor on the last character of the line.  Using
            # line_end would place it on the newline, where "x" would join
            # lines instead of deleting the last character.
            buf.cursor_position = (
                max(line_start, line_end - 1) if line_end > line_start
                else line_start
            )
        elif key == "^":
            line = doc.current_line
            buf.cursor_position = line_start + (
                len(line) - len(line.lstrip())
            )
        elif key == "w":
            buf.cursor_position = doc.find_next_word_beginning()
        elif key == "b":
            buf.cursor_position = doc.find_previous_word_beginning()
        elif key == "e":
            buf.cursor_position = doc.find_next_word_ending()
        elif key == "G":
            last_row = max(0, doc.line_count - 1)
            buf.cursor_position = doc.translate_row_col_to_index(last_row, 0)

    def _visual(self, key: str) -> None:
        if key == "y":
            self._copy_selection()
            return
        if key in ("d", "x"):
            self._copy_selection(delete=True)
            return
        if key == "c":
            self._copy_selection(delete=True, change=True)
            return
        if key == "v":
            self._visual_kind = (
                "line" if self._visual_kind == "char" else "char"
            )
            self.mode = (
                "VISUAL LINE"
                if self._visual_kind == "line"
                else "VISUAL"
            )
            self._update_visual_selection()
            return

        self._move_cursor_key(key)
        self._update_visual_selection()

    def _normal(self, key: str) -> None:
        area = self.current.text_area
        buf = area.buffer
        doc = buf.document
        pos = buf.cursor_position
        row = doc.cursor_position_row
        line_start = doc.translate_row_col_to_index(row, 0)
        line_end = doc.translate_row_col_to_index(row, len(doc.current_line))
        text = area.text

        if key in (
            "h", "j", "k", "l",
            "KEY_LEFT", "KEY_RIGHT", "KEY_UP", "KEY_DOWN",
            "0", "$", "^", "KEY_HOME", "KEY_END",
            "w", "b", "e", "G",
        ):
            self._move_cursor_key(key)

        elif key == "g":
            self.message = (
                "Use :1 to jump to the first line, "
                "or :{number} to jump to a line"
            )

        elif key == "i":
            self._set_mode("INSERT")

        elif key == "a":
            if pos < line_end:
                buf.cursor_right()
            self._set_mode("INSERT")

        elif key == "A":
            buf.cursor_position = line_end
            self._set_mode("INSERT")

        elif key == "I":
            self._move_cursor_key("^")
            self._set_mode("INSERT")

        elif key == "o":
            new_text = text[:line_end] + "\n" + text[line_end:]
            self._set_buffer_text(buf, new_text, line_end + 1)
            self._snapshot()
            self._set_mode("INSERT")

        elif key == "O":
            new_text = text[:line_start] + "\n" + text[line_start:]
            self._set_buffer_text(buf, new_text, line_start)
            self._snapshot()
            self._set_mode("INSERT")

        elif key == "x":
            if pos < len(text):
                self.register = text[pos]
                self._register_linewise = False
                new_text = text[:pos] + text[pos + 1:]
                self._set_buffer_text(
                    buf,
                    new_text,
                    min(pos, len(new_text)),
                )
                self._snapshot()

        elif key == "D":
            if pos < line_end:
                self.register = text[pos:line_end]
                self._register_linewise = False
                new_text = text[:pos] + text[line_end:]
                self._set_buffer_text(buf, new_text, pos)
                self._snapshot()

        elif key == "C":
            self._normal("D")
            self._set_mode("INSERT")

        elif key == "u":
            self.undo()

        elif key == "p":
            self._paste_register(after=True)

        elif key == "P":
            self._paste_register(after=False)

        elif key == "v":
            self._visual_anchor = pos
            self._visual_kind = "char"
            self._set_mode("VISUAL")
            self._update_visual_selection()

        elif key == "V":
            self._visual_anchor = pos
            self._visual_kind = "line"
            self._set_mode("VISUAL LINE")
            self._update_visual_selection()

        elif key == ":":
            self._open_command()

        elif key == "/":
            self._open_search()

        elif key == "?":
            self._open_search(reverse=True)

        elif key == "n":
            self._find_next(reverse=not self.search_forward)

        elif key == "N":
            self._find_next(reverse=self.search_forward)

        elif key == "r":
            self.message = "Press R to enter Replace mode, or Esc to return"

        elif key == "R":
            self._set_mode("REPLACE")
            self.message = "-- REPLACE --"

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
        self.command_buffer.text = ""
        self.message = ""
        self._set_mode("COMMAND")

    def _open_search(self, reverse: bool = False) -> None:
        self._search_reverse = reverse
        self.command_buffer.text = ""
        direction = "backward" if reverse else "forward"
        self.message = f"Search {direction}: enter pattern and press Enter"
        self._set_mode("SEARCH")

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
            if index < 0:
                index = text.rfind(pattern)
        else:
            index = text.find(pattern, min(len(text), start + 1))
            if index < 0:
                index = text.find(pattern, 0)

        if index >= 0:
            buf.cursor_position = index
            self.message = f"Found: {pattern}"
            self.app.invalidate()
        else:
            self.message = f"Pattern not found: {pattern}"

    def _save(self, filename: Optional[str] = None) -> bool:
        entry = self.current
        target_path = (
            Path(filename).expanduser()
            if filename
            else entry.path
        )

        if target_path is None:
            self.message = "No file name. Use :w filename"
            return False

        try:
            target_path.parent.mkdir(parents=True, exist_ok=True)

            buffer = entry.text_area.buffer
            content = (
                buffer.text
                .replace("\r\n", "\n")
                .replace("\r", "\n")
            )

            target_path.write_bytes(content.encode("utf-8"))

            # Update buffer metadata only after the write succeeds.
            if content != buffer.text:
                self._set_buffer_text(
                    buffer,
                    content,
                    buffer.cursor_position,
                )

            entry.path = target_path
            entry.name = str(target_path)
            entry.text_area.lexer = self._make_lexer(target_path)
            entry.saved_text = content

            self.message = f'"{target_path}" written (LF)'
            return True

        except OSError as exc:
            self.message = f"Write error: {exc}"
            return False

    def _open_file(self, filename: str) -> None:
        if not filename:
            self.message = "Usage: :e filename"
            return

        path = Path(filename).expanduser()

        try:
            resolved = path.resolve()
            for i, entry in enumerate(self.buffers):
                if entry.path and entry.path.resolve() == resolved:
                    self._switch_buffer(i)
                    self.message = f"Buffer {i + 1}: {entry.name}"
                    return
        except OSError as exc:
            self.message = f"Open error: {exc}"
            return

        try:
            self._add_buffer(filename)
        except SystemExit as exc:
            self.message = str(exc.code or f"Unable to open: {filename}")
            return

        self._switch_buffer(len(self.buffers) - 1)
        self.message = f"Opened {filename}"

    def _switch_buffer(self, new_index: int) -> None:
        if not self.buffers:
            return

        # Finish the current edit session so typed-but-not-yet-snapshotted
        # changes do not get lost from the undo history.
        self._snapshot()
        self._clear_all_selections()
        self.current_index = new_index % len(self.buffers)
        self.mode = "NORMAL"
        self._refresh_layout()

        entry = self.current
        modified = " [+]" if entry.modified else ""
        self.message = (
            f"Buffer {self.current_index + 1}/{len(self.buffers)}: "
            f"{entry.name}{modified}"
        )

    def _refresh_layout(self) -> None:
        self.editor_window.content = self.current.text_area.control
        self.editor_window.left_margins = (
            [NumberedMargin()] if self._show_line_numbers else []
        )
        self._set_mode(self.mode)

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

        elif command == "wq":
            # Save current buffer, then refuse to exit if another buffer
            # still contains unsaved changes.
            if self._save():
                self._quit_editor(force=False)

        elif command in ("x", "xit"):
            if not self.current.modified:
                self._quit_editor(force=False)
            elif self._save():
                self._quit_editor(force=False)

        elif command.startswith("w "):
            self._save(command[2:].strip())

        elif command == "e":
            self.message = "Usage: :e filename"

        elif command.startswith("e "):
            self._open_file(command[2:].strip())

        elif command in ("bn", "bnext"):
            self._switch_buffer(self.current_index + 1)

        elif command in ("bp", "bprev"):
            self._switch_buffer(self.current_index - 1)

        elif command in ("ls", "buffers"):
            names = [
                f"{i + 1}: {entry.name}"
                f"{'*' if i == self.current_index else ''}"
                f"{' [+]' if entry.modified else ''}"
                for i, entry in enumerate(self.buffers)
            ]
            self.message = " | ".join(names)

        elif command.startswith("buffer "):
            try:
                index = int(command.split(maxsplit=1)[1]) - 1
                if not 0 <= index < len(self.buffers):
                    raise ValueError
                self._switch_buffer(index)
            except ValueError:
                self.message = "Invalid buffer number"

        elif command.startswith("set "):
            self._set_option(command[4:].strip())

        elif command.startswith("s/") or command.startswith("%s/"):
            self._substitute(command)

        elif command in ("help", "h"):
            self.message = (
                "Commands: :w :q :wq :q! :e file :bn :bp :ls "
                ":set number :%s/old/new/g"
            )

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
            self._show_line_numbers = True
            self.editor_window.left_margins = [NumberedMargin()]
            self.message = "Line numbers enabled"

        elif option in ("nonumber", "nonu"):
            self._show_line_numbers = False
            self.editor_window.left_margins = []
            self.message = "Line numbers disabled"

        elif option == "wrap":
            self.editor_window.wrap_lines = Condition(lambda: True)
            self.message = "Wrap enabled"

        elif option == "nowrap":
            self.editor_window.wrap_lines = Condition(lambda: False)
            self.message = "Wrap disabled"

        elif option in ("ignorecase", "ic"):
            self.message = "Ignore-case search is not enabled yet"

        else:
            self.message = f"Unknown option: {option}"

    def _substitute(self, command: str) -> None:
        # Supports literal :s/old/new[/g] on the current line and
        # :%s/old/new[/g] across the whole buffer. Escaped delimiters
        # and regular-expression syntax are intentionally not supported.
        match = re.fullmatch(r"(%?)s/([^/]*)/([^/]*)/([g]*)", command)

        if not match:
            self.message = "Usage: :s/old/new/ or :%s/old/new/g"
            return

        global_scope, old, new, flags = match.groups()

        if not old:
            self.message = "Empty search pattern"
            return

        buf = self.current.text_area.buffer
        text = buf.text

        lines = text.split("\n")
        if global_scope:
            first_row, last_row = 0, len(lines) - 1
        else:
            first_row = last_row = buf.document.cursor_position_row

        substitutions = 0
        for i in range(first_row, last_row + 1):
            count = lines[i].count(old)
            if count == 0:
                continue
            if "g" in flags:
                lines[i] = lines[i].replace(old, new)
                substitutions += count
            else:
                lines[i] = lines[i].replace(old, new, 1)
                substitutions += 1

        if substitutions == 0:
            self.message = "Pattern not found"
            return

        self._replace_text("\n".join(lines), record_undo=True)
        self.message = f"{substitutions} substitution(s)"

    def _goto_line(self, number: int) -> None:
        lines = self.current.text_area.text.split("\n")
        number = max(1, min(number, len(lines)))
        position = sum(len(line) + 1 for line in lines[:number - 1])
        self.current.text_area.buffer.cursor_position = position
        self.message = f"Line {number}"
        self.app.invalidate()

    def _quit_editor(self, force: bool = False) -> None:
        modified = [
            entry.name for entry in self.buffers if entry.modified
        ]

        if modified and not force:
            self.message = (
                "Unsaved changes. Use :q! to discard "
                "or save all modified buffers before quitting"
            )
            return

        self._exit_requested = True

        # Application.exit() is only valid while the application is running.
        if self.app.is_running:
            self.app.exit()

    def _register_bindings(self) -> None:
        kb = self.kb

        @kb.add("c-c", eager=True)
        def interrupt(event):
            if self.mode in ("VISUAL", "VISUAL LINE"):
                self._copy_selection()
                return
            if self.mode in ("INSERT", "REPLACE"):
                self._snapshot()
            self.message = "Use :q to quit"
            self._set_mode("NORMAL")

        @kb.add("escape", eager=True)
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

        @kb.add(
            Keys.BracketedPaste,
            filter=Condition(lambda: self.mode in ("INSERT", "REPLACE")),
            eager=True,
        )
        def bracketed_paste(event):
            data = event.data
            if not data:
                return

            data = data.replace("\r\n", "\n").replace("\r", "\n")

            if self.mode == "REPLACE":
                self._replace_insert_text(data)
            else:
                event.current_buffer.insert_text(data)

            self._snapshot()
            self.message = f"Pasted {len(data)} character(s)"
            self.app.invalidate()

        @kb.add(
            Keys.BracketedPaste,
            filter=Condition(lambda: self.mode == "NORMAL"),
            eager=True,
        )
        def bracketed_paste_normal(event):
            data = event.data
            if not data:
                return

            data = data.replace("\r\n", "\n").replace("\r", "\n")
            buf = self.current.text_area.buffer
            pos = buf.cursor_position
            new_text = buf.text[:pos] + data + buf.text[pos:]
            cursor = min(len(new_text), pos + len(data))
            if cursor > pos:
                cursor -= 1
            self._set_buffer_text(buf, new_text, cursor)
            self._snapshot()

            self.message = f"Pasted {len(data)} character(s)"
            self.app.invalidate()

        @kb.add(
            "enter",
            filter=Condition(lambda: self.mode in ("INSERT", "REPLACE")),
            eager=True,
        )
        def insert_newline(event):
            event.current_buffer.newline(copy_margin=False)
            if self.mode == "REPLACE":
                self._replace_origin.clear()
            self._snapshot()

        @kb.add(
            Keys.ControlH,
            filter=Condition(lambda: self.mode == "REPLACE"),
            eager=True,
        )
        def replace_backspace(event):
            self._replace_backspace()

        @kb.add(
            Keys.Delete,
            filter=Condition(lambda: self.mode == "REPLACE"),
            eager=True,
        )
        def replace_delete(event):
            self._replace_delete()

        @kb.add(
            "tab",
            filter=Condition(lambda: self.mode == "REPLACE"),
            eager=True,
        )
        def replace_tab(event):
            self._replace_char_at_cursor("\t")

        for literal in ("n", "N", "/", "?"):
            @kb.add(
                literal,
                filter=Condition(lambda: self.mode == "REPLACE"),
                eager=True,
            )
            def replace_literal(event, _literal=literal):
                self._replace_char_at_cursor(_literal)

        @kb.add(
            "<any>",
            filter=Condition(lambda: self.mode == "REPLACE"),
            eager=True,
        )
        def replace_char(event):
            key = event.key_sequence[0].key
            data = event.data
            buf = event.current_buffer

            if key == Keys.Escape or data == "\x1b":
                self._snapshot()
                self._set_mode("NORMAL")

            elif key == Keys.BracketedPaste:
                data = data.replace("\r\n", "\n").replace("\r", "\n")
                if data:
                    self._replace_insert_text(data)
                    self._snapshot()
                    self.message = f"Pasted {len(data)} character(s)"
                    self.app.invalidate()

            elif key in (Keys.ControlM, Keys.ControlJ):
                buf.insert_text("\n")
                self._replace_origin.clear()
                self._snapshot()

            elif key == Keys.ControlH:  # Backspace
                self._replace_backspace()

            elif key == Keys.Delete:
                self._replace_delete()

            elif key in (
                Keys.Left, Keys.Right, Keys.Up, Keys.Down,
                Keys.Home, Keys.End,
            ):
                self._replace_origin.clear()
                movement = {
                    Keys.Left: "KEY_LEFT",
                    Keys.Right: "KEY_RIGHT",
                    Keys.Up: "KEY_UP",
                    Keys.Down: "KEY_DOWN",
                    Keys.Home: "KEY_HOME",
                    Keys.End: "KEY_END",
                }[key]
                self._move_cursor_key(movement)

            elif key == Keys.ControlI:  # Tab
                self._replace_char_at_cursor("\t")

            elif key == Keys.ControlC:
                self._snapshot()
                self.message = "Use :q to quit"
                self._set_mode("NORMAL")

            elif key == Keys.ControlS:
                self._save()

            elif key == Keys.ControlZ:
                self._snapshot()
                self._set_mode("NORMAL")
                self.undo()

            elif key == Keys.ControlY:
                self.redo()

            elif key == Keys.ControlN:
                self._switch_buffer(self.current_index + 1)

            elif key == Keys.ControlP:
                self._switch_buffer(self.current_index - 1)

            elif len(data) == 1 and data.isprintable():
                self._replace_char_at_cursor(data)

        @kb.add(
            "enter",
            filter=Condition(lambda: self.mode in ("COMMAND", "SEARCH")),
        )
        def command_enter(event):
            value = self.command_buffer.text
            self.command_buffer.text = ""

            if self.mode == "SEARCH":
                if value:
                    self.search_pattern = value
                self.search_forward = not self._search_reverse
                self._set_mode("NORMAL")
                self._find_next(reverse=self._search_reverse)
            else:
                self._execute_command(value)

        normal_filter = Condition(lambda: self.mode == "NORMAL")

        @kb.add("v", filter=normal_filter, eager=True)
        def enter_visual(event):
            self._normal("v")

        @kb.add("V", filter=normal_filter, eager=True)
        def enter_visual_line(event):
            self._normal("V")

        @kb.add("n", filter=normal_filter, eager=True)
        def search_next_key(event):
            self._normal("n")

        @kb.add("N", filter=normal_filter, eager=True)
        def search_previous_key(event):
            self._normal("N")

        @kb.add("/", filter=normal_filter, eager=True)
        def search_forward_key(event):
            self._normal("/")

        @kb.add("?", filter=normal_filter, eager=True)
        def search_backward_key(event):
            self._normal("?")

        @kb.add("<any>", filter=normal_filter)
        def normal_any(event):
            key = event.data
            if len(key) == 1 and key not in ("v", "V", "n", "N", "/", "?"):
                self._normal(key)

        visual_filter = Condition(
            lambda: self.mode in ("VISUAL", "VISUAL LINE")
        )

        @kb.add("<any>", filter=visual_filter)
        def visual_any(event):
            key = event.key_sequence[0].key
            if key == Keys.Escape or event.data == "\x1b":
                self._set_mode("NORMAL")
                return

            movement = {
                Keys.Left: "KEY_LEFT",
                Keys.Right: "KEY_RIGHT",
                Keys.Up: "KEY_UP",
                Keys.Down: "KEY_DOWN",
                Keys.Home: "KEY_HOME",
                Keys.End: "KEY_END",
            }.get(key)
            if movement is not None:
                self._visual(movement)
                return

            if len(event.data) == 1:
                self._visual(event.data)

        # Prevent prompt_toolkit's read-only incremental-search bindings from
        # taking over these keys while a Visual selection is active.
        @kb.add("n", filter=visual_filter, eager=True)
        @kb.add("N", filter=visual_filter, eager=True)
        @kb.add("/", filter=visual_filter, eager=True)
        @kb.add("?", filter=visual_filter, eager=True)
        def visual_search_keys(event):
            self.message = "Press Esc, then / or ? to search"

        arrow_map = {
            "left": "KEY_LEFT",
            "right": "KEY_RIGHT",
            "up": "KEY_UP",
            "down": "KEY_DOWN",
            "home": "KEY_HOME",
            "end": "KEY_END",
        }

        for key_name, mapped in arrow_map.items():
            @kb.add(
                key_name,
                filter=Condition(
                    lambda: self.mode in (
                        "NORMAL", "VISUAL", "VISUAL LINE"
                    )
                ),
                eager=True,
            )
            def arrows(event, _mapped=mapped):
                if self.mode in ("VISUAL", "VISUAL LINE"):
                    self._visual(_mapped)
                else:
                    self._normal(_mapped)

        @kb.add("c-s", eager=True)
        def save_shortcut(event):
            self._save()

        @kb.add("c-z", eager=True)
        def undo_shortcut(event):
            if self.mode in ("INSERT", "REPLACE"):
                self._snapshot()
                self._set_mode("NORMAL")
            self.undo()

        @kb.add("c-y", eager=True)
        def redo_shortcut(event):
            self.redo()

        @kb.add("c-n", eager=True)
        def next_buffer(event):
            self._switch_buffer(self.current_index + 1)

        @kb.add("c-p", eager=True)
        def previous_buffer(event):
            self._switch_buffer(self.current_index - 1)

    def run(self) -> None:
        if self._exit_requested:
            return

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
  pyvim --clean main.py         Start with default settings

Normal-mode keys:
  i/a/o/O       Enter Insert mode
  R             Enter Replace mode (overwrite, Esc to return)
  h/j/k/l       Move cursor
  w/b/e         Word navigation
  0/^/$         Line navigation
  x             Delete character (including newline)
  u             Undo
  p/P           Paste register
  v/V           Visual selection (character/line)
  y             Copy selection (also Ctrl+C)
  d/x           Cut/delete selection
  c             Cut selection and enter Insert mode
  :             Command line
  / ?           Search forward/backward
  n/N           Next/previous match
  Esc           Return to Normal mode

Ex commands:
  :w, :q, :wq, :q!, :x, :e FILE, :bn, :bp, :ls, :buffer N
  :set number, :set nonumber, :set wrap, :set nowrap
  :s/old/new/, :%s/old/new/g, :{line}, :help

Reserved CLI options (accepted for compatibility):
  --noplugin, --config PATH, -u FILE
""",
    )

    parser.add_argument("files", nargs="*", metavar="FILE", help="file(s) to open")
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {VERSION}",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="start without user configuration (no config is loaded yet)",
    )
    parser.add_argument(
        "--noplugin",
        action="store_true",
        help="reserved; plugins are not implemented",
    )
    parser.add_argument(
        "--config",
        metavar="PATH",
        help="reserved; configuration loading is not implemented",
    )
    parser.add_argument(
        "-u",
        metavar="FILE",
        dest="vimrc",
        help="reserved; configuration loading is not implemented",
    )
    parser.add_argument(
        "--cmd",
        action="append",
        default=[],
        metavar="COMMAND",
        help="execute an editor command before entering the UI",
    )

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        editor = PyVim(args.files, clean=args.clean)

        for command in args.cmd:
            editor._execute_command(command)
            if editor._exit_requested:
                break

        editor.run()
        return 0

    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f"PyVim: fatal error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
