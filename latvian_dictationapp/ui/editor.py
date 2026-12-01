"""The dictation text box.

On top of a plain text editor it
  * applies dictated text as a minimal edit (only the changed part), so the cursor, the
    scroll position and the confidence tints survive every update;
  * shows confidence tints: a barely visible yellow / red background behind words the
    model was unsure about. A tint is display only (never copied or saved) and disappears
    as soon as the word is edited;
  * notices when the doctor replaces a selected word by typing and reports
    (old, new) so the window can ask "Remember this?".
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QTimer, Signal
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QToolTip

from latvian_dictationapp.confidence import LIKELY_WRONG, UNSURE

TINTS = {UNSURE: QColor(255, 210, 0, 60), LIKELY_WRONG: QColor(255, 70, 70, 55)}
TIPS = {UNSURE: "Modelis nebija pārliecināts par šo vārdu – pārbaudiet.",
        LIKELY_WRONG: "Iespējama kļūda – pārbaudiet šo vārdu."}


class DictationEditor(QPlainTextEdit):
    replaced_by_typing = Signal(str, str)  # selected text, what the doctor typed instead

    TYPING_IDLE_MS = 1500

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.programmatic = False
        self.marks_visible = True
        self._marks: list[tuple[QTextCursor, int]] = []
        self._typing: tuple[QTextCursor, QTextCursor, str] | None = None
        self._typing_timer = QTimer(self)
        self._typing_timer.setSingleShot(True)
        self._typing_timer.timeout.connect(self._finish_typing)
        self.document().contentsChange.connect(self._contents_change)
        self.cursorPositionChanged.connect(self._cursor_moved)

    # ------------------------------------------------------------------ dictated text
    def apply_text(self, new: str, cursor: int | None = None) -> None:
        """Make the editor show `new`, changing only the part that differs."""
        old = self.toPlainText()
        if old != new:
            p = 0
            n = min(len(old), len(new))
            while p < n and old[p] == new[p]:
                p += 1
            s = 0
            while s < n - p and old[len(old) - 1 - s] == new[len(new) - 1 - s]:
                s += 1
            cur = QTextCursor(self.document())
            cur.setPosition(p)
            cur.setPosition(len(old) - s, QTextCursor.KeepAnchor)
            self.programmatic = True
            try:
                cur.insertText(new[p:len(new) - s])
            finally:
                self.programmatic = False
        if cursor is not None:
            c = self.textCursor()
            c.setPosition(max(0, min(cursor, len(new))))
            self.programmatic = True
            try:
                self.setTextCursor(c)
            finally:
                self.programmatic = False
            self.ensureCursorVisible()

    # ------------------------------------------------------------------ confidence tints
    def add_marks(self, spans: list[tuple[int, int, int]]) -> None:
        size = len(self.toPlainText())
        for start, end, level in spans:
            if level not in TINTS or not (0 <= start < end <= size):
                continue
            c = QTextCursor(self.document())
            c.setPosition(start)
            c.setPosition(end, QTextCursor.KeepAnchor)
            self._marks.append((c, level))
        self._refresh()

    def clear_marks(self) -> None:
        self._marks.clear()
        self._refresh()

    def set_marks_visible(self, on: bool) -> None:
        self.marks_visible = on
        self._refresh()

    def marks(self) -> list[tuple[int, int, int]]:
        """Current tints as (start, end, level); for tests and diagnostics."""
        return [(c.selectionStart(), c.selectionEnd(), lv) for c, lv in self._marks]

    def _refresh(self) -> None:
        sels = []
        if self.marks_visible:
            for c, level in self._marks:
                sel = QTextEdit.ExtraSelection()
                fmt = QTextCharFormat()
                fmt.setBackground(TINTS[level])
                sel.format = fmt
                sel.cursor = c
                sels.append(sel)
        self.setExtraSelections(sels)

    def _contents_change(self, pos: int, removed: int, added: int) -> None:
        end = pos + added
        keep = []
        for c, level in self._marks:
            a, b = c.selectionStart(), c.selectionEnd()
            if a >= b:
                continue  # the word was deleted
            # an edit by the doctor touching the word (even right next to it) removes the tint;
            # dictated text only when it really overlaps (the next words are added right after it)
            touched = (a < end and b > pos) if self.programmatic else (a <= end and b >= pos)
            if not touched:
                keep.append((c, level))
        if len(keep) != len(self._marks):
            self._marks = keep
            self._refresh()

    def event(self, e) -> bool:
        if e.type() == QEvent.ToolTip and self._marks and self.marks_visible:
            pos = self.cursorForPosition(e.pos()).position()
            for c, level in self._marks:
                if c.selectionStart() <= pos < c.selectionEnd():
                    QToolTip.showText(e.globalPos(), TIPS[level], self)
                    return True
            QToolTip.hideText()
            return True
        return super().event(e)

    # ------------------------------------------------------------------ "Remember this?" (typing)
    def keyPressEvent(self, e) -> None:  # noqa: N802
        c = self.textCursor()
        replacing = c.hasSelection() and bool(e.text()) and e.text().isprintable()
        if replacing:
            self._finish_typing()
            start, old = c.selectionStart(), c.selectedText()
        super().keyPressEvent(e)
        if replacing and self.toPlainText():
            self._start_typing(start, old)
        if self._typing is not None:
            self._typing_timer.start(self.TYPING_IDLE_MS)

    def insertFromMimeData(self, source) -> None:  # noqa: N802 - paste over a selection
        c = self.textCursor()
        replacing = c.hasSelection() and source.hasText()
        if replacing:
            self._finish_typing()
            start, old = c.selectionStart(), c.selectedText()
        super().insertFromMimeData(source)
        if replacing:
            self._start_typing(start, old)
            self._typing_timer.start(self.TYPING_IDLE_MS)

    def _start_typing(self, start: int, old: str) -> None:
        a = QTextCursor(self.document())
        a.setPosition(start)
        a.setKeepPositionOnInsert(True)
        b = QTextCursor(self.document())
        b.setPosition(self.textCursor().position())
        self._typing = (a, b, old.replace(" ", "\n"))

    def _cursor_moved(self) -> None:
        if self._typing is None or self.programmatic:
            return
        a, b, _ = self._typing
        if not (a.position() <= self.textCursor().position() <= b.position()):
            self._finish_typing()

    def focusOutEvent(self, e) -> None:  # noqa: N802
        self._finish_typing()
        super().focusOutEvent(e)

    def _finish_typing(self) -> None:
        if self._typing is None:
            return
        a, b, old = self._typing
        self._typing = None
        self._typing_timer.stop()
        new = self.toPlainText()[a.position():b.position()]
        if new.strip() and new.strip() != old.strip():
            self.replaced_by_typing.emit(old.strip(), new.strip())
