"""Ctrl+F for text and item views in a Qt window."""
import re

from PySide6.QtCore import Qt, QModelIndex
from PySide6.QtGui import QKeySequence, QShortcut, QTextDocument
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QComboBox, QDialog, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QTextEdit,
    QTreeView, QWidget,
)


def install_find(window, language, prefer_existing=None):
    panel = QDialog(window)
    row = QHBoxLayout(panel)
    query, status = QLineEdit(panel), QLabel(panel)
    back, forward = QPushButton("↑", panel), QPushButton("↓", panel)
    for button in (back, forward):
        button.setAutoDefault(False)
    for widget in (query, status, back, forward):
        row.addWidget(widget)
    labels = {
        "tr": ("Pencerede bul", "Sonuç yok", "Önceki", "Sonraki"),
        "en": ("Find in window", "No matches", "Previous", "Next"),
        "ar": ("بحث في النافذة", "لا توجد نتائج", "السابق", "التالي"),
    }
    hits, position, limited = [], 0, False

    def model_rows(view, parent=QModelIndex()):
        model = view.model()
        for n in range(model.rowCount(parent)):
            first = model.index(n, 0, parent)
            if isinstance(view, QTreeView):
                if view.isRowHidden(n, parent):
                    continue
            elif hasattr(view, "isRowHidden") and view.isRowHidden(n):
                continue
            for column in range(model.columnCount(parent)):
                if hasattr(view, "isColumnHidden") and view.isColumnHidden(column):
                    continue
                index = model.index(n, column, parent)
                value = index.data()
                if value is not None:
                    yield str(value), view, index
            if isinstance(view, QTreeView) and view.isExpanded(first):
                yield from model_rows(view, first)

    def contents():
        for widget in window.findChildren(QWidget):
            if not widget.isVisible() or widget.window() != window or isinstance(widget, QHeaderView):
                continue
            if isinstance(widget, QAbstractItemView) and widget.model() is not None:
                yield from model_rows(widget)
            elif isinstance(widget, QLineEdit):
                if widget.echoMode() == QLineEdit.EchoMode.Normal:
                    yield widget.text(), widget, None
            elif isinstance(widget, (QTextEdit, QPlainTextEdit)):
                yield widget.toPlainText(), widget, None
            elif isinstance(widget, QComboBox):
                if not widget.isEditable():
                    yield widget.currentText(), widget, None
            elif isinstance(widget, (QLabel, QAbstractButton)):
                value = widget.text()
                if isinstance(widget, QLabel) and "<" in value and ">" in value and widget.textFormat() != Qt.TextFormat.PlainText:
                    doc = QTextDocument()
                    doc.setHtml(value)
                    value = doc.toPlainText()
                yield value, widget, None

    def show_hit():
        back.setEnabled(bool(hits))
        forward.setEnabled(bool(hits))
        if not hits:
            status.setText(labels.get(language(), labels["en"])[1] if query.text() else "")
            return
        value, widget, index, start, end = hits[position]
        # The displayed excerpt identifies matching labels as well as editable text.
        excerpt = value[max(0, start-18):end+18].replace("\n", " ")
        total = f"{len(hits)}+" if limited else str(len(hits))
        status.setText(f"{position+1}/{total}   {excerpt[:72]}")
        parent = widget.parentWidget()
        while parent:
            if isinstance(parent, QScrollArea):
                parent.ensureWidgetVisible(widget)
            parent = parent.parentWidget()
        if index is not None:
            widget.scrollTo(index)
            widget.setCurrentIndex(index)
        elif isinstance(widget, (QLineEdit, QPlainTextEdit, QTextEdit)):
            # Qt cursor offsets count UTF-16 units, including surrogate pairs.
            a = len(value[:start].encode("utf-16-le")) // 2
            b = a + len(value[start:end].encode("utf-16-le")) // 2
            if isinstance(widget, QLineEdit):
                widget.setSelection(a, b-a)
            else:
                cursor = widget.textCursor()
                cursor.setPosition(a)
                cursor.setPosition(b, cursor.MoveMode.KeepAnchor)
                widget.setTextCursor(cursor)
                widget.ensureCursorVisible()

    def search(delta=0):
        nonlocal hits, position, limited
        term = query.text()
        old = hits[position] if hits and delta else None
        hits, limited = [], False
        # Extend the result window near its end, so large logs remain navigable.
        batch_size = max(1000, position + 1001) if delta else 1000
        if delta < 0 and position == 0:
            batch_size = float("inf")
        if term:
            pattern = re.compile(re.escape(term), re.IGNORECASE)
            for value, widget, index in contents():
                for match in pattern.finditer(value):
                    if len(hits) == batch_size:
                        limited = True
                        break
                    hits.append((value, widget, index, match.start(), match.end()))
                if limited:
                    break
        position = 0
        if old in hits:
            position = (hits.index(old) + delta) % len(hits)
        show_hit()

    def open_panel():
        if prefer_existing and not panel.isVisible() and prefer_existing():
            return
        title, _, previous, following = labels.get(language(), labels["en"])
        panel.setWindowTitle(title)
        query.setPlaceholderText(title)
        query.setAccessibleName(title)
        back.setAccessibleName(previous)
        forward.setAccessibleName(following)
        back.setToolTip(previous)
        forward.setToolTip(following)
        panel.show()
        panel.raise_()
        panel.activateWindow()
        query.setFocus()
        query.selectAll()
        search()

    status.setTextFormat(Qt.TextFormat.PlainText)
    query.textChanged.connect(lambda _: search())
    query.returnPressed.connect(lambda: search(1))
    forward.clicked.connect(lambda: search(1))
    back.clicked.connect(lambda: search(-1))
    for key, callback in (("Shift+Return", lambda: search(-1)), ("F3", lambda: search(1)),
                          ("Shift+F3", lambda: search(-1)), ("Ctrl+F", open_panel)):
        QShortcut(QKeySequence(key), panel, activated=callback)
    QShortcut(QKeySequence.StandardKey.Find, window, activated=open_panel)
    return panel
